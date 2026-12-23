"""Проверки качества пространственных данных PostGIS.

Каждая проверка описана декларативно (QualityCheck): название, полное
описание, способ исправления и SQL-шаблон. Шаблон получает имя таблицы и
выражение геометрического столбца, поэтому одна и та же проверка работает
для любой таблицы. Фоновый поток QualityTask выполняет проверки по очереди,
сообщает о ходе работы и умеет прерываться между запросами.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from qgis.PyQt.QtCore import QSettings, QThread, pyqtSignal
from qgis.PyQt.QtSql import QSqlQuery

from .catalog import SpatialTable, quote_ident, render_sql
from .connection import PGConnection, close_connection, open_connection
from .i18n import tr
from .sql_errors import query_error

# Типы, для которых имеет смысл проверка "смешанные типы геометрии".
KNOWN_GEOMETRY_TYPES = (
    "POINT",
    "LINESTRING",
    "POLYGON",
    "MULTIPOINT",
    "MULTILINESTRING",
    "MULTIPOLYGON",
)

# Проверка, которая берёт сведения из каталога и не обращается к данным.
CHECK_MISSING_INDEX = "missing_spatial_index"

# Пороги проверок: читаются из настроек QGIS, чтобы не зашивать числа в код.
THRESHOLD_DEFAULTS = {
    "max_points": 10000,
    "min_area": 1.0,
    "min_area_geographic": 1.0,
    "min_length": 1.0,
    "min_length_geographic": 1.0,
    "max_parts": 1000,
    "max_bytes": 1000000,
    "stale_days": 30,
    # Допуск для «почти дублей»: расстояние между объектами.
    "overlap_tolerance": 1.0,
    "overlap_tolerance_geographic": 1.0,
    # Площадь наложения, ниже которой пересечение считается сливером.
    "sliver_area": 1.0,
    "sliver_area_geographic": 100.0,
    # Доля мёртвых строк (в процентах), после которой таблица считается
    # раздутой.
    "dead_tuple_ratio": 20,
    # Разброс частей мультигеометрии: расстояние между самыми дальними
    # точками объекта.
    "spread_parts": 100000,
    "spread_parts_geographic": 100000,
    # Сколько дней без VACUUM/autovacuum считается запущенностью.
    "vacuum_days": 7,
    # Размер индексов в процентах от объёма данных таблицы: выше — раздутие.
    "index_bloat_ratio": 100,
    # Таблицы меньше этого размера не проверяются на раздутие индексов:
    # на маленьких таблицах индекс всегда больше данных.
    "index_bloat_min_bytes": 1048576,
    # Порог сходства для поиска опечаток по триграммам, в процентах.
    "similarity_percent": 60,
    # Долгая транзакция, держащая блокировку таблицы, в минутах.
    "long_tx_minutes": 5,
    # Сколько сигм от среднего считается выбросом (размер и удалённость).
    "outlier_sigma": 3,
    # Сколько дыр в полигоне считается аномалией.
    "max_holes": 10,
}

THRESHOLD_KEY = "zgeopg/quality"


def load_thresholds() -> dict:
    """Пороги проверок из настроек QGIS с подстановкой значений по умолчанию."""

    settings = QSettings()
    values = {}
    for name, default in THRESHOLD_DEFAULTS.items():
        raw = settings.value(THRESHOLD_KEY + "/" + name, default)
        try:
            values[name] = float(raw) if isinstance(default, float) else int(raw)
        except (TypeError, ValueError):
            values[name] = default
    return values


def save_thresholds(values) -> None:
    """Сохранить пороги проверок в настройках QGIS."""

    settings = QSettings()
    for name, default in THRESHOLD_DEFAULTS.items():
        if name in values:
            settings.setValue(THRESHOLD_KEY + "/" + name, values[name])


# Справочник значений и шаблоны полей — строки в настройках, а не числа:
# в диалоге порогов это многострочные поля.
REFERENCE_KEY = THRESHOLD_KEY + "/reference_values"
PATTERN_KEY = THRESHOLD_KEY + "/field_patterns"


def parse_reference_values(text: str) -> List[str]:
    """Разобрать список допустимых значений: по строке или через точку с запятой."""

    items = []
    for line in str(text or "").splitlines():
        for part in line.split(";"):
            value = part.strip()
            if value and value not in items:
                items.append(value)
    return items


def load_reference_values() -> List[str]:
    """Допустимые значения справочника НСИ из настроек."""

    return parse_reference_values(QSettings().value(REFERENCE_KEY, ""))


def save_reference_values(text: str) -> None:
    """Сохранить список допустимых значений в настройках."""

    QSettings().setValue(REFERENCE_KEY, str(text or ""))


def parse_field_patterns(text: str) -> dict:
    """Разобрать шаблоны полей: строки вида «колонка|регулярное выражение».

    Символ ``*`` вместо имени колонки задаёт шаблон для всех текстовых
    столбцов таблицы.
    """

    patterns = {}
    for line in str(text or "").splitlines():
        if "|" not in line:
            continue
        name, pattern = line.split("|", 1)
        name = name.strip()
        pattern = pattern.strip()
        if name and pattern:
            patterns[name] = pattern
    return patterns


def load_field_patterns() -> dict:
    """Шаблоны полей из настроек: имя столбца — регулярное выражение."""

    return parse_field_patterns(QSettings().value(PATTERN_KEY, ""))


def save_field_patterns(text: str) -> None:
    """Сохранить шаблоны полей в настройках."""

    QSettings().setValue(PATTERN_KEY, str(text or ""))


RANGE_KEY = THRESHOLD_KEY + "/field_ranges"
DATE_PAIR_KEY = THRESHOLD_KEY + "/date_pairs"


def parse_field_ranges(text: str) -> dict:
    """Разобрать диапазоны числовых полей: «колонка|мин|макс».

    Любая из границ может быть пустой — тогда она не проверяется. Если вместо
    имени колонки указано ``*``, диапазон применяется ко всем числовым
    столбцам без своего диапазона.
    """

    ranges = {}
    for line in str(text or "").splitlines():
        if "|" not in line:
            continue
        parts = line.split("|")
        if len(parts) < 3:
            continue
        name = parts[0].strip()
        limits = []
        for raw in parts[1:3]:
            raw = raw.strip()
            try:
                limits.append(float(raw) if raw else None)
            except ValueError:
                limits.append(None)
        if name and (limits[0] is not None or limits[1] is not None):
            ranges[name] = (limits[0], limits[1])
    return ranges


def load_field_ranges() -> dict:
    """Диапазоны числовых полей из настроек: колонка — (мин, макс)."""

    return parse_field_ranges(QSettings().value(RANGE_KEY, ""))


def save_field_ranges(text: str) -> None:
    """Сохранить диапазоны числовых полей в настройках."""

    QSettings().setValue(RANGE_KEY, str(text or ""))


def parse_date_pairs(text: str) -> List[Tuple[str, str]]:
    """Разобрать пары столбцов с датами: «начало|конец»."""

    pairs: List[Tuple[str, str]] = []
    for line in str(text or "").splitlines():
        if "|" not in line:
            continue
        start, end = line.split("|", 1)
        start = start.strip()
        end = end.strip()
        if start and end:
            pairs.append((start, end))
    return pairs


def load_date_pairs() -> List[Tuple[str, str]]:
    """Пары столбцов с датами из настроек."""

    return parse_date_pairs(QSettings().value(DATE_PAIR_KEY, ""))


def save_date_pairs(text: str) -> None:
    """Сохранить пары столбцов с датами в настройках."""

    QSettings().setValue(DATE_PAIR_KEY, str(text or ""))


@dataclass(frozen=True)
class QualityCheck:
    """Описание одной проверки качества данных."""

    key: str
    title: str
    summary: str
    description: str
    fix: str
    sql: Optional[str] = None
    sql_geographic: Optional[str] = None
    needs_srid: bool = False
    needs_type: bool = False
    from_catalog: bool = False
    # Запрос к каталогу PostGIS: 1 — проблема есть, 0 — нет.
    catalog_sql: Optional[str] = None
    # Проверка имеет смысл только для географических данных (SRID 4326).
    only_geographic: bool = False
    # Тяжёлые проверки (self-join по таблице) по умолчанию выключены.
    enabled_by_default: bool = True
    # WHERE-условие для выбора проблемных объектов на слое QGIS. Задаётся
    # только там, где условие нельзя взять из sql (группировки и self-join);
    # для остальных проверок оно выводится из sql автоматически.
    filter_sql: Optional[str] = None
    # Вариант условия для географических данных (пороги в метрах).
    filter_sql_geographic: Optional[str] = None


QUALITY_CHECKS: List[QualityCheck] = [
    QualityCheck(
        key="invalid_geometry",
        title="Невалидная геометрия",
        summary="ST_IsValid возвращает false: геометрию нельзя корректно обработать.",
        description=(
            "Проверка ищет объекты, геометрия которых нарушает правила OGC Simple "
            "Features: самопересечения, дыры вне оболочки, незамкнутые кольца, "
            "аномалии вершин. Используется ST_IsValid, а количество таких объектов "
            "показывается в результатах. Невалидная геометрия ломает буферизацию, "
            "наложение, обрезку и экспорт в другие форматы, а часть операций PostGIS "
            "завершается ошибкой GEOS на всей таблице."
        ),
        fix=(
            "Исправить геометрию запросом UPDATE ... SET geom = ST_MakeValid(geom) "
            "или найти объекты и отредактировать их вручную. Причину невалидности "
            "показывает ST_IsValidReason."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND NOT ST_IsValid({geom})"
        ),
    ),
    QualityCheck(
        key="empty_geometry",
        title="Пустая или отсутствующая геометрия",
        summary="Геометрия NULL или ST_IsEmpty: у объекта нет координат.",
        description=(
            "Проверка считает строки, в которых геометрический столбец пуст (NULL) "
            "или содержит геометрию без координат (ST_IsEmpty). Такие объекты "
            "попадают в статистику и выгрузки, но не отображаются на карте, а часть "
            "пространственных операций возвращает для них NULL."
        ),
        fix=(
            "Удалить пустые строки или заполнить геометрию: DELETE FROM ... "
            "WHERE geom IS NULL OR ST_IsEmpty(geom)."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NULL OR ST_IsEmpty({geom})"
        ),
    ),
    QualityCheck(
        key="duplicate_geometry",
        title="Дублирующиеся геометрии",
        summary="Несколько объектов имеют одну и ту же геометрию.",
        description=(
            "Проверка группирует объекты по геометрии и считает лишние копии, то "
            "есть суммарное число объектов сверх одного в каждой группе. Дубликаты "
            "завышают статистику, дают двойную подпись объектов и мешают объединению "
            "слоёв из разных источников."
        ),
        fix=(
            "Найти повторы запросом SELECT ST_AsEWKB(geom), count(*) ... GROUP BY 1 "
            "HAVING count(*) > 1, затем удалить лишние строки или объединить их "
            "атрибуты."
        ),
        sql=(
            "SELECT COALESCE(sum(n - 1), 0) FROM (\n"
            "  SELECT count(*) AS n FROM {table}\n"
            "  WHERE {geom} IS NOT NULL\n"
            "  GROUP BY ST_AsEWKB({geom}) HAVING count(*) > 1\n"
            ") AS duplicates"
        ),
        filter_sql=(
            "NOT ST_IsEmpty({geom}) AND ST_AsEWKB({geom}) IN (\n"
            "  SELECT ST_AsEWKB({geom_col}) FROM {table}\n"
            "  WHERE {geom_col} IS NOT NULL\n"
            "  GROUP BY 1 HAVING count(*) > 1)"
        ),
    ),
    QualityCheck(
        key="self_intersection",
        title="Самопересечения",
        summary="Причина невалидности — самопересечение контура.",
        description=(
            "Подмножество проверки валидности: объекты, у которых ST_IsValidReason "
            "начинается с Self-intersection. Это полигоны, контур которых заходит "
            "сам в себя, и линии, проходящие через собственную точку. Такие объекты "
            "нельзя использовать в наложениях, топологических операциях и расчёте "
            "площадей."
        ),
        fix=(
            "Исправить через ST_MakeValid или вручную: удалить лишние вершины и "
            "разорвать контур на отдельные части."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND NOT ST_IsValid({geom})\n"
            "  AND ST_IsValidReason({geom}) LIKE 'Self-intersection%'"
        ),
    ),
    QualityCheck(
        key="mixed_geometry_type",
        title="Смешанные типы геометрии",
        summary="Тип объекта не совпадает с типом геометрии таблицы.",
        description=(
            "Проверка сравнивает GeometryType(geom) с типом, объявленным для "
            "таблицы в geometry_columns. Смешанные типы появляются при загрузке без "
            "ограничения типа и ломают оформление, легенду и выгрузку в Shapefile "
            "или GeoPackage. Для таблиц с типом GEOMETRY проверка не выполняется."
        ),
        fix=(
            "Привести объекты к одному типу функциями ST_Multi и "
            "ST_CollectionExtract или вынести объекты другого типа в отдельную "
            "таблицу."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND GeometryType({geom}) <> '{type}'"
        ),
        needs_type=True,
    ),
    QualityCheck(
        key="srid_mismatch",
        title="Неверный SRID объектов",
        summary="SRID объекта отличается от SRID таблицы.",
        description=(
            "Проверка считает объекты, у которых ST_SRID(geom) отличается от SRID, "
            "объявленного для таблицы. Обычно это результат вставки геометрии без "
            "SRID (0) или загрузки данных в другой системе координат: такие объекты "
            "отображаются не на своём месте и портят расчёт охвата слоя."
        ),
        fix=(
            "Задать SRID запросом UPDATE ... SET geom = ST_SetSRID(geom, <SRID>), "
            "если координаты уже в нужной системе, или ST_Transform, если систему "
            "нужно пересчитать."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND ST_SRID({geom}) <> {srid}"
        ),
        needs_srid=True,
    ),
    QualityCheck(
        key="coordinate_range",
        title="Координаты вне допустимого диапазона",
        summary="Долгота и широта вне пределов или бесконечные координаты.",
        description=(
            "Для географических данных (SRID 4326) проверяются пределы долготы от "
            "-180 до 180 и широты от -90 до 90; для остальных систем координат — "
            "наличие бесконечных значений и NaN. Такие объекты растягивают охват "
            "слоя, из-за чего «Приблизить к слою» показывает весь мир, а мозаика "
            "и тайлы строятся неправильно."
        ),
        fix=(
            "Найти объекты запросом SELECT * FROM ... WHERE NOT (ST_XMax(geom) "
            "BETWEEN -180 AND 180 ...) и исправить координаты вручную."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND (\n"
            "  NOT ST_XMin({geom}) > '-Infinity'::float8\n"
            "  OR NOT ST_XMax({geom}) < 'Infinity'::float8\n"
            "  OR NOT ST_YMin({geom}) > '-Infinity'::float8\n"
            "  OR NOT ST_YMax({geom}) < 'Infinity'::float8)"
        ),
        sql_geographic=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND NOT (\n"
            "  ST_XMin({geom}) BETWEEN -180 AND 180\n"
            "  AND ST_XMax({geom}) BETWEEN -180 AND 180\n"
            "  AND ST_YMin({geom}) BETWEEN -90 AND 90\n"
            "  AND ST_YMax({geom}) BETWEEN -90 AND 90)"
        ),
    ),
    QualityCheck(
        key="degenerate_geometry",
        title="Вырожденные объекты",
        summary="Полигоны нулевой площади и линии нулевой длины.",
        description=(
            "Проверка ищет объекты без площади (полигон, все вершины которого "
            "совпадают) и без длины (линия из одной точки). На карте они выглядят "
            "как точки, не участвуют в расчёте площадей и создают пустые записи в "
            "выгрузках и отчётах."
        ),
        fix=(
            "Удалить такие объекты или исправить вершины: SELECT * FROM ... "
            "WHERE ST_Area(geom) = 0."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom}) AND (\n"
            "  (GeometryType({geom}) IN ('POLYGON', 'MULTIPOLYGON')\n"
            "    AND ST_Area({geom}) = 0)\n"
            "  OR (GeometryType({geom}) IN ('LINESTRING', 'MULTILINESTRING')\n"
            "    AND ST_Length({geom}) = 0))"
        ),
    ),
    QualityCheck(
        key="unclosed_rings",
        title="Незамкнутые и битые кольца",
        summary="Кольца полигонов не замкнуты или содержат слишком мало точек.",
        description=(
            "Проверка ищет полигоны, у которых причина невалидности связана с "
            "кольцом: незамкнутое кольцо, самопересечение кольца, слишком мало "
            "точек во внешнем или внутреннем кольце. Выполняется только для "
            "полигональных таблиц, остальные пропускаются."
        ),
        fix=(
            "Причину показывает ST_IsValidReason; исправление — ST_MakeValid или "
            "ручная правка вершин в редакторе QGIS."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL\n"
            "  AND GeometryType({geom}) IN ('POLYGON', 'MULTIPOLYGON')\n"
            "  AND NOT ST_IsValid({geom})\n"
            "  AND (lower(ST_IsValidReason({geom})) LIKE '%ring%'\n"
            "    OR lower(ST_IsValidReason({geom})) LIKE '%too few points%')"
        ),
    ),
    QualityCheck(
        key=CHECK_MISSING_INDEX,
        title="Нет пространственного индекса",
        summary="У таблицы нет индекса GiST по столбцу геометрии.",
        description=(
            "Сведения берутся из каталога PostGIS: у таблицы отсутствует индекс "
            "GiST или SP-GiST по геометрическому столбцу. Без такого индекса любой "
            "пространственный фильтр читает таблицу целиком, поэтому карта, выборки "
            "и проверки качества работают медленно. Проверка не обращается к данным "
            "таблицы и выполняется мгновенно."
        ),
        fix=(
            "Построить индекс запросом CREATE INDEX ... USING gist (geom) или "
            "кнопкой «Создать все пространственные индексы» на вкладке «Таблицы»."
        ),
        from_catalog=True,
    ),
    # ---------------------------------------------------- быстрые из каталога
    QualityCheck(
        key="geometry_type_unspecified",
        title="Тип геометрии не задан",
        summary="Столбец объявлен как geometry без типа и SRID.",
        description=(
            "Сведения берутся из системного каталога: у геометрического столбца "
            "нет ограничения типа (typmod), поэтому в таблице могут оказаться "
            "точки, линии и полигоны одновременно. Без ограничения типа PostGIS "
            "не проверяет корректность вставки, а QGIS не может построить "
            "оформление и легенду по типу слоя. Проверка мгновенная: данные "
            "таблицы не читаются."
        ),
        fix=(
            "Задать тип и SRID ограничением: ALTER TABLE ... ALTER COLUMN geom "
            "TYPE geometry(Point, 4326) USING geom::geometry(Point, 4326)."
        ),
        from_catalog=True,
        catalog_sql=(
            "SELECT CASE WHEN EXISTS ("
            "  SELECT 1 FROM pg_catalog.pg_attribute a "
            "  JOIN pg_catalog.pg_class c ON c.oid = a.attrelid "
            "  JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace "
            "  WHERE n.nspname = {schema_lit} AND c.relname = {name_lit} "
            "    AND a.attnum > 0 AND NOT a.attisdropped "
            "    AND a.atttypid = 'geometry'::regtype AND a.atttypmod = -1"
            ") THEN 1 ELSE 0 END"
        ),
    ),
    QualityCheck(
        key="srid_unregistered",
        title="SRID не зарегистрирован",
        summary="Кода SRID таблицы нет в spatial_ref_sys.",
        description=(
            "Каталог PostGIS сообщает SRID, которого нет в spatial_ref_sys: "
            "PostGIS не знает параметров этой системы координат. Объекты "
            "отображаются в неизвестной системе, ST_Transform невозможен, а "
            "расчёт площадей и длин даёт неверные числа. Проверка выполняется "
            "по каталогу и не читает данные."
        ),
        fix=(
            "Добавить систему координат в spatial_ref_sys или пересоздать "
            "столбец с корректным SRID: ALTER TABLE ... ALTER COLUMN geom TYPE "
            "geometry(Point, <SRID>) USING ST_SetSRID(geom, <SRID>)."
        ),
        from_catalog=True,
        catalog_sql=(
            "SELECT CASE WHEN EXISTS ("
            "  SELECT 1 FROM pg_catalog.pg_attribute a "
            "  JOIN pg_catalog.pg_class c ON c.oid = a.attrelid "
            "  JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace "
            "  WHERE n.nspname = {schema_lit} AND c.relname = {name_lit} "
            "    AND a.attnum > 0 AND NOT a.attisdropped "
            "    AND a.atttypid = 'geometry'::regtype "
            "    AND postgis_typmod_srid(a.atttypmod) > 0 "
            "    AND NOT EXISTS ("
            "      SELECT 1 FROM public.spatial_ref_sys s "
            "      WHERE s.srid = postgis_typmod_srid(a.atttypmod)"
            "    )"
            ") THEN 1 ELSE 0 END"
        ),
    ),
    QualityCheck(
        key="geometry_nullable",
        title="Геометрия допускает NULL",
        summary="У геометрического столбца нет ограничения NOT NULL.",
        description=(
            "Каталог показывает, что столбец геометрии допускает пустые "
            "значения. Пока ограничения нет, любой импорт или ручная вставка "
            "может добавить объект без координат, и такие строки всплывут "
            "позже как «пустая геометрия». Ограничение ставится один раз и "
            "закрывает эту возможность. Проверка мгновенная."
        ),
        fix=(
            "Убедиться, что пустых объектов нет, и запретить их: ALTER TABLE "
            "... ALTER COLUMN geom SET NOT NULL."
        ),
        from_catalog=True,
        catalog_sql=(
            "SELECT CASE WHEN EXISTS ("
            "  SELECT 1 FROM pg_catalog.pg_attribute a "
            "  JOIN pg_catalog.pg_class c ON c.oid = a.attrelid "
            "  JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace "
            "  WHERE n.nspname = {schema_lit} AND c.relname = {name_lit} "
            "    AND a.attnum > 0 AND NOT a.attisdropped "
            "    AND a.atttypid = 'geometry'::regtype AND NOT a.attnotnull"
            ") THEN 1 ELSE 0 END"
        ),
    ),
    QualityCheck(
        key="index_not_gist",
        title="Индекс по геометрии не GiST",
        summary="Пространственный столбец индексирован не GiST и не SP-GiST.",
        description=(
            "По столбцу геометрии построен индекс другого типа (btree, hash) — "
            "PostGIS не использует его в пространственных операторах. Такой "
            "индекс занимает место и замедляет вставку, но не ускоряет "
            "фильтры ST_Intersects, ST_DWithin и поиск по рамке. Сведения "
            "берутся из каталога, данные не читаются."
        ),
        fix=(
            "Удалить бесполезный индекс и построить GiST: DROP INDEX ...; "
            "CREATE INDEX ... ON ... USING gist (geom)."
        ),
        from_catalog=True,
        catalog_sql=(
            "SELECT CASE WHEN EXISTS ("
            "  SELECT 1 FROM pg_catalog.pg_index i "
            "  JOIN pg_catalog.pg_class c ON c.oid = i.indrelid "
            "  JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace "
            "  JOIN pg_catalog.pg_class idx ON idx.oid = i.indexrelid "
            "  JOIN pg_catalog.pg_am am ON am.oid = idx.relam "
            "  JOIN pg_catalog.pg_attribute a "
            "    ON a.attrelid = c.oid AND a.attnum = ANY (i.indkey) "
            "  WHERE n.nspname = {schema_lit} AND c.relname = {name_lit} "
            "    AND a.atttypid = 'geometry'::regtype "
            "    AND am.amname NOT IN ('gist', 'spgist')"
            ") THEN 1 ELSE 0 END"
        ),
    ),
    QualityCheck(
        key="duplicate_spatial_indexes",
        title="Лишние пространственные индексы",
        summary="По столбцу геометрии построено больше одного GiST-индекса.",
        description=(
            "Каталог показывает два и более GiST-индекса по одному и тому же "
            "столбцу геометрии. Планировщик использует только один, а каждый "
            "лишний занимает диск и замедляет каждую вставку и обновление. "
            "Обычно так остаётся после экспериментов с индексами. Проверка "
            "мгновенная, данные не читаются."
        ),
        fix=(
            "Оставить один индекс и удалить остальные: DROP INDEX ... для "
            "каждого лишнего GiST-индекса."
        ),
        from_catalog=True,
        catalog_sql=(
            "SELECT CASE WHEN ("
            "  SELECT count(*) FROM pg_catalog.pg_index i "
            "  JOIN pg_catalog.pg_class c ON c.oid = i.indrelid "
            "  JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace "
            "  JOIN pg_catalog.pg_class idx ON idx.oid = i.indexrelid "
            "  JOIN pg_catalog.pg_am am ON am.oid = idx.relam "
            "  JOIN pg_catalog.pg_attribute a "
            "    ON a.attrelid = c.oid AND a.attnum = ANY (i.indkey) "
            "  WHERE n.nspname = {schema_lit} AND c.relname = {name_lit} "
            "    AND a.atttypid = 'geometry'::regtype "
            "    AND am.amname IN ('gist', 'spgist')"
            ") > 1 THEN 1 ELSE 0 END"
        ),
    ),
    QualityCheck(
        key="statistics_stale",
        title="Устаревшая статистика таблицы",
        summary="ANALYZE не запускался дольше заданного числа дней.",
        description=(
            "PostgreSQL хранит дату последнего ANALYZE. Если она старше порога "
            "из настроек (по умолчанию 30 дней) или её нет, планировщик "
            "оценивает количество строк по устаревшим данным: пространственные "
            "фильтры начинают читать таблицу целиком, а сводки и проверки "
            "качества идут в разы дольше. Сведения берутся из "
            "pg_stat_user_tables, данные не читаются."
        ),
        fix=(
            "Обновить статистику: ANALYZE <схема>.<таблица>; при частых "
            "изменениях проверить настройки autovacuum."
        ),
        from_catalog=True,
        catalog_sql=(
            "SELECT CASE WHEN EXISTS ("
            "  SELECT 1 FROM pg_catalog.pg_stat_user_tables s "
            "  WHERE s.schemaname = {schema_lit} AND s.relname = {name_lit} "
            "    AND s.n_live_tup > 0 "
            "    AND coalesce(greatest(s.last_analyze, s.last_autoanalyze), "
            "        '-infinity'::timestamptz) < now() - interval '{stale_days} days'"
            ") THEN 1 ELSE 0 END"
        ),
    ),
    QualityCheck(
        key="table_bloat",
        title="Раздувание таблицы",
        summary="Мёртвых строк больше порога от числа живых.",
        description=(
            "PostgreSQL хранит мёртвые строки до очистки, и pg_stat_user_tables "
            "показывает их число. Если мёртвых строк больше порога из настроек "
            "(по умолчанию 20 % от живых), таблица занимает лишнее место, а "
            "чтение проходит по страницам, где уже нет нужных данных: карта, "
            "выборки и проверки качества замедляются. Сведения берутся из "
            "каталога, данные не читаются."
        ),
        fix=(
            "Очистить таблицу: VACUUM (ANALYZE) <схема>.<таблица>; при сильном "
            "раздувании — VACUUM FULL (блокирует запись) или pg_repack."
        ),
        from_catalog=True,
        catalog_sql=(
            "SELECT CASE WHEN EXISTS ("
            "  SELECT 1 FROM pg_catalog.pg_stat_user_tables s "
            "  WHERE s.schemaname = {schema_lit} AND s.relname = {name_lit} "
            "    AND s.n_dead_tup > s.n_live_tup * {dead_ratio} / 100.0"
            ") THEN 1 ELSE 0 END"
        ),
    ),
    QualityCheck(
        key="geometry_not_first_in_index",
        title="Геометрия не первая в индексе",
        summary="В индексе первым идёт другой столбец, поэтому фильтры его не используют.",
        description=(
            "Индекс по геометрии составной и геометрический столбец стоит в нём "
            "не первым (например, (тип, geom)). PostGIS использует такой индекс "
            "только при условии по первому столбцу, поэтому поиск по рамке и "
            "ST_Intersects его не применяют. Индекс занимает место и замедляет "
            "вставку. Сведения берутся из каталога, данные не читаются."
        ),
        fix=(
            "Построить отдельный индекс по геометрии: CREATE INDEX ... ON ... "
            "USING gist (geom) — или переставить столбцы в существующем."
        ),
        from_catalog=True,
        catalog_sql=(
            "SELECT CASE WHEN EXISTS ("
            "  SELECT 1 FROM pg_catalog.pg_index i "
            "  JOIN pg_catalog.pg_class c ON c.oid = i.indrelid "
            "  JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace "
            "  JOIN pg_catalog.pg_class idx ON idx.oid = i.indexrelid "
            "  JOIN pg_catalog.pg_am am ON am.oid = idx.relam "
            "  JOIN pg_catalog.pg_attribute a ON a.attrelid = c.oid "
            "    AND a.attname = {geom_lit} "
            "  WHERE n.nspname = {schema_lit} AND c.relname = {name_lit} "
            "    AND am.amname IN ('gist', 'spgist') "
            "    AND a.attnum = ANY (i.indkey) "
            "    AND i.indkey[0] <> a.attnum"
            ") THEN 1 ELSE 0 END"
        ),
    ),
    QualityCheck(
        key="no_table_comment",
        title="Нет комментария к таблице",
        summary="У таблицы нет описания в каталоге.",
        description=(
            "Слой без комментария непонятен пользователю: в списке таблиц вместо "
            "описания пусто, и приходится угадывать содержимое по имени. "
            "Комментарий виден в QGIS, в каталоге и в выгрузках плагина, поэтому "
            "это дешёвый способ задокументировать данные. Проверка мгновенная, "
            "данные не читаются."
        ),
        fix=(
            "Добавить описание: COMMENT ON TABLE <схема>.<таблица> IS 'что это за "
            "данные'."
        ),
        from_catalog=True,
        catalog_sql=(
            "SELECT CASE WHEN ("
            "  SELECT pg_catalog.obj_description(c.oid, 'pg_class') "
            "  FROM pg_catalog.pg_class c "
            "  JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace "
            "  WHERE n.nspname = {schema_lit} AND c.relname = {name_lit}"
            ") IS NULL THEN 1 ELSE 0 END"
        ),
    ),
    QualityCheck(
        key="schema_not_in_search_path",
        title="Схема вне search_path",
        summary="Схемы таблицы нет в пути поиска текущего соединения.",
        description=(
            "PostgreSQL ищет объекты без указания схемы по search_path. Если "
            "схемы таблицы в нём нет, слой может «пропасть»: QGIS и другие "
            "клиенты не находят таблицу по короткому имени, а функции PostGIS "
            "возвращают ошибку. Плагин добавляет в путь public, postgis и "
            "topology, поэтому проверка ловит слои из остальных схем. Сведения "
            "берутся из каталога, данные не читаются."
        ),
        fix=(
            "Добавить схему в путь поиска: SET search_path TO <схема>, public или "
            "ALTER DATABASE ... SET search_path."
        ),
        from_catalog=True,
        catalog_sql=(
            "SELECT CASE WHEN NOT EXISTS ("
            "  SELECT 1 FROM unnest("
            "    string_to_array(current_setting('search_path'), ',')"
            "  ) AS s WHERE btrim(s) = {schema_lit}"
            ") THEN 1 ELSE 0 END"
        ),
    ),
    QualityCheck(
        key="geometry_type_schema",
        title="Геометрия из чужой схемы",
        summary="Тип geometry принадлежит нестандартной схеме.",
        description=(
            "Тип столбца geometry зарегистрирован не в public, а в другой схеме "
            "(например, после переноса базы или установки расширения в отдельную "
            "схему). При восстановлении дампа или переносе в другую базу такой "
            "столбец не находится, и таблица читается как обычная без геометрии. "
            "Сведения берутся из каталога, данные не читаются."
        ),
        fix=(
            "Перенести тип в public: ALTER EXTENSION postgis SET SCHEMA public "
            "или привести столбец к public.geometry."
        ),
        from_catalog=True,
        catalog_sql=(
            "SELECT CASE WHEN EXISTS ("
            "  SELECT 1 FROM pg_catalog.pg_attribute a "
            "  JOIN pg_catalog.pg_class c ON c.oid = a.attrelid "
            "  JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace "
            "  JOIN pg_catalog.pg_type t ON t.oid = a.atttypid "
            "  JOIN pg_catalog.pg_namespace tn ON tn.oid = t.typnamespace "
            "  WHERE n.nspname = {schema_lit} AND c.relname = {name_lit} "
            "    AND a.attnum > 0 AND NOT a.attisdropped "
            # Сравниваем по имени типа: столбец может быть объявлен через
            # домен gis.geometry, и тогда atttypid уже не равен geometry.
            "    AND t.typname = 'geometry' "
            "    AND tn.nspname <> 'public'"
            ") THEN 1 ELSE 0 END"
        ),
    ),
    # ------------------------------------------------ один проход по таблице
    QualityCheck(
        key="not_simple",
        title="Самопересекающиеся линии",
        summary="Линия проходит через собственную точку.",
        description=(
            "Проверка ищет линии, которые не являются простыми: контур заходит "
            "сам в себя или линия дважды проходит через одну точку. "
            "ST_IsValid для линий это не проверяет, поэтому обычная проверка "
            "валидности такие объекты пропускает. Непростые линии дают "
            "некорректную длину, ломают маршрутизацию и топологические "
            "операции."
        ),
        fix=(
            "Разрезать линию на простые части: ST_LineMerge или "
            "ST_Node(geom), затем проверить результат ST_IsSimple."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            "  AND GeometryType({geom}) IN ('LINESTRING', 'MULTILINESTRING')\n"
            "  AND NOT ST_IsSimple({geom})"
        ),
    ),
    QualityCheck(
        key="repeated_points",
        title="Повторяющиеся вершины подряд",
        summary="У объекта есть соседние вершины с одинаковыми координатами.",
        description=(
            "Проверка сравнивает число вершин объекта с числом вершин после "
            "ST_RemoveRepeatedPoints: если значение уменьшилось, в геометрии "
            "есть подряд идущие вершины с одинаковыми координатами. Так "
            "выглядят данные после импорта из CAD и Excel, после ручной "
            "оцифровки двойным щелчком и после склейки линий: лишние вершины "
            "ломают топологию (нулевые сегменты, ST_IsSimple возвращает "
            "false), мешают упрощению и увеличивают размер геометрии."
        ),
        fix=(
            "Удалить повторяющиеся вершины: UPDATE ... SET geom = "
            "ST_RemoveRepeatedPoints(geom) — только для найденных объектов."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            "  AND ST_NPoints({geom}) > ST_NPoints(ST_RemoveRepeatedPoints({geom}))"
        ),
    ),
    QualityCheck(
        key="swapped_axes",
        title="Перепутаны широта и долгота",
        summary="Для SRID 4326 координаты похожи на перевёрнутые оси.",
        description=(
            "Для географических данных проверяется признак перевёрнутых осей: "
            "долгота по модулю не больше 90, а широта больше 90 — значит "
            "координаты вставлены как (широта, долгота). Такие объекты "
            "уезжают на другой конец планеты, и «Приблизить к слою» "
            "показывает весь мир. Проверка выполняется только для SRID 4326."
        ),
        fix=(
            "Поменять координаты местами: UPDATE ... SET geom = "
            "ST_FlipCoordinates(geom) WHERE ... — только для найденных "
            "объектов."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            "  AND abs(ST_X(ST_Centroid({geom}))) <= 90\n"
            "  AND abs(ST_Y(ST_Centroid({geom}))) > 90"
        ),
        only_geographic=True,
    ),
    QualityCheck(
        key="too_many_points",
        title="Слишком много вершин",
        summary="Объект содержит больше вершин, чем задано порогом.",
        description=(
            "Сравнивается число вершин объекта (ST_NPoints) с порогом из "
            "настроек — по умолчанию 10 000. Такие объекты появляются после "
            "сложения геометрий без упрощения и делают слой тяжёлым: QGIS "
            "долго рисует карту, медленно работают выборки и экспорт. Порог "
            "задаётся на вкладке проверок."
        ),
        fix=(
            "Упростить геометрию: UPDATE ... SET geom = "
            "ST_SimplifyPreserveTopology(geom, <допуск>) или "
            "ST_Subdivide для очень длинных объектов."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND ST_NPoints({geom}) > {max_points}"
        ),
    ),
    QualityCheck(
        key="tiny_polygons",
        title="Микрообъекты",
        summary="Площадь полигона меньше порога из настроек.",
        description=(
            "Проверка ищет полигоны с площадью меньше порога — по умолчанию "
            "1 квадратная единица. Такие «осколки» обычно остаются после "
            "обрезки и наложения слоёв, засоряют атрибутивные таблицы и "
            "попадают в отчёты как полноценные объекты. Для географических "
            "данных площадь считается в квадратных метрах."
        ),
        fix=(
            "Удалить осколки или объединить их с соседями: DELETE FROM ... "
            "WHERE ST_Area(geom) < <порог>."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            "  AND GeometryType({geom}) IN ('POLYGON', 'MULTIPOLYGON')\n"
            "  AND ST_Area({geom}) < {min_area}"
        ),
        sql_geographic=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            "  AND GeometryType({geom}) IN ('POLYGON', 'MULTIPOLYGON')\n"
            "  AND ST_Area({geom}::geography) < {min_area_geographic}"
        ),
    ),
    QualityCheck(
        key="has_z_or_m",
        title="Лишняя размерность Z или M",
        summary="Геометрия имеет Z или M там, где ожидается плоская 2D.",
        description=(
            "Проверка ищет объекты с третьей координатой или измерением M "
            "(ST_NDims и ST_Zmflag). Разная размерность в одном столбце "
            "ломает сравнение геометрий, мешает экспорту в простые форматы и "
            "даёт неожиданные результаты в операциях наложения."
        ),
        fix=(
            "Привести объекты к 2D: UPDATE ... SET geom = ST_Force2D(geom), "
            "затем задать тип столбца geometry(<Тип>, <SRID>)."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL\n"
            "  AND (ST_NDims({geom}) <> 2 OR ST_Zmflag({geom}) <> 0)"
        ),
    ),
    QualityCheck(
        key="geometry_collections",
        title="Коллекции геометрий",
        summary="Объект имеет тип GEOMETRYCOLLECTION.",
        description=(
            "Проверка ищет объекты-коллекции, в которых смешаны точки, линии и "
            "полигоны. Коллекции не поддерживаются частью операций PostGIS и "
            "плохо отображаются в QGIS: оформление задаётся по одному типу, "
            "экспорт в Shapefile такие объекты теряет."
        ),
        fix=(
            "Разобрать коллекции на однотипные объекты: "
            "ST_CollectionExtract(geom, 1|2|3) или ST_Dump с созданием "
            "отдельных строк."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            "  AND GeometryType({geom}) = 'GEOMETRYCOLLECTION'"
        ),
    ),
    QualityCheck(
        key="too_many_parts",
        title="Слишком много частей в объекте",
        summary="Число частей мультигеометрии выше порога из настроек.",
        description=(
            "Сравнивается ST_NumGeometries с порогом — по умолчанию 1000. "
            "Объект из тысяч частей (например, мультиполигон всей страны) "
            "рисуется и обрабатывается как единое целое: одна операция "
            "блокирует таблицу на минуты, а редактор QGIS зависает при "
            "выделении такого объекта."
        ),
        fix=(
            "Разделить объект: ST_Subdivide(geom, <число вершин>) с записью "
            "частей отдельными строками."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            "  AND ST_NumGeometries({geom}) > {max_parts}"
        ),
    ),
    QualityCheck(
        key="spread_parts",
        title="Разнесённые мультигеометрии",
        summary="Части мультигеометрии разнесены дальше порога из настроек.",
        description=(
            "Проверка ищет объекты из нескольких частей, у которых самая "
            "дальняя точка одной части отстоит от самой дальней точки другой "
            "дальше порога из настроек — по умолчанию 100 000 единиц. Для "
            "географических данных расстояние считается по географии в "
            "метрах и берётся между противоположными углами рамки объекта. "
            "Обычно так выглядит ошибка импорта: части разных объектов "
            "склеились в один, или к объекту прицепилась точка из другого "
            "места. «Приблизить к слою» и «Показать все объекты» показывают "
            "всю карту, фильтры по рамке выбирают лишние строки, а проверки "
            "на пересечения дают ложные срабатывания."
        ),
        fix=(
            "Разделить объект на части: ST_Dump(geom) с записью частей "
            "отдельными строками; если часть попала в объект по ошибке — "
            "удалить её через ST_CollectionExtract или правкой в редакторе."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            "  AND ST_NumGeometries({geom}) > 1\n"
            "  AND ST_MaxDistance({geom}, {geom}) > {spread_parts}"
        ),
        sql_geographic=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            "  AND ST_NumGeometries({geom}) > 1\n"
            "  AND ST_Distance(\n"
            "    ST_SetSRID(ST_MakePoint(ST_XMin({geom}), ST_YMin({geom})), 4326)::geography,\n"
            "    ST_SetSRID(ST_MakePoint(ST_XMax({geom}), ST_YMax({geom})), 4326)::geography\n"
            "  ) > {spread_parts_geographic}"
        ),
    ),
    QualityCheck(
        key="large_geometry",
        title="Очень крупная геометрия",
        summary="Размер геометрии в байтах выше порога из настроек.",
        description=(
            "Сравнивается pg_column_size(geom) с порогом — по умолчанию "
            "1 МБ. Крупные объекты вычитываются целиком при любом обращении, "
            "из-за чего карта и проверки качества замедляются, а TOAST-таблица "
            "растёт быстрее данных."
        ),
        fix=(
            "Упростить или разбить объект: ST_SimplifyPreserveTopology или "
            "ST_Subdivide."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND pg_column_size({geom}) > {max_bytes}"
        ),
    ),
    QualityCheck(
        key="polygon_holes",
        title="Дыры в полигонах",
        summary="У полигона есть внутренние кольца.",
        description=(
            "Проверка ищет полигоны с внутренними кольцами (ST_NumInteriorRings). "
            "Иногда дыры нужны, но чаще это следствие плохого наложения или "
            "обрезки: объект разваливается на кольцо, и площадь считается "
            "меньше настоящей. Список таких объектов помогает быстро понять, "
            "где геометрия испорчена."
        ),
        fix=(
            "Проверить дыры на карте и при необходимости залить их: "
            "ST_MakePolygon(ST_ExteriorRing(geom))."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            "  AND GeometryType({geom}) IN ('POLYGON', 'MULTIPOLYGON')\n"
            "  AND ST_NumInteriorRings(ST_GeometryN({geom}, 1)) > 0"
        ),
    ),
    QualityCheck(
        key="ring_orientation",
        title="Кольца против часовой стрелки",
        summary="Ориентация внешнего кольца не по спецификации OGC.",
        description=(
            "По спецификации OGC внешнее кольцо полигона обходится против "
            "часовой стрелки, внутренние — по часовой. Проверка сравнивает "
            "геометрию с ST_ForcePolygonCCW: если порядок вершин отличается, "
            "ориентация обратная. Часть ГИС и форматов (Shapefile, некоторые "
            "веб-сервисы) ожидают именно такую ориентацию, иначе полигон "
            "рисуется «вывернутым» или считается внешней областью."
        ),
        fix=(
            "Привести ориентацию колец к спецификации: UPDATE ... SET geom = "
            "ST_ForcePolygonCCW(geom)."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            "  AND GeometryType({geom}) IN ('POLYGON', 'MULTIPOLYGON')\n"
            "  AND NOT ST_OrderingEquals(ST_ForcePolygonCCW({geom}), {geom})"
        ),
    ),
    QualityCheck(
        key="tiny_lines",
        title="Микролинии",
        summary="Длина линии меньше порога из настроек.",
        description=(
            "Проверка ищет линии с длиной меньше порога — по умолчанию "
            "1 единица. Такие обрезки появляются после наложения и обрезки "
            "слоёв и выглядят на карте точками: они завышают количество "
            "объектов, мешают генерализации и попадают в отчёты как "
            "самостоятельные дороги или реки. Для географических данных длина "
            "считается в метрах."
        ),
        fix=(
            "Удалить обрезки или объединить их с соседними линиями: DELETE FROM "
            "... WHERE ST_Length(geom) < <порог>."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            "  AND GeometryType({geom}) IN ('LINESTRING', 'MULTILINESTRING')\n"
            "  AND ST_Length({geom}) < {min_length}"
        ),
        sql_geographic=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            "  AND GeometryType({geom}) IN ('LINESTRING', 'MULTILINESTRING')\n"
            "  AND ST_Length({geom}::geography) < {min_length_geographic}"
        ),
    ),
    QualityCheck(
        key="nested_holes",
        title="Дыры за пределами полигона",
        summary="Внутреннее кольцо выходит за внешнюю оболочку.",
        description=(
            "Проверка ищет полигоны, у которых внутреннее кольцо лежит вне "
            "внешней оболочки: PostGIS сообщает причину «Hole lies outside "
            "shell». Обычно это следствие ручной правки или неудачного "
            "объединения: дыра «висит» снаружи и вырезает чужие территории, "
            "из-за чего ломается расчёт площадей при наложении."
        ),
        fix=(
            "Удалить или залить внешние дыры: ST_MakePolygon("
            "ST_ExteriorRing(geom)) либо исправить кольца вручную в редакторе "
            "QGIS."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            "  AND GeometryType({geom}) IN ('POLYGON', 'MULTIPOLYGON')\n"
            "  AND NOT ST_IsValid({geom})\n"
            "  AND ST_IsValidReason({geom}) LIKE 'Hole lies outside shell%'"
        ),
    ),
    QualityCheck(
        key="polygon_overlaps",
        title="Пересечения полигонов внутри слоя",
        summary="Полигоны одного слоя накладываются друг на друга.",
        description=(
            "Проверка ищет пары объектов одного слоя, которые пересекаются с "
            "ненулевой площадью (ST_Overlaps). В корректном полигональном слое "
            "объекты могут касаться границами, но не накладываться: наложения "
            "дают двойной учёт площади, ломают пространственные соединения и "
            "приводят к тому, что один и тот же участок попадает в два района. "
            "Проверка тяжёлая: это соединение таблицы с самой собой по рамке "
            "(&&), поэтому по умолчанию выключена и включается вручную."
        ),
        fix=(
            "Найти пары запросом SELECT a.id, b.id FROM ... a JOIN ... b ON "
            "a.geom && b.geom AND ST_Overlaps(a.geom, b.geom) и устранить "
            "наложение: разрезать объекты (ST_Difference) или объединить их "
            "(ST_Union)."
        ),
        sql=(
            "SELECT count(*) FROM {table} a JOIN {table} b\n"
            "  ON a.ctid < b.ctid AND a.{geom_col} && b.{geom_col}\n"
            "WHERE a.{geom_col} IS NOT NULL AND b.{geom_col} IS NOT NULL\n"
            "  AND NOT ST_IsEmpty(a.{geom_col}) AND NOT ST_IsEmpty(b.{geom_col})\n"
            "  AND ST_Overlaps(a.{geom_col}, b.{geom_col})"
        ),
        enabled_by_default=False,
        filter_sql=(
            "EXISTS (SELECT 1 FROM {table} b\n"
            "  WHERE b.{geom_col} && {table}.{geom_col}\n"
            "    AND ST_Overlaps(b.{geom_col}, {table}.{geom_col}))"
        ),
    ),
    QualityCheck(
        key="near_duplicate_geometry",
        title="Почти дубли геометрий",
        summary="Объекты совпадают со сдвигом в пределах допуска.",
        description=(
            "Проверка ищет пары объектов одного слоя, расстояние между которыми "
            "меньше допуска из настроек — по умолчанию 1 единица, для "
            "географических данных 1 метр. Так выглядят объекты, загруженные "
            "дважды с небольшим сдвигом или оцифрованные повторно: они выдают "
            "себя за разные записи, но описывают одно и то же место. Точное "
            "сравнение геометрий такие пары не находит. Проверка тяжёлая "
            "(соединение таблицы с самой собой), по умолчанию выключена."
        ),
        fix=(
            "Сравнить пары запросом SELECT a.id, b.id, ST_Distance(a.geom, "
            "b.geom) ... WHERE ST_DWithin(a.geom, b.geom, <допуск>) и удалить "
            "лишнюю запись."
        ),
        sql=(
            "SELECT count(*) FROM {table} a JOIN {table} b\n"
            "  ON a.ctid < b.ctid AND a.{geom_col} && b.{geom_col}\n"
            "WHERE a.{geom_col} IS NOT NULL AND b.{geom_col} IS NOT NULL\n"
            "  AND NOT ST_Equals(a.{geom_col}, b.{geom_col})\n"
            "  AND ST_DWithin(a.{geom_col}, b.{geom_col}, {overlap_tolerance})"
        ),
        sql_geographic=(
            "SELECT count(*) FROM {table} a JOIN {table} b\n"
            "  ON a.ctid < b.ctid AND a.{geom_col} && b.{geom_col}\n"
            "WHERE a.{geom_col} IS NOT NULL AND b.{geom_col} IS NOT NULL\n"
            "  AND NOT ST_Equals(a.{geom_col}, b.{geom_col})\n"
            "  AND ST_DWithin(a.{geom_col}::geography, b.{geom_col}::geography, "
            "{overlap_tolerance_geographic})"
        ),
        enabled_by_default=False,
        filter_sql=(
            "EXISTS (SELECT 1 FROM {table} b\n"
            "  WHERE b.{geom_col} && {table}.{geom_col}\n"
            "    AND NOT ST_Equals(b.{geom_col}, {table}.{geom_col})\n"
            "    AND ST_DWithin(b.{geom_col}, {table}.{geom_col}, {overlap_tolerance}))"
        ),
        filter_sql_geographic=(
            "EXISTS (SELECT 1 FROM {table} b\n"
            "  WHERE b.{geom_col} && {table}.{geom_col}\n"
            "    AND NOT ST_Equals(b.{geom_col}, {table}.{geom_col})\n"
            "    AND ST_DWithin(b.{geom_col}::geography, {table}.{geom_col}::geography, "
            "{overlap_tolerance_geographic}))"
        ),
    ),
    QualityCheck(
        key="polygon_slivers",
        title="Сливеры (узкие щели)",
        summary="Полигоны касаются друг друга с почти нулевой площадью наложения.",
        description=(
            "Проверка ищет пары полигонов одного слоя, которые касаются "
            "границами, но наложение у них меньше порога из настроек — по "
            "умолчанию 1 квадратная единица, для географических данных 1 м². "
            "Такие «сливеры» остаются после неточной оцифровки смежных границ "
            "и после оверлеев: вместо общей границы между объектами появляется "
            "тонкая щель или нахлёст. Проверка тяжёлая (соединение таблицы с "
            "самой собой), по умолчанию выключена."
        ),
        fix=(
            "Сшить границы соседних объектов: ST_Snap(a.geom, b.geom, <допуск>) "
            "для каждой пары или пересобрать слой топологически."
        ),
        sql=(
            "SELECT count(*) FROM {table} a JOIN {table} b\n"
            "  ON a.ctid < b.ctid AND a.{geom_col} && b.{geom_col}\n"
            "WHERE a.{geom_col} IS NOT NULL AND b.{geom_col} IS NOT NULL\n"
            "  AND GeometryType(a.{geom_col}) IN ('POLYGON', 'MULTIPOLYGON')\n"
            "  AND GeometryType(b.{geom_col}) IN ('POLYGON', 'MULTIPOLYGON')\n"
            "  AND ST_Intersects(a.{geom_col}, b.{geom_col})\n"
            "  AND ST_Area(ST_Intersection(a.{geom_col}, b.{geom_col})) "
            "> 0 AND ST_Area(ST_Intersection(a.{geom_col}, b.{geom_col})) "
            "< {sliver_area}"
        ),
        sql_geographic=(
            "SELECT count(*) FROM {table} a JOIN {table} b\n"
            "  ON a.ctid < b.ctid AND a.{geom_col} && b.{geom_col}\n"
            "WHERE a.{geom_col} IS NOT NULL AND b.{geom_col} IS NOT NULL\n"
            "  AND GeometryType(a.{geom_col}) IN ('POLYGON', 'MULTIPOLYGON')\n"
            "  AND GeometryType(b.{geom_col}) IN ('POLYGON', 'MULTIPOLYGON')\n"
            "  AND ST_Intersects(a.{geom_col}, b.{geom_col})\n"
            "  AND ST_Area(ST_Intersection(a.{geom_col}, b.{geom_col})::geography) "
            "> 0 AND ST_Area(ST_Intersection(a.{geom_col}, b.{geom_col})::geography) "
            "< {sliver_area_geographic}"
        ),
        enabled_by_default=False,
        filter_sql=(
            "EXISTS (SELECT 1 FROM {table} b\n"
            "  WHERE b.{geom_col} && {table}.{geom_col}\n"
            "    AND ST_IsValid(b.{geom_col}) AND ST_IsValid({table}.{geom_col})\n"
            "    AND ST_Intersects(b.{geom_col}, {table}.{geom_col})\n"
            "    AND ST_Area(ST_Intersection(b.{geom_col}, {table}.{geom_col})) > 0\n"
            "    AND ST_Area(ST_Intersection(b.{geom_col}, {table}.{geom_col})) < "
            "{sliver_area})"
        ),
        filter_sql_geographic=(
            "EXISTS (SELECT 1 FROM {table} b\n"
            "  WHERE b.{geom_col} && {table}.{geom_col}\n"
            "    AND ST_IsValid(b.{geom_col}) AND ST_IsValid({table}.{geom_col})\n"
            "    AND ST_Intersects(b.{geom_col}, {table}.{geom_col})\n"
            "    AND ST_Area(ST_Intersection(b.{geom_col}, {table}.{geom_col})::geography) "
            "> 0\n"
            "    AND ST_Area(ST_Intersection(b.{geom_col}, {table}.{geom_col})::geography) "
            "< {sliver_area_geographic})"
        ),
    ),
    QualityCheck(
        key="null_island",
        title="Точки в (0, 0)",
        summary="Центр объекта лежит точно в нулевых координатах.",
        description=(
            "Проверка ищет объекты, у которых центроид ровно в точке (0, 0). "
            "Это Null Island — координаты-заглушка, которая появляется, когда "
            "геокодер не нашёл адрес или при импорте не заполнили координаты. "
            "Объект висит в Гвинейском заливе, а на карте его не видно: "
            "«Приблизить к слою» уводит камеру к нулю, отчёт показывает "
            "объект, которого нет на местности."
        ),
        fix=(
            "Найти объекты на карте и исправить координаты вручную или "
            "перезалить из источника: SELECT * FROM ... WHERE "
            "ST_X(ST_Centroid(geom)) = 0 AND ST_Y(ST_Centroid(geom)) = 0."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            "  AND ST_X(ST_Centroid({geom})) = 0 AND ST_Y(ST_Centroid({geom})) = 0"
        ),
    ),
    QualityCheck(
        key="giant_feature",
        title="Аномально большой объект",
        summary="Площадь или длина объекта выше среднего более чем на три сигмы.",
        description=(
            "Для полигонального или линейного слоя считается средняя площадь "
            "(длина) и её стандартное отклонение, затем ищутся объекты больше "
            "среднего +3σ. Так выглядит объект, который по ошибке объединили с "
            "соседями, или единичный полигон, поглотивший весь район: "
            "слой тяжелеет, а карта и сводки по площади врут. Число сигм — "
            "порог из настроек, по умолчанию 3."
        ),
        fix=(
            "Проверить крупные объекты на карте и разделить или обрезать их: "
            "ST_Subdivide(geom, <число вершин>) либо правка в редакторе QGIS."
        ),
        sql=(
            "WITH s AS (\n"
            "  SELECT avg(m) AS a, coalesce(stddev_pop(m), 0) AS d FROM (\n"
            "    SELECT CASE WHEN GeometryType({geom}) IN ('POLYGON', 'MULTIPOLYGON')\n"
            "                THEN ST_Area({geom}) ELSE ST_Length({geom}) END AS m\n"
            "    FROM {table}\n"
            "    WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            "      AND GeometryType({geom}) IN ('POLYGON', 'MULTIPOLYGON', 'LINESTRING', 'MULTILINESTRING')\n"
            "  ) t\n"
            ")\n"
            "SELECT count(*) FROM {table}, s\n"
            "WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            "  AND GeometryType({geom}) IN ('POLYGON', 'MULTIPOLYGON', 'LINESTRING', 'MULTILINESTRING')\n"
            "  AND (CASE WHEN GeometryType({geom}) IN ('POLYGON', 'MULTIPOLYGON')\n"
            "            THEN ST_Area({geom}) ELSE ST_Length({geom}) END) > s.a + {outlier_sigma} * s.d"
        ),
        filter_sql=(
            "GeometryType({geom}) IN ('POLYGON', 'MULTIPOLYGON', 'LINESTRING', 'MULTILINESTRING')\n"
            "AND (CASE WHEN GeometryType({geom}) IN ('POLYGON', 'MULTIPOLYGON')\n"
            "          THEN ST_Area({geom}) ELSE ST_Length({geom}) END) > (\n"
            "  SELECT avg(m) + {outlier_sigma} * coalesce(stddev_pop(m), 0) FROM (\n"
            "    SELECT CASE WHEN GeometryType({geom_col}) IN ('POLYGON', 'MULTIPOLYGON')\n"
            "                THEN ST_Area({geom_col}) ELSE ST_Length({geom_col}) END AS m\n"
            "    FROM {table}\n"
            "    WHERE {geom_col} IS NOT NULL AND NOT ST_IsEmpty({geom_col})\n"
            "      AND GeometryType({geom_col}) IN ('POLYGON', 'MULTIPOLYGON', 'LINESTRING', 'MULTILINESTRING')\n"
            "  ) t)"
        ),
    ),
    QualityCheck(
        key="polygon_in_polygon",
        title="Полигон внутри полигона",
        summary="Один полигон целиком лежит внутри другого полигона слоя.",
        description=(
            "Проверка ищет пары полигонов одного слоя, где меньший целиком "
            "помещается в большем (ST_Contains) и дыры в родителе нет. Обычно "
            "это ошибка слияния или наложения: внутри района остался "
            "дублирующий объект, площадь считается дважды, а подписи "
            "накладываются. Проверка тяжёлая — соединение таблицы с самой "
            "собой, поэтому по умолчанию выключена."
        ),
        fix=(
            "Найти пары запросом SELECT a.id, b.id FROM ... a JOIN ... b ON "
            "a.geom && b.geom AND ST_Contains(a.geom, b.geom) и удалить "
            "лишний внутренний объект или вырезать его дырой в родителе."
        ),
        sql=(
            "SELECT count(*) FROM {table} a JOIN {table} b\n"
            "  ON a.ctid < b.ctid AND a.{geom_col} && b.{geom_col}\n"
            "WHERE a.{geom_col} IS NOT NULL AND b.{geom_col} IS NOT NULL\n"
            "  AND NOT ST_IsEmpty(a.{geom_col}) AND NOT ST_IsEmpty(b.{geom_col})\n"
            "  AND GeometryType(a.{geom_col}) IN ('POLYGON', 'MULTIPOLYGON')\n"
            "  AND GeometryType(b.{geom_col}) IN ('POLYGON', 'MULTIPOLYGON')\n"
            "  AND ST_Contains(a.{geom_col}, b.{geom_col})\n"
            "  AND ST_Area(a.{geom_col}) > ST_Area(b.{geom_col})"
        ),
        filter_sql=(
            "EXISTS (SELECT 1 FROM {table} b\n"
            "  WHERE b.{geom_col} && {table}.{geom_col}\n"
            "    AND ST_Contains(b.{geom_col}, {table}.{geom_col})\n"
            "    AND ST_Area(b.{geom_col}) > ST_Area({table}.{geom_col}))"
        ),
        enabled_by_default=False,
    ),
    QualityCheck(
        key="spatial_outliers",
        title="Пространственные выбросы",
        summary="Объект находится далеко от основной массы слоя.",
        description=(
            "Проверка находит центроид всего слоя (ST_Centroid(ST_Collect)), "
            "считает расстояние от него до каждого объекта и помечает объекты "
            "дальше среднего расстояния +3σ. Так ловятся единичные объекты с "
            "битыми координатами: перепутанные оси, лишний ноль в разряде, "
            "чужой район. «Показать все объекты» из-за такого объекта "
            "показывает всю карту, а фильтры по рамке читают лишние строки."
        ),
        fix=(
            "Проверить найденные объекты на карте и исправить координаты: "
            "SELECT * FROM ... ORDER BY ST_Distance(ST_Centroid(geom), "
            "(SELECT ST_Centroid(ST_Collect(geom)) FROM ...)) DESC LIMIT 50."
        ),
        sql=(
            "WITH c AS (\n"
            "  SELECT ST_Centroid(ST_Collect({geom})) AS pt FROM {table}\n"
            "  WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            "), d AS (\n"
            "  SELECT ST_Distance(ST_Centroid({geom}), c.pt) AS dist\n"
            "  FROM {table}, c\n"
            "  WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            ")\n"
            "SELECT count(*) FROM d\n"
            "WHERE dist > (SELECT avg(dist) + {outlier_sigma} * coalesce(stddev_pop(dist), 0) FROM d)"
        ),
        filter_sql=(
            "ST_Distance(ST_Centroid({geom}), (SELECT ST_Centroid(ST_Collect({geom_col})) FROM {table} WHERE {geom_col} IS NOT NULL AND NOT ST_IsEmpty({geom_col}))) > (\n"
            "  SELECT avg(dist) + {outlier_sigma} * coalesce(stddev_pop(dist), 0) FROM (\n"
            "    SELECT ST_Distance(ST_Centroid({geom_col}), (SELECT ST_Centroid(ST_Collect({geom_col})) FROM {table} WHERE {geom_col} IS NOT NULL AND NOT ST_IsEmpty({geom_col}))) AS dist\n"
            "    FROM {table} WHERE {geom_col} IS NOT NULL AND NOT ST_IsEmpty({geom_col})) t)"
        ),
    ),
    QualityCheck(
        key="dangling_lines",
        title="Висячие концы линий",
        summary="Конец линии ни с одной другой линией не соединён.",
        description=(
            "Проверка ищет линии, у которых начало или конец не пересекается "
            "ни с одной другой линией слоя (ST_StartPoint / ST_EndPoint и "
            "NOT EXISTS по ST_Intersects). Так выглядят разорванные дороги, "
            "реки и сети после обрезки или склейки: маршрутизация не проходит "
            "через разрыв, а анализ сети разбивает слой на куски. Проверка "
            "только для LINESTRING и тяжёлая (каждая линия сверяется со "
            "слоем), поэтому по умолчанию выключена."
        ),
        fix=(
            "Найти концы и сшить линии: ST_Snap(a.geom, b.geom, <допуск>) или "
            "продлить линию до соседней в редакторе QGIS."
        ),
        sql=(
            "SELECT count(*) FROM {table} a\n"
            "WHERE a.{geom_col} IS NOT NULL AND NOT ST_IsEmpty(a.{geom_col})\n"
            "  AND GeometryType(a.{geom_col}) = 'LINESTRING'\n"
            "  AND (\n"
            "    NOT EXISTS (SELECT 1 FROM {table} b\n"
            "      WHERE b.ctid <> a.ctid AND b.{geom_col} && ST_StartPoint(a.{geom_col})\n"
            "        AND ST_Intersects(b.{geom_col}, ST_StartPoint(a.{geom_col})))\n"
            "    OR NOT EXISTS (SELECT 1 FROM {table} b\n"
            "      WHERE b.ctid <> a.ctid AND b.{geom_col} && ST_EndPoint(a.{geom_col})\n"
            "        AND ST_Intersects(b.{geom_col}, ST_EndPoint(a.{geom_col}))))"
        ),
        filter_sql=(
            "GeometryType({geom}) = 'LINESTRING' AND (\n"
            "  NOT EXISTS (SELECT 1 FROM {table} b\n"
            "    WHERE b.{geom_col} && ST_StartPoint({table}.{geom_col})\n"
            "      AND NOT ST_Equals(b.{geom_col}, {table}.{geom_col})\n"
            "      AND ST_Intersects(b.{geom_col}, ST_StartPoint({table}.{geom_col})))\n"
            "  OR NOT EXISTS (SELECT 1 FROM {table} b\n"
            "    WHERE b.{geom_col} && ST_EndPoint({table}.{geom_col})\n"
            "      AND NOT ST_Equals(b.{geom_col}, {table}.{geom_col})\n"
            "      AND ST_Intersects(b.{geom_col}, ST_EndPoint({table}.{geom_col}))))"
        ),
        enabled_by_default=False,
    ),
    QualityCheck(
        key="line_crossings",
        title="Пересечения линий вне узлов",
        summary="Линии пересекаются без общей узловой точки.",
        description=(
            "Проверка ищет пары линий одного слоя, которые пересекаются "
            "(ST_Crosses), но не имеют общей вершины в месте пересечения: "
            "граф получается разорванным. Так выглядят дороги и сети, "
            "нарисованные разными людьми или импортированные из разных "
            "источников: на карте перекрёсток есть, а для маршрутизации его "
            "нет. Проверка тяжёлая (соединение таблицы с самой собой), "
            "по умолчанию выключена."
        ),
        fix=(
            "Найти пары запросом SELECT a.id, b.id FROM ... a JOIN ... b ON "
            "a.geom && b.geom AND ST_Crosses(a.geom, b.geom) и разрезать "
            "линии в точке пересечения (ST_Node или ST_Split)."
        ),
        sql=(
            "SELECT count(*) FROM {table} a JOIN {table} b\n"
            "  ON a.ctid < b.ctid AND a.{geom_col} && b.{geom_col}\n"
            "WHERE a.{geom_col} IS NOT NULL AND b.{geom_col} IS NOT NULL\n"
            "  AND NOT ST_IsEmpty(a.{geom_col}) AND NOT ST_IsEmpty(b.{geom_col})\n"
            "  AND GeometryType(a.{geom_col}) IN ('LINESTRING', 'MULTILINESTRING')\n"
            "  AND GeometryType(b.{geom_col}) IN ('LINESTRING', 'MULTILINESTRING')\n"
            "  AND ST_Crosses(a.{geom_col}, b.{geom_col})"
        ),
        filter_sql=(
            "EXISTS (SELECT 1 FROM {table} b\n"
            "  WHERE b.{geom_col} && {table}.{geom_col}\n"
            "    AND ST_Crosses(b.{geom_col}, {table}.{geom_col}))"
        ),
        enabled_by_default=False,
    ),
    QualityCheck(
        key="coverage_gaps",
        title="Щели в покрытии",
        summary="Дыра полигона не покрыта ни одним соседним полигоном.",
        description=(
            "Проверка разбирает внутренние кольца полигонов "
            "(ST_DumpRings) и ищет дыры, которые не покрывает ни один другой "
            "полигон слоя. В корректном покрытии дыра — это соседний объект "
            "или вырез, но если не покрыта — на месте дыры щель: площадь "
            "потеряна, объект на карте выглядит дырявым, а наложение с "
            "соседями даёт разрывы. Проверка тяжёлая, по умолчанию выключена."
        ),
        fix=(
            "Залить дыру (ST_MakePolygon(ST_ExteriorRing(geom))) или нарезать "
            "покрытие заново: ST_Union соседей с последующим ST_Difference."
        ),
        sql=(
            "SELECT count(*) FROM (\n"
            "  SELECT r.geom AS hole\n"
            "  FROM (\n"
            "    SELECT (ST_Dump(a.{geom_col})).geom AS g\n"
            "    FROM {table} a\n"
            "    WHERE a.{geom_col} IS NOT NULL AND NOT ST_IsEmpty(a.{geom_col})\n"
            "      AND GeometryType(a.{geom_col}) IN ('POLYGON', 'MULTIPOLYGON')\n"
            "  ) d, LATERAL ST_DumpRings(d.g) r\n"
            "  WHERE r.path[1] > 0\n"
            ") h\n"
            "WHERE NOT EXISTS (\n"
            "  SELECT 1 FROM {table} b\n"
            "  WHERE b.{geom_col} IS NOT NULL AND b.{geom_col} && h.hole\n"
            "    AND ST_Covers(b.{geom_col}, h.hole)\n"
            ")"
        ),
        filter_sql=(
            "EXISTS (\n"
            "  SELECT 1 FROM (\n"
            "    SELECT r.geom AS hole\n"
            "    FROM (SELECT (ST_Dump({geom})).geom AS g) d, LATERAL ST_DumpRings(d.g) r\n"
            "    WHERE r.path[1] > 0\n"
            "  ) h\n"
            "  WHERE NOT EXISTS (\n"
            "    SELECT 1 FROM {table} b\n"
            "    WHERE b.{geom_col} && h.hole AND ST_Covers(b.{geom_col}, h.hole))\n"
            ")"
        ),
        enabled_by_default=False,
    ),
    QualityCheck(
        key="flat_3d",
        title="Плоская 3D-геометрия",
        summary="Z есть, но у всех вершин одинаковый — объём нулевой.",
        description=(
            "Проверка ищет объекты с координатой Z (ST_Zmflag 2 или 3), у "
            "которых минимальная и максимальная высота совпадают: "
            "ST_ZMin = ST_ZMax. Формально геометрия 3D, но объёма у неё нет: "
            "модель плоская, объёмные операции и расчёт TIN дают ноль, а "
            "часть хранилищ и форматов считает такую геометрию 2D."
        ),
        fix=(
            "Убрать пустую размерность или заполнить высоты: UPDATE ... SET "
            "geom = ST_Force2D(geom) — либо задать реальные значения Z."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            "  AND ST_Zmflag({geom}) IN (2, 3)\n"
            "  AND ST_ZMin({geom}) = ST_ZMax({geom})"
        ),
    ),
    QualityCheck(
        key="many_holes",
        title="Много дыр в полигоне",
        summary="Число внутренних колец полигона выше порога из настроек.",
        description=(
            "Сравнивается ST_NumInteriorRings с порогом из настроек — по "
            "умолчанию 10. Полигон с десятками дыр обычно получился после "
            "неаккуратного наложения или разности: объект рисуется медленно, "
            "объём топологии растёт, а найти настоящую дыру среди десятков "
            "мелких невозможно."
        ),
        fix=(
            "Проверить дыры и удалить лишние: ST_SimplifyPreserveTopology(geom, "
            "<допуск>) или пересборка объекта в редакторе QGIS."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            "  AND GeometryType({geom}) IN ('POLYGON', 'MULTIPOLYGON')\n"
            "  AND ST_NumInteriorRings(ST_GeometryN({geom}, 1)) > {max_holes}"
        ),
    ),
]


@dataclass(frozen=True)
class AttributeCheck:
    """Описание одной проверки качества атрибутивных данных.

    Проверка работает по столбцам таблицы, подходящим под ``kind``:
    ``text``, ``numeric``, ``date`` или ``all``. Режим определяет, как
    строится запрос: ``or`` объединяет условия по столбцам, ``per_column``
    считает каждый столбец отдельно (нужно для статистики), ``group``
    группирует строки по всем атрибутивным столбцам.
    """

    key: str
    title: str
    summary: str
    description: str
    fix: str
    kind: str = "text"
    mode: str = "or"
    condition: str = ""
    # Запасное условие: когда pg_trgm не считает кириллицу словами
    # (так бывает на Windows), берётся расстояние Левенштейна.
    condition_alt: str = ""
    # Проверка по умолчанию выключена: она слишком долгая для обычного прогона.
    enabled_by_default: bool = True
    # Условие содержит {values} — список значений справочника из настроек.
    uses_reference: bool = False
    # Условие содержит {pattern} — шаблон поля из настроек.
    uses_pattern: bool = False
    # Проверка берёт диапазоны из настроек (колонка|мин|макс), а без них
    # считает проблемой отрицательные значения.
    uses_ranges: bool = False
    # Проверка сравнивает пары столбцов с датами из настроек (начало|конец).
    uses_pairs: bool = False
    # Условие содержит {similarity} — порог сходства триграмм из настроек.
    uses_similarity: bool = False


MODE_OR = "or"
MODE_PER_COLUMN = "per_column"
MODE_GROUP = "group"
MODE_DUPLICATES = "duplicates"
# Строка без единого заполненного атрибутивного поля.
MODE_EMPTY_ROWS = "empty_rows"

ATTRIBUTE_CHECKS: List[AttributeCheck] = [
    AttributeCheck(
        key="attr_null_values",
        title="Пустые значения NULL",
        summary="В атрибутивных столбцах встречаются значения NULL.",
        description=(
            "Проверка считает объекты, у которых хотя бы один атрибутивный "
            "столбец (все столбцы, кроме геометрического) не заполнен. Значения "
            "NULL ломают фильтры, соединения и расчёт сводок: строка выпадает "
            "из выборок «WHERE поле = значение» и из подсчёта сумм и средних."
        ),
        fix=(
            "Заполнить обязательные поля или запретить пустые значения "
            "ограничением ALTER TABLE ... ALTER COLUMN ... SET NOT NULL."
        ),
        kind="all",
        condition="{col} IS NULL",
    ),
    AttributeCheck(
        key="attr_empty_strings",
        title="Пустые строки",
        summary="В текстовых столбцах есть значения из пробелов или пустые строки.",
        description=(
            "Проверка ищет строки, где текстовое поле пустое или состоит только "
            "из пробелов. От NULL такие значения не отличаются для "
            "пользователя, но ведут себя иначе в запросах: IS NULL их не "
            "находит, а сортировка и группировка дают отдельную группу."
        ),
        fix=(
            "Заменить пустые строки на NULL или на осмысленное значение: "
            "UPDATE ... SET поле = NULL WHERE btrim(поле) = ''."
        ),
        kind="text",
        condition="btrim({col}) = ''",
    ),
    AttributeCheck(
        key="attr_whitespace_padding",
        title="Пробелы по краям значений",
        summary="Текстовые значения начинаются или заканчиваются пробелом.",
        description=(
            "Проверка ищет значения с ведущими или замыкающими пробелами, "
            "табуляцией и переводами строк. Такие значения не совпадают при "
            "сравнении и соединении: «Москва» и «Москва » считаются разными, "
            "из-за чего ломаются справочники, фильтры и связи между слоями."
        ),
        fix=(
            "Очистить значения от лишних пробелов: UPDATE ... SET поле = "
            "btrim(поле)."
        ),
        kind="text",
        condition="{col} <> btrim({col})",
    ),
    AttributeCheck(
        key="attr_double_spaces",
        title="Двойные пробелы внутри значений",
        summary="В тексте встречаются два и более пробела подряд.",
        description=(
            "Проверка находит значения, внутри которых стоят два и более "
            "пробела подряд. Обычно это следствие ручного ввода или склейки "
            "полей, и такие записи не находятся поиском по точному значению и "
            "выглядят неряшливо в отчётах."
        ),
        fix=(
            "Заменить повторяющиеся пробелы одним: UPDATE ... SET поле = "
            "regexp_replace(поле, '\\s+', ' ', 'g')."
        ),
        kind="text",
        condition="{col} LIKE '%  %'",
    ),
    AttributeCheck(
        key="attr_duplicate_rows",
        title="Дублирующиеся записи",
        summary="Полностью совпадающие атрибутивные записи в таблице.",
        description=(
            "Проверка группирует объекты по всем атрибутивным столбцам и "
            "считает лишние копии. Полные дубликаты завышают статистику, "
            "приводят к двойным подписям на карте и мешают объединению данных "
            "из разных источников."
        ),
        fix=(
            "Найти повторы запросом SELECT столбцы, count(*) ... GROUP BY "
            "столбцы HAVING count(*) > 1 и удалить лишние строки."
        ),
        kind="all",
        mode=MODE_GROUP,
    ),
    AttributeCheck(
        key="attr_numeric_text",
        title="Числа, записанные как текст",
        summary="В текстовом столбце значение целиком состоит из числа.",
        description=(
            "Проверка ищет текстовые столбцы, где значение является числом. "
            "Обычно так выглядят поля, которые нужно хранить числом: "
            "идентификаторы, площади, коды. Из-за текстового типа сравнение идёт "
            "по алфавиту («10» меньше «9») и невозможны арифметические операции."
        ),
        fix=(
            "Изменить тип столбца с приведением значений: ALTER TABLE ... "
            "ALTER COLUMN ... TYPE numeric USING поле::numeric."
        ),
        kind="text",
        condition=(
            "{col} ~ '^[[:space:]]*[+-]?[0-9]+([.,][0-9]+)?[[:space:]]*$'"
        ),
    ),
    AttributeCheck(
        key="attr_control_chars",
        title="Управляющие и невидимые символы",
        summary="В тексте есть табуляция, переводы строк и другие служебные символы.",
        description=(
            "Проверка ищет управляющие символы (табуляция, перевод строки, "
            "возврат каретки) и невидимые символы в текстовых значениях. Они "
            "портят вёрстку подписей и отчётов, ломают разбор CSV и мешают "
            "сравнению строк."
        ),
        fix=(
            "Удалить служебные символы: UPDATE ... SET поле = "
            "regexp_replace(поле, '[[:cntrl:]]', '', 'g')."
        ),
        kind="text",
        condition="{col} ~ '[[:cntrl:]]'",
    ),
    AttributeCheck(
        key="attr_mixed_script",
        title="Кириллица вперемешку с латиницей",
        summary="В значении одновременно есть русские и латинские буквы.",
        description=(
            "Проверка ищет текстовые значения, в которых одновременно есть "
            "кириллица и латиница («Роccия» с латинскими c). Внешне такие "
            "значения неотличимы от правильных, поэтому не находятся поиском по "
            "точному значению, не совпадают при соединении таблиц и плодят "
            "дубли справочников. Обычно это следствие копирования из PDF, Word "
            "и веб-страниц, где похожие буквы подменяются."
        ),
        fix=(
            "Просмотреть найденные значения (SELECT DISTINCT поле ... WHERE поле "
            "~ '[А-Яа-яЁё]' AND поле ~ '[A-Za-z]') и исправить латинские буквы "
            "на кириллические; при массовой подмене — заменить их через "
            "translate() или перезалить поле из справочника."
        ),
        kind="text",
        condition="{col} ~ '[А-Яа-яЁё]' AND {col} ~ '[A-Za-z]'",
    ),
    AttributeCheck(
        key="attr_case_duplicates",
        title="Дубликаты без учёта регистра и пробелов",
        summary="Значения совпадают после приведения к нижнему регистру и обрезки.",
        description=(
            "Для каждого текстового столбца значения сравниваются без учёта "
            "регистра и пробелов по краям: «Москва», « москва » и «МОСКВА» "
            "попадают в одну группу. Обычно это следствие ручного ввода и "
            "склейки данных из разных источников. Такие записи не находятся "
            "поиском по точному значению, дают двойные категории в справочниках "
            "и мешают соединению слоёв по названию."
        ),
        fix=(
            "Привести значения к единому написанию: UPDATE ... SET поле = "
            "initcap(lower(btrim(поле))) — или перезалить поле из справочника."
        ),
        kind="text",
        mode=MODE_PER_COLUMN,
        condition=(
            "SELECT COALESCE(sum(n - 1), 0) FROM (\n"
            "  SELECT count(*) AS n FROM {table}\n"
            "  WHERE {col} IS NOT NULL AND btrim({col}) <> ''\n"
            "  GROUP BY lower(btrim({col})) HAVING count(*) > 1\n"
            ") AS d"
        ),
    ),
    AttributeCheck(
        key="attr_unicode_spaces",
        title="Unicode-пробелы",
        summary="В тексте неразрывные и другие Unicode-пробелы вместо обычных.",
        description=(
            "Проверка ищет неразрывный пробел (U+00A0), узкий неразрывный "
            "(U+202F) и цифровой (U+2007): они попадают в данные при "
            "копировании из Excel, Word и веб-страниц. Снаружи такие "
            "значения выглядят обычными, но на них не срабатывает поиск по "
            "пробелу, ломается разбор CSV и не строится индекс по выражению."
        ),
        fix=(
            "Заменить Unicode-пробелы обычными: UPDATE ... SET поле = "
            "translate(поле, chr(160) || chr(8239) || chr(8199), '   ') — или "
            "regexp_replace(поле, E'[\\u00A0\\u202F\\u2007]', ' ', 'g')."
        ),
        kind="text",
        condition="{col} ~ E'[\\u00A0\\u202F\\u2007]'",
    ),
    AttributeCheck(
        key="attr_outlier_length",
        title="Аномальная длина текста",
        summary="Длина значения резко отличается от средней по столбцу.",
        description=(
            "Для каждого текстового столбца считается средняя длина значения и "
            "стандартное отклонение, затем ищутся значения длиннее среднего "
            "более чем на три отклонения. Так находятся обрезанные поля "
            "справочника и, наоборот, значения со склеенным или лишним текстом."
        ),
        fix=(
            "Просмотреть найденные значения и привести их к длине, принятой в "
            "справочнике: SELECT * FROM ... ORDER BY length(поле) DESC."
        ),
        kind="text",
        mode=MODE_PER_COLUMN,
        condition=(
            "WITH s AS (SELECT avg(length({col})) AS a,\n"
            "  coalesce(stddev_pop(length({col})), 0) AS d FROM {table})\n"
            "SELECT count(*) FROM {table}, s\n"
            "WHERE {col} IS NOT NULL AND length({col}) > s.a + 3 * s.d"
        ),
    ),
    AttributeCheck(
        key="attr_numeric_outliers",
        title="Выбросы в числовых столбцах",
        summary="Числовое значение выходит за три стандартных отклонения.",
        description=(
            "Для каждого числового столбца считается среднее и стандартное "
            "отклонение, затем ищутся значения вне диапазона «среднее ± 3 "
            "отклонения». Обычно это опечатки в разрядах и нулевые значения "
            "вместо пропусков; они сильно искажают суммы и средние в сводках."
        ),
        fix=(
            "Проверить найденные значения и исправить или заменить на NULL: "
            "SELECT * FROM ... ORDER BY поле DESC LIMIT 100."
        ),
        kind="numeric",
        mode=MODE_PER_COLUMN,
        condition=(
            "WITH s AS (SELECT avg({col}) AS a,\n"
            "  coalesce(stddev_pop({col}), 0) AS d FROM {table})\n"
            "SELECT count(*) FROM {table}, s\n"
            "WHERE {col} IS NOT NULL\n"
            "  AND ({col} > s.a + 3 * s.d OR {col} < s.a - 3 * s.d)"
        ),
    ),
    AttributeCheck(
        key="attr_date_range",
        title="Даты вне разумного диапазона",
        summary="Дата раньше 1900 года или позже чем через год от текущей.",
        description=(
            "Проверка ищет значения дат и отметок времени раньше 1900 года и "
            "позже года от текущей даты. Так выглядят даты, записанные в "
            "неверном формате, и результат подстановки нулевой даты. Такие "
            "значения ломают временные фильтры и хронологию в отчётах."
        ),
        fix=(
            "Исправить даты вручную или заменить невозможные значения на NULL: "
            "UPDATE ... SET поле = NULL WHERE поле < DATE '1900-01-01'."
        ),
        kind="date",
        condition=(
            "{col} < DATE '1900-01-01' OR {col} > now() + interval '1 year'"
        ),
    ),
    AttributeCheck(
        key="attr_date_future",
        title="Даты в будущем",
        summary="Дата позже текущей.",
        description=(
            "Проверка ищет значения дат позже текущего дня (поле > "
            "current_date). Так выглядят опечатки в годе — 2027 вместо 2026 — "
            "и нулевые даты, записанные будущим числом. Проверка «Даты вне "
            "разумного диапазона» допускает даты на год вперёд, поэтому "
            "опечатки в пределах года ловит только эта. Такие записи портят "
            "хронологию в отчётах, попадают в фильтры «за период» и делают "
            "неверными сводки по годам."
        ),
        fix=(
            "Просмотреть найденные значения и исправить год вручную: "
            "SELECT * FROM ... WHERE поле > current_date ORDER BY поле."
        ),
        kind="date",
        condition="{col} > current_date",
    ),
    AttributeCheck(
        key="attr_attribute_duplicates",
        title="Дубли по атрибутам ( очень долго! )",
        summary=(
            "Полные дубли строк, дубли составного ключа, совпадения без учёта "
            "регистра и частичные вхождения."
        ),
        description=(
            "Одна проверка объединяет четыре вида дублей по атрибутам: полные "
            "дубли строк (совпадают все атрибутивные столбцы), дубли составного "
            "ключа (совпадают все текстовые столбцы), совпадения без учёта "
            "регистра и лишних пробелов («Москва» и «москва ») и частичные "
            "вхождения — когда значение целиком входит в другое значение, "
            "например «ЯмалоНенецкий автономный окру» входит в «ЯмалоНенецкий "
            "автономный округ». Для частичных вхождений показывается процент "
            "вхождения — доля длины короткого значения в длинном. Дубли "
            "завышают статистику, дают двойные подписи на карте и мешают "
            "объединять данные из разных источников. Подробный список с "
            "процентами открывается двойным щелчком по ячейке."
        ),
        fix=(
            "Просмотреть подробный список двойным щелчком по ячейке и "
            "объединить или удалить лишние записи; для совпадений без учёта "
            "регистра привести значения к единому написанию, для частичных "
            "вхождений — заменить обрезанное значение полным."
        ),
        kind="all",
        mode=MODE_DUPLICATES,
        enabled_by_default=False,
    ),
    AttributeCheck(
        key="attr_reference_values",
        title="Значения вне справочника НСИ",
        summary="Значение не входит в список допустимых значений.",
        description=(
            "Проверка сравнивает текстовые значения со списком из настроек "
            "(поле «Значения справочника НСИ» в окне «Пороги»): всё, чего в "
            "списке нет, считается ошибкой. Так ловятся опечатки и "
            "неутверждённые написания в справочных полях — названиях районов, "
            "статусах, категориях, — а также значения, пришедшие из чужого "
            "источника. Строки с пустыми значениями не считаются: за них "
            "отвечают проверки пустых значений. Пока список пуст, проверка не "
            "выполняется."
        ),
        fix=(
            "Исправить значения на утверждённые или добавить пропущенные в "
            "список: SELECT DISTINCT поле FROM ... WHERE btrim(поле) <> '' "
            "ORDER BY 1."
        ),
        kind="text",
        condition="btrim({col}) <> '' AND btrim({col}) NOT IN ({values})",
        uses_reference=True,
        enabled_by_default=False,
    ),
    AttributeCheck(
        key="attr_placeholder_values",
        title="Значения-заглушки",
        summary="Вместо NULL записано «нет данных», «-», «?» или «N/A».",
        description=(
            "Проверка ищет текстовые значения, которыми заменяют пропуск: "
            "«нет данных», «нет», «неизвестно», дефисы, вопросительный знак, "
            "«n/a», «null». Для фильтров и соединений это обычные строки, "
            "поэтому IS NULL их не находит, а группировка и сводки считают их "
            "заполненными: категория «нет данных» попадает в отчёты как "
            "настоящее значение и завышает полноту данных."
        ),
        fix=(
            "Заменить заглушки на NULL или на реальное значение: UPDATE ... SET "
            "поле = NULL WHERE btrim(поле) ~* '^(нет|неизвестно|-|n/a)$'."
        ),
        kind="text",
        condition=(
            "btrim({col}) ~* "
            "'^(нет|нет данных|нет сведений|неизвестно|-+|—|\\?|n/?a|null|none)$'"
        ),
    ),
    AttributeCheck(
        key="attr_pattern_mismatch",
        title="Значения не по шаблону",
        summary="Значение не совпадает с шаблоном из настроек.",
        description=(
            "Проверка сверяет текстовые значения с регулярными выражениями из "
            "настроек — кадастровыми номерами, ИНН, телефонами, адресами "
            "электронной почты. Шаблоны задаются в окне «Пороги», по строке на "
            "поле в виде «колонка | выражение»; вместо имени колонки можно "
            "указать *, тогда шаблон применяется ко всем текстовым столбцам. "
            "Значения не по шаблону обычно означают опечатку или лишний "
            "текст в поле и ломают формальную проверку и обмен данными. Пока "
            "шаблоны не заданы, проверка не выполняется."
        ),
        fix=(
            "Привести значения к утверждённому формату: SELECT * FROM ... "
            "WHERE поле !~ '<шаблон>' — или задать шаблон точнее, если поле "
            "допускает несколько форм записи."
        ),
        kind="text",
        condition="{col} !~ {pattern}",
        uses_pattern=True,
        enabled_by_default=False,
    ),
    AttributeCheck(
        key="attr_empty_rows",
        title="Полностью пустые строки",
        summary="В записи нет ни одного заполненного атрибутивного поля.",
        description=(
            "Проверка считает объекты, у которых все атрибутивные столбцы "
            "(все, кроме геометрического) пусты или состоят из пробелов. "
            "Такие строки остаются после неудачного импорта, удаления "
            "атрибутов или создания объекта без ввода данных: на карте это "
            "безымянный объект, в таблице — мусорная запись, а в сводках — "
            "лишний объект без категории."
        ),
        fix=(
            "Просмотреть найденные объекты на карте и заполнить или удалить "
            "их: SELECT * FROM ... WHERE все атрибутивные столбцы пусты."
        ),
        kind="all",
        mode=MODE_EMPTY_ROWS,
    ),
    AttributeCheck(
        key="attr_empty_column",
        title="Полностью пустой столбец",
        summary="В столбце нет ни одного заполненного значения.",
        description=(
            "Проверка находит атрибутивные столбцы, у которых все значения "
            "NULL: поле объявлено, но данные в него никогда не попадали — "
            "признак незавершённого импорта или поля, которое не заполняет "
            "источник. Пустой столбец занимает место в каждой строке, "
            "попадает в выгрузки и выборки пустой колонкой, а фильтры и "
            "сводки по нему всегда дают NULL. Строки пустой таблицы не "
            "считаются."
        ),
        fix=(
            "Заполнить столбец из источника или убрать его из таблицы: "
            "ALTER TABLE ... DROP COLUMN ... — если поле не нужно."
        ),
        kind="all",
        mode=MODE_PER_COLUMN,
        condition=(
            "SELECT CASE WHEN count(*) > 0 AND count({col}) = 0 THEN 1 "
            "ELSE 0 END FROM {table}"
        ),
    ),
    AttributeCheck(
        key="attr_out_of_range",
        title="Отрицательные и вне диапазона значения",
        summary="Число меньше нуля или выходит за границы из настроек.",
        description=(
            "Проверка смотрит на числовые столбцы: значения меньше нуля "
            "считаются проблемой всегда — площади, расстояния, население и "
            "коды не бывают отрицательными, а минус обычно появляется от "
            "ошибки расчёта или формата. Если для столбца задан диапазон в "
            "окне «Пороги» («Диапазоны числовых полей: колонка | мин | макс»), "
            "проверяются его границы, а не ноль: так ловятся выбросы вроде "
            "года 2062 или площади в квадратных километрах вместо метров."
        ),
        fix=(
            "Исправить значения вручную или заменить невозможные на NULL: "
            "UPDATE ... SET поле = NULL WHERE поле < 0."
        ),
        kind="numeric",
        uses_ranges=True,
    ),
    AttributeCheck(
        key="attr_invisible_chars",
        title="Невидимые символы",
        summary="В тексте есть zero-width space, BOM или мягкий перенос.",
        description=(
            "Проверка ищет невидимые символы, которые не ловит проверка "
            "управляющих: пробел нулевой ширины (U+200B), метка порядка "
            "байтов (U+FEFF) и мягкий перенос (U+00AD). Они приходят при "
            "копировании из Word, PDF и веб-страниц, глазом не видны, но "
            "ломают сравнение строк, поиск по точному значению и соединение "
            "таблиц: «Москва» с невидимым символом не равна «Москва»."
        ),
        fix=(
            "Удалить невидимые символы: UPDATE ... SET поле = "
            "regexp_replace(поле, E'[\\u200B\\uFEFF\\u00AD]', '', 'g')."
        ),
        kind="text",
        condition="{col} ~ E'[\\u200B\\uFEFF\\u00AD]'",
    ),
    AttributeCheck(
        key="attr_near_duplicates",
        title="Почти дубликаты (опечатки)",
        summary="Значения похожи по триграммам — вероятна опечатка.",
        description=(
            "Проверка ищет пары значений одного текстового столбца, у которых "
            "сходство триграмм выше порога из настроек — по умолчанию 60 %. "
            "Так находятся опечатки, которые точное сравнение не видит: "
            "«Масква» и «Москва», «ООО Ромашка» и «ООО Ромашко». Совпадения "
            "с разным регистром и пробелами по краям из сравнения исключены — "
            "для них есть отдельная проверка. Нужно расширение pg_trgm; если "
            "оно установлено, но не считает кириллицу словами (так бывает на "
            "Windows-серверах), берётся расстояние Левенштейна из "
            "fuzzystrmatch. Без обоих расширений проверка не выполняется. "
            "Проверка тяжёлая (соединение таблицы с самой собой), поэтому по "
            "умолчанию выключена."
        ),
        fix=(
            "Посмотреть пары и исправить опечатку: SELECT * FROM ... a JOIN ... "
            "b ON similarity(lower(a.поле), lower(b.поле)) > 0.6."
        ),
        kind="text",
        mode=MODE_PER_COLUMN,
        uses_similarity=True,
        enabled_by_default=False,
        condition=(
            "SELECT count(*) FROM {table} a JOIN {table} b ON a.ctid < b.ctid\n"
            "WHERE a.{col} IS NOT NULL AND b.{col} IS NOT NULL\n"
            "  AND length(btrim(a.{col})) >= 3 AND length(btrim(b.{col})) >= 3\n"
            "  AND lower(btrim(a.{col})) <> lower(btrim(b.{col}))\n"
            "  AND similarity(lower(btrim(a.{col})), lower(btrim(b.{col}))) "
            "> {similarity}"
        ),
        condition_alt=(
            "SELECT count(*) FROM {table} a JOIN {table} b ON a.ctid < b.ctid\n"
            "WHERE a.{col} IS NOT NULL AND b.{col} IS NOT NULL\n"
            "  AND length(btrim(a.{col})) BETWEEN 3 AND 255\n"
            "  AND length(btrim(b.{col})) BETWEEN 3 AND 255\n"
            "  AND lower(btrim(a.{col})) <> lower(btrim(b.{col}))\n"
            "  AND (1.0 - levenshtein(lower(btrim(a.{col})), "
            "lower(btrim(b.{col})))::numeric / greatest(length(btrim(a.{col})), "
            "length(btrim(b.{col})))) > {similarity}"
        ),
    ),
    AttributeCheck(
        key="attr_constant_column",
        title="Столбец-константа",
        summary="Во всех строках столбца одно и то же значение.",
        description=(
            "Проверка ищет столбцы, где при наличии данных во всех строках "
            "стоит одно и то же значение: категория «не указано», давление "
            "по умолчанию, копия одного поля в другое. Обычно это признак "
            "сломанного источника или ошибочного преобразования при импорте; "
            "такой столбец не несёт смысла, но попадает в сводки и путает "
            "пользователя."
        ),
        fix=(
            "Понять, почему значение одно, и заполнить поле настоящими "
            "данными или убрать его: SELECT поле, count(*) FROM ... GROUP BY 1."
        ),
        kind="all",
        mode=MODE_PER_COLUMN,
        condition=(
            "SELECT CASE WHEN count(*) > 1 AND count(DISTINCT {col}) = 1 THEN 1 "
            "ELSE 0 END FROM {table}"
        ),
    ),
    AttributeCheck(
        key="attr_date_order",
        title="Нарушен порядок дат",
        summary="Конец периода раньше начала.",
        description=(
            "Проверка сравнивает пары столбцов с датами, заданные в окне "
            "«Пороги» («Пары дат: начало | конец»), и считает строки, где "
            "дата окончания раньше даты начала. Так выглядят опечатки в "
            "годах, перепутанные местами поля и импорт из двух источников "
            "с разными форматами дат. Пока пары не заданы, проверка не "
            "выполняется."
        ),
        fix=(
            "Поменять даты местами или исправить ошибочную: SELECT * FROM ... "
            "WHERE конец < начало."
        ),
        kind="all",
        uses_pairs=True,
    ),
]


# Проверки уровня самой базы PostgreSQL: индексы, последовательности, vacuum.
# Они не касаются геометрии и работают по каталогу, поэтому выполняются
# мгновенно и годятся для любой таблицы, не только пространственной.
POSTGRES_CHECKS: List[QualityCheck] = [
    QualityCheck(
        key="pg_invalid_indexes",
        title="Невалидные индексы",
        summary="В таблице есть индекс с признаком indisvalid = false.",
        description=(
            "Индекс невалиден, если CREATE INDEX CONCURRENTLY был прерван или "
            "упал: в каталоге такая запись остаётся, но планировщик её не "
            "использует. Вставка продолжает платить за обслуживание индекса, а "
            "поиск по нему идёт полным перебором: таблица растёт, запросы "
            "замедляются без пользы от индекса. Проверка смотрит на "
            "pg_index.indisvalid и не читает данные."
        ),
        fix=(
            "Пересоздать индекс без блокировки: DROP INDEX CONCURRENTLY "
            "<индекс>; CREATE INDEX CONCURRENTLY ... USING gist (geom)."
        ),
        from_catalog=True,
        catalog_sql=(
            "SELECT CASE WHEN EXISTS (\n  SELECT 1 FROM pg_catalog.pg_index i \n  JOIN pg_catalog.pg_class c ON c.oid = i.indrelid \n  JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace \n  WHERE n.nspname = {schema_lit} AND c.relname = {name_lit} \n    AND NOT i.indisvalid\n) THEN 1 ELSE 0 END"
        ),
    ),
    QualityCheck(
        key="pg_sequence_lag",
        title="Последовательность отстаёт от max()",
        summary="Последнее значение sequence меньше максимума в столбце.",
        description=(
            "Проверка сравнивает last_value связанной последовательности с "
            "максимумом столбца, к которому она привязана (serial, identity). "
            "Если последовательность отстаёт, следующий INSERT упадёт на "
            "конфликте ключа. Так бывает после COPY и восстановления дампа, когда "
            "данные пришли с явными идентификаторами, а последовательность не "
            "двигали. Проверка работает по каталогу, данные не изменяются."
        ),
        fix=(
            "Подтянуть последовательность к данным: SELECT "
            "setval('<последовательность>', (SELECT max(<столбец>) FROM "
            "<таблица>))."
        ),
        from_catalog=True,
        catalog_sql=(
            "SELECT CASE WHEN EXISTS (\n  SELECT 1 FROM pg_catalog.pg_class seq \n  JOIN pg_catalog.pg_namespace sn ON sn.oid = seq.relnamespace \n  JOIN pg_catalog.pg_depend d \n    ON d.objid = seq.oid \n    AND d.classid = 'pg_catalog.pg_class'::regclass \n    AND d.refclassid = 'pg_catalog.pg_class'::regclass \n  JOIN pg_catalog.pg_class c ON c.oid = d.refobjid \n  JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace \n  JOIN pg_catalog.pg_attribute a \n    ON a.attrelid = c.oid AND a.attnum = d.refobjsubid \n  JOIN pg_catalog.pg_sequences s \n    ON s.schemaname = sn.nspname AND s.sequencename = seq.relname \n  WHERE n.nspname = {schema_lit} AND c.relname = {name_lit} \n    AND s.last_value < COALESCE((xpath('/row/v/text()', \n      query_to_xml(format('SELECT max(%I) AS v FROM %I.%I', \n        a.attname, n.nspname, c.relname), true, true, '')))[1]::text::bigint, 0)\n) THEN 1 ELSE 0 END"
        ),
    ),
    QualityCheck(
        key="pg_no_autovacuum",
        title="Autovacuum отключён или не работал",
        summary="Вакуума не было дольше порога или он запрещён опциями таблицы.",
        description=(
            "Проверка ищет таблицы, у которых autovacuum выключен через "
            "reloptions (autovacuum_enabled=false) или у которых есть мёртвые строки "
            "и нет вакуума дольше порога из настроек — по умолчанию 7 дней. "
            "Свежая таблица без мёртвых строк не считается проблемой. Без "
            "очистки мёртвые строки остаются в страницах: таблица пухнет, карта и "
            "выборки читают лишние страницы, а проверки качества идут дольше. "
            "Сведения берутся из pg_stat_user_tables."
        ),
        fix=(
            "Включить autovacuum для таблицы: ALTER TABLE ... SET "
            "(autovacuum_enabled = true) и выполнить VACUUM (ANALYZE) ...; при "
            "сильном раздутии — VACUUM FULL или pg_repack."
        ),
        from_catalog=True,
        catalog_sql=(
            "SELECT CASE WHEN EXISTS (\n  SELECT 1 FROM pg_catalog.pg_class c \n  JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace \n  LEFT JOIN pg_catalog.pg_stat_user_tables s ON s.relid = c.oid \n  WHERE n.nspname = {schema_lit} AND c.relname = {name_lit}\n    AND (coalesce(c.reloptions, ARRAY[]::text[]) @> \n        ARRAY['autovacuum_enabled=false'] \n      OR (s.n_dead_tup > 0 AND coalesce(now() - \n        greatest(s.last_autovacuum, s.last_vacuum), \n        interval '1000 days') > make_interval(days => {vacuum_days})))\n) THEN 1 ELSE 0 END"
        ),
    ),
    QualityCheck(
        key="pg_no_cluster_gist",
        title="Нет CLUSTER по GiST",
        summary="Таблица не кластеризована по пространственному индексу.",
        description=(
            "Проверка ищет таблицы с GiST-индексом по геометрии, который не "
            "помечен как кластерный (pg_index.indisclustered). После CLUSTER строки "
            "лежат в порядке индекса, и выборка по рамке читает несколько страниц "
            "подряд вместо сотен разбросанных: отрисовка карты и фильтры по bbox "
            "идут заметно быстрее. Признак сбрасывается после VACUUM FULL и "
            "пересоздания таблицы."
        ),
        fix=(
            "Кластеризовать таблицу по индексу: CLUSTER <схема>.<таблица> "
            "USING <gist-индекс>; на большой таблице без блокировки — pg_repack "
            "--table ... --order-by geom."
        ),
        from_catalog=True,
        catalog_sql=(
            "SELECT CASE WHEN EXISTS (\n  SELECT 1 FROM pg_catalog.pg_index i \n  JOIN pg_catalog.pg_class ic ON ic.oid = i.indexrelid \n  JOIN pg_catalog.pg_am am ON am.oid = ic.relam \n  JOIN pg_catalog.pg_class c ON c.oid = i.indrelid \n  JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace \n  WHERE n.nspname = {schema_lit} AND c.relname = {name_lit} \n    AND am.amname = 'gist' AND NOT i.indisclustered\n) THEN 1 ELSE 0 END"
        ),
    ),
    QualityCheck(
        key="pg_index_bloat",
        title="Раздутые индексы",
        summary="Индексы по размеру превышают порог от объёма данных.",
        description=(
            "Проверка сравнивает размер каждого индекса с объёмом данных "
            "таблицы (pg_relation_size) и помечает индексы больше порога из "
            "настроек — по умолчанию 100 % от данных. Таблицы меньше 1 МБ "
            "пропускаются: на них индекс всегда больше самих данных. Индексы растут от частых "
            "UPDATE и DELETE: освободившееся место не возвращается, и каждый поиск "
            "читает пустые страницы. Оценка по размеру не требует расширения "
            "pgstattuple; точную карту листьев даёт SELECT * FROM "
            "pgstatindex('<индекс>') из pgstattuple."
        ),
        fix=(
            "Пересоздать индекс без блокировки: REINDEX INDEX CONCURRENTLY "
            "<индекс> или pg_repack --table ... ."
        ),
        from_catalog=True,
        catalog_sql=(
            "SELECT CASE WHEN EXISTS (\n  SELECT 1 FROM pg_catalog.pg_index i \n  JOIN pg_catalog.pg_class c ON c.oid = i.indrelid \n  JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace \n  WHERE n.nspname = {schema_lit} AND c.relname = {name_lit} \n    AND pg_relation_size(i.indrelid) > {index_bloat_min_bytes} \n    AND pg_relation_size(i.indexrelid) * 100 > \n        pg_relation_size(i.indrelid) * {index_bloat_ratio}\n) THEN 1 ELSE 0 END"
        ),
    ),
    QualityCheck(
        key="no_primary_key",
        title="Нет первичного ключа",
        summary="У таблицы нет ограничения PRIMARY KEY.",
        description=(
            "Каталог показывает, что первичного ключа нет. Такую таблицу нельзя "
            "корректно редактировать в QGIS: слой открывается только на чтение, "
            "потому что редактору нечем однозначно указать строку. Кроме того, "
            "ничто не мешает появлению полных дублей. Проверка мгновенная, "
            "данные не читаются."
        ),
        fix=(
            "Добавить первичный ключ: ALTER TABLE ... ADD PRIMARY KEY (id) или "
            "создать столбец-идентификатор (GENERATED ALWAYS AS IDENTITY)."
        ),
        from_catalog=True,
        catalog_sql=(
            "SELECT CASE WHEN EXISTS ("
            "  SELECT 1 FROM pg_catalog.pg_class c "
            "  JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace "
            "  WHERE n.nspname = {schema_lit} AND c.relname = {name_lit} "
            "    AND NOT EXISTS ("
            "      SELECT 1 FROM pg_catalog.pg_index i "
            "      WHERE i.indrelid = c.oid AND i.indisprimary"
            "    )"
            ") THEN 1 ELSE 0 END"
        ),
    ),
    QualityCheck(
        key="pg_unlogged",
        title="UNLOGGED-таблица",
        summary="Таблица создана как UNLOGGED — теряется при сбое сервера.",
        description=(
            "Проверка ищет таблицы с pg_class.relpersistence = 'u'. В UNLOGGED-таблицу "
            "не пишется журнал WAL: вставка идёт быстрее, но при аварийном завершении "
            "сервера PostgreSQL очищает такую таблицу, а потоковая репликация её не "
            "переносит. Для рабочего слоя это потеря данных, поэтому UNLOGGED годятся "
            "только для временных копий и кэша."
        ),
        fix=(
            "Перевести в обычную таблицу: ALTER TABLE <схема>.<таблица> SET LOGGED — "
            "переписывает таблицу и блокирует запись на время операции."
        ),
        from_catalog=True,
        catalog_sql=(
            "SELECT CASE WHEN EXISTS (\n  SELECT 1 FROM pg_catalog.pg_class c \n  JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace \n  WHERE n.nspname = {schema_lit} AND c.relname = {name_lit} \n    AND c.relpersistence = 'u'\n) THEN 1 ELSE 0 END"
        ),
    ),
    QualityCheck(
        key="pg_unused_indexes",
        title="Неиспользуемые индексы",
        summary="Индекс ни разу не использовался (idx_scan = 0).",
        description=(
            "Проверка смотрит в pg_stat_user_indexes: индекс с idx_scan = 0 с момента "
            "сброса статистики никем не читался. Каждая вставка, обновление и удаление "
            "поддерживает такой индекс, он занимает место и замедляет запись, а поиск "
            "его не использует. Индексы, поддерживающие ограничения PRIMARY KEY и "
            "UNIQUE, из проверки исключены. Если статистика сбрасывалась недавно "
            "(pg_stat_reset), ноль может быть временным — проверьте на периоде работы."
        ),
        fix=(
            "Удалить индекс без блокировки: DROP INDEX CONCURRENTLY <схема>.<индекс>."
        ),
        from_catalog=True,
        catalog_sql=(
            "SELECT CASE WHEN EXISTS (\n  SELECT 1 FROM pg_catalog.pg_stat_user_indexes s \n  JOIN pg_catalog.pg_class c ON c.oid = s.relid \n  JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace \n  WHERE n.nspname = {schema_lit} AND c.relname = {name_lit} \n    AND s.idx_scan = 0 \n    AND NOT EXISTS (\n      SELECT 1 FROM pg_catalog.pg_constraint con \n      WHERE con.conindid = s.indexrelid\n    )\n) THEN 1 ELSE 0 END"
        ),
    ),
    QualityCheck(
        key="pg_duplicate_indexes",
        title="Дублирующиеся индексы",
        summary="Два индекса построены на одинаковых столбцах.",
        description=(
            "Проверка сравнивает pg_index: если у двух индексов одной таблицы совпадают "
            "столбцы (indkey) и классы операторов (indclass), это дубликаты. Планировщик "
            "использует только один из них, а место и нагрузку на запись платят оба. "
            "Обычно так остаётся после ручного CREATE INDEX по уже проиндексированному "
            "столбцу или после смены типа индекса."
        ),
        fix=(
            "Оставить один индекс, остальные удалить: DROP INDEX CONCURRENTLY <лишний>."
        ),
        from_catalog=True,
        catalog_sql=(
            "SELECT CASE WHEN EXISTS (\n  SELECT 1 FROM pg_catalog.pg_index a \n  JOIN pg_catalog.pg_index b \n    ON a.indrelid = b.indrelid \n   AND a.indexrelid < b.indexrelid \n   AND a.indkey = b.indkey \n   AND a.indclass = b.indclass \n  JOIN pg_catalog.pg_class c ON c.oid = a.indrelid \n  JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace \n  WHERE n.nspname = {schema_lit} AND c.relname = {name_lit}\n) THEN 1 ELSE 0 END"
        ),
    ),
    QualityCheck(
        key="pg_old_postgis",
        title="Устаревший PostGIS",
        summary="Версия PostGIS ниже 3.4.",
        description=(
            "Проверка сверяет версию расширения из pg_extension.extversion с 3.4. "
            "Старые версии не получают исправлений ошибок и уязвимостей, а часть функций "
            "недоступна: ST_IsValidData, ST_CoverageInvalidEdges, ускоренные агрегации. "
            "Проверка показывается только для таблиц с геометрией; если PostGIS в базе не "
            "установлен, проблемой не считается."
        ),
        fix=(
            "Обновить расширение: ALTER EXTENSION postgis UPDATE TO '<версия>'."
        ),
        from_catalog=True,
        catalog_sql=(
            "SELECT CASE WHEN EXISTS (\n  SELECT 1 FROM pg_catalog.pg_extension e \n  WHERE e.extname = 'postgis' \n    AND string_to_array(\n          substring(e.extversion from '^[0-9]+\\.[0-9]+'), '.')::int[] < ARRAY[3, 4]\n) AND EXISTS (\n  SELECT 1 FROM pg_catalog.pg_attribute a \n  JOIN pg_catalog.pg_class c ON c.oid = a.attrelid \n  JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace \n  JOIN pg_catalog.pg_type t ON t.oid = a.atttypid \n  WHERE n.nspname = {schema_lit} AND c.relname = {name_lit} \n    AND a.attnum > 0 AND NOT a.attisdropped \n    AND t.typname IN ('geometry', 'geography')\n) THEN 1 ELSE 0 END"
        ),
    ),
    QualityCheck(
        key="pg_long_transactions",
        title="Долгие транзакции",
        summary="Транзакция держит блокировку таблицы дольше порога.",
        description=(
            "Проверка связана pg_stat_activity и pg_locks: ищет транзакцию, у которой "
            "xact_start старше порога из настроек — по умолчанию 5 минут, — и которая "
            "держит блокировку этой таблицы. Долгая транзакция не даёт VACUUM очистить "
            "мёртвые строки, блокирует ALTER TABLE и правку слоя в QGIS, и таблица пухнет "
            "на глазах. Даже простаивающая транзакция (idle in transaction) держит "
            "блокировки до конца."
        ),
        fix=(
            "Найти и завершить сессию: SELECT pg_terminate_backend(pid) FROM "
            "pg_stat_activity WHERE pid = <pid>, — или дождаться конца транзакции."
        ),
        from_catalog=True,
        catalog_sql=(
            "SELECT CASE WHEN EXISTS (\n  SELECT 1 FROM pg_catalog.pg_stat_activity a \n  JOIN pg_catalog.pg_locks l ON l.pid = a.pid \n  JOIN pg_catalog.pg_class c ON c.oid = l.relation \n  JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace \n  WHERE n.nspname = {schema_lit} AND c.relname = {name_lit} \n    AND a.pid <> pg_backend_pid() \n    AND a.xact_start IS NOT NULL \n    AND now() - a.xact_start > make_interval(mins => {long_tx_minutes})\n) THEN 1 ELSE 0 END"
        ),
    ),
]



# Сначала мгновенные проверки по каталогу, затем проход по данным таблицы:
# так пользователь получает быстрые ответы, не дожидаясь тяжёлых запросов.
QUALITY_CHECKS.sort(key=lambda check: 0 if check.from_catalog else 1)


def row_key(table: SpatialTable) -> str:
    """Ключ строки результатов: схема, таблица и столбец геометрии.

    У одной таблицы бывает несколько геометрических столбцов, и тогда
    full_name совпадает у двух строк, из-за чего результаты попадали только
    в последнюю.
    """

    return table.full_name + " | " + (table.geom_column or "")


def check_by_key(key: str):
    """Найти проверку (пространственную или атрибутивную) по её ключу."""

    for check in QUALITY_CHECKS:
        if check.key == key:
            return check
    for check in ATTRIBUTE_CHECKS:
        if check.key == key:
            return check
    for check in POSTGRES_CHECKS:
        if check.key == key:
            return check
    return None


def _sql_literal(value: str) -> str:
    """Строковый литерал SQL с экранированием кавычек."""

    return "'" + str(value).replace("'", "''") + "'"


def build_catalog_sql(
    check: QualityCheck,
    table: SpatialTable,
    thresholds: Optional[dict] = None,
) -> Optional[str]:
    """Собрать запрос проверки по каталогу; None — проверка не применима."""

    template = check.catalog_sql
    if not template:
        return None
    if thresholds is None:
        thresholds = load_thresholds()
    return template.format(
        schema_lit=_sql_literal(table.schema),
        name_lit=_sql_literal(table.name),
        geom_lit=_sql_literal(table.geom_column or "geom"),
        stale_days=int(thresholds.get("stale_days", 30)),
        dead_ratio=int(thresholds.get("dead_tuple_ratio", 20)),
        vacuum_days=int(thresholds.get("vacuum_days", 7)),
        index_bloat_ratio=int(thresholds.get("index_bloat_ratio", 100)),
        index_bloat_min_bytes=int(
            thresholds.get("index_bloat_min_bytes", 1048576)
        ),
        long_tx_minutes=int(thresholds.get("long_tx_minutes", 5)),
    )


def build_sql(
    check: QualityCheck,
    table: SpatialTable,
    thresholds: Optional[dict] = None,
) -> Optional[str]:
    """Собрать SQL проверки для таблицы; None — проверка не применима."""

    if check.from_catalog:
        return build_catalog_sql(check, table, thresholds)
    geometry_type = (table.geom_type or "").upper()
    if check.needs_type and geometry_type not in KNOWN_GEOMETRY_TYPES:
        return None
    if check.needs_srid and not table.srid:
        return None
    if check.only_geographic and table.srid != 4326:
        return None
    template = check.sql
    if check.sql_geographic and table.srid == 4326:
        template = check.sql_geographic
    if not template:
        return None
    geom = quote_ident(table.geom_column or "geom") + "::geometry"
    if thresholds is None:
        thresholds = load_thresholds()
    return template.format(
        table=table.qualified,
        geom=geom,
        geom_col=quote_ident(table.geom_column or "geom"),
        type=geometry_type,
        srid=int(table.srid or 0),
        max_points=int(thresholds.get("max_points", 10000)),
        min_area=float(thresholds.get("min_area", 1.0)),
        min_area_geographic=float(thresholds.get("min_area_geographic", 1.0)),
        min_length=float(thresholds.get("min_length", 1.0)),
        min_length_geographic=float(thresholds.get("min_length_geographic", 1.0)),
        max_parts=int(thresholds.get("max_parts", 1000)),
        max_bytes=int(thresholds.get("max_bytes", 1000000)),
        overlap_tolerance=float(thresholds.get("overlap_tolerance", 1.0)),
        overlap_tolerance_geographic=float(
            thresholds.get("overlap_tolerance_geographic", 1.0)
        ),
        sliver_area=float(thresholds.get("sliver_area", 1.0)),
        sliver_area_geographic=float(
            thresholds.get("sliver_area_geographic", 100.0)
        ),
        spread_parts=int(thresholds.get("spread_parts", 100000)),
        spread_parts_geographic=int(
            thresholds.get("spread_parts_geographic", 100000)
        ),
        outlier_sigma=float(thresholds.get("outlier_sigma", 3)),
        max_holes=int(thresholds.get("max_holes", 10)),
    )


def build_filter(
    check: QualityCheck,
    table: SpatialTable,
    thresholds: Optional[dict] = None,
) -> Optional[str]:
    """Собрать WHERE-условие проверки для выделения объектов на слое QGIS.

    Возвращает None, если проверка не даёт отобрать конкретные объекты
    (проблема в самой таблице, а не в строках).

    Raises:
        RuntimeError: если для проверки не удалось построить условие.
    """

    if check.key == CHECK_MISSING_INDEX:
        return None

    template = check.filter_sql
    if template and check.filter_sql_geographic and table.srid == 4326:
        template = check.filter_sql_geographic
    if template:
        sql = build_sql(check, table, thresholds)
        if sql is None:
            return None
        if thresholds is None:
            thresholds = load_thresholds()
        geom = quote_ident(table.geom_column or "geom") + "::geometry"
        return template.format(
            table=table.qualified,
            geom=geom,
            geom_col=quote_ident(table.geom_column or "geom"),
            type=(table.geom_type or "").upper(),
            srid=int(table.srid or 0),
            max_points=int(thresholds.get("max_points", 10000)),
            min_area=float(thresholds.get("min_area", 1.0)),
            min_area_geographic=float(thresholds.get("min_area_geographic", 1.0)),
            min_length=float(thresholds.get("min_length", 1.0)),
            min_length_geographic=float(
                thresholds.get("min_length_geographic", 1.0)
            ),
            max_parts=int(thresholds.get("max_parts", 1000)),
            max_bytes=int(thresholds.get("max_bytes", 1000000)),
            overlap_tolerance=float(thresholds.get("overlap_tolerance", 1.0)),
            overlap_tolerance_geographic=float(
                thresholds.get("overlap_tolerance_geographic", 1.0)
            ),
            sliver_area=float(thresholds.get("sliver_area", 1.0)),
            sliver_area_geographic=float(
                thresholds.get("sliver_area_geographic", 100.0)
            ),
            spread_parts=int(thresholds.get("spread_parts", 100000)),
            spread_parts_geographic=int(
                thresholds.get("spread_parts_geographic", 100000)
            ),
            outlier_sigma=float(thresholds.get("outlier_sigma", 3)),
            max_holes=int(thresholds.get("max_holes", 10)),
        )

    if check.from_catalog:
        return None

    sql = build_sql(check, table, thresholds)
    if sql is None:
        return None
    match = re.search(r"(?is)\bWHERE\b\s+(.+)$", sql)
    if match is None:
        # Проверка считает по группировке или соединению таблицы с самой
        # собой — выделить объекты по её запросу нельзя.
        raise RuntimeError(
            tr("Проверка не выделяет объекты на карте") + ": " + tr(check.title)
        )
    return match.group(1).strip()


def run_check(
    db,
    table: SpatialTable,
    check: QualityCheck,
    thresholds: Optional[dict] = None,
) -> Optional[int]:
    """Выполнить проверку для таблицы и вернуть число проблемных объектов.

    Возвращает None, если проверка к таблице не применима, и поднимает
    RuntimeError с текстом ошибки PostGIS, если запрос не выполнился.
    """

    if check.key == CHECK_MISSING_INDEX:
        return 0 if table.has_spatial_index else 1
    sql = build_sql(check, table, thresholds)
    if sql is None:
        return None
    query = QSqlQuery(db)
    if not query.exec(sql):
        raise RuntimeError(query.lastError().text() or tr("Ошибка запроса"))
    if not query.next():
        return 0
    try:
        return int(query.value(0) or 0)
    except (TypeError, ValueError):
        return 0


COLUMN_SQL = (
    "SELECT a.attname, t.typname "
    "FROM pg_catalog.pg_attribute a "
    "JOIN pg_catalog.pg_class c ON c.oid = a.attrelid "
    "JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace "
    "JOIN pg_catalog.pg_type t ON t.oid = a.atttypid "
    "WHERE n.nspname = ? AND c.relname = ? AND a.attnum > 0 AND NOT a.attisdropped "
    "  AND NOT EXISTS ("
    "    SELECT 1 FROM pg_catalog.pg_index i "
    "    WHERE i.indrelid = c.oid AND i.indisprimary "
    "      AND a.attnum = ANY (i.indkey)"
    "  ) "
    "ORDER BY a.attnum"
)

TEXT_TYPES = (
    "varchar",
    "bpchar",
    "text",
    "citext",
    "name",
    "char",
)

NUMERIC_TYPES = (
    "int2",
    "int4",
    "int8",
    "numeric",
    "float4",
    "float8",
    "money",
)

DATE_TYPES = ("date", "timestamp", "timestamptz")

# Служебные типы PostGIS: проверять их как атрибуты не имеет смысла.
SPATIAL_TYPES = ("geometry", "geography", "raster", "box2d", "box3d")


def column_kind(type_name: str) -> Optional[str]:
    """Отнести тип PostgreSQL к текстовым, числовым или датам."""

    name = (type_name or "").lower()
    if name in TEXT_TYPES:
        return "text"
    if name in NUMERIC_TYPES:
        return "numeric"
    if name in DATE_TYPES:
        return "date"
    return None


def fetch_attribute_columns(db, table: SpatialTable) -> List[Tuple[str, str]]:
    """Вернуть атрибутивные столбцы таблицы и их вид: (имя, вид)."""

    query = QSqlQuery(db)
    query.prepare(COLUMN_SQL)
    query.addBindValue(table.schema)
    query.addBindValue(table.name)
    columns: List[Tuple[str, str]] = []
    if not query.exec():
        return columns
    while query.next():
        name = str(query.value(0) or "")
        type_name = str(query.value(1) or "")
        if not name or type_name.lower() in SPATIAL_TYPES:
            continue
        kind = column_kind(type_name)
        if kind:
            columns.append((name, kind))
    return columns


DUPLICATE_CATEGORY_FULL = "full"
DUPLICATE_CATEGORY_KEY = "key"
DUPLICATE_CATEGORY_CASE = "case"
DUPLICATE_CATEGORY_PARTIAL = "partial"

# Ограничение на число пар частичных вхождений: проверка не должна
# превращаться в декартово произведение на большой таблице.
PARTIAL_PAIR_LIMIT = 10000
DETAIL_LIMIT = 500


def _text_columns(columns: Sequence[Tuple[str, str]]) -> List[str]:
    """Текстовые столбцы из списка атрибутивных."""

    return [name for name, kind in columns if kind == "text"]


# Шаблоны веток проверки дублей. В них подставляются только категория и
# идентификаторы, прошедшие quote_ident; значения пользователя в запрос
# попадают исключительно связанными параметрами.
# Счётчик проблем по готовой UNION-ветке: подставляется только она сама.
COUNT_DUPLICATES_SQL = "SELECT count(*) FROM ({union}) AS d"

DUPLICATE_GROUP_SQL = (
    "(SELECT '{category}' AS category, "
    "concat_ws(' | ', {group})::text AS a, "
    "'×' || count(*)::text AS b, "
    "NULL::numeric AS percent FROM {target} GROUP BY {group} "
    "HAVING count(*) > 1)"
)

DUPLICATE_CASE_SQL = (
    "(SELECT '{category}' AS category, "
    "lower(regexp_replace(btrim({column}), '\\s+', ' ', 'g'))::text AS a, "
    "string_agg(DISTINCT {column}::text, ' | ') AS b, "
    "NULL::numeric AS percent "
    "FROM {target} WHERE {column} IS NOT NULL "
    "GROUP BY 2 HAVING count(DISTINCT {column}) > 1)"
)

DUPLICATE_PARTIAL_SQL = (
    "(SELECT DISTINCT '{category}' AS category, btrim(a.{column})::text AS a, "
    "btrim(b.{column})::text AS b, "
    "round(100.0 * length(btrim(a.{column})) "
    "  / NULLIF(length(btrim(b.{column})), 0), 1) AS percent "
    "FROM {target} a JOIN {target} b "
    "ON position(btrim(a.{column}) IN btrim(b.{column})) > 0 "
    "AND btrim(a.{column}) <> btrim(b.{column}) "
    "AND length(btrim(a.{column})) >= 3 "
    "LIMIT {limit})"
)


def duplicates_union_sql(
    table: SpatialTable,
    columns: Sequence[Tuple[str, str]],
) -> str:
    """SQL со всеми видами дублей по атрибутам: четыре ветки UNION ALL.

    Каждая ветка возвращает строку (category, a, b, percent): полные дубли
    строк, дубли составного ключа из текстовых столбцов, совпадения без учёта
    регистра и лишних пробелов и частичные вхождения с процентом вхождения
    короткого значения в длинное.
    """

    target = table.qualified
    names = [name for name, _kind in columns]
    quoted = [quote_ident(name) for name in names]
    parts: List[str] = []

    if quoted:
        group = ", ".join(quoted)
        parts.append(
            render_sql(
                DUPLICATE_GROUP_SQL,
                category=DUPLICATE_CATEGORY_FULL,
                group=group,
                target=target,
            )
        )

    text = _text_columns(columns)
    if text:
        group = ", ".join(quote_ident(name) for name in text)
        parts.append(
            render_sql(
                DUPLICATE_GROUP_SQL,
                category=DUPLICATE_CATEGORY_KEY,
                group=group,
                target=target,
            )
        )
        for name in text:
            column = quote_ident(name)
            parts.append(
                render_sql(
                    DUPLICATE_CASE_SQL,
                    category=DUPLICATE_CATEGORY_CASE,
                    column=column,
                    target=target,
                )
            )
            parts.append(
                render_sql(
                    DUPLICATE_PARTIAL_SQL,
                    category=DUPLICATE_CATEGORY_PARTIAL,
                    column=column,
                    target=target,
                    limit=PARTIAL_PAIR_LIMIT,
                )
            )

    return "\nUNION ALL\n".join(parts)


def duplicate_details(
    db,
    table: SpatialTable,
    columns: Sequence[Tuple[str, str]],
    limit: int = DETAIL_LIMIT,
) -> List[Tuple[str, str, str, object]]:
    """Подробный список дублей: (вид, значение, совпадение, процент)."""

    union = duplicates_union_sql(table, columns)
    if not union:
        return []
    query = QSqlQuery(db)
    sql = "SELECT category, a, b, percent FROM ({union}) AS d LIMIT ?".format(  # nosec B608 - только кавыченные идентификаторы и константы
        union=union
    )
    query.prepare(sql)
    query.addBindValue(int(limit))
    if not query.exec():
        raise RuntimeError(query_error(query, table.full_name))
    rows: List[Tuple[str, str, str, object]] = []
    while query.next():
        percent = query.value(3)
        rows.append(
            (
                str(query.value(0) or ""),
                str(query.value(1) or ""),
                str(query.value(2) or ""),
                None if percent is None else float(percent),
            )
        )
    return rows



def build_attribute_sql(
    check: AttributeCheck,
    table: SpatialTable,
    columns: Sequence[Tuple[str, str]],
    reference: Optional[Sequence[str]] = None,
    patterns: Optional[dict] = None,
    ranges: Optional[dict] = None,
    pairs: Optional[Sequence[Tuple[str, str]]] = None,
    thresholds: Optional[dict] = None,
    similarity_kind: str = "",
) -> Optional[str]:
    """Собрать SQL проверки атрибутов; None — проверка не применима."""

    usable = [
        (name, kind)
        for name, kind in columns
        if check.kind == "all" or kind == check.kind
    ]
    if not usable:
        return None

    if check.uses_ranges:
        if ranges is None:
            ranges = load_field_ranges()
        wildcard = ranges.get("*")
        conditions = []
        for name, _kind in usable:
            limits = ranges.get(name) or wildcard
            if limits and (limits[0] is not None or limits[1] is not None):
                tests = []
                if limits[0] is not None:
                    tests.append("{c} < {lim}".format(
                        c=quote_ident(name), lim=float(limits[0])
                    ))
                if limits[1] is not None:
                    tests.append("{c} > {lim}".format(
                        c=quote_ident(name), lim=float(limits[1])
                    ))
                conditions.append("({})".format(" OR ".join(tests)))
            else:
                conditions.append("{c} < 0".format(c=quote_ident(name)))
        if not conditions:
            return None
        return (
            "SELECT count(*) FROM {table} WHERE "  # nosec B608 - только кавыченные идентификаторы и константы
            + " OR ".join(conditions)
        ).format(table=table.qualified)

    if check.uses_pairs:
        if pairs is None:
            pairs = load_date_pairs()
        known = {name for name, _kind in columns}
        conditions = []
        for start, end in pairs:
            if start in known and end in known:
                conditions.append(
                    "({s} IS NOT NULL AND {e} IS NOT NULL AND {e} < {s})".format(
                        s=quote_ident(start), e=quote_ident(end)
                    )
                )
        if not conditions:
            return None
        return (
            "SELECT count(*) FROM {table} WHERE "  # nosec B608 - только кавыченные идентификаторы и константы
            + " OR ".join(conditions)
        ).format(table=table.qualified)

    similarity_sql = "0.6"
    if check.uses_similarity:
        if thresholds is None:
            thresholds = load_thresholds()
        percent = int(thresholds.get("similarity_percent", 60))
        similarity_sql = "{:.2f}".format(max(1, min(100, percent)) / 100.0)

    values_sql = ""
    if check.uses_reference:
        if reference is None:
            reference = load_reference_values()
        if not reference:
            return None
        values_sql = ", ".join(_sql_literal(value) for value in reference)

    if check.uses_pattern:
        if patterns is None:
            patterns = load_field_patterns()
        if not patterns:
            return None
        wildcard = patterns.get("*")
        usable = [
            (name, kind)
            for name, kind in usable
            if patterns.get(name) or wildcard
        ]
        if not usable:
            return None

    def render(template: str, column: str) -> str:
        # Шаблон выражения и список справочника подставляются текстом до
        # format(): фигурные скобки в регулярном выражении экранируются.
        text = template.replace("{values}", values_sql.replace("{", "{{").replace("}", "}}"))
        if check.uses_pattern:
            pattern = (patterns or {}).get(column) or (patterns or {}).get("*", "")
            literal = _sql_literal(pattern).replace("{", "{{").replace("}", "}}")
            text = text.replace("{pattern}", literal)
        if check.uses_similarity:
            text = text.replace("{similarity}", similarity_sql)
        return text.format(
            col=quote_ident(column),
            table=table.qualified,
        )

    if check.mode == MODE_GROUP:
        names = ", ".join(quote_ident(name) for name, _kind in usable)
        return (
            "SELECT COALESCE(sum(n - 1), 0) FROM (\n"  # nosec B608 - только кавыченные идентификаторы и константы
            "  SELECT count(*) AS n FROM {table}\n"
            "  GROUP BY {columns} HAVING count(*) > 1\n"
            ") AS duplicates"
        ).format(table=table.qualified, columns=names)

    if check.mode == MODE_DUPLICATES:
        union = duplicates_union_sql(table, usable)
        if not union:
            return None
        return render_sql(COUNT_DUPLICATES_SQL, union=union)

    template = check.condition
    if (
        check.uses_similarity
        and similarity_kind == "levenshtein"
        and check.condition_alt
    ):
        template = check.condition_alt

    if check.mode == MODE_PER_COLUMN:
        parts = [
            "(" + render(template, name) + ")" for name, _kind in usable
        ]
        # Каждый блок считает одно число, поэтому колонка результата получает
        # общее имя c — иначе sum() не к чему привязать.
        return (
            "SELECT COALESCE(sum(c), 0) FROM ("  # nosec B608 - только кавыченные идентификаторы и константы
            + " UNION ALL ".join(parts)
            + ") AS parts(c)"
        )

    if check.mode == MODE_EMPTY_ROWS:
        # Строка пуста, если НИ ОДНО атрибутивное поле не заполнено: пустая
        # строка и NULL считаются одинаково, числа и даты приводятся к тексту
        # явно, чтобы btrim работал для любого типа.
        filled = " OR ".join(
            "({c} IS NOT NULL AND btrim({c}::text) <> '')".format(
                c=quote_ident(name)
            )
            for name, _kind in usable
        )
        return (
            "SELECT count(*) FROM {table} WHERE NOT ("  # nosec B608 - только кавыченные идентификаторы и константы
            + filled
            + ")"
        ).format(table=table.qualified)

    conditions = " OR ".join(
        "(" + render(template, name) + ")" for name, _kind in usable
    )
    return "SELECT count(*) FROM {table} WHERE {conditions}".format(  # nosec B608 - только кавыченные идентификаторы и константы
        table=table.qualified,
        conditions=conditions,
    )


def has_extension(db, name: str) -> bool:
    """Установлено ли расширение в текущей базе.

    Запрос — константа, имя расширения передаётся связанным параметром.
    """

    query = QSqlQuery(db)
    if not query.prepare(
        "SELECT 1 FROM pg_catalog.pg_extension WHERE extname = ?"
    ):
        return False
    query.addBindValue(str(name))
    if not query.exec():
        return False
    return bool(query.next())


def similarity_mode(db) -> str:
    """Чем сравнивать строки: триграммами pg_trgm или расстоянием Левенштейна.

    На Windows pg_trgm не считает кириллицу словами и возвращает пустые
    триграммы, тогда similarity всегда 0. В этом случае берём levenshtein
    из fuzzystrmatch. Пустая строка — ни одного расширения не установлено.
    """

    if has_extension(db, "pg_trgm"):
        query = QSqlQuery(db)
        if query.exec("SELECT show_trgm('абв')::text") and query.next():
            trigrams = str(query.value(0) or "").strip("{}")
            if trigrams:
                return "trgm"
    if has_extension(db, "fuzzystrmatch"):
        return "levenshtein"
    return ""


def run_attribute_check(
    db,
    table: SpatialTable,
    check: AttributeCheck,
    columns: Sequence[Tuple[str, str]],
    reference: Optional[Sequence[str]] = None,
    patterns: Optional[dict] = None,
    ranges: Optional[dict] = None,
    pairs: Optional[Sequence[Tuple[str, str]]] = None,
) -> Optional[int]:
    """Выполнить проверку атрибутов и вернуть число проблемных объектов."""

    mode = ""
    if check.uses_similarity:
        mode = similarity_mode(db)
        if not mode:
            # Ни pg_trgm, ни fuzzystrmatch: сравнивать нечем, проверка неприменима.
            return None
    sql = build_attribute_sql(
        check, table, columns, reference, patterns, ranges, pairs, None, mode
    )
    if sql is None:
        return None
    query = QSqlQuery(db)
    if not query.exec(sql):
        raise RuntimeError(query.lastError().text() or tr("Ошибка запроса"))
    if not query.next():
        return 0
    try:
        return int(query.value(0) or 0)
    except (TypeError, ValueError):
        return 0


class AttributeTask(QThread):
    """Фоновый поток проверок качества атрибутивных данных."""

    CONNECTION_TAG = "attribute"

    check_started = pyqtSignal(str)  # название проверки (строка-источник)
    check_done = pyqtSignal(str, str, object, str)  # ключ, таблица, итог, ошибка
    check_details = pyqtSignal(str, str, object)  # ключ, таблица, список дублей
    progress = pyqtSignal(int, int)  # (готово, всего)
    finished_all = pyqtSignal(bool, str)  # (отменено, текст ошибки)

    def __init__(
        self,
        connection: PGConnection,
        tables: Sequence[SpatialTable],
        checks: Sequence[AttributeCheck],
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._connection = connection
        self._tables = list(tables)
        self._checks = list(checks)
        self._cancel_requested = False

    def request_cancel(self) -> None:
        """Попросить поток остановиться после текущего запроса."""
        self._cancel_requested = True

    def run(self) -> None:
        db = None
        try:
            db = open_connection(self._connection, self.CONNECTION_TAG)
            total = len(self._checks) * len(self._tables)
            done = 0
            # Справочник и шаблоны читаются один раз на прогон: проверки идут
            # последовательно, а настройки меняются редко.
            reference = load_reference_values()
            patterns = load_field_patterns()
            ranges = load_field_ranges()
            pairs = load_date_pairs()
            for check in self._checks:
                if self._cancel_requested:
                    self.finished_all.emit(True, "")
                    return
                self.check_started.emit(check.title)
                for table in self._tables:
                    if self._cancel_requested:
                        self.finished_all.emit(True, "")
                        return
                    count = None
                    error = ""
                    details: List[Tuple[str, str, str, object]] = []
                    try:
                        columns = fetch_attribute_columns(db, table)
                        count = run_attribute_check(
                            db, table, check, columns, reference, patterns,
                            ranges, pairs
                        )
                        if check.mode == MODE_DUPLICATES and count:
                            details = duplicate_details(db, table, columns)
                    except Exception as exc:  # noqa: BLE001
                        error = str(exc)
                    self.check_done.emit(check.key, row_key(table), count, error)
                    if details:
                        self.check_details.emit(check.key, row_key(table), details)
                    done += 1
                    self.progress.emit(done, total)
            self.finished_all.emit(False, "")
        except Exception as exc:  # noqa: BLE001
            self.finished_all.emit(False, str(exc))
        finally:
            if db is not None:
                close_connection(self._connection, self.CONNECTION_TAG)
                db = None


class QualityTask(QThread):
    """Фоновый поток выполнения выбранных проверок по всем таблицам."""

    CONNECTION_TAG = "quality"

    check_started = pyqtSignal(str)  # название проверки (строка-источник)
    check_done = pyqtSignal(str, str, object, str)  # ключ, таблица, итог, ошибка
    progress = pyqtSignal(int, int)  # (готово, всего)
    finished_all = pyqtSignal(bool, str)  # (отменено, текст ошибки)

    def __init__(
        self,
        connection: PGConnection,
        tables: Sequence[SpatialTable],
        checks: Sequence[QualityCheck],
        parent=None,
        thresholds: Optional[dict] = None,
    ) -> None:
        super().__init__(parent)
        self._connection = connection
        self._tables = list(tables)
        self._checks = list(checks)
        self._thresholds = dict(thresholds) if thresholds else load_thresholds()
        self._cancel_requested = False

    def request_cancel(self) -> None:
        """Попросить поток остановиться после текущего запроса."""
        self._cancel_requested = True

    def run(self) -> None:
        db = None
        try:
            db = open_connection(self._connection, self.CONNECTION_TAG)
            total = len(self._checks) * len(self._tables)
            done = 0
            for check in self._checks:
                if self._cancel_requested:
                    self.finished_all.emit(True, "")
                    return
                self.check_started.emit(check.title)
                for table in self._tables:
                    if self._cancel_requested:
                        self.finished_all.emit(True, "")
                        return
                    count = None
                    error = ""
                    try:
                        count = run_check(db, table, check, self._thresholds)
                    except Exception as exc:  # noqa: BLE001
                        error = str(exc)
                    self.check_done.emit(check.key, row_key(table), count, error)
                    done += 1
                    self.progress.emit(done, total)
            self.finished_all.emit(False, "")
        except Exception as exc:  # noqa: BLE001
            self.finished_all.emit(False, str(exc))
        finally:
            if db is not None:
                close_connection(self._connection, self.CONNECTION_TAG)
                db = None

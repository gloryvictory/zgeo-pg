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
    # Сколько знаков после запятой допускается у числового поля.
    "max_decimals": 2,
    # Допуск короткого сегмента (в единицах СК слоя и в метрах для 4326).
    "min_segment": 1,
    "min_segment_geographic": 1,
    # Минимальный угол между сегментами в градусах (шипы и острые углы).
    "min_angle": 1,
    # Плотность вершин: максимум вершин на единицу длины и площади.
    "max_density_line": 10,
    "max_density_area": 10,
    # Доля площади полигона, выше которой дыра считается слишком большой, %.
    "hole_share": 50,
    # Допустимый диапазон высот Z.
    "z_min": -500,
    "z_max": 9000,
    # Допуск разрыва между концом линии и соседней линией (узлы сети).
    "node_gap": 1,
    "node_gap_geographic": 1,
    # Сколько партиций у одной таблицы считается нормой.
    "max_partitions": 100,
    # Сколько столбцов в таблице считается нормой.
    "max_columns": 100,
    # Минимальная площадь щели между соседними полигонами.
    "gap_area": 1,
    "gap_area_geographic": 100,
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


SELF_REF_KEY = THRESHOLD_KEY + "/self_refs"
REF_LINK_KEY = THRESHOLD_KEY + "/ref_links"
KEY_SET_KEY = THRESHOLD_KEY + "/key_columns"
COPY_PAIR_KEY = THRESHOLD_KEY + "/copy_pairs"
SCRIPT_KEY = THRESHOLD_KEY + "/script_columns"


def parse_self_refs(text: str) -> List[Tuple[str, str]]:
    """Разобрать пары «ключ | родитель» для проверки циклов."""

    pairs: List[Tuple[str, str]] = []
    for line in str(text or "").splitlines():
        if "|" not in line:
            continue
        key, parent = line.split("|", 1)
        key = key.strip()
        parent = parent.strip()
        if key and parent:
            pairs.append((key, parent))
    return pairs


def load_self_refs() -> List[Tuple[str, str]]:
    """Пары «ключ | родитель» из настроек."""

    return parse_self_refs(QSettings().value(SELF_REF_KEY, ""))


def save_self_refs(text: str) -> None:
    """Сохранить пары «ключ | родитель» в настройках."""

    QSettings().setValue(SELF_REF_KEY, str(text or ""))


def parse_ref_links(text: str) -> List[Tuple[str, str, str, str]]:
    """Разобрать внешние ссылки: «колонка | схема.таблица.колонка»."""

    links: List[Tuple[str, str, str, str]] = []
    for line in str(text or "").splitlines():
        if "|" not in line:
            continue
        left, right = line.split("|", 1)
        column = left.strip()
        parts = right.strip().split(".")
        if not column:
            continue
        if len(parts) == 3 and all(part.strip() for part in parts):
            schema, table, ref_column = (part.strip() for part in parts)
            links.append((column, schema, table, ref_column))
        elif len(parts) == 2 and all(part.strip() for part in parts):
            table, ref_column = (part.strip() for part in parts)
            links.append((column, "public", table, ref_column))
    return links


def load_ref_links() -> List[Tuple[str, str, str, str]]:
    """Внешние ссылки из настроек."""

    return parse_ref_links(QSettings().value(REF_LINK_KEY, ""))


def save_ref_links(text: str) -> None:
    """Сохранить внешние ссылки в настройках."""

    QSettings().setValue(REF_LINK_KEY, str(text or ""))


def parse_key_sets(text: str) -> List[List[str]]:
    """Разобрать наборы ключевых колонок: одна строка — одна группа через запятую."""

    sets: List[List[str]] = []
    for line in str(text or "").splitlines():
        columns = [part.strip() for part in line.split(",") if part.strip()]
        if columns:
            sets.append(columns)
    return sets


def load_key_sets() -> List[List[str]]:
    """Наборы ключевых колонок из настроек."""

    return parse_key_sets(QSettings().value(KEY_SET_KEY, ""))


def save_key_sets(text: str) -> None:
    """Сохранить наборы ключевых колонок в настройках."""

    QSettings().setValue(KEY_SET_KEY, str(text or ""))


def parse_copy_pairs(text: str) -> List[Tuple[str, str]]:
    """Разобрать пары полей-копий: «колонка1 | колонка2»."""

    pairs: List[Tuple[str, str]] = []
    for line in str(text or "").splitlines():
        if "|" not in line:
            continue
        first, second = line.split("|", 1)
        first = first.strip()
        second = second.strip()
        if first and second:
            pairs.append((first, second))
    return pairs


def load_copy_pairs() -> List[Tuple[str, str]]:
    """Пары полей-копий из настроек."""

    return parse_copy_pairs(QSettings().value(COPY_PAIR_KEY, ""))


def save_copy_pairs(text: str) -> None:
    """Сохранить пары полей-копий в настройках."""

    QSettings().setValue(COPY_PAIR_KEY, str(text or ""))


def parse_script_columns(text: str) -> dict:
    """Разобрать ожидаемый алфавит поля: «колонка | cyrillic» или «| latin»."""

    columns = {}
    for line in str(text or "").splitlines():
        if "|" not in line:
            continue
        name, script = line.split("|", 1)
        name = name.strip()
        script = script.strip().lower()
        if not name:
            continue
        if script in ("cyr", "cyrillic", "кириллица", "кир"):
            columns[name] = "cyrillic"
        elif script in ("lat", "latin", "латиница", "лат"):
            columns[name] = "latin"
    return columns


def load_script_columns() -> dict:
    """Ожидаемый алфавит полей из настроек."""

    return parse_script_columns(QSettings().value(SCRIPT_KEY, ""))


def save_script_columns(text: str) -> None:
    """Сохранить ожидаемый алфавит полей в настройках."""

    QSettings().setValue(SCRIPT_KEY, str(text or ""))


TERRITORY_KEY = THRESHOLD_KEY + "/reference_territory"


def parse_territory(text: str) -> Optional[Tuple[str, str, str]]:
    """Разобрать эталонную территорию: «схема.таблица.колонка»."""

    for line in str(text or "").splitlines():
        line = line.strip()
        if not line:
            continue
        parts = [part.strip().strip('"') for part in line.split(".")]
        if len(parts) == 3 and all(parts):
            return parts[0], parts[1], parts[2]
    return None


def load_territory() -> Optional[Tuple[str, str, str]]:
    """Эталонная территория из настроек."""

    return parse_territory(QSettings().value(TERRITORY_KEY, ""))


def save_territory(text: str) -> None:
    """Сохранить эталонную территорию в настройках."""

    QSettings().setValue(TERRITORY_KEY, str(text or ""))


GEOMETRY_ATTR_KEY = THRESHOLD_KEY + "/geometry_attr_map"


def parse_geometry_attr_map(text: str) -> List[Tuple[str, str, List[str]]]:
    """Разобрать карту «колонка | значение | ожидаемый тип геометрии».

    В третьем поле можно перечислить несколько типов через запятую,
    например POLYGON, MULTIPOLYGON.
    """

    mapping: List[Tuple[str, str, List[str]]] = []
    for line in str(text or "").splitlines():
        parts = line.split("|")
        if len(parts) < 3:
            continue
        column = parts[0].strip()
        value = parts[1].strip()
        types = [part.strip().upper() for part in parts[2].split(",") if part.strip()]
        if column and types:
            mapping.append((column, value, types))
    return mapping


def load_geometry_attr_map() -> List[Tuple[str, str, List[str]]]:
    """Карта соответствия атрибута и типа геометрии из настроек."""

    return parse_geometry_attr_map(QSettings().value(GEOMETRY_ATTR_KEY, ""))


def save_geometry_attr_map(text: str) -> None:
    """Сохранить карту соответствия атрибута и типа геометрии."""

    QSettings().setValue(GEOMETRY_ATTR_KEY, str(text or ""))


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
    # Проверка сверяет объекты с эталонной территорией из настроек.
    uses_territory: bool = False
    # Условие содержит {attr_conditions} — карта «атрибут | значение | тип».
    uses_attr_geometry: bool = False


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
    QualityCheck(
        key="short_segments",
        title="Короткие сегменты",
        summary="Соседние вершины ближе допуска — дрожащая оцифровка.",
        description=(
            "Проверка разворачивает геометрию в точки (ST_DumpPoints) и сравнивает соседние вершины: если расстояние между ними меньше допуска из настроек — по умолчанию 1 единица, для географических данных 1 метр, — сегмент считается микроскопическим. Так выглядит оцифровка рукой, импорт с лишними точками и результат усреднения координат: объект тяжелеет, упрощение искажает форму, а топологические операции дают мелкие артефакты."
        ),
        fix=(
            "Убрать лишние вершины: ST_RemoveRepeatedPoints(geom, <допуск>) или ST_SnapToGrid(geom, <допуск>), затем проверить ST_IsValid."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            "  AND EXISTS (\n"
            "    SELECT 1 FROM (\n"
            "      SELECT pt, lead(pt) OVER (PARTITION BY part ORDER BY p) AS next_pt\n"
            "      FROM (\n"
            "        SELECT\n"
            "          (dp).geom AS pt,\n"
            "          CASE WHEN array_length((dp).path, 1) = 1 THEN 0 ELSE (dp).path[1] END AS part,\n"
            "          (dp).path AS p\n"
            "        FROM ST_DumpPoints({geom}) AS dp\n"
            "      ) pts\n"
            "    ) s\n"
            "    WHERE s.next_pt IS NOT NULL\n"
            "      AND ST_Distance(s.pt, s.next_pt) < {min_segment}\n"
            "  )\n"
        ),
        sql_geographic=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            "  AND EXISTS (\n"
            "    SELECT 1 FROM (\n"
            "      SELECT pt, lead(pt) OVER (PARTITION BY part ORDER BY p) AS next_pt\n"
            "      FROM (\n"
            "        SELECT\n"
            "          (dp).geom AS pt,\n"
            "          CASE WHEN array_length((dp).path, 1) = 1 THEN 0 ELSE (dp).path[1] END AS part,\n"
            "          (dp).path AS p\n"
            "        FROM ST_DumpPoints({geom}) AS dp\n"
            "      ) pts\n"
            "    ) s\n"
            "    WHERE s.next_pt IS NOT NULL\n"
            "      AND ST_Distance(s.pt::geography, s.next_pt::geography) < {min_segment_geographic}\n"
            "  )\n"
        ),
    ),
    QualityCheck(
        key="sharp_angles",
        title="Острые углы и шипы",
        summary="Угол между соседними сегментами почти нулевой — вырожденный контур.",
        description=(
            "Проверка идёт по вершинам (ST_DumpPoints) и для каждой тройки соседних точек считает угол между сегментами (ST_Angle): если он меньше порога из настроек — по умолчанию 1 градус, — это шип или острый излом. Такие вершины появляются при плохой оцифровке и склейке линий, портят упрощение, ломают буферы и заливку полигонов."
        ),
        fix=(
            "Убрать шип или развернуть контур: удалить лишнюю вершину, ST_SimplifyPreserveTopology(geom, <допуск>) или поправить руками в редакторе QGIS."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            "  AND EXISTS (\n"
            "    SELECT 1 FROM (\n"
            "      SELECT pt,\n"
            "             lag(pt) OVER (PARTITION BY part ORDER BY p) AS prev_pt,\n"
            "             lead(pt) OVER (PARTITION BY part ORDER BY p) AS next_pt\n"
            "      FROM (\n"
            "        SELECT\n"
            "          (dp).geom AS pt,\n"
            "          CASE WHEN array_length((dp).path, 1) = 1 THEN 0 ELSE (dp).path[1] END AS part,\n"
            "          (dp).path AS p\n"
            "        FROM ST_DumpPoints({geom}) AS dp\n"
            "      ) pts\n"
            "    ) s\n"
            "    WHERE s.prev_pt IS NOT NULL AND s.next_pt IS NOT NULL\n"
            "      AND ST_Angle(s.prev_pt, s.pt, s.next_pt) < {min_angle} * pi() / 180.0\n"
            "  )\n"
        ),
    ),
    QualityCheck(
        key="vertex_density",
        title="Плотность вершин",
        summary="Вершин на единицу длины или площади больше порога.",
        description=(
            "Проверка делит число вершин объекта (ST_NPoints) на его длину для линий и на площадь для полигонов и сравнивает с порогами из настроек — по умолчанию 10. Для географических данных длина и площадь считаются в единицах geography (метры и квадратные метры). Слишком плотная геометрия тяжело рисуется, медленно передаётся в QGIS и не переваривается упрощением."
        ),
        fix=(
            "Упростить или пересобрать геометрию: ST_SimplifyPreserveTopology(geom, <допуск>) или ST_SnapToGrid(geom, <допуск>)."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            "  AND (\n"
            "    (GeometryType({geom}) IN ('LINESTRING', 'MULTILINESTRING')\n"
            "      AND ST_Length({geom}) > 0\n"
            "      AND ST_NPoints({geom})::double precision / ST_Length({geom}) > {max_density_line})\n"
            "    OR\n"
            "    (GeometryType({geom}) IN ('POLYGON', 'MULTIPOLYGON')\n"
            "      AND ST_Area({geom}) > 0\n"
            "      AND ST_NPoints({geom})::double precision / ST_Area({geom}) > {max_density_area})\n"
            "  )\n"
        ),
        sql_geographic=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            "  AND (\n"
            "    (GeometryType({geom}) IN ('LINESTRING', 'MULTILINESTRING')\n"
            "      AND ST_Length({geom}::geography) > 0\n"
            "      AND ST_NPoints({geom})::double precision / ST_Length({geom}::geography) > {max_density_line})\n"
            "    OR\n"
            "    (GeometryType({geom}) IN ('POLYGON', 'MULTIPOLYGON')\n"
            "      AND ST_Area({geom}::geography) > 0\n"
            "      AND ST_NPoints({geom})::double precision / ST_Area({geom}::geography) > {max_density_area})\n"
            "  )\n"
        ),
    ),
    QualityCheck(
        key="giant_holes",
        title="Дыры больше половины объекта",
        summary="Площадь дыры больше заданной доли площади полигона.",
        description=(
            "Проверка разбирает внутренние кольца полигонов (ST_DumpRings) и сравнивает площадь каждой дыры с площадью объекта: если дыра больше доли из настроек — по умолчанию 50 %, — полигон считается вывернутым или обрезанным. Обычно так остаются контуры субъектов и участков после вычитания другого слоя: дыра съедает почти весь объект, поэтому площадь объекта считается меньше настоящей."
        ),
        fix=(
            "Проверить дыру на карте и залить её, если она не нужна: ST_MakePolygon(ST_ExteriorRing(geom)) — или пересобрать объект."
        ),
        sql=(
            "SELECT count(*) FROM {table} t\n"
            "WHERE t.{geom_col} IS NOT NULL AND NOT ST_IsEmpty(t.{geom_col})\n"
            "  AND GeometryType(t.{geom_col}) IN ('POLYGON', 'MULTIPOLYGON')\n"
            "  AND EXISTS (\n"
            "    SELECT 1 FROM ST_Dump(t.{geom_col}) AS d,\n"
            "                 LATERAL ST_DumpRings(d.geom) AS r\n"
            "    WHERE r.path[1] > 0\n"
            "      AND ST_Area(r.geom) > ST_Area(d.geom) * {hole_share} / 100.0\n"
            "  )\n"
        ),
        filter_sql=(
            "GeometryType({geom}) IN ('POLYGON', 'MULTIPOLYGON') AND EXISTS (\n"
            "  SELECT 1 FROM ST_Dump({geom}) AS d, LATERAL ST_DumpRings(d.geom) AS r\n"
            "  WHERE r.path[1] > 0\n"
            "    AND ST_Area(r.geom) > ST_Area(d.geom) * {hole_share} / 100.0\n"
            ")"
        ),
    ),
    QualityCheck(
        key="z_range",
        title="Z вне диапазона",
        summary="Высота вершины меньше минимума или больше максимума из настроек.",
        description=(
            "Проверка смотрит на объекты с координатой Z (ST_Zmflag 2 или 3) и сравнивает ST_ZMin и ST_ZMax с диапазоном из настроек — по умолчанию от −500 до 9000 метров. Так попадаются опечатки в высотах, значения 0 вместо пропуска и выбросы после преобразований: объёмные модели ломаются, профили и расчёты уклонов врут."
        ),
        fix=(
            "Проверить высоты и исправить выбросы: UPDATE ... SET geom = ST_SetSRID(geom, <SRID>) или перезалить геометрию с настоящими Z."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            "  AND ST_Zmflag({geom}) IN (2, 3)\n"
            "  AND (ST_ZMin({geom}) < {z_min} OR ST_ZMax({geom}) > {z_max})\n"
        ),
    ),
    QualityCheck(
        key="outside_territory",
        title="Объекты вне эталонной территории",
        summary="Объект не пересекается с эталонной границей из настроек.",
        description=(
            "Проверка берёт эталонную территорию из окна «Пороги» (строка «схема.таблица.колонка», например public.territory.geom) и ищет объекты, которые её не пересекают. Обычно это куски данных из чужого района, ошибки координат и лишние объекты после импорта: они утягивают экстент слоя, «Приблизить к слою» показывает всю карту, а отчёты по площади района считают чужие объекты. Пока территория не задана, проверка не выполняется."
        ),
        fix=(
            "Проверить объекты на карте и удалить или перенести их в нужный слой: SELECT * FROM ... WHERE NOT EXISTS (SELECT 1 FROM ref r WHERE ST_Intersects(r.geom, t.geom))."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {table}.{geom_col} IS NOT NULL\n"
            "  AND NOT ST_IsEmpty({table}.{geom_col}::geometry)\n"
            "  AND NOT EXISTS (\n"
            "    SELECT 1 FROM {ref_table} r\n"
            "    WHERE r.{ref_column} && {table}.{geom_col}::geometry\n"
            "      AND ST_Intersects(r.{ref_column}, {table}.{geom_col}::geometry)\n"
            "  )"
        ),
        filter_sql=(
            "{table}.{geom_col} IS NOT NULL\n"
            "  AND NOT ST_IsEmpty({table}.{geom_col}::geometry)\n"
            "  AND NOT EXISTS (\n"
            "    SELECT 1 FROM {ref_table} r\n"
            "    WHERE r.{ref_column} && {table}.{geom_col}::geometry\n"
            "      AND ST_Intersects(r.{ref_column}, {table}.{geom_col}::geometry)\n"
            "  )"
        ),
        uses_territory=True,
    ),
    QualityCheck(
        key="line_node_gap",
        title="Линии без общего узла в пределах допуска",
        summary="Конец линии почти касается соседней, но не соединён с ней.",
        description=(
            "Проверка ищет линии (LINESTRING), у которых начало или конец находятся от другой линии на расстоянии в пределах допуска из настроек — по умолчанию 1 единица, для 4326 1 метр, — но линии при этом не пересекаются. Это висячий узел сети: концы не сшиты, маршрутизация разрывается, а наложение даёт узкую щель. Проверка тяжёлая (каждая линия сверяется со слоем), поэтому по умолчанию выключена."
        ),
        fix=(
            "Сшить линии: ST_Snap(a.geom, b.geom, <допуск>) или поправить конец в редакторе QGIS."
        ),
        sql=(
            "SELECT count(*) FROM {table} a\n"
            "WHERE a.{geom_col} IS NOT NULL AND NOT ST_IsEmpty(a.{geom_col})\n"
            "  AND GeometryType(a.{geom_col}) = 'LINESTRING'\n"
            "  AND EXISTS (\n"
            "    SELECT 1 FROM {table} b\n"
            "    WHERE b.ctid <> a.ctid\n"
            "      AND b.{geom_col} IS NOT NULL AND NOT ST_IsEmpty(b.{geom_col})\n"
            "      AND NOT ST_Intersects(a.{geom_col}, b.{geom_col})\n"
            "      AND (\n"
            "        (ST_Distance(ST_StartPoint(a.{geom_col}), b.{geom_col}) > 0\n"
            "          AND ST_Distance(ST_StartPoint(a.{geom_col}), b.{geom_col}) < {node_gap})\n"
            "        OR\n"
            "        (ST_Distance(ST_EndPoint(a.{geom_col}), b.{geom_col}) > 0\n"
            "          AND ST_Distance(ST_EndPoint(a.{geom_col}), b.{geom_col}) < {node_gap})\n"
            "      )\n"
            "  )\n"
        ),
        sql_geographic=(
            "SELECT count(*) FROM {table} a\n"
            "WHERE a.{geom_col} IS NOT NULL AND NOT ST_IsEmpty(a.{geom_col})\n"
            "  AND GeometryType(a.{geom_col}) = 'LINESTRING'\n"
            "  AND EXISTS (\n"
            "    SELECT 1 FROM {table} b\n"
            "    WHERE b.ctid <> a.ctid\n"
            "      AND b.{geom_col} IS NOT NULL AND NOT ST_IsEmpty(b.{geom_col})\n"
            "      AND NOT ST_Intersects(a.{geom_col}, b.{geom_col})\n"
            "      AND (\n"
            "        (ST_Distance(ST_StartPoint(a.{geom_col})::geography, b.{geom_col}::geography) > 0\n"
            "          AND ST_Distance(ST_StartPoint(a.{geom_col})::geography, b.{geom_col}::geography) < {node_gap_geographic})\n"
            "        OR\n"
            "        (ST_Distance(ST_EndPoint(a.{geom_col})::geography, b.{geom_col}::geography) > 0\n"
            "          AND ST_Distance(ST_EndPoint(a.{geom_col})::geography, b.{geom_col}::geography) < {node_gap_geographic})\n"
            "      )\n"
            "  )\n"
        ),
        filter_sql=(
            "GeometryType({geom}) = 'LINESTRING' AND EXISTS (\n"
            "  SELECT 1 FROM {table} b\n"
            "  WHERE b.{geom_col} IS NOT NULL AND NOT ST_IsEmpty(b.{geom_col})\n"
            "    AND NOT ST_Equals(b.{geom_col}, {table}.{geom_col}::geometry)\n"
            "    AND NOT ST_Intersects(b.{geom_col}, {table}.{geom_col}::geometry)\n"
            "    AND (\n"
            "      (ST_Distance(ST_StartPoint({table}.{geom_col}::geometry), b.{geom_col}) > 0\n"
            "        AND ST_Distance(ST_StartPoint({table}.{geom_col}::geometry), b.{geom_col}) < {node_gap})\n"
            "      OR\n"
            "      (ST_Distance(ST_EndPoint({table}.{geom_col}::geometry), b.{geom_col}) > 0\n"
            "        AND ST_Distance(ST_EndPoint({table}.{geom_col}::geometry), b.{geom_col}) < {node_gap})\n"
            "    )\n"
            ")\n"
        ),
        filter_sql_geographic=(
            "GeometryType({geom}) = 'LINESTRING' AND EXISTS (\n"
            "  SELECT 1 FROM {table} b\n"
            "  WHERE b.{geom_col} IS NOT NULL AND NOT ST_IsEmpty(b.{geom_col})\n"
            "    AND NOT ST_Equals(b.{geom_col}, {table}.{geom_col}::geometry)\n"
            "    AND NOT ST_Intersects(b.{geom_col}, {table}.{geom_col}::geometry)\n"
            "    AND (\n"
            "      (ST_Distance(ST_StartPoint({table}.{geom_col}::geometry)::geography, b.{geom_col}::geography) > 0\n"
            "        AND ST_Distance(ST_StartPoint({table}.{geom_col}::geometry)::geography, b.{geom_col}::geography) < {node_gap_geographic})\n"
            "      OR\n"
            "      (ST_Distance(ST_EndPoint({table}.{geom_col}::geometry)::geography, b.{geom_col}::geography) > 0\n"
            "        AND ST_Distance(ST_EndPoint({table}.{geom_col}::geometry)::geography, b.{geom_col}::geography) < {node_gap_geographic})\n"
            "    )\n"
            ")\n"
        ),
        enabled_by_default=False,
    ),
    QualityCheck(
        key="reversed_duplicate_lines",
        title="Дубли линий в обратную сторону",
        summary="Та же линия записана с обратным порядком вершин.",
        description=(
            "Проверка ищет пары линий одного слоя, которые совпадают как множества точек (ST_Equals), но записаны в другом порядке вершин (не ST_OrderingEquals). Обычная проверка дублей сравнивает WKB и такие пары не видит, а проверка «Почти дубли геометрий» отбрасывает их через ST_Equals. Обычно это дороги и реки, загруженные дважды из разных источников: на карте одна линия, а в таблице две записи, маршрутизация и сводки по длине удваиваются."
        ),
        fix=(
            "Сравнить пары и удалить лишнюю запись: SELECT a.id, b.id FROM ... a JOIN ... b ON ST_Equals(a.geom, b.geom) AND NOT ST_OrderingEquals(a.geom, b.geom)."
        ),
        sql=(
            "SELECT count(*) FROM {table} a\n"
            "WHERE a.{geom_col} IS NOT NULL AND NOT ST_IsEmpty(a.{geom_col}::geometry)\n"
            "  AND GeometryType(a.{geom_col}::geometry) IN ('LINESTRING', 'MULTILINESTRING')\n"
            "  AND EXISTS (\n"
            "    SELECT 1 FROM {table} b\n"
            "    WHERE b.ctid <> a.ctid\n"
            "      AND b.{geom_col} && a.{geom_col}\n"
            "      AND ST_Equals(a.{geom_col}::geometry, b.{geom_col}::geometry)\n"
            "      AND NOT ST_OrderingEquals(a.{geom_col}::geometry, b.{geom_col}::geometry)\n"
            "  )\n"
        ),
        filter_sql=(
            "GeometryType({geom}) IN ('LINESTRING', 'MULTILINESTRING') AND EXISTS (\n"
            "  SELECT 1 FROM {table} b\n"
            "  WHERE b.{geom_col} && {table}.{geom_col}\n"
            "    AND ST_Equals({table}.{geom_col}::geometry, b.{geom_col}::geometry)\n"
            "    AND NOT ST_OrderingEquals({table}.{geom_col}::geometry, b.{geom_col}::geometry)\n"
            ")\n"
        ),
        enabled_by_default=False,
    ),
    QualityCheck(
        key="crossing_territory",
        title="Объекты, выходящие за территорию",
        summary="Объект выходит за эталонную границу из настроек.",
        description=(
            "Проверка берёт эталонную территорию из окна «Пороги» и ищет объекты, которые не покрываются ею целиком (NOT ST_CoveredBy). В отличие от «Объекты вне эталонной территории», где объект не пересекает границу вообще, здесь ловятся пересекающие границу объекты: часть внутри, часть снаружи. Так выглядят данные, обрезанные не по району, и объекты, которые соединили из разных источников. Пока территория не задана, проверка не выполняется."
        ),
        fix=(
            "Проверить объекты на карте и обрезать или исправить их: ST_Intersection(geom, (SELECT ST_Union(ref) FROM ...)) или ручная правка."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {table}.{geom_col} IS NOT NULL\n"
            "  AND NOT ST_IsEmpty({table}.{geom_col}::geometry)\n"
            "  AND NOT ST_CoveredBy(\n"
            "    {table}.{geom_col}::geometry,\n"
            "    (SELECT ST_Union(r.{ref_column}::geometry) FROM {ref_table} r\n"
            "     WHERE r.{ref_column} IS NOT NULL)\n"
            "  )\n"
        ),
        uses_territory=True,
    ),
    QualityCheck(
        key="non_finite_coordinates",
        title="Координаты NaN / Infinity",
        summary="В вершинах есть NaN или бесконечность.",
        description=(
            "Проверка разворачивает геометрию в точки (ST_DumpPoints) и ищет координаты NaN и бесконечность (abs(X/Y) > 1e308). Такие числа появляются от деления на ноль, неудачных преобразований координат и считаются «числами» для части форматов, но ломают расчёты расстояний, площадей и границ слоя: объект может пропасть с карты или увести экстент в бесконечность."
        ),
        fix=(
            "Удалить или перезалить объекты с битыми координатами: SELECT * FROM ... WHERE ST_X(ST_StartPoint(geom)) = 'NaN'::double precision."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            "  AND EXISTS (\n"
            "    SELECT 1 FROM ST_DumpPoints({geom}) AS dp\n"
            "    WHERE ST_X((dp).geom) = 'NaN'::double precision\n"
            "       OR ST_Y((dp).geom) = 'NaN'::double precision\n"
            "       OR abs(ST_X((dp).geom)) > 1e308\n"
            "       OR abs(ST_Y((dp).geom)) > 1e308\n"
            "  )\n"
        ),
    ),
    QualityCheck(
        key="unclosed_lines",
        title="Незамкнутые контуры-линии",
        summary="Начало и конец линии не совпадают.",
        description=(
            "Проверка ищет линии (LINESTRING), у которых начало не совпадает с концом (NOT ST_IsClosed). Обычно так выглядят береговые линии, контуры водоёмов и границ, которые должны быть замкнуты: из-за разрыва полигон нельзя собрать из линии, буфер открывается, а наложение даёт щель. Для обычных дорог и рек это нормально — проверка нужна, когда слой ожидает замкнутые контуры."
        ),
        fix=(
            "Замкнуть линию: UPDATE ... SET geom = ST_ForceClosed(geom) — или соединить концы в редакторе QGIS."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            "  AND GeometryType({geom}) = 'LINESTRING'\n"
            "  AND NOT ST_IsClosed({geom})\n"
        ),
    ),
    QualityCheck(
        key="coverage_gaps_between",
        title="Разрывы между соседними полигонами",
        summary="Щель между границами соседних полигонов, а не дыра внутри одного.",
        description=(
            "Проверка объединяет все полигоны слоя (ST_Union), разбирает результат на части (ST_Dump) и смотрит внутренние кольца (ST_DumpRings). Внутреннее кольцо объединения — это щель, окружённая полигонами со всех сторон: не дыра внутри одного объекта (её ловит «Щели в покрытии»), а разрыв между соседями. Порог площади щели задаётся в настройках. Проверка тяжёлая (строит объединение всего слоя), поэтому по умолчанию выключена и не выделяет объекты на карте."
        ),
        fix=(
            "Найти щели на карте и сшить соседей: ST_Snap(a.geom, b.geom, <допуск>) или пересобрать покрытие через ST_Union с последующей правкой."
        ),
        sql=(
            "WITH u AS (\n"
            "  SELECT ST_Union({geom}) AS g\n"
            "  FROM {table}\n"
            "  WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            "    AND GeometryType({geom}) IN ('POLYGON', 'MULTIPOLYGON')\n"
            "), parts AS (\n"
            "  SELECT (ST_Dump(u.g)).geom AS g FROM u\n"
            ")\n"
            "SELECT count(*) FROM parts p,\n"
            "     LATERAL ST_DumpRings(p.g) AS r\n"
            "WHERE r.path[1] > 0\n"
            "  AND ST_Area(r.geom) > {gap_area}\n"
        ),
        sql_geographic=(
            "WITH u AS (\n"
            "  SELECT ST_Union({geom}) AS g\n"
            "  FROM {table}\n"
            "  WHERE {geom} IS NOT NULL AND NOT ST_IsEmpty({geom})\n"
            "    AND GeometryType({geom}) IN ('POLYGON', 'MULTIPOLYGON')\n"
            "), parts AS (\n"
            "  SELECT (ST_Dump(u.g)).geom AS g FROM u\n"
            ")\n"
            "SELECT count(*) FROM parts p,\n"
            "     LATERAL ST_DumpRings(p.g) AS r\n"
            "WHERE r.path[1] > 0\n"
            "  AND ST_Area(r.geom::geography) > {gap_area_geographic}\n"
        ),
        enabled_by_default=False,
    ),
    QualityCheck(
        key="attr_geometry_mismatch",
        title="Несоответствие атрибута геометрии",
        summary="Значение атрибута противоречит типу геометрии объекта.",
        description=(
            "В окне «Пороги» задаётся карта «колонка | значение | ожидаемый тип геометрии», например type|озеро|POLYGON или kind|дорога|LINESTRING. Проверка ловит объекты, у которых атрибут равен значению, а геометрия другого типа: в поле записано «озеро», а геометрия — точка. Такое расхождение ломает условное оформление слоя, выборки и отчёты по типам объектов и обычно означает ошибку импорта или подменённую геометрию. Можно перечислить несколько типов через запятую (POLYGON, MULTIPOLYGON). Пока карта пуста, проверка не выполняется."
        ),
        fix=(
            "Исправить геометрию или атрибут: найти объекты запросом по условию проверки и заменить геометрию на нужный тип либо поправить значение атрибута."
        ),
        sql=(
            "SELECT count(*) FROM {table}\n"
            "WHERE {table}.{geom_col} IS NOT NULL\n"
            "  AND NOT ST_IsEmpty({table}.{geom_col}::geometry)\n"
            "  AND ({attr_conditions})\n"
        ),
        uses_attr_geometry=True,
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
    # Циклы и ссылки на себя по парам «ключ|родитель» из настроек.
    uses_self_refs: bool = False
    # Висячие внешние ссылки по списку «колонка|схема.таблица.колонка».
    uses_ref_links: bool = False
    # Дубли по наборам ключевых колонок из настроек.
    uses_key_sets: bool = False
    # Копия одного поля в другое по парам «колонка1|колонка2».
    uses_copy_pairs: bool = False
    # Ожидаемый алфавит полей из настроек (колонка|cyrillic/latin).
    uses_script: bool = False
    # В условии {max_decimals} — порог знаков после запятой.
    uses_decimals: bool = False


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
    AttributeCheck(
        key="attr_self_cycle",
        title="Циклы и ссылки на себя",
        summary="Запись ссылается сама на себя или замыкает цикл в иерархии.",
        description=(
            "Проверка идёт по парам «ключ | родитель» из окна «Пороги»: например id|parent_id. Для каждой строки строится цепочка родителей, и если она возвращается к самой строке или упирается в уже пройденный элемент, строка попадает в отчёт. Ссылка на себя (parent_id = id) тоже считается. Циклы ломают иерархии и рекурсивные запросы: обход дерева зациклится или упадёт по лимиту. Пока пары не заданы, проверка не выполняется."
        ),
        fix=(
            "Разорвать цикл: у одного из элементов заменить родителя на NULL или на корневой элемент, либо исправить опечатку в идентификаторе: SELECT * FROM ... WHERE id = parent_id."
        ),
        kind="all",
        uses_self_refs=True,
    ),
    AttributeCheck(
        key="attr_ref_links",
        title="Висячие ссылки",
        summary="Значение ссылается на отсутствующую запись справочника.",
        description=(
            "Проверка берёт внешние ссылки из окна «Пороги» в виде «колонка | схема.таблица.колонка» (например district_id|public.districts.id) и для каждой непустой ссылки ищет запись в справочной таблице. Если её нет, ссылка висячая: соединение по ней теряет строку, отчёт показывает пустое значение, а фильтры и карты по району не находят объект. Пока ссылки не заданы, проверка не выполняется."
        ),
        fix=(
            "Найти и исправить ссылку: посмотреть строки и либо поправить код, либо добавить недостающую запись в справочник. Пример поиска: SELECT * FROM ... WHERE NOT EXISTS (SELECT 1 FROM ref WHERE ref.id = t.col)."
        ),
        kind="all",
        uses_ref_links=True,
    ),
    AttributeCheck(
        key="attr_key_duplicates",
        title="Дубли по ключевым колонкам",
        summary="Несколько записей имеют одинаковый ключ, но разные поля.",
        description=(
            "Наборы ключевых колонок задаются в окне «Пороги»: одна строка — одна группа через запятую, например code или code, region. Проверка группирует строки по ключу и считает группы, где записей больше одной и сами строки при этом различаются (полные копии строк ловит отдельная проверка). Это признак дубля кода с расхождением в остальных полях: отчёты по такому ключу суммируются дважды, а соединение по коду размножает строки. Пока ключи не заданы, проверка не выполняется."
        ),
        fix=(
            "Найти группы SELECT ключ, count(*) FROM ... GROUP BY ключ HAVING count(*) > 1 и решить, какую запись оставить; затем удалить лишние или свести их в одну."
        ),
        kind="all",
        uses_key_sets=True,
    ),
    AttributeCheck(
        key="attr_copy_pairs",
        title="Копия одного поля в другое",
        summary="Два поля совпадают во всех строках — признак копии.",
        description=(
            "Пары полей задаются в окне «Пороги» как «колонка1 | колонка2». Если значения равны во всех строках таблицы, проверка считает это копией: скорее всего поле заполнили из другого при импорте или правкой в редакторе, и один из столбцов лишний. Копия не добавляет данных, раздувает таблицу и путает пользователя, какой столбец настоящий."
        ),
        fix=(
            "Понять, какое поле настоящее, и убрать лишнее или заполнить его своими данными: ALTER TABLE ... DROP COLUMN ... ."
        ),
        kind="all",
        uses_copy_pairs=True,
    ),
    AttributeCheck(
        key="attr_zero_values",
        title="Нули вместо пропусков",
        summary="В числовом поле стоит ноль там, где могло быть NULL.",
        description=(
            "Проверка ищет нули в числовых столбцах. Ноль в площади, населении, номере или количестве часто означает «неизвестно», а подсчёты понимают его как число: сумма и среднее искажаются, а фильтр «заполнено» считает строку заполненной. Обычно ноль приходит из импорта заглушкой вместо пустого значения."
        ),
        fix=(
            "Заменить заглушки на NULL, если это пропуск: UPDATE ... SET поле = NULL WHERE поле = 0."
        ),
        kind="numeric",
        condition="{col} = 0",
    ),
    AttributeCheck(
        key="attr_leading_zeros",
        title="Потерянные ведущие нули",
        summary="Код короче самого длинного в столбце на один знак.",
        description=(
            "Проверка смотрит на текстовые столбцы, где значения состоят только из цифр: если длина кода равна максимальной длине в столбце минус один, знак потерялся. Так выглядят коды после импорта в числовое поле или из Excel: «77:01:1:123» превратился в «77011123», и код больше не совпадает со справочником."
        ),
        fix=(
            "Дополнить код до нужной длины ведущими нулями: UPDATE ... SET поле = lpad(поле, <длина>, '0') WHERE length(поле) = <длина> - 1."
        ),
        kind="text",
        mode=MODE_PER_COLUMN,
        condition=(
            "SELECT count(*) FROM {table}\nWHERE {col} ~ '^[0-9]+$'\n  AND length({col}) = (\n    SELECT max(length({col})) FROM {table} WHERE {col} ~ '^[0-9]+$'\n  ) - 1"
        ),
    ),
    AttributeCheck(
        key="attr_extra_decimals",
        title="Лишние знаки после запятой",
        summary="В числовом поле больше знаков после запятой, чем допускает порог.",
        description=(
            "Проверка сравнивает числовое значение с его округлением до порога из настроек — по умолчанию 2 знака. Площадь с двенадцатью знаками после запятой — это не точность, а след случайной операции деления или преобразования координат: числа хуже читаются, не совпадают при сравнении и раздувают выгрузки."
        ),
        fix=(
            "Округлить значения до нужного числа знаков: UPDATE ... SET поле = round(CAST(поле AS numeric), 2)."
        ),
        kind="numeric",
        uses_decimals=True,
        condition="{col} IS NOT NULL AND CAST({col} AS numeric) <> round(CAST({col} AS numeric), {max_decimals})",
    ),
    AttributeCheck(
        key="attr_midnight_time",
        title="Время 00:00:00",
        summary="У поля дата-время время равно полуночи.",
        description=(
            "Проверка ищет значения типа timestamp, у которых время равно 00:00:00. Обычно это не настоящее событие в полночь, а дата, вставленная без времени: часть источников подставляет нули, и фильтры «за день» начинают включать такие строки в чужие сутки, а сортировка по времени ставит их первыми. Поля чистого типа date не проверяются — у них времени нет."
        ),
        fix=(
            "Если время не нужно — заменить на дату или заполнить настоящее время: UPDATE ... SET поле = поле::date WHERE CAST(поле AS timestamp)::time = time '00:00:00'."
        ),
        kind="date",
        condition="{col} IS NOT NULL AND pg_typeof({col})::text LIKE 'timestamp%' AND CAST({col} AS timestamp)::time = time '00:00:00'",
    ),
    AttributeCheck(
        key="attr_translit",
        title="Транслит в коде",
        summary="Значение записано чужим алфавитом — латиницей вместо кириллицы или наоборот.",
        description=(
            "Ожидаемый алфавит поля задаётся в окне «Пороги» как «колонка | cyrillic» или «колонка | latin». Проверка ищет значения, где буквы одного алфавита без второго: латиница («MOSKVA») в поле, ожидающем кириллицу, или кириллица в поле, ожидающем латиницу. Транслит выглядит как правильное название, но не совпадает по коду со справочником и даёт лишние категории. Смесь обоих алфавитов ловит отдельная проверка «Кириллица вперемешку с латиницей». Пока алфавиты не заданы, проверка не выполняется."
        ),
        fix=(
            "Заменить транслит на правильное написание, например вручную или перезаливкой из справочника."
        ),
        kind="all",
        uses_script=True,
    ),
    AttributeCheck(
        key="attr_mojibake",
        title="Битая кодировка (кракозябры)",
        summary="В тексте встречаются признаки неверной перекодировки.",
        description=(
            "Проверка ищет характерные следы двойного перекодирования: "
            "«РњРѕСЃРєРІР°» вместо «Москва», «ÐœÐ¾ÑÐºÐ²Ð°» после "
            "UTF-8 → Windows-1251 и «???» вместо букв. Такие значения "
            "появляются при импорте CSV/DBF без указания кодировки или после "
            "конвертации базы. Они не находятся поиском по настоящему слову, "
            "ломают соединения со справочниками и фильтры, а на карте подписи "
            "выглядят нечитаемыми."
        ),
        fix=(
            "Перекодировать значения обратно или перезалить поле из исходного "
            "файла с правильной кодировкой: iconv -f cp1251 -t utf8 или "
            "convert_from(convert_to(поле, 'UTF8'), 'WIN1251')."
        ),
        kind="text",
        condition="{col} ~ '(Р[°µ]|Ð|â€|\\?\\?\\?)'",
    ),
    AttributeCheck(
        key="attr_placeholder_dates",
        title="Даты-заглушки",
        summary="Дата равна 1970-01-01, 2000-01-01 или 0001-01-01.",
        description=(
            "Проверка ищет даты-заглушки: 1970-01-01 — начало эпохи Unix, "
            "2000-01-01 и 0001-01-01 — нулевые значения из Delphi/Excel и "
            "Oracle/SQL-систем. Это не настоящие даты, а пустые поля, "
            "записанные числом: фильтры «за период» включают их в отчёты, "
            "сортировка ставит их первыми или последними, а расчёт сроков "
            "даёт неверные результаты."
        ),
        fix=(
            "Заменить заглушки на NULL или настоящую дату: UPDATE ... SET "
            "поле = NULL WHERE поле::date IN (DATE '1970-01-01', "
            "DATE '2000-01-01', DATE '0001-01-01')."
        ),
        kind="date",
        condition=(
            "{col} IS NOT NULL AND {col}::date IN (DATE '1970-01-01', "
            "DATE '2000-01-01', DATE '0001-01-01')"
        ),
    ),
    AttributeCheck(
        key="attr_decimal_comma",
        title="Десятичная запятая в числовом тексте",
        summary="Число записано с запятой как дробным разделителем.",
        description=(
            "Проверка ищет текстовые значения, где число записано с "
            "десятичной запятой: «12,5» вместо «12.5». Проверка «Числа, "
            "записанные как текст» находит такое значение целиком, но не "
            "отличает формат: часть систем понимает запятую как разделитель, "
            "часть — нет, из-за чего сортировка и сравнение строк работают "
            "неверно, а SUM/CAST в SQL падают или теряют дробную часть."
        ),
        fix=(
            "Привести числа к точке и числовому типу: UPDATE ... SET поле = "
            "replace(поле, ',', '.') WHERE поле ~ '^[+-]?[0-9]+,[0-9]+$', "
            "затем ALTER COLUMN ... TYPE numeric USING ..."
        ),
        kind="text",
        condition="{col} ~ '^[+-]?[0-9]+,[0-9]+$'",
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
    QualityCheck(
        key="pg_disabled_triggers",
        title="Отключённые триггеры",
        summary="На таблице есть отключённый триггер (tgenabled = 'D').",
        description=(
            "Каталог показывает триггер пользователя с tgenabled = 'D': его отключили через ALTER TABLE ... DISABLE TRIGGER и забыли включить. Отключённый триггер не проверяет данные и не обновляет производные таблицы и журналы: ограничения и аудит молча перестают работать. Служебные триггеры ограничений (tgisinternal) не учитываются."
        ),
        fix=(
            "Включить триггер: ALTER TABLE <схема>.<таблица> ENABLE TRIGGER <триггер>; проверить список: SELECT tgname, tgenabled FROM pg_trigger WHERE tgrelid = '<схема>.<таблица>'::regclass."
        ),
        from_catalog=True,
        catalog_sql=(
            "SELECT CASE WHEN EXISTS (\n  SELECT 1 FROM pg_catalog.pg_trigger tr\n  JOIN pg_catalog.pg_class c ON c.oid = tr.tgrelid\n  JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace\n  WHERE n.nspname = {schema_lit} AND c.relname = {name_lit}\n    AND NOT tr.tgisinternal AND tr.tgenabled = 'D'\n) THEN 1 ELSE 0 END"
        ),
    ),
    QualityCheck(
        key="pg_fk_without_index",
        title="Внешний ключ без индекса",
        summary="У внешнего ключа нет индекса по его колонкам.",
        description=(
            "Проверка ищет внешний ключ (pg_constraint.contype = 'f'), под которым нет валидного индекса, начинающегося с тех же колонок. При удалении или обновлении родительской записи PostgreSQL ищет ссылки полным проходом по дочерней таблице: на больших таблицах это блокирует запись и превращает одну операцию в минуты. Индекс не обязан быть единственным и может иметь дополнительные колонки, если ключевые идут первыми."
        ),
        fix=(
            "Построить индекс по колонкам внешнего ключа: CREATE INDEX CONCURRENTLY <имя> ON <схема>.<таблица> (<колонки>)."
        ),
        from_catalog=True,
        catalog_sql=(
            "SELECT CASE WHEN EXISTS (\n  SELECT 1 FROM pg_catalog.pg_constraint con\n  JOIN pg_catalog.pg_class c ON c.oid = con.conrelid\n  JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace\n  WHERE con.contype = 'f' AND n.nspname = {schema_lit} AND c.relname = {name_lit}\n    AND NOT EXISTS (\n      SELECT 1 FROM pg_catalog.pg_index i\n      WHERE i.indrelid = c.oid AND i.indisvalid\n        AND (SELECT array_agg(k ORDER BY ord)\n             FROM unnest(i.indkey::smallint[]) WITH ORDINALITY AS u(k, ord)\n             WHERE ord <= array_length(con.conkey, 1)) = con.conkey\n    )\n) THEN 1 ELSE 0 END"
        ),
    ),
    QualityCheck(
        key="pg_not_valid_constraints",
        title="Недовалидированные ограничения",
        summary="Ограничение создано с NOT VALID и не проверено.",
        description=(
            "Ограничение CHECK или внешний ключ добавлено с NOT VALID: PostgreSQL применяет его только к новым строкам, а старые данные не проверял. Такое ограничение может выглядеть включённым, но в таблице остаются записи, которые его нарушают; дамп и перенос в другую базу могут упасть при проверке. Проверка ищет записи pg_constraint с convalidated = false."
        ),
        fix=(
            "Проверить данные и провалидировать ограничение: ALTER TABLE <схема>.<таблица> VALIDATE CONSTRAINT <имя>; перед этим исправить нарушения."
        ),
        from_catalog=True,
        catalog_sql=(
            "SELECT CASE WHEN EXISTS (\n  SELECT 1 FROM pg_catalog.pg_constraint con\n  JOIN pg_catalog.pg_class c ON c.oid = con.conrelid\n  JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace\n  WHERE NOT con.convalidated\n    AND n.nspname = {schema_lit} AND c.relname = {name_lit}\n) THEN 1 ELSE 0 END"
        ),
    ),
    QualityCheck(
        key="pg_many_partitions",
        title="Много партиций",
        summary="Число партиций таблицы больше порога из настроек.",
        description=(
            "Проверка считает дочерние таблицы в pg_inherits для родителя. Если партиций больше порога из настроек — по умолчанию 100, — планировщик дольше строит план запроса, а VACUUM и autovacuum обходят каждую партицию: на сотнях мелких партиций служебные операции и выборки заметно тормозят. Обычно это партиционирование по слишком мелкому шагу (по дням или часам)."
        ),
        fix=(
            "Укрупнить шаг партиционирования или объединить партиции: DETACH PARTITION и собрать в более крупные; проверьте количество: SELECT count(*) FROM pg_inherits WHERE inhparent = '<схема>.<таблица>'::regclass."
        ),
        from_catalog=True,
        catalog_sql=(
            "SELECT CASE WHEN (\n  SELECT count(*) FROM pg_catalog.pg_inherits inh\n  JOIN pg_catalog.pg_class p ON p.oid = inh.inhparent\n  JOIN pg_catalog.pg_namespace n ON n.oid = p.relnamespace\n  WHERE n.nspname = {schema_lit} AND p.relname = {name_lit}\n) > {max_partitions} THEN 1 ELSE 0 END"
        ),
    ),
    QualityCheck(
        key="pg_wide_table",
        title="Широкие таблицы",
        summary="В таблице больше столбцов, чем допускает порог.",
        description=(
            "Проверка считает действующие столбцы таблицы в pg_attribute. Если их больше порога из настроек — по умолчанию 100, — строка может не поместиться на страницу: PostgreSQL выносит часть значений в TOAST, а любое чтение строки тянет лишние поля и замедляет выборки. Обычно так выглядят таблицы, куда сложили атрибуты из разных источников без нормализации."
        ),
        fix=(
            "Вынести редкие или тематические столбцы в отдельную таблицу (1:1 по ключу) или в JSONB; удалить неиспользуемые столбцы: ALTER TABLE ... DROP COLUMN ... ."
        ),
        from_catalog=True,
        catalog_sql=(
            "SELECT CASE WHEN (\n  SELECT count(*) FROM pg_catalog.pg_attribute a\n  JOIN pg_catalog.pg_class c ON c.oid = a.attrelid\n  JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace\n  WHERE n.nspname = {schema_lit} AND c.relname = {name_lit}\n    AND a.attnum > 0 AND NOT a.attisdropped\n) > {max_columns} THEN 1 ELSE 0 END"
        ),
    ),
    QualityCheck(
        key="pg_public_access",
        title="Доступ PUBLIC",
        summary="Таблица открыта для чтения или записи роли PUBLIC.",
        description=(
            "Каталог показывает, что таблица выдана роли PUBLIC на SELECT или INSERT. Роль PUBLIC есть у любого пользователя базы, поэтому такая таблица доступна всем: читать или менять её может любое подключение. Обычно это следствие GRANT ... TO PUBLIC при настройке или переносе прав с другой базы; проверка выполняется по каталогу и данные не читает."
        ),
        fix=(
            "Отозвать права у PUBLIC и выдать их конкретной роли: REVOKE ALL ON <схема>.<таблица> FROM PUBLIC; GRANT SELECT ON <схема>.<таблица> TO <роль>."
        ),
        from_catalog=True,
        catalog_sql=(
            "SELECT CASE WHEN EXISTS (\n  SELECT 1 FROM pg_catalog.pg_class c\n  JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace\n  WHERE n.nspname = {schema_lit} AND c.relname = {name_lit}\n    AND (pg_catalog.has_table_privilege('public', c.oid, 'INSERT')\n      OR pg_catalog.has_table_privilege('public', c.oid, 'SELECT'))\n) THEN 1 ELSE 0 END"
        ),
    ),
    QualityCheck(
        key="pg_toast_larger",
        title="TOAST больше данных",
        summary="TOAST-таблица больше основной таблицы.",
        description=(
            "Проверка сравнивает размер TOAST-таблицы (reltoastrelid) с размером самой таблицы. Если TOAST больше — почти всё содержимое строки вынесено из основной таблицы: это большие тексты, JSON или геометрии, которые читаются целиком даже тогда, когда нужен один столбец. Индексы и фильтры по основной таблице работают, но выборка любой строки читает TOAST."
        ),
        fix=(
            "Проверить большие текстовые или JSON-столбцы и сократить их: перейти на jsonb/сжатую форму, вынести в отдельную таблицу или обрезать; затем VACUUM (FULL) или pg_repack."
        ),
        from_catalog=True,
        catalog_sql=(
            "SELECT CASE WHEN EXISTS (\n  SELECT 1 FROM pg_catalog.pg_class c\n  JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace\n  WHERE n.nspname = {schema_lit} AND c.relname = {name_lit}\n    AND c.reltoastrelid <> 0\n    AND pg_catalog.pg_relation_size(c.reltoastrelid) > pg_catalog.pg_relation_size(c.oid)\n) THEN 1 ELSE 0 END"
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
        max_partitions=int(thresholds.get("max_partitions", 100)),
        max_columns=int(thresholds.get("max_columns", 100)),
        gap_area=float(thresholds.get("gap_area", 1)),
        gap_area_geographic=float(thresholds.get("gap_area_geographic", 100)),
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
    ref_table = ""
    ref_column = ""
    if check.uses_territory:
        territory = load_territory()
        if territory is None:
            return None
        ref_schema, ref_name, ref_col = territory
        ref_table = quote_ident(ref_schema) + "." + quote_ident(ref_name)
        ref_column = quote_ident(ref_col)
    geom_col = quote_ident(table.geom_column or "geom")
    attr_conditions = ""
    if check.uses_attr_geometry:
        mapping = load_geometry_attr_map()
        if not mapping:
            return None
        conditions = []
        name_var = quote_ident(table.name)
        for column, value, types in mapping:
            type_literals = ", ".join(_sql_literal(kind) for kind in types)
            conditions.append(
                "(to_jsonb({name}) ->> {col} = {val} "
                "AND GeometryType({table}.{geom_col}::geometry) "
                "NOT IN ({types}))".format(
                    name=name_var,
                    table=table.qualified,
                    col=_sql_literal(column),
                    val=_sql_literal(value),
                    geom_col=geom_col,
                    types=type_literals,
                )
            )
        attr_conditions = " OR ".join(conditions)
    geom = geom_col + "::geometry"
    if thresholds is None:
        thresholds = load_thresholds()
    return template.format(
        table=table.qualified,
        geom=geom,
        geom_col=geom_col,
        attr_conditions=attr_conditions,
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
        gap_area=float(thresholds.get("gap_area", 1)),
        gap_area_geographic=float(thresholds.get("gap_area_geographic", 100)),
        min_segment=float(thresholds.get("min_segment", 1)),
        min_segment_geographic=float(
            thresholds.get("min_segment_geographic", 1)
        ),
        min_angle=float(thresholds.get("min_angle", 1)),
        max_density_line=float(thresholds.get("max_density_line", 10)),
        max_density_area=float(thresholds.get("max_density_area", 10)),
        hole_share=float(thresholds.get("hole_share", 50)),
        z_min=float(thresholds.get("z_min", -500)),
        z_max=float(thresholds.get("z_max", 9000)),
        node_gap=float(thresholds.get("node_gap", 1)),
        node_gap_geographic=float(thresholds.get("node_gap_geographic", 1)),
        ref_table=ref_table,
        ref_column=ref_column,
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
    if check.key == "coverage_gaps_between":
        raise RuntimeError(
            tr("Проверка не выделяет объекты на карте") + ": " + tr(check.title)
        )

    template = check.filter_sql
    if template and check.filter_sql_geographic and table.srid == 4326:
        template = check.filter_sql_geographic
    if template:
        sql = build_sql(check, table, thresholds)
        if sql is None:
            return None
        if thresholds is None:
            thresholds = load_thresholds()
        ref_table = ""
        ref_column = ""
        if check.uses_territory:
            territory = load_territory()
            if territory is None:
                return None
            ref_table = quote_ident(territory[0]) + "." + quote_ident(territory[1])
            ref_column = quote_ident(territory[2])
        geom = quote_ident(table.geom_column or "geom") + "::geometry"
        return template.format(
            table=table.qualified,
            ref_table=ref_table,
            ref_column=ref_column,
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
            min_segment=float(thresholds.get("min_segment", 1)),
            min_segment_geographic=float(
                thresholds.get("min_segment_geographic", 1)
            ),
            min_angle=float(thresholds.get("min_angle", 1)),
            max_density_line=float(thresholds.get("max_density_line", 10)),
            max_density_area=float(thresholds.get("max_density_area", 10)),
            hole_share=float(thresholds.get("hole_share", 50)),
            z_min=float(thresholds.get("z_min", -500)),
            z_max=float(thresholds.get("z_max", 9000)),
            node_gap=float(thresholds.get("node_gap", 1)),
            node_gap_geographic=float(
                thresholds.get("node_gap_geographic", 1)
            ),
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


# Все столбцы, включая первичный ключ: проверки по настройкам (циклы,
# внешние ссылки, копии полей) часто ссылаются на id, который в
# атрибутивные столбцы выше сознательно не попадает.
ALL_COLUMN_SQL = (
    "SELECT a.attname, t.typname "
    "FROM pg_catalog.pg_attribute a "
    "JOIN pg_catalog.pg_class c ON c.oid = a.attrelid "
    "JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace "
    "JOIN pg_catalog.pg_type t ON t.oid = a.atttypid "
    "WHERE n.nspname = ? AND c.relname = ? AND a.attnum > 0 AND NOT a.attisdropped "
    "ORDER BY a.attnum"
)


def fetch_all_columns(db, table: SpatialTable) -> List[Tuple[str, str]]:
    """Все неслужебные столбцы таблицы, включая первичный ключ."""

    query = QSqlQuery(db)
    query.prepare(ALL_COLUMN_SQL)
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
        columns.append((name, column_kind(type_name) or "other"))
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
    self_refs: Optional[Sequence[Tuple[str, str]]] = None,
    ref_links: Optional[Sequence[Tuple[str, str, str, str]]] = None,
    key_sets: Optional[List[List[str]]] = None,
    copy_pairs: Optional[Sequence[Tuple[str, str]]] = None,
    script_columns: Optional[dict] = None,
    all_columns: Optional[Sequence[Tuple[str, str]]] = None,
) -> Optional[str]:
    """Собрать SQL проверки атрибутов; None — проверка не применима."""

    usable = [
        (name, kind)
        for name, kind in columns
        if check.kind == "all" or kind == check.kind
    ]
    if not usable:
        return None
    known = {name: kind for name, kind in columns}
    present = dict(known)
    for name, kind in all_columns or ():
        present.setdefault(name, kind)

    if check.uses_self_refs:
        if self_refs is None:
            self_refs = load_self_refs()
        queries = []
        for key, parent in self_refs:
            if key not in present or parent not in present:
                continue
            k = quote_ident(key)
            p = quote_ident(parent)
            queries.append(
                "(WITH RECURSIVE walk(start, cur, path, cyc) AS (\n"  # nosec B608 - только кавыченные идентификаторы и константы
                "  SELECT {k}, {p}, ARRAY[{k}], ({p} = {k})\n"
                "  FROM {table}\n"
                "  WHERE {k} IS NOT NULL AND {p} IS NOT NULL\n"
                "  UNION ALL\n"
                "  SELECT w.start, t.{p}, w.path || t.{k},\n"
                "         (t.{p} = ANY(w.path) OR t.{k} = ANY(w.path))\n"
                "  FROM walk w JOIN {table} t ON t.{k} = w.cur\n"
                "  WHERE NOT w.cyc AND cardinality(w.path) < 200\n"
                ")\n"
                "SELECT count(*) FROM walk WHERE cyc AND cur = start)".format(
                    k=k, p=p, table=table.qualified
                )
            )
        if not queries:
            return None
        if len(queries) == 1:
            return queries[0]
        return "SELECT " + " + ".join(queries)

    if check.uses_ref_links:
        if ref_links is None:
            ref_links = load_ref_links()
        conditions = []
        for column, schema, ref_table, ref_column in ref_links:
            if column not in present:
                continue
            c = quote_ident(column)
            ref = quote_ident(schema) + "." + quote_ident(ref_table)
            rc = quote_ident(ref_column)
            conditions.append(
                "(t.{c} IS NOT NULL AND NOT EXISTS (\n"  # nosec B608 - только кавыченные идентификаторы и константы
                "  SELECT 1 FROM {ref} r WHERE r.{rc} = t.{c}))".format(
                    c=c, ref=ref, rc=rc
                )
            )
        if not conditions:
            return None
        return (
            "SELECT count(*) FROM {table} t WHERE "  # nosec B608 - только кавыченные идентификаторы и константы
            + " OR ".join(conditions)
        ).format(table=table.qualified)

    if check.uses_key_sets:
        if key_sets is None:
            key_sets = load_key_sets()
        queries = []
        for columns_set in key_sets:
            if not columns_set or any(col not in present for col in columns_set):
                continue
            names = ", ".join(quote_ident(col) for col in columns_set)
            not_null = " AND ".join(
                quote_ident(col) + " IS NOT NULL" for col in columns_set
            )
            others = [
                name for name, _kind in columns if name not in columns_set
            ]
            having = "count(*) > 1"
            if others:
                other_row = ", ".join(quote_ident(c) for c in others)
                having += " AND count(DISTINCT ROW({})::text) > 1".format(
                    other_row
                )
            queries.append(
                "(SELECT count(*) FROM (\n"  # nosec B608 - только кавыченные идентификаторы и константы
                "  SELECT 1 FROM {table} t\n"
                "  WHERE {not_null}\n"
                "  GROUP BY {names}\n"
                "  HAVING {having}\n"
                ") dup)".format(
                    table=table.qualified,
                    not_null=not_null,
                    names=names,
                    having=having,
                )
            )
        if not queries:
            return None
        if len(queries) == 1:
            return queries[0]
        return "SELECT " + " + ".join(queries)

    if check.uses_copy_pairs:
        if copy_pairs is None:
            copy_pairs = load_copy_pairs()
        parts = []
        for first, second in copy_pairs:
            if first not in present or second not in present:
                continue
            a = quote_ident(first)
            b = quote_ident(second)
            parts.append(
                "SELECT CASE WHEN count(*) > 0 AND count(*) FILTER (WHERE {a} = {b}) = count(*)\n"  # nosec B608 - только кавыченные идентификаторы и константы
                "  THEN count(*) ELSE 0 END\n"
                "FROM {table}".format(a=a, b=b, table=table.qualified)
            )
        if not parts:
            return None
        return (
            "SELECT COALESCE(sum(c), 0) FROM ("  # nosec B608 - только кавыченные идентификаторы и константы
            + " UNION ALL ".join(p for p in parts)
            + ") AS parts(c)"
        )

    if check.uses_script:
        if script_columns is None:
            script_columns = load_script_columns()
        conditions = []
        for column, script in script_columns.items():
            if present.get(column) != "text":
                continue
            c = quote_ident(column)
            if script == "cyrillic":
                conditions.append(
                    "({c} ~ '[A-Za-z]' AND {c} !~ '[А-Яа-яЁё]')".format(c=c)
                )
            else:
                conditions.append(
                    "({c} ~ '[А-Яа-яЁё]' AND {c} !~ '[A-Za-z]')".format(c=c)
                )
        if not conditions:
            return None
        return (
            "SELECT count(*) FROM {table} WHERE "  # nosec B608 - только кавыченные идентификаторы и константы
            + " OR ".join(conditions)
        ).format(table=table.qualified)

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

    decimals_sql = "2"
    if check.uses_decimals:
        if thresholds is None:
            thresholds = load_thresholds()
        decimals_sql = str(int(thresholds.get("max_decimals", 2)))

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
        if check.uses_decimals:
            text = text.replace("{max_decimals}", decimals_sql)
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
    self_refs: Optional[Sequence[Tuple[str, str]]] = None,
    ref_links: Optional[Sequence[Tuple[str, str, str, str]]] = None,
    key_sets: Optional[List[List[str]]] = None,
    copy_pairs: Optional[Sequence[Tuple[str, str]]] = None,
    script_columns: Optional[dict] = None,
    all_columns: Optional[Sequence[Tuple[str, str]]] = None,
) -> Optional[int]:
    """Выполнить проверку атрибутов и вернуть число проблемных объектов."""

    uses_settings = any(
        (
            check.uses_self_refs,
            check.uses_ref_links,
            check.uses_key_sets,
            check.uses_copy_pairs,
            check.uses_script,
        )
    )
    if all_columns is None and uses_settings:
        all_columns = fetch_all_columns(db, table)
    mode = ""
    if check.uses_similarity:
        mode = similarity_mode(db)
        if not mode:
            # Ни pg_trgm, ни fuzzystrmatch: сравнивать нечем, проверка неприменима.
            return None
    sql = build_attribute_sql(
        check,
        table,
        columns,
        reference,
        patterns,
        ranges,
        pairs,
        None,
        mode,
        self_refs,
        ref_links,
        key_sets,
        copy_pairs,
        script_columns,
        all_columns,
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
            self_refs = load_self_refs()
            ref_links = load_ref_links()
            key_sets = load_key_sets()
            copy_pairs = load_copy_pairs()
            script_columns = load_script_columns()
            all_columns_cache = {}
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
                        cache_key = row_key(table)
                        all_columns = all_columns_cache.get(cache_key)
                        if all_columns is None:
                            all_columns = fetch_all_columns(db, table)
                            all_columns_cache[cache_key] = all_columns
                        count = run_attribute_check(
                            db,
                            table,
                            check,
                            columns,
                            reference,
                            patterns,
                            ranges,
                            pairs,
                            self_refs,
                            ref_links,
                            key_sets,
                            copy_pairs,
                            script_columns,
                            all_columns,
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

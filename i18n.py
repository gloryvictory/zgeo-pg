"""Минимальная система переводов интерфейса ZGeo-PG.

Строки-исходники в коде остаются на русском языке. Для английского
интерфейса используется словарь EN_TRANSLATIONS. Такой подход не
требует Qt Linguist и позволяет переключать язык без перезапуска QGIS.
"""

from __future__ import annotations

from typing import Any

LANGUAGE_RU = "ru"
LANGUAGE_EN = "en"
DEFAULT_LANGUAGE = LANGUAGE_RU
LANGUAGE_KEY = "zgeopg/language"

_current_language = DEFAULT_LANGUAGE

EN_TRANSLATIONS = {
    # Общие элементы
    "Готово": "Ready",
    "Схема": "Schema",
    "Схемы": "Schemas",
    "Таблица": "Table",
    "Таблицы": "Tables",
    "Столбец": "Column",
    "Тип": "Type",
    "Тип геометрии": "Geometry type",
    "SRID": "SRID",
    "Система координат": "CRS",
    "Строк (оценка)": "Rows (est.)",
    "Строк (точно)": "Rows (exact)",
    "Строк": "Rows",
    "Объектов": "Features",
    "Элементов": "Features",
    "Размер": "Size",
    "Статистика": "Statistics",
    "Подключения": "Connections",
    "Соединения": "Connections",
    "Информация": "Information",
    "Фильтр": "Filter",
    "Поиск": "Search",
    "Файл": "File",
    "Файлы": "Files",
    "Настройки": "Settings",
    "Комментарий": "Comment",
    "Описание": "Description",

    # Единицы измерения
    "Б": "B",
    "КБ": "KB",
    "МБ": "MB",
    "ГБ": "GB",
    "ТБ": "TB",

    # Соединение
    "Имя": "Name",
    "Хост": "Host",
    "Порт": "Port",
    "База данных": "Database",
    "База": "Database",
    "Пользователь": "User",
    "Пароль": "Password",
    "Подключиться": "Connect",
    "Отключиться": "Disconnect",
    "Обновить": "Refresh",
    "Сохранить соединение": "Save connection",
    "Удалить соединение": "Delete connection",
    "Проверить подключение": "Test connection",
    "Новое соединение": "New connection",
    "Соединение сохранено": "The connection was saved",
    "Не удалось сохранить соединение в SQLite": "Failed to save the connection to SQLite",
    "Сохранённые соединения": "Saved connections",
    "Параметры подключения": "Connection parameters",
    "Загрузить": "Load",
    "Удалить": "Delete",
    "Выбрано: {} из {}": "Selected: {} of {}",
    "Подключено к": "Connected to",
    "Подключено": "Connected",
    "Не подключено": "Not connected",
    "Ошибка подключения": "Connection error",
    "Невозможно подключиться к базе данных": "Unable to connect to the database",
    "Не выбрано соединение": "No connection selected",
    "Драйвер QPSQL не найден": "The QPSQL driver was not found",
    "PostGIS не установлен в базе": "PostGIS is not installed in the database",
    "Не удалось открыть соединение": "Failed to open the connection",
    "из": "of",
    "таблиц": "tables",
    "таблица": "table",
    "Всего таблиц": "Total tables",
    "Всего объектов": "Total features",
    "Всего размер": "Total size",
    "Всего": "Total",
    "Скрыть пустые схемы": "Hide empty schemas",
    "Только с геометрией": "Only with geometry",
    "Пустая геометрия": "Empty geometry",
    "Все схемы": "All schemas",
    "Нет пространственных таблиц": "No spatial tables found",
    "Показаны": "Shown",
    "Пространственный индекс": "Spatial index",
    "Имя пространственного индекса": "Spatial index name",
    "Размер пространственного индекса": "Spatial index size",
    "Размер индексов": "Indexes size",
    "Полный размер": "Full size",
    "Выберите одну таблицу в списке": "Select a single table in the list",
    "Создать пространственный индекс": "Create spatial index",
    "Обновить пространственный индекс": "Refresh spatial index",
    "Удалить пространственный индекс": "Drop spatial index",
    "Удаление пространственного индекса": "Dropping the spatial index",
    "Создать все пространственные индексы": "Create all spatial indexes",
    "Обновить все пространственные индексы": "Refresh all spatial indexes",
    "Пространственный индекс уже создан": "The spatial index already exists",
    "Пространственный индекс не найден": "No spatial index found",
    "Создание пространственного индекса": "Creating the spatial index",
    "Обновление пространственного индекса": "Refreshing the spatial index",
    "Не удалось выполнить операцию": "The operation failed",

    # Статистика
    "По размеру": "By size",
    "По типу": "By type",
    "По типу геометрии": "By geometry type",
    "По схеме": "By schema",
    "Статистика по схемам": "Statistics by schema",
    "Статистика по типу геометрии": "Statistics by geometry type",
    "Другие схемы": "Other schemas",
    "Другие типы": "Other types",
    "Кол-во": "Count",
    "До 1 МБ": "Up to 1 MB",
    "1–10 МБ": "1–10 MB",
    "10–100 МБ": "10–100 MB",
    "100 МБ–1 ГБ": "100 MB–1 GB",
    "1 ГБ и более": "1 GB and more",

    # Экспорт
    "Экспорт в Excel": "Export to Excel",
    "Экспорт в HTML": "Export to HTML",
    "Экспорт": "Export",
    "Не удалось экспортировать таблицу": "Failed to export the table",
    "Таблица экспортирована": "The table was exported",
    "Не удалось открыть проводник": "Failed to open the Explorer",
    "Не удалось экспортировать таблицу:\n{}": "Failed to export the table:\n{}",
    "Таблица экспортирована:\n{}\n\nНе удалось открыть проводник:\n{}": (
        "The table was exported:\n{}\n\nFailed to open the Explorer:\n{}"
    ),
    "Итого": "Total",
    "Итого таблиц": "Total tables",
    "Итого объектов": "Total features",
    "Итого размер": "Total size",

    # Действия и статус
    "Подключение": "Connecting",
    "Чтение характеристик": "Reading characteristics",
    "Отмена": "Cancel",
    "Отменено": "Cancelled",
    "Выбрано": "Selected",
    "Открыть в проводнике": "Open in Explorer",
    "Ошибка": "Error",
    "Предупреждение": "Warning",
    "неизвестна": "unknown",
    "Разные": "Different",
    "Да": "Yes",
    "Нет": "No",
    "—": "—",
    "Обновить список": "Refresh the list",
    "Отменить операцию": "Cancel the operation",

    # Информация о таблице
    "Информация о таблице": "Table information",
    "Полное имя": "Full name",
    "Пространственный тип": "Spatial type",
    "Закрыть": "Close",
    "Атрибутивные столбцы": "Attribute columns",
    "Столбец геометрии": "Geometry column",
    "Геометрия / география": "Geometry / geography",

    # Качество пространственных данных
    "Качество пространственных данных": "Geospatial data quality",
    "Проверки": "Checks",
    "Проверить": "Run checks",
    "Прервать": "Abort",
    "Прерывание": "Stopping",
    "Описание проверки": "Check description",
    "Как исправить": "How to fix",
    "Текущая проверка": "Current check",
    "Подготовка проверок": "Preparing checks",
    "Проверка качества данных": "Data quality check",
    "Проверка прервана": "Check aborted",
    "Найдено проблем: {}": "Problems found: {}",
    "ошибок запросов: {}": "failed queries: {}",
    "Не применимо": "Not applicable",
    "Экспорт результатов проверок": "Export of check results",
    "Результатов нет — нажмите «Проверить»": (
        "There are no results — click \"Run checks\""
    ),
    "Ошибка запроса": "Query failed",
    "Пустое имя объекта": "Empty object name",
    "Сначала подключитесь к базе данных": "Connect to a database first",
    "Список таблиц пуст — нажмите «Обновить»": (
        "The table list is empty — click \"Refresh\""
    ),
    "Отметьте хотя бы одну проверку": "Select at least one check",
    "Невалидная геометрия": "Invalid geometry",
    "ST_IsValid возвращает false: геометрию нельзя корректно обработать.": (
        "ST_IsValid returns false: the geometry cannot be processed correctly."
    ),
    "Проверка ищет объекты, геометрия которых нарушает правила OGC Simple "
    "Features: самопересечения, дыры вне оболочки, незамкнутые кольца, "
    "аномалии вершин. Используется ST_IsValid, а количество таких объектов "
    "показывается в результатах. Невалидная геометрия ломает буферизацию, "
    "наложение, обрезку и экспорт в другие форматы, а часть операций PostGIS "
    "завершается ошибкой GEOS на всей таблице.": (
        "The check looks for features whose geometry violates the OGC Simple "
        "Features rules: self-intersections, holes outside the shell, unclosed "
        "rings, vertex anomalies. ST_IsValid is used and the number of such "
        "features is shown in the results. Invalid geometry breaks buffering, "
        "overlay, clipping and export to other formats, and some PostGIS "
        "operations fail with a GEOS error for the whole table."
    ),
    "Исправить геометрию запросом UPDATE ... SET geom = ST_MakeValid(geom) "
    "или найти объекты и отредактировать их вручную. Причину невалидности "
    "показывает ST_IsValidReason.": (
        "Repair the geometry with UPDATE ... SET geom = ST_MakeValid(geom) or "
        "find the features and edit them manually. ST_IsValidReason shows the "
        "cause of the invalidity."
    ),
    "Пустая или отсутствующая геометрия": "Empty or missing geometry",
    "Геометрия NULL или ST_IsEmpty: у объекта нет координат.": (
        "Geometry is NULL or ST_IsEmpty: the feature has no coordinates."
    ),
    "Проверка считает строки, в которых геометрический столбец пуст (NULL) "
    "или содержит геометрию без координат (ST_IsEmpty). Такие объекты "
    "попадают в статистику и выгрузки, но не отображаются на карте, а часть "
    "пространственных операций возвращает для них NULL.": (
        "The check counts rows whose geometry column is empty (NULL) or holds a "
        "geometry without coordinates (ST_IsEmpty). Such features appear in "
        "statistics and exports but are not drawn on the map, and some spatial "
        "operations return NULL for them."
    ),
    "Удалить пустые строки или заполнить геометрию: DELETE FROM ... "
    "WHERE geom IS NULL OR ST_IsEmpty(geom).": (
        "Delete the empty rows or fill in the geometry: DELETE FROM ... "
        "WHERE geom IS NULL OR ST_IsEmpty(geom)."
    ),
    "Дублирующиеся геометрии": "Duplicate geometries",
    "Несколько объектов имеют одну и ту же геометрию.": (
        "Several features share the same geometry."
    ),
    "Проверка группирует объекты по геометрии и считает лишние копии, то "
    "есть суммарное число объектов сверх одного в каждой группе. Дубликаты "
    "завышают статистику, дают двойную подпись объектов и мешают объединению "
    "слоёв из разных источников.": (
        "The check groups features by geometry and counts the extra copies, that "
        "is the number of features beyond one in every group. Duplicates "
        "inflate statistics, double the labels and get in the way when layers "
        "from different sources are merged."
    ),
    "Найти повторы запросом SELECT ST_AsEWKB(geom), count(*) ... GROUP BY 1 "
    "HAVING count(*) > 1, затем удалить лишние строки или объединить их "
    "атрибуты.": (
        "Find the repeats with SELECT ST_AsEWKB(geom), count(*) ... GROUP BY 1 "
        "HAVING count(*) > 1, then delete the extra rows or merge their "
        "attributes."
    ),
    "Самопересечения": "Self-intersections",
    "Причина невалидности — самопересечение контура.": (
        "The cause of the invalidity is a self-intersecting ring."
    ),
    "Подмножество проверки валидности: объекты, у которых ST_IsValidReason "
    "начинается с Self-intersection. Это полигоны, контур которых заходит "
    "сам в себя, и линии, проходящие через собственную точку. Такие объекты "
    "нельзя использовать в наложениях, топологических операциях и расчёте "
    "площадей.": (
        "A subset of the validity check: features whose ST_IsValidReason starts "
        "with Self-intersection. These are polygons whose ring crosses itself "
        "and lines passing through their own point. Such features cannot be "
        "used in overlays, topology operations or area calculations."
    ),
    "Исправить через ST_MakeValid или вручную: удалить лишние вершины и "
    "разорвать контур на отдельные части.": (
        "Repair with ST_MakeValid or manually: remove the extra vertices and "
        "split the ring into separate parts."
    ),
    "Смешанные типы геометрии": "Mixed geometry types",
    "Тип объекта не совпадает с типом геометрии таблицы.": (
        "The feature type does not match the geometry type of the table."
    ),
    "Проверка сравнивает GeometryType(geom) с типом, объявленным для "
    "таблицы в geometry_columns. Смешанные типы появляются при загрузке без "
    "ограничения типа и ломают оформление, легенду и выгрузку в Shapefile "
    "или GeoPackage. Для таблиц с типом GEOMETRY проверка не выполняется.": (
        "The check compares GeometryType(geom) with the type declared for the "
        "table in geometry_columns. Mixed types come from loading data without "
        "a type constraint and break styling, the legend and export to "
        "Shapefile or GeoPackage. The check is skipped for GEOMETRY tables."
    ),
    "Привести объекты к одному типу функциями ST_Multi и "
    "ST_CollectionExtract или вынести объекты другого типа в отдельную "
    "таблицу.": (
        "Bring the features to one type with ST_Multi and ST_CollectionExtract "
        "or move the features of the other type into a separate table."
    ),
    "Неверный SRID объектов": "Wrong feature SRID",
    "SRID объекта отличается от SRID таблицы.": (
        "The feature SRID differs from the table SRID."
    ),
    "Проверка считает объекты, у которых ST_SRID(geom) отличается от SRID, "
    "объявленного для таблицы. Обычно это результат вставки геометрии без "
    "SRID (0) или загрузки данных в другой системе координат: такие объекты "
    "отображаются не на своём месте и портят расчёт охвата слоя.": (
        "The check counts features whose ST_SRID(geom) differs from the SRID "
        "declared for the table. Usually this comes from inserting geometry "
        "without an SRID (0) or from loading data in another coordinate system: "
        "such features are drawn in the wrong place and spoil the layer extent."
    ),
    "Задать SRID запросом UPDATE ... SET geom = ST_SetSRID(geom, <SRID>), "
    "если координаты уже в нужной системе, или ST_Transform, если систему "
    "нужно пересчитать.": (
        "Set the SRID with UPDATE ... SET geom = ST_SetSRID(geom, <SRID>) if the "
        "coordinates are already in the right system, or ST_Transform if the "
        "system has to be reprojected."
    ),
    "Координаты вне допустимого диапазона": "Coordinates out of range",
    "Долгота и широта вне пределов или бесконечные координаты.": (
        "Longitude and latitude out of bounds, or infinite coordinates."
    ),
    "Для географических данных (SRID 4326) проверяются пределы долготы от "
    "-180 до 180 и широты от -90 до 90; для остальных систем координат — "
    "наличие бесконечных значений и NaN. Такие объекты растягивают охват "
    "слоя, из-за чего «Приблизить к слою» показывает весь мир, а мозаика и "
    "тайлы строятся неправильно.": (
        "For geographic data (SRID 4326) the longitude range -180 to 180 and the "
        "latitude range -90 to 90 are checked; for other coordinate systems the "
        "presence of infinite values and NaN. Such features stretch the layer "
        "extent, so \"Zoom to layer\" shows the whole world and tiles and "
        "mosaics are built incorrectly."
    ),
    "Найти объекты запросом SELECT * FROM ... WHERE NOT (ST_XMax(geom) "
    "BETWEEN -180 AND 180 ...) и исправить координаты вручную.": (
        "Find the features with SELECT * FROM ... WHERE NOT (ST_XMax(geom) "
        "BETWEEN -180 AND 180 ...) and fix the coordinates manually."
    ),
    "Вырожденные объекты": "Degenerate features",
    "Полигоны нулевой площади и линии нулевой длины.": (
        "Polygons with zero area and lines with zero length."
    ),
    "Проверка ищет объекты без площади (полигон, все вершины которого "
    "совпадают) и без длины (линия из одной точки). На карте они выглядят "
    "как точки, не участвуют в расчёте площадей и создают пустые записи в "
    "выгрузках и отчётах.": (
        "The check looks for features without area (a polygon whose vertices "
        "all coincide) and without length (a line made of one point). On the map "
        "they look like points, contribute nothing to area totals and leave "
        "empty records in exports and reports."
    ),
    "Удалить такие объекты или исправить вершины: SELECT * FROM ... "
    "WHERE ST_Area(geom) = 0.": (
        "Delete such features or fix the vertices: SELECT * FROM ... "
        "WHERE ST_Area(geom) = 0."
    ),
    "Незамкнутые и битые кольца": "Unclosed and broken rings",
    "Кольца полигонов не замкнуты или содержат слишком мало точек.": (
        "Polygon rings are not closed or contain too few points."
    ),
    "Проверка ищет полигоны, у которых причина невалидности связана с "
    "кольцом: незамкнутое кольцо, самопересечение кольца, слишком мало точек "
    "во внешнем или внутреннем кольце. Выполняется только для полигональных "
    "таблиц, остальные пропускаются.": (
        "The check looks for polygons whose invalidity reason is about a ring: "
        "an unclosed ring, a self-intersecting ring, too few points in the outer "
        "or an inner ring. It runs only for polygon tables, the rest are "
        "skipped."
    ),
    "Причину показывает ST_IsValidReason; исправление — ST_MakeValid или "
    "ручная правка вершин в редакторе QGIS.": (
        "ST_IsValidReason shows the cause; the fix is ST_MakeValid or editing "
        "the vertices in the QGIS editor."
    ),
    "Нет пространственного индекса": "No spatial index",
    "У таблицы нет индекса GiST по столбцу геометрии.": (
        "The table has no GiST index on its geometry column."
    ),
    "Сведения берутся из каталога PostGIS: у таблицы отсутствует индекс "
    "GiST или SP-GiST по геометрическому столбцу. Без такого индекса любой "
    "пространственный фильтр читает таблицу целиком, поэтому карта, выборки "
    "и проверки качества работают медленно. Проверка не обращается к данным "
    "таблицы и выполняется мгновенно.": (
        "The information comes from the PostGIS catalog: the table has no GiST "
        "or SP-GiST index on its geometry column. Without such an index every "
        "spatial filter scans the whole table, so the map, selections and "
        "quality checks are slow. The check does not read the table data and "
        "returns instantly."
    ),
    "Построить индекс запросом CREATE INDEX ... USING gist (geom) или "
    "кнопкой «Создать все пространственные индексы» на вкладке «Таблицы».": (
        "Build the index with CREATE INDEX ... USING gist (geom) or with the "
        "\"Create all spatial indexes\" button on the \"Tables\" tab."
    ),

    # Качество атрибутивных данных
    "Качество атрибутивных данных": "Attribute data quality",
    "Пустые значения NULL": "NULL values",
    "В атрибутивных столбцах встречаются значения NULL.": (
        "Attribute columns contain NULL values."
    ),
    "Проверка считает объекты, у которых хотя бы один атрибутивный "
    "столбец (все столбцы, кроме геометрического) не заполнен. Значения "
    "NULL ломают фильтры, соединения и расчёт сводок: строка выпадает "
    "из выборок «WHERE поле = значение» и из подсчёта сумм и средних.": (
        "The check counts features where at least one attribute column (every "
        "column except the geometry one) is empty. NULL values break filters, "
        "joins and summaries: the row drops out of \"WHERE field = value\" "
        "selections and out of sum and average calculations."
    ),
    "Заполнить обязательные поля или запретить пустые значения "
    "ограничением ALTER TABLE ... ALTER COLUMN ... SET NOT NULL.": (
        "Fill in the required fields or forbid empty values with ALTER TABLE "
        "... ALTER COLUMN ... SET NOT NULL."
    ),
    "Пустые строки": "Empty strings",
    "В текстовых столбцах есть значения из пробелов или пустые строки.": (
        "Text columns contain empty strings or strings of spaces."
    ),
    "Проверка ищет строки, где текстовое поле пустое или состоит только "
    "из пробелов. От NULL такие значения не отличаются для "
    "пользователя, но ведут себя иначе в запросах: IS NULL их не "
    "находит, а сортировка и группировка дают отдельную группу.": (
        "The check looks for rows where a text field is empty or contains only "
        "spaces. To the user such values look like NULL, but they behave "
        "differently in queries: IS NULL does not find them and sorting and "
        "grouping put them into a separate group."
    ),
    "Заменить пустые строки на NULL или на осмысленное значение: "
    "UPDATE ... SET поле = NULL WHERE btrim(поле) = ''.": (
        "Replace the empty strings with NULL or with a meaningful value: "
        "UPDATE ... SET field = NULL WHERE btrim(field) = ''."
    ),
    "Пробелы по краям значений": "Leading and trailing spaces",
    "Текстовые значения начинаются или заканчиваются пробелом.": (
        "Text values start or end with a space."
    ),
    "Проверка ищет значения с ведущими или замыкающими пробелами, "
    "табуляцией и переводами строк. Такие значения не совпадают при "
    "сравнении и соединении: «Москва» и «Москва » считаются разными, "
    "из-за чего ломаются справочники, фильтры и связи между слоями.": (
        "The check looks for values with leading or trailing spaces, tabs and "
        "line breaks. Such values do not match on comparison and join: "
        "\"Moscow\" and \"Moscow \" count as different, which breaks "
        "reference lists, filters and links between layers."
    ),
    "Очистить значения от лишних пробелов: UPDATE ... SET поле = "
    "btrim(поле).": (
        "Strip the extra spaces: UPDATE ... SET field = btrim(field)."
    ),
    "Двойные пробелы внутри значений": "Double spaces inside values",
    "В тексте встречаются два и более пробела подряд.": (
        "The text contains two or more spaces in a row."
    ),
    "Проверка находит значения, внутри которых стоят два и более "
    "пробела подряд. Обычно это следствие ручного ввода или склейки "
    "полей, и такие записи не находятся поиском по точному значению и "
    "выглядят неряшливо в отчётах.": (
        "The check finds values with two or more spaces in a row inside them. "
        "This usually comes from manual input or from concatenated fields, and "
        "such records are not found by an exact match search and look untidy "
        "in reports."
    ),
    "Заменить повторяющиеся пробелы одним: UPDATE ... SET поле = "
    "regexp_replace(поле, '\\s+', ' ', 'g').": (
        "Replace the repeated spaces with one: UPDATE ... SET field = "
        "regexp_replace(field, '\\s+', ' ', 'g')."
    ),
    "Дублирующиеся записи": "Duplicate records",
    "Полностью совпадающие атрибутивные записи в таблице.": (
        "Attribute records in the table that match completely."
    ),
    "Проверка группирует объекты по всем атрибутивным столбцам и "
    "считает лишние копии. Полные дубликаты завышают статистику, "
    "приводят к двойным подписям на карте и мешают объединению данных "
    "из разных источников.": (
        "The check groups features by all attribute columns and counts the "
        "extra copies. Complete duplicates inflate statistics, double the map "
        "labels and get in the way when data from different sources is merged."
    ),
    "Найти повторы запросом SELECT столбцы, count(*) ... GROUP BY "
    "столбцы HAVING count(*) > 1 и удалить лишние строки.": (
        "Find the repeats with SELECT columns, count(*) ... GROUP BY columns "
        "HAVING count(*) > 1 and delete the extra rows."
    ),
    "Числа, записанные как текст": "Numbers stored as text",
    "В текстовом столбце значение целиком состоит из числа.": (
        "A text column holds values that are entirely numeric."
    ),
    "Проверка ищет текстовые столбцы, где значение является числом. "
    "Обычно так выглядят поля, которые нужно хранить числом: "
    "идентификаторы, площади, коды. Из-за текстового типа сравнение идёт "
    "по алфавиту («10» меньше «9») и невозможны арифметические операции.": (
        "The check looks for text columns whose values are numbers. Fields "
        "that should be stored as numbers look like this: identifiers, areas, "
        "codes. Because of the text type the comparison is alphabetical "
        "(\"10\" is less than \"9\") and arithmetic operations are "
        "impossible."
    ),
    "Изменить тип столбца с приведением значений: ALTER TABLE ... "
    "ALTER COLUMN ... TYPE numeric USING поле::numeric.": (
        "Change the column type converting the values: ALTER TABLE ... "
        "ALTER COLUMN ... TYPE numeric USING field::numeric."
    ),
    "Управляющие и невидимые символы": "Control and invisible characters",
    "В тексте есть табуляция, переводы строк и другие служебные символы.": (
        "The text contains tabs, line breaks and other service characters."
    ),
    "Проверка ищет управляющие символы (табуляция, перевод строки, "
    "возврат каретки) и невидимые символы в текстовых значениях. Они "
    "портят вёрстку подписей и отчётов, ломают разбор CSV и мешают "
    "сравнению строк.": (
        "The check looks for control characters (tabs, line feeds, carriage "
        "returns) and invisible characters in text values. They ruin the "
        "layout of labels and reports, break CSV parsing and get in the way of "
        "string comparison."
    ),
    "Удалить служебные символы: UPDATE ... SET поле = "
    "regexp_replace(поле, '[[:cntrl:]]', '', 'g').": (
        "Remove the service characters: UPDATE ... SET field = "
        "regexp_replace(field, '[[:cntrl:]]', '', 'g')."
    ),
    "Дубликаты без учёта регистра и пробелов": "Duplicates ignoring case and spaces",
    "Значения совпадают после приведения к нижнему регистру и обрезки.": (
        "The values match after lowercasing and trimming."
    ),
    "Для каждого текстового столбца значения сравниваются без учёта "
    "регистра и пробелов по краям: «Москва», « москва » и «МОСКВА» "
    "попадают в одну группу. Обычно это следствие ручного ввода и "
    "склейки данных из разных источников. Такие записи не находятся "
    "поиском по точному значению, дают двойные категории в справочниках "
    "и мешают соединению слоёв по названию.": (
        "Every text column is compared ignoring case and leading or trailing "
        "spaces: \"Москва\", \" москва \" and \"МОСКВА\" fall into one group. "
        "This usually comes from manual input and merging data from different "
        "sources. Such records are not found by an exact value search, give "
        "double categories in reference lists and get in the way of joining "
        "layers by name."
    ),
    "Привести значения к единому написанию: UPDATE ... SET поле = "
    "initcap(lower(btrim(поле))) — или перезалить поле из справочника.": (
        "Bring the values to one spelling: UPDATE ... SET field = "
        "initcap(lower(btrim(field))) — or reload the field from the reference "
        "list."
    ),
    "Unicode-пробелы": "Unicode spaces",
    "В тексте неразрывные и другие Unicode-пробелы вместо обычных.": (
        "The text holds non-breaking and other Unicode spaces instead of plain ones."
    ),
    "Проверка ищет неразрывный пробел (U+00A0), узкий неразрывный "
    "(U+202F) и цифровой (U+2007): они попадают в данные при "
    "копировании из Excel, Word и веб-страниц. Снаружи такие "
    "значения выглядят обычными, но на них не срабатывает поиск по "
    "пробелу, ломается разбор CSV и не строится индекс по выражению.": (
        "The check looks for a non-breaking space (U+00A0), a narrow "
        "non-breaking space (U+202F) and a figure space (U+2007): they get into "
        "data when copying from Excel, Word and web pages. Such values look "
        "ordinary from outside, but a search by a space does not find them, CSV "
        "parsing breaks and an expression index is not built."
    ),
    "Заменить Unicode-пробелы обычными: UPDATE ... SET поле = "
    "translate(поле, chr(160) || chr(8239) || chr(8199), '   ') — или "
    "regexp_replace(поле, E'[\\u00A0\\u202F\\u2007]', ' ', 'g').": (
        "Replace the Unicode spaces with plain ones: UPDATE ... SET field = "
        "translate(field, chr(160) || chr(8239) || chr(8199), '   ') — or "
        "regexp_replace(field, E'[\\u00A0\\u202F\\u2007]', ' ', 'g')."
    ),
    "Даты в будущем": "Dates in the future",
    "Дата позже текущей.": "The date is later than today.",
    "Проверка ищет значения дат позже текущего дня (поле > "
    "current_date). Так выглядят опечатки в годе — 2027 вместо 2026 — "
    "и нулевые даты, записанные будущим числом. Проверка «Даты вне "
    "разумного диапазона» допускает даты на год вперёд, поэтому "
    "опечатки в пределах года ловит только эта. Такие записи портят "
    "хронологию в отчётах, попадают в фильтры «за период» и делают "
    "неверными сводки по годам.": (
        "The check looks for date values later than today (field > "
        "current_date). This is how year typos look — 2027 instead of 2026 — "
        "and zero dates written with a future number. The \"Dates outside a "
        "reasonable range\" check allows dates up to a year ahead, so only "
        "this one catches typos within the year. Such records spoil the "
        "chronology in reports, get into period filters and make per-year "
        "summaries wrong."
    ),
    "Просмотреть найденные значения и исправить год вручную: "
    "SELECT * FROM ... WHERE поле > current_date ORDER BY поле.": (
        "Review the found values and fix the year manually: "
        "SELECT * FROM ... WHERE field > current_date ORDER BY field."
    ),
    "Значения вне справочника НСИ": "Values outside the reference list",
    "Значение не входит в список допустимых значений.": (
        "The value is not in the allowed values list."
    ),
    "Проверка сравнивает текстовые значения со списком из настроек "
    "(поле «Значения справочника НСИ» в окне «Пороги»): всё, чего в "
    "списке нет, считается ошибкой. Так ловятся опечатки и "
    "неутверждённые написания в справочных полях — названиях районов, "
    "статусах, категориях, — а также значения, пришедшие из чужого "
    "источника. Строки с пустыми значениями не считаются: за них "
    "отвечают проверки пустых значений. Пока список пуст, проверка не "
    "выполняется.": (
        "The check compares text values with the list from the settings (the "
        "\"Reference list values\" field in the Thresholds dialog): anything "
        "missing from the list counts as an error. This catches typos and "
        "unapproved spellings in reference fields — district names, statuses, "
        "categories — as well as values that came from a foreign source. Rows "
        "with empty values are not counted: the empty value checks answer for "
        "them. While the list is empty the check does not run."
    ),
    "Исправить значения на утверждённые или добавить пропущенные в "
    "список: SELECT DISTINCT поле FROM ... WHERE btrim(поле) <> '' "
    "ORDER BY 1.": (
        "Fix the values to the approved ones or add the missing ones to the "
        "list: SELECT DISTINCT field FROM ... WHERE btrim(field) <> '' "
        "ORDER BY 1."
    ),
    "Значения-заглушки": "Placeholder values",
    "Вместо NULL записано «нет данных», «-», «?» или «N/A».": (
        "\"no data\", \"-\", \"?\" or \"N/A\" is written instead of NULL."
    ),
    "Проверка ищет текстовые значения, которыми заменяют пропуск: "
    "«нет данных», «нет», «неизвестно», дефисы, вопросительный знак, "
    "«n/a», «null». Для фильтров и соединений это обычные строки, "
    "поэтому IS NULL их не находит, а группировка и сводки считают их "
    "заполненными: категория «нет данных» попадает в отчёты как "
    "настоящее значение и завышает полноту данных.": (
        "The check looks for text values used instead of a gap: \"no data\", "
        "\"none\", \"unknown\", dashes, a question mark, \"n/a\", \"null\". For "
        "filters and joins these are ordinary strings, so IS NULL does not "
        "find them, while grouping and summaries count them as filled: the "
        "\"no data\" category gets into reports as a real value and inflates "
        "data completeness."
    ),
    "Заменить заглушки на NULL или на реальное значение: UPDATE ... SET "
    "поле = NULL WHERE btrim(поле) ~* '^(нет|неизвестно|-|n/a)$'.": (
        "Replace the placeholders with NULL or a real value: UPDATE ... SET "
        "field = NULL WHERE btrim(field) ~* '^(нет|неизвестно|-|n/a)$'."
    ),
    "Значения не по шаблону": "Values that break the pattern",
    "Значение не совпадает с шаблоном из настроек.": (
        "The value does not match the pattern from the settings."
    ),
    "Проверка сверяет текстовые значения с регулярными выражениями из "
    "настроек — кадастровыми номерами, ИНН, телефонами, адресами "
    "электронной почты. Шаблоны задаются в окне «Пороги», по строке на "
    "поле в виде «колонка | выражение»; вместо имени колонки можно "
    "указать *, тогда шаблон применяется ко всем текстовым столбцам. "
    "Значения не по шаблону обычно означают опечатку или лишний "
    "текст в поле и ломают формальную проверку и обмен данными. Пока "
    "шаблоны не заданы, проверка не выполняется.": (
        "The check matches text values against regular expressions from the "
        "settings — cadastral numbers, tax IDs, phone numbers, e-mail "
        "addresses. The patterns are set in the Thresholds dialog, one line per "
        "field as \"column | expression\"; instead of a column name you can put "
        "*, then the pattern applies to all text columns. Values that break the "
        "pattern usually mean a typo or extra text in the field and break formal "
        "validation and data exchange. While no patterns are set the check does "
        "not run."
    ),
    "Привести значения к утверждённому формату: SELECT * FROM ... "
    "WHERE поле !~ '<шаблон>' — или задать шаблон точнее, если поле "
    "допускает несколько форм записи.": (
        "Bring the values to the approved format: SELECT * FROM ... "
        "WHERE field !~ '<pattern>' — or set the pattern more precisely if the "
        "field allows several forms."
    ),
    "Полностью пустые строки": "Completely empty rows",
    "В записи нет ни одного заполненного атрибутивного поля.": (
        "The record has no filled attribute field at all."
    ),
    "Проверка считает объекты, у которых все атрибутивные столбцы "
    "(все, кроме геометрического) пусты или состоят из пробелов. "
    "Такие строки остаются после неудачного импорта, удаления "
    "атрибутов или создания объекта без ввода данных: на карте это "
    "безымянный объект, в таблице — мусорная запись, а в сводках — "
    "лишний объект без категории.": (
        "The check counts features whose attribute columns (all except the "
        "geometry one) are empty or consist of spaces. Such rows are left after "
        "a failed import, attribute deletion or creating a feature without "
        "entering data: on the map it is a nameless feature, in the table a "
        "junk record and in summaries an extra feature without a category."
    ),
    "Просмотреть найденные объекты на карте и заполнить или удалить "
    "их: SELECT * FROM ... WHERE все атрибутивные столбцы пусты.": (
        "Review the found features on the map and fill or delete them: "
        "SELECT * FROM ... WHERE all attribute columns are empty."
    ),
    "Невалидные индексы": "Invalid indexes",
    "В таблице есть индекс с признаком indisvalid = false.": (
        "The table has an index with indisvalid = false."
    ),
    "Индекс невалиден, если CREATE INDEX CONCURRENTLY был прерван или упал: в каталоге такая запись остаётся, но планировщик её не использует. Вставка продолжает платить за обслуживание индекса, а поиск по нему идёт полным перебором: таблица растёт, запросы замедляются без пользы от индекса. Проверка смотрит на pg_index.indisvalid и не читает данные.": (
        "An index is invalid when CREATE INDEX CONCURRENTLY was interrupted or failed: the catalog keeps the entry, but the planner does not use it. Inserts keep paying for index maintenance while lookups fall back to a full scan: the table grows and queries slow down without any benefit from the index. The check reads pg_index.indisvalid and does not touch the data."
    ),
    "Пересоздать индекс без блокировки: DROP INDEX CONCURRENTLY <индекс>; CREATE INDEX CONCURRENTLY ... USING gist (geom).": (
        "Recreate the index without locking: DROP INDEX CONCURRENTLY <index>; CREATE INDEX CONCURRENTLY ... USING gist (geom)."
    ),
    "Последовательность отстаёт от max()": "Sequence lags behind max()",
    "Последнее значение sequence меньше максимума в столбце.": (
        "The sequence last_value is below the column maximum."
    ),
    "Проверка сравнивает last_value связанной последовательности с максимумом столбца, к которому она привязана (serial, identity). Если последовательность отстаёт, следующий INSERT упадёт на конфликте ключа. Так бывает после COPY и восстановления дампа, когда данные пришли с явными идентификаторами, а последовательность не двигали. Проверка работает по каталогу, данные не изменяются.": (
        "The check compares the last_value of the attached sequence with the maximum of the column it belongs to (serial, identity). When the sequence lags behind, the next INSERT fails with a unique key conflict. This happens after COPY and dump restores where the rows came with explicit identifiers and the sequence was never advanced. The check runs over the catalog and does not modify the data."
    ),
    "Подтянуть последовательность к данным: SELECT setval('<последовательность>', (SELECT max(<столбец>) FROM <таблица>)).": (
        "Move the sequence up to the data: SELECT setval('<sequence>', (SELECT max(<column>) FROM <table>))."
    ),
    "Autovacuum отключён или не работал": "Autovacuum disabled or not running",
    "Вакуума не было дольше порога или он запрещён опциями таблицы.": (
        "No vacuum for longer than the threshold or disabled by table options."
    ),
    "Проверка ищет таблицы, у которых autovacuum выключен через reloptions (autovacuum_enabled=false) или у которых есть мёртвые строки и нет вакуума дольше порога из настроек — по умолчанию 7 дней. Свежая таблица без мёртвых строк не считается проблемой. Без очистки мёртвые строки остаются в страницах: таблица пухнет, карта и выборки читают лишние страницы, а проверки качества идут дольше. Сведения берутся из pg_stat_user_tables.": (
        "The check looks for tables where autovacuum is disabled through reloptions (autovacuum_enabled=false) or that hold dead rows and have had no vacuum for longer than the threshold from the settings — 7 days by default. A fresh table without dead rows is not flagged. Without cleanup dead rows stay in the pages: the table bloats, the map and selections read extra pages and quality checks take longer. The information comes from pg_stat_user_tables."
    ),
    "Включить autovacuum для таблицы: ALTER TABLE ... SET (autovacuum_enabled = true) и выполнить VACUUM (ANALYZE) ...; при сильном раздутии — VACUUM FULL или pg_repack.": (
        "Enable autovacuum for the table: ALTER TABLE ... SET (autovacuum_enabled = true) and run VACUUM (ANALYZE) ...; with heavy bloat use VACUUM FULL or pg_repack."
    ),
    "Нет CLUSTER по GiST": "No CLUSTER by GiST",
    "Таблица не кластеризована по пространственному индексу.": (
        "The table is not clustered by its spatial index."
    ),
    "Проверка ищет таблицы с GiST-индексом по геометрии, который не помечен как кластерный (pg_index.indisclustered). После CLUSTER строки лежат в порядке индекса, и выборка по рамке читает несколько страниц подряд вместо сотен разбросанных: отрисовка карты и фильтры по bbox идут заметно быстрее. Признак сбрасывается после VACUUM FULL и пересоздания таблицы.": (
        "The check looks for tables with a GiST index on the geometry that is not marked as clustered (pg_index.indisclustered). After CLUSTER the rows are stored in index order, and a bounding box query reads a few consecutive pages instead of hundreds of scattered ones: map drawing and bbox filters get noticeably faster. The flag is reset by VACUUM FULL and by recreating the table."
    ),
    "Кластеризовать таблицу по индексу: CLUSTER <схема>.<таблица> USING <gist-индекс>; на большой таблице без блокировки — pg_repack --table ... --order-by geom.": (
        "Cluster the table by the index: CLUSTER <schema>.<table> USING <gist-index>; on a large table without locking use pg_repack --table ... --order-by geom."
    ),
    "Раздутые индексы": "Bloated indexes",
    "Индексы по размеру превышают порог от объёма данных.": (
        "Indexes exceed the configured share of the table data size."
    ),
    "Проверка сравнивает размер каждого индекса с объёмом данных таблицы (pg_relation_size) и помечает индексы больше порога из настроек — по умолчанию 100 % от данных. Таблицы меньше 1 МБ пропускаются: на них индекс всегда больше самих данных. Индексы растут от частых UPDATE и DELETE: освободившееся место не возвращается, и каждый поиск читает пустые страницы. Оценка по размеру не требует расширения pgstattuple; точную карту листьев даёт SELECT * FROM pgstatindex('<индекс>') из pgstattuple.": (
        "The check compares the size of every index with the size of the table data (pg_relation_size) and flags indexes larger than the threshold from the settings — 100 % of the data by default. Tables under 1 MB are skipped: on them an index is always bigger than the data itself. Indexes grow with frequent UPDATE and DELETE: the freed space is not returned and every lookup reads empty pages. The size estimate needs no pgstattuple extension; the exact leaf map comes from SELECT * FROM pgstatindex('<index>') in pgstattuple."
    ),
    "Пересоздать индекс без блокировки: REINDEX INDEX CONCURRENTLY <индекс> или pg_repack --table ... .": (
        "Recreate the index without locking: REINDEX INDEX CONCURRENTLY <index> or pg_repack --table ... ."
    ),
    "Проверки PostgreSQL": "PostgreSQL checks",
    "Давность вакуума, дней": "Vacuum age, days",
    "Размер индексов от данных, %": "Index size vs data, %",
    "Если в таблице есть мёртвые строки и вакуума не было дольше этого числа дней, проверка «Autovacuum отключён или не работал» отметит таблицу. По умолчанию 7 дней.": (
        "If a table holds dead rows and has had no vacuum for longer than this number of days, the \"Autovacuum disabled or not running\" check flags it. 7 days by default."
    ),
    "Индекс, размер которого больше этого процента от объёма данных таблицы, считается раздутым: свободное место от UPDATE и DELETE не возвращается, и поиск читает пустые страницы. Таблицы меньше 1 МБ не проверяются — на них индекс всегда больше данных. Проверка «Раздутые индексы». По умолчанию 100 %.": (
        "An index larger than this percentage of the table data size counts as bloated: the space freed by UPDATE and DELETE is not returned and lookups read empty pages. Tables under 1 MB are not checked — an index there is always larger than the data. Check \"Bloated indexes\". 100 % by default."
    ),
    "Полностью пустой столбец": "Completely empty column",
    "В столбце нет ни одного заполненного значения.": "The column has no filled value at all.",
    "Проверка находит атрибутивные столбцы, у которых все значения NULL: поле объявлено, но данные в него никогда не попадали — признак незавершённого импорта или поля, которое не заполняет источник. Пустой столбец занимает место в каждой строке, попадает в выгрузки и выборки пустой колонкой, а фильтры и сводки по нему всегда дают NULL. Строки пустой таблицы не считаются.": (
        "The check finds attribute columns where every value is NULL: the field is declared but no data ever got into it — a sign of an unfinished import or a field the source does not fill. An empty column takes space in every row, shows up as an empty column in exports and selections, and filters and summaries over it always return NULL. Rows of an empty table are not counted."
    ),
    "Заполнить столбец из источника или убрать его из таблицы: ALTER TABLE ... DROP COLUMN ... — если поле не нужно.": (
        "Fill the column from the source or remove it from the table: ALTER TABLE ... DROP COLUMN ... — if the field is not needed."
    ),
    "Отрицательные и вне диапазона значения": "Negative and out-of-range values",
    "Число меньше нуля или выходит за границы из настроек.": "The number is below zero or outside the configured bounds.",
    "Проверка смотрит на числовые столбцы: значения меньше нуля считаются проблемой всегда — площади, расстояния, население и коды не бывают отрицательными, а минус обычно появляется от ошибки расчёта или формата. Если для столбца задан диапазон в окне «Пороги» («Диапазоны числовых полей: колонка | мин | макс»), проверяются его границы, а не ноль: так ловятся выбросы вроде года 2062 или площади в квадратных километрах вместо метров.": (
        "The check looks at numeric columns: values below zero always count as a problem — areas, distances, population and codes are never negative, and a minus usually comes from a calculation or format error. When a range is set for the column in the Thresholds dialog (\"Numeric field ranges: column | min | max\"), its bounds are checked instead of zero: this catches outliers such as the year 2062 or an area in square kilometres instead of metres."
    ),
    "Исправить значения вручную или заменить невозможные на NULL: UPDATE ... SET поле = NULL WHERE поле < 0.": (
        "Fix the values by hand or replace impossible ones with NULL: UPDATE ... SET field = NULL WHERE field < 0."
    ),
    "Невидимые символы": "Invisible characters",
    "В тексте есть zero-width space, BOM или мягкий перенос.": "The text holds a zero-width space, a BOM or a soft hyphen.",
    "Проверка ищет невидимые символы, которые не ловит проверка управляющих: пробел нулевой ширины (U+200B), метка порядка байтов (U+FEFF) и мягкий перенос (U+00AD). Они приходят при копировании из Word, PDF и веб-страниц, глазом не видны, но ломают сравнение строк, поиск по точному значению и соединение таблиц: «Москва» с невидимым символом не равна «Москва».": (
        "The check looks for invisible characters that the control character check does not catch: a zero-width space (U+200B), a byte order mark (U+FEFF) and a soft hyphen (U+00AD). They come in when copying from Word, PDF and web pages, are invisible to the eye, but break string comparison, exact value search and table joins: \"Москва\" with an invisible character is not equal to \"Москва\"."
    ),
    "Удалить невидимые символы: UPDATE ... SET поле = regexp_replace(поле, E'[\\u200B\\uFEFF\\u00AD]', '', 'g').": (
        "Remove the invisible characters: UPDATE ... SET field = regexp_replace(field, E'[\\u200B\\uFEFF\\u00AD]', '', 'g')."
    ),
    "Почти дубликаты (опечатки)": "Near duplicates (typos)",
    "Значения похожи по триграммам — вероятна опечатка.": "The values are trigram-similar — a typo is likely.",
    "Проверка ищет пары значений одного текстового столбца, у которых сходство триграмм выше порога из настроек — по умолчанию 60 %. Так находятся опечатки, которые точное сравнение не видит: «Масква» и «Москва», «ООО Ромашка» и «ООО Ромашко». Совпадения с разным регистром и пробелами по краям из сравнения исключены — для них есть отдельная проверка. Нужно расширение pg_trgm; если оно установлено, но не считает кириллицу словами (так бывает на Windows-серверах), берётся расстояние Левенштейна из fuzzystrmatch. Без обоих расширений проверка не выполняется. Проверка тяжёлая (соединение таблицы с самой собой), поэтому по умолчанию выключена.": (
        "The check looks for pairs of values in the same text column whose trigram similarity is above the threshold from the settings — 60 % by default. This finds typos that an exact comparison cannot see: \"Масква\" and \"Москва\", \"ООО Ромашка\" and \"ООО Ромашко\". Matches that differ only by case and edge spaces are excluded from the comparison — a separate check covers them. Requires the pg_trgm extension; when it is installed but does not treat Cyrillic as words (which happens on Windows servers), the Levenshtein distance from fuzzystrmatch is used. Without either extension the check does not run. The check is heavy (it joins the table with itself), so it is switched off by default."
    ),
    "Посмотреть пары и исправить опечатку: SELECT * FROM ... a JOIN ... b ON similarity(lower(a.поле), lower(b.поле)) > 0.6.": (
        "Review the pairs and fix the typo: SELECT * FROM ... a JOIN ... b ON similarity(lower(a.field), lower(b.field)) > 0.6."
    ),
    "Столбец-константа": "Constant column",
    "Во всех строках столбца одно и то же значение.": "Every row of the column holds the same value.",
    "Проверка ищет столбцы, где при наличии данных во всех строках стоит одно и то же значение: категория «не указано», давление по умолчанию, копия одного поля в другое. Обычно это признак сломанного источника или ошибочного преобразования при импорте; такой столбец не несёт смысла, но попадает в сводки и путает пользователя.": (
        "The check looks for columns where, with data present, every row holds one and the same value: the category \"not specified\", a default pressure, a copy of one field into another. Usually this is a sign of a broken source or a wrong conversion on import; such a column carries no meaning yet gets into summaries and confuses the user."
    ),
    "Понять, почему значение одно, и заполнить поле настоящими данными или убрать его: SELECT поле, count(*) FROM ... GROUP BY 1.": (
        "Find out why the value is one and fill the field with real data or drop it: SELECT field, count(*) FROM ... GROUP BY 1."
    ),
    "Нарушен порядок дат": "Date order is broken",
    "Конец периода раньше начала.": "The end of the period is earlier than the start.",
    "Проверка сравнивает пары столбцов с датами, заданные в окне «Пороги» («Пары дат: начало | конец»), и считает строки, где дата окончания раньше даты начала. Так выглядят опечатки в годах, перепутанные местами поля и импорт из двух источников с разными форматами дат. Пока пары не заданы, проверка не выполняется.": (
        "The check compares pairs of date columns set in the Thresholds dialog (\"Date pairs: start | end\") and counts rows where the end date is earlier than the start date. This is how year typos look, swapped fields and an import from two sources with different date formats. While no pairs are set the check does not run."
    ),
    "Поменять даты местами или исправить ошибочную: SELECT * FROM ... WHERE конец < начало.": (
        "Swap the dates or fix the wrong one: SELECT * FROM ... WHERE end < start."
    ),
    "Диапазоны числовых полей: колонка | мин | макс": "Numeric field ranges: column | min | max",
    "Пары дат: начало | конец": "Date pairs: start | end",
    "Порог сходства (триграммы), %": "Similarity threshold (trigrams), %",
    "Диапазоны для проверки «Отрицательные и вне диапазона значения»: колонка, вертикальная черта, минимум, черта, максимум, например area|0|1000000. Любая граница может быть пустой — тогда она не проверяется. Колонки без диапазона проверяются на отрицательные значения; * задаёт диапазон для всех числовых столбцов.": (
        "Ranges for the \"Negative and out-of-range values\" check: column, vertical bar, minimum, bar, maximum, for example area|0|1000000. Either bound may be empty — then it is not checked. Columns without a range are checked for negative values; * sets the range for all numeric columns."
    ),
    "Пары столбцов для проверки «Нарушен порядок дат»: в каждой строке сначала колонка с началом периода, потом вертикальная черта и колонка с концом, например date_start|date_end. Пока пары не заданы, проверка не выполняется.": (
        "Column pairs for the \"Date order is broken\" check: in every line the period start column, then a vertical bar and the end column, for example date_start|date_end. While no pairs are set the check does not run."
    ),
    "Чем выше порог, тем строже поиск опечаток по сходству триграмм: при 60 % «Масква» ловится к «Москве», а «ООО Ромашка» к «ООО Ромашко». Проверка «Почти дубликаты (опечатки)», нужен pg_trgm. По умолчанию 60 %.": (
        "The higher the threshold, the stricter the typo search by trigram similarity: at 60 % \"Масква\" is matched to \"Москва\" and \"ООО Ромашка\" to \"ООО Ромашко\". Check \"Near duplicates (typos)\", requires pg_trgm. 60 % by default."
    ),
    "UNLOGGED-таблица": "UNLOGGED table",
    "Таблица создана как UNLOGGED — теряется при сбое сервера.": "The table is UNLOGGED — it is lost on a server crash.",
    "Проверка ищет таблицы с pg_class.relpersistence = 'u'. В UNLOGGED-таблицу не пишется журнал WAL: вставка идёт быстрее, но при аварийном завершении сервера PostgreSQL очищает такую таблицу, а потоковая репликация её не переносит. Для рабочего слоя это потеря данных, поэтому UNLOGGED годятся только для временных копий и кэша.": (
        "The check looks for tables with pg_class.relpersistence = 'u'. An UNLOGGED table does not write the WAL: inserts are faster, but after a server crash PostgreSQL truncates the table and streaming replication does not carry it. For a working layer this is data loss, so UNLOGGED is only good for temporary copies and caches."
    ),
    "Перевести в обычную таблицу: ALTER TABLE <схема>.<таблица> SET LOGGED — переписывает таблицу и блокирует запись на время операции.": (
        "Convert it to an ordinary table: ALTER TABLE <schema>.<table> SET LOGGED — rewrites the table and blocks writes for the duration."
    ),
    "Неиспользуемые индексы": "Unused indexes",
    "Индекс ни разу не использовался (idx_scan = 0).": "The index has never been used (idx_scan = 0).",
    "Проверка смотрит в pg_stat_user_indexes: индекс с idx_scan = 0 с момента сброса статистики никем не читался. Каждая вставка, обновление и удаление поддерживает такой индекс, он занимает место и замедляет запись, а поиск его не использует. Индексы, поддерживающие ограничения PRIMARY KEY и UNIQUE, из проверки исключены. Если статистика сбрасывалась недавно (pg_stat_reset), ноль может быть временным — проверьте на периоде работы.": (
        "The check reads pg_stat_user_indexes: an index with idx_scan = 0 since the statistics were reset has never been read. Every insert, update and delete maintains such an index, it takes space and slows writes down, while lookups do not use it. Indexes that back PRIMARY KEY and UNIQUE constraints are excluded. If the statistics were reset recently (pg_stat_reset), the zero may be temporary — check over a period of work."
    ),
    "Удалить индекс без блокировки: DROP INDEX CONCURRENTLY <схема>.<индекс>.": (
        "Drop the index without locking: DROP INDEX CONCURRENTLY <schema>.<index>."
    ),
    "Дублирующиеся индексы": "Duplicate indexes",
    "Два индекса построены на одинаковых столбцах.": "Two indexes are built on the same columns.",
    "Проверка сравнивает pg_index: если у двух индексов одной таблицы совпадают столбцы (indkey) и классы операторов (indclass), это дубликаты. Планировщик использует только один из них, а место и нагрузку на запись платят оба. Обычно так остаётся после ручного CREATE INDEX по уже проиндексированному столбцу или после смены типа индекса.": (
        "The check compares pg_index: when two indexes of one table have the same columns (indkey) and operator classes (indclass), they are duplicates. The planner uses only one of them, but both take space and pay the write cost. Usually this stays behind after a manual CREATE INDEX on an already indexed column or after an index type change."
    ),
    "Оставить один индекс, остальные удалить: DROP INDEX CONCURRENTLY <лишний>.": (
        "Keep one index and drop the rest: DROP INDEX CONCURRENTLY <extra>."
    ),
    "Устаревший PostGIS": "Outdated PostGIS",
    "Версия PostGIS ниже 3.4.": "The PostGIS version is below 3.4.",
    "Проверка сверяет версию расширения из pg_extension.extversion с 3.4. Старые версии не получают исправлений ошибок и уязвимостей, а часть функций недоступна: ST_IsValidData, ST_CoverageInvalidEdges, ускоренные агрегации. Проверка показывается только для таблиц с геометрией; если PostGIS в базе не установлен, проблемой не считается.": (
        "The check compares the extension version from pg_extension.extversion with 3.4. Old versions get no bug and security fixes, and part of the functions is unavailable: ST_IsValidData, ST_CoverageInvalidEdges, faster aggregates. The check is shown only for tables with geometry; when PostGIS is not installed in the database it is not treated as a problem."
    ),
    "Обновить расширение: ALTER EXTENSION postgis UPDATE TO '<версия>'.": (
        "Update the extension: ALTER EXTENSION postgis UPDATE TO '<version>'."
    ),
    "Долгие транзакции": "Long transactions",
    "Транзакция держит блокировку таблицы дольше порога.": "A transaction holds a lock on the table longer than the threshold.",
    "Проверка связана pg_stat_activity и pg_locks: ищет транзакцию, у которой xact_start старше порога из настроек — по умолчанию 5 минут, — и которая держит блокировку этой таблицы. Долгая транзакция не даёт VACUUM очистить мёртвые строки, блокирует ALTER TABLE и правку слоя в QGIS, и таблица пухнет на глазах. Даже простаивающая транзакция (idle in transaction) держит блокировки до конца.": (
        "The check joins pg_stat_activity and pg_locks: it looks for a transaction whose xact_start is older than the threshold from the settings — 5 minutes by default — and that holds a lock on this table. A long transaction keeps VACUUM from cleaning dead rows, blocks ALTER TABLE and editing the layer in QGIS, and the table bloats while it runs. Even an idle transaction (idle in transaction) holds its locks until it ends."
    ),
    "Найти и завершить сессию: SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE pid = <pid>, — или дождаться конца транзакции.": (
        "Find the session and terminate it: SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE pid = <pid>, — or wait for the transaction to end."
    ),
    "Долгая транзакция, минут": "Long transaction, minutes",
    "Если транзакция держит блокировку таблицы дольше этого числа минут, проверка «Долгие транзакции» отметит её: пока она идёт, VACUUM не может очистить мёртвые строки, а ALTER TABLE и правка слоя ждут. По умолчанию 5 минут.": (
        "If a transaction holds a lock on the table for longer than this number of minutes, the \"Long transactions\" check flags it: while it runs, VACUUM cannot clean dead rows and ALTER TABLE and layer editing wait. 5 minutes by default."
    ),
    "Точки в (0, 0)": "Points at (0, 0)",
    "Центр объекта лежит точно в нулевых координатах.": "The feature centre lies exactly at zero coordinates.",
    "Проверка ищет объекты, у которых центроид ровно в точке (0, 0). Это Null Island — координаты-заглушка, которая появляется, когда геокодер не нашёл адрес или при импорте не заполнили координаты. Объект висит в Гвинейском заливе, а на карте его не видно: «Приблизить к слою» уводит камеру к нулю, отчёт показывает объект, которого нет на местности.": (
        "The check looks for features whose centroid is exactly at (0, 0). This is Null Island — placeholder coordinates that appear when a geocoder found no address or coordinates were not filled on import. The feature hangs in the Gulf of Guinea and cannot be seen on the map: \"Zoom to layer\" moves the camera to zero and reports show a feature that does not exist on the ground."
    ),
    "Найти объекты на карте и исправить координаты вручную или перезалить из источника: SELECT * FROM ... WHERE ST_X(ST_Centroid(geom)) = 0 AND ST_Y(ST_Centroid(geom)) = 0.": (
        "Find the features on the map and fix the coordinates by hand or reload from the source: SELECT * FROM ... WHERE ST_X(ST_Centroid(geom)) = 0 AND ST_Y(ST_Centroid(geom)) = 0."
    ),
    "Аномально большой объект": "Abnormally large feature",
    "Площадь или длина объекта выше среднего более чем на три сигмы.": "The area or length is more than three sigma above average.",
    "Для полигонального или линейного слоя считается средняя площадь (длина) и её стандартное отклонение, затем ищутся объекты больше среднего +3σ. Так выглядит объект, который по ошибке объединили с соседями, или единичный полигон, поглотивший весь район: слой тяжелеет, а карта и сводки по площади врут. Число сигм — порог из настроек, по умолчанию 3.": (
        "For a polygon or line layer the mean area (length) and its standard deviation are calculated, then features larger than mean +3σ are searched for. This is how a feature merged with its neighbours by mistake looks, or a single polygon that swallowed a whole district: the layer gets heavy and the map and area summaries lie. The number of sigmas is the threshold from the settings, 3 by default."
    ),
    "Проверить крупные объекты на карте и разделить или обрезать их: ST_Subdivide(geom, <число вершин>) либо правка в редакторе QGIS.": (
        "Review the large features on the map and split or clip them: ST_Subdivide(geom, <vertices>) or edit in the QGIS editor."
    ),
    "Полигон внутри полигона": "Polygon inside a polygon",
    "Один полигон целиком лежит внутри другого полигона слоя.": "One polygon lies entirely inside another polygon of the layer.",
    "Проверка ищет пары полигонов одного слоя, где меньший целиком помещается в большем (ST_Contains) и дыры в родителе нет. Обычно это ошибка слияния или наложения: внутри района остался дублирующий объект, площадь считается дважды, а подписи накладываются. Проверка тяжёлая — соединение таблицы с самой собой, поэтому по умолчанию выключена.": (
        "The check looks for pairs of polygons of one layer where the smaller one fits entirely inside the larger one (ST_Contains) and there is no hole in the parent. Usually this is a merge or overlay error: a duplicate feature stayed inside a district, the area is counted twice and labels overlap. The check is heavy — it joins the table with itself — so it is switched off by default."
    ),
    "Найти пары запросом SELECT a.id, b.id FROM ... a JOIN ... b ON a.geom && b.geom AND ST_Contains(a.geom, b.geom) и удалить лишний внутренний объект или вырезать его дырой в родителе.": (
        "Find the pairs with SELECT a.id, b.id FROM ... a JOIN ... b ON a.geom && b.geom AND ST_Contains(a.geom, b.geom) and delete the extra inner feature or cut it out as a hole in the parent."
    ),
    "Пространственные выбросы": "Spatial outliers",
    "Объект находится далеко от основной массы слоя.": "The feature is far away from the bulk of the layer.",
    "Проверка находит центроид всего слоя (ST_Centroid(ST_Collect)), считает расстояние от него до каждого объекта и помечает объекты дальше среднего расстояния +3σ. Так ловятся единичные объекты с битыми координатами: перепутанные оси, лишний ноль в разряде, чужой район. «Показать все объекты» из-за такого объекта показывает всю карту, а фильтры по рамке читают лишние строки.": (
        "The check finds the centroid of the whole layer (ST_Centroid(ST_Collect)), measures the distance from it to every feature and flags features further than the mean distance +3σ. This catches single features with broken coordinates: swapped axes, an extra zero in a digit, a wrong district. Because of such a feature \"Show all features\" shows the whole map and bounding box filters read extra rows."
    ),
    "Проверить найденные объекты на карте и исправить координаты: SELECT * FROM ... ORDER BY ST_Distance(ST_Centroid(geom), (SELECT ST_Centroid(ST_Collect(geom)) FROM ...)) DESC LIMIT 50.": (
        "Review the found features on the map and fix the coordinates: SELECT * FROM ... ORDER BY ST_Distance(ST_Centroid(geom), (SELECT ST_Centroid(ST_Collect(geom)) FROM ...)) DESC LIMIT 50."
    ),
    "Висячие концы линий": "Dangling line ends",
    "Конец линии ни с одной другой линией не соединён.": "An end of the line is not connected to any other line.",
    "Проверка ищет линии, у которых начало или конец не пересекается ни с одной другой линией слоя (ST_StartPoint / ST_EndPoint и NOT EXISTS по ST_Intersects). Так выглядят разорванные дороги, реки и сети после обрезки или склейки: маршрутизация не проходит через разрыв, а анализ сети разбивает слой на куски. Проверка только для LINESTRING и тяжёлая (каждая линия сверяется со слоем), поэтому по умолчанию выключена.": (
        "The check looks for lines whose start or end does not intersect any other line of the layer (ST_StartPoint / ST_EndPoint with NOT EXISTS over ST_Intersects). This is how broken roads, rivers and networks look after clipping or merging: routing does not pass through the gap and network analysis splits the layer into pieces. The check covers LINESTRING only and is heavy (every line is compared with the layer), so it is switched off by default."
    ),
    "Найти концы и сшить линии: ST_Snap(a.geom, b.geom, <допуск>) или продлить линию до соседней в редакторе QGIS.": (
        "Find the ends and stitch the lines: ST_Snap(a.geom, b.geom, <tolerance>) or extend the line to its neighbour in the QGIS editor."
    ),
    "Пересечения линий вне узлов": "Line crossings outside nodes",
    "Линии пересекаются без общей узловой точки.": "Lines cross without a shared node point.",
    "Проверка ищет пары линий одного слоя, которые пересекаются (ST_Crosses), но не имеют общей вершины в месте пересечения: граф получается разорванным. Так выглядят дороги и сети, нарисованные разными людьми или импортированные из разных источников: на карте перекрёсток есть, а для маршрутизации его нет. Проверка тяжёлая (соединение таблицы с самой собой), по умолчанию выключена.": (
        "The check looks for pairs of lines of one layer that cross (ST_Crosses) but share no vertex at the crossing point: the graph comes out broken. This is how roads and networks drawn by different people or imported from different sources look: the crossing exists on the map but not for routing. The check is heavy (it joins the table with itself) and is switched off by default."
    ),
    "Найти пары запросом SELECT a.id, b.id FROM ... a JOIN ... b ON a.geom && b.geom AND ST_Crosses(a.geom, b.geom) и разрезать линии в точке пересечения (ST_Node или ST_Split).": (
        "Find the pairs with SELECT a.id, b.id FROM ... a JOIN ... b ON a.geom && b.geom AND ST_Crosses(a.geom, b.geom) and split the lines at the crossing point (ST_Node or ST_Split)."
    ),
    "Щели в покрытии": "Gaps in the coverage",
    "Дыра полигона не покрыта ни одним соседним полигоном.": "A hole of a polygon is not covered by any neighbouring polygon.",
    "Проверка разбирает внутренние кольца полигонов (ST_DumpRings) и ищет дыры, которые не покрывает ни один другой полигон слоя. В корректном покрытии дыра — это соседний объект или вырез, но если не покрыта — на месте дыры щель: площадь потеряна, объект на карте выглядит дырявым, а наложение с соседями даёт разрывы. Проверка тяжёлая, по умолчанию выключена.": (
        "The check dumps the interior rings of polygons (ST_DumpRings) and looks for holes that no other polygon of the layer covers. In a proper coverage a hole is a neighbouring feature or a cut-out, but when it is not covered the hole is a gap: the area is lost, the feature looks perforated on the map and overlaying it with neighbours leaves gaps. The check is heavy and is switched off by default."
    ),
    "Залить дыру (ST_MakePolygon(ST_ExteriorRing(geom))) или нарезать покрытие заново: ST_Union соседей с последующим ST_Difference.": (
        "Fill the hole (ST_MakePolygon(ST_ExteriorRing(geom))) or rebuild the coverage: ST_Union of the neighbours followed by ST_Difference."
    ),
    "Плоская 3D-геометрия": "Flat 3D geometry",
    "Z есть, но у всех вершин одинаковый — объём нулевой.": "Z is present but the same on every vertex — zero volume.",
    "Проверка ищет объекты с координатой Z (ST_Zmflag 2 или 3), у которых минимальная и максимальная высота совпадают: ST_ZMin = ST_ZMax. Формально геометрия 3D, но объёма у неё нет: модель плоская, объёмные операции и расчёт TIN дают ноль, а часть хранилищ и форматов считает такую геометрию 2D.": (
        "The check looks for features with a Z coordinate (ST_Zmflag 2 or 3) whose minimum and maximum heights match: ST_ZMin = ST_ZMax. Formally the geometry is 3D, but it has no volume: a flat model, volume operations and TIN calculations return zero, and part of storages and formats treat such a geometry as 2D."
    ),
    "Убрать пустую размерность или заполнить высоты: UPDATE ... SET geom = ST_Force2D(geom) — либо задать реальные значения Z.": (
        "Drop the empty dimension or fill the heights: UPDATE ... SET geom = ST_Force2D(geom) — or set real Z values."
    ),
    "Много дыр в полигоне": "Many holes in a polygon",
    "Число внутренних колец полигона выше порога из настроек.": "The number of interior rings is above the threshold from the settings.",
    "Сравнивается ST_NumInteriorRings с порогом из настроек — по умолчанию 10. Полигон с десятками дыр обычно получился после неаккуратного наложения или разности: объект рисуется медленно, объём топологии растёт, а найти настоящую дыру среди десятков мелких невозможно.": (
        "ST_NumInteriorRings is compared with the threshold from the settings — 10 by default. A polygon with dozens of holes usually comes from a careless overlay or difference: the feature draws slowly, topology size grows and finding the real hole among dozens of small ones becomes impossible."
    ),
    "Проверить дыры и удалить лишние: ST_SimplifyPreserveTopology(geom, <допуск>) или пересборка объекта в редакторе QGIS.": (
        "Review the holes and remove the extra ones: ST_SimplifyPreserveTopology(geom, <tolerance>) or rebuild the feature in the QGIS editor."
    ),
    "Порог выбросов, сигм": "Outlier threshold, sigma",
    "Максимум дыр в полигоне": "Maximum holes in a polygon",
    "Сколько стандартных отклонений от среднего считается выбросом: больше порога — объект помечается. Используется проверками «Аномально большой объект» (по площади или длине) и «Пространственные выбросы» (по расстоянию от центроида слоя). По умолчанию 3.": "How many standard deviations from the mean count as an outlier: above the threshold the feature is flagged. Used by the \"Abnormally large feature\" check (area or length) and the \"Spatial outliers\" check (distance from the layer centroid). 3 by default.",
    "Полигон с числом внутренних колец больше этого значения считается проблемным: объект рисуется медленно, а найти среди десятков дыр настоящую невозможно. Проверка «Много дыр в полигоне». По умолчанию 10.": "A polygon with more interior rings than this value counts as a problem: the feature draws slowly and finding the real hole among dozens is impossible. Check \"Many holes in a polygon\". 10 by default.",
    "Циклы и ссылки на себя": "Cycles and self-references",
    "Запись ссылается сама на себя или замыкает цикл в иерархии.": "A record refers to itself or closes a cycle in the hierarchy.",
    "Проверка идёт по парам «ключ | родитель» из окна «Пороги»: например id|parent_id. Для каждой строки строится цепочка родителей, и если она возвращается к самой строке или упирается в уже пройденный элемент, строка попадает в отчёт. Ссылка на себя (parent_id = id) тоже считается. Циклы ломают иерархии и рекурсивные запросы: обход дерева зациклится или упадёт по лимиту. Пока пары не заданы, проверка не выполняется.": (
        "The check works over the \"key | parent\" pairs from the Thresholds dialog, for example id|parent_id. For every row a parent chain is walked, and when it comes back to the row or reaches an element already visited, the row goes into the report. A self-reference (parent_id = id) counts as well. Cycles break hierarchies and recursive queries: a tree walk loops forever or hits the limit. While no pairs are set the check does not run."
    ),
    "Разорвать цикл: у одного из элементов заменить родителя на NULL или на корневой элемент, либо исправить опечатку в идентификаторе: SELECT * FROM ... WHERE id = parent_id.": (
        "Break the cycle: set the parent of one element to NULL or to the root element, or fix a typo in the identifier: SELECT * FROM ... WHERE id = parent_id."
    ),
    "Висячие ссылки": "Dangling references",
    "Значение ссылается на отсутствующую запись справочника.": "The value points to a missing record in the reference list.",
    "Проверка берёт внешние ссылки из окна «Пороги» в виде «колонка | схема.таблица.колонка» (например district_id|public.districts.id) и для каждой непустой ссылки ищет запись в справочной таблице. Если её нет, ссылка висячая: соединение по ней теряет строку, отчёт показывает пустое значение, а фильтры и карты по району не находят объект. Пока ссылки не заданы, проверка не выполняется.": (
        "The check takes external references from the Thresholds dialog in the form \"column | schema.table.column\" (for example district_id|public.districts.id) and looks for each non-empty reference in the reference table. When it is missing, the reference dangles: a join on it loses the row, the report shows an empty value, and filters and maps by district do not find the feature. While no references are set the check does not run."
    ),
    "Найти и исправить ссылку: посмотреть строки и либо поправить код, либо добавить недостающую запись в справочник. Пример поиска: SELECT * FROM ... WHERE NOT EXISTS (SELECT 1 FROM ref WHERE ref.id = t.col).": (
        "Find and fix the reference: review the rows and either fix the code or add the missing record to the reference list. Example search: SELECT * FROM ... WHERE NOT EXISTS (SELECT 1 FROM ref WHERE ref.id = t.col)."
    ),
    "Дубли по ключевым колонкам": "Duplicates by key columns",
    "Несколько записей имеют одинаковый ключ, но разные поля.": "Several records share the same key but differ in other fields.",
    "Наборы ключевых колонок задаются в окне «Пороги»: одна строка — одна группа через запятую, например code или code, region. Проверка группирует строки по ключу и считает группы, где записей больше одной и сами строки при этом различаются (полные копии строк ловит отдельная проверка). Это признак дубля кода с расхождением в остальных полях: отчёты по такому ключу суммируются дважды, а соединение по коду размножает строки. Пока ключи не заданы, проверка не выполняется.": (
        "Key column sets are set in the Thresholds dialog: one line is one group separated by commas, for example code or code, region. The check groups rows by the key and counts groups where there is more than one record and the rows themselves differ (exact duplicate rows are caught by a separate check). This is a sign of a duplicate code with a mismatch in the remaining fields: reports over such a key count twice and a join by code multiplies rows. While no keys are set the check does not run."
    ),
    "Найти группы SELECT ключ, count(*) FROM ... GROUP BY ключ HAVING count(*) > 1 и решить, какую запись оставить; затем удалить лишние или свести их в одну.": (
        "Find the groups SELECT key, count(*) FROM ... GROUP BY key HAVING count(*) > 1 and decide which record to keep; then delete the extra ones or merge them into one."
    ),
    "Копия одного поля в другое": "Copy of one field into another",
    "Два поля совпадают во всех строках — признак копии.": "Two fields match in every row — a sign of a copy.",
    "Пары полей задаются в окне «Пороги» как «колонка1 | колонка2». Если значения равны во всех строках таблицы, проверка считает это копией: скорее всего поле заполнили из другого при импорте или правкой в редакторе, и один из столбцов лишний. Копия не добавляет данных, раздувает таблицу и путает пользователя, какой столбец настоящий.": (
        "Field pairs are set in the Thresholds dialog as \"column1 | column2\". When the values match in every row of the table, the check treats it as a copy: most likely the field was filled from another one on import or by editing, and one of the columns is redundant. A copy adds no data, bloats the table and makes it unclear which column is the real one."
    ),
    "Понять, какое поле настоящее, и убрать лишнее или заполнить его своими данными: ALTER TABLE ... DROP COLUMN ... .": (
        "Decide which field is the real one and drop the extra one or fill it with its own data: ALTER TABLE ... DROP COLUMN ... ."
    ),
    "Нули вместо пропусков": "Zeros instead of gaps",
    "В числовом поле стоит ноль там, где могло быть NULL.": "A numeric field holds zero where NULL could be expected.",
    "Проверка ищет нули в числовых столбцах. Ноль в площади, населении, номере или количестве часто означает «неизвестно», а подсчёты понимают его как число: сумма и среднее искажаются, а фильтр «заполнено» считает строку заполненной. Обычно ноль приходит из импорта заглушкой вместо пустого значения.": (
        "The check looks for zeros in numeric columns. A zero in area, population, number or count often means \"unknown\", while summaries treat it as a number: sums and averages get distorted and a \"filled\" filter counts the row as filled. A zero usually comes from an import that put a placeholder instead of an empty value."
    ),
    "Заменить заглушки на NULL, если это пропуск: UPDATE ... SET поле = NULL WHERE поле = 0.": (
        "Replace the placeholders with NULL if this is a gap: UPDATE ... SET field = NULL WHERE field = 0."
    ),
    "Потерянные ведущие нули": "Lost leading zeros",
    "Код короче самого длинного в столбце на один знак.": "A code is one character shorter than the longest in the column.",
    "Проверка смотрит на текстовые столбцы, где значения состоят только из цифр: если длина кода равна максимальной длине в столбце минус один, знак потерялся. Так выглядят коды после импорта в числовое поле или из Excel: «77:01:1:123» превратился в «77011123», и код больше не совпадает со справочником.": (
        "The check looks at text columns whose values consist of digits only: when the code length equals the maximum length in the column minus one, a character was lost. This is how codes look after an import into a numeric field or from Excel: \"77:01:1:123\" became \"77011123\" and the code no longer matches the reference list."
    ),
    "Дополнить код до нужной длины ведущими нулями: UPDATE ... SET поле = lpad(поле, <длина>, '0') WHERE length(поле) = <длина> - 1.": (
        "Pad the code with leading zeros: UPDATE ... SET field = lpad(field, <length>, '0') WHERE length(field) = <length> - 1."
    ),
    "Лишние знаки после запятой": "Extra decimal places",
    "В числовом поле больше знаков после запятой, чем допускает порог.": "A numeric field has more decimal places than the threshold allows.",
    "Проверка сравнивает числовое значение с его округлением до порога из настроек — по умолчанию 2 знака. Площадь с двенадцатью знаками после запятой — это не точность, а след случайной операции деления или преобразования координат: числа хуже читаются, не совпадают при сравнении и раздувают выгрузки.": (
        "The check compares a numeric value with its rounding to the threshold from the settings — 2 places by default. An area with twelve decimal places is not precision but a trace of an accidental division or coordinate conversion: the numbers are harder to read, do not match on comparison and bloat exports."
    ),
    "Округлить значения до нужного числа знаков: UPDATE ... SET поле = round(CAST(поле AS numeric), 2).": (
        "Round the values to the needed number of places: UPDATE ... SET field = round(CAST(field AS numeric), 2)."
    ),
    "Время 00:00:00": "Time 00:00:00",
    "У поля дата-время время равно полуночи.": "A date-time field has midnight as its time.",
    "Проверка ищет значения типа timestamp, у которых время равно 00:00:00. Обычно это не настоящее событие в полночь, а дата, вставленная без времени: часть источников подставляет нули, и фильтры «за день» начинают включать такие строки в чужие сутки, а сортировка по времени ставит их первыми. Поля чистого типа date не проверяются — у них времени нет.": (
        "The check looks for timestamp values whose time is 00:00:00. Usually this is not a real midnight event but a date inserted without a time: some sources put zeros, and day filters start pulling such rows into the wrong day, while time sorting puts them first. Pure date fields are not checked — they have no time."
    ),
    "Если время не нужно — заменить на дату или заполнить настоящее время: UPDATE ... SET поле = поле::date WHERE CAST(поле AS timestamp)::time = time '00:00:00'.": (
        "If the time is not needed, replace with a date or fill in the real time: UPDATE ... SET field = field::date WHERE CAST(field AS timestamp)::time = time '00:00:00'."
    ),
    "Транслит в коде": "Transliteration in a code",
    "Значение записано чужим алфавитом — латиницей вместо кириллицы или наоборот.": "The value is written in the wrong alphabet — Latin instead of Cyrillic or back.",
    "Ожидаемый алфавит поля задаётся в окне «Пороги» как «колонка | cyrillic» или «колонка | latin». Проверка ищет значения, где буквы одного алфавита без второго: латиница («MOSKVA») в поле, ожидающем кириллицу, или кириллица в поле, ожидающем латиницу. Транслит выглядит как правильное название, но не совпадает по коду со справочником и даёт лишние категории. Смесь обоих алфавитов ловит отдельная проверка «Кириллица вперемешку с латиницей». Пока алфавиты не заданы, проверка не выполняется.": (
        "The expected alphabet of a field is set in the Thresholds dialog as \"column | cyrillic\" or \"column | latin\". The check looks for values with letters of one alphabet and none of the other: Latin (\"MOSKVA\") in a field expecting Cyrillic, or Cyrillic in a field expecting Latin. Transliteration looks like a correct name but does not match the reference code and creates extra categories. A mix of both alphabets is caught by the separate \"Cyrillic mixed with Latin\" check. While no alphabets are set the check does not run."
    ),
    "Заменить транслит на правильное написание, например вручную или перезаливкой из справочника.": (
        "Replace the transliteration with the correct spelling, by hand or by reloading from the reference list."
    ),
    "Максимум знаков после запятой": (
        "Maximum decimal places"
    ),
    "Число знаков после запятой, допустимое в числовом поле: «12.345 » при пороге 2 считается лишним. Проверка «Лишние знаки после запятой». По умолчанию 2.": (
        "The number of decimal places allowed in a numeric field: \"12.345\" with a threshold of 2 counts as extra. Check \"Extra decimal places\". 2 by default."
    ),
    "Ссылки на себя: ключ | родитель": (
        "Self-references: key | parent"
    ),
    "Пары столбцов для проверки «Циклы и ссылки на себя»: в каждой строке сначала ключ, потом вертикальная черта и столбец-родитель, например id|parent_id. Пока пары не заданы, проверка не выполняется.": (
        "Column pairs for the \"Cycles and self-references\" check: in every line the key, then a vertical bar and the parent column, for example id|parent_id. While no pairs are set the check does not run."
    ),
    "Внешние ссылки: колонка | схема.таблица.колонка": (
        "External references: column | schema.table.column"
    ),
    "Внешние ссылки для проверки «Висячие ссылки»: сначала колонка своей таблицы, потом вертикальная черта и ссылка на справочник в виде схема.таблица.колонка, например district_id|public.districts.id. Пока ссылки не заданы, проверка не выполняется.": (
        "External references for the \"Dangling references\" check: first the column of this table, then a vertical bar and the reference list target as schema.table.column, for example district_id|public.districts.id. While no references are set the check does not run."
    ),
    "Ключевые колонки: колонка1, колонка2": (
        "Key columns: column1, column2"
    ),
    "Наборы ключевых колонок для проверки «Дубли по ключевым колонкам»: одна строка — одна группа через запятую, например code или code, region. Пока ключи не заданы, проверка не выполняется.": (
        "Key column sets for the \"Duplicates by key columns\" check: one line is one group separated by commas, for example code or code, region. While no keys are set the check does not run."
    ),
    "Пары полей-копий: поле1 | поле2": (
        "Field copy pairs: field1 | field2"
    ),
    "Пары столбцов для проверки «Копия одного поля в другое»: в каждой строке два столбца через вертикальную черту, например name|name2. Если значения равны во всех строках, проверка отметит таблицу.": (
        "Column pairs for the \"Copy of one field into another\" check: in every line two columns separated by a vertical bar, for example name|name2. When the values match in every row the check flags the table."
    ),
    "Алфавит полей: колонка | cyrillic или latin": (
        "Field alphabet: column | cyrillic or latin"
    ),
    "Ожидаемый алфавит столбцов для проверки «Транслит в коде»: в каждой строке имя колонки, вертикальная черта и алфавит cyrillic или latin. Латиница в поле, ожидающем кириллицу, и наоборот считаются транслитом. Пока настройки пусты, проверка не выполняется.": (
        "Expected alphabet of columns for the \"Transliteration in a code\" check: in every line the column name, a vertical bar and the alphabet cyrillic or latin. Latin in a field expecting Cyrillic and vice versa counts as transliteration. While the settings are empty the check does not run."
    ),
    "Короткие сегменты": "Short segments",
    "Соседние вершины ближе допуска — дрожащая оцифровка.": "Adjacent vertices are closer than the tolerance — shaky digitising.",
    "Проверка разворачивает геометрию в точки (ST_DumpPoints) и сравнивает соседние вершины: если расстояние между ними меньше допуска из настроек — по умолчанию 1 единица, для географических данных 1 метр, — сегмент считается микроскопическим. Так выглядит оцифровка рукой, импорт с лишними точками и результат усреднения координат: объект тяжелеет, упрощение искажает форму, а топологические операции дают мелкие артефакты.": (
        "The check unfolds the geometry into points (ST_DumpPoints) and compares neighbouring vertices: when the distance between them is below the tolerance from the settings — 1 unit by default, 1 metre for geographic data — the segment counts as microscopic. This is how digitising by hand, an import with extra points and coordinate smoothing look: the feature gets heavy, simplification distorts the shape and topology operations leave small artefacts."
    ),
    "Убрать лишние вершины: ST_RemoveRepeatedPoints(geom, <допуск>) или ST_SnapToGrid(geom, <допуск>), затем проверить ST_IsValid.": (
        "Remove the extra vertices: ST_RemoveRepeatedPoints(geom, <tolerance>) or ST_SnapToGrid(geom, <tolerance>), then check ST_IsValid."
    ),
    "Острые углы и шипы": "Sharp angles and spikes",
    "Угол между соседними сегментами почти нулевой — вырожденный контур.": "The angle between neighbouring segments is almost zero — a degenerate outline.",
    "Проверка идёт по вершинам (ST_DumpPoints) и для каждой тройки соседних точек считает угол между сегментами (ST_Angle): если он меньше порога из настроек — по умолчанию 1 градус, — это шип или острый излом. Такие вершины появляются при плохой оцифровке и склейке линий, портят упрощение, ломают буферы и заливку полигонов.": (
        "The check walks the vertices (ST_DumpPoints) and for every triple of neighbouring points measures the angle between the segments (ST_Angle): when it is below the threshold from the settings — 1 degree by default — this is a spike or a sharp kink. Such vertices come from poor digitising and merging lines, spoil simplification and break buffers and polygon fills."
    ),
    "Убрать шип или развернуть контур: удалить лишнюю вершину, ST_SimplifyPreserveTopology(geom, <допуск>) или поправить руками в редакторе QGIS.": (
        "Remove the spike or turn the outline around: delete the extra vertex, use ST_SimplifyPreserveTopology(geom, <tolerance>) or fix it by hand in the QGIS editor."
    ),
    "Плотность вершин": "Vertex density",
    "Вершин на единицу длины или площади больше порога.": "More vertices per unit of length or area than the threshold.",
    "Проверка делит число вершин объекта (ST_NPoints) на его длину для линий и на площадь для полигонов и сравнивает с порогами из настроек — по умолчанию 10. Для географических данных длина и площадь считаются в единицах geography (метры и квадратные метры). Слишком плотная геометрия тяжело рисуется, медленно передаётся в QGIS и не переваривается упрощением.": (
        "The check divides the vertex count (ST_NPoints) by the length for lines and by the area for polygons and compares the result with the thresholds from the settings — 10 by default. For geographic data length and area are measured in geography units (metres and square metres). Too dense a geometry draws slowly, transfers to QGIS slowly and does not survive simplification."
    ),
    "Упростить или пересобрать геометрию: ST_SimplifyPreserveTopology(geom, <допуск>) или ST_SnapToGrid(geom, <допуск>).": (
        "Simplify or rebuild the geometry: ST_SimplifyPreserveTopology(geom, <tolerance>) or ST_SnapToGrid(geom, <tolerance>)."
    ),
    "Дыры больше половины объекта": "Holes bigger than half the feature",
    "Площадь дыры больше заданной доли площади полигона.": "The hole area is above the configured share of the polygon area.",
    "Проверка разбирает внутренние кольца полигонов (ST_DumpRings) и сравнивает площадь каждой дыры с площадью объекта: если дыра больше доли из настроек — по умолчанию 50 %, — полигон считается вывернутым или обрезанным. Обычно так остаются контуры субъектов и участков после вычитания другого слоя: дыра съедает почти весь объект, поэтому площадь объекта считается меньше настоящей.": (
        "The check dumps the interior rings of polygons (ST_DumpRings) and compares the area of every hole with the feature area: when the hole exceeds the share from the settings — 50 % by default — the polygon counts as inverted or clipped. This is how region and parcel outlines look after subtracting another layer: the hole eats almost the whole feature, so its area is calculated smaller than the real one."
    ),
    "Проверить дыру на карте и залить её, если она не нужна: ST_MakePolygon(ST_ExteriorRing(geom)) — или пересобрать объект.": (
        "Check the hole on the map and fill it if it is not needed: ST_MakePolygon(ST_ExteriorRing(geom)) — or rebuild the feature."
    ),
    "Z вне диапазона": "Z out of range",
    "Высота вершины меньше минимума или больше максимума из настроек.": "A vertex height is below the minimum or above the maximum from the settings.",
    "Проверка смотрит на объекты с координатой Z (ST_Zmflag 2 или 3) и сравнивает ST_ZMin и ST_ZMax с диапазоном из настроек — по умолчанию от −500 до 9000 метров. Так попадаются опечатки в высотах, значения 0 вместо пропуска и выбросы после преобразований: объёмные модели ломаются, профили и расчёты уклонов врут.": (
        "The check looks at features with a Z coordinate (ST_Zmflag 2 or 3) and compares ST_ZMin and ST_ZMax with the range from the settings — −500 to 9000 metres by default. This is where typos in heights, zeros instead of a gap and outliers after conversions turn up: volumetric models break and profiles and slope calculations lie."
    ),
    "Проверить высоты и исправить выбросы: UPDATE ... SET geom = ST_SetSRID(geom, <SRID>) или перезалить геометрию с настоящими Z.": (
        "Check the heights and fix the outliers: UPDATE ... SET geom = ST_SetSRID(geom, <SRID>) or reload the geometry with real Z values."
    ),
    "Объекты вне эталонной территории": "Features outside the reference territory",
    "Объект не пересекается с эталонной границей из настроек.": "The feature does not intersect the reference boundary from the settings.",
    "Проверка берёт эталонную территорию из окна «Пороги» (строка «схема.таблица.колонка», например public.territory.geom) и ищет объекты, которые её не пересекают. Обычно это куски данных из чужого района, ошибки координат и лишние объекты после импорта: они утягивают экстент слоя, «Приблизить к слою» показывает всю карту, а отчёты по площади района считают чужие объекты. Пока территория не задана, проверка не выполняется.": (
        "The check takes the reference territory from the Thresholds dialog (the line \"schema.table.column\", for example public.territory.geom) and looks for features that do not intersect it. Usually these are pieces of data from a foreign district, coordinate errors and extra features after an import: they stretch the layer extent, \"Zoom to layer\" shows the whole map and district area reports count foreign features. While the territory is not set the check does not run."
    ),
    "Проверить объекты на карте и удалить или перенести их в нужный слой: SELECT * FROM ... WHERE NOT EXISTS (SELECT 1 FROM ref r WHERE ST_Intersects(r.geom, t.geom)).": (
        "Check the features on the map and delete them or move them to the right layer: SELECT * FROM ... WHERE NOT EXISTS (SELECT 1 FROM ref r WHERE ST_Intersects(r.geom, t.geom))."
    ),
    "Линии без общего узла в пределах допуска": "Lines without a shared node within the tolerance",
    "Конец линии почти касается соседней, но не соединён с ней.": "A line end almost touches a neighbour but is not joined to it.",
    "Проверка ищет линии (LINESTRING), у которых начало или конец находятся от другой линии на расстоянии в пределах допуска из настроек — по умолчанию 1 единица, для 4326 1 метр, — но линии при этом не пересекаются. Это висячий узел сети: концы не сшиты, маршрутизация разрывается, а наложение даёт узкую щель. Проверка тяжёлая (каждая линия сверяется со слоем), поэтому по умолчанию выключена.": (
        "The check looks for lines (LINESTRING) whose start or end is at a distance from another line within the tolerance from the settings — 1 unit by default, 1 metre for 4326 — while the lines do not intersect. This is a dangling network node: the ends are not stitched, routing breaks and overlaying leaves a narrow gap. The check is heavy (every line is compared with the layer), so it is switched off by default."
    ),
    "Сшить линии: ST_Snap(a.geom, b.geom, <допуск>) или поправить конец в редакторе QGIS.": (
        "Stitch the lines: ST_Snap(a.geom, b.geom, <tolerance>) or fix the end in the QGIS editor."
    ),
    "Эталонная территория: схема.таблица.колонка": (
        "Reference territory: schema.table.column"
    ),
    "Граница территории для проверки «Объекты вне эталонной территории»: одна строка в виде схема.таблица.колонка, например public.territory.geom. Объекты, которые с ней не пересекаются, попадают в отчёт. Пока территория не задана, проверка не выполняется.": (
        "The territory boundary for the \"Features outside the reference territory\" check: one line as schema.table.column, for example public.territory.geom. Features that do not intersect it go into the report. While the territory is not set the check does not run."
    ),
    "Минимальный сегмент": (
        "Minimum segment"
    ),
    "Минимальный сегмент, м": (
        "Minimum segment, m"
    ),
    "Минимальный угол, градусов": (
        "Minimum angle, degrees"
    ),
    "Плотность вершин линии": (
        "Line vertex density"
    ),
    "Плотность вершин площади": (
        "Area vertex density"
    ),
    "Доля дыры в полигоне, %": (
        "Hole share in a polygon, %"
    ),
    "Минимальная высота Z": (
        "Minimum Z height"
    ),
    "Максимальная высота Z": (
        "Maximum Z height"
    ),
    "Допуск разрыва узла": (
        "Node gap tolerance"
    ),
    "Допуск разрыва узла, м": (
        "Node gap tolerance, m"
    ),
    "Соседние вершины, расстояние между которыми меньше этого значения, считаются коротким сегментом. Единицы — единицы системы координат слоя. Проверка «Короткие сегменты». По умолчанию 1.": (
        "Neighbouring vertices closer than this value count as a short segment. The unit is the unit of the layer CRS. Check \"Short segments\". 1 by default."
    ),
    "То же для слоёв в SRID 4326: расстояние считается по географии в метрах, поэтому допуск задаётся в метрах. Проверка «Короткие сегменты». По умолчанию 1 м.": (
        "The same for SRID 4326 layers: the distance is measured on the geography in metres, so the tolerance is set in metres. Check \"Short segments\". 1 m by default."
    ),
    "Угол между соседними сегментами меньше этого значения в градусах считается шипом или острым углом. Проверка «Острые углы и шипы». По умолчанию 1 градус.": (
        "An angle between neighbouring segments below this value in degrees counts as a spike or a sharp angle. Check \"Sharp angles and spikes\". 1 degree by default."
    ),
    "Максимум вершин на единицу длины линии; для SRID 4326 порог применяется к длине в метрах. Проверка «Плотность вершин». По умолчанию 10.": (
        "The maximum number of vertices per unit of line length; for SRID 4326 the threshold applies to the length in metres. Check \"Vertex density\". 10 by default."
    ),
    "Максимум вершин на единицу площади полигона; для SRID 4326 площадь считается в квадратных метрах. Проверка «Плотность вершин». По умолчанию 10.": (
        "The maximum number of vertices per unit of polygon area; for SRID 4326 the area is measured in square metres. Check \"Vertex density\". 10 by default."
    ),
    "Если площадь внутренней дыры больше этого процента от площади полигона, объект считается проблемным. Проверка «Дыры больше половины объекта». По умолчанию 50 %.": (
        "If the area of an interior hole is above this percentage of the polygon area, the feature counts as a problem. Check \"Holes bigger than half the feature\". 50 % by default."
    ),
    "Высота вершины меньше этого значения считается выбросом. Проверка «Z вне диапазона». По умолчанию −500.": (
        "A vertex height below this value counts as an outlier. Check \"Z out of range\". −500 by default."
    ),
    "Высота вершины больше этого значения считается выбросом. Проверка «Z вне диапазона». По умолчанию 9000.": (
        "A vertex height above this value counts as an outlier. Check \"Z out of range\". 9000 by default."
    ),
    "Если конец линии находится на расстоянии не больше этого значения от другой линии, но не соединён с ней, проверка «Линии без общего узла в пределах допуска» отметит линию. Единицы — единицы системы координат слоя. По умолчанию 1.": (
        "If a line end is at a distance no greater than this value from another line but is not joined to it, the \"Lines without a shared node within the tolerance\" check flags the line. The unit is the unit of the layer CRS. 1 by default."
    ),
    "То же для слоёв в SRID 4326: расстояние считается по географии в метрах. По умолчанию 1 м.": (
        "The same for SRID 4326 layers: the distance is measured on the geography in metres. 1 m by default."
    ),
    "Отключённые триггеры": "Disabled triggers",
    "На таблице есть отключённый триггер (tgenabled = 'D').": "The table has a disabled trigger (tgenabled = 'D').",
    "Каталог показывает триггер пользователя с tgenabled = 'D': его отключили через ALTER TABLE ... DISABLE TRIGGER и забыли включить. Отключённый триггер не проверяет данные и не обновляет производные таблицы и журналы: ограничения и аудит молча перестают работать. Служебные триггеры ограничений (tgisinternal) не учитываются.": (
        "The catalog shows a user trigger with tgenabled = 'D': it was turned off with ALTER TABLE ... DISABLE TRIGGER and never switched back on. A disabled trigger neither validates data nor updates derived tables and logs: constraints and auditing silently stop working. Constraint triggers (tgisinternal) are not counted."
    ),
    "Включить триггер: ALTER TABLE <схема>.<таблица> ENABLE TRIGGER <триггер>; проверить список: SELECT tgname, tgenabled FROM pg_trigger WHERE tgrelid = '<схема>.<таблица>'::regclass.": (
        "Enable the trigger: ALTER TABLE <schema>.<table> ENABLE TRIGGER <trigger>; list them: SELECT tgname, tgenabled FROM pg_trigger WHERE tgrelid = '<schema>.<table>'::regclass."
    ),
    "Внешний ключ без индекса": "Foreign key without an index",
    "У внешнего ключа нет индекса по его колонкам.": "The foreign key has no index over its columns.",
    "Проверка ищет внешний ключ (pg_constraint.contype = 'f'), под которым нет валидного индекса, начинающегося с тех же колонок. При удалении или обновлении родительской записи PostgreSQL ищет ссылки полным проходом по дочерней таблице: на больших таблицах это блокирует запись и превращает одну операцию в минуты. Индекс не обязан быть единственным и может иметь дополнительные колонки, если ключевые идут первыми.": (
        "The check looks for a foreign key (pg_constraint.contype = 'f') without a valid index that starts with the same columns. When a parent row is deleted or updated, PostgreSQL searches for references with a full scan of the child table: on large tables this blocks writes and turns one operation into minutes. The index does not have to be unique and may have extra columns as long as the key columns come first."
    ),
    "Построить индекс по колонкам внешнего ключа: CREATE INDEX CONCURRENTLY <имя> ON <схема>.<таблица> (<колонки>).": (
        "Build an index over the foreign key columns: CREATE INDEX CONCURRENTLY <name> ON <schema>.<table> (<columns>)."
    ),
    "Недовалидированные ограничения": "Not validated constraints",
    "Ограничение создано с NOT VALID и не проверено.": "The constraint was created with NOT VALID and never checked.",
    "Ограничение CHECK или внешний ключ добавлено с NOT VALID: PostgreSQL применяет его только к новым строкам, а старые данные не проверял. Такое ограничение может выглядеть включённым, но в таблице остаются записи, которые его нарушают; дамп и перенос в другую базу могут упасть при проверке. Проверка ищет записи pg_constraint с convalidated = false.": (
        "A CHECK or foreign key constraint was added with NOT VALID: PostgreSQL applies it to new rows only and never checked the old data. Such a constraint may look enabled while the table still holds rows that break it; dumps and restores to another database can fail on validation. The check looks for pg_constraint rows with convalidated = false."
    ),
    "Проверить данные и провалидировать ограничение: ALTER TABLE <схема>.<таблица> VALIDATE CONSTRAINT <имя>; перед этим исправить нарушения.": (
        "Check the data and validate the constraint: ALTER TABLE <schema>.<table> VALIDATE CONSTRAINT <name>; fix violations first."
    ),
    "Много партиций": "Many partitions",
    "Число партиций таблицы больше порога из настроек.": "The number of partitions exceeds the threshold from the settings.",
    "Проверка считает дочерние таблицы в pg_inherits для родителя. Если партиций больше порога из настроек — по умолчанию 100, — планировщик дольше строит план запроса, а VACUUM и autovacuum обходят каждую партицию: на сотнях мелких партиций служебные операции и выборки заметно тормозят. Обычно это партиционирование по слишком мелкому шагу (по дням или часам).": (
        "The check counts child tables in pg_inherits for the parent. When there are more partitions than the threshold from the settings — 100 by default — the planner takes longer to build a plan, and VACUUM and autovacuum walk every partition: with hundreds of small partitions maintenance and queries slow down noticeably. Usually this is partitioning by too fine a step (by day or by hour)."
    ),
    "Укрупнить шаг партиционирования или объединить партиции: DETACH PARTITION и собрать в более крупные; проверьте количество: SELECT count(*) FROM pg_inherits WHERE inhparent = '<схема>.<таблица>'::regclass.": (
        "Make the partitioning step coarser or merge partitions: DETACH PARTITION and combine into larger ones; check the count: SELECT count(*) FROM pg_inherits WHERE inhparent = '<schema>.<table>'::regclass."
    ),
    "Широкие таблицы": "Wide tables",
    "В таблице больше столбцов, чем допускает порог.": "The table has more columns than the threshold allows.",
    "Проверка считает действующие столбцы таблицы в pg_attribute. Если их больше порога из настроек — по умолчанию 100, — строка может не поместиться на страницу: PostgreSQL выносит часть значений в TOAST, а любое чтение строки тянет лишние поля и замедляет выборки. Обычно так выглядят таблицы, куда сложили атрибуты из разных источников без нормализации.": (
        "The check counts live columns of the table in pg_attribute. When there are more than the threshold from the settings — 100 by default — a row may not fit a page: PostgreSQL moves part of the values to TOAST, and any row read pulls extra fields and slows queries. This is usually how tables look where attributes from different sources were piled up without normalisation."
    ),
    "Вынести редкие или тематические столбцы в отдельную таблицу (1:1 по ключу) или в JSONB; удалить неиспользуемые столбцы: ALTER TABLE ... DROP COLUMN ... .": (
        "Move rare or thematic columns to a separate table (1:1 by key) or into JSONB; drop unused columns: ALTER TABLE ... DROP COLUMN ... ."
    ),
    "Доступ PUBLIC": "PUBLIC access",
    "Таблица открыта для чтения или записи роли PUBLIC.": "The table is open for reading or writing to PUBLIC.",
    "Каталог показывает, что таблица выдана роли PUBLIC на SELECT или INSERT. Роль PUBLIC есть у любого пользователя базы, поэтому такая таблица доступна всем: читать или менять её может любое подключение. Обычно это следствие GRANT ... TO PUBLIC при настройке или переносе прав с другой базы; проверка выполняется по каталогу и данные не читает.": (
        "The catalog shows that the table is granted to PUBLIC for SELECT or INSERT. The PUBLIC role is available to every user of the database, so the table is open to everyone: any connection can read or change it. Usually this is a leftover of GRANT ... TO PUBLIC from setup or from moving permissions from another database; the check runs over the catalog and does not read the data."
    ),
    "Отозвать права у PUBLIC и выдать их конкретной роли: REVOKE ALL ON <схема>.<таблица> FROM PUBLIC; GRANT SELECT ON <схема>.<таблица> TO <роль>.": (
        "Revoke the PUBLIC rights and grant them to a specific role: REVOKE ALL ON <schema>.<table> FROM PUBLIC; GRANT SELECT ON <schema>.<table> TO <role>."
    ),
    "TOAST больше данных": "TOAST bigger than data",
    "TOAST-таблица больше основной таблицы.": "The TOAST table is larger than the main table.",
    "Проверка сравнивает размер TOAST-таблицы (reltoastrelid) с размером самой таблицы. Если TOAST больше — почти всё содержимое строки вынесено из основной таблицы: это большие тексты, JSON или геометрии, которые читаются целиком даже тогда, когда нужен один столбец. Индексы и фильтры по основной таблице работают, но выборка любой строки читает TOAST.": (
        "The check compares the size of the TOAST table (reltoastrelid) with the size of the table itself. When TOAST is larger, almost the whole row content is moved out of the main table: big texts, JSON or geometries that are read in full even when only one column is needed. Indexes and filters over the main table work, but reading any row reads TOAST."
    ),
    "Проверить большие текстовые или JSON-столбцы и сократить их: перейти на jsonb/сжатую форму, вынести в отдельную таблицу или обрезать; затем VACUUM (FULL) или pg_repack.": (
        "Check the big text or JSON columns and reduce them: move to jsonb/compressed form, split into a separate table or truncate; then VACUUM (FULL) or pg_repack."
    ),
    "Максимум партиций у таблицы": (
        "Maximum partitions per table"
    ),
    "Максимум столбцов в таблице": (
        "Maximum columns per table"
    ),
    "Если число партиций таблицы больше этого значения, планировщик и VACUUM обходят слишком много таблиц. Проверка «Много партиций». По умолчанию 100.": (
        "If the number of partitions exceeds this value, the planner and VACUUM walk too many tables. Check \"Many partitions\". 100 by default."
    ),
    "Таблица с числом столбцов больше этого значения может не поместиться на страницу и читает лишние поля при каждой выборке. Проверка «Широкие таблицы». По умолчанию 100.": (
        "A table with more columns than this value may not fit a page and reads extra fields on every query. Check \"Wide tables\". 100 by default."
    ),
    "Битая кодировка (кракозябры)": "Broken encoding (mojibake)",
    "В тексте встречаются признаки неверной перекодировки.": "The text shows signs of wrong re-encoding.",
    "Проверка ищет характерные следы двойного перекодирования: «РњРѕСЃРєРІР°» вместо «Москва», «ÐœÐ¾ÑÐºÐ²Ð°» после UTF-8 → Windows-1251 и «???» вместо букв. Такие значения появляются при импорте CSV/DBF без указания кодировки или после конвертации базы. Они не находятся поиском по настоящему слову, ломают соединения со справочниками и фильтры, а на карте подписи выглядят нечитаемыми.": (
        "The check looks for typical double-encoding traces: \"РњРѕСЃРєРІР°\" instead of \"Москва\", \"ÐœÐ¾ÑÐºÐ²Ð°\" after UTF-8 → Windows-1251 and \"???\" instead of letters. Such values appear when CSV/DBF files are imported without an encoding or after a database conversion. They are not found by a search for the real word, break joins with reference lists and filters, and map labels become unreadable."
    ),
    "Перекодировать значения обратно или перезалить поле из исходного файла с правильной кодировкой: iconv -f cp1251 -t utf8 или convert_from(convert_to(поле, 'UTF8'), 'WIN1251').": (
        "Re-encode the values back or reload the field from the source file with the right encoding: iconv -f cp1251 -t utf8 or convert_from(convert_to(field, 'UTF8'), 'WIN1251')."
    ),
    "Даты-заглушки": "Placeholder dates",
    "Дата равна 1970-01-01, 2000-01-01 или 0001-01-01.": "The date is 1970-01-01, 2000-01-01 or 0001-01-01.",
    "Проверка ищет даты-заглушки: 1970-01-01 — начало эпохи Unix, 2000-01-01 и 0001-01-01 — нулевые значения из Delphi/Excel и Oracle/SQL-систем. Это не настоящие даты, а пустые поля, записанные числом: фильтры «за период» включают их в отчёты, сортировка ставит их первыми или последними, а расчёт сроков даёт неверные результаты.": (
        "The check looks for placeholder dates: 1970-01-01 is the start of the Unix epoch, 2000-01-01 and 0001-01-01 are zero values from Delphi/Excel and Oracle/SQL systems. These are not real dates but empty fields written as a number: period filters pull them into reports, sorting puts them first or last, and duration calculations come out wrong."
    ),
    "Заменить заглушки на NULL или настоящую дату: UPDATE ... SET поле = NULL WHERE поле::date IN (DATE '1970-01-01', DATE '2000-01-01', DATE '0001-01-01').": (
        "Replace the placeholders with NULL or a real date: UPDATE ... SET field = NULL WHERE field::date IN (DATE '1970-01-01', DATE '2000-01-01', DATE '0001-01-01')."
    ),
    "Десятичная запятая в числовом тексте": "Decimal comma in numeric text",
    "Число записано с запятой как дробным разделителем.": "The number is written with a comma as the decimal separator.",
    "Проверка ищет текстовые значения, где число записано с десятичной запятой: «12,5» вместо «12.5». Проверка «Числа, записанные как текст» находит такое значение целиком, но не отличает формат: часть систем понимает запятую как разделитель, часть — нет, из-за чего сортировка и сравнение строк работают неверно, а SUM/CAST в SQL падают или теряют дробную часть.": (
        "The check looks for text values where a number is written with a decimal comma: \"12,5\" instead of \"12.5\". The \"Numbers stored as text\" check finds such a value as a whole but does not tell the format apart: some systems treat the comma as a separator and some do not, so sorting and string comparison go wrong and SUM/CAST in SQL fail or lose the fractional part."
    ),
    "Привести числа к точке и числовому типу: UPDATE ... SET поле = replace(поле, ',', '.') WHERE поле ~ '^[+-]?[0-9]+,[0-9]+$', затем ALTER COLUMN ... TYPE numeric USING ...": (
        "Bring the numbers to a dot and a numeric type: UPDATE ... SET field = replace(field, ',', '.') WHERE field ~ '^[+-]?[0-9]+,[0-9]+$', then ALTER COLUMN ... TYPE numeric USING ..."
    ),
    "Дубли линий в обратную сторону": "Reversed duplicate lines",
    "Та же линия записана с обратным порядком вершин.": "The same line is stored with the vertex order reversed.",
    "Проверка ищет пары линий одного слоя, которые совпадают как множества точек (ST_Equals), но записаны в другом порядке вершин (не ST_OrderingEquals). Обычная проверка дублей сравнивает WKB и такие пары не видит, а проверка «Почти дубли геометрий» отбрасывает их через ST_Equals. Обычно это дороги и реки, загруженные дважды из разных источников: на карте одна линия, а в таблице две записи, маршрутизация и сводки по длине удваиваются.": (
        "The check looks for pairs of lines in one layer that match as point sets (ST_Equals) but are stored in the opposite vertex order (not ST_OrderingEquals). The plain duplicate check compares WKB and does not see such pairs, while the near-duplicate check drops them through ST_Equals. Usually these are roads and rivers loaded twice from different sources: one line on the map and two records in the table, with routing and length summaries doubled."
    ),
    "Сравнить пары и удалить лишнюю запись: SELECT a.id, b.id FROM ... a JOIN ... b ON ST_Equals(a.geom, b.geom) AND NOT ST_OrderingEquals(a.geom, b.geom).": (
        "Compare the pairs and delete the extra record: SELECT a.id, b.id FROM ... a JOIN ... b ON ST_Equals(a.geom, b.geom) AND NOT ST_OrderingEquals(a.geom, b.geom)."
    ),
    "Объекты, выходящие за территорию": "Features crossing the territory",
    "Объект выходит за эталонную границу из настроек.": "The feature extends beyond the reference boundary from the settings.",
    "Проверка берёт эталонную территорию из окна «Пороги» и ищет объекты, которые не покрываются ею целиком (NOT ST_CoveredBy). В отличие от «Объекты вне эталонной территории», где объект не пересекает границу вообще, здесь ловятся пересекающие границу объекты: часть внутри, часть снаружи. Так выглядят данные, обрезанные не по району, и объекты, которые соединили из разных источников. Пока территория не задана, проверка не выполняется.": (
        "The check takes the reference territory from the Thresholds dialog and looks for features not fully covered by it (NOT ST_CoveredBy). Unlike \"Features outside the reference territory\", which looks for features that do not intersect the boundary at all, this one catches features crossing it: partly inside and partly outside. This is how data clipped not by the district and features merged from different sources look. While the territory is not set the check does not run."
    ),
    "Проверить объекты на карте и обрезать или исправить их: ST_Intersection(geom, (SELECT ST_Union(ref) FROM ...)) или ручная правка.": (
        "Review the features on the map and clip or fix them: ST_Intersection(geom, (SELECT ST_Union(ref) FROM ...)) or edit by hand."
    ),
    "Координаты NaN / Infinity": "Coordinates NaN / Infinity",
    "В вершинах есть NaN или бесконечность.": "Vertices hold NaN or infinity.",
    "Проверка разворачивает геометрию в точки (ST_DumpPoints) и ищет координаты NaN и бесконечность (abs(X/Y) > 1e308). Такие числа появляются от деления на ноль, неудачных преобразований координат и считаются «числами» для части форматов, но ломают расчёты расстояний, площадей и границ слоя: объект может пропасть с карты или увести экстент в бесконечность.": (
        "The check unfolds the geometry into points (ST_DumpPoints) and looks for NaN and infinite coordinates (abs(X/Y) > 1e308). Such numbers come from division by zero and failed coordinate conversions; some formats accept them as numbers, but they break distance, area and layer extent calculations: the feature may vanish from the map or drag the extent to infinity."
    ),
    "Удалить или перезалить объекты с битыми координатами: SELECT * FROM ... WHERE ST_X(ST_StartPoint(geom)) = 'NaN'::double precision.": (
        "Delete or reload features with broken coordinates: SELECT * FROM ... WHERE ST_X(ST_StartPoint(geom)) = 'NaN'::double precision."
    ),
    "Незамкнутые контуры-линии": "Unclosed outline lines",
    "Начало и конец линии не совпадают.": "The start and end of the line do not match.",
    "Проверка ищет линии (LINESTRING), у которых начало не совпадает с концом (NOT ST_IsClosed). Обычно так выглядят береговые линии, контуры водоёмов и границ, которые должны быть замкнуты: из-за разрыва полигон нельзя собрать из линии, буфер открывается, а наложение даёт щель. Для обычных дорог и рек это нормально — проверка нужна, когда слой ожидает замкнутые контуры.": (
        "The check looks for lines (LINESTRING) whose start does not match the end (NOT ST_IsClosed). This is how coastline, water body and boundary outlines that must be closed look: the gap keeps the polygon from being built out of the line, the buffer opens up and overlaying leaves a gap. For ordinary roads and rivers this is normal — the check is for layers expected to hold closed outlines."
    ),
    "Замкнуть линию: UPDATE ... SET geom = ST_ForceClosed(geom) — или соединить концы в редакторе QGIS.": (
        "Close the line: UPDATE ... SET geom = ST_ForceClosed(geom) — or join the ends in the QGIS editor."
    ),
    "Разрывы между соседними полигонами": "Gaps between neighbouring polygons",
    "Щель между границами соседних полигонов, а не дыра внутри одного.": "A gap between the borders of neighbouring polygons rather than a hole inside one.",
    "Проверка объединяет все полигоны слоя (ST_Union), разбирает результат на части (ST_Dump) и смотрит внутренние кольца (ST_DumpRings). Внутреннее кольцо объединения — это щель, окружённая полигонами со всех сторон: не дыра внутри одного объекта (её ловит «Щели в покрытии»), а разрыв между соседями. Порог площади щели задаётся в настройках. Проверка тяжёлая (строит объединение всего слоя), поэтому по умолчанию выключена и не выделяет объекты на карте.": (
        "The check unions all polygons of the layer (ST_Union), splits the result into parts (ST_Dump) and inspects the interior rings (ST_DumpRings). An interior ring of the union is a gap surrounded by polygons on all sides: not a hole inside one feature (that is caught by \"Gaps in the coverage\") but a break between neighbours. The minimum gap area is set in the settings. The check is heavy (it builds the union of the whole layer), so it is switched off by default and does not select features on the map."
    ),
    "Найти щели на карте и сшить соседей: ST_Snap(a.geom, b.geom, <допуск>) или пересобрать покрытие через ST_Union с последующей правкой.": (
        "Find the gaps on the map and stitch the neighbours: ST_Snap(a.geom, b.geom, <tolerance>) or rebuild the coverage through ST_Union and fix it."
    ),
    "Несоответствие атрибута геометрии": "Attribute does not match the geometry",
    "Значение атрибута противоречит типу геометрии объекта.": "The attribute value contradicts the geometry type of the feature.",
    "В окне «Пороги» задаётся карта «колонка | значение | ожидаемый тип геометрии», например type|озеро|POLYGON или kind|дорога|LINESTRING. Проверка ловит объекты, у которых атрибут равен значению, а геометрия другого типа: в поле записано «озеро», а геометрия — точка. Такое расхождение ломает условное оформление слоя, выборки и отчёты по типам объектов и обычно означает ошибку импорта или подменённую геометрию. Можно перечислить несколько типов через запятую (POLYGON, MULTIPOLYGON). Пока карта пуста, проверка не выполняется.": (
        "The Thresholds dialog holds a map \"column | value | expected geometry type\", for example type|озеро|POLYGON or kind|дорога|LINESTRING. The check catches features whose attribute equals the value while the geometry is of another type: the field says lake but the geometry is a point. This mismatch breaks layer styling, selections and reports by feature type and usually means an import error or swapped geometry. Several types may be listed with commas (POLYGON, MULTIPOLYGON). While the map is empty the check does not run."
    ),
    "Исправить геометрию или атрибут: найти объекты запросом по условию проверки и заменить геометрию на нужный тип либо поправить значение атрибута.": (
        "Fix the geometry or the attribute: find the features with the check condition and replace the geometry with the needed type or correct the attribute value."
    ),
    "Минимальная площадь щели": (
        "Minimum gap area"
    ),
    "Минимальная площадь щели, м²": (
        "Minimum gap area, m²"
    ),
    "Щели между соседними полигонами с площадью меньше этого значения не считаются проблемой. Единицы — единицы площади системы координат слоя. Проверка «Разрывы между соседними полигонами». По умолчанию 1.": (
        "Gaps between neighbouring polygons with an area below this value are not treated as a problem. The unit is the unit of area of the layer CRS. Check \"Gaps between neighbouring polygons\". 1 by default."
    ),
    "То же для слоёв в SRID 4326: площадь считается в квадратных метрах. По умолчанию 100 м².": (
        "The same for SRID 4326 layers: the area is measured in square metres. 100 m² by default."
    ),
    "Ожидаемая геометрия по атрибуту: колонка | значение | тип": (
        "Expected geometry by attribute: column | value | type"
    ),
    "Карта для проверки «Несоответствие атрибута геометрии»: в каждой строке колонка, вертикальная черта, значение и ещё одна черта и ожидаемый тип геометрии, например type|озеро|POLYGON или kind|дорога|LINESTRING. Можно перечислить несколько типов через запятую: POLYGON, MULTIPOLYGON. Пока карта пуста, проверка не выполняется.": (
        "The map for the \"Attribute does not match the geometry\" check: in every line a column, a vertical bar, a value, another vertical bar and the expected geometry type, for example type|озеро|POLYGON or kind|дорога|LINESTRING. Several types may be listed with commas: POLYGON, MULTIPOLYGON. While the map is empty the check does not run."
    ),
    "Кириллица вперемешку с латиницей": "Cyrillic mixed with Latin",
    "В значении одновременно есть русские и латинские буквы.": (
        "The value contains both Russian and Latin letters at the same time."
    ),
    "Проверка ищет текстовые значения, в которых одновременно есть "
    "кириллица и латиница («Роccия» с латинскими c). Внешне такие "
    "значения неотличимы от правильных, поэтому не находятся поиском по "
    "точному значению, не совпадают при соединении таблиц и плодят "
    "дубли справочников. Обычно это следствие копирования из PDF, Word "
    "и веб-страниц, где похожие буквы подменяются.": (
        "The check looks for text values that contain Cyrillic and Latin "
        "letters at the same time (\"Роccия\" with a Latin c). Such values look "
        "identical to correct ones, so they are not found by an exact value "
        "search, do not match when tables are joined and multiply duplicate "
        "entries in reference lists. Usually this comes from copying from PDF, "
        "Word and web pages where look-alike letters get substituted."
    ),
    "Просмотреть найденные значения (SELECT DISTINCT поле ... WHERE поле "
    "~ '[А-Яа-яЁё]' AND поле ~ '[A-Za-z]') и исправить латинские буквы "
    "на кириллические; при массовой подмене — заменить их через "
    "translate() или перезалить поле из справочника.": (
        "Review the found values (SELECT DISTINCT field ... WHERE field "
        "~ '[А-Яа-яЁё]' AND field ~ '[A-Za-z]') and replace the Latin letters "
        "with Cyrillic ones; for mass substitution replace them through "
        "translate() or reload the field from the reference list."
    ),
    "Аномальная длина текста": "Abnormal text length",
    "Длина значения резко отличается от средней по столбцу.": (
        "The value length differs sharply from the column average."
    ),
    "Для каждого текстового столбца считается средняя длина значения и "
    "стандартное отклонение, затем ищутся значения длиннее среднего "
    "более чем на три отклонения. Так находятся обрезанные поля "
    "справочника и, наоборот, значения со склеенным или лишним текстом.": (
        "For every text column the average value length and the standard "
        "deviation are calculated, then the values longer than the average by "
        "more than three deviations are searched for. This finds truncated "
        "reference fields and, the other way round, values with glued or extra "
        "text."
    ),
    "Просмотреть найденные значения и привести их к длине, принятой в "
    "справочнике: SELECT * FROM ... ORDER BY length(поле) DESC.": (
        "Review the found values and bring them to the length accepted in the "
        "reference list: SELECT * FROM ... ORDER BY length(field) DESC."
    ),
    "Выбросы в числовых столбцах": "Outliers in numeric columns",
    "Числовое значение выходит за три стандартных отклонения.": (
        "A numeric value falls outside three standard deviations."
    ),
    "Для каждого числового столбца считается среднее и стандартное "
    "отклонение, затем ищутся значения вне диапазона «среднее ± 3 "
    "отклонения». Обычно это опечатки в разрядах и нулевые значения "
    "вместо пропусков; они сильно искажают суммы и средние в сводках.": (
        "For every numeric column the average and the standard deviation are "
        "calculated, then the values outside the \"average +/- 3 deviations\" "
        "range are searched for. Usually these are typos in digits and zeros "
        "used instead of empty values; they distort sums and averages in "
        "summaries a lot."
    ),
    "Проверить найденные значения и исправить или заменить на NULL: "
    "SELECT * FROM ... ORDER BY поле DESC LIMIT 100.": (
        "Review the found values and fix them or replace them with NULL: "
        "SELECT * FROM ... ORDER BY field DESC LIMIT 100."
    ),
    "Даты вне разумного диапазона": "Dates out of the reasonable range",
    # Дубли по атрибутам
    "Дубли по атрибутам ( очень долго! )": (
        "Attribute duplicates (very slow!)"
    ),
    "Полные дубли строк": "Exact duplicate rows",
    "Дубли составного ключа": "Composite key duplicates",
    "Совпадения без учёта регистра и пробелов": (
        "Matches ignoring case and spaces"
    ),
    "Частичные вхождения": "Partial matches",
    "Вид дубля": "Duplicate kind",
    "Совпадение": "Match",
    "Процент вхождения": "Match percentage",
    "Записей в списке: {}": "Rows in the list: {}",
    "Дата раньше 1900 года или позже чем через год от текущей.": (
        "The date is before 1900 or later than a year from today."
    ),
    "Проверка ищет значения дат и отметок времени раньше 1900 года и "
    "позже года от текущей даты. Так выглядят даты, записанные в "
    "неверном формате, и результат подстановки нулевой даты. Такие "
    "значения ломают временные фильтры и хронологию в отчётах.": (
        "The check looks for date and timestamp values before 1900 and later "
        "than a year from today. Dates written in a wrong format and the "
        "result of a zero date substitution look like this. Such values break "
        "time filters and the chronology in reports."
    ),
    "Исправить даты вручную или заменить невозможные значения на NULL: "
    "UPDATE ... SET поле = NULL WHERE поле < DATE '1900-01-01'.": (
        "Fix the dates manually or replace the impossible values with NULL: "
        "UPDATE ... SET field = NULL WHERE field < DATE '1900-01-01'."
    ),

    # Пороги проверок качества
    "Пороги проверок": "Check thresholds",
    "Пороги": "Thresholds",
    "Максимум вершин в объекте": "Maximum vertices per feature",
    "Минимальная площадь полигона": "Minimum polygon area",
    "Минимальная площадь полигона, м²": "Minimum polygon area, m²",
    "Максимум частей в объекте": "Maximum parts per feature",
    "Максимум размера геометрии, байт": "Maximum geometry size, bytes",
    "Устаревание статистики, дней": "Statistics staleness, days",
    "Тип геометрии не задан": "Geometry type is not specified",
    "Столбец объявлен как geometry без типа и SRID.": (
        "The column is declared as geometry without type and SRID."
    ),
    "SRID не зарегистрирован": "SRID is not registered",
    "Кода SRID таблицы нет в spatial_ref_sys.": (
        "The table SRID is missing from spatial_ref_sys."
    ),
    "Геометрия допускает NULL": "Geometry allows NULL",
    "У геометрического столбца нет ограничения NOT NULL.": (
        "The geometry column has no NOT NULL constraint."
    ),
    "Индекс по геометрии не GiST": "The geometry index is not GiST",
    "Пространственный столбец индексирован не GiST и не SP-GiST.": (
        "The spatial column is indexed with something other than GiST or SP-GiST."
    ),
    "Лишние пространственные индексы": "Redundant spatial indexes",
    "По столбцу геометрии построено больше одного GiST-индекса.": (
        "The geometry column has more than one GiST index."
    ),
    "Устаревшая статистика таблицы": "Stale table statistics",
    "ANALYZE не запускался дольше заданного числа дней.": (
        "ANALYZE has not run for longer than the configured number of days."
    ),
    "Самопересекающиеся линии": "Self-intersecting lines",
    "Линия проходит через собственную точку.": (
        "The line passes through its own point."
    ),
    "Перепутаны широта и долгота": "Swapped latitude and longitude",
    "Для SRID 4326 координаты похожи на перевёрнутые оси.": (
        "For SRID 4326 the coordinates look like swapped axes."
    ),
    "Слишком много вершин": "Too many vertices",
    "Объект содержит больше вершин, чем задано порогом.": (
        "The feature has more vertices than the configured threshold."
    ),
    "Микрообъекты": "Tiny polygons",
    "Площадь полигона меньше порога из настроек.": (
        "The polygon area is below the configured threshold."
    ),
    "Лишняя размерность Z или M": "Extra Z or M dimension",
    "Геометрия имеет Z или M там, где ожидается плоская 2D.": (
        "The geometry has Z or M where a flat 2D is expected."
    ),
    "Коллекции геометрий": "Geometry collections",
    "Объект имеет тип GEOMETRYCOLLECTION.": (
        "The feature is a GEOMETRYCOLLECTION."
    ),
    "Слишком много частей в объекте": "Too many parts per feature",
    "Число частей мультигеометрии выше порога из настроек.": (
        "The number of parts in the multi-geometry is above the configured threshold."
    ),
    "Разнесённые мультигеометрии": "Scattered multi-geometries",
    "Части мультигеометрии разнесены дальше порога из настроек.": (
        "The parts of the multi-geometry are further apart than the configured threshold."
    ),
    "Проверка ищет объекты из нескольких частей, у которых самая дальняя точка одной части отстоит от самой дальней точки другой дальше порога из настроек — по умолчанию 100 000 единиц. Для географических данных расстояние считается по географии в метрах и берётся между противоположными углами рамки объекта. Обычно так выглядит ошибка импорта: части разных объектов склеились в один, или к объекту прицепилась точка из другого места. «Приблизить к слою» и «Показать все объекты» показывают всю карту, фильтры по рамке выбирают лишние строки, а проверки на пересечения дают ложные срабатывания.": (
        "The check looks for multi-part features whose farthest point of one part is further from the farthest point of another part than the configured threshold — 100 000 units by default. For geographic data the distance is measured on the geography in metres and is taken between the opposite corners of the feature bounding box. Usually this is an import error: parts of different features were glued into one, or a point from another place got attached to the feature. \"Zoom to layer\" and \"Show all features\" show the whole map, bounding box filters select extra rows and intersection checks give false hits."
    ),
    "Разделить объект на части: ST_Dump(geom) с записью частей отдельными строками; если часть попала в объект по ошибке — удалить её через ST_CollectionExtract или правкой в редакторе.": (
        "Split the feature into parts: ST_Dump(geom) writing the parts as separate rows; if a part got into the feature by mistake, remove it with ST_CollectionExtract or by editing in the editor."
    ),
    "Разброс частей мультигеометрии": "Spread of multi-geometry parts",
    "Разброс частей мультигеометрии, м": "Spread of multi-geometry parts, m",
    "Если части одного мультиобъекта разнесены дальше этого значения, объект считается склеенным по ошибке: «Приблизить к слою» показывает всю карту, а фильтры по рамке цепляют лишние строки. Единицы — единицы системы координат слоя. Проверка «Разнесённые мультигеометрии». По умолчанию 100 000.": (
        "If the parts of one multi-feature are further apart than this value, the feature counts as glued together by mistake: \"Zoom to layer\" shows the whole map and bounding box filters pick up extra rows. The unit is the unit of the layer CRS. Check \"Scattered multi-geometries\". 100 000 by default."
    ),
    "То же для слоёв в SRID 4326: расстояние считается по географии в метрах, поэтому порог задаётся в метрах. Проверка «Разнесённые мультигеометрии». По умолчанию 100 000 м (~100 км).": (
        "The same for SRID 4326 layers: the distance is measured on the geography in metres, so the threshold is set in metres. Check \"Scattered multi-geometries\". 100 000 m by default (~100 km)."
    ),
    "Повторяющиеся вершины подряд": "Repeated vertices in a row",
    "У объекта есть соседние вершины с одинаковыми координатами.": (
        "The feature has adjacent vertices with identical coordinates."
    ),
    "Проверка сравнивает число вершин объекта с числом вершин после ST_RemoveRepeatedPoints: если значение уменьшилось, в геометрии есть подряд идущие вершины с одинаковыми координатами. Так выглядят данные после импорта из CAD и Excel, после ручной оцифровки двойным щелчком и после склейки линий: лишние вершины ломают топологию (нулевые сегменты, ST_IsSimple возвращает false), мешают упрощению и увеличивают размер геометрии.": (
        "The check compares the vertex count of the feature with the count after ST_RemoveRepeatedPoints: if the value decreased, the geometry has adjacent vertices with identical coordinates. This is what data looks like after importing from CAD and Excel, after digitising with a double click and after merging lines: the extra vertices break topology (zero-length segments, ST_IsSimple returns false), get in the way of simplification and increase the geometry size."
    ),
    "Удалить повторяющиеся вершины: UPDATE ... SET geom = ST_RemoveRepeatedPoints(geom) — только для найденных объектов.": (
        "Remove the repeated vertices: UPDATE ... SET geom = ST_RemoveRepeatedPoints(geom) — only for the features that were found."
    ),
    "Очень крупная геометрия": "Very large geometry",
    "Размер геометрии в байтах выше порога из настроек.": (
        "The geometry size in bytes is above the configured threshold."
    ),
    "Дыры в полигонах": "Holes in polygons",
    "У полигона есть внутренние кольца.": "The polygon has interior rings.",

    "Сведения берутся из системного каталога: у геометрического столбца нет ограничения типа (typmod), поэтому в таблице могут оказаться точки, линии и полигоны одновременно. Без ограничения типа PostGIS не проверяет корректность вставки, а QGIS не может построить оформление и легенду по типу слоя. Проверка мгновенная: данные таблицы не читаются.": (
        "The information comes from the system catalog: the geometry column has no type constraint (typmod), so the table may hold points, lines and polygons at once. Without a type constraint PostGIS does not validate inserts and QGIS cannot build styling and a legend from the layer type. The check is instant: the table data is not read."
    ),
    "Задать тип и SRID ограничением: ALTER TABLE ... ALTER COLUMN geom TYPE geometry(Point, 4326) USING geom::geometry(Point, 4326).": (
        "Set the type and SRID with a constraint: ALTER TABLE ... ALTER COLUMN geom TYPE geometry(Point, 4326) USING geom::geometry(Point, 4326)."
    ),
    "Каталог PostGIS сообщает SRID, которого нет в spatial_ref_sys: PostGIS не знает параметров этой системы координат. Объекты отображаются в неизвестной системе, ST_Transform невозможен, а расчёт площадей и длин даёт неверные числа. Проверка выполняется по каталогу и не читает данные.": (
        "The PostGIS catalog reports an SRID that is missing from spatial_ref_sys: PostGIS does not know the parameters of that coordinate system. Features are drawn in an unknown system, ST_Transform is impossible and area and length calculations give wrong numbers. The check runs over the catalog and does not read the data."
    ),
    "Добавить систему координат в spatial_ref_sys или пересоздать столбец с корректным SRID: ALTER TABLE ... ALTER COLUMN geom TYPE geometry(Point, <SRID>) USING ST_SetSRID(geom, <SRID>).": (
        "Add the coordinate system to spatial_ref_sys or recreate the column with a valid SRID: ALTER TABLE ... ALTER COLUMN geom TYPE geometry(Point, <SRID>) USING ST_SetSRID(geom, <SRID>)."
    ),
    "Каталог показывает, что столбец геометрии допускает пустые значения. Пока ограничения нет, любой импорт или ручная вставка может добавить объект без координат, и такие строки всплывут позже как «пустая геометрия». Ограничение ставится один раз и закрывает эту возможность. Проверка мгновенная.": (
        "The catalog shows that the geometry column allows empty values. While the constraint is missing, any import or manual insert can add a feature without coordinates, and such rows show up later as empty geometry. The constraint is set once and closes that possibility. The check is instant."
    ),
    "Убедиться, что пустых объектов нет, и запретить их: ALTER TABLE ... ALTER COLUMN geom SET NOT NULL.": (
        "Make sure there are no empty features and forbid them: ALTER TABLE ... ALTER COLUMN geom SET NOT NULL."
    ),
    "По столбцу геометрии построен индекс другого типа (btree, hash) — PostGIS не использует его в пространственных операторах. Такой индекс занимает место и замедляет вставку, но не ускоряет фильтры ST_Intersects, ST_DWithin и поиск по рамке. Сведения берутся из каталога, данные не читаются.": (
        "The geometry column has an index of another type (btree, hash) which PostGIS does not use for spatial operators. Such an index takes space and slows inserts down but does not speed up ST_Intersects, ST_DWithin or bounding box searches. The information comes from the catalog, the data is not read."
    ),
    "Удалить бесполезный индекс и построить GiST: DROP INDEX ...; CREATE INDEX ... ON ... USING gist (geom).": (
        "Drop the useless index and build a GiST one: DROP INDEX ...; CREATE INDEX ... ON ... USING gist (geom)."
    ),
    "Каталог показывает два и более GiST-индекса по одному и тому же столбцу геометрии. Планировщик использует только один, а каждый лишний занимает диск и замедляет каждую вставку и обновление. Обычно так остаётся после экспериментов с индексами. Проверка мгновенная, данные не читаются.": (
        "The catalog shows two or more GiST indexes on the same geometry column. The planner uses only one of them, while every extra index takes disk space and slows every insert and update. This usually stays behind after index experiments. The check is instant and does not read the data."
    ),
    "Оставить один индекс и удалить остальные: DROP INDEX ... для каждого лишнего GiST-индекса.": (
        "Keep one index and drop the rest: DROP INDEX ... for every extra GiST index."
    ),
    "PostgreSQL хранит дату последнего ANALYZE. Если она старше порога из настроек (по умолчанию 30 дней) или её нет, планировщик оценивает количество строк по устаревшим данным: пространственные фильтры начинают читать таблицу целиком, а сводки и проверки качества идут в разы дольше. Сведения берутся из pg_stat_user_tables, данные не читаются.": (
        "PostgreSQL stores the date of the last ANALYZE. If it is older than the threshold from the settings (30 days by default) or missing, the planner estimates row counts from outdated data: spatial filters start reading the whole table and summaries and quality checks take many times longer. The information comes from pg_stat_user_tables, the data is not read."
    ),
    "Обновить статистику: ANALYZE <схема>.<таблица>; при частых изменениях проверить настройки autovacuum.": (
        "Refresh the statistics: ANALYZE <schema>.<table>; with frequent changes check the autovacuum settings."
    ),
    "Проверка ищет линии, которые не являются простыми: контур заходит сам в себя или линия дважды проходит через одну точку. ST_IsValid для линий это не проверяет, поэтому обычная проверка валидности такие объекты пропускает. Непростые линии дают некорректную длину, ломают маршрутизацию и топологические операции.": (
        "The check looks for lines that are not simple: the path crosses itself or the line passes through the same point twice. ST_IsValid does not test this for lines, so the usual validity check skips such features. Non-simple lines give a wrong length and break routing and topology operations."
    ),
    "Разрезать линию на простые части: ST_LineMerge или ST_Node(geom), затем проверить результат ST_IsSimple.": (
        "Split the line into simple parts: ST_LineMerge or ST_Node(geom), then verify the result with ST_IsSimple."
    ),
    "Для географических данных проверяется признак перевёрнутых осей: долгота по модулю не больше 90, а широта больше 90 — значит координаты вставлены как (широта, долгота). Такие объекты уезжают на другой конец планеты, и «Приблизить к слою» показывает весь мир. Проверка выполняется только для SRID 4326.": (
        "For geographic data the check looks for swapped axes: the longitude modulo is at most 90 while the latitude is above 90, which means the coordinates were inserted as (latitude, longitude). Such features move to the other side of the planet and Zoom to layer shows the whole world. The check runs only for SRID 4326."
    ),
    "Поменять координаты местами: UPDATE ... SET geom = ST_FlipCoordinates(geom) WHERE ... — только для найденных объектов.": (
        "Swap the coordinates: UPDATE ... SET geom = ST_FlipCoordinates(geom) WHERE ... — only for the found features."
    ),
    "Сравнивается число вершин объекта (ST_NPoints) с порогом из настроек — по умолчанию 10 000. Такие объекты появляются после сложения геометрий без упрощения и делают слой тяжёлым: QGIS долго рисует карту, медленно работают выборки и экспорт. Порог задаётся на вкладке проверок.": (
        "The number of vertices (ST_NPoints) is compared with the threshold from the settings — 10 000 by default. Such features appear after merging geometries without simplification and make the layer heavy: QGIS draws the map slowly and selections and exports are slow. The threshold is set on the checks tab."
    ),
    "Упростить геометрию: UPDATE ... SET geom = ST_SimplifyPreserveTopology(geom, <допуск>) или ST_Subdivide для очень длинных объектов.": (
        "Simplify the geometry: UPDATE ... SET geom = ST_SimplifyPreserveTopology(geom, <tolerance>) or ST_Subdivide for very long features."
    ),
    "Проверка ищет полигоны с площадью меньше порога — по умолчанию 1 квадратная единица. Такие «осколки» обычно остаются после обрезки и наложения слоёв, засоряют атрибутивные таблицы и попадают в отчёты как полноценные объекты. Для географических данных площадь считается в квадратных метрах.": (
        "The check looks for polygons whose area is below the threshold — 1 square unit by default. Such splinters usually stay behind after clipping and overlaying layers, clutter the attribute table and end up in reports as full features. For geographic data the area is measured in square metres."
    ),
    "Удалить осколки или объединить их с соседями: DELETE FROM ... WHERE ST_Area(geom) < <порог>.": (
        "Delete the splinters or merge them with neighbours: DELETE FROM ... WHERE ST_Area(geom) < <threshold>."
    ),
    "Проверка ищет объекты с третьей координатой или измерением M (ST_NDims и ST_Zmflag). Разная размерность в одном столбце ломает сравнение геометрий, мешает экспорту в простые форматы и даёт неожиданные результаты в операциях наложения.": (
        "The check looks for features with a third coordinate or an M measure (ST_NDims and ST_Zmflag). Mixed dimensionality in one column breaks geometry comparison, prevents export to simple formats and gives unexpected results in overlay operations."
    ),
    "Привести объекты к 2D: UPDATE ... SET geom = ST_Force2D(geom), затем задать тип столбца geometry(<Тип>, <SRID>).": (
        "Bring the features to 2D: UPDATE ... SET geom = ST_Force2D(geom), then set the column type to geometry(<Type>, <SRID>)."
    ),
    "Проверка ищет объекты-коллекции, в которых смешаны точки, линии и полигоны. Коллекции не поддерживаются частью операций PostGIS и плохо отображаются в QGIS: оформление задаётся по одному типу, экспорт в Shapefile такие объекты теряет.": (
        "The check looks for collection features that mix points, lines and polygons. Collections are not supported by part of the PostGIS operations and are drawn poorly in QGIS: styling is set per single type and a Shapefile export loses such features."
    ),
    "Разобрать коллекции на однотипные объекты: ST_CollectionExtract(geom, 1|2|3) или ST_Dump с созданием отдельных строк.": (
        "Split the collections into single-type features: ST_CollectionExtract(geom, 1|2|3) or ST_Dump writing the parts as separate rows."
    ),
    "Сравнивается ST_NumGeometries с порогом — по умолчанию 1000. Объект из тысяч частей (например, мультиполигон всей страны) рисуется и обрабатывается как единое целое: одна операция блокирует таблицу на минуты, а редактор QGIS зависает при выделении такого объекта.": (
        "ST_NumGeometries is compared with the threshold — 1000 by default. A feature of thousands of parts (for example a multipolygon of a whole country) is drawn and processed as a whole: one operation locks the table for minutes and the QGIS editor freezes when such a feature is selected."
    ),
    "Разделить объект: ST_Subdivide(geom, <число вершин>) с записью частей отдельными строками.": (
        "Split the feature: ST_Subdivide(geom, <vertex count>) writing the parts as separate rows."
    ),
    "Сравнивается pg_column_size(geom) с порогом — по умолчанию 1 МБ. Крупные объекты вычитываются целиком при любом обращении, из-за чего карта и проверки качества замедляются, а TOAST-таблица растёт быстрее данных.": (
        "pg_column_size(geom) is compared with the threshold — 1 MB by default. Large features are read entirely on any access, so the map and the quality checks slow down and the TOAST table grows faster than the data."
    ),
    "Упростить или разбить объект: ST_SimplifyPreserveTopology или ST_Subdivide.": (
        "Simplify or split the feature: ST_SimplifyPreserveTopology or ST_Subdivide."
    ),
    "Проверка ищет полигоны с внутренними кольцами (ST_NumInteriorRings). Иногда дыры нужны, но чаще это следствие плохого наложения или обрезки: объект разваливается на кольцо, и площадь считается меньше настоящей. Список таких объектов помогает быстро понять, где геометрия испорчена.": (
        "The check looks for polygons with interior rings (ST_NumInteriorRings). Sometimes holes are intended, but more often they are the result of a bad overlay or clipping: the feature falls apart into a ring and the area is counted as smaller than it is. The list of such features shows quickly where the geometry is damaged."
    ),
    "Проверить дыры на карте и при необходимости залить их: ST_MakePolygon(ST_ExteriorRing(geom)).": (
        "Inspect the holes on the map and fill them in when needed: ST_MakePolygon(ST_ExteriorRing(geom))."
    ),
    "Дубли по атрибутам": (
        "Attribute duplicates"
    ),
    "Сохранить": (
        "Save"
    ),

    "Полные дубли строк, дубли составного ключа, совпадения без учёта регистра и частичные вхождения.": (
        "Exact duplicate rows, composite key duplicates, matches ignoring case and partial matches."
    ),
    "Одна проверка объединяет четыре вида дублей по атрибутам: полные дубли строк (совпадают все атрибутивные столбцы), дубли составного ключа (совпадают все текстовые столбцы), совпадения без учёта регистра и лишних пробелов («Москва» и «москва ») и частичные вхождения — когда значение целиком входит в другое значение, например «ЯмалоНенецкий автономный окру» входит в «ЯмалоНенецкий автономный округ». Для частичных вхождений показывается процент вхождения — доля длины короткого значения в длинном. Дубли завышают статистику, дают двойные подписи на карте и мешают объединять данные из разных источников. Подробный список с процентами открывается двойным щелчком по ячейке.": (
        "One check unites four kinds of attribute duplicates: exact duplicate rows (all attribute columns match), composite key duplicates (all text columns match), matches ignoring case and repeated spaces (\"Moscow\" and \"moscow \") and partial matches, when one value is contained in another, for example \"Yamalo-Nenets autonomous okru\" is contained in \"Yamalo-Nenets autonomous okrug\". Partial matches carry the match percentage, the share of the shorter value in the longer one. Duplicates inflate statistics, double the map labels and get in the way when data from different sources is merged. The detailed list with percentages opens on a double click on the cell."
    ),
    "Просмотреть подробный список двойным щелчком по ячейке и объединить или удалить лишние записи; для совпадений без учёта регистра привести значения к единому написанию, для частичных вхождений — заменить обрезанное значение полным.": (
        "Open the detailed list with a double click on the cell and merge or delete the extra records; for case-insensitive matches bring the values to one spelling, for partial matches replace the truncated value with the full one."
    ),

    "По спецификации OGC внешнее кольцо полигона обходится против часовой стрелки, внутренние — по часовой. Проверка сравнивает геометрию с ST_ForcePolygonCCW: если они различаются, ориентация обратная. Часть ГИС и форматов (Shapefile, некоторые веб-сервисы) ожидают именно такую ориентацию, иначе полигон рисуется «вывернутым» или считается внешней областью.": (
        "By the OGC specification the outer ring of a polygon is walked counter-clockwise and the inner rings clockwise. The check compares the geometry with ST_ForcePolygonCCW: if they differ, the orientation is reversed. Part of the GIS and formats (Shapefile, some web services) expect exactly this orientation, otherwise the polygon is drawn inverted or is treated as the outer area."
    ),
    "Привести ориентацию колец к спецификации: UPDATE ... SET geom = ST_ForcePolygonCCW(geom).": (
        "Bring the ring orientation to the specification: UPDATE ... SET geom = ST_ForcePolygonCCW(geom)."
    ),
    "Проверка ищет линии с длиной меньше порога — по умолчанию 1 единица. Такие обрезки появляются после наложения и обрезки слоёв и выглядят на карте точками: они завышают количество объектов, мешают генерализации и попадают в отчёты как самостоятельные дороги или реки. Для географических данных длина считается в метрах.": (
        "The check looks for lines shorter than the threshold — 1 unit by default. Such clippings stay behind after overlaying and clipping layers and look like points on the map: they inflate the feature count, get in the way of generalisation and end up in reports as separate roads or rivers. For geographic data the length is measured in metres."
    ),
    "Удалить обрезки или объединить их с соседними линиями: DELETE FROM ... WHERE ST_Length(geom) < <порог>.": (
        "Delete the clippings or merge them with neighbouring lines: DELETE FROM ... WHERE ST_Length(geom) < <threshold>."
    ),
    "Проверка ищет полигоны, у которых внутреннее кольцо лежит вне внешней оболочки: PostGIS сообщает причину «Hole lies outside shell». Обычно это следствие ручной правки или неудачного объединения: дыра «висит» снаружи и вырезает чужие территории, из-за чего ломается расчёт площадей при наложении.": (
        "The check looks for polygons whose inner ring lies outside the outer shell: PostGIS reports the reason Hole lies outside shell. Usually this comes from manual editing or a failed merge: the hole hangs outside and cuts out other territories, which breaks area calculations on overlay."
    ),
    "Удалить или залить внешние дыры: ST_MakePolygon(ST_ExteriorRing(geom)) либо исправить кольца вручную в редакторе QGIS.": (
        "Delete or fill the outside holes: ST_MakePolygon(ST_ExteriorRing(geom)) or fix the rings manually in the QGIS editor."
    ),
    "Кольца против часовой стрелки": "Clockwise ring orientation",
    "Ориентация внешнего кольца не по спецификации OGC.": "The outer ring orientation does not follow the OGC specification.",
    "Микролинии": "Tiny lines",
    "Длина линии меньше порога из настроек.": "The line length is below the configured threshold.",
    "Дыры за пределами полигона": "Holes outside the polygon",
    "Внутреннее кольцо выходит за внешнюю оболочку.": "The inner ring lies outside the outer shell.",
    "Минимальная длина линии": "Minimum line length",
    "Минимальная длина линии, м": "Minimum line length, m",

    "По спецификации OGC внешнее кольцо полигона обходится против часовой стрелки, внутренние — по часовой. Проверка сравнивает геометрию с ST_ForcePolygonCCW: если порядок вершин отличается, ориентация обратная. Часть ГИС и форматов (Shapefile, некоторые веб-сервисы) ожидают именно такую ориентацию, иначе полигон рисуется «вывернутым» или считается внешней областью.": (
        "By the OGC specification the outer ring of a polygon is walked counter-clockwise and the inner rings clockwise. The check compares the geometry with ST_ForcePolygonCCW: if the vertex order differs, the orientation is reversed. Part of the GIS and formats (Shapefile, some web services) expect exactly this orientation, otherwise the polygon is drawn inverted or is treated as the outer area."
    ),


    "Пересечения полигонов внутри слоя": "Overlaps between polygons of the same layer",
    "Полигоны одного слоя накладываются друг на друга.": "Polygons of one layer overlap each other.",
    "Проверка ищет пары объектов одного слоя, которые пересекаются с ненулевой площадью (ST_Overlaps). В корректном полигональном слое объекты могут касаться границами, но не накладываться: наложения дают двойной учёт площади, ломают пространственные соединения и приводят к тому, что один и тот же участок попадает в два района. Проверка тяжёлая: это соединение таблицы с самой собой по рамке (&&), поэтому по умолчанию выключена и включается вручную.": (
        "The check looks for pairs of features in the same layer that intersect with a non-zero area (ST_Overlaps). A valid polygon layer may touch along boundaries but must not overlap: overlaps double-count the area, break spatial joins and put the same patch of land into two districts. The check is heavy: it joins the table with itself on the bounding box (&&), so it is switched off by default and enabled manually."
    ),
    "Найти пары запросом SELECT a.id, b.id FROM ... a JOIN ... b ON a.geom && b.geom AND ST_Overlaps(a.geom, b.geom) и устранить наложение: разрезать объекты (ST_Difference) или объединить их (ST_Union).": (
        "Find the pairs with SELECT a.id, b.id FROM ... a JOIN ... b ON a.geom && b.geom AND ST_Overlaps(a.geom, b.geom) and remove the overlap: cut the features (ST_Difference) or merge them (ST_Union)."
    ),
    "Почти дубли геометрий": "Near-duplicate geometries",
    "Объекты совпадают со сдвигом в пределах допуска.": "Features match within the tolerance distance.",
    "Проверка ищет пары объектов одного слоя, расстояние между которыми меньше допуска из настроек — по умолчанию 1 единица, для географических данных 1 метр. Так выглядят объекты, загруженные дважды с небольшим сдвигом или оцифрованные повторно: они выдают себя за разные записи, но описывают одно и то же место. Точное сравнение геометрий такие пары не находит. Проверка тяжёлая (соединение таблицы с самой собой), по умолчанию выключена.": (
        "The check looks for pairs of features in the same layer whose distance is below the threshold from the settings — 1 unit by default, 1 metre for geographic data. This is how features look when they were loaded twice with a small shift or digitised again: they pose as separate records but describe the same place. An exact geometry comparison does not find such pairs. The check is heavy (it joins the table with itself) and is switched off by default."
    ),
    "Сравнить пары запросом SELECT a.id, b.id, ST_Distance(a.geom, b.geom) ... WHERE ST_DWithin(a.geom, b.geom, <допуск>) и удалить лишнюю запись.": (
        "Compare the pairs with SELECT a.id, b.id, ST_Distance(a.geom, b.geom) ... WHERE ST_DWithin(a.geom, b.geom, <tolerance>) and delete the extra record."
    ),
    "Сливеры (узкие щели)": "Slivers (narrow gaps)",
    "Полигоны касаются друг друга с почти нулевой площадью наложения.": "Polygons touch with a nearly zero overlap area.",
    "Проверка ищет пары полигонов одного слоя, которые касаются границами, но наложение у них меньше порога из настроек — по умолчанию 1 квадратная единица, для географических данных 1 м². Такие «сливеры» остаются после неточной оцифровки смежных границ и после оверлеев: вместо общей границы между объектами появляется тонкая щель или нахлёст. Проверка тяжёлая (соединение таблицы с самой собой), по умолчанию выключена.": (
        "The check looks for pairs of polygons in the same layer that touch along boundaries with an overlap below the threshold from the settings — 1 square unit by default, 100 m² for geographic data. Such slivers stay behind after imprecise digitising of shared borders and after overlays: instead of a common border there is a thin gap or overlap. The check is heavy (it joins the table with itself) and is switched off by default."
    ),
    "Сшить границы соседних объектов: ST_Snap(a.geom, b.geom, <допуск>) для каждой пары или пересобрать слой топологически.": (
        "Stitch the borders of neighbouring features: ST_Snap(a.geom, b.geom, <tolerance>) for each pair or rebuild the layer topologically."
    ),
    "Допуск для почти дублей": "Tolerance for near duplicates",
    "Допуск для почти дублей, м": "Tolerance for near duplicates, m",
    "Максимальная площадь сливера": "Maximum sliver area",
    "Максимальная площадь сливера, м²": "Maximum sliver area, m²",

    "Раздувание таблицы": "Table bloat",
    "Мёртвых строк больше порога от числа живых.": "Dead rows exceed the configured share of live rows.",
    "PostgreSQL хранит мёртвые строки до очистки, и pg_stat_user_tables показывает их число. Если мёртвых строк больше порога из настроек (по умолчанию 20 % от живых), таблица занимает лишнее место, а чтение проходит по страницам, где уже нет нужных данных: карта, выборки и проверки качества замедляются. Сведения берутся из каталога, данные не читаются.": (
        "PostgreSQL keeps dead rows until they are cleaned up, and pg_stat_user_tables reports their count. If dead rows exceed the threshold from the settings (20 % of live rows by default), the table takes extra space and reads walk through pages that no longer hold the needed data: the map, selections and quality checks slow down. The information comes from the catalog, the data is not read."
    ),
    "Очистить таблицу: VACUUM (ANALYZE) <схема>.<таблица>; при сильном раздувании — VACUUM FULL (блокирует запись) или pg_repack.": (
        "Clean the table up: VACUUM (ANALYZE) <schema>.<table>; with heavy bloat use VACUUM FULL (it blocks writes) or pg_repack."
    ),
    "Нет первичного ключа": "No primary key",
    "У таблицы нет ограничения PRIMARY KEY.": "The table has no PRIMARY KEY constraint.",
    "Каталог показывает, что первичного ключа нет. Такую таблицу нельзя корректно редактировать в QGIS: слой открывается только на чтение, потому что редактору нечем однозначно указать строку. Кроме того, ничто не мешает появлению полных дублей. Проверка мгновенная, данные не читаются.": (
        "The catalog shows there is no primary key. Such a table cannot be edited in QGIS properly: the layer opens read-only because the editor has no way to address a single row. Nothing prevents exact duplicate rows either. The check is instant and does not read the data."
    ),
    "Добавить первичный ключ: ALTER TABLE ... ADD PRIMARY KEY (id) или создать столбец-идентификатор (GENERATED ALWAYS AS IDENTITY).": (
        "Add a primary key: ALTER TABLE ... ADD PRIMARY KEY (id) or create an identifier column (GENERATED ALWAYS AS IDENTITY)."
    ),
    "Геометрия не первая в индексе": "Geometry is not first in the index",
    "В индексе первым идёт другой столбец, поэтому фильтры его не используют.": "Another column comes first in the index, so spatial filters do not use it.",
    "Индекс по геометрии составной и геометрический столбец стоит в нём не первым (например, (тип, geom)). PostGIS использует такой индекс только при условии по первому столбцу, поэтому поиск по рамке и ST_Intersects его не применяют. Индекс занимает место и замедляет вставку. Сведения берутся из каталога, данные не читаются.": (
        "The geometry index is composite and the geometry column is not first in it (for example (kind, geom)). PostGIS uses such an index only with a condition on the first column, so bounding box searches and ST_Intersects skip it. The index takes space and slows inserts down. The information comes from the catalog, the data is not read."
    ),
    "Построить отдельный индекс по геометрии: CREATE INDEX ... ON ... USING gist (geom) — или переставить столбцы в существующем.": (
        "Build a separate index on the geometry: CREATE INDEX ... ON ... USING gist (geom) — or reorder the columns of the existing one."
    ),
    "Нет комментария к таблице": "No table comment",
    "У таблицы нет описания в каталоге.": "The table has no description in the catalog.",
    "Слой без комментария непонятен пользователю: в списке таблиц вместо описания пусто, и приходится угадывать содержимое по имени. Комментарий виден в QGIS, в каталоге и в выгрузках плагина, поэтому это дешёвый способ задокументировать данные. Проверка мгновенная, данные не читаются.": (
        "A layer without a comment is unclear to the user: the table list shows an empty description and the content has to be guessed from the name. The comment is visible in QGIS, in the catalog and in the plugin exports, so it is a cheap way to document the data. The check is instant and does not read the data."
    ),
    "Добавить описание: COMMENT ON TABLE <схема>.<таблица> IS 'что это за данные'.": (
        "Add a description: COMMENT ON TABLE <schema>.<table> IS 'what this data is'."
    ),
    "Схема вне search_path": "Schema is outside search_path",
    "Схемы таблицы нет в пути поиска текущего соединения.": "The table schema is missing from the search path of the connection.",
    "PostgreSQL ищет объекты без указания схемы по search_path. Если схемы таблицы в нём нет, слой может «пропасть»: QGIS и другие клиенты не находят таблицу по короткому имени, а функции PostGIS возвращают ошибку. Плагин добавляет в путь public, postgis и topology, поэтому проверка ловит слои из остальных схем. Сведения берутся из каталога, данные не читаются.": (
        "PostgreSQL looks up unqualified objects through search_path. If the table schema is not in it, the layer may disappear: QGIS and other clients cannot find the table by its short name and PostGIS functions return an error. The plugin adds public, postgis and topology to the path, so the check catches layers from other schemas. The information comes from the catalog, the data is not read."
    ),
    "Добавить схему в путь поиска: SET search_path TO <схема>, public или ALTER DATABASE ... SET search_path.": (
        "Add the schema to the search path: SET search_path TO <schema>, public or ALTER DATABASE ... SET search_path."
    ),
    "Геометрия из чужой схемы": "Geometry type from another schema",
    "Тип geometry принадлежит нестандартной схеме.": "The geometry type belongs to a non-standard schema.",
    "Тип столбца geometry зарегистрирован не в public, а в другой схеме (например, после переноса базы или установки расширения в отдельную схему). При восстановлении дампа или переносе в другую базу такой столбец не находится, и таблица читается как обычная без геометрии. Сведения берутся из каталога, данные не читаются.": (
        "The geometry column type is registered not in public but in another schema (for example after moving the database or installing the extension into a separate schema). When a dump is restored or the table is moved to another database, such a column is not found and the table reads as an ordinary one without geometry. The information comes from the catalog, the data is not read."
    ),
    "Перенести тип в public: ALTER EXTENSION postgis SET SCHEMA public или привести столбец к public.geometry.": (
        "Move the type into public: ALTER EXTENSION postgis SET SCHEMA public or cast the column to public.geometry."
    ),
    "Доля мёртвых строк, %": "Dead row share, %",
    "Значения справочника НСИ (по одному в строке)": (
        "Reference list values (one per line)"
    ),
    "Список допустимых значений для проверки «Значения вне "
    "справочника НСИ»: каждое значение с новой строки или через "
    "точку с запятой. Сравнение идёт с обрезанными пробелами и "
    "чувствительно к регистру. Пока список пуст, проверка не "
    "выполняется.": (
        "The allowed values list for the \"Values outside the reference list\" "
        "check: every value on its own line or separated by a semicolon. The "
        "comparison uses trimmed values and is case sensitive. While the list "
        "is empty the check does not run."
    ),
    "Шаблоны полей: колонка | регулярное выражение": (
        "Field patterns: column | regular expression"
    ),
    "Шаблоны для проверки «Значения не по шаблону»: в каждой "
    "строке сначала имя колонки, потом вертикальная черта и "
    "регулярное выражение, например cadnum|^\\d{2}:\\d{2}:\\d{6,7}:\\d+$. "
    "Символ * вместо имени колонки задаёт шаблон для всех "
    "текстовых столбцов. Пока шаблоны не заданы, проверка не "
    "выполняется.": (
        "Patterns for the \"Values that break the pattern\" check: in every "
        "line the column name, then a vertical bar and a regular expression, "
        "for example cadnum|^\\d{2}:\\d{2}:\\d{6,7}:\\d+$. The * symbol instead "
        "of a column name sets the pattern for all text columns. While no "
        "patterns are set the check does not run."
    ),
    "Пороги и списки применяются к проверкам «Слишком много вершин», «Микрообъекты», «Микролинии», «Слишком много частей», «Разнесённые мультигеометрии», «Очень крупная геометрия», «Устаревшая статистика таблицы», «Почти дубли геометрий», «Сливеры (узкие щели)», «Раздувание таблицы», «Аномально большой объект», «Пространственные выбросы», «Много дыр в полигоне», «Отрицательные и вне диапазона значения», «Почти дубликаты (опечатки)», «Нарушен порядок дат», «Долгие транзакции», «Много партиций», «Широкие таблицы», «Циклы и ссылки на себя», «Висячие ссылки», «Дубли по ключевым колонкам», «Копия одного поля в другое», «Лишние знаки после запятой», «Транслит в коде», «Короткие сегменты», «Острые углы и шипы», «Плотность вершин», «Дыры больше половины объекта», «Z вне диапазона», «Объекты вне эталонной территории», «Линии без общего узла в пределах допуска», «Значения вне справочника НСИ» и «Значения не по шаблону».": (
        "The thresholds and lists apply to the checks \"Too many vertices\", \"Tiny polygons\", \"Tiny lines\", \"Too many parts\", \"Scattered multi-geometries\", \"Very large geometry\", \"Stale table statistics\", \"Near-duplicate geometries\", \"Slivers (narrow gaps)\", \"Table bloat\", \"Abnormally large feature\", \"Spatial outliers\", \"Many holes in a polygon\", \"Negative and out-of-range values\", \"Near duplicates (typos)\", \"Date order is broken\", \"Long transactions\", \"Many partitions\", \"Wide tables\", \"Cycles and self-references\", \"Dangling references\", \"Duplicates by key columns\", \"Copy of one field into another\", \"Extra decimal places\", \"Transliteration in a code\", \"Short segments\", \"Sharp angles and spikes\", \"Vertex density\", \"Holes bigger than half the feature\", \"Z out of range\", \"Features outside the reference territory\", \"Lines without a shared node within the tolerance\", \"Values outside the reference list\" and \"Values that break the pattern\"."
    ),

    "Загрузить в текущий проект и показать на карте": (
        "Load into the current project and show on the map"
    ),
    "Загрузить в текущий проект и выделить проблемные объекты": (
        "Load into the current project and select the problem features"
    ),
    "Проверка не выделяет объекты на карте": (
        "The check does not select features on the map"
    ),
    "Условие проверки не подходит к слою": (
        "The check condition does not fit the layer"
    ),
    "не удалось выделить объекты": "failed to select features",
    "выделено объектов: {}": "features selected: {}",
    "Не удалось загрузить слой": "Failed to load the layer",
    "Слой уже в проекте": "The layer is already in the project",
    "Слой добавлен на карту": "The layer was added to the map",
    "Нет доступа к окну QGIS": "No access to the QGIS window",
    "Не открыт проект QGIS": "No QGIS project is open",
    "Нет доступа к карте QGIS": "No access to the QGIS map canvas",

    # Статистика проверок
    "Общее": "General",
    "Все проверки": "All checks",
    "Слои": "Layers",
    "Все слои": "All layers",
    "Было/стало": "Before/after",
    "Показать текущую и предыдущую проверку": (
        "Show the current and the previous run"
    ),
    "Было": "Before",
    "Стало": "After",
    "Разница": "Difference",
    "Было / стало: проблемы по прогонам": "Before / after: problems per run",
    "Проверок в сравнении: {}": "Checks compared: {}",
    "улучшилось: {}": "improved: {}",
    "ухудшилось: {}": "worsened: {}",
    "Сравнивать нечего: нужен второй прогон": (
        "Nothing to compare: a second run is needed"
    ),
    "Проверка": "Check",
    "Дата": "Date",
    "Проблем": "Problems",
    "Пространственные данные": "Spatial data",
    "Атрибутивные данные": "Attribute data",
    "Очистить историю": "Clear history",
    "Динамика проблем": "Problems over time",
    "Динамика по всем проверкам": "Problems over time, all checks",
    "Записей в истории: {}": "Records in history: {}",
    "прогонов на графике: {}": "runs on the chart: {}",
    "История проверок пуста": "The check history is empty",
    "Экспорт истории проверок": "Export the check history",

    "Выбрать все": "Select all",
    "Сбросить все": "Clear all",
    "По умолчанию": "Defaults",
    "Вернуть выбор по умолчанию": "Restore the default selection",
    "Выбрано {}/{}": "Selected {}/{}",

    "Объект с числом вершин больше этого значения считается тяжёлым: карта рисуется медленно, выборки и экспорт тормозят. Проверка «Слишком много вершин». По умолчанию 10 000.": (
        "A feature with more vertices than this is considered heavy: the map draws slowly and selections and exports lag. Check \"Too many vertices\". 10 000 by default."
    ),
    "Полигоны с площадью меньше этого значения считаются осколками после наложения и обрезки слоёв. Единицы — единицы системы координат слоя (для метровых СК это квадратные метры). Проверка «Микрообъекты».": (
        "Polygons with an area below this value count as splinters left after overlaying and clipping layers. The unit is the unit of the layer CRS (square metres for metre-based systems). Check \"Tiny polygons\"."
    ),
    "То же для слоёв в SRID 4326: площадь считается через ST_Area(geography), поэтому порог задаётся в квадратных метрах и не зависит от градусов. Проверка «Микрообъекты».": (
        "The same for SRID 4326 layers: the area is measured with ST_Area(geography), so the threshold is set in square metres and does not depend on degrees. Check \"Tiny polygons\"."
    ),
    "Линии короче этого значения считаются обрезками и на карте выглядят точками. Единицы — единицы системы координат слоя. Проверка «Микролинии».": (
        "Lines shorter than this value count as clippings and look like points on the map. The unit is the unit of the layer CRS. Check \"Tiny lines\"."
    ),
    "То же для слоёв в SRID 4326: длина считается через ST_Length(geography), порог задаётся в метрах. Проверка «Микролинии».": (
        "The same for SRID 4326 layers: the length is measured with ST_Length(geography), so the threshold is set in metres. Check \"Tiny lines\"."
    ),
    "Объекты, расстояние между которыми меньше этого допуска, считаются почти дублями: загружены дважды со сдвигом или оцифрованы повторно. Единицы — единицы системы координат слоя. Проверка «Почти дубли геометрий».": (
        "Features whose distance is below this tolerance count as near duplicates: loaded twice with a shift or digitised again. The unit is the unit of the layer CRS. Check \"Near-duplicate geometries\"."
    ),
    "То же для слоёв в SRID 4326: расстояние считается в метрах, поэтому допуск задаётся в метрах. Проверка «Почти дубли геометрий».": (
        "The same for SRID 4326 layers: the distance is measured in metres, so the tolerance is set in metres. Check \"Near-duplicate geometries\"."
    ),
    "Наложение соседних полигонов меньше этого значения считается сливером — узкой щелью на месте общей границы. Единицы — единицы площади системы координат слоя. Проверка «Сливеры (узкие щели)».": (
        "An overlap of neighbouring polygons below this value counts as a sliver, a narrow gap in place of the shared border. The unit is the area unit of the layer CRS. Check \"Slivers (narrow gaps)\"."
    ),
    "То же для слоёв в SRID 4326: площадь наложения считается в квадратных метрах. Значение по умолчанию 100 м², потому что в градусах тонкая щель даёт тысячи квадратных метров. Проверка «Сливеры (узкие щели)».": (
        "The same for SRID 4326 layers: the overlap area is measured in square metres. The default is 100 m², because in degrees a thin gap easily reaches thousands of square metres. Check \"Slivers (narrow gaps)\"."
    ),
    "Объект с числом частей больше этого значения (мультиполигон из тысяч кусков) тяжело рисуется и блокирует таблицу при правке. Проверка «Слишком много частей в объекте». По умолчанию 1000.": (
        "A feature with more parts than this (a multipolygon of thousands of pieces) draws slowly and locks the table when edited. Check \"Too many parts per feature\". 1000 by default."
    ),
    "Геометрия крупнее этого размера в байтах читается целиком при каждом обращении, из-за чего карта и проверки замедляются. Проверка «Очень крупная геометрия». По умолчанию 1 000 000 байт.": (
        "A geometry larger than this size in bytes is read entirely on every access, which slows the map and the checks down. Check \"Very large geometry\". 1 000 000 bytes by default."
    ),
    "Если ANALYZE не запускался дольше этого числа дней, планировщик оценивает строки по устаревшим данным и читает таблицу целиком. Проверка «Устаревшая статистика таблицы». По умолчанию 30 дней.": (
        "If ANALYZE has not run for longer than this number of days, the planner estimates rows from outdated data and reads the whole table. Check \"Stale table statistics\". 30 days by default."
    ),
    "Если мёртвых строк больше этого процента от числа живых, таблица занимает лишнее место и читается медленнее. Проверка «Раздувание таблицы». По умолчанию 20 %.": (
        "If dead rows exceed this share of the live rows, the table takes extra space and reads more slowly. Check \"Table bloat\". 20 % by default."
    ),

    # Качество по НСИ
    "Качество по НСИ": "Reference data quality",
    "Соединение": "Connection",
    "Поле": "Field",
    "Сравнить": "Compare",
    "Значение": "Value",
    "Категория": "Category",
    "Что выбрано": "Selected sources",
    "Параметр": "Parameter",
    "Левая панель": "Left panel",
    "Правая панель": "Right panel",
    "Количество": "Count",
    "Совпало": "Matched",
    "Есть в левой панели, но нет в правой": (
        "Present in the left panel but not in the right"
    ),
    "Есть в правой, но нет в левой": (
        "Present in the right panel but not in the left"
    ),
    "Все из левой панели есть в правой": (
        "Everything from the left panel is present in the right"
    ),
    "Уникальных значений: {}": "Unique values: {}",
    "Всего уникальных значений в сравнении: {}": (
        "Total unique values compared: {}"
    ),
    "Сравнение не выполнялось": "No comparison has been run",
    "Соединение не найдено": "Connection not found",
    "Соединение не выбрано": "No connection selected",
    "Сохраните его": "Save it first",
    "Подключено, но доступных таблиц нет": (
        "Connected, but no tables are available"
    ),
    "Подключено, но нет прав на чтение таблиц: {} (таблиц в базе: {})": (
        "Connected, but no privilege to read tables: {} (tables in the database: {})"
    ),
    "Подключено, но в базе нет таблиц": (
        "Connected, but the database has no tables"
    ),
    "Таблиц в базе: {}, доступно для чтения: {}": (
        "Tables in the database: {}, readable: {}"
    ),
    "Нет доступа к таблице": "No access to the table",
    "Дождитесь окончания текущих проверок": (
        "Wait until the running checks finish"
    ),
    "Загрузите значения с обеих сторон": (
        "Load values on both sides first"
    ),
    "Сначала выполните сравнение": "Run the comparison first",
    "Экспорт списка значений": "Export the list of values",
    "Экспорт результатов сверки": "Export the comparison results",

    # Плагин и панель
    "ZGeo-PG-Каталог": "ZGeo-PG Catalog",
    "ZGeo-PG-Каталог — контроль качества пространственных данных PostGIS": (
        "ZGeo-PG Catalog — PostGIS spatial data quality control"
    ),
    "Открыть плавающую панель ZGeo-PG-Каталог": (
        "Open the ZGeo-PG Catalog dock"
    ),
    "ZGeo-PG — контроль качества пространственных данных PostGIS": (
        "ZGeo-PG — PostGIS spatial data quality control"
    ),
}

_CATEGORY_SOURCES = {}


def normalize_language(value: Any) -> str:
    """Привести значение к поддерживаемому коду языка."""
    text = str(value or DEFAULT_LANGUAGE).strip().lower()
    return LANGUAGE_EN if text.startswith(LANGUAGE_EN) else LANGUAGE_RU


def get_language() -> str:
    return _current_language


def set_language(value: Any) -> str:
    """Установить язык интерфейса и вернуть нормализованный код."""
    global _current_language
    _current_language = normalize_language(value)
    return _current_language


def tr(text: str, *args: Any, **kwargs: Any) -> str:
    """Перевести строку, если включён английский интерфейс."""
    result = text
    if _current_language == LANGUAGE_EN:
        result = EN_TRANSLATIONS.get(text, text)
    if args:
        try:
            result = result.format(*args)
        except (IndexError, KeyError):
            pass
    elif kwargs:
        try:
            result = result.format(**kwargs)
        except (IndexError, KeyError):
            pass
    return result
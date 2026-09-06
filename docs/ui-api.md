# API для будущего UI

Все endpoints ниже только читают данные и не запускают scraping.

## Поиск

```text
GET /api/v1/listings
```

Параметры: `propertyType`, `offerType`, `region`, `city`, `district`, `minPriceMdl`, `maxPriceMdl`, `minAreaM2`, `maxAreaM2`, `rooms`, `isActive`, `q`, `page`, `size`, `sort`.

Размер страницы ограничен 100. Значение по умолчанию — 50. Сортировка по умолчанию — `firstSeenAtAsc`, то есть сначала старые объявления. Доступные варианты: `firstSeenAtAsc`, `firstSeenAtDesc`, `lastSeenAtAsc`, `lastSeenAtDesc`, `priceMdlAsc`, `priceMdlDesc`, `areaAsc`, `areaDesc`.

Ответ содержит `items`, `page`, `size`, `totalElements`, `totalPages` и фактически применённую сортировку.

## Карточка и история

```text
GET /api/v1/listings/{id}
GET /api/v1/listings/{id}/price-history
GET /api/v1/listings/{id}/attributes?includeRaw=false
```

Карточка возвращает типизированные поля без raw JSON. Атрибуты и удобства возвращаются из `property_listing_attribute` и `property_listing_amenity`; полный сохранённый JSON можно запросить явно через `includeRaw=true`.

История цены сортируется от старой записи к новой и содержит исходную валюту, MDL/EUR-эквиваленты, курс НБМ, период действия и дату наблюдения.

## Facets и dashboard

```text
GET /api/v1/listings/facets
GET /api/v1/listings/dashboard/summary
GET /api/v1/data-quality/summary?issueLimit=0
```

`facets` возвращает количества по типу недвижимости, типу предложения, региону и городу, а также диапазоны цены и площади. `dashboard/summary` возвращает количество всех/активных объявлений, число точек истории цены, распределение по типам и время последнего наблюдения.

Неверные фильтры, сортировка или размер страницы возвращают HTTP 400 с единым объектом:

```json
{"code":"INVALID_REQUEST","message":"..."}
```

Несуществующее объявление возвращает HTTP 404.

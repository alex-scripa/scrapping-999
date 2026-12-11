<script setup lang="ts">
import { computed, defineAsyncComponent, onMounted, ref } from 'vue'
import { ArrowLeft, Building2, ExternalLink, GitMerge, History, MapPin, Ruler, WalletCards } from '@lucide/vue'
import { useRoute } from 'vue-router'
import { api } from '../api/client'
import type { AttributesResponse, LifecycleEvent, ListingDetail, ListingSnapshot, PriceHistoryPoint } from '../api/types'
import ErrorPanel from '../components/ErrorPanel.vue'
import LoadingPanel from '../components/LoadingPanel.vue'
import PriceHistoryChart from '../components/PriceHistoryChart.vue'
import SortableHeader from '../components/SortableHeader.vue'
import type { ListingMapMarker } from '../api/types'
import { formatDate, formatDecimal, formatMdl, formatPercent, formatSourcePrice, offerLabel, propertyLabel } from '../utils/format'
import { useSortableRows } from '../utils/sortableTable'

const ListingsLeafletMap = defineAsyncComponent(() => import('../components/ListingsLeafletMap.vue'))

const route = useRoute()
const listingFilterKeys = [
  'q', 'propertyType', 'offerType', 'region', 'city', 'districts', 'rooms',
  'minPriceMdl', 'maxPriceMdl', 'isActive', 'sort', 'page', 'size',
] as const
const listingsReturnLocation = computed(() => {
  const query: Record<string, string | string[]> = {}
  for (const key of listingFilterKeys) {
    const value = route.query[key]
    if (typeof value === 'string') query[key] = value
    else if (Array.isArray(value)) {
      const strings = value.filter((item): item is string => typeof item === 'string')
      if (strings.length) query[key] = key === 'districts' ? strings : strings[0]
    }
  }
  return { path: '/listings', query }
})
const listing = ref<ListingDetail | null>(null)
const history = ref<PriceHistoryPoint[]>([])
const attributes = ref<AttributesResponse | null>(null)
const snapshots = ref<ListingSnapshot[]>([])
const lifecycle = ref<LifecycleEvent[]>([])
const physicalObject = ref<Record<string, unknown>>({})
const loading = ref(true)
const error = ref('')

const id = computed(() => String(route.params.id))
const asNumber = (value: unknown) => {
  if (value === null || value === undefined || value === '') return null
  const number = Number(value)
  return Number.isFinite(number) ? number : null
}
const pricePerM2Mdl = computed(() => {
  const price = asNumber(listing.value?.current_price_mdl)
  const area = asNumber(listing.value?.total_area_m2)
  return price !== null && area !== null && area > 0 ? price / area : null
})
const location = computed(() => {
  if (!listing.value) return '—'
  return [listing.value.city, listing.value.district, listing.value.street].filter(Boolean).join(', ') || 'Локация не указана'
})
const linkedListings = computed<Array<Record<string, unknown>>>(() => {
  const value = physicalObject.value.listings
  return Array.isArray(value) ? value as Array<Record<string, unknown>> : []
})
const { rows: sortedSnapshots, sortBy: sortSnapshotsBy, directionFor: snapshotSortDirection } = useSortableRows(
  () => snapshots.value,
  {
    capturedAt: (snapshot) => snapshot.capturedAt,
    lastObservedAt: (snapshot) => snapshot.lastObservedAt,
    changes: (snapshot) => snapshot.changeTypes.join(', '),
    currentPriceMdl: (snapshot) => snapshot.currentPriceMdl,
    active: (snapshot) => snapshot.active,
    parserVersion: (snapshot) => snapshot.parserVersion,
  },
  'capturedAt',
  'desc',
)
const objectConfidence = computed(() => asNumber(physicalObject.value.match_score))
const mapMarker = computed<ListingMapMarker | null>(() => {
  const latitude = asNumber(listing.value?.latitude)
  const longitude = asNumber(listing.value?.longitude)
  if (latitude === null || longitude === null || latitude < -90 || latitude > 90 || longitude < -180 || longitude > 180) return null
  return {
    latitude,
    longitude,
    title: listing.value?.title || `Объявление ${listing.value?.source_listing_id || ''}`,
    subtitle: location.value,
    precision: listing.value?.location_precision || 'UNKNOWN',
  }
})

const features = computed(() => {
  const item = listing.value
  if (!item) return []
  const rows: Array<[string, unknown, string?]> = [
    ['Комнаты', item.rooms], ['Спальни', item.bedrooms], ['Санузлы', item.bathrooms],
    ['Общая площадь', item.total_area_m2, 'м²'], ['Жилая площадь', item.living_area_m2, 'м²'],
    ['Площадь кухни', item.kitchen_area_m2, 'м²'], ['Этаж', item.floor], ['Этажей в доме', item.floors_total],
    ['Год постройки', item.construction_year], ['Высота потолков', item.ceiling_height_m, 'м'],
    ['Площадь участка', item.land_area_m2, 'м²'], ['Жилой фонд', item.housing_stock],
    ['Тип здания', item.building_type], ['Застройщик', item.developer], ['Планировка', item.layout_type],
    ['Состояние', item.condition_raw], ['Ремонт', item.renovation_level], ['Готовность', item.construction_stage],
    ['Водопровод', item.water_supply_type], ['Канализация', item.sewerage_type], ['Газ', item.gas_supply],
  ]
  return rows.filter(([, value]) => value !== null && value !== undefined && value !== '')
})

async function load() {
  loading.value = true
  error.value = ''
  try {
    ;[listing.value, history.value, attributes.value, snapshots.value, lifecycle.value, physicalObject.value] = await Promise.all([
      api.listing(id.value),
      api.priceHistory(id.value),
      api.attributes(id.value, true),
      api.listingSnapshots(id.value),
      api.listingLifecycle(id.value),
      api.listingPhysicalObject(id.value),
    ])
  } catch (reason) {
    error.value = reason instanceof Error ? reason.message : 'Неизвестная ошибка'
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <LoadingPanel v-if="loading" text="Загружаем карточку объявления…" />
  <ErrorPanel v-else-if="error" :message="error" @retry="load" />
  <div v-else-if="listing" class="page-stack">
    <div class="detail-toolbar">
      <RouterLink class="button button--secondary" :to="listingsReturnLocation"><ArrowLeft :size="17" /> К каталогу</RouterLink>
      <a class="button button--primary" :href="String(listing.canonical_url)" target="_blank" rel="noreferrer">Открыть на 999.md <ExternalLink :size="17" /></a>
    </div>

    <section class="detail-hero panel">
      <div class="detail-hero__content">
        <div class="detail-tags">
          <span class="type-pill">{{ propertyLabel(String(listing.property_type)) }}</span>
          <span class="offer-pill">{{ offerLabel(String(listing.offer_type)) }}</span>
          <span :class="listing.is_active ? 'active-pill' : 'inactive-pill'">{{ listing.is_active ? 'Активно' : 'Неактивно' }}</span>
        </div>
        <h2>{{ listing.title || `Объявление ${listing.source_listing_id}` }}</h2>
        <p class="detail-location"><MapPin :size="17" /> {{ location }}</p>
        <div class="detail-meta">ID 999.md: {{ listing.source_listing_id }} · впервые замечено {{ formatDate(String(listing.first_seen_at || '')) }}</div>
      </div>
      <div class="detail-price">
        <span>Текущая цена</span>
        <strong>{{ formatMdl(asNumber(listing.current_price_mdl)) }}</strong>
        <small>{{ formatSourcePrice(asNumber(listing.source_price_amount), String(listing.source_currency || '')) }}</small>
      </div>
    </section>

    <section class="detail-metrics">
      <article><Building2 :size="19" /><div><span>Комнаты</span><strong>{{ listing.rooms ?? '—' }}</strong></div></article>
      <article><Ruler :size="19" /><div><span>Площадь</span><strong>{{ asNumber(listing.total_area_m2) === null ? '—' : `${formatDecimal(asNumber(listing.total_area_m2))} м²` }}</strong></div></article>
      <article><WalletCards :size="19" /><div><span>Цена за м²</span><strong>{{ formatMdl(pricePerM2Mdl) }}</strong></div></article>
    </section>

    <section class="panel">
      <div class="panel__header"><div><span class="section-kicker">География</span><h3>Местоположение объявления</h3></div><span>{{ mapMarker ? `Метка в БД: ${mapMarker.precision}` : 'Координаты отсутствуют' }}</span></div>
      <ListingsLeafletMap v-if="mapMarker" :listing="mapMarker" :height="360" />
      <div v-else class="listing-map-empty">У объявления нет координат, полученных из источника. Мы не подставляем приблизительное местоположение автоматически.</div>
      <a v-if="mapMarker" class="panel__footer map-external-link" :href="`https://www.openstreetmap.org/?mlat=${mapMarker.latitude}&mlon=${mapMarker.longitude}#map=17/${mapMarker.latitude}/${mapMarker.longitude}`" target="_blank" rel="noreferrer">Открыть точку в OpenStreetMap ↗ · Метка EXACT указывает на наличие координат в исходных данных и не является независимой оценкой точности.</a>
    </section>

    <section class="panel">
      <div class="panel__header"><div><span class="section-kicker">Динамика</span><h3>История цены</h3></div><span>{{ history.length }} наблюдений</span></div>
      <PriceHistoryChart :points="history" />
    </section>

    <section class="detail-grid">
      <article class="panel">
        <div class="panel__header"><div><span class="section-kicker">Жизненный цикл</span><h3>События объявления</h3></div><span>{{ lifecycle.length }} событий</span></div>
        <div class="lifecycle-list">
          <div v-for="event in lifecycle" :key="event.id">
            <span class="lifecycle-dot"><History :size="13" /></span>
            <div><strong>{{ event.eventType }}</strong><small>{{ formatDate(event.occurredAt) }}</small></div>
            <details v-if="Object.keys(event.details || {}).length"><summary>Детали</summary><pre>{{ JSON.stringify(event.details, null, 2) }}</pre></details>
          </div>
          <p v-if="!lifecycle.length" class="muted">События ещё не зафиксированы</p>
        </div>
      </article>
      <article class="panel">
        <div class="panel__header"><div><span class="section-kicker">Дедупликация</span><h3>Связь с физическим объектом</h3></div><GitMerge :size="20" /></div>
        <div class="physical-object-summary">
          <div><span>Ключ объекта</span><strong>{{ physicalObject.object_key || '—' }}</strong></div>
          <div><span>Объявлений в группе</span><strong>{{ linkedListings.length || '—' }}</strong></div>
          <div><span>Уверенность связи</span><strong>{{ objectConfidence === null ? '—' : formatPercent(objectConfidence * 100) }}</strong></div>
        </div>
        <div v-if="linkedListings.length" class="linked-listings">
          <RouterLink v-for="item in linkedListings" :key="String(item.id)" :to="{ path: `/listings/${item.id}`, query: listingsReturnLocation.query }">
            <span>{{ item.source_listing_id }}</span><strong>{{ item.title || 'Без заголовка' }}</strong><small>{{ item.match_method || 'основное объявление' }}</small>
          </RouterLink>
        </div>
        <p class="panel__footer">Группа является алгоритмическим кандидатом, а не доказанным совпадением.</p>
      </article>
    </section>

    <section class="panel">
      <div class="panel__header"><div><span class="section-kicker">Полные наблюдения</span><h3>Снимки объявления</h3></div><span>{{ snapshots.length }} версий</span></div>
      <div class="table-scroll">
        <table class="data-table snapshot-table">
          <thead><tr>
            <SortableHeader label="Зафиксирован" :direction="snapshotSortDirection('capturedAt')" @sort="sortSnapshotsBy('capturedAt')" />
            <SortableHeader label="Последнее наблюдение" :direction="snapshotSortDirection('lastObservedAt')" @sort="sortSnapshotsBy('lastObservedAt')" />
            <SortableHeader label="Изменения" :direction="snapshotSortDirection('changes')" @sort="sortSnapshotsBy('changes')" />
            <SortableHeader label="Цена MDL" :direction="snapshotSortDirection('currentPriceMdl')" @sort="sortSnapshotsBy('currentPriceMdl')" />
            <SortableHeader label="Статус" :direction="snapshotSortDirection('active')" @sort="sortSnapshotsBy('active')" />
            <SortableHeader label="Парсер" :direction="snapshotSortDirection('parserVersion')" @sort="sortSnapshotsBy('parserVersion')" />
          </tr></thead>
          <tbody>
            <tr v-for="snapshot in sortedSnapshots" :key="snapshot.id">
              <td>{{ formatDate(snapshot.capturedAt) }}</td>
              <td>{{ formatDate(snapshot.lastObservedAt) }}</td>
              <td><span v-for="change in snapshot.changeTypes" :key="change" class="snapshot-change">{{ change }}</span></td>
              <td><strong>{{ formatMdl(snapshot.currentPriceMdl) }}</strong></td>
              <td>{{ snapshot.active ? 'Активно' : 'Неактивно' }}</td>
              <td>{{ snapshot.parserVersion || '—' }}</td>
            </tr>
            <tr v-if="!snapshots.length"><td colspan="6" class="empty-cell">Снимков пока нет</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <section class="detail-grid">
      <article class="panel">
        <div class="panel__header"><div><span class="section-kicker">Характеристики</span><h3>Параметры объекта</h3></div></div>
        <dl class="feature-list">
          <div v-for="([label, value, unit]) in features" :key="label"><dt>{{ label }}</dt><dd>{{ value }}<template v-if="unit"> {{ unit }}</template></dd></div>
        </dl>
      </article>
      <article class="panel">
        <div class="panel__header"><div><span class="section-kicker">Удобства</span><h3>Оснащение</h3></div></div>
        <div class="amenities-list">
          <span v-for="amenity in attributes?.amenities || []" :key="amenity.amenityCode">{{ amenity.rawLabel }}</span>
          <p v-if="!attributes?.amenities.length" class="muted">Удобства не указаны</p>
        </div>
      </article>
    </section>

    <section class="panel">
      <div class="panel__header"><div><span class="section-kicker">Описание</span><h3>Текст объявления</h3></div></div>
      <p class="description-text">{{ listing.description_sanitized || 'Описание не указано' }}</p>
    </section>

    <section class="panel">
      <details class="raw-details">
        <summary>Показать сохранённые raw-данные</summary>
        <div class="raw-grid">
          <div><h4>Атрибуты</h4><pre>{{ JSON.stringify(attributes?.rawAttributes || [], null, 2) }}</pre></div>
          <div><h4>Удобства</h4><pre>{{ JSON.stringify(attributes?.rawAmenities || [], null, 2) }}</pre></div>
        </div>
      </details>
    </section>
  </div>
</template>

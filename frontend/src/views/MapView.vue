<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { api } from '../api/client'
import type { ListingMapOverview, ListingMapCell, MapCellListingsPage, MapPoint, MapPointsPage } from '../api/types'
import ErrorPanel from '../components/ErrorPanel.vue'
import ListingsLeafletMap from '../components/ListingsLeafletMap.vue'
import LoadingPanel from '../components/LoadingPanel.vue'
import SortableHeader from '../components/SortableHeader.vue'
import { formatInteger, formatMdl, formatSourcePrice, offerLabel, propertyLabel } from '../utils/format'
import type { SortDirection } from '../utils/sortableTable'

const filters = reactive({ propertyType: '', offerType: '', activeOnly: false })
const MIN_POINT_ZOOM = 15
const mode = ref<'density' | 'points'>('points')
const data = ref<ListingMapOverview | null>(null)
const loading = ref(true)
const error = ref('')
const selectedCell = ref<(ListingMapCell & { zoom: number }) | null>(null)
const cellPage = ref<MapCellListingsPage | null>(null)
const cellLoading = ref(false)
const cellError = ref('')
const cellSort = ref('activeDesc')
const pointPage = ref<MapPointsPage | null>(null)
const pointLoading = ref(false)
const pointError = ref('')
const focusedPoint = ref<MapPoint | null>(null)
const selectedPoint = ref<MapPoint | null>(null)
const sourceIdSearch = ref('')
const viewport = ref<{ zoom: number; minLatitude: number; maxLatitude: number; minLongitude: number; maxLongitude: number } | null>(null)
const currentZoom = computed(() => viewport.value?.zoom ?? data.value?.zoom ?? 7)
const displayedPoints = computed(() => {
  const items = pointPage.value?.items || []
  const focused = focusedPoint.value
  return focused && !items.some(item => item.id === focused.id) ? [...items, focused] : items
})
let requestVersion = 0
let cellRequestVersion = 0
let pointRequestVersion = 0

const cellSortColumns: Record<string, { asc: string; desc: string }> = {
  title: { asc: 'titleAsc', desc: 'titleDesc' },
  type: { asc: 'typeAsc', desc: 'typeDesc' },
  location: { asc: 'locationAsc', desc: 'locationDesc' },
  area: { asc: 'areaAsc', desc: 'areaDesc' },
  price: { asc: 'priceMdlAsc', desc: 'priceMdlDesc' },
  active: { asc: 'activeAsc', desc: 'activeDesc' },
}

const activeCellSortColumn = () => Object.entries(cellSortColumns)
  .find(([, values]) => cellSort.value === values.asc || cellSort.value === values.desc)?.[0] || ''
const cellSortDirection = () => cellSort.value.endsWith('Desc') ? 'desc' as const : 'asc' as const

async function load(zoom = data.value?.zoom || 7) {
  const version = ++requestVersion
  loading.value = true
  error.value = ''
  try {
    const result = await api.listingMap({
      propertyType: filters.propertyType || undefined,
      offerType: filters.offerType || undefined,
      activeOnly: filters.activeOnly,
      zoom,
    })
    if (version === requestVersion) data.value = result
  } catch (reason) {
    if (version === requestVersion) error.value = reason instanceof Error ? reason.message : 'Ошибка загрузки карты'
  } finally {
    if (version === requestVersion) loading.value = false
  }
}

function onZoom(zoom: number) {
  if (zoom !== viewport.value?.zoom) clearSelectedCell()
  if (zoom !== data.value?.zoom && (mode.value === 'density' || zoom < MIN_POINT_ZOOM)) {
    void load(zoom)
  }
}

function onViewport(value: { zoom: number; minLatitude: number; maxLatitude: number; minLongitude: number; maxLongitude: number }) {
  viewport.value = value
  if (focusedPoint.value && (focusedPoint.value.latitude < value.minLatitude || focusedPoint.value.latitude > value.maxLatitude
      || focusedPoint.value.longitude < value.minLongitude || focusedPoint.value.longitude > value.maxLongitude)) {
    focusedPoint.value = null
    selectedPoint.value = null
  }
  if (mode.value === 'points') {
    if (value.zoom >= MIN_POINT_ZOOM) {
      void loadPoints(value)
    } else if (!focusedPoint.value) {
      pointRequestVersion++
      pointPage.value = null
      pointLoading.value = false
      pointError.value = ''
    }
  }
}

function setMode(nextMode: 'density' | 'points') {
  mode.value = nextMode
  clearSelectedCell()
  selectedPoint.value = null
  focusedPoint.value = null
  pointPage.value = null
  pointRequestVersion++
  pointError.value = ''
  if (nextMode === 'density' && viewport.value && viewport.value.zoom !== data.value?.zoom) {
    void load(viewport.value.zoom)
  }
  if (nextMode === 'points' && viewport.value && viewport.value.zoom >= MIN_POINT_ZOOM) {
    void loadPoints(viewport.value)
  }
}

async function loadPoints(bounds = viewport.value, sourceListingId?: string) {
  if (!bounds) return
  if (!sourceListingId && bounds.zoom < MIN_POINT_ZOOM) {
    pointPage.value = null
    return
  }
  const version = ++pointRequestVersion
  pointLoading.value = true
  pointError.value = ''
  try {
    const result = await api.listingMapPoints({
      propertyType: filters.propertyType || undefined,
      offerType: filters.offerType || undefined,
      activeOnly: filters.activeOnly,
      zoom: sourceListingId ? Math.max(bounds.zoom, 16) : bounds.zoom,
      minLatitude: sourceListingId ? undefined : bounds.minLatitude,
      maxLatitude: sourceListingId ? undefined : bounds.maxLatitude,
      minLongitude: sourceListingId ? undefined : bounds.minLongitude,
      maxLongitude: sourceListingId ? undefined : bounds.maxLongitude,
      sourceListingId,
    })
    if (version === pointRequestVersion) {
      pointPage.value = result
      if (sourceListingId) {
        if (result.items.length) {
          selectedPoint.value = result.items[0]
          focusedPoint.value = result.items[0]
        } else {
          selectedPoint.value = null
          focusedPoint.value = null
          pointError.value = `Для ID ${sourceListingId} не найдена точка с координатами в границах Молдовы.`
        }
      }
    }
  } catch (reason) {
    if (version === pointRequestVersion) pointError.value = reason instanceof Error ? reason.message : 'Не удалось получить точки объявлений'
  } finally {
    if (version === pointRequestVersion) pointLoading.value = false
  }
}

function locateListing() {
  const id = sourceIdSearch.value.trim()
  if (!id) {
    pointError.value = 'Введите ID объявления с 999.md.'
    return
  }
  void loadPoints(viewport.value || {
    zoom: 7, minLatitude: 47, maxLatitude: 47.1, minLongitude: 28.7, maxLongitude: 28.8,
  }, id)
}

function selectPoint(point: MapPoint) {
  selectedPoint.value = point
}

function clearSelectedCell() {
  selectedCell.value = null
  cellPage.value = null
  cellError.value = ''
  cellRequestVersion++
}

async function showCell(cell: ListingMapCell & { zoom: number }, page = 0) {
  selectedCell.value = cell
  const version = ++cellRequestVersion
  cellLoading.value = true
  cellError.value = ''
  try {
    const result = await api.listingMapCell({
      propertyType: filters.propertyType || undefined,
      offerType: filters.offerType || undefined,
      activeOnly: filters.activeOnly,
      zoom: cell.zoom,
      gridX: cell.gridX,
      gridY: cell.gridY,
      page,
      size: 25,
      sort: cellSort.value,
    })
    if (version === cellRequestVersion) cellPage.value = result
  } catch (reason) {
    if (version === cellRequestVersion) cellError.value = reason instanceof Error ? reason.message : 'Не удалось загрузить объявления ячейки'
  } finally {
    if (version === cellRequestVersion) cellLoading.value = false
  }
}

function sortCellColumn(column: string) {
  const values = cellSortColumns[column]
  if (!values) return
  if (activeCellSortColumn() === column) {
    cellSort.value = cellSortDirection() === 'asc' ? values.desc : values.asc
  } else {
    cellSort.value = values.asc
  }
  if (selectedCell.value) void showCell(selectedCell.value, 0)
}

function cellColumnDirection(column: string): SortDirection | null {
  return activeCellSortColumn() === column ? cellSortDirection() : null
}

function changeCellPage(page: number) {
  if (selectedCell.value) void showCell(selectedCell.value, page)
}

watch(() => [filters.propertyType, filters.offerType, filters.activeOnly], () => {
  clearSelectedCell()
  selectedPoint.value = null
  focusedPoint.value = null
  pointPage.value = null
  pointRequestVersion++
  void load(currentZoom.value)
  if (mode.value === 'points' && viewport.value && viewport.value.zoom >= MIN_POINT_ZOOM) void loadPoints(viewport.value)
})
onMounted(() => void load())
</script>

<template>
  <div class="page-stack">
    <section class="panel map-intro">
      <div><span class="section-kicker">География рынка</span><h2>Объявления по Молдове</h2><p>На общем масштабе объявления сгруппированы; с масштаба {{ MIN_POINT_ZOOM }} видны отдельные точки из сохранённых координат. Координаты в записи отражают данные источника и сами по себе не подтверждают точность адреса.</p></div>
    </section>

    <section class="panel filters-panel map-filters">
      <label class="field"><span>Тип недвижимости</span><select v-model="filters.propertyType"><option value="">Квартиры и дома</option><option value="APARTMENT">Квартиры</option><option value="HOUSE">Дома</option></select></label>
      <label class="field"><span>Тип предложения</span><select v-model="filters.offerType"><option value="">Все предложения</option><option value="SALE">Продажа</option><option value="RENT_MONTHLY">Аренда помесячно</option><option value="RENT_DAILY">Аренда посуточно</option><option value="UNKNOWN">Не определено</option></select></label>
      <label class="map-active-toggle"><input v-model="filters.activeOnly" type="checkbox"><span>Только активные</span></label>
    </section>

    <div v-if="data" class="stats-grid map-stats">
      <article class="stat-card stat-card--green"><div class="stat-card__head">Записей в выборке</div><strong>{{ formatInteger(data.totalListings) }}</strong><small>С учётом выбранных фильтров</small></article>
      <article class="stat-card stat-card--blue"><div class="stat-card__head">Показано на карте</div><strong>{{ formatInteger(mode === 'density' || currentZoom < MIN_POINT_ZOOM ? data.mappedListings : (pointPage?.totalElements ?? 0)) }}</strong><small>{{ mode === 'density' || currentZoom < MIN_POINT_ZOOM ? `${formatInteger(data.cells.length)} групп объявлений` : 'Отдельные записи в видимой области' }}</small></article>
      <article class="stat-card stat-card--amber"><div class="stat-card__head">Без координат</div><strong>{{ formatInteger(data.missingCoordinates) }}</strong><small>Нельзя разместить на карте</small></article>
      <article class="stat-card"><div class="stat-card__head">Вне рамки карты</div><strong>{{ formatInteger(data.coordinatesOutsideMoldovaBounds) }}</strong><small>Координаты есть, но вне территории Молдовы</small></article>
    </div>

    <LoadingPanel v-if="loading && !data" text="Собираем географическую сводку…" />
    <ErrorPanel v-else-if="error && !data" :message="error" @retry="load()" />
    <section v-else-if="data" class="panel map-panel">
      <div class="panel__header map-mode-header">
        <div><span class="section-kicker">Карта · масштаб {{ currentZoom }}</span><h3>{{ mode === 'density' ? 'Плотность объявлений' : currentZoom < MIN_POINT_ZOOM && !focusedPoint ? 'Объявления по группам' : 'Отдельные объявления' }}</h3></div>
        <div class="map-mode-switch" role="group" aria-label="Режим отображения карты">
          <button type="button" :aria-pressed="mode === 'density'" :class="{ 'is-active': mode === 'density' }" @click="setMode('density')">Плотность</button>
          <button type="button" :aria-pressed="mode === 'points'" :class="{ 'is-active': mode === 'points' }" @click="setMode('points')">Объявления</button>
        </div>
      </div>
      <div v-if="mode === 'points'" class="map-point-tools">
        <p v-if="currentZoom < MIN_POINT_ZOOM">На общем плане объявления сгруппированы. С масштаба {{ MIN_POINT_ZOOM }} видны отдельные точки; объявление также можно найти по ID 999.md.</p>
        <p v-else>Синие точки показывают координаты из БД. Точки с одинаковыми координатами собраны в один маркер; откройте его, чтобы выбрать объявление.</p>
        <form class="map-point-search" @submit.prevent="locateListing">
          <label for="map-source-id">Проверить ID 999.md</label>
          <input id="map-source-id" v-model="sourceIdSearch" inputmode="numeric" placeholder="например, 105153520">
          <button class="button button--secondary" type="submit" :disabled="pointLoading">Показать на карте</button>
        </form>
      </div>
      <div v-if="error" class="map-error">Не удалось обновить плотность; показан предыдущий срез. {{ error }}</div>
      <div v-if="pointError" class="map-error">{{ pointError }}</div>
      <div v-if="mode === 'points' && pointPage?.truncated" class="map-error">В области {{ formatInteger(pointPage.totalElements) }} объявлений; показана случайная стабильная выборка из {{ formatInteger(pointPage.limit) }} точек. Приблизьте карту, чтобы увидеть меньшую область без усечения.</div>
      <div v-if="mode === 'points' && pointLoading" class="map-point-loading">Загружаем точки видимой области…</div>
      <ListingsLeafletMap
        :cells="mode === 'density' || (mode === 'points' && !focusedPoint && currentZoom < MIN_POINT_ZOOM) ? data.cells : undefined"
        :map-points="mode === 'points' && (focusedPoint || currentZoom >= MIN_POINT_ZOOM) ? displayedPoints : undefined"
        :focused-point="focusedPoint"
        :height="620"
        @zoom="onZoom"
        @viewport="onViewport"
        @cell-select="showCell"
        @point-select="selectPoint"
      />
      <p class="panel__footer">На общем масштабе маркер показывает центр группы, а не адрес объявления. С масштаба {{ MIN_POINT_ZOOM }} режим «Объявления» показывает координаты отдельных записей; точность геокодирования отдельно не проверялась. Для подложки OpenStreetMap получает запрошенные тайлы и может определить видимую область карты.</p>
    </section>

    <section v-if="mode === 'points' && selectedPoint" class="panel map-selected-point">
      <div><span class="section-kicker">Выбранное объявление · ID 999: {{ selectedPoint.sourceListingId }}</span><h3>{{ selectedPoint.title || `Объявление ${selectedPoint.sourceListingId}` }}</h3><p>{{ selectedPoint.addressRaw || [selectedPoint.city, selectedPoint.district, selectedPoint.street, selectedPoint.streetNumber].filter(Boolean).join(', ') || 'Адрес в записи отсутствует' }}</p><small>Координаты в БД: {{ selectedPoint.latitude.toFixed(6) }}, {{ selectedPoint.longitude.toFixed(6) }} · источник: {{ selectedPoint.locationSource || 'не указан' }} · заявленная точность: {{ selectedPoint.locationPrecision || 'не указана' }}</small></div>
      <a class="button button--secondary" :href="selectedPoint.canonicalUrl" target="_blank" rel="noreferrer">Сверить на 999.md</a>
    </section>

    <section v-if="selectedCell" class="panel map-cell-panel">
      <div class="panel__header">
        <div><span class="section-kicker">Выбранная ячейка</span><h3>Объявления на этом участке</h3></div>
        <span>{{ formatInteger(cellPage?.totalElements ?? selectedCell.listingCount) }} записей · центр ячейки {{ selectedCell.latitude.toFixed(4) }}, {{ selectedCell.longitude.toFixed(4) }}</span>
      </div>
      <div v-if="cellError" class="map-error">Не удалось загрузить список: {{ cellError }}</div>
      <div v-else-if="cellLoading" class="map-cell-empty">Загружаем объявления из выбранной ячейки…</div>
      <div v-else-if="cellPage && cellPage.items.length === 0" class="map-cell-empty">В этой ячейке не найдено записей с выбранными фильтрами.</div>
      <div v-else-if="cellPage" class="table-scroll">
        <table class="data-table map-cell-table">
          <thead><tr>
            <SortableHeader label="Объявление" :direction="cellColumnDirection('title')" @sort="sortCellColumn('title')" />
            <SortableHeader label="Тип" :direction="cellColumnDirection('type')" @sort="sortCellColumn('type')" />
            <SortableHeader label="Местоположение" :direction="cellColumnDirection('location')" @sort="sortCellColumn('location')" />
            <SortableHeader label="Площадь / комнаты" :direction="cellColumnDirection('area')" @sort="sortCellColumn('area')" />
            <SortableHeader label="Цена" :direction="cellColumnDirection('price')" @sort="sortCellColumn('price')" />
            <SortableHeader label="Статус" :direction="cellColumnDirection('active')" @sort="sortCellColumn('active')" />
          </tr></thead>
          <tbody>
            <tr v-for="item in cellPage.items" :key="item.id">
              <td><a class="map-cell-title" :href="item.canonicalUrl" target="_blank" rel="noreferrer"><strong>{{ item.title || `Объявление ${item.sourceListingId}` }}</strong><small>ID 999: {{ item.sourceListingId }}</small></a></td>
              <td>{{ propertyLabel(item.propertyType) }}<small>{{ offerLabel(item.offerType) }}</small></td>
              <td>{{ [item.city, item.district].filter(Boolean).join(', ') || 'Не указано' }}</td>
              <td>{{ item.totalAreaM2 ? `${item.totalAreaM2} м²` : '—' }}<small>{{ item.rooms ? `${item.rooms} комн.` : '—' }}</small></td>
              <td>{{ formatSourcePrice(item.sourcePriceAmount, item.sourceCurrency) }}<small>{{ item.currentPriceMdl ? formatMdl(item.currentPriceMdl) : '—' }}</small></td>
              <td><span :class="item.active ? 'map-listing-active' : 'map-listing-inactive'">{{ item.active ? 'Активно' : 'Неактивно' }}</span></td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-if="cellPage && cellPage.totalPages > 1" class="pagination map-cell-pagination">
        <button class="button button--secondary" type="button" :disabled="cellLoading || cellPage.page === 0" @click="changeCellPage(cellPage.page - 1)">Назад</button>
        <span>Страница {{ cellPage.page + 1 }} из {{ cellPage.totalPages }}</span>
        <button class="button button--secondary" type="button" :disabled="cellLoading || cellPage.page + 1 >= cellPage.totalPages" @click="changeCellPage(cellPage.page + 1)">Далее</button>
      </div>
    </section>
  </div>
</template>

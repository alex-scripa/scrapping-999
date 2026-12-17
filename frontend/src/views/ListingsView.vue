<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { ChevronLeft, ChevronRight, ExternalLink, Search, SlidersHorizontal, X } from '@lucide/vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../api/client'
import type { FacetValue, FacetsResponse, SearchPage } from '../api/types'
import ErrorPanel from '../components/ErrorPanel.vue'
import LoadingPanel from '../components/LoadingPanel.vue'
import SortableHeader from '../components/SortableHeader.vue'
import { formatDate, formatDecimal, formatInteger, formatMdl, offerLabel, propertyLabel } from '../utils/format'

const router = useRouter()
const route = useRoute()
const result = ref<SearchPage | null>(null)
const facets = ref<FacetsResponse | null>(null)
const loading = ref(true)
const error = ref('')
const districtOptions = ref<FacetValue[]>([])
const districtOptionsLoading = ref(false)
const districtOptionsError = ref('')
let districtOptionsRequest = 0

const CHISINAU_REGION = 'Кишинёв мун.'
const CHISINAU_CITY = 'Кишинёв'
function normalizeLocation(value: string) {
  return value.trim().replaceAll('ё', 'е').replaceAll('Ё', 'Е').toLocaleLowerCase('ru')
}

const listingSortColumns: Record<string, { asc: string; desc: string }> = {
  title: { asc: 'titleAsc', desc: 'titleDesc' },
  type: { asc: 'propertyTypeAsc', desc: 'propertyTypeDesc' },
  location: { asc: 'locationAsc', desc: 'locationDesc' },
  area: { asc: 'areaAsc', desc: 'areaDesc' },
  price: { asc: 'priceMdlAsc', desc: 'priceMdlDesc' },
  firstSeen: { asc: 'firstSeenAtAsc', desc: 'firstSeenAtDesc' },
}

const activeListingSortColumn = computed(() => Object.entries(listingSortColumns)
  .find(([, values]) => filters.sort === values.asc || filters.sort === values.desc)?.[0] || '')
const listingSortDirection = computed(() => filters.sort.endsWith('Desc') ? 'desc' as const : 'asc' as const)

const filters = reactive({
  q: '',
  propertyType: '',
  offerType: '',
  region: '',
  city: '',
  districts: [] as string[],
  rooms: '',
  minPriceMdl: '',
  maxPriceMdl: '',
  isActive: 'true',
  sort: 'firstSeenAtAsc',
  page: 0,
  size: 25,
})

const validSorts = new Set([
  'firstSeenAtAsc', 'firstSeenAtDesc', 'lastSeenAtDesc',
  'titleAsc', 'titleDesc', 'propertyTypeAsc', 'propertyTypeDesc',
  'locationAsc', 'locationDesc', 'roomsAsc', 'roomsDesc',
  'priceMdlAsc', 'priceMdlDesc', 'areaAsc', 'areaDesc',
])

const canFilterChisinauDistricts = computed(() =>
  normalizeLocation(filters.region) === normalizeLocation(CHISINAU_REGION)
  && normalizeLocation(filters.city) === normalizeLocation(CHISINAU_CITY),
)

watch(
  () => [filters.region, filters.city, filters.isActive, filters.propertyType, filters.offerType],
  async () => {
    const requestId = ++districtOptionsRequest
    if (!canFilterChisinauDistricts.value) {
      districtOptions.value = []
      districtOptionsError.value = ''
      districtOptionsLoading.value = false
      filters.districts = []
      return
    }

    districtOptionsLoading.value = true
    districtOptionsError.value = ''
    try {
      const response = await api.facets({
        region: CHISINAU_REGION,
        city: CHISINAU_CITY,
        propertyType: filters.propertyType || undefined,
        offerType: filters.offerType || undefined,
        isActive: filters.isActive === '' ? undefined : filters.isActive === 'true',
      })
      if (requestId === districtOptionsRequest) {
        const available = response.values.district || []
        const missingSelections = filters.districts
          .filter((district) => !available.some((option) => option.value === district))
          .map((value) => ({ value, count: 0 }))
        districtOptions.value = [...available, ...missingSelections]
      }
    } catch (reason) {
      if (requestId === districtOptionsRequest) {
        districtOptionsError.value = reason instanceof Error ? reason.message : 'Не удалось загрузить районы Кишинёва'
        districtOptions.value = []
      }
    } finally {
      if (requestId === districtOptionsRequest) districtOptionsLoading.value = false
    }
  },
)

function queryString(value: unknown) {
  if (typeof value === 'string') return value
  if (Array.isArray(value)) return typeof value[0] === 'string' ? value[0] : ''
  return ''
}

function queryStrings(value: unknown) {
  if (typeof value === 'string') return [value]
  if (Array.isArray(value)) return value.filter((item): item is string => typeof item === 'string')
  return []
}

function restoreFiltersFromRoute() {
  const query = route.query
  const page = Number(queryString(query.page))
  const size = Number(queryString(query.size))
  const propertyType = queryString(query.propertyType)
  const offerType = queryString(query.offerType)
  const active = queryString(query.isActive)
  const requestedSort = queryString(query.sort)

  Object.assign(filters, {
    q: queryString(query.q),
    propertyType: ['APARTMENT', 'HOUSE'].includes(propertyType) ? propertyType : '',
    offerType: ['SALE', 'RENT_MONTHLY', 'RENT_DAILY'].includes(offerType) ? offerType : '',
    region: queryString(query.region),
    city: queryString(query.city),
    districts: queryStrings(query.districts),
    rooms: queryString(query.rooms),
    minPriceMdl: queryString(query.minPriceMdl),
    maxPriceMdl: queryString(query.maxPriceMdl),
    isActive: active === '' && Object.hasOwn(query, 'isActive') ? '' : active === 'false' ? 'false' : 'true',
    sort: validSorts.has(requestedSort) ? requestedSort : 'firstSeenAtAsc',
    page: Number.isInteger(page) && page >= 0 ? page : 0,
    size: [25, 50, 100].includes(size) ? size : 25,
  })
}

function filtersQuery() {
  const query: Record<string, string | string[]> = {}
  if (filters.q) query.q = filters.q
  if (filters.propertyType) query.propertyType = filters.propertyType
  if (filters.offerType) query.offerType = filters.offerType
  if (filters.region) query.region = filters.region
  if (filters.city) query.city = filters.city
  if (filters.districts.length) query.districts = filters.districts
  if (filters.rooms) query.rooms = filters.rooms
  if (filters.minPriceMdl) query.minPriceMdl = filters.minPriceMdl
  if (filters.maxPriceMdl) query.maxPriceMdl = filters.maxPriceMdl
  if (filters.isActive !== 'true') query.isActive = filters.isActive
  if (filters.sort !== 'firstSeenAtAsc') query.sort = filters.sort
  if (filters.page > 0) query.page = String(filters.page)
  if (filters.size !== 25) query.size = String(filters.size)
  return query
}

function requestParams() {
  return {
    q: filters.q || undefined,
    propertyType: filters.propertyType || undefined,
    offerType: filters.offerType || undefined,
    region: filters.region || undefined,
    city: filters.city || undefined,
    districts: filters.districts.length ? filters.districts : undefined,
    rooms: filters.rooms || undefined,
    minPriceMdl: filters.minPriceMdl || undefined,
    maxPriceMdl: filters.maxPriceMdl || undefined,
    isActive: filters.isActive === '' ? undefined : filters.isActive === 'true',
    sort: filters.sort,
    page: filters.page,
    size: filters.size,
  }
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    result.value = await api.listings(requestParams())
  } catch (reason) {
    error.value = reason instanceof Error ? reason.message : 'Неизвестная ошибка'
  } finally {
    loading.value = false
  }
}

async function applyFilters() {
  filters.page = 0
  await router.replace({ path: '/listings', query: filtersQuery() })
  void load()
}

function changeSortFromMenu() {
  void applyFilters()
}

function sortByColumn(column: string) {
  const values = listingSortColumns[column]
  if (!values) return
  if (activeListingSortColumn.value === column) {
    filters.sort = listingSortDirection.value === 'asc' ? values.desc : values.asc
  } else {
    filters.sort = values.asc
  }
  filters.page = 0
  void applyFilters()
}

function listingColumnDirection(column: string) {
  return activeListingSortColumn.value === column ? listingSortDirection.value : null
}

function clearFilters() {
  Object.assign(filters, {
    q: '', propertyType: '', offerType: '', region: '', city: '', districts: [], rooms: '',
    minPriceMdl: '', maxPriceMdl: '', isActive: 'true', sort: 'firstSeenAtAsc', page: 0, size: 25,
  })
  void applyFilters()
}

async function changePage(page: number) {
  if (!result.value || page < 0 || page >= result.value.totalPages) return
  filters.page = page
  await router.replace({ path: '/listings', query: filtersQuery() })
  void load()
}

onMounted(async () => {
  restoreFiltersFromRoute()
  try {
    facets.value = await api.facets({ isActive: true })
  } catch {
    facets.value = null
  }
  await load()
})
</script>

<template>
  <div class="page-stack">
    <section class="panel filters-panel">
      <div class="filters-panel__title">
        <div><SlidersHorizontal :size="19" /><strong>Фильтры каталога</strong></div>
        <button class="text-button" type="button" @click="clearFilters"><X :size="15" /> Сбросить</button>
      </div>
      <form class="filters-grid" @submit.prevent="applyFilters">
        <label class="field field--wide">
          <span>Поиск</span>
          <div class="input-with-icon"><Search :size="17" /><input v-model="filters.q" placeholder="ID, заголовок или описание" /></div>
        </label>
        <label class="field">
          <span>Недвижимость</span>
          <select v-model="filters.propertyType">
            <option value="">Все типы</option><option value="APARTMENT">Квартиры</option><option value="HOUSE">Дома</option>
          </select>
        </label>
        <label class="field">
          <span>Предложение</span>
          <select v-model="filters.offerType">
            <option value="">Все предложения</option><option value="SALE">Продажа</option>
            <option value="RENT_MONTHLY">Аренда помесячно</option><option value="RENT_DAILY">Аренда посуточно</option>
          </select>
        </label>
        <label class="field">
          <span>Регион / муниципий</span>
          <input v-model="filters.region" list="region-list" placeholder="Любой регион" />
          <datalist id="region-list"><option v-for="item in facets?.values.region || []" :key="item.value" :value="item.value" /></datalist>
        </label>
        <label class="field">
          <span>Город / населённый пункт</span>
          <input v-model="filters.city" list="city-list" placeholder="Любой город" />
          <datalist id="city-list"><option v-for="item in facets?.values.city || []" :key="item.value" :value="item.value" /></datalist>
        </label>
        <fieldset v-if="canFilterChisinauDistricts" class="field field--wide district-filter">
          <legend>Районы и зоны Кишинёва</legend>
          <p class="district-filter__hint">Только для города Кишинёва. Дурлешты и другие населённые пункты муниципия сюда не входят.</p>
          <div v-if="districtOptionsLoading" class="district-filter__status" role="status">Загружаем доступные районы…</div>
          <div v-else-if="districtOptionsError" class="district-filter__status district-filter__status--error" role="alert">{{ districtOptionsError }}</div>
          <div v-else class="district-filter__options">
            <label v-for="item in districtOptions" :key="item.value" class="district-filter__option">
              <input v-model="filters.districts" type="checkbox" :value="item.value" />
              <span>{{ item.value }} <small>{{ formatInteger(item.count) }}</small></span>
            </label>
            <span v-if="!districtOptions.length" class="district-filter__status">Для текущих фильтров районы не найдены.</span>
          </div>
        </fieldset>
        <label class="field"><span>Комнат</span><input v-model="filters.rooms" type="number" min="0" placeholder="Любое" /></label>
        <label class="field"><span>Цена от, MDL</span><input v-model="filters.minPriceMdl" type="number" min="0" placeholder="0" /></label>
        <label class="field"><span>Цена до, MDL</span><input v-model="filters.maxPriceMdl" type="number" min="0" placeholder="Без лимита" /></label>
        <label class="field">
          <span>Активность</span>
          <select v-model="filters.isActive"><option value="true">Активные</option><option value="false">Неактивные</option><option value="">Все</option></select>
        </label>
        <label class="field field--wide">
          <span>Сортировка</span>
          <select v-model="filters.sort" @change="changeSortFromMenu">
            <option value="firstSeenAtAsc">Сначала старые</option><option value="firstSeenAtDesc">Сначала новые</option>
            <option value="lastSeenAtDesc">Недавно обновлённые</option>
            <option value="titleAsc">Название А–Я</option><option value="titleDesc">Название Я–А</option>
            <option value="propertyTypeAsc">Тип недвижимости А–Я</option><option value="propertyTypeDesc">Тип недвижимости Я–А</option>
            <option value="locationAsc">Местоположение А–Я</option><option value="locationDesc">Местоположение Я–А</option>
            <option value="roomsAsc">Комнаты по возрастанию</option><option value="roomsDesc">Комнаты по убыванию</option>
            <option value="priceMdlAsc">Цена по возрастанию</option><option value="priceMdlDesc">Цена по убыванию</option>
            <option value="areaAsc">Площадь по возрастанию</option><option value="areaDesc">Площадь по убыванию</option>
          </select>
        </label>
        <button class="button button--primary filter-submit" type="submit"><Search :size="17" /> Найти</button>
      </form>
    </section>

    <LoadingPanel v-if="loading" text="Ищем объявления…" />
    <ErrorPanel v-else-if="error" :message="error" @retry="load" />
    <section v-else-if="result" class="panel listings-panel">
      <div class="panel__header">
        <div><span class="section-kicker">Результаты</span><h3>{{ formatInteger(result.totalElements) }} объявлений</h3></div>
        <label class="compact-select">На странице <select v-model.number="filters.size" @change="applyFilters"><option :value="25">25</option><option :value="50">50</option><option :value="100">100</option></select></label>
      </div>
      <div class="table-scroll">
        <table class="data-table listings-table">
          <thead><tr>
            <SortableHeader label="Объявление" :direction="listingColumnDirection('title')" @sort="sortByColumn('title')" />
            <SortableHeader label="Тип" :direction="listingColumnDirection('type')" @sort="sortByColumn('type')" />
            <SortableHeader label="Локация" :direction="listingColumnDirection('location')" @sort="sortByColumn('location')" />
            <SortableHeader label="Площадь / параметры" :direction="listingColumnDirection('area')" @sort="sortByColumn('area')" />
            <SortableHeader label="Цена" :direction="listingColumnDirection('price')" @sort="sortByColumn('price')" />
            <SortableHeader label="Первое наблюдение" :direction="listingColumnDirection('firstSeen')" @sort="sortByColumn('firstSeen')" />
            <th />
          </tr></thead>
          <tbody>
            <tr v-for="listing in result.items" :key="listing.id" class="clickable-row" @click="router.push({ path: `/listings/${listing.id}`, query: filtersQuery() })">
              <td><div class="listing-cell"><strong>{{ listing.title || `Объявление ${listing.sourceListingId}` }}</strong><span>999.md · {{ listing.sourceListingId }}</span></div></td>
              <td><span class="type-pill">{{ propertyLabel(listing.propertyType) }}</span><small>{{ offerLabel(listing.offerType) }}</small></td>
              <td>{{ [listing.city, listing.district].filter(Boolean).join(', ') || listing.region || '—' }}</td>
              <td><strong>{{ listing.rooms ?? '—' }} комн.</strong><span>{{ formatDecimal(listing.totalAreaM2) }} м² · {{ listing.floor ?? '—' }}/{{ listing.floorsTotal ?? '—' }} эт.</span></td>
              <td><strong class="price-cell">{{ formatMdl(listing.currentPriceMdl) }}</strong><span>{{ formatDecimal(listing.sourcePriceAmount) }} {{ listing.sourceCurrency }}</span></td>
              <td>{{ formatDate(listing.firstSeenAt) }}</td>
              <td><a class="icon-button" :href="listing.canonicalUrl" target="_blank" rel="noreferrer" aria-label="Открыть на 999.md" @click.stop><ExternalLink :size="16" /></a></td>
            </tr>
            <tr v-if="!result.items.length"><td colspan="7" class="empty-cell">По заданным фильтрам ничего не найдено</td></tr>
          </tbody>
        </table>
      </div>
      <div class="pagination">
        <button class="button button--secondary" type="button" :disabled="result.page === 0" @click="changePage(result.page - 1)"><ChevronLeft :size="17" /> Назад</button>
        <span>Страница <strong>{{ result.page + 1 }}</strong> из {{ Math.max(1, result.totalPages) }}</span>
        <button class="button button--secondary" type="button" :disabled="result.page + 1 >= result.totalPages" @click="changePage(result.page + 1)">Далее <ChevronRight :size="17" /></button>
      </div>
    </section>
  </div>
</template>

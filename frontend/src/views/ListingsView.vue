<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ChevronLeft, ChevronRight, ExternalLink, Search, SlidersHorizontal, X } from '@lucide/vue'
import { useRouter } from 'vue-router'
import { api } from '../api/client'
import type { FacetsResponse, SearchPage } from '../api/types'
import ErrorPanel from '../components/ErrorPanel.vue'
import LoadingPanel from '../components/LoadingPanel.vue'
import { formatDate, formatDecimal, formatInteger, formatMdl, offerLabel, propertyLabel } from '../utils/format'

const router = useRouter()
const result = ref<SearchPage | null>(null)
const facets = ref<FacetsResponse | null>(null)
const loading = ref(true)
const error = ref('')

const filters = reactive({
  q: '',
  propertyType: '',
  offerType: '',
  region: '',
  city: '',
  rooms: '',
  minPriceMdl: '',
  maxPriceMdl: '',
  isActive: 'true',
  sort: 'firstSeenAtAsc',
  page: 0,
  size: 25,
})

function requestParams() {
  return {
    q: filters.q || undefined,
    propertyType: filters.propertyType || undefined,
    offerType: filters.offerType || undefined,
    region: filters.region || undefined,
    city: filters.city || undefined,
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

function applyFilters() {
  filters.page = 0
  void load()
}

function clearFilters() {
  Object.assign(filters, {
    q: '', propertyType: '', offerType: '', region: '', city: '', rooms: '',
    minPriceMdl: '', maxPriceMdl: '', isActive: 'true', sort: 'firstSeenAtAsc', page: 0, size: 25,
  })
  void load()
}

function changePage(page: number) {
  if (!result.value || page < 0 || page >= result.value.totalPages) return
  filters.page = page
  void load()
}

onMounted(async () => {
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
          <span>Регион</span>
          <input v-model="filters.region" list="region-list" placeholder="Любой регион" />
          <datalist id="region-list"><option v-for="item in facets?.values.region || []" :key="item.value" :value="item.value" /></datalist>
        </label>
        <label class="field">
          <span>Город</span>
          <input v-model="filters.city" list="city-list" placeholder="Любой город" />
          <datalist id="city-list"><option v-for="item in facets?.values.city || []" :key="item.value" :value="item.value" /></datalist>
        </label>
        <label class="field"><span>Комнат</span><input v-model="filters.rooms" type="number" min="0" placeholder="Любое" /></label>
        <label class="field"><span>Цена от, MDL</span><input v-model="filters.minPriceMdl" type="number" min="0" placeholder="0" /></label>
        <label class="field"><span>Цена до, MDL</span><input v-model="filters.maxPriceMdl" type="number" min="0" placeholder="Без лимита" /></label>
        <label class="field">
          <span>Активность</span>
          <select v-model="filters.isActive"><option value="true">Активные</option><option value="false">Неактивные</option><option value="">Все</option></select>
        </label>
        <label class="field field--wide">
          <span>Сортировка</span>
          <select v-model="filters.sort">
            <option value="firstSeenAtAsc">Сначала старые</option><option value="firstSeenAtDesc">Сначала новые</option>
            <option value="lastSeenAtDesc">Недавно обновлённые</option><option value="priceMdlAsc">Цена по возрастанию</option>
            <option value="priceMdlDesc">Цена по убыванию</option><option value="areaDesc">Площадь по убыванию</option>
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
          <thead><tr><th>Объявление</th><th>Тип</th><th>Локация</th><th>Параметры</th><th>Цена</th><th>Первое наблюдение</th><th /></tr></thead>
          <tbody>
            <tr v-for="listing in result.items" :key="listing.id" class="clickable-row" @click="router.push(`/listings/${listing.id}`)">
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

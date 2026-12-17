<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ChevronLeft, ChevronRight, ExternalLink, Eye, Search } from '@lucide/vue'
import { api } from '../api/client'
import type { BargainPage } from '../api/types'
import ErrorPanel from '../components/ErrorPanel.vue'
import LoadingPanel from '../components/LoadingPanel.vue'
import SortableHeader from '../components/SortableHeader.vue'
import { formatDate, formatInteger } from '../utils/format'

const SEGMENTS = [
  { key: 'P02_APARTMENT_SALE', label: 'Продажа квартир', unit: '€' },
  { key: 'P02_APARTMENT_RENT_MONTHLY', label: 'Аренда квартир помесячно', unit: '€/мес' },
  { key: 'P02_HOUSE_SALE', label: 'Продажа домов', unit: '€' },
]
const PAGE_SIZE = 25

const route = useRoute()
const router = useRouter()
const segment = ref(SEGMENTS.some((s) => s.key === route.query.segment) ? String(route.query.segment) : SEGMENTS[0].key)
const level = ref<'MUCH_BELOW' | 'BELOW'>(route.query.level === 'BELOW' ? 'BELOW' : 'MUCH_BELOW')
// Default: the deepest discount first.
const sort = ref('diff')
const direction = ref<'asc' | 'desc'>('asc')
const page = ref(0)
const data = ref<BargainPage | null>(null)
const loading = ref(true)
const error = ref('')
const watched = ref(new Set<number>())
const watchError = ref('')

const unit = () => SEGMENTS.find((s) => s.key === segment.value)?.unit || '€'
const money = (value: number | null) => (value === null ? '—' : `${formatInteger(Math.round(value))} ${unit()}`)
const humanize = (value: string | null) => (value ? (value.charAt(0).toUpperCase() + value.slice(1)).replace(/_/g, ' ') : '—')
const CONFIDENCE = { HIGH: 'высокая', MEDIUM: 'средняя', LOW: 'низкая' } as const

async function load() {
  loading.value = true
  error.value = ''
  router.replace({ query: { segment: segment.value, level: level.value } })
  try {
    data.value = await api.bargains({ segment: segment.value, level: level.value, sort: sort.value, direction: direction.value, page: page.value, size: PAGE_SIZE })
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : 'Не удалось загрузить подборку'
  } finally {
    loading.value = false
  }
}

function changeSort(key: string) {
  // A new column starts in its natural direction: discounts and prices ascending, dates newest first.
  direction.value = sort.value === key ? (direction.value === 'asc' ? 'desc' : 'asc') : key === 'firstSeen' ? 'desc' : 'asc'
  sort.value = key
  page.value = 0
  load()
}

function changeFilter() {
  page.value = 0
  load()
}

function dir(key: string) {
  return sort.value === key ? direction.value : null
}

async function watch(listingId: number) {
  watchError.value = ''
  try {
    await api.watch({ listingId })
    watched.value = new Set([...watched.value, listingId])
  } catch (cause) {
    watchError.value = cause instanceof Error ? cause.message : 'Не удалось добавить в отслеживаемые'
  }
}

onMounted(async () => {
  load()
  try {
    watched.value = new Set((await api.watchlist()).map((item) => item.listingId))
  } catch {
    // The list still works without the watch marks.
  }
})
</script>

<template>
  <div class="page-stack">
    <section class="panel eda-intro">
      <div>
        <span class="section-kicker">Модель цены P-02 · все активные объявления</span>
        <h2>Выгодные предложения</h2>
        <p>
          Объявления, цена которых заметно ниже оценки модели. В «заметно ниже» и модель, и сравнение с похожими рядом
          сходятся. Это цены предложения: прежде чем радоваться, проверьте состояние, документы и не ошибся ли продавец в площади.
        </p>
      </div>
    </section>

    <div class="segment-tabs" role="group" aria-label="Сегмент">
      <button v-for="item in SEGMENTS" :key="item.key" type="button" class="segment-tab" :aria-pressed="segment === item.key"
              @click="segment = item.key; changeFilter()">
        <strong>{{ item.label }}</strong>
      </button>
    </div>

    <section class="panel">
      <div class="panel__header">
        <div>
          <span class="section-kicker">Подборка</span>
          <h3>{{ data ? `${formatInteger(data.total)} объявл.` : 'Объявления' }} {{ level === 'MUCH_BELOW' ? 'заметно ниже рынка' : 'ниже рынка' }}</h3>
          <p v-if="data" class="panel__hint">
            Оценено {{ formatInteger(data.coverage.assessed) }} из {{ formatInteger(data.coverage.active) }} активных объявлений сегмента.
            Новые и изменившие цену объявления оцениваются в фоне каждую минуту.
          </p>
        </div>
        <div class="chip-row estimate-filters" role="group" aria-label="Насколько ниже">
          <button type="button" class="chip-toggle" :class="{ active: level === 'MUCH_BELOW' }" :aria-pressed="level === 'MUCH_BELOW'"
                  @click="level = 'MUCH_BELOW'; changeFilter()">Заметно ниже</button>
          <button type="button" class="chip-toggle" :class="{ active: level === 'BELOW' }" :aria-pressed="level === 'BELOW'"
                  @click="level = 'BELOW'; changeFilter()">+ немного ниже</button>
        </div>
      </div>
      <div v-if="watchError" class="notice notice--danger" role="alert">{{ watchError }}</div>
      <LoadingPanel v-if="loading && !data" text="Загружаем подборку…" />
      <ErrorPanel v-else-if="error" :message="error" @retry="load" />
      <div v-else-if="data" class="table-scroll" :aria-busy="loading">
        <table class="data-table">
          <thead><tr>
            <th scope="col">Объявление</th>
            <SortableHeader label="Район" :direction="dir('district')" @sort="changeSort('district')" />
            <SortableHeader label="Площадь" :direction="dir('area')" @sort="changeSort('area')" />
            <SortableHeader label="Цена" :direction="dir('asking')" @sort="changeSort('asking')" />
            <SortableHeader label="Оценка" :direction="dir('estimate')" @sort="changeSort('estimate')" />
            <SortableHeader label="Ниже на" :direction="dir('diff')" @sort="changeSort('diff')" />
            <SortableHeader label="Похожих дешевле" :direction="dir('share')" @sort="changeSort('share')" />
            <SortableHeader label="Появилось" :direction="dir('firstSeen')" @sort="changeSort('firstSeen')" />
            <th scope="col"><span class="sr-only">Действия</span></th>
          </tr></thead>
          <tbody>
            <tr v-for="item in data.items" :key="item.listingId">
              <td>
                <a :href="item.url" target="_blank" rel="noreferrer">{{ item.title }} <ExternalLink :size="11" /></a>
                <small>{{ humanize(item.condition) }} · надёжность {{ CONFIDENCE[item.confidence] }}</small>
              </td>
              <td>{{ item.district || item.city || '—' }}<small v-if="item.district && item.city">{{ item.city }}</small></td>
              <td>{{ item.totalAreaM2 ? `${formatInteger(item.totalAreaM2)} м²` : '—' }}<small v-if="item.rooms">{{ item.rooms }} комн.</small></td>
              <td><strong>{{ money(item.askingEur) }}</strong></td>
              <td>{{ money(item.estimateEur) }}</td>
              <td class="estimate-down">{{ Math.round(item.diffPct) }}%</td>
              <td>{{ item.shareCheaperPct === null ? '—' : `${formatInteger(Math.round(item.shareCheaperPct))}%` }}<small>из {{ item.comparables }}</small></td>
              <td>{{ formatDate(item.firstSeenAt, false) }}</td>
              <td class="model-row-actions">
                <RouterLink class="text-button" :to="{ path: '/estimate', query: { url: item.url } }"><Search :size="13" /> Разбор</RouterLink>
                <button v-if="!watched.has(item.listingId)" class="text-button" type="button" @click="watch(item.listingId)"><Eye :size="13" /> Следить</button>
                <small v-else>отслеживается</small>
              </td>
            </tr>
            <tr v-if="!data.items.length">
              <td colspan="9" class="chart-empty">
                {{ data.coverage.assessed ? 'Сейчас таких объявлений нет' : 'Объявления ещё оцениваются: загляните через несколько минут' }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-if="data && data.total > PAGE_SIZE" class="pagination">
        <button class="button button--secondary" type="button" :disabled="page === 0 || loading" @click="page--; load()"><ChevronLeft :size="17" /> Назад</button>
        <span>Страница <strong>{{ page + 1 }}</strong> из {{ Math.ceil(data.total / PAGE_SIZE) }}</span>
        <button class="button button--secondary" type="button" :disabled="(page + 1) * PAGE_SIZE >= data.total || loading" @click="page++; load()">Далее <ChevronRight :size="17" /></button>
      </div>
      <div class="panel__footer">«Похожих дешевле» — доля похожих объявлений рядом, которые дешевле за м²: чем меньше, тем выгоднее. Пустые значения в сортировке всегда в конце.</div>
    </section>
  </div>
</template>

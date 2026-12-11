<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { Activity, Building2, CircleDollarSign, Database, RefreshCw } from '@lucide/vue'
import { api } from '../api/client'
import type { DashboardSummary, FacetsResponse, ScrapingOverview } from '../api/types'
import DistributionChart from '../components/DistributionChart.vue'
import ErrorPanel from '../components/ErrorPanel.vue'
import LoadingPanel from '../components/LoadingPanel.vue'
import SortableHeader from '../components/SortableHeader.vue'
import StatCard from '../components/StatCard.vue'
import StatusBadge from '../components/StatusBadge.vue'
import { formatDate, formatInteger, offerLabel } from '../utils/format'
import { useSortableRows } from '../utils/sortableTable'

const summary = ref<DashboardSummary | null>(null)
const facets = ref<FacetsResponse | null>(null)
const scraping = ref<ScrapingOverview | null>(null)
const loading = ref(true)
const error = ref('')

const activeShare = computed(() => {
  if (!summary.value?.totalListings) return '0%'
  return `${Math.round((summary.value.activeListings / summary.value.totalListings) * 100)}% активны`
})

const offerEntries = computed(() => Object.entries(summary.value?.offerTypes || {}).sort((a, b) => b[1] - a[1]))
const maxRegionCount = computed(() => Math.max(1, facets.value?.values.region[0]?.count || 0))
const dashboardDiscoveryJobs = computed(() => scraping.value?.recentJobs.filter((job) => job.run_type === 'DISCOVERY').slice(0, 4) || [])
const dashboardDetailJobs = computed(() => scraping.value?.recentJobs.filter((job) => job.run_type === 'DETAIL').slice(0, 4) || [])
const { rows: sortedDashboardDiscovery, sortBy: sortDashboardDiscoveryBy, directionFor: dashboardDiscoverySortDirection } = useSortableRows(
  () => dashboardDiscoveryJobs.value,
  {
    status: (job) => job.status,
    startedAt: (job) => job.started_at || job.created_at,
    cards: (job) => job.items_observed,
    newIds: (job) => job.items_inserted,
    knownIds: (job) => job.items_rediscovered,
  },
  'startedAt',
  'desc',
)
const { rows: sortedDashboardDetail, sortBy: sortDashboardDetailBy, directionFor: dashboardDetailSortDirection } = useSortableRows(
  () => dashboardDetailJobs.value,
  {
    status: (job) => job.status,
    startedAt: (job) => job.started_at || job.created_at,
    attempted: (job) => job.items_attempted,
    saved: (job) => job.completed_count,
    errors: (job) => job.retry_count + job.failed_count,
  },
  'startedAt',
  'desc',
)

async function load() {
  loading.value = true
  error.value = ''
  try {
    ;[summary.value, facets.value, scraping.value] = await Promise.all([
      api.dashboard(),
      api.facets({ isActive: true }),
      api.scrapingOverview(),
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
  <LoadingPanel v-if="loading" text="Собираем обзор платформы…" />
  <ErrorPanel v-else-if="error" :message="error" @retry="load" />
  <div v-else-if="summary && facets && scraping" class="page-stack">
    <section class="hero-strip">
      <div>
        <span class="section-kicker">Состояние данных</span>
        <h2>Рынок недвижимости Молдовы в одной базе</h2>
        <p>Продажи и аренда квартир и домов, история цен и прозрачный контроль сбора.</p>
      </div>
      <button class="button button--secondary" type="button" @click="load">
        <RefreshCw :size="17" /> Обновить
      </button>
    </section>

    <section class="stats-grid">
      <StatCard label="Всего объявлений" :value="formatInteger(summary.totalListings)" :hint="activeShare" :icon="Building2" />
      <StatCard label="Активные" :value="formatInteger(summary.activeListings)" hint="Доступны для анализа" :icon="Activity" tone="blue" />
      <StatCard label="История цен" :value="formatInteger(summary.priceHistoryPoints)" hint="Наблюдений во времени" :icon="CircleDollarSign" tone="amber" />
      <StatCard label="Очередь обработки" :value="formatInteger(scraping.queueActionable)" hint="PENDING + доступные RETRY" :icon="Database" tone="violet" />
    </section>

    <section class="dashboard-grid">
      <article class="panel panel--chart">
        <div class="panel__header">
          <div>
            <span class="section-kicker">Предложения</span>
            <h3>Структура объявлений</h3>
          </div>
        </div>
        <DistributionChart
          :labels="offerEntries.map(([key]) => offerLabel(key))"
          :values="offerEntries.map(([, value]) => value)"
        />
      </article>

      <article class="panel">
        <div class="panel__header">
          <div>
            <span class="section-kicker">Каталог</span>
            <h3>География базы</h3>
          </div>
          <RouterLink class="text-link" to="/listings">Открыть каталог →</RouterLink>
        </div>
        <div class="ranking-list">
          <div v-for="region in facets.values.region.slice(0, 7)" :key="region.value" class="ranking-row">
            <div>
              <strong>{{ region.value === 'UNKNOWN' ? 'Регион не указан' : region.value }}</strong>
              <span>{{ formatInteger(region.count) }} объявлений</span>
            </div>
            <div class="ranking-bar"><span :style="{ width: `${Math.max(4, (region.count / maxRegionCount) * 100)}%` }" /></div>
          </div>
        </div>
      </article>
    </section>

    <section class="panel">
      <div class="panel__header">
        <div>
          <span class="section-kicker">Автоматизация</span>
          <h3>Последние задания сбора</h3>
        </div>
        <RouterLink class="text-link" to="/collection">Управление сбором →</RouterLink>
      </div>
      <h4>Discovery · просмотр каталогов</h4>
      <div class="table-scroll">
        <table class="data-table">
          <thead><tr>
            <SortableHeader label="Статус" :direction="dashboardDiscoverySortDirection('status')" @sort="sortDashboardDiscoveryBy('status')" />
            <SortableHeader label="Начало" :direction="dashboardDiscoverySortDirection('startedAt')" @sort="sortDashboardDiscoveryBy('startedAt')" />
            <SortableHeader label="Карточки просмотрено" :direction="dashboardDiscoverySortDirection('cards')" @sort="sortDashboardDiscoveryBy('cards')" />
            <SortableHeader label="Новых ID" :direction="dashboardDiscoverySortDirection('newIds')" @sort="sortDashboardDiscoveryBy('newIds')" />
            <SortableHeader label="Уже известных ID" :direction="dashboardDiscoverySortDirection('knownIds')" @sort="sortDashboardDiscoveryBy('knownIds')" />
          </tr></thead>
          <tbody>
            <tr v-for="job in sortedDashboardDiscovery" :key="job.id">
              <td><StatusBadge :status="job.status" /></td>
              <td>{{ formatDate(job.started_at || job.created_at) }}</td>
              <td>{{ formatInteger(job.items_observed) }}</td>
              <td>{{ formatInteger(job.items_inserted) }}</td>
              <td>{{ formatInteger(job.items_rediscovered) }}</td>
            </tr>
            <tr v-if="!sortedDashboardDiscovery.length"><td colspan="5" class="empty-cell">Discovery-запусков пока нет</td></tr>
          </tbody>
        </table>
      </div>
      <h4>Detail · обработка страниц объявлений</h4>
      <div class="table-scroll">
        <table class="data-table">
          <thead><tr>
            <SortableHeader label="Статус" :direction="dashboardDetailSortDirection('status')" @sort="sortDashboardDetailBy('status')" />
            <SortableHeader label="Начало" :direction="dashboardDetailSortDirection('startedAt')" @sort="sortDashboardDetailBy('startedAt')" />
            <SortableHeader label="Попытки" :direction="dashboardDetailSortDirection('attempted')" @sort="sortDashboardDetailBy('attempted')" />
            <SortableHeader label="Сохранено" :direction="dashboardDetailSortDirection('saved')" @sort="sortDashboardDetailBy('saved')" />
            <SortableHeader label="Повторы / ошибки" :direction="dashboardDetailSortDirection('errors')" @sort="sortDashboardDetailBy('errors')" />
          </tr></thead>
          <tbody>
            <tr v-for="job in sortedDashboardDetail" :key="job.id">
              <td><StatusBadge :status="job.status" /></td>
              <td>{{ formatDate(job.started_at || job.created_at) }}</td>
              <td>{{ formatInteger(job.items_attempted) }}</td>
              <td>{{ formatInteger(job.completed_count) }}</td>
              <td>{{ formatInteger(job.retry_count + job.failed_count) }}</td>
            </tr>
            <tr v-if="!sortedDashboardDetail.length"><td colspan="5" class="empty-cell">Detail-запусков пока нет</td></tr>
          </tbody>
        </table>
      </div>
      <div class="panel__footer">Последнее наблюдение данных: {{ formatDate(summary.lastSeenAt) }}</div>
    </section>
  </div>
</template>

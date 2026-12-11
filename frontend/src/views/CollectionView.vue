<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { DatabaseZap, Play, RefreshCw, Search, Square } from '@lucide/vue'
import { api } from '../api/client'
import type { CollectionMetrics, DiscoveryObservationPage, ScrapingJob, ScrapingOverview, ScrapingRunRecord } from '../api/types'
import ErrorPanel from '../components/ErrorPanel.vue'
import LoadingPanel from '../components/LoadingPanel.vue'
import SortableHeader from '../components/SortableHeader.vue'
import StatusBadge from '../components/StatusBadge.vue'
import { formatDate, formatInteger } from '../utils/format'
import { useSortableRows } from '../utils/sortableTable'

const overview = ref<ScrapingOverview | null>(null)
const collectionMetrics = ref<CollectionMetrics | null>(null)
const collectionMetricsError = ref('')
let collectionMetricsFetchedAt = 0
const discoveryJobs = ref<ScrapingJob[]>([])
const detailJobs = ref<ScrapingJob[]>([])
const discoveryRuns = ref<import('../api/types').ScrapingRunRecord[]>([])
const selectedDiscoveryRun = ref<ScrapingRunRecord | null>(null)
const discoveryObservations = ref<DiscoveryObservationPage | null>(null)
const observationPageNumber = ref(0)
const observationSort = ref('pageAsc')
const observationsLoading = ref(false)
const observationsError = ref('')
const loading = ref(true)
const error = ref('')
const actionError = ref('')
const message = ref('')
const detailLimit = ref(2000)
const acting = ref(false)
let timer: ReturnType<typeof setInterval> | undefined

const queueEntries = computed(() => Object.entries(overview.value?.queueStatuses || {}).sort((a, b) => b[1] - a[1]))
const pendingScheduleRequests = computed(() => (overview.value?.scheduledWork || []).filter((work) => work.pending_since))
const { rows: sortedDiscoveryJobs, sortBy: sortDiscoveryJobsBy, directionFor: discoveryJobSortDirection } = useSortableRows(
  () => discoveryJobs.value,
  {
    status: (job) => job.status,
    startedAt: (job) => job.started_at || job.created_at,
    pages: (job) => job.pages_processed,
    observed: (job) => job.items_observed,
    newIds: (job) => job.items_inserted,
    knownIds: (job) => job.items_rediscovered,
    duplicateIds: (job) => job.duplicate_id_count,
    coverage: (job) => job.discovery_segment_count
      ? job.discovery_final_segments / job.discovery_segment_count
      : -1,
  },
  'startedAt',
  'desc',
)
const { rows: sortedDetailJobs, sortBy: sortDetailJobsBy, directionFor: detailJobSortDirection } = useSortableRows(
  () => detailJobs.value,
  {
    status: (job) => job.status,
    startedAt: (job) => job.started_at || job.created_at,
    attempted: (job) => job.items_attempted,
    completed: (job) => job.completed_count,
    notFound: (job) => job.not_found_count,
    skipped: (job) => job.skipped_count,
    errors: (job) => job.retry_count + job.failed_count,
  },
  'startedAt',
  'desc',
)
const { rows: sortedDiscoveryRuns, sortBy: sortDiscoveryRunsBy, directionFor: discoveryRunSortDirection } = useSortableRows(
  () => discoveryRuns.value,
  {
    segment: (run) => run.catalog_segment,
    mode: (run) => run.discovery_mode,
    status: (run) => run.status,
    startedAt: (run) => run.started_at,
    pages: (run) => run.pages_processed,
    observed: (run) => run.listing_cards_observed,
    inserted: (run) => run.inserted_count,
    rediscovered: (run) => run.rediscovered_count,
    duplicates: (run) => run.duplicate_id_count,
    finalPage: (run) => run.final_page_reached ? 1 : 0,
  },
  'startedAt',
  'desc',
)
const { rows: sortedDailyMetrics, sortBy: sortDailyMetricsBy, directionFor: dailyMetricSortDirection } = useSortableRows(
  () => collectionMetrics.value?.daily || [],
  {
    date: (row) => row.date,
    cards: (row) => row.catalogCardsObserved,
    newIds: (row) => row.newUniqueListings,
    detail: (row) => row.detailAttempts,
    http404: (row) => row.http404Responses,
    payload: (row) => row.normalizedPayloadChanges,
    price: (row) => row.sellerPriceChanges,
    inactive: (row) => row.confirmedDeactivations,
    quality: (row) => row.qualityFlags.length,
  },
  'date',
  'desc',
)

async function load(silent = false) {
  if (!silent) loading.value = true
  error.value = ''
  try {
    const [summary, discoveryHistory, detailHistory, segmentRuns] = await Promise.all([
      api.scrapingOverview(),
      api.scrapingJobs(50, 'DISCOVERY'),
      api.scrapingJobs(50, 'DETAIL'),
      api.scrapingRuns(100, 'DISCOVERY'),
    ])
    overview.value = summary
    discoveryJobs.value = discoveryHistory
    detailJobs.value = detailHistory
    discoveryRuns.value = segmentRuns
    if (Date.now() - collectionMetricsFetchedAt >= 60_000) {
      collectionMetricsFetchedAt = Date.now()
      try {
        collectionMetrics.value = await api.collectionMetrics(30)
        collectionMetricsError.value = ''
      } catch (reason) {
        collectionMetricsError.value = reason instanceof Error ? reason.message : 'Не удалось обновить метрики качества сбора'
      }
    }
  } catch (reason) {
    error.value = reason instanceof Error ? reason.message : 'Неизвестная ошибка'
  } finally {
    loading.value = false
  }
}

async function startDiscovery() {
  await runAction(async () => {
    const job = await api.startDiscovery()
    message.value = `Поиск объявлений запущен: ${job.runId}`
  })
}

async function startDetail() {
  const limit = Math.max(1, Math.min(2000, Number(detailLimit.value) || 2000))
  detailLimit.value = limit
  await runAction(async () => {
    const job = await api.startDetail(limit)
    message.value = `Обработка ${limit} объявлений запущена: ${job.runId}`
  })
}

async function startAllDetail() {
  await runAction(async () => {
    const job = await api.startAllDetail()
    message.value = `Обработка всех ожидающих объявлений запущена: ${job.runId}`
  })
}

async function showObservations(run: ScrapingRunRecord) {
  selectedDiscoveryRun.value = run
  discoveryObservations.value = null
  observationPageNumber.value = 0
  observationSort.value = 'pageAsc'
  await loadObservations()
}

async function loadObservations() {
  if (!selectedDiscoveryRun.value) return
  observationsLoading.value = true
  observationsError.value = ''
  try {
    discoveryObservations.value = await api.discoveryObservations(
      selectedDiscoveryRun.value.id,
      observationPageNumber.value,
      50,
      observationSort.value,
    )
  } catch (reason) {
    observationsError.value = reason instanceof Error ? reason.message : 'Не удалось загрузить найденные ID'
  } finally {
    observationsLoading.value = false
  }
}

function observationDirection(key: 'page' | 'sourceListingId' | 'title' | 'occurrences' | 'observedAt') {
  if (observationSort.value.startsWith(`${key}Asc`)) return 'asc' as const
  if (observationSort.value.startsWith(`${key}Desc`)) return 'desc' as const
  return null
}

function sortObservations(key: 'page' | 'sourceListingId' | 'title' | 'occurrences' | 'observedAt') {
  const nextDirection = observationDirection(key) === 'asc' ? 'Desc' : 'Asc'
  observationSort.value = `${key}${nextDirection}`
  observationPageNumber.value = 0
  void loadObservations()
}

function changeObservationPage(page: number) {
  if (!discoveryObservations.value || page < 0 || page >= discoveryObservations.value.totalPages) return
  observationPageNumber.value = page
  void loadObservations()
}

async function cancel(job: ScrapingJob) {
  await runAction(async () => {
    await api.cancelJob(job.id)
    message.value = 'Запрошена безопасная остановка задания'
  })
}

async function runAction(action: () => Promise<void>) {
  acting.value = true
  actionError.value = ''
  message.value = ''
  try {
    await action()
    await load(true)
  } catch (reason) {
    actionError.value = reason instanceof Error ? reason.message : 'Не удалось выполнить действие'
  } finally {
    acting.value = false
  }
}

function discoveryCoverage(job: ScrapingJob) {
  if (!job.discovery_segment_count) return 'Нет метрик сегментов'
  return `${formatInteger(job.discovery_final_segments)} / ${formatInteger(job.discovery_segment_count)} каталогов дошли до конца`
}

function discoveryCoverageStatus(job: ScrapingJob) {
  if (job.status === 'RUNNING') return 'В процессе'
  if (job.discovery_partial_segments || job.discovery_failed_segments) return 'Не полностью'
  if (!job.discovery_segment_count) return 'Нет данных'
  return job.discovery_final_segments === job.discovery_segment_count ? 'Полный обход' : 'Не подтверждён'
}

function segmentCompletion(run: import('../api/types').ScrapingRunRecord) {
  if (run.final_page_reached) return 'Конец каталога'
  if (run.status === 'PARTIAL_SUCCESS') return 'Лимит обхода'
  if (run.status === 'FAILED') return 'Ошибка'
  if (run.status === 'CANCELLED') return 'Остановлен'
  if (run.status === 'RUNNING') return 'В процессе'
  return 'Не подтверждён'
}

function queueStatusDescription(status: string) {
  return ({
    PENDING: 'Доступны для Detail: новые записи или объявления, поставленные на обновление.',
    RETRY: 'Нужен повтор; в запуск попадут только записи, разрешённые политикой повтора.',
    PROCESSING: 'Сейчас обрабатываются; не входят в число ожидающих.',
    COMPLETED: 'Детальная страница прочитана, данные сохранены.',
    NOT_FOUND: 'Последний запрос вернул 404. Для известного активного объявления собираются три подтверждения с интервалом не менее 24 часов; затем оно становится неактивным.',
    SKIPPED_UNSUPPORTED_OFFER_TYPE: 'Поддерживаемый тип предложения не найден; запись пропущена без повтора.',
    FAILED: 'Ошибка обработки; исключено из обычной загрузки до отдельного разбора.',
  } as Record<string, string>)[status] || 'Состояние записи очереди.'
}

function qualityFlagLabel(flag: string) {
  return ({
    DISCOVERY_INCOMPLETE: 'Discovery неполный',
    DETAIL_RETRY_OR_FAILURE: 'Есть повторы / ошибки Detail',
    HTTP_404_SPIKE_VS_7_DAY_MEDIAN: 'Всплеск 404 против медианы 7 дней',
  } as Record<string, string>)[flag] || flag
}

function scheduledWorkTitle(taskType: string) {
  return taskType === 'DISCOVERY' ? 'Поиск новых объявлений' : 'Обновление известных объявлений'
}

onMounted(async () => {
  await load()
  timer = setInterval(() => void load(true), 5000)
})
onBeforeUnmount(() => timer && clearInterval(timer))
</script>

<template>
  <LoadingPanel v-if="loading" text="Проверяем очередь и задания…" />
  <ErrorPanel v-else-if="error" :message="error" @retry="load" />
  <div v-else-if="overview" class="page-stack">
    <section class="control-grid">
      <article class="control-card control-card--discovery">
        <div class="control-card__icon"><Search :size="24" /></div>
        <div class="control-card__body">
          <span class="section-kicker">Этап 1</span>
          <h2>Найти объявления</h2>
          <p>Отдельно фиксирует просмотренные карточки, новые ID и уже известные ID по каталогам.</p>
        </div>
        <button class="button button--primary" type="button" :disabled="acting || overview.activeJobs.some((j) => j.run_type === 'DISCOVERY')" @click="startDiscovery">
          <Play :size="17" /> Запустить discovery
        </button>
      </article>

      <article class="control-card control-card--detail">
        <div class="control-card__icon"><DatabaseZap :size="24" /></div>
        <div class="control-card__body">
          <span class="section-kicker">Этап 2</span>
          <h2>Загрузить данные объявлений</h2>
          <p>Читает карточки из очереди, нормализует признаки и сохраняет цены, raw-данные и историю.</p>
        </div>
        <div class="batch-control">
          <button class="button button--secondary" type="button" :disabled="acting || overview.activeJobs.some((j) => j.run_type === 'DETAIL') || overview.queueActionable === 0" @click="startAllDetail">
            <Play :size="17" /> Загрузить все доступные ({{ formatInteger(overview.queueActionable) }})
          </button>
          <label>Лимит объявлений за запуск <input v-model.number="detailLimit" type="number" min="1" max="2000" /></label>
          <button class="button button--primary" type="button" :disabled="acting || overview.activeJobs.some((j) => j.run_type === 'DETAIL') || overview.queueActionable === 0" @click="startDetail">
            <Play :size="17" /> Запустить загрузку
          </button>
        </div>
      </article>
    </section>

    <div v-if="message" class="notice notice--success">{{ message }}</div>
    <div v-if="actionError" class="notice notice--danger">{{ actionError }}</div>

    <section class="panel">
      <div class="panel__header">
        <div><span class="section-kicker">Реестр объявлений</span><h3>{{ formatInteger(overview.queueTotal) }} уникальных ID всего</h3><p class="panel__hint">Включает все статусы и накопленные объявления. Сейчас доступны для Detail: {{ formatInteger(overview.queueActionable) }}. Кнопка «Загрузить все доступные» запускает именно их, а не все ID реестра.</p></div>
        <button class="button button--secondary" type="button" @click="load(false)"><RefreshCw :size="16" /> Обновить</button>
      </div>
      <div class="queue-grid">
        <article v-for="([status, count]) in queueEntries" :key="status">
          <StatusBadge :status="status" />
          <strong>{{ formatInteger(count) }}</strong>
          <span>{{ queueStatusDescription(status) }}</span>
        </article>
      </div>
    </section>

    <section v-if="collectionMetrics || collectionMetricsError" class="panel">
      <div class="panel__header">
        <div>
          <span class="section-kicker">Качество сбора · {{ collectionMetrics?.days || 30 }} дней</span>
          <h3>Новые ID, обновления и доступность объявлений</h3>
          <p class="panel__hint">Метрики сгруппированы по местной дате запуска задания ({{ collectionMetrics?.timezone || 'Europe/Chisinau' }}). Карточки и новые уникальные ID разделены. Изменения цены считаются по исходной цене и валюте продавца, а не по пересчёту курса BNM. «Изменился контент» может включать эффект новой версии парсера.</p>
        </div>
      </div>
      <div v-if="collectionMetricsError" class="notice notice--danger">Не удалось обновить метрики качества сбора: {{ collectionMetricsError }}</div>
      <template v-if="collectionMetrics">
      <div class="queue-grid">
        <article><strong>Ожидают 404-подтверждения</strong><b>{{ formatInteger(collectionMetrics.suspected404AwaitingConfirmation) }}</b><span>Снятие произойдёт только после 3 ответов 404 с интервалом ≥24 ч.</span></article>
        <article><strong>Активны</strong><b>{{ formatInteger(collectionMetrics.availabilityStatusCounts.ACTIVE || 0) }}</b><span>Видимость подтверждена последним успешным Detail.</span></article>
        <article><strong>Подтверждённо неактивны</strong><b>{{ formatInteger(collectionMetrics.availabilityStatusCounts.INACTIVE_CONFIRMED || 0) }}</b><span>Три разнесённых во времени ответа 404.</span></article>
        <article><strong>Старые неактивные записи</strong><b>{{ formatInteger(collectionMetrics.availabilityStatusCounts.INACTIVE_LEGACY_UNCONFIRMED || 0) }}</b><span>Ранее были сняты по старому правилу одного 404; подтверждение не предполагается задним числом.</span></article>
      </div>
      <div class="table-scroll">
        <table class="data-table">
          <thead><tr>
            <SortableHeader label="Дата" :direction="dailyMetricSortDirection('date')" @sort="sortDailyMetricsBy('date')" />
            <SortableHeader label="Карточек просмотрено" :direction="dailyMetricSortDirection('cards')" @sort="sortDailyMetricsBy('cards')" />
            <SortableHeader label="Новых уникальных ID" :direction="dailyMetricSortDirection('newIds')" @sort="sortDailyMetricsBy('newIds')" />
            <SortableHeader label="Detail-запросов" :direction="dailyMetricSortDirection('detail')" @sort="sortDailyMetricsBy('detail')" />
            <SortableHeader label="404 / доля" :direction="dailyMetricSortDirection('http404')" @sort="sortDailyMetricsBy('http404')" />
            <SortableHeader label="Контент изменился" :direction="dailyMetricSortDirection('payload')" @sort="sortDailyMetricsBy('payload')" />
            <SortableHeader label="Изменилась цена продавца" :direction="dailyMetricSortDirection('price')" @sort="sortDailyMetricsBy('price')" />
            <SortableHeader label="Подтверждённо снято" :direction="dailyMetricSortDirection('inactive')" @sort="sortDailyMetricsBy('inactive')" />
            <SortableHeader label="Контроль" :direction="dailyMetricSortDirection('quality')" @sort="sortDailyMetricsBy('quality')" />
          </tr></thead>
          <tbody>
            <tr v-for="row in sortedDailyMetrics" :key="row.date">
              <td>{{ row.date }}</td>
              <td>{{ formatInteger(row.catalogCardsObserved) }}</td>
              <td><strong>{{ formatInteger(row.newUniqueListings) }}</strong><small>из {{ formatInteger(row.rediscoveredListings) }} уже известных</small></td>
              <td>{{ formatInteger(row.detailAttempts) }}<small>{{ formatInteger(row.parsedListings) }} сохранено · {{ formatInteger(row.skippedListings) }} пропущено</small></td>
              <td>{{ formatInteger(row.http404Responses) }}<small>{{ row.http404RatePercent.toFixed(2) }}%</small></td>
              <td>{{ formatInteger(row.normalizedPayloadChanges) }}</td>
              <td>{{ formatInteger(row.sellerPriceChanges) }}</td>
              <td>{{ formatInteger(row.confirmedDeactivations) }}</td>
              <td><span v-if="row.qualityFlags.length" class="result-error">{{ row.qualityFlags.map(qualityFlagLabel).join(' · ') }}</span><span v-else class="result-summary">OK</span></td>
            </tr>
            <tr v-if="!sortedDailyMetrics.length"><td colspan="9" class="empty-cell">За этот период заданий ещё не было</td></tr>
          </tbody>
        </table>
      </div>
      </template>
    </section>

    <section v-if="overview.activeJobs.length" class="panel active-jobs">
      <div class="panel__header"><div><span class="section-kicker">Сейчас</span><h3>Активные задания</h3></div></div>
      <article v-for="job in overview.activeJobs" :key="job.id" class="active-job">
        <div class="active-job__head">
          <div><StatusBadge :status="job.status" /><strong>{{ job.run_type === 'DISCOVERY' ? 'Поиск страниц' : 'Загрузка объявлений' }}</strong></div>
          <button class="button button--danger" type="button" :disabled="acting" @click="cancel(job)"><Square :size="15" /> Остановить</button>
        </div>
        <div class="progress progress--indeterminate"><span /></div>
        <div class="active-job__metrics">
          <template v-if="job.run_type === 'DISCOVERY'">
            <span>Карточек просмотрено <strong>{{ formatInteger(job.items_observed) }}</strong></span>
            <span>Новых ID <strong>{{ formatInteger(job.items_inserted) }}</strong></span>
            <span>Уже известных ID <strong>{{ formatInteger(job.items_rediscovered) }}</strong></span>
            <span>Страниц пройдено <strong>{{ formatInteger(job.pages_processed) }}</strong></span>
          </template>
          <template v-else>
            <span>Попыток <strong>{{ formatInteger(job.items_attempted) }}</strong></span>
            <span>Сохранено <strong>{{ formatInteger(job.completed_count) }}</strong></span>
            <span>Не найдено <strong>{{ formatInteger(job.not_found_count) }}</strong></span>
            <span>Пропущено <strong>{{ formatInteger(job.skipped_count) }}</strong></span>
            <span>Повторы / ошибки <strong>{{ formatInteger(job.retry_count) }} / {{ formatInteger(job.failed_count) }}</strong></span>
          </template>
          <span v-if="job.current_segment">Сегмент <strong>{{ job.current_segment }}</strong></span>
          <span v-if="job.current_page">Страница <strong>{{ job.current_page }}</strong></span>
          <span>Heartbeat <strong>{{ formatDate(job.last_heartbeat_at) }}</strong></span>
        </div>
      </article>
    </section>

    <section v-if="pendingScheduleRequests.length" class="panel">
      <div class="panel__header">
        <div><span class="section-kicker">Расписание</span><h3>Плановые задания ожидают worker</h3><p class="panel__hint">Тики, пришедшие во время другого задания, не теряются: однотипные запуски объединяются и стартуют после освобождения worker.</p></div>
      </div>
      <div class="queue-grid">
        <article v-for="work in pendingScheduleRequests" :key="work.task_type">
          <strong>{{ scheduledWorkTitle(work.task_type) }}</strong>
          <span>Ожидает с {{ formatDate(work.pending_since) }}</span>
          <span>Объединено тиков расписания: {{ formatInteger(work.pending_tick_count) }}</span>
        </article>
      </div>
    </section>

    <section class="panel">
      <div class="panel__header"><div><span class="section-kicker">Discovery</span><h3>История обхода каталогов</h3><p class="panel__hint">«Карточки» — все увиденные карточки; «Новые ID» — новые записи очереди; «Уже известные» — существовавшие ID. Ноль новых не означает пустой обход.</p></div></div>
      <div class="table-scroll">
        <table class="data-table">
          <thead><tr>
            <SortableHeader label="Статус" :direction="discoveryJobSortDirection('status')" @sort="sortDiscoveryJobsBy('status')" />
            <SortableHeader label="Запуск" :direction="discoveryJobSortDirection('startedAt')" @sort="sortDiscoveryJobsBy('startedAt')" />
            <SortableHeader label="Страниц" :direction="discoveryJobSortDirection('pages')" @sort="sortDiscoveryJobsBy('pages')" />
            <SortableHeader label="Карточек просмотрено" :direction="discoveryJobSortDirection('observed')" @sort="sortDiscoveryJobsBy('observed')" />
            <SortableHeader label="Новых ID в очереди" :direction="discoveryJobSortDirection('newIds')" @sort="sortDiscoveryJobsBy('newIds')" />
            <SortableHeader label="Уже известные ID" :direction="discoveryJobSortDirection('knownIds')" @sort="sortDiscoveryJobsBy('knownIds')" />
            <SortableHeader label="Повторы ID" :direction="discoveryJobSortDirection('duplicateIds')" @sort="sortDiscoveryJobsBy('duplicateIds')" />
            <SortableHeader label="Охват каталогов" :direction="discoveryJobSortDirection('coverage')" @sort="sortDiscoveryJobsBy('coverage')" />
          </tr></thead>
          <tbody>
            <tr v-for="job in sortedDiscoveryJobs" :key="job.id">
              <td><StatusBadge :status="job.status" /></td>
              <td>{{ formatDate(job.started_at || job.created_at) }}</td>
              <td>{{ formatInteger(job.pages_processed) }}</td>
              <td>{{ formatInteger(job.items_observed) }}</td>
              <td><span class="result-summary">{{ formatInteger(job.items_inserted) }}</span></td>
              <td>{{ formatInteger(job.items_rediscovered) }}</td>
              <td>{{ formatInteger(job.duplicate_id_count) }}</td>
              <td><strong>{{ discoveryCoverageStatus(job) }}</strong><small>{{ discoveryCoverage(job) }}</small></td>
            </tr>
            <tr v-if="!sortedDiscoveryJobs.length"><td colspan="8" class="empty-cell">Discovery-запусков пока нет</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <section class="panel">
      <div class="panel__header"><div><span class="section-kicker">Discovery · сегменты</span><h3>Подробности по каждому каталогу</h3><p class="panel__hint">Новые проходы чередуют быстрый хвостовой обход с полным контрольным сканированием раз в сутки. Метрики сегментов и режим обхода хранятся отдельно; список найденных ID доступен 30 дней.</p></div></div>
      <div class="table-scroll">
        <table class="data-table">
          <thead><tr>
            <SortableHeader label="Каталог" :direction="discoveryRunSortDirection('segment')" @sort="sortDiscoveryRunsBy('segment')" />
            <SortableHeader label="Режим" :direction="discoveryRunSortDirection('mode')" @sort="sortDiscoveryRunsBy('mode')" />
            <SortableHeader label="Статус" :direction="discoveryRunSortDirection('status')" @sort="sortDiscoveryRunsBy('status')" />
            <SortableHeader label="Запуск" :direction="discoveryRunSortDirection('startedAt')" @sort="sortDiscoveryRunsBy('startedAt')" />
            <SortableHeader label="Страниц" :direction="discoveryRunSortDirection('pages')" @sort="sortDiscoveryRunsBy('pages')" />
            <SortableHeader label="Карточек" :direction="discoveryRunSortDirection('observed')" @sort="sortDiscoveryRunsBy('observed')" />
            <SortableHeader label="Новых ID" :direction="discoveryRunSortDirection('inserted')" @sort="sortDiscoveryRunsBy('inserted')" />
            <SortableHeader label="Уже известных" :direction="discoveryRunSortDirection('rediscovered')" @sort="sortDiscoveryRunsBy('rediscovered')" />
            <SortableHeader label="Повторов" :direction="discoveryRunSortDirection('duplicates')" @sort="sortDiscoveryRunsBy('duplicates')" />
            <SortableHeader label="Конец каталога" :direction="discoveryRunSortDirection('finalPage')" @sort="sortDiscoveryRunsBy('finalPage')" />
            <th>Список найденных ID</th>
          </tr></thead>
          <tbody>
            <tr v-for="run in sortedDiscoveryRuns" :key="run.id">
              <td><strong>{{ run.catalog_segment }}</strong><small class="mono-id">job {{ run.job_id?.slice(0, 8) || '—' }}</small></td>
              <td>{{ run.discovery_mode === 'INCREMENTAL' ? 'Хвост + перекрытие' : run.discovery_mode === 'FULL' ? 'Полный контрольный' : 'Исторический' }}</td>
              <td><StatusBadge :status="run.status" /></td>
              <td>{{ formatDate(run.started_at) }}</td>
              <td>{{ formatInteger(run.pages_processed) }}</td>
              <td>{{ formatInteger(run.listing_cards_observed) }}</td>
              <td>{{ formatInteger(run.inserted_count) }}</td>
              <td>{{ formatInteger(run.rediscovered_count) }}</td>
              <td>{{ formatInteger(run.duplicate_id_count) }}</td>
              <td>{{ segmentCompletion(run) }}</td>
              <td><button class="text-link" type="button" @click="showObservations(run)">Показать ID →</button></td>
            </tr>
            <tr v-if="!sortedDiscoveryRuns.length"><td colspan="11" class="empty-cell">Детальных проходов каталогов пока нет</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <section v-if="selectedDiscoveryRun" class="panel">
      <div class="panel__header">
        <div>
          <span class="section-kicker">Discovery · найденные объявления</span>
          <h3>{{ selectedDiscoveryRun.catalog_segment }} · {{ formatDate(selectedDiscoveryRun.started_at) }}</h3>
          <p class="panel__hint">
            <template v-if="discoveryObservations?.totalElements">Уникальных ID в этом проходе: {{ formatInteger(discoveryObservations.totalElements) }}. Детальные наблюдения хранятся 30 дней; сводная статистика запусков сохраняется дольше.</template>
            <template v-else-if="discoveryObservations">Для этого прохода нет сохранённых детальных наблюдений. Возможно, он состоялся до включения журнала или каталог был пуст.</template>
            <template v-else>Исторические проходы, выполненные до включения журнала наблюдений, не содержат списка ID.</template>
          </p>
        </div>
        <button class="button button--secondary" type="button" @click="selectedDiscoveryRun = null; discoveryObservations = null">Закрыть</button>
      </div>
      <div v-if="observationsError" class="notice notice--danger">{{ observationsError }}</div>
      <div v-else-if="observationsLoading && !discoveryObservations" class="panel__hint">Загружаем список объявлений…</div>
      <template v-else-if="discoveryObservations">
        <div class="table-scroll">
          <table class="data-table">
            <thead><tr>
              <SortableHeader label="Первая страница" :direction="observationDirection('page')" @sort="sortObservations('page')" />
              <SortableHeader label="ID 999" :direction="observationDirection('sourceListingId')" @sort="sortObservations('sourceListingId')" />
              <SortableHeader label="Заголовок карточки" :direction="observationDirection('title')" @sort="sortObservations('title')" />
              <SortableHeader label="Встречено раз" :direction="observationDirection('occurrences')" @sort="sortObservations('occurrences')" />
              <SortableHeader label="Первое наблюдение" :direction="observationDirection('observedAt')" @sort="sortObservations('observedAt')" />
            </tr></thead>
            <tbody>
              <tr v-for="item in discoveryObservations.items" :key="item.source_listing_id">
                <td>{{ item.first_page_number }}<small v-if="item.last_page_number !== item.first_page_number">последняя: {{ item.last_page_number }}</small></td>
                <td><a :href="item.canonical_url" target="_blank" rel="noreferrer">{{ item.source_listing_id }}</a></td>
                <td>{{ item.preview_title || '—' }}</td>
                <td>{{ formatInteger(item.occurrence_count) }}</td>
                <td>{{ formatDate(item.first_observed_at) }}</td>
              </tr>
              <tr v-if="!discoveryObservations.items.length"><td colspan="5" class="empty-cell">Для этого прохода нет сохранённых наблюдений. Это старый запуск либо пустой каталог.</td></tr>
            </tbody>
          </table>
        </div>
        <div class="panel__footer observation-pagination">
          <span>Страница {{ discoveryObservations.totalPages ? discoveryObservations.page + 1 : 0 }} из {{ discoveryObservations.totalPages }} · по 50 ID на странице</span>
          <div class="table-pagination">
            <button class="button button--secondary" type="button" :disabled="discoveryObservations.page === 0 || observationsLoading" @click="changeObservationPage(discoveryObservations.page - 1)">Назад</button>
            <button class="button button--secondary" type="button" :disabled="discoveryObservations.page + 1 >= discoveryObservations.totalPages || observationsLoading" @click="changeObservationPage(discoveryObservations.page + 1)">Далее</button>
          </div>
        </div>
      </template>
    </section>

    <section class="panel">
      <div class="panel__header"><div><span class="section-kicker">Detail</span><h3>История обработки страниц объявлений</h3><p class="panel__hint">Detail отдельно открывает URL объявления и сохраняет нормализованные поля, цены и историю.</p></div></div>
      <div class="table-scroll">
        <table class="data-table">
          <thead><tr>
            <SortableHeader label="Статус" :direction="detailJobSortDirection('status')" @sort="sortDetailJobsBy('status')" />
            <SortableHeader label="Запуск" :direction="detailJobSortDirection('startedAt')" @sort="sortDetailJobsBy('startedAt')" />
            <SortableHeader label="Страниц объявлений" :direction="detailJobSortDirection('attempted')" @sort="sortDetailJobsBy('attempted')" />
            <SortableHeader label="Сохранено" :direction="detailJobSortDirection('completed')" @sort="sortDetailJobsBy('completed')" />
            <SortableHeader label="Не найдено" :direction="detailJobSortDirection('notFound')" @sort="sortDetailJobsBy('notFound')" />
            <SortableHeader label="Пропущено" :direction="detailJobSortDirection('skipped')" @sort="sortDetailJobsBy('skipped')" />
            <SortableHeader label="Повторы / ошибки" :direction="detailJobSortDirection('errors')" @sort="sortDetailJobsBy('errors')" />
          </tr></thead>
          <tbody>
            <tr v-for="job in sortedDetailJobs" :key="job.id">
              <td><StatusBadge :status="job.status" /><small class="mono-id">{{ job.id.slice(0, 8) }}</small></td>
              <td>{{ formatDate(job.started_at || job.created_at) }}</td>
              <td>{{ formatInteger(job.items_attempted) }}</td>
              <td>{{ formatInteger(job.completed_count) }}</td>
              <td>{{ formatInteger(job.not_found_count) }}</td>
              <td>{{ formatInteger(job.skipped_count) }}</td>
              <td><span v-if="job.retry_count" class="result-error">↻ {{ formatInteger(job.retry_count) }}</span><span v-if="job.failed_count" class="result-error"> ⚠ {{ formatInteger(job.failed_count) }}</span><span v-if="!job.retry_count && !job.failed_count">—</span></td>
            </tr>
            <tr v-if="!sortedDetailJobs.length"><td colspan="7" class="empty-cell">Detail-запусков пока нет</td></tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>

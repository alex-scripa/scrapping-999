<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Line } from 'vue-chartjs'
import { CategoryScale, Chart as ChartJS, Legend, LinearScale, LineElement, PointElement, Tooltip } from 'chart.js'
import { Activity, BrainCircuit, Database, Gauge, Play, RefreshCw, ShieldCheck } from '@lucide/vue'
import { api } from '../api/client'
import type { ModelOverview, ModelRun, ModelSegmentInfo } from '../api/types'
import ErrorPanel from '../components/ErrorPanel.vue'
import LoadingPanel from '../components/LoadingPanel.vue'
import LocationBarChart from '../components/LocationBarChart.vue'
import SortableHeader from '../components/SortableHeader.vue'
import StatCard from '../components/StatCard.vue'
import StatusBadge from '../components/StatusBadge.vue'
import { formatDate, formatDecimal, formatInteger, formatPercent, statusLabel } from '../utils/format'
import { useSortableRows } from '../utils/sortableTable'

ChartJS.register(CategoryScale, LinearScale, LineElement, PointElement, Tooltip, Legend)

const route = useRoute()
const router = useRouter()
const segmentKey = ref(typeof route.query.model === 'string' ? route.query.model : 'P02_APARTMENT_SALE')
const data = ref<ModelOverview | null>(null)
// Kept apart from data so the segment switch stays on screen while the next segment loads.
const segments = ref<ModelSegmentInfo[]>([])
const loading = ref(true)
const error = ref('')
const actionError = ref('')
const busy = ref(false)
const saved = ref(false)
const form = reactive({ autoRetrain: false, newListingsThreshold: 3000, maxMaeRegressionPct: 3, minIntervalCoveragePct: 85 })
const logRun = ref<ModelRun | null>(null)
let timer: ReturnType<typeof setTimeout> | undefined
let active = true

const euro = (value: number | null | undefined) => (value === null || value === undefined ? '—' : `${formatInteger(Math.round(value))} €`)
const kindLabel = (kind: ModelRun['kind']) => ({ TRAIN: 'Обучение', EVALUATE: 'Проверка', IMPORT: 'Импорт' })[kind]
const triggerLabel = (trigger: ModelRun['trigger']) => ({ MANUAL: 'Вручную', THRESHOLD: 'По порогу', BOOTSTRAP: 'Стартовая' })[trigger]
const decisionLabel = (run: ModelRun) => {
  if (run.promoted) return 'Активная'
  return ({ PROMOTED: 'Была активной', KEPT_CHAMPION: 'Не лучше активной', MANUAL_PROMOTION: 'Была активной', NOT_APPLICABLE: '—' } as const)[run.decision || 'NOT_APPLICABLE']
}
const BAND_LABELS: Record<string, string> = {
  below_60k: 'до 60 тыс. €', '60k_120k': '60–120 тыс. €', '120k_180k': '120–180 тыс. €', at_least_180k: 'от 180 тыс. €', '180k_plus': 'от 180 тыс. €',
}
const BAND_ORDER = ['below_60k', '60k_120k', '120k_180k', 'at_least_180k', '180k_plus']
const money = (value: number) => (value >= 1000 && value % 1000 === 0 ? `${formatInteger(value / 1000)} тыс.` : formatInteger(value))
// Other segments name bands by their bounds: "0_400", "400_700", "1000_inf".
function bandLabel(key: string) {
  const match = /^(\d+)_(\d+|inf)$/.exec(key)
  if (!match) return BAND_LABELS[key] || key
  const [, low, high] = match
  if (low === '0') return `до ${money(Number(high))} €`
  if (high === 'inf') return `от ${money(Number(low))} €`
  return `${money(Number(low))}–${money(Number(high))} €`
}
function bandOrder(key: string) {
  const known = BAND_ORDER.indexOf(key)
  return known >= 0 ? known : Number(key.split('_')[0])
}
const FEATURE_LABELS: Record<string, string> = {
  nb_price_estimate: 'Цена по соседям', nb_median_eur_m2: 'Соседи, €/м²', nb_median_dist_km: 'Расстояние до соседей', nb_count: 'Число соседей',
  total_area_m2: 'Площадь', rooms: 'Комнаты', floor: 'Этаж', floors_total: 'Этажность', district: 'Район', city: 'Населённый пункт',
  region: 'Регион', condition_normalized: 'Состояние', housing_stock: 'Новострой / вторичка', building_type: 'Тип дома',
  renovation_level: 'Ремонт', living_area_m2: 'Жилая площадь', kitchen_area_m2: 'Кухня', layout_type: 'Планировка',
  seller_category: 'Продавец', heating_type: 'Отопление', bathrooms: 'Санузлы', balcony_count: 'Балконы',
  ceiling_height_m: 'Высота потолков', move_in_ready: 'Готово к заселению', latitude: 'Широта', longitude: 'Долгота',
  age_days: 'Дата появления', lat: 'Широта', lon: 'Долгота',
}

const champion = computed(() => data.value?.champion || null)
const test = computed(() => champion.value?.metrics?.summary?.test)
const interval = computed(() => champion.value?.metrics?.summary?.interval_90)
const fresh = computed(() => data.value?.latestEvaluation?.metrics?.fresh)
const freshHint = computed(() => {
  const evaluation = data.value?.latestEvaluation
  if (fresh.value) {
    const delta = freshDelta.value ?? 0
    return `${formatInteger(fresh.value.rows)} объявл. · ${delta >= 0 ? '+' : ''}${formatDecimal(delta)}% к тесту · покрытие ${formatPercent(fresh.value.interval_coverage_pct)}`
  }
  if (evaluation) return `проверено ${formatDate(evaluation.finishedAt)}: новых объявлений ${formatInteger(evaluation.metrics?.fresh_rows ?? 0)}, нужно 20+`
  return 'Нажмите «Проверить на новых данных»'
})
const freshDelta = computed(() => (fresh.value && test.value ? (fresh.value.mae_eur / test.value.mae_eur - 1) * 100 : null))
const worker = computed(() => data.value?.workers[0])
const activeJob = computed(() => data.value?.activeJob || null)

// jsonb reorders object keys, so bands carry an explicit price order.
const bands = computed(() => {
  const source = champion.value?.metrics?.summary?.by_price_band || {}
  return Object.entries(source).map(([key, metrics]) => ({ key, order: bandOrder(key), label: bandLabel(key), ...metrics }))
})
const bandsTable = useSortableRows(() => bands.value, {
  band: (band) => band.order,
  rows: (band) => band.rows,
  mae: (band) => band.mae_eur,
  ape: (band) => band.median_ape_pct,
  bias: (band) => band.mean_error_eur,
}, 'band', 'asc')
const importance = computed(() => (champion.value?.metrics?.summary?.feature_importance_top15 || []).slice(0, 12)
  .map((item) => ({ label: FEATURE_LABELS[item.feature] || item.feature, value: item.importance, listings: 0 })))

const runsTable = useSortableRows(() => data.value?.runs || [], {
  id: (run) => run.id,
  kind: (run) => kindLabel(run.kind),
  status: (run) => statusLabel(run.status),
  requested: (run) => run.requestedAt,
  duration: (run) => durationMinutes(run),
  ape: (run) => medianApeOf(run),
  decision: (run) => (run.promoted ? 'Активная' : run.status === 'FAILED' ? (run.error || 'Ошибка') : decisionLabel(run)),
  cutoff: (run) => run.dataCutoff,
  mae: (run) => maeOf(run),
  coverage: (run) => coverageOf(run),
}, 'requested', 'desc')

function maeOf(run: ModelRun) {
  return run.kind === 'EVALUATE' ? run.metrics?.fresh?.mae_eur ?? null : run.metrics?.summary?.test.mae_eur ?? null
}
function coverageOf(run: ModelRun) {
  return run.kind === 'EVALUATE' ? run.metrics?.fresh?.interval_coverage_pct ?? null : run.metrics?.summary?.interval_90.coverage_pct ?? null
}
function medianApeOf(run: ModelRun) {
  return run.kind === 'EVALUATE' ? run.metrics?.fresh?.median_ape_pct ?? null : run.metrics?.summary?.test.median_ape_pct ?? null
}
function durationMinutes(run: ModelRun) {
  if (!run.startedAt) return null
  const end = run.finishedAt ? new Date(run.finishedAt) : new Date()
  return Math.max(0, (end.getTime() - new Date(run.startedAt).getTime()) / 60000)
}
function duration(run: ModelRun) {
  const minutes = durationMinutes(run)
  if (minutes === null) return '—'
  return minutes < 1 ? '< 1 мин' : `${formatInteger(Math.round(minutes))} мин`
}

const qualityChart = computed(() => {
  const runs = [...(data.value?.runs || [])].filter((run) => run.status === 'SUCCEEDED' && maeOf(run) !== null)
    .sort((a, b) => (a.finishedAt || '').localeCompare(b.finishedAt || ''))
  const labels = runs.map((run) => `#${run.id} · ${formatDate(run.finishedAt, false)}`)
  const series = (kind: (run: ModelRun) => boolean) => runs.map((run) => (kind(run) ? maeOf(run) : null))
  return {
    labels,
    datasets: [
      { label: 'MAE на тесте при обучении', data: series((run) => run.kind !== 'EVALUATE'), borderColor: '#16856d', backgroundColor: '#16856d', spanGaps: true, tension: 0.2 },
      { label: 'MAE активной модели на новых объявлениях', data: series((run) => run.kind === 'EVALUATE'), borderColor: '#c77b16', backgroundColor: '#c77b16', spanGaps: true, tension: 0.2 },
    ],
  }
})
const qualityOptions = {
  responsive: true,
  maintainAspectRatio: false,
  scales: { y: { ticks: { callback: (value: string | number) => `${formatInteger(Number(value))} €` } }, x: { grid: { display: false } } },
  plugins: { legend: { position: 'bottom' as const, labels: { usePointStyle: true, boxWidth: 8 } } },
}

// The worker reports IDLE or "RUNNING #<run id>".
function workerStateLabel(state: string) {
  if (state === 'IDLE') return 'ждёт задач'
  if (state.startsWith('RUNNING')) return `выполняет запуск ${state.slice('RUNNING'.length).trim()}`.trim()
  return state
}

function syncForm(overview: ModelOverview) {
  Object.assign(form, {
    autoRetrain: overview.settings.autoRetrain,
    newListingsThreshold: overview.settings.newListingsThreshold,
    maxMaeRegressionPct: Number(overview.settings.maxMaeRegressionPct),
    minIntervalCoveragePct: Number(overview.settings.minIntervalCoveragePct),
  })
}

async function load(initial = false) {
  if (initial) loading.value = true
  try {
    const requested = segmentKey.value
    const overview = await api.modelOverview(requested)
    if (requested !== segmentKey.value) return // the user switched segments meanwhile
    const first = segments.value.length === 0
    data.value = overview
    segments.value = overview.segments
    if (first) syncForm(overview)
    error.value = ''
  } catch (cause) {
    if (initial || !data.value) error.value = cause instanceof Error ? cause.message : 'Не удалось загрузить состояние модели'
  } finally {
    loading.value = false
    clearTimeout(timer)
    // Poll quickly while a job runs, slowly otherwise; a request finishing after leaving the page starts nothing.
    if (active) timer = setTimeout(() => load(), data.value?.activeJob ? 5000 : 60000)
  }
}

async function act(action: () => Promise<unknown>) {
  busy.value = true
  actionError.value = ''
  try {
    await action()
    await load()
  } catch (cause) {
    actionError.value = cause instanceof Error ? cause.message : 'Действие не выполнено'
  } finally {
    busy.value = false
  }
}

async function saveSettings() {
  saved.value = false
  await act(async () => {
    await api.updateModelSettings({ ...form })
    saved.value = true
  })
}

function selectSegment(key: string) {
  if (key === segmentKey.value) return
  segmentKey.value = key
  logRun.value = null
  router.replace({ query: { ...route.query, model: key } })
  data.value = null
  load(true)
}

async function showLog(run: ModelRun) {
  await act(async () => {
    logRun.value = await api.modelRun(run.id)
  })
}

onMounted(() => load(true))
onUnmounted(() => {
  active = false
  clearTimeout(timer)
})
</script>

<template>
  <div class="page-stack">
    <section class="panel eda-intro">
      <div>
        <span class="section-kicker">Модель цены P-02 · {{ data?.label || 'сегмент' }}, EUR</span>
        <h2>Мониторинг и переобучение модели</h2>
        <p>
          Каждое переобучение берёт свежие данные со скользящими окнами: последние 3 недели — тест, 19 дней до них — калибровка интервала.
          Новая модель становится активной, только если на одних и тех же новых объявлениях, которых не видела ни одна из моделей, она не хуже текущей.
        </p>
      </div>
    </section>

    <div v-if="segments.length" class="segment-tabs" role="group" aria-label="Сегмент модели">
      <button v-for="segment in segments" :key="segment.key" type="button" class="segment-tab"
              :aria-pressed="segment.key === segmentKey" @click="selectSegment(segment.key)">
        <strong>{{ segment.label }}</strong>
        <small>{{ segment.championRunId ? `модель #${segment.championRunId} · MAE ${euro(segment.testMaeEur)}${segment.priceUnit.includes('мес') ? '/мес' : ''}` : 'модели ещё нет' }}{{ segment.busy ? ' · идёт запуск' : '' }}</small>
      </button>
    </div>

    <LoadingPanel v-if="loading" text="Загружаем состояние модели…" />
    <ErrorPanel v-else-if="error" :message="error" @retry="load(true)" />
    <template v-else-if="data">
      <div v-if="actionError" class="notice notice--danger" role="alert">{{ actionError }}</div>
      <div v-if="!champion" class="notice">
        Для сегмента «{{ data.label }}» активной модели ещё нет. Нажмите «Переобучить сейчас»: первая обученная модель станет активной
        автоматически, а дальше её будут сменять только модели, которые не хуже на новых объявлениях.
      </div>

      <div class="stats-grid">
        <StatCard label="Активная модель" :value="champion ? `#${champion.id}` : 'нет'" :icon="BrainCircuit"
                  :hint="champion ? `данные до ${formatDate(champion.dataCutoff, false)} · ${formatInteger(champion.datasetRows)} строк` : 'Запустите обучение'" />
        <StatCard label="Ошибка на тесте (MAE)" :value="euro(test?.mae_eur)" :icon="Gauge" tone="blue"
                  :hint="test ? `медиана ${formatPercent(test.median_ape_pct)} · в ±10%: ${formatPercent(test.within_10_pct)}` : '—'" />
        <StatCard label="На новых объявлениях" :value="euro(fresh?.mae_eur)" :icon="Activity" :tone="freshDelta !== null && freshDelta > 10 ? 'amber' : 'green'"
                  :hint="freshHint" />
        <StatCard label="Новых объявлений с обучения" :value="formatInteger(data.newData.listings)" :icon="Database" tone="violet"
                  :hint="`порог ${formatInteger(data.newData.threshold)} · ${formatPercent(data.newData.progressPct)}`" />
      </div>

      <section class="panel">
        <div class="panel__header">
          <div><span class="section-kicker">Переобучение</span><h3>Когда и как обновлять модель</h3></div>
          <span class="model-worker" :class="{ 'model-worker--off': !worker?.online }">
            <span class="status-dot" />
            <template v-if="worker">Воркер {{ worker.name }}: {{ worker.online ? workerStateLabel(worker.state) : `нет связи с ${formatDate(worker.seenAt)}` }}</template>
            <template v-else>Воркер обучения не запущен</template>
          </span>
        </div>

        <div class="model-progress">
          <div class="model-progress__label">
            <strong>{{ formatInteger(data.newData.listings) }} из {{ formatInteger(data.newData.threshold) }} новых объявлений</strong>
            <span>с {{ formatDate(data.newData.since) }} — после этой даты активная модель данных не видела</span>
          </div>
          <div class="model-progress__bar" role="progressbar" :aria-valuenow="data.newData.progressPct" aria-valuemin="0" aria-valuemax="100"
               :aria-label="`Новых объявлений: ${data.newData.progressPct}% от порога`">
            <span :style="{ width: `${data.newData.progressPct}%` }" />
          </div>
          <div v-if="data.newData.weekly.length" class="model-progress__weeks">
            <span v-for="item in data.newData.weekly" :key="item.week">{{ formatDate(item.week, false) }}: {{ formatInteger(item.listings) }}</span>
          </div>
        </div>

        <form class="model-settings" @submit.prevent="saveSettings">
          <label class="model-switch">
            <input v-model="form.autoRetrain" type="checkbox">
            <span><strong>Переобучать автоматически</strong><small>Проверка каждые 5 минут; запуск, когда новых объявлений не меньше порога.</small></span>
          </label>
          <label class="field"><span>Порог новых объявлений</span><input v-model.number="form.newListingsThreshold" type="number" min="200" max="200000" step="100"></label>
          <label class="field"><span>Допустимое ухудшение MAE, %</span><input v-model.number="form.maxMaeRegressionPct" type="number" min="0" max="50" step="0.5"></label>
          <label class="field"><span>Мин. покрытие 90% интервала, %</span><input v-model.number="form.minIntervalCoveragePct" type="number" min="50" max="99" step="1"></label>
          <button class="button button--secondary" type="submit" :disabled="busy">{{ saved ? 'Сохранено' : 'Сохранить' }}</button>
        </form>

        <div class="model-actions">
          <button class="button button--primary" type="button" :disabled="busy || !!activeJob" @click="act(() => api.requestModelRun('TRAIN', segmentKey))">
            <Play :size="16" /> Переобучить сейчас
          </button>
          <button class="button button--secondary" type="button" :disabled="busy || !!activeJob || !champion" @click="act(() => api.requestModelRun('EVALUATE', segmentKey))">
            <ShieldCheck :size="16" /> Проверить на новых данных
          </button>
          <button class="button button--secondary" type="button" :disabled="busy" @click="load()"><RefreshCw :size="16" /> Обновить</button>
        </div>

        <div v-if="activeJob" class="notice notice--info model-job" role="status">
          <StatusBadge :status="activeJob.status" />
          <span>{{ kindLabel(activeJob.kind) }} #{{ activeJob.id }} · {{ triggerLabel(activeJob.trigger) }} · запрошено {{ formatDate(activeJob.requestedAt) }}
            <template v-if="activeJob.startedAt"> · идёт {{ duration(activeJob) }}, обычно 5–7 минут</template>
            <template v-else-if="!worker?.online"> · воркер не запущен, задача ждёт</template>
          </span>
          <button v-if="activeJob.status === 'QUEUED'" class="text-button" type="button" :disabled="busy" @click="act(() => api.cancelModelRun(activeJob!.id))">Отменить</button>
        </div>
      </section>

      <div class="market-grid">
        <section class="panel">
          <div class="panel__header"><div><span class="section-kicker">Активная модель</span><h3>Ошибка по ценовым сегментам</h3></div></div>
          <div class="table-scroll">
            <table class="data-table">
              <thead><tr>
                <SortableHeader label="Цена объекта" :direction="bandsTable.directionFor('band')" @sort="bandsTable.sortBy('band')" />
                <SortableHeader label="Объявлений" :direction="bandsTable.directionFor('rows')" @sort="bandsTable.sortBy('rows')" />
                <SortableHeader label="MAE" :direction="bandsTable.directionFor('mae')" @sort="bandsTable.sortBy('mae')" />
                <SortableHeader label="Медиана ошибки" :direction="bandsTable.directionFor('ape')" @sort="bandsTable.sortBy('ape')" />
                <SortableHeader label="Смещение" :direction="bandsTable.directionFor('bias')" @sort="bandsTable.sortBy('bias')" />
              </tr></thead>
              <tbody>
                <tr v-for="band in bandsTable.rows.value" :key="band.key">
                  <td><strong>{{ band.label }}</strong></td>
                  <td>{{ formatInteger(band.rows) }}</td>
                  <td>{{ euro(band.mae_eur) }}</td>
                  <td>{{ formatPercent(band.median_ape_pct) }}</td>
                  <td>{{ band.mean_error_eur > 0 ? '+' : '' }}{{ euro(band.mean_error_eur) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <p class="market-note model-note">
            Сегменты — по реальной цене объявления. У дорогих объектов смещение вниз: часть из них просто выставлена выше рынка.
            Если смотреть по оценке модели, медианная ошибка для дорогих та же, что у остальных (~10%). Отдельная модель для них не дала выигрыша.
          </p>
          <p v-if="interval" class="market-note model-note">90% интервал на тесте: покрытие {{ formatPercent(interval.coverage_pct) }}, медианная ширина {{ formatPercent(interval.median_width_pct_of_price) }} цены.</p>
        </section>
        <section class="panel">
          <div class="panel__header"><div><span class="section-kicker">Активная модель</span><h3>Что важнее всего для оценки</h3></div></div>
          <LocationBarChart v-if="importance.length" :bars="importance" unit="" hide-listings />
          <div v-else class="chart-empty">Нет данных о важности признаков</div>
        </section>
      </div>

      <section class="panel">
        <div class="panel__header"><div><span class="section-kicker">Качество во времени</span><h3>Ошибка моделей по запускам</h3></div></div>
        <div class="chart-container chart-container--trend">
          <Line v-if="qualityChart.labels.length" :data="qualityChart" :options="qualityOptions" />
          <div v-else class="chart-empty">Пока нет завершённых запусков</div>
        </div>
      </section>

      <section class="panel">
        <div class="panel__header"><div><span class="section-kicker">История</span><h3>Запуски обучения и проверки</h3></div></div>
        <div class="table-scroll">
          <table class="data-table">
            <thead><tr>
              <SortableHeader label="#" :direction="runsTable.directionFor('id')" @sort="runsTable.sortBy('id')" />
              <SortableHeader label="Вид" :direction="runsTable.directionFor('kind')" @sort="runsTable.sortBy('kind')" />
              <SortableHeader label="Статус" :direction="runsTable.directionFor('status')" @sort="runsTable.sortBy('status')" />
              <SortableHeader label="Запрошен" :direction="runsTable.directionFor('requested')" @sort="runsTable.sortBy('requested')" />
              <SortableHeader label="Длительность" :direction="runsTable.directionFor('duration')" @sort="runsTable.sortBy('duration')" />
              <SortableHeader label="Данные до" :direction="runsTable.directionFor('cutoff')" @sort="runsTable.sortBy('cutoff')" />
              <SortableHeader label="MAE" :direction="runsTable.directionFor('mae')" @sort="runsTable.sortBy('mae')" />
              <SortableHeader label="Медиана ошибки" :direction="runsTable.directionFor('ape')" @sort="runsTable.sortBy('ape')" />
              <SortableHeader label="Покрытие" :direction="runsTable.directionFor('coverage')" @sort="runsTable.sortBy('coverage')" />
              <SortableHeader label="Решение" :direction="runsTable.directionFor('decision')" @sort="runsTable.sortBy('decision')" />
              <th>Действия</th>
            </tr></thead>
            <tbody>
              <tr v-for="run in runsTable.rows.value" :key="run.id">
                <td class="mono-id">#{{ run.id }}</td>
                <td>{{ kindLabel(run.kind) }}<small class="model-sub">{{ triggerLabel(run.trigger) }}</small></td>
                <td><StatusBadge :status="run.status" /></td>
                <td>{{ formatDate(run.requestedAt) }}</td>
                <td>{{ duration(run) }}</td>
                <td>{{ formatDate(run.dataCutoff, false) }}</td>
                <td>{{ euro(maeOf(run)) }}<small v-if="run.kind === 'EVALUATE'" class="model-sub">на новых</small></td>
                <td>{{ formatPercent(medianApeOf(run)) }}</td>
                <td>{{ formatPercent(coverageOf(run)) }}</td>
                <td :title="run.decisionReason || run.error || ''">
                  <span v-if="run.promoted" class="status-badge status-badge--green"><span class="status-dot" />Активная</span>
                  <span v-else class="model-reason">{{ run.status === 'FAILED' ? (run.error || 'Ошибка') : decisionLabel(run) }}</span>
                  <small v-if="run.decisionReason && run.status === 'SUCCEEDED'" class="model-sub model-reason">{{ run.decisionReason }}</small>
                </td>
                <td class="model-row-actions">
                  <button v-if="run.status === 'SUCCEEDED' && run.kind !== 'EVALUATE' && !run.promoted && run.hasModelFiles" class="text-button" type="button" :disabled="busy"
                          @click="act(() => api.promoteModelRun(run.id))">Сделать активной</button>
                  <small v-else-if="run.status === 'SUCCEEDED' && run.kind !== 'EVALUATE' && !run.promoted" class="model-sub"
                         title="Файлы старых запусков удаляются: хранятся активная модель и пять последних обученных">файлы удалены</small>
                  <button v-if="run.status !== 'QUEUED'" class="text-button" type="button" :disabled="busy" @click="showLog(run)">Лог</button>
                </td>
              </tr>
              <tr v-if="!data.runs.length"><td colspan="11" class="chart-empty">Запусков ещё не было</td></tr>
            </tbody>
          </table>
        </div>
      </section>

      <section v-if="logRun" class="panel">
        <div class="panel__header">
          <div><span class="section-kicker">Лог</span><h3>{{ kindLabel(logRun.kind) }} #{{ logRun.id }}</h3></div>
          <button class="text-button" type="button" @click="logRun = null">Закрыть</button>
        </div>
        <p v-if="logRun.metrics?.comparison" class="market-note model-note">
          Сравнение на {{ formatInteger(logRun.metrics.comparison.rows) }} общих новых объявлениях: новая модель {{ euro(logRun.metrics.comparison.challenger.mae_eur) }},
          активная #{{ logRun.metrics.comparison.champion_run_id }} — {{ euro(logRun.metrics.comparison.champion.mae_eur) }}.
        </p>
        <pre class="model-log">{{ logRun.logTail || logRun.error || 'Лог пуст' }}</pre>
      </section>
    </template>
  </div>
</template>

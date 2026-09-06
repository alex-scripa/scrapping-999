<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { DatabaseZap, Play, RefreshCw, Search, Square } from '@lucide/vue'
import { api } from '../api/client'
import type { ScrapingJob, ScrapingOverview } from '../api/types'
import ErrorPanel from '../components/ErrorPanel.vue'
import LoadingPanel from '../components/LoadingPanel.vue'
import StatusBadge from '../components/StatusBadge.vue'
import { formatDate, formatInteger, statusLabel } from '../utils/format'

const overview = ref<ScrapingOverview | null>(null)
const loading = ref(true)
const error = ref('')
const actionError = ref('')
const message = ref('')
const detailLimit = ref(400)
const acting = ref(false)
let timer: ReturnType<typeof setInterval> | undefined

const queueEntries = computed(() => Object.entries(overview.value?.queueStatuses || {}).sort((a, b) => b[1] - a[1]))

async function load(silent = false) {
  if (!silent) loading.value = true
  error.value = ''
  try {
    overview.value = await api.scrapingOverview()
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
  const limit = Math.max(1, Math.min(100000, Number(detailLimit.value) || 400))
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

function jobProcessed(job: ScrapingJob) {
  return job.run_type === 'DISCOVERY' ? job.items_observed : job.items_attempted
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
          <p>Обходит каталоги квартир и домов, добавляет новые ссылки и обновляет уже известные.</p>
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
            <Play :size="17" /> Загрузить все ({{ formatInteger(overview.queueActionable) }})
          </button>
          <label>Объявлений за запуск <input v-model.number="detailLimit" type="number" min="1" max="400" /></label>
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
        <div><span class="section-kicker">Очередь</span><h3>{{ formatInteger(overview.queueTotal) }} найденных ссылок</h3></div>
        <button class="button button--secondary" type="button" @click="load(false)"><RefreshCw :size="16" /> Обновить</button>
      </div>
      <div class="queue-grid">
        <article v-for="([status, count]) in queueEntries" :key="status">
          <StatusBadge :status="status" />
          <strong>{{ formatInteger(count) }}</strong>
          <span>{{ statusLabel(status) }}</span>
        </article>
      </div>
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
          <span>Обработано <strong>{{ formatInteger(jobProcessed(job)) }}</strong></span>
          <span v-if="job.current_segment">Сегмент <strong>{{ job.current_segment }}</strong></span>
          <span v-if="job.current_page">Страница <strong>{{ job.current_page }}</strong></span>
          <span>Heartbeat <strong>{{ formatDate(job.last_heartbeat_at) }}</strong></span>
        </div>
      </article>
    </section>

    <section class="panel">
      <div class="panel__header"><div><span class="section-kicker">История</span><h3>Последние задания</h3></div></div>
      <div class="table-scroll">
        <table class="data-table">
          <thead><tr><th>Фаза</th><th>Статус</th><th>Запуск</th><th>Завершение</th><th>Обработано</th><th>Результат</th></tr></thead>
          <tbody>
            <tr v-for="job in overview.recentJobs" :key="job.id">
              <td><strong>{{ job.run_type === 'DISCOVERY' ? 'Discovery' : 'Detail' }}</strong><small class="mono-id">{{ job.id.slice(0, 8) }}</small></td>
              <td><StatusBadge :status="job.status" /></td>
              <td>{{ formatDate(job.started_at || job.created_at) }}</td>
              <td>{{ formatDate(job.finished_at) }}</td>
              <td>{{ formatInteger(jobProcessed(job)) }}</td>
              <td><span class="result-summary">✓ {{ formatInteger(job.completed_count || job.items_inserted) }}</span><span v-if="job.retry_count" class="result-error">↻ {{ formatInteger(job.retry_count) }}</span></td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>

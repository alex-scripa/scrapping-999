<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ExternalLink, Plus, Search } from '@lucide/vue'
import { api } from '../api/client'
import type { WatchedListing } from '../api/types'
import ErrorPanel from '../components/ErrorPanel.vue'
import LoadingPanel from '../components/LoadingPanel.vue'
import SortableHeader from '../components/SortableHeader.vue'
import { formatDate, formatInteger } from '../utils/format'
import { useSortableRows } from '../utils/sortableTable'

const items = ref<WatchedListing[]>([])
const loading = ref(true)
const error = ref('')
const actionError = ref('')
const url = ref('')
const busy = ref(false)

const VERDICT: Record<string, string> = {
  MUCH_BELOW: 'заметно ниже рынка', BELOW: 'ниже рынка', FAIR: 'в рынке', ABOVE: 'выше рынка', MUCH_ABOVE: 'заметно выше рынка', CONFLICT: 'сигналы расходятся',
}
const money = (value: number | null) => (value === null ? '—' : `${formatInteger(Math.round(value))} €`)

// Small list loaded whole, so it is sorted in the browser; newest additions first by default.
const table = useSortableRows(() => items.value, {
  title: (item) => item.title,
  price: (item) => item.priceEur,
  change: (item) => item.changePct,
  diff: (item) => item.diffPct,
  status: (item) => (item.active ? 1 : 0),
  added: (item) => item.addedAt,
  changed: (item) => item.lastChangeAt,
}, 'added', 'desc')

async function load() {
  loading.value = true
  try {
    items.value = await api.watchlist()
    error.value = ''
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : 'Не удалось загрузить список'
  } finally {
    loading.value = false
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

async function add() {
  if (!url.value.trim()) return
  await act(async () => {
    await api.watch({ url: url.value.trim() })
    url.value = ''
  })
}

onMounted(load)
</script>

<template>
  <div class="page-stack">
    <section class="panel eda-intro">
      <div>
        <span class="section-kicker">Изменения цены и снятие с публикации</span>
        <h2>Отслеживаемые объявления</h2>
        <p>
          Добавьте объявление, и при каждом обновлении данных мы сравним цену и статус с прошлыми. О снижении или повышении цены
          и о снятии придёт сообщение, если настроены уведомления (Telegram или webhook).
        </p>
      </div>
    </section>

    <form class="panel estimate-form" @submit.prevent="add">
      <label class="field estimate-form__url">
        <span>Ссылка на объявление 999.md или его номер</span>
        <input v-model="url" type="text" inputmode="url" placeholder="https://999.md/ru/106151048" autocomplete="off">
      </label>
      <button class="button button--primary" type="submit" :disabled="busy || !url.trim()"><Plus :size="16" /> Следить</button>
      <span class="panel__hint">Объявления, которого ещё нет в базе, сначала проверьте на странице «Проверка цены» — оно загрузится.</span>
    </form>
    <div v-if="actionError" class="notice notice--danger" role="alert">{{ actionError }}</div>

    <LoadingPanel v-if="loading && !items.length" text="Загружаем список…" />
    <ErrorPanel v-else-if="error" :message="error" @retry="load" />
    <section v-else class="panel">
      <div class="panel__header"><div><span class="section-kicker">Список</span><h3>{{ formatInteger(items.length) }} объявл.</h3></div></div>
      <div class="table-scroll">
        <table class="data-table">
          <thead><tr>
            <SortableHeader label="Объявление" :direction="table.directionFor('title')" @sort="table.sortBy('title')" />
            <SortableHeader label="Статус" :direction="table.directionFor('status')" @sort="table.sortBy('status')" />
            <SortableHeader label="Цена сейчас" :direction="table.directionFor('price')" @sort="table.sortBy('price')" />
            <SortableHeader label="С добавления" :direction="table.directionFor('change')" @sort="table.sortBy('change')" />
            <SortableHeader label="К оценке" :direction="table.directionFor('diff')" @sort="table.sortBy('diff')" />
            <SortableHeader label="Добавлено" :direction="table.directionFor('added')" @sort="table.sortBy('added')" />
            <SortableHeader label="Изменение" :direction="table.directionFor('changed')" @sort="table.sortBy('changed')" />
            <th scope="col"><span class="sr-only">Действия</span></th>
          </tr></thead>
          <tbody>
            <tr v-for="item in table.rows.value" :key="item.listingId">
              <td>
                <a :href="item.url" target="_blank" rel="noreferrer">{{ item.title }} <ExternalLink :size="11" /></a>
                <small>{{ item.district || item.city || '' }}{{ item.totalAreaM2 ? ` · ${formatInteger(item.totalAreaM2)} м²` : '' }}</small>
              </td>
              <td>
                <span :class="['status-badge', item.active ? 'status-badge--green' : 'status-badge--gray']"><span class="status-dot" />{{ item.active ? 'активно' : 'снято' }}</span>
              </td>
              <td><strong>{{ money(item.priceEur) }}</strong><small>было {{ money(item.priceAtAdd) }}</small></td>
              <td :class="item.changePct === null || item.changePct === 0 ? '' : item.changePct < 0 ? 'estimate-down' : 'estimate-up'">
                {{ item.changePct === null ? '—' : `${item.changePct > 0 ? '+' : ''}${item.changePct}%` }}
              </td>
              <td>
                <template v-if="item.diffPct !== null">{{ item.diffPct > 0 ? '+' : '' }}{{ Math.round(item.diffPct) }}%<small>{{ VERDICT[item.verdict || ''] }}</small></template>
                <template v-else>—<small>ещё не оценено</small></template>
              </td>
              <td>{{ formatDate(item.addedAt, false) }}</td>
              <td>{{ item.lastChangeAt ? formatDate(item.lastChangeAt) : '—' }}</td>
              <td class="model-row-actions">
                <RouterLink class="text-button" :to="{ path: '/estimate', query: { url: item.url } }"><Search :size="13" /> Разбор</RouterLink>
                <button class="text-button" type="button" :disabled="busy" @click="act(() => api.unwatch(item.listingId))">Убрать</button>
              </td>
            </tr>
            <tr v-if="!items.length"><td colspan="8" class="chart-empty">Пока ничего не отслеживается</td></tr>
          </tbody>
        </table>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { api } from '../api/client'
import type { ListingReview, ReviewDecision } from '../api/types'
import SortableHeader from '../components/SortableHeader.vue'

const token = ref('') // Component memory only: never URL, localStorage or sessionStorage.
const items = ref<ListingReview[]>([])
const selected = ref<ListingReview | null>(null)
const page = ref(0)
const total = ref(0)
const sort = ref('observedAt')
const direction = ref<'asc' | 'desc'>('desc')
const busy = ref(false)
const error = ref('')
const message = ref('')
const fields = [
  ['property_type', 'Тип недвижимости'], ['total_area_m2', 'Общая площадь, м²'],
  ['land_area_m2', 'Площадь участка, м²'], ['region', 'Регион'], ['city', 'Город'],
  ['locality', 'Населённый пункт'], ['district', 'Район'], ['street', 'Улица'],
  ['street_number', 'Номер дома'], ['address_raw', 'Адрес источника'], ['title', 'Заголовок'],
  ['source_price_amount', 'Цена источника'], ['source_currency', 'Валюта'],
  ['current_price_mdl', 'Цена, MDL'], ['last_scraped_at', 'Наблюдение'],
] as const
function value(row: Record<string, unknown> | null, key: string) { return String(row?.[key] ?? 'Неизвестно') }
async function load() {
  busy.value = true; error.value = ''; selected.value = null
  try { const result = await api.listingReviews(token.value, page.value, sort.value, direction.value); items.value = result.items; total.value = result.totalElements }
  catch (cause) { items.value = []; total.value = 0; error.value = cause instanceof Error ? cause.message : 'Ошибка загрузки' }
  finally { busy.value = false }
}
async function changeSort(key: string) {
  direction.value = sort.value === key && direction.value === 'asc' ? 'desc' : 'asc'
  sort.value = key; page.value = 0; await load()
}
async function decide(decision: ReviewDecision) {
  if (!selected.value || busy.value) return
  const row = selected.value; busy.value = true; error.value = ''; message.value = ''
  try {
    await api.decideListingReview(token.value, row.listing_id, row.version_id, decision)
    message.value = decision === 'UNSURE' ? 'Оставлено на проверке. Аналоги и новые обучающие выборки заблокированы.' : 'Решение сохранено. Остальные правила качества и доступности продолжают действовать.'
    await load()
  } catch (cause) { selected.value = null; error.value = cause instanceof Error ? cause.message : 'Ошибка сохранения. Обновите список.' }
  finally { busy.value = false }
}
function logout() { token.value = ''; selected.value = null; items.value = []; total.value = 0; message.value = ''; error.value = '' }
</script>

<template>
  <section class="card review-panel">
    <h2>Проверка повторного использования объявления</h2>
    <p>Внутренний доступ администратора. Спорная версия хранится, но исключена из аналогов и новых обучающих выборок до решения.</p>
    <form @submit.prevent="page = 0; load()">
      <label for="review-token">Административный токен (только в памяти этой страницы)</label>
      <input id="review-token" v-model="token" type="password" autocomplete="off" spellcheck="false" :disabled="busy" />
      <button type="submit" :disabled="busy || !token">Загрузить проверки</button>
      <button type="button" :disabled="busy" @click="logout">Завершить доступ</button>
    </form>
    <p v-if="error" role="alert">{{ error }}</p>
    <p role="status" aria-live="polite">{{ busy ? 'Загрузка…' : message }}</p>
    <p>Порядок по умолчанию: сначала новые наблюдения ↓. Найдено: {{ total }}.</p>
    <div class="table-wrap">
      <table>
        <caption>Ожидающие проверки — серверная сортировка и страницы по 20</caption>
        <thead><tr>
          <SortableHeader label="Наблюдение" :direction="sort === 'observedAt' ? direction : null" @sort="changeSort('observedAt')" />
          <SortableHeader label="ID источника" :direction="sort === 'sourceListingId' ? direction : null" @sort="changeSort('sourceListingId')" />
          <SortableHeader label="Заголовок" :direction="sort === 'title' ? direction : null" @sort="changeSort('title')" />
          <th scope="col">Действие</th>
        </tr></thead>
        <tbody><tr v-for="item in items" :key="item.version_id">
          <td>{{ item.observed_at }}</td><td>{{ item.source_listing_id }}</td><td>{{ item.title || 'Неизвестно' }}</td>
          <td><button type="button" :disabled="busy" @click="selected = item">Сравнить версию {{ item.version_id }}</button></td>
        </tr></tbody>
      </table>
    </div>
    <nav aria-label="Страницы проверок">
      <button type="button" :disabled="busy || page === 0" @click="page--; load()">Предыдущая</button>
      <span>Страница {{ page + 1 }}</span>
      <button type="button" :disabled="busy || (page + 1) * 20 >= total" @click="page++; load()">Следующая</button>
    </nav>
    <section v-if="selected" aria-labelledby="comparison-title">
      <h3 id="comparison-title">Сравнение: {{ selected.source_listing_id }}, версия {{ selected.version_id }}</h3>
      <p>Предыдущая версия — последняя до подозрения. Для старой истории принадлежность одному объекту не подтверждена.</p>
      <dl class="review-comparison">
        <template v-for="[key, label] in fields" :key="key">
          <dt>{{ label }}</dt><dd><strong>Прежнее:</strong> {{ value(selected.previous, key) }}</dd><dd><strong>Новое:</strong> {{ value(selected.current, key) }}</dd>
        </template>
      </dl>
      <details><summary>Все сохранённые характеристики и исходные данные</summary>
        <h4>Прежняя версия</h4><pre>{{ JSON.stringify(selected.previous, null, 2) }}</pre>
        <h4>Новая версия</h4><pre>{{ JSON.stringify(selected.current, null, 2) }}</pre>
      </details>
      <p>«Тот же объект» продолжает историю. «Другой объект» начинает отдельную историю, сохраняя старую. «Недостаточно данных» оставляет ограничения.</p>
      <button type="button" :disabled="busy" @click="decide('SAME')">Тот же объект</button>
      <button type="button" :disabled="busy" @click="decide('DIFFERENT')">Другой объект</button>
      <button type="button" :disabled="busy" @click="decide('UNSURE')">Недостаточно данных</button>
    </section>
  </section>
</template>

<style scoped>
.review-panel { padding: 1.25rem; }
form, nav { display: flex; gap: .75rem; flex-wrap: wrap; align-items: center; margin-block: 1rem; }
.review-comparison { display: grid; grid-template-columns: minmax(9rem, 1fr) 2fr 2fr; gap: .5rem; }
dd { margin: 0; overflow-wrap: anywhere; }
pre { white-space: pre-wrap; overflow-wrap: anywhere; }
button { cursor: pointer; padding: .5rem; }
button:focus-visible, input:focus-visible { outline: 3px solid #2563eb; outline-offset: 3px; }
@media (max-width: 640px) { .review-comparison { grid-template-columns: 1fr; } }
</style>

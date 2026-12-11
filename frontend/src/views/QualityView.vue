<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { CheckCircle2, Database, RefreshCw, ShieldAlert, WandSparkles } from '@lucide/vue'
import { api } from '../api/client'
import type { ValidationReport } from '../api/types'
import ErrorPanel from '../components/ErrorPanel.vue'
import LoadingPanel from '../components/LoadingPanel.vue'
import SortableHeader from '../components/SortableHeader.vue'
import StatCard from '../components/StatCard.vue'
import { formatInteger } from '../utils/format'
import { useSortableRows } from '../utils/sortableTable'

const report = ref<ValidationReport | null>(null)
const loading = ref(true)
const applying = ref(false)
const error = ref('')
const message = ref('')

const fieldRows = computed(() =>
  Object.entries(report.value?.fields || {})
    .map(([field, stats]) => ({ field, ...stats })),
)
const { rows: sortedFieldRows, sortBy: sortFieldsBy, directionFor: fieldSortDirection } = useSortableRows(
  () => fieldRows.value,
  {
    field: (row) => row.field,
    rawPresent: (row) => row.rawPresent,
    dbPresent: (row) => row.dbPresent,
    equal: (row) => row.equal,
    missing: (row) => row.missing,
    mismatches: (row) => row.mismatches,
    coverage: (row) => row.rawPresent ? row.equal / row.rawPresent * 100 : 0,
    issues: (row) => row.missing + row.mismatches,
  },
  'issues',
  'desc',
)

async function load() {
  loading.value = true
  error.value = ''
  try {
    report.value = await api.dataQuality(100)
  } catch (reason) {
    error.value = reason instanceof Error ? reason.message : 'Неизвестная ошибка'
  } finally {
    loading.value = false
  }
}

async function backfill() {
  if (!window.confirm('Заполнить только пустые typed-поля из сохранённых raw-данных? Существующие значения не будут перезаписаны.')) return
  applying.value = true
  error.value = ''
  message.value = ''
  try {
    const result = await api.backfillFields(100)
    message.value = `Проверено ${formatInteger(result.listingsScanned)} объявлений, восстановлено ${formatInteger(Object.values(result.fields).reduce((sum, field) => sum + field.backfilled, 0))} значений.`
    await load()
  } catch (reason) {
    error.value = reason instanceof Error ? reason.message : 'Не удалось выполнить backfill'
  } finally {
    applying.value = false
  }
}

onMounted(load)
</script>

<template>
  <LoadingPanel v-if="loading" text="Проверяем typed-поля относительно raw…" />
  <ErrorPanel v-else-if="error && !report" :message="error" @retry="load" />
  <div v-else-if="report" class="page-stack">
    <section class="quality-hero panel">
      <div>
        <span class="section-kicker">Автоматическая проверка</span>
        <h2>Raw-данные и типизированные поля синхронизированы</h2>
        <p>Валидатор сравнивает каждый известный raw-атрибут с колонкой в property_listing и не перезаписывает существующие значения.</p>
      </div>
      <div class="quality-actions">
        <button class="button button--secondary" type="button" :disabled="loading" @click="load"><RefreshCw :size="17" /> Проверить</button>
        <button class="button button--primary" type="button" :disabled="applying" @click="backfill"><WandSparkles :size="17" /> Безопасный backfill</button>
      </div>
    </section>

    <div v-if="message" class="notice notice--success">{{ message }}</div>
    <div v-if="error" class="notice notice--danger">{{ error }}</div>
    <div v-if="report.listingsScanned === 0" class="notice notice--info" role="status">
      Нет объявлений для проверки качества. Таблица заполнится после загрузки данных.
    </div>

    <section class="stats-grid">
      <StatCard label="Проверено объявлений" :value="formatInteger(report.listingsScanned)" hint="Вся таблица property_listing" :icon="Database" />
      <StatCard label="Пропущено значений" :value="formatInteger(report.missingFieldValues)" hint="Raw есть, typed пуст" :icon="ShieldAlert" tone="amber" />
      <StatCard label="Расхождений" :value="formatInteger(report.mismatchedFieldValues)" hint="Raw и typed отличаются" :icon="ShieldAlert" tone="violet" />
      <StatCard label="Согласованных полей" :value="formatInteger(fieldRows.reduce((sum, field) => sum + field.equal, 0))" hint="Сопоставлены точно" :icon="CheckCircle2" tone="blue" />
    </section>

    <section class="panel">
      <div class="panel__header"><div><span class="section-kicker">Покрытие</span><h3>Состояние полей модели</h3></div></div>
      <div class="table-scroll">
        <table class="data-table quality-table">
          <thead><tr>
            <SortableHeader label="Поле БД" :direction="fieldSortDirection('field')" @sort="sortFieldsBy('field')" />
            <SortableHeader label="Есть в raw" :direction="fieldSortDirection('rawPresent')" @sort="sortFieldsBy('rawPresent')" />
            <SortableHeader label="Есть в БД" :direction="fieldSortDirection('dbPresent')" @sort="sortFieldsBy('dbPresent')" />
            <SortableHeader label="Совпадает" :direction="fieldSortDirection('equal')" @sort="sortFieldsBy('equal')" />
            <SortableHeader label="Проблем всего" :direction="fieldSortDirection('issues')" @sort="sortFieldsBy('issues')" />
            <SortableHeader label="Пропуски" :direction="fieldSortDirection('missing')" @sort="sortFieldsBy('missing')" />
            <SortableHeader label="Расхождения" :direction="fieldSortDirection('mismatches')" @sort="sortFieldsBy('mismatches')" />
            <SortableHeader label="Покрытие" :direction="fieldSortDirection('coverage')" @sort="sortFieldsBy('coverage')" />
          </tr></thead>
          <tbody>
            <tr v-for="field in sortedFieldRows" :key="field.field">
              <td><code>{{ field.field }}</code></td>
              <td>{{ formatInteger(field.rawPresent) }}</td><td>{{ formatInteger(field.dbPresent) }}</td><td>{{ formatInteger(field.equal) }}</td>
              <td :class="{ 'cell-danger': field.missing + field.mismatches > 0 }">{{ formatInteger(field.missing + field.mismatches) }}</td>
              <td :class="{ 'cell-warning': field.missing > 0 }">{{ formatInteger(field.missing) }}</td>
              <td :class="{ 'cell-danger': field.mismatches > 0 }">{{ formatInteger(field.mismatches) }}</td>
              <td><div class="coverage"><span :style="{ width: `${field.rawPresent ? Math.round((field.equal / field.rawPresent) * 100) : 0}%` }" /></div></td>
            </tr>
            <tr v-if="!sortedFieldRows.length"><td colspan="8" class="empty-cell">Нет полей для отображения</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <section v-if="report.issues.length" class="panel">
      <div class="panel__header"><div><span class="section-kicker">Примеры</span><h3>Объявления, требующие внимания</h3></div></div>
      <div class="issues-list">
        <article v-for="issue in report.issues" :key="issue.sourceListingId">
          <strong>999.md / {{ issue.sourceListingId }}</strong>
          <span v-if="Object.keys(issue.missing).length">Пустые: {{ Object.keys(issue.missing).join(', ') }}</span>
          <span v-if="Object.keys(issue.mismatches).length">Расхождения: {{ Object.keys(issue.mismatches).join(', ') }}</span>
        </article>
      </div>
    </section>
  </div>
</template>

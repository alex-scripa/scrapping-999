<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import {
  BarChart3, CheckCircle2, Database, Download, Eraser, FileCheck2, FilterX, History,
  Layers3, MapPin, RefreshCw, RotateCw, Ruler, Tags, TrendingDown, TrendingUp, WalletCards,
} from '@lucide/vue'
import { api } from '../api/client'
import type { AssociationOverview, CorrelationMatrix, EdaOverview, FacetsResponse, IntelligenceOverview } from '../api/types'
import BoxPlotChart from '../components/BoxPlotChart.vue'
import CorrelationHeatmap from '../components/CorrelationHeatmap.vue'
import ErrorPanel from '../components/ErrorPanel.vue'
import GeoMapChart from '../components/GeoMapChart.vue'
import GroupBarChart from '../components/GroupBarChart.vue'
import HistogramChart from '../components/HistogramChart.vue'
import LoadingPanel from '../components/LoadingPanel.vue'
import MarketTrendChart from '../components/MarketTrendChart.vue'
import PriceAreaScatter from '../components/PriceAreaScatter.vue'
import SortableHeader from '../components/SortableHeader.vue'
import StatCard from '../components/StatCard.vue'
import { formatDate, formatDecimal, formatInteger, formatMdl, formatPercent, offerLabel, propertyLabel } from '../utils/format'
import { useSortableRows } from '../utils/sortableTable'

const data = ref<EdaOverview | null>(null)
const associations = ref<AssociationOverview | null>(null)
const intelligence = ref<IntelligenceOverview | null>(null)
const facets = ref<FacetsResponse | null>(null)
const loading = ref(true)
const error = ref('')
const rebuilding = ref(false)
const rebuildMessage = ref('')
const boxPlotDimension = ref<'rooms' | 'region'>('rooms')
const associationMethod = ref<'pearson' | 'spearman' | 'categorical'>('pearson')
const filters = reactive({
  propertyType: '', offerType: 'SALE', region: '', city: '', isActive: 'true',
  cleanDataset: true, minimumAreaM2: 5, maximumAreaM2: 5000,
})

const coverage = (field: string) => data.value?.completeness.find((item) => item.field === field)?.coveragePercent || 0
const priceCoverage = computed(() => coverage('current_price_mdl'))
const areaCoverage = computed(() => coverage('total_area_m2'))
const boxPlotGroups = computed(() => boxPlotDimension.value === 'rooms'
  ? data.value?.pricePerM2ByRooms || [] : data.value?.pricePerM2ByRegion || [])
const changedShare = computed(() => data.value?.priceChanges.listingsWithHistory
  ? (data.value.priceChanges.changedListings / data.value.priceChanges.listingsWithHistory) * 100 : 0)
const associationMatrix = computed<CorrelationMatrix | null>(() => {
  if (!associations.value) return null
  return associations.value[associationMethod.value]
})
const targetAssociations = computed(() => [...(associations.value?.targetAssociations || [])])
const { rows: sortedAssociations, sortBy: sortAssociationsBy, directionFor: associationSortDirection } = useSortableRows(
  () => targetAssociations.value,
  {
    feature: (item) => item.label,
    type: (item) => item.featureType,
    mutualInformation: (item) => item.mutualInformation,
    pearson: (item) => item.pearson,
    spearman: (item) => item.spearman,
    sampleSize: (item) => item.sampleSize,
  },
  'mutualInformation',
  'desc',
)
const { rows: sortedOutliers, sortBy: sortOutliersBy, directionFor: outlierSortDirection } = useSortableRows(
  () => data.value?.outliers || [],
  {
    listing: (item) => item.title || item.sourceListingId,
    type: (item) => item.propertyType,
    area: (item) => item.areaM2,
    pricePerM2: (item) => item.pricePerM2Mdl,
    deviation: (item) => item.deviationMdl,
  },
  'deviation',
  'desc',
)

const fieldLabels: Record<string, string> = {
  current_price_mdl: 'Цена в MDL', total_area_m2: 'Общая площадь', rooms: 'Комнаты', region: 'Регион',
  city: 'Населённый пункт', district: 'Район', renovation_level: 'Уровень ремонта', floor: 'Этаж',
  seller_category: 'Категория продавца', coordinates: 'Координаты',
}

function params() {
  return {
    propertyType: filters.propertyType || undefined,
    offerType: filters.offerType || undefined,
    region: filters.region || undefined,
    city: filters.city || undefined,
    isActive: filters.isActive === '' ? undefined : filters.isActive === 'true',
    cleanDataset: filters.cleanDataset,
    minimumAreaM2: filters.minimumAreaM2,
    maximumAreaM2: filters.maximumAreaM2,
  }
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    ;[data.value, associations.value, intelligence.value] = await Promise.all([
      api.eda(params()),
      api.edaAssociations(params()),
      api.dataIntelligence(),
    ])
  } catch (reason) {
    error.value = reason instanceof Error ? reason.message : 'Не удалось построить EDA-срез'
  } finally {
    loading.value = false
  }
}

async function rebuildIntelligence() {
  rebuilding.value = true
  rebuildMessage.value = ''
  try {
    const result = await api.rebuildDataIntelligence()
    intelligence.value = result.overview
    rebuildMessage.value = `Слой данных обновлён за ${formatDecimal(result.durationMs / 1000)} с`
    await load()
  } catch (reason) {
    rebuildMessage.value = reason instanceof Error ? reason.message : 'Не удалось обновить слой данных'
  } finally {
    rebuilding.value = false
  }
}

function reset() {
  Object.assign(filters, {
    propertyType: '', offerType: 'SALE', region: '', city: '', isActive: 'true',
    cleanDataset: true, minimumAreaM2: 5, maximumAreaM2: 5000,
  })
  void load()
}

function exportCsv() {
  if (!data.value) return
  const rows: Array<Array<string | number | null>> = [
    ['Раздел', 'Показатель', 'Значение'],
    ['Выборка', 'Исходных строк', data.value.cleaning.sourceListings],
    ['Выборка', 'Включено', data.value.cleaning.includedListings],
    ['Выборка', 'Исключено', data.value.cleaning.excludedListings],
    ['Статистика', 'Медианная цена MDL', data.value.summary.medianPriceMdl],
    ['Статистика', 'Медианная площадь м²', data.value.summary.medianAreaM2],
    ['Статистика', 'Медианная цена за м² MDL', data.value.summary.medianPricePerM2Mdl],
    ['История цен', 'Объявлений с изменением цены', data.value.priceChanges.changedListings],
    ...data.value.byRegion.map((item): Array<string | number | null> => ['Регион', item.key, item.medianPricePerM2Mdl]),
  ]
  const csv = `\ufeff${rows.map((row) => row.map((value) => `"${String(value ?? '').replaceAll('"', '""')}"`).join(';')).join('\n')}`
  const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = `eda-${new Date().toISOString().slice(0, 10)}.csv`
  anchor.click()
  URL.revokeObjectURL(url)
}

onMounted(async () => {
  try { facets.value = await api.facets({ isActive: true }) } catch { facets.value = null }
  await load()
})
</script>

<template>
  <div class="page-stack">
    <section class="panel eda-intro">
      <div>
        <span class="section-kicker">Exploratory Data Analysis</span>
        <h2>Исследуйте рынок на очищенной аналитической выборке</h2>
        <p>Продажа, месячная и посуточная аренда анализируются отдельно. Очистка не удаляет исходные объявления: она исключает непригодные строки только из расчётов и показывает каждую причину исключения.</p>
      </div>
      <button class="button eda-export" type="button" :disabled="!data" @click="exportCsv"><Download :size="16" /> Экспорт CSV</button>
    </section>

    <section class="panel eda-filters">
      <div class="panel__header"><div><span class="section-kicker">Срез данных</span><h3>Фильтры исследования</h3></div><button class="text-button" type="button" @click="reset"><Eraser :size="15" /> Сбросить</button></div>
      <form class="eda-filter-grid" @submit.prevent="load">
        <label class="field"><span>Недвижимость</span><select v-model="filters.propertyType"><option value="">Все типы</option><option value="APARTMENT">Квартиры</option><option value="HOUSE">Дома</option></select></label>
        <label class="field"><span>Предложение</span><select v-model="filters.offerType"><option value="SALE">Продажа</option><option value="RENT_MONTHLY">Аренда помесячно</option><option value="RENT_DAILY">Аренда посуточно</option><option value="">Все — только общий обзор</option></select></label>
        <label class="field"><span>Регион</span><input v-model="filters.region" list="eda-region-list" placeholder="Любой регион" /><datalist id="eda-region-list"><option v-for="item in facets?.values.region || []" :key="item.value" :value="item.value" /></datalist></label>
        <label class="field"><span>Город</span><input v-model="filters.city" list="eda-city-list" placeholder="Любой город" /><datalist id="eda-city-list"><option v-for="item in facets?.values.city || []" :key="item.value" :value="item.value" /></datalist></label>
        <label class="field"><span>Активность</span><select v-model="filters.isActive"><option value="true">Активные</option><option value="false">Неактивные</option><option value="">Все</option></select></label>
        <label class="field"><span>Мин. площадь, м²</span><input v-model.number="filters.minimumAreaM2" type="number" min="1" :max="filters.maximumAreaM2 - 1" required /></label>
        <label class="field"><span>Макс. площадь, м²</span><input v-model.number="filters.maximumAreaM2" type="number" :min="filters.minimumAreaM2 + 1" max="100000" required /></label>
        <label class="clean-switch"><input v-model="filters.cleanDataset" type="checkbox" /><span><strong>Очищать выборку</strong><small>Цена &gt; 0, площадь в диапазоне, комнаты 1–50</small></span></label>
        <button class="button button--primary" type="submit" :disabled="loading"><RefreshCw :size="16" /> Пересчитать</button>
      </form>
    </section>

    <LoadingPanel v-if="loading" text="Рассчитываем статистику по выборке…" />
    <ErrorPanel v-else-if="error" :message="error" @retry="load" />
    <template v-else-if="data">
      <div v-if="data.summary.totalListings === 0" class="notice notice--info" role="status">
        По выбранным фильтрам объявлений нет. Измените условия среза и пересчитайте исследование.
      </div>
      <section class="panel cleaning-panel" :class="{ 'cleaning-panel--off': !data.cleaning.applied }">
        <div class="cleaning-summary">
          <div class="cleaning-icon"><CheckCircle2 v-if="data.cleaning.applied" :size="25" /><FilterX v-else :size="25" /></div>
          <div><span class="section-kicker">Контроль датасета</span><h3>{{ data.cleaning.applied ? 'Аналитическая очистка включена' : 'Очистка отключена' }}</h3><p>Исходных: {{ formatInteger(data.cleaning.sourceListings) }} · включено: {{ formatInteger(data.cleaning.includedListings) }} · исключено: {{ formatInteger(data.cleaning.excludedListings) }}</p></div>
        </div>
        <div class="cleaning-reasons">
          <span v-for="reason in data.cleaning.reasons.filter((item) => item.count > 0)" :key="reason.code"><strong>{{ formatInteger(reason.count) }}</strong>{{ reason.label }}</span>
          <span v-if="!data.cleaning.reasons.some((item) => item.count > 0)">Проблем по текущим правилам не найдено</span>
        </div>
        <p class="panel__footer">Причины могут пересекаться: одна строка может иметь несколько проблем. Объявления площадью 1 м² исключаются при минимуме {{ formatDecimal(data.cleaning.minimumAreaM2) }} м².</p>
      </section>

      <section v-if="intelligence" class="panel intelligence-panel">
        <div class="panel__header intelligence-header">
          <div>
            <span class="section-kicker">Контроль исследовательского датасета</span>
            <h3>Версии, снимки, дедупликация и качество признаков</h3>
          </div>
          <button class="button button--secondary" type="button" :disabled="rebuilding" @click="rebuildIntelligence">
            <RotateCw :size="16" :class="{ 'spin-icon': rebuilding }" />
            {{ rebuilding ? 'Обновляем…' : 'Пересобрать слой данных' }}
          </button>
        </div>
        <div class="intelligence-grid">
          <div><History :size="18" /><span>Полных снимков</span><strong>{{ formatInteger(intelligence.snapshots) }}</strong></div>
          <div><RefreshCw :size="18" /><span>Событий жизненного цикла</span><strong>{{ formatInteger(intelligence.lifecycleEvents) }}</strong></div>
          <div><Layers3 :size="18" /><span>Физических объектов</span><strong>{{ formatInteger(intelligence.physicalObjects) }}</strong></div>
          <div><Database :size="18" /><span>Групп дублей</span><strong>{{ formatInteger(intelligence.duplicateGroups) }}</strong></div>
          <div><FileCheck2 :size="18" /><span>Строк с ML-признаками</span><strong>{{ formatInteger(intelligence.featureRows) }}</strong></div>
          <div><MapPin :size="18" /><span>Геообогащённых строк</span><strong>{{ formatInteger(intelligence.geoRows) }}</strong></div>
        </div>
        <div v-if="intelligence.latestDatasetProfile" class="dataset-passport">
          <div>
            <span>Паспорт датасета</span>
            <strong>{{ intelligence.latestDatasetProfile.datasetVersion }}</strong>
            <small>Создан {{ formatDate(intelligence.latestDatasetProfile.generatedAt) }}</small>
          </div>
          <div><span>Выборка</span><strong>{{ formatInteger(intelligence.latestDatasetProfile.includedListings) }}</strong><small>из {{ formatInteger(intelligence.latestDatasetProfile.sourceListings) }} строк</small></div>
          <div><span>Исключено очисткой</span><strong>{{ formatInteger(intelligence.latestDatasetProfile.excludedListings) }}</strong><small>правила сохранены в паспорте</small></div>
          <div><span>Drift</span><strong :class="`drift-status drift-status--${intelligence.latestDatasetProfile.driftStatus.toLowerCase()}`">{{ intelligence.latestDatasetProfile.driftStatus }}</strong><small>сравнение с прошлой версией</small></div>
        </div>
        <p v-else class="panel__footer">Паспорт появится после первой пересборки слоя данных.</p>
        <p v-if="rebuildMessage" class="intelligence-message">{{ rebuildMessage }}</p>
      </section>

      <section class="stats-grid eda-stats">
        <StatCard label="Размер выборки" :value="formatInteger(data.summary.totalListings)" :hint="`${formatInteger(data.cleaning.excludedListings)} исключено`" :icon="Database" />
        <StatCard label="Медианная цена" :value="formatMdl(data.summary.medianPriceMdl)" :hint="`Q1 ${formatMdl(data.summary.priceQ1Mdl)} · Q3 ${formatMdl(data.summary.priceQ3Mdl)}`" :icon="WalletCards" tone="blue" />
        <StatCard label="Средняя цена" :value="formatMdl(data.summary.averagePriceMdl)" hint="Чувствительна к выбросам" :icon="BarChart3" tone="amber" />
        <StatCard label="Медианная площадь" :value="`${formatDecimal(data.summary.medianAreaM2)} м²`" :hint="`${formatPercent(areaCoverage)} от исходного среза`" :icon="Ruler" tone="violet" />
        <StatCard label="Медиана за м²" :value="formatMdl(data.summary.medianPricePerM2Mdl)" hint="Единая валюта MDL" :icon="Tags" />
      </section>

      <section class="eda-chart-grid eda-chart-grid--wide">
        <article class="panel">
          <div class="panel__header"><div><span class="section-kicker">Последние 90 дней</span><h3>Новые наблюдения и цена за м²</h3></div><span>По дате первого обнаружения</span></div>
          <MarketTrendChart :points="data.timeSeries" />
          <p class="panel__footer">Это динамика наблюдения платформой по `first_seen_at`, а не подтверждённое время публикации или продажи объекта.</p>
        </article>
        <article class="panel price-change-panel">
          <div class="panel__header"><div><span class="section-kicker">История цен</span><h3>Изменения по тем же ID 999.md</h3></div><History :size="20" /></div>
          <div class="price-change-stats">
            <div><span>Изменяли цену</span><strong>{{ formatInteger(data.priceChanges.changedListings) }}</strong><small>{{ formatPercent(changedShare) }} от объявлений с историей</small></div>
            <div class="trend-down"><TrendingDown :size="18" /><span>Снизили</span><strong>{{ formatInteger(data.priceChanges.decreasedListings) }}</strong><small>Максимум {{ formatPercent(data.priceChanges.largestDecreasePercent) }}</small></div>
            <div class="trend-up"><TrendingUp :size="18" /><span>Повысили</span><strong>{{ formatInteger(data.priceChanges.increasedListings) }}</strong><small>Максимум {{ formatPercent(data.priceChanges.largestIncreasePercent) }}</small></div>
            <div><span>Медианное изменение</span><strong>{{ formatPercent(data.priceChanges.medianChangePercent) }}</strong><small>{{ formatInteger(data.priceChanges.listingsWithHistory) }} объектов с историей</small></div>
          </div>
        </article>
      </section>

      <section class="eda-chart-grid">
        <article class="panel"><div class="panel__header"><div><span class="section-kicker">Распределение</span><h3>Цена в MDL</h3></div><span>До P99: {{ formatMdl(data.summary.priceP99Mdl) }}</span></div><HistogramChart :bins="data.priceHistogram" kind="price" /></article>
        <article class="panel"><div class="panel__header"><div><span class="section-kicker">Распределение</span><h3>Общая площадь</h3></div><span>До P99: {{ formatDecimal(data.summary.areaP99M2) }} м²</span></div><HistogramChart :bins="data.areaHistogram" kind="area" /></article>
      </section>

      <section class="panel">
        <div class="panel__header"><div><span class="section-kicker">Зависимость</span><h3>Цена и площадь</h3></div><span>Детерминированная выборка: {{ formatInteger(data.scatter.length) }} объектов</span></div>
        <PriceAreaScatter :points="data.scatter" />
      </section>

      <section class="panel">
        <div class="panel__header"><div><span class="section-kicker">Heatmap</span><h3>Матрицы связи признаков</h3></div><span>Минимальный размер пары n={{ associationMatrix?.minimumSampleSize || data.correlations.minimumSampleSize }}</span></div>
        <div class="association-toolbar">
          <div class="segment-toggle">
            <button type="button" :class="{ active: associationMethod === 'pearson' }" @click="associationMethod = 'pearson'">Пирсон</button>
            <button type="button" :class="{ active: associationMethod === 'spearman' }" @click="associationMethod = 'spearman'">Спирмен</button>
            <button type="button" :class="{ active: associationMethod === 'categorical' }" @click="associationMethod = 'categorical'">Cramér’s V</button>
          </div>
          <span v-if="associations">Детерминированная выборка: {{ formatInteger(associations.sampleSize) }} строк</span>
        </div>
        <CorrelationHeatmap v-if="associationMatrix" :matrix="associationMatrix" />
        <div v-if="associations" class="target-associations">
          <div class="panel__header"><div><span class="section-kicker">Отбор признаков</span><h3>Связь с целевой переменной «цена за м²»</h3></div><span>MI учитывает нелинейные зависимости</span></div>
          <div class="table-scroll">
            <table class="data-table association-table">
              <thead><tr>
                <SortableHeader label="Признак" :direction="associationSortDirection('feature')" @sort="sortAssociationsBy('feature')" />
                <SortableHeader label="Тип" :direction="associationSortDirection('type')" @sort="sortAssociationsBy('type')" />
                <SortableHeader label="Mutual information" :direction="associationSortDirection('mutualInformation')" @sort="sortAssociationsBy('mutualInformation')" />
                <SortableHeader label="Пирсон" :direction="associationSortDirection('pearson')" @sort="sortAssociationsBy('pearson')" />
                <SortableHeader label="Спирмен" :direction="associationSortDirection('spearman')" @sort="sortAssociationsBy('spearman')" />
                <SortableHeader label="n" :direction="associationSortDirection('sampleSize')" @sort="sortAssociationsBy('sampleSize')" />
              </tr></thead>
              <tbody>
                <tr v-for="item in sortedAssociations" :key="item.code">
                  <td><strong>{{ item.label }}</strong><small>{{ item.code }}</small></td>
                  <td>{{ item.featureType === 'NUMERIC' ? 'Числовой' : 'Категориальный' }}</td>
                  <td><strong>{{ formatDecimal(item.mutualInformation) }}</strong></td>
                  <td>{{ formatDecimal(item.pearson) }}</td>
                  <td>{{ formatDecimal(item.spearman) }}</td>
                  <td>{{ formatInteger(item.sampleSize) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
        <p class="panel__footer">Пирсон показывает линейную связь, Спирмен — монотонную, Cramér’s V — связь категориальных признаков. Корреляция не доказывает причинность; пустая ячейка означает недостаточный размер пары.</p>
      </section>

      <section class="eda-chart-grid">
        <article class="panel">
          <div class="panel__header"><div><span class="section-kicker">Сравнение сегментов</span><h3>Распределение цены за м²</h3></div><div class="segment-toggle"><button type="button" :class="{ active: boxPlotDimension === 'rooms' }" @click="boxPlotDimension = 'rooms'">Комнаты</button><button type="button" :class="{ active: boxPlotDimension === 'region' }" @click="boxPlotDimension = 'region'">Регионы</button></div></div>
          <BoxPlotChart :groups="boxPlotGroups" :label-kind="boxPlotDimension" />
          <p class="panel__footer">Коробка показывает Q1–Q3, линия — медиану, «усы» ограничены правилом 1,5×IQR.</p>
        </article>
        <article class="panel"><div class="panel__header"><div><span class="section-kicker">География · аналитический срез</span><h3>Распределение цены по координатам</h3></div><span>{{ formatInteger(data.geoPoints.length) }} точек</span></div><GeoMapChart :points="data.geoPoints" /><p class="panel__footer">Это график широты и долготы ограниченного очищенного среза, а не полная карта. Полная интерактивная карта доступна в разделе «Карта объявлений».</p></article>
      </section>

      <section class="eda-chart-grid">
        <article class="panel"><div class="panel__header"><div><span class="section-kicker">География</span><h3>Медианная цена по регионам</h3></div></div><GroupBarChart :groups="data.byRegion" label-kind="region" /></article>
        <article class="panel"><div class="panel__header"><div><span class="section-kicker">Сегменты</span><h3>Медиана за м² по комнатам</h3></div></div><GroupBarChart :groups="data.byRooms" metric="medianPricePerM2Mdl" /></article>
      </section>

      <section class="eda-bottom-grid">
        <article class="panel">
          <div class="panel__header"><div><span class="section-kicker">Готовность к ML</span><h3>Покрытие исходного среза</h3></div><span>{{ formatPercent(priceCoverage) }} с ценой</span></div>
          <div class="completeness-list">
            <div v-for="field in data.completeness" :key="field.field" class="completeness-row">
              <div><strong>{{ fieldLabels[field.field] || field.field }}</strong><span>{{ formatInteger(field.present) }} из {{ formatInteger(data.cleaning.sourceListings) }}</span></div>
              <div class="coverage"><span :style="{ width: `${field.coveragePercent}%` }" /></div>
              <strong>{{ formatPercent(field.coveragePercent) }}</strong>
            </div>
          </div>
        </article>

        <article class="panel">
          <div class="panel__header"><div><span class="section-kicker">IQR-метод</span><h3>Наиболее сильные выбросы цены за м²</h3></div><span>Проверять, не удалять автоматически</span></div>
          <div class="table-scroll">
            <table class="data-table eda-outliers"><thead><tr>
              <SortableHeader label="Объявление" :direction="outlierSortDirection('listing')" @sort="sortOutliersBy('listing')" />
              <SortableHeader label="Тип" :direction="outlierSortDirection('type')" @sort="sortOutliersBy('type')" />
              <SortableHeader label="Площадь" :direction="outlierSortDirection('area')" @sort="sortOutliersBy('area')" />
              <SortableHeader label="Цена за м²" :direction="outlierSortDirection('pricePerM2')" @sort="sortOutliersBy('pricePerM2')" />
              <SortableHeader label="Отклонение от медианы" :direction="outlierSortDirection('deviation')" @sort="sortOutliersBy('deviation')" />
            </tr></thead><tbody>
              <tr v-for="item in sortedOutliers" :key="item.id" class="clickable-row" @click="$router.push(`/listings/${item.id}`)">
                <td><strong>{{ item.title || item.sourceListingId }}</strong><small>999.md · {{ item.sourceListingId }}</small></td>
                <td>{{ propertyLabel(item.propertyType) }}<small>{{ offerLabel(item.offerType) }}</small></td>
                <td>{{ formatDecimal(item.areaM2) }} м²</td>
                <td><strong>{{ formatMdl(item.pricePerM2Mdl) }}</strong></td>
                <td>{{ formatMdl(item.deviationMdl) }}</td>
              </tr>
              <tr v-if="!data.outliers.length"><td colspan="5" class="empty-cell">IQR-выбросы не обнаружены</td></tr>
            </tbody></table>
          </div>
        </article>
      </section>
    </template>
  </div>
</template>

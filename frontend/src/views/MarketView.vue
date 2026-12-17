<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { RefreshCw } from '@lucide/vue'
import { api } from '../api/client'
import type { MarketLocationStat, MarketOverview, MarketSeries } from '../api/types'
import ErrorPanel from '../components/ErrorPanel.vue'
import LoadingPanel from '../components/LoadingPanel.vue'
import LocationBarChart from '../components/LocationBarChart.vue'
import QualityIndexChart from '../components/QualityIndexChart.vue'
import SortableHeader from '../components/SortableHeader.vue'
import WeeklyMedianChart from '../components/WeeklyMedianChart.vue'
import { formatDate, formatDecimal, formatInteger } from '../utils/format'
import { useSortableRows } from '../utils/sortableTable'

const data = ref<MarketOverview | null>(null)
const loading = ref(true)
const error = ref('')
const filters = reactive({ propertyType: 'APARTMENT', offerType: 'SALE', currency: 'EUR' })
const metric = ref<'medianPrice' | 'medianPricePerM2'>('medianPricePerM2')
const basis = ref<'newListings' | 'activeListings'>('newListings')
const selectedIndex = ref<string[]>([])
const selectedDistricts = ref<string[]>([])
const selectedCities = ref<string[]>([])

const currencySign = computed(() => (data.value?.currency === 'MDL' ? 'MDL' : '€'))
const unit = computed(() => (metric.value === 'medianPrice' ? currencySign.value : `${currencySign.value}/м²`))
const metricLabel = computed(() => (metric.value === 'medianPrice' ? 'Медианная цена' : 'Медианная цена за м²'))

const byKind = (kind: MarketLocationStat['kind']) => data.value?.locations.filter((item) => item.kind === kind) || []
const all = computed(() => byKind('ALL')[0])
const municipality = computed(() => byKind('MUNICIPALITY')[0])
const cities = computed(() => byKind('CITY'))
const districts = computed(() => byKind('DISTRICT'))
const chisinauCity = computed(() => cities.value.find((item) => item.key === 'Кишинёв'))

/** Small samples (a handful of new-build projects) should not top the ranking; they stay in the tables. */
const MIN_BAR_LISTINGS = 50
/** A weekly line is drawn only where a typical week has this many listings; below it the median jumps ±30%. */
const MIN_TREND_WEEKLY = 30

const bars = (items: MarketLocationStat[], highlight: (item: MarketLocationStat) => boolean) =>
  [...items]
    .filter((item) => item[metric.value] !== null && item.listings >= MIN_BAR_LISTINGS)
    .sort((left, right) => (right[metric.value] || 0) - (left[metric.value] || 0))
    .map((item) => ({ label: `${item.label} (${formatInteger(item.listings)})`, value: item[metric.value], listings: item.listings, highlight: highlight(item) }))
const cityBars = computed(() => bars([...(municipality.value ? [municipality.value] : []), ...cities.value],
  (item) => item.kind === 'MUNICIPALITY'))
const districtBars = computed(() => bars([...(chisinauCity.value ? [{ ...chisinauCity.value, label: 'Кишинёв — весь город' }] : []), ...districts.value],
  (item) => item.kind === 'CITY'))

const tableColumns = {
  place: (item: MarketLocationStat) => item.label,
  listings: (item: MarketLocationStat) => item.listings,
  price: (item: MarketLocationStat) => item.medianPrice,
  perM2: (item: MarketLocationStat) => item.medianPricePerM2,
}
const cityTable = useSortableRows(() => [...(all.value ? [all.value] : []), ...(municipality.value ? [municipality.value] : []), ...cities.value],
  tableColumns, 'listings', 'desc')
const districtTable = useSortableRows(() => districts.value, tableColumns, 'listings', 'desc')

const seriesFor = (kind: MarketSeries['kind'], key: string) => data.value?.series.find((item) => item.kind === kind && item.key === key)
const line = (series: MarketSeries | undefined, label?: string) =>
  series ? [{ label: label || series.label, points: series[basis.value] }] : []
const overviewLines = computed(() => [
  ...line(seriesFor('ALL', 'all')),
  ...line(seriesFor('MUNICIPALITY', 'chisinau')),
  ...line(seriesFor('CITY', 'Кишинёв'), 'Кишинёв (город)'),
])
const districtLines = computed(() => selectedDistricts.value.filter((key) => trendable('DISTRICT', key)).flatMap((key) => line(seriesFor('DISTRICT', key))))
const cityLines = computed(() => selectedCities.value.filter((key) => trendable('CITY', key)).flatMap((key) => line(seriesFor('CITY', key))))

function typicalWeek(series: MarketSeries | undefined) {
  const counts = (series?.[basis.value] || []).filter((point) => !point.partial).map((point) => point.listings).sort((a, b) => a - b)
  return counts.length ? counts[Math.floor(counts.length / 2)] : 0
}
const trendable = (kind: MarketSeries['kind'], key: string) => typicalWeek(seriesFor(kind, key)) >= MIN_TREND_WEEKLY
const trendDistricts = computed(() => districts.value.filter((item) => trendable('DISTRICT', item.key)))
const trendCities = computed(() => cities.value.filter((item) => item.key !== 'Кишинёв' && trendable('CITY', item.key)))
const hiddenCities = computed(() => cities.value.length - 1 - trendCities.value.length)

/** Weeks with under a quarter of the usual new listings point to a collection gap, not a market event. */
const gapWeeks = computed(() => {
  const points = (seriesFor('ALL', 'all')?.newListings || []).filter((point) => !point.partial)
  const counts = points.map((point) => point.listings).sort((a, b) => a - b)
  const typical = counts.length ? counts[Math.floor(counts.length / 2)] : 0
  return points.filter((point) => point.listings < typical / 4).map((point) => point.week)
})

const indexKey = (item: { kind: string; key: string }) => `${item.kind}|${item.key}`
const indexOptions = computed(() => (data.value?.series || []).filter((item) => item.qualityIndex.length)
  .map((item) => ({ id: indexKey(item), label: item.kind === 'CITY' && item.key === 'Кишинёв' ? 'Кишинёв (город)' : item.label, series: item })))
const indexLines = computed(() => indexOptions.value.filter((item) => selectedIndex.value.includes(item.id))
  .map((item) => ({ label: item.label, points: item.series.qualityIndex })))
const latestIndex = computed(() => {
  const points = seriesFor('ALL', 'all')?.qualityIndex.filter((point) => !point.partial) || []
  return points[points.length - 1]
})

function toggle(list: string[], key: string) {
  const index = list.indexOf(key)
  if (index >= 0) list.splice(index, 1)
  else list.push(key)
}

// A slow first computation (several seconds) can finish after a later filter change; only the latest request wins.
let requestId = 0

async function load() {
  const current = ++requestId
  loading.value = true
  error.value = ''
  try {
    const result = await api.marketOverview({ ...filters })
    if (current !== requestId) return
    data.value = result
    selectedDistricts.value = districts.value.slice(0, 6).map((item) => item.key)
    selectedCities.value = cities.value.filter((item) => item.key !== 'Кишинёв').map((item) => item.key)
    selectedIndex.value = ['ALL|all', 'MUNICIPALITY|chisinau', 'CITY|Кишинёв'].filter((id) => indexOptions.value.some((item) => item.id === id))
  } catch (cause) {
    if (current !== requestId) return
    error.value = cause instanceof Error ? cause.message : 'Не удалось загрузить аналитику рынка'
  } finally {
    if (current === requestId) loading.value = false
  }
}

watch(() => ({ ...filters }), load)
onMounted(load)
</script>

<template>
  <div class="page-stack">
    <section class="panel eda-intro">
      <div>
        <span class="section-kicker">Цены предложения</span>
        <h2>Медианные цены по городам и районам Кишинёва и их динамика</h2>
        <p>Медиана устойчива к единичным выбросам. Это цены в объявлениях, а не цены сделок. Фильтры правдоподобия цены и цены за м² применяются в EUR до расчёта.</p>
      </div>
    </section>

    <section class="panel eda-filters">
      <div class="panel__header"><div><span class="section-kicker">Срез данных</span><h3>Сегмент рынка</h3></div></div>
      <form class="market-filter-grid" @submit.prevent="load">
        <label class="field"><span>Недвижимость</span><select v-model="filters.propertyType"><option value="APARTMENT">Квартиры</option><option value="HOUSE">Дома</option></select></label>
        <label class="field"><span>Предложение</span><select v-model="filters.offerType"><option value="SALE">Продажа</option><option value="RENT_MONTHLY">Аренда помесячно</option><option value="RENT_DAILY">Аренда посуточно</option></select></label>
        <label class="field"><span>Валюта</span><select v-model="filters.currency"><option value="EUR">EUR</option><option value="MDL">MDL</option></select></label>
        <label class="field"><span>Показатель</span><select v-model="metric"><option value="medianPricePerM2">Медиана за м²</option><option value="medianPrice">Медианная цена</option></select></label>
        <button class="button button--secondary" type="submit" :disabled="loading"><RefreshCw :size="16" /> Обновить</button>
      </form>
    </section>

    <LoadingPanel v-if="loading" text="Считаем медианы и недельные ряды…" />
    <ErrorPanel v-else-if="error" :message="error" @retry="load" />
    <template v-else-if="data">
      <div class="notice notice--info" role="status">
        Сейчас на рынке: {{ formatInteger(all?.listings) }} объявлений по всей Молдове, из них {{ formatInteger(municipality?.listings) }} в муниципии Кишинёв.
        Данные до {{ formatDate(data.dataUntil) }}. В таблицах места с {{ data.minimumLocationListings }}+ активными объявлениями, на столбцах — с {{ MIN_BAR_LISTINGS }}+ (число в скобках). Недельные ряды — с {{ formatDate(data.seriesStart, false) }}: раньше шли первичный и догоняющий обходы.
      </div>

      <div class="market-grid">
        <section class="panel">
          <div class="panel__header"><div><span class="section-kicker">Активные объявления</span><h3>{{ metricLabel }} по населённым пунктам</h3></div><span>Зелёным — муниципий Кишинёв · в скобках — объявлений</span></div>
          <LocationBarChart :bars="cityBars" :unit="unit" />
        </section>
        <section class="panel">
          <div class="panel__header"><div><span class="section-kicker">Активные объявления</span><h3>{{ metricLabel }}: Кишинёв по районам</h3></div><span>Зелёным — весь город · в скобках — объявлений</span></div>
          <LocationBarChart :bars="districtBars" :unit="unit" />
        </section>
      </div>

      <div class="market-grid">
        <section class="panel">
          <div class="panel__header"><div><span class="section-kicker">Таблица</span><h3>Населённые пункты</h3></div></div>
          <div class="table-scroll">
            <table class="data-table">
              <thead><tr>
                <SortableHeader label="Место" :direction="cityTable.directionFor('place')" @sort="cityTable.sortBy('place')" />
                <SortableHeader label="Объявлений" :direction="cityTable.directionFor('listings')" @sort="cityTable.sortBy('listings')" />
                <SortableHeader :label="`Медиана, ${currencySign}`" :direction="cityTable.directionFor('price')" @sort="cityTable.sortBy('price')" />
                <SortableHeader :label="`За м², ${currencySign}`" :direction="cityTable.directionFor('perM2')" @sort="cityTable.sortBy('perM2')" />
              </tr></thead>
              <tbody>
                <tr v-for="item in cityTable.rows.value" :key="item.kind + item.key">
                  <td><strong>{{ item.label }}</strong></td>
                  <td>{{ formatInteger(item.listings) }}</td>
                  <td>{{ formatInteger(item.medianPrice) }}</td>
                  <td>{{ formatDecimal(item.medianPricePerM2) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
        <section class="panel">
          <div class="panel__header"><div><span class="section-kicker">Таблица</span><h3>Районы Кишинёва</h3></div></div>
          <div class="table-scroll">
            <table class="data-table">
              <thead><tr>
                <SortableHeader label="Район" :direction="districtTable.directionFor('place')" @sort="districtTable.sortBy('place')" />
                <SortableHeader label="Объявлений" :direction="districtTable.directionFor('listings')" @sort="districtTable.sortBy('listings')" />
                <SortableHeader :label="`Медиана, ${currencySign}`" :direction="districtTable.directionFor('price')" @sort="districtTable.sortBy('price')" />
                <SortableHeader :label="`За м², ${currencySign}`" :direction="districtTable.directionFor('perM2')" @sort="districtTable.sortBy('perM2')" />
              </tr></thead>
              <tbody>
                <tr v-for="item in districtTable.rows.value" :key="item.key">
                  <td><strong>{{ item.label }}</strong></td>
                  <td>{{ formatInteger(item.listings) }}</td>
                  <td>{{ formatInteger(item.medianPrice) }}</td>
                  <td>{{ formatDecimal(item.medianPricePerM2) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
      </div>

      <section class="panel">
        <div class="panel__header">
          <div><span class="section-kicker">Тренд рынка</span><h3>Индекс цен с поправкой на качество</h3></div>
          <span v-if="latestIndex">Молдова: {{ formatDecimal(latestIndex.index) }} на {{ formatDate(latestIndex.week, false) }}</span>
        </div>
        <p class="market-note">
          Первая неделя = 100. Индекс сравнивает новые объявления одинакового качества: учитывает площадь, комнаты, этаж, тип дома, состояние и район,
          поэтому смена состава рынка (больше новостроек, дешёвые квартиры уходят быстрее) не выдаётся за рост цен. Тень — 90% интервал.
          Считается для мест, где с {{ formatDate(data.seriesStart, false) }} набралось 300+ новых объявлений.
        </p>
        <div class="chip-row" role="group" aria-label="Места в индексе">
          <button v-for="item in indexOptions" :key="item.id" type="button" class="chip-toggle" :class="{ active: selectedIndex.includes(item.id) }"
                  :aria-pressed="selectedIndex.includes(item.id)" @click="toggle(selectedIndex, item.id)">{{ item.label }}</button>
        </div>
        <QualityIndexChart :lines="indexLines" />
      </section>

      <section class="panel">
        <div class="panel__header">
          <div><span class="section-kicker">Динамика по неделям</span><h3>Медианы во времени</h3></div>
          <div class="segmented" role="group" aria-label="База расчёта">
            <button type="button" :class="{ active: basis === 'newListings' }" :aria-pressed="basis === 'newListings'" @click="basis = 'newListings'">Новые объявления</button>
            <button type="button" :class="{ active: basis === 'activeListings' }" :aria-pressed="basis === 'activeListings'" @click="basis = 'activeListings'">Все на рынке</button>
          </div>
        </div>
        <p class="market-note">
          <template v-if="basis === 'activeListings'">«Все на рынке» — объявления, активные на конец недели, с ценой из истории цен на эту дату. Показывает, сколько стоит то, что продаётся.</template>
          <template v-else>«Новые объявления» — медиана объявлений, впервые появившихся за неделю.</template>
          Пунктир и ромб — неделя ещё не завершена. Медиана не учитывает изменение состава: если дешёвые квартиры продаются быстрее или выходит много новостроек,
          медиана растёт без реального подорожания. Для вывода о тренде смотрите индекс выше.
        </p>
        <WeeklyMedianChart :lines="overviewLines" :metric="metric" :unit="unit" />
      </section>

      <section class="panel">
        <div class="panel__header"><div><span class="section-kicker">Динамика по неделям</span><h3>{{ metricLabel }}: районы Кишинёва</h3></div></div>
        <p class="market-note">Только районы, где в типичную неделю {{ MIN_TREND_WEEKLY }}+ объявлений.</p>
        <div class="chip-row" role="group" aria-label="Районы на графике">
          <button v-for="item in trendDistricts" :key="item.key" type="button" class="chip-toggle" :class="{ active: selectedDistricts.includes(item.key) }"
                  :aria-pressed="selectedDistricts.includes(item.key)" @click="toggle(selectedDistricts, item.key)">{{ item.label }}</button>
        </div>
        <WeeklyMedianChart :lines="districtLines" :metric="metric" :unit="unit" />
      </section>

      <section class="panel">
        <div class="panel__header"><div><span class="section-kicker">Динамика по неделям</span><h3>{{ metricLabel }}: населённые пункты</h3></div></div>
        <p class="market-note">
          Только места, где в типичную неделю {{ MIN_TREND_WEEKLY }}+ объявлений<template v-if="hiddenCities > 0">; ещё {{ hiddenCities }} мест — только в таблице выше, их недельная медиана слишком шумная</template>.
        </p>
        <div class="chip-row" role="group" aria-label="Населённые пункты на графике">
          <button v-for="item in trendCities" :key="item.key" type="button" class="chip-toggle" :class="{ active: selectedCities.includes(item.key) }"
                  :aria-pressed="selectedCities.includes(item.key)" @click="toggle(selectedCities, item.key)">{{ item.label }}</button>
        </div>
        <WeeklyMedianChart :lines="cityLines" :metric="metric" :unit="unit" />
      </section>

      <section class="panel">
        <div class="panel__header"><div><span class="section-kicker">Объём рынка</span><h3>Количество объявлений по неделям</h3></div><span>{{ basis === 'activeListings' ? 'Активных на конец недели' : 'Новых за неделю' }}</span></div>
        <p v-if="gapWeeks.length" class="market-note">
          Провал на неделе {{ gapWeeks.map((week) => formatDate(week, false)).join(', ') }} — вероятный пропуск сбора: новых объявлений меньше четверти обычного.
          Это не падение рынка; медианы и индекс за такую неделю менее надёжны.
        </p>
        <WeeklyMedianChart :lines="overviewLines" metric="listings" unit="" />
      </section>
    </template>
  </div>
</template>

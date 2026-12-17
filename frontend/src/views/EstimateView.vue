<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Eye, ExternalLink, Search, SlidersHorizontal } from '@lucide/vue'
import { api } from '../api/client'
import type { EstimateComparable, EstimateOptions, EstimateResult, VerdictLevel } from '../api/types'
import PointPicker from '../components/PointPicker.vue'
import SortableHeader from '../components/SortableHeader.vue'
import { formatDate, formatInteger } from '../utils/format'
import { useSortableRows } from '../utils/sortableTable'

const route = useRoute()
const router = useRouter()
const mode = ref<'url' | 'manual'>(route.query.mode === 'manual' ? 'manual' : 'url')
const url = ref(typeof route.query.url === 'string' ? route.query.url : '')
const result = ref<EstimateResult | null>(null)
const loading = ref(false)
const error = ref('')
const options = ref<EstimateOptions | null>(null)
const manual = reactive({
  segment: 'P02_APARTMENT_SALE', area: null as number | null, rooms: null as number | null, floor: null as number | null,
  floorsTotal: null as number | null, landArea: null as number | null, location: '', latitude: null as number | null,
  longitude: null as number | null, condition: '', housingStock: '', buildingType: '', askingPrice: null as number | null,
  pointFromDistrict: false, gas: '', water: '', sewerage: '',
})
const filter = ref<'all' | 'cheaper' | 'condition'>('all')
const watching = ref(false)
const watchBusy = ref(false)

async function watchListing() {
  if (!result.value?.listing) return
  watchBusy.value = true
  try {
    await api.watch({ listingId: result.value.listing.id })
    watching.value = true
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : 'Не удалось добавить в отслеживаемые'
  } finally {
    watchBusy.value = false
  }
}

const VERDICT_STYLE: Record<VerdictLevel, { bg: string; ink: string }> = {
  MUCH_BELOW: { bg: '#2f5fb8', ink: '#fff' },
  BELOW: { bg: '#dde7f7', ink: '#1f4a99' },
  FAIR: { bg: '#137a62', ink: '#fff' },
  ABOVE: { bg: '#fbe6d6', ink: '#8a3d0e' },
  MUCH_ABOVE: { bg: '#a34a12', ink: '#fff' },
  CONFLICT: { bg: '#e7ece9', ink: '#18302b' },
}
const CONFIDENCE_LABEL = { HIGH: 'высокая', MEDIUM: 'средняя', LOW: 'низкая' } as const

const unit = computed(() => result.value?.segment.priceUnit || '€')
const money = (value: number | null | undefined, suffix = unit.value) =>
  value === null || value === undefined ? '—' : `${formatInteger(Math.round(value))} ${suffix}`
const perM2 = (value: number | null | undefined) => (value === null || value === undefined ? '—' : `${formatInteger(Math.round(value))} €/м²`)
const humanize = (value: string | null | undefined) => {
  if (!value) return '—'
  const text = value.replace(/_/g, ' ')
  return text.charAt(0).toUpperCase() + text.slice(1)
}
// Source data mixes Latin look-alike letters into Cyrillic values ("Eвроремонт"); list each value once, keeping the
// most frequent spelling (options arrive by frequency), which is also the one the model saw most.
const LOOKALIKES: Record<string, string> = { A: 'А', B: 'В', C: 'С', E: 'Е', H: 'Н', K: 'К', M: 'М', O: 'О', P: 'Р', T: 'Т', X: 'Х', a: 'а', c: 'с', e: 'е', o: 'о', p: 'р', x: 'х' }
function distinctValues(values: string[] | undefined) {
  const seen = new Set<string>()
  return (values || []).filter((value) => {
    const key = value.replace(/[ABCEHKMOPTXacepox]/g, (letter) => LOOKALIKES[letter]).toLowerCase()
    if (seen.has(key)) return false
    seen.add(key)
    return true
  })
}
const conditionOptions = computed(() => distinctValues(options.value?.conditions))
const housingStockOptions = computed(() => distinctValues(options.value?.housingStocks))
const buildingTypeOptions = computed(() => distinctValues(options.value?.buildingTypes))
const isHouse = computed(() => (result.value?.segment.key || manual.segment).includes('HOUSE'))

const listing = computed(() => result.value?.listing || null)
const asking = computed(() => listing.value?.askingPriceEur ?? (mode.value === 'manual' ? manual.askingPrice : null) ?? null)
const area = computed(() => listing.value?.totalAreaM2 ?? manual.area ?? null)
const askingPerM2 = computed(() => (asking.value && area.value ? asking.value / area.value : null))

// Scale from 60% to 140% of the estimate: much below < 80% < below < 90% < market < 110% < above < 120% < much above.
const ZONES = [
  { label: 'заметно ниже', note: '−20% и ниже', width: 25, color: '#2f5fb8' },
  { label: 'немного ниже', note: '−10…20%', width: 12.5, color: '#b9cbeb' },
  { label: 'в рынке', note: '±10%', width: 25, color: '#9fd6c4' },
  { label: 'немного выше', note: '+10…20%', width: 12.5, color: '#f0c8a8' },
  { label: 'заметно выше', note: '+20% и выше', width: 25, color: '#a34a12' },
]
const pricePct = computed(() => {
  if (!result.value || !asking.value) return null
  const ratio = asking.value / result.value.estimate.estimateEur
  return Math.min(99, Math.max(1, ((ratio - 0.6) / 0.8) * 100))
})
const verdictStyle = computed(() => (result.value?.verdict ? VERDICT_STYLE[result.value.verdict.level] : VERDICT_STYLE.FAIR))
const diffText = computed(() => {
  const verdict = result.value?.verdict
  if (!verdict) return ''
  const value = Math.abs(verdict.diffPct).toFixed(1).replace('.', ',')
  return `на ${value}% ${verdict.diffPct < 0 ? 'ниже' : 'выше'} оценки модели`
})
const rank = computed(() => (result.value?.shareCheaperPct === null || result.value?.shareCheaperPct === undefined
  ? null : Math.round(result.value.shareCheaperPct)))

const comparableRows = computed(() => {
  const rows = result.value?.comparables || []
  if (filter.value === 'cheaper' && askingPerM2.value) return rows.filter((row) => row.pricePerM2Eur < askingPerM2.value!)
  if (filter.value === 'condition' && listing.value?.condition) {
    return rows.filter((row) => (row.condition || '').toLowerCase() === listing.value!.condition!.toLowerCase())
  }
  return rows
})
const comparablesTable = useSortableRows<EstimateComparable>(() => comparableRows.value, {
  distance: (row) => row.distanceKm,
  area: (row) => row.totalAreaM2,
  price: (row) => row.priceEur,
  perM2: (row) => row.pricePerM2Eur,
  condition: (row) => (row.condition ? humanize(row.condition) : null),
  seen: (row) => row.firstSeenAt,
}, 'distance', 'asc')
const comparableDiff = (row: EstimateComparable) => (askingPerM2.value ? (row.pricePerM2Eur / askingPerM2.value - 1) * 100 : null)
const distanceText = (km: number) => (km < 1 ? `${formatInteger(Math.round((km * 1000) / 10) * 10)} м` : `${km.toFixed(1).replace('.', ',')} км`)

const locationOptions = computed(() => (options.value?.locations || []).map((place, index) => ({
  id: String(index), place,
  label: `${place.city}${place.district ? ` — ${place.district}` : ''} · ${formatInteger(place.listings)}`,
})))

const hasHistory = computed(() => (result.value?.objectHistory.length || 0) > 1)
const priceChanges = computed(() => result.value?.priceHistory || [])

async function checkUrl() {
  if (!url.value.trim()) return
  router.replace({ query: { url: url.value.trim() } })
  await run(() => api.estimateByUrl(url.value.trim()))
}

async function checkManual() {
  const place = locationOptions.value.find((option) => option.id === manual.location)?.place
  const features: Record<string, string | number | null> = {
    total_area_m2: manual.area, rooms: manual.rooms, floor: manual.floor, floors_total: manual.floorsTotal,
    land_area_m2: isHouse.value ? manual.landArea : null, latitude: manual.latitude, longitude: manual.longitude,
    region: place?.region ?? null, city: place?.city ?? null, district: place?.district ?? null,
    renovation_level: manual.condition || null, housing_stock: manual.housingStock || null, building_type: manual.buildingType || null,
    gas_supply: isHouse.value ? manual.gas || null : null, water_supply_type: isHouse.value ? manual.water || null : null,
    sewerage_type: isHouse.value ? manual.sewerage || null : null,
  }
  await run(() => api.estimateManual({ segment: manual.segment, features, askingPriceEur: manual.askingPrice }))
}

async function run(call: () => Promise<EstimateResult>) {
  loading.value = true
  error.value = ''
  filter.value = 'all'
  try {
    result.value = await call()
    const id = result.value.listing?.id
    watching.value = id !== undefined && (await api.watchlist().catch(() => [])).some((item) => item.listingId === id)
  } catch (cause) {
    result.value = null
    error.value = cause instanceof Error ? cause.message : 'Не удалось получить оценку'
  } finally {
    loading.value = false
  }
}

async function loadOptions() {
  try {
    options.value = await api.estimateOptions(manual.segment)
  } catch {
    options.value = null
  }
}

function pickLocation() {
  const place = locationOptions.value.find((option) => option.id === manual.location)?.place
  if (!place) return
  manual.latitude = place.latitude
  manual.longitude = place.longitude
  manual.pointFromDistrict = true
}

function pickPoint(lat: number, lon: number) {
  manual.latitude = lat
  manual.longitude = lon
  manual.pointFromDistrict = false
}

function switchMode(next: 'url' | 'manual') {
  mode.value = next
  result.value = null
  error.value = ''
  if (next === 'manual' && !options.value) loadOptions()
}

watch(() => manual.segment, () => {
  manual.location = ''
  loadOptions()
})

onMounted(() => {
  if (mode.value === 'manual') loadOptions()
  else if (url.value) checkUrl()
})
</script>

<template>
  <div class="page-stack">
    <section class="panel eda-intro">
      <div>
        <span class="section-kicker">Модель цены P-02 · квартиры и дома, продажа и аренда</span>
        <h2>Проверка цены</h2>
        <p>
          Вставьте ссылку на объявление 999.md или введите параметры вручную. Сравним цену с оценкой модели и с похожими
          объявлениями рядом. Это цены предложения, а не сделок.
        </p>
      </div>
    </section>

    <div class="segment-tabs" role="group" aria-label="Способ проверки">
      <button type="button" class="segment-tab" :aria-pressed="mode === 'url'" @click="switchMode('url')">
        <strong>По ссылке</strong><small>любое объявление 999.md</small>
      </button>
      <button type="button" class="segment-tab" :aria-pressed="mode === 'manual'" @click="switchMode('manual')">
        <strong>Ввести вручную</strong><small>площадь, комнаты, место на карте</small>
      </button>
    </div>

    <form v-if="mode === 'url'" class="panel estimate-form" @submit.prevent="checkUrl">
      <label class="field estimate-form__url">
        <span>Ссылка на объявление или его номер</span>
        <input v-model="url" type="text" inputmode="url" placeholder="https://999.md/ru/106151048" autocomplete="off">
      </label>
      <button class="button button--primary" type="submit" :disabled="loading || !url.trim()"><Search :size="16" /> Проверить цену</button>
      <span class="panel__hint">Продажа квартир и домов, аренда квартир помесячно. Если объявления ещё нет в нашей базе, загрузим его с 999.md.</span>
    </form>

    <form v-else class="panel estimate-manual" @submit.prevent="checkManual">
      <label class="field"><span>Что оцениваем</span>
        <select v-model="manual.segment">
          <option v-for="segment in options?.segments || []" :key="segment.key" :value="segment.key">{{ segment.label }}</option>
          <option v-if="!options" value="P02_APARTMENT_SALE">Продажа квартир</option>
        </select>
      </label>
      <label class="field"><span>Общая площадь, м² *</span><input v-model.number="manual.area" type="number" min="10" max="1000" step="0.1" required></label>
      <label class="field"><span>Комнат</span><input v-model.number="manual.rooms" type="number" min="1" max="30"></label>
      <label v-if="!manual.segment.includes('HOUSE')" class="field"><span>Этаж</span><input v-model.number="manual.floor" type="number" min="0" max="60"></label>
      <label class="field"><span>{{ manual.segment.includes('HOUSE') ? 'Этажей в доме' : 'Этажей в здании' }}</span><input v-model.number="manual.floorsTotal" type="number" min="1" max="60"></label>
      <label v-if="manual.segment.includes('HOUSE')" class="field"><span>Участок, м²</span><input v-model.number="manual.landArea" type="number" min="0" step="10"></label>
      <label class="field field--wide"><span>Населённый пункт и район</span>
        <select v-model="manual.location" @change="pickLocation">
          <option value="">— выберите —</option>
          <option v-for="option in locationOptions" :key="option.id" :value="option.id">{{ option.label }}</option>
        </select>
      </label>
      <label class="field"><span>Ремонт</span>
        <select v-model="manual.condition"><option value="">не важно</option>
          <option v-for="value in conditionOptions" :key="value" :value="value">{{ humanize(value) }}</option></select>
      </label>
      <label class="field"><span>Жилой фонд</span>
        <select v-model="manual.housingStock"><option value="">не важно</option>
          <option v-for="value in housingStockOptions" :key="value" :value="value">{{ humanize(value) }}</option></select>
      </label>
      <label class="field"><span>Тип здания</span>
        <select v-model="manual.buildingType"><option value="">не важно</option>
          <option v-for="value in buildingTypeOptions" :key="value" :value="value">{{ humanize(value) }}</option></select>
      </label>
      <template v-if="manual.segment.includes('HOUSE')">
        <label class="field"><span>Газ</span>
          <select v-model="manual.gas"><option value="">не знаю</option><option>Газифицирован</option><option>Не газифицирован</option></select>
        </label>
        <label class="field"><span>Водопровод</span>
          <select v-model="manual.water"><option value="">не знаю</option><option>Есть водопровод</option><option>Без водопровода</option></select>
        </label>
        <label class="field"><span>Канализация</span>
          <select v-model="manual.sewerage"><option value="">не знаю</option><option>Есть канализация</option><option>Без канализации</option></select>
        </label>
      </template>
      <label class="field"><span>Цена предложения, € (необязательно)</span><input v-model.number="manual.askingPrice" type="number" min="0" step="100"></label>
      <div class="estimate-manual__map">
        <PointPicker :latitude="manual.latitude" :longitude="manual.longitude" @pick="pickPoint" />
        <span class="panel__hint">
          {{ manual.latitude === null ? 'Нажмите на карту, чтобы указать место. Без точки оценка грубее и похожих рядом не будет.'
            : manual.pointFromDistrict ? 'Точка стоит в центре района — нажмите на карту, чтобы уточнить.' : 'Место указано. Можно уточнить новым нажатием.' }}
        </span>
      </div>
      <button class="button button--primary" type="submit" :disabled="loading || !manual.area"><SlidersHorizontal :size="16" /> Оценить</button>
    </form>

    <div v-if="loading" class="notice notice--info" role="status">Считаем оценку…</div>
    <div v-else-if="error" class="notice notice--danger" role="alert">
      {{ error }}
      <button v-if="mode === 'url' && error.includes('вручную')" class="text-button" type="button" @click="switchMode('manual')">Ввести вручную</button>
    </div>

    <template v-if="result && !loading">
      <section class="estimate-grid">
        <article v-if="listing" class="panel estimate-card">
          <div class="estimate-card__head">
            <div>
              <span class="section-kicker">Объявление №{{ listing.sourceListingId }}{{ listing.active ? '' : ' · снято' }}</span>
              <h3>{{ listing.title }}</h3>
            </div>
            <div class="estimate-card__links">
              <button v-if="!watching" class="text-button" type="button" :disabled="watchBusy" @click="watchListing"><Eye :size="13" /> Следить</button>
              <RouterLink v-else class="text-button" to="/watchlist">отслеживается</RouterLink>
              <a :href="listing.url" target="_blank" rel="noreferrer" class="text-button">999.md <ExternalLink :size="13" /></a>
            </div>
          </div>
          <div class="estimate-chips">
            <span v-if="listing.city">{{ listing.city }}{{ listing.district ? `, ${listing.district}` : '' }}</span>
            <span v-if="listing.totalAreaM2">{{ formatInteger(listing.totalAreaM2) }} м²</span>
            <span v-if="listing.rooms">{{ listing.rooms }} комн.</span>
            <span v-if="listing.floor">{{ listing.floor }}{{ listing.floorsTotal ? ` / ${listing.floorsTotal}` : '' }} этаж</span>
            <span v-if="listing.landAreaM2">участок {{ formatInteger(listing.landAreaM2) }} м²</span>
            <span v-if="listing.housingStock">{{ humanize(listing.housingStock) }}</span>
            <span v-if="listing.condition">{{ humanize(listing.condition) }}</span>
          </div>
          <div class="estimate-prices">
            <div><span>Цена в объявлении</span><strong>{{ money(listing.askingPriceEur) }}</strong>
              <small v-if="listing.currency && listing.currency !== 'EUR'">{{ formatInteger(listing.askingPrice || 0) }} {{ listing.currency }} по курсу НБМ</small></div>
            <div><span>За м²</span><strong>{{ perM2(askingPerM2) }}</strong></div>
          </div>
          <div v-if="hasHistory" class="estimate-history">
            <strong>Этот объект уже выставляли</strong>
            <table class="data-table">
              <thead><tr><th scope="col">Объявление</th><th scope="col">Появилось</th><th scope="col">Цена</th></tr></thead>
              <tbody>
                <tr v-for="item in result.objectHistory" :key="item.id">
                  <td><a :href="item.url" target="_blank" rel="noreferrer">{{ item.current ? 'это объявление' : `№${item.url.split('/').pop()}` }}</a>
                    <small>{{ item.active ? 'активно' : 'снято' }}</small></td>
                  <td>{{ formatDate(item.firstSeenAt, false) }}</td>
                  <td>{{ money(item.priceEur) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <div v-if="priceChanges.length > 1" class="estimate-history">
            <strong>Цена менялась</strong>
            <span v-for="point in priceChanges" :key="point.at" class="panel__hint">{{ formatDate(point.at, false) }} — {{ money(point.priceEur) }}</span>
          </div>
        </article>

        <article class="panel estimate-card">
          <div v-if="result.verdict" class="estimate-verdict">
            <span class="estimate-verdict__chip" :style="{ background: verdictStyle.bg, color: verdictStyle.ink }">{{ result.verdict.title }}</span>
            <strong>{{ diffText }}</strong>
          </div>
          <p v-if="result.verdict" class="estimate-text">{{ result.verdict.explanation }}</p>

          <div class="estimate-block">
            <div class="estimate-block__title">
              <strong>{{ result.verdict ? '1. Оценка модели' : 'Оценка модели' }}</strong>
              <span>{{ money(result.estimate.estimateEur) }} · {{ perM2(result.estimate.estimatePerM2Eur) }}</span>
            </div>
            <template v-if="pricePct !== null">
              <div class="estimate-scale" role="img"
                   :aria-label="`Цена ${money(asking)}, оценка модели ${money(result.estimate.estimateEur)}: ${result.verdict?.title || ''}`">
                <div class="estimate-scale__bar">
                  <span v-for="zone in ZONES" :key="zone.label" :style="{ flexBasis: `${zone.width}%`, background: zone.color }" />
                </div>
                <div class="estimate-scale__estimate" />
                <span class="estimate-scale__estimate-label">оценка</span>
                <div class="estimate-scale__pin" :style="{ left: `${pricePct}%` }" />
                <span class="estimate-scale__pin-label" :style="{ left: `${pricePct}%`, transform: `translateX(${pricePct > 85 ? -100 : pricePct < 15 ? 0 : -50}%)` }">цена {{ money(asking) }}</span>
              </div>
              <div class="estimate-scale__legend">
                <span v-for="zone in ZONES" :key="zone.label" :style="{ flexBasis: `${zone.width}%` }">{{ zone.label }}<br>{{ zone.note }}</span>
              </div>
            </template>
            <span v-else class="estimate-big">{{ money(result.estimate.estimateEur) }}</span>
          </div>

          <div v-if="rank !== null" class="estimate-block">
            <div class="estimate-block__title">
              <strong>2. Среди похожих рядом</strong>
              <span>{{ formatInteger(result.comparables.length) }} объявл. · медиана {{ perM2(result.comparablesMedianEurM2) }}</span>
            </div>
            <div class="estimate-rank" role="img" :aria-label="`Дороже ${rank}% похожих объявлений рядом`">
              <span class="estimate-rank__fill" :style="{ width: `${rank}%` }" />
              <span class="estimate-rank__mark" :style="{ left: `${rank}%` }" />
            </div>
            <span class="estimate-text"><strong>Дороже {{ rank }}% похожих</strong> по цене за м². Дешевле — {{ 100 - rank }}%.</span>
          </div>

          <div v-if="result.verdict && rank !== null" class="estimate-agree" :class="{ 'estimate-agree--conflict': !result.verdict.signalsAgree }">
            <strong>{{ result.verdict.signalsAgree ? 'Оба сигнала согласны.' : 'Сигналы расходятся.' }}</strong>
            {{ result.verdict.signalsAgree ? 'Модель и сравнение с соседями указывают в одну сторону.'
              : 'Модель может не видеть особенность объекта, а соседи — не учитывать ремонт.' }}
          </div>

          <span class="panel__hint estimate-reliability">
            Надёжность: {{ CONFIDENCE_LABEL[result.estimate.confidence] }}.
            <template v-if="result.estimate.typicalErrorPct">Для таких объектов модель ошибается в среднем на {{ Math.round(result.estimate.typicalErrorPct) }}%. </template>
            90% диапазон — {{ money(result.estimate.lowEur) }} … {{ money(result.estimate.highEur) }}.
            <template v-if="!result.estimate.hasCoordinates">Нет точки на карте, поэтому оценка грубее, а похожих рядом не подобрать. </template>
            <template v-else-if="result.estimate.neighbourSupport < 3">Рядом мало похожих объявлений, оценка грубее. </template>
            <template v-if="result.estimate.aboveTopBand">У дорогих объектов разброс цен больше, сильный вердикт не ставим. </template>
            Модель #{{ result.estimate.runId }}.
          </span>
        </article>
      </section>

      <section v-if="result.comparables.length" class="panel">
        <div class="panel__header">
          <div>
            <span class="section-kicker">Варианты рядом</span>
            <h3>Похожие активные объявления{{ result.comparablesWidened ? ': поиск расширен до 3 км' : ' до 1,5 км' }}</h3>
          </div>
          <div class="chip-row estimate-filters" role="group" aria-label="Фильтр вариантов">
            <button type="button" class="chip-toggle" :class="{ active: filter === 'all' }" :aria-pressed="filter === 'all'" @click="filter = 'all'">Все {{ result.comparables.length }}</button>
            <button v-if="askingPerM2" type="button" class="chip-toggle" :class="{ active: filter === 'cheaper' }" :aria-pressed="filter === 'cheaper'" @click="filter = 'cheaper'">Дешевле этого</button>
            <button v-if="listing?.condition" type="button" class="chip-toggle" :class="{ active: filter === 'condition' }" :aria-pressed="filter === 'condition'" @click="filter = 'condition'">Тот же ремонт</button>
          </div>
        </div>
        <div class="table-scroll">
          <table class="data-table">
            <thead><tr>
              <th scope="col">Объявление</th>
              <SortableHeader label="Площадь" :direction="comparablesTable.directionFor('area')" @sort="comparablesTable.sortBy('area')" />
              <th scope="col">{{ isHouse ? 'Комнаты · участок' : 'Комнаты · этаж' }}</th>
              <SortableHeader label="Состояние" :direction="comparablesTable.directionFor('condition')" @sort="comparablesTable.sortBy('condition')" />
              <SortableHeader label="Цена" :direction="comparablesTable.directionFor('price')" @sort="comparablesTable.sortBy('price')" />
              <SortableHeader label="€/м²" :direction="comparablesTable.directionFor('perM2')" @sort="comparablesTable.sortBy('perM2')" />
              <th v-if="askingPerM2" scope="col">К этому</th>
              <SortableHeader label="Рядом" :direction="comparablesTable.directionFor('distance')" @sort="comparablesTable.sortBy('distance')" />
              <SortableHeader label="Появилось" :direction="comparablesTable.directionFor('seen')" @sort="comparablesTable.sortBy('seen')" />
            </tr></thead>
            <tbody>
              <tr v-for="row in comparablesTable.rows.value" :key="row.listingId">
                <td>
                  <a v-if="row.url" :href="row.url" target="_blank" rel="noreferrer">{{ row.title || `№${row.listingId}` }}</a>
                  <span v-else>№{{ row.listingId }}</span>
                  <small>{{ row.district || '' }}{{ row.unitListings > 1 ? ` · ${row.unitListings} объявления этого объекта` : '' }}</small>
                </td>
                <td>{{ formatInteger(row.totalAreaM2) }} м²</td>
                <td>{{ row.rooms ?? '—' }} · {{ isHouse ? (row.landAreaM2 ? `${formatInteger(row.landAreaM2)} м²` : '—') : (row.floor ? `${row.floor}${row.floorsTotal ? ` / ${row.floorsTotal}` : ''}` : '—') }}</td>
                <td>{{ humanize(row.condition) }}</td>
                <td><strong>{{ money(row.priceEur) }}</strong></td>
                <td>{{ formatInteger(Math.round(row.pricePerM2Eur)) }}</td>
                <td v-if="askingPerM2" :class="(comparableDiff(row) || 0) > 0 ? 'estimate-up' : 'estimate-down'">
                  {{ (comparableDiff(row) || 0) > 0 ? '+' : '−' }}{{ Math.abs(Math.round(comparableDiff(row) || 0)) }}%
                </td>
                <td>{{ distanceText(row.distanceKm) }}</td>
                <td>{{ formatDate(row.firstSeenAt, false) }}</td>
              </tr>
              <tr v-if="!comparablesTable.rows.value.length"><td :colspan="askingPerM2 ? 9 : 8" class="chart-empty">Под этот фильтр вариантов нет</td></tr>
            </tbody>
          </table>
        </div>
        <div class="panel__footer">
          Повторы одного объекта сведены в одну строку. «К этому» — разница в цене за м² с проверяемым объектом. Показаны только активные объявления.
        </div>
      </section>
    </template>
  </div>
</template>

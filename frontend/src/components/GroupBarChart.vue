<script setup lang="ts">
import { computed } from 'vue'
import { Bar } from 'vue-chartjs'
import { BarElement, CategoryScale, Chart as ChartJS, LinearScale, Tooltip } from 'chart.js'
import type { GroupStatistics } from '../api/types'
import { formatMdl, offerLabel, propertyLabel } from '../utils/format'

ChartJS.register(CategoryScale, LinearScale, BarElement, Tooltip)

const props = defineProps<{
  groups: GroupStatistics[]
  labelKind?: 'region' | 'offer' | 'property'
  metric?: 'medianPriceMdl' | 'medianPricePerM2Mdl'
}>()

const label = (value: string) => {
  if (value === 'UNKNOWN') return 'Не указано'
  if (props.labelKind === 'offer') return offerLabel(value)
  if (props.labelKind === 'property') return propertyLabel(value)
  return value
}
const metric = computed(() => props.metric || 'medianPriceMdl')
const data = computed(() => ({
  labels: props.groups.map((group) => label(group.key)),
  datasets: [{
    data: props.groups.map((group) => group[metric.value] || 0),
    backgroundColor: props.groups.map((_, index) => index === 0 ? '#16856d' : '#86b9ab'),
    borderRadius: 5,
    borderSkipped: false,
    maxBarThickness: 28,
  }],
}))
const options = {
  responsive: true,
  maintainAspectRatio: false,
  indexAxis: 'y' as const,
  scales: {
    x: { beginAtZero: true, grid: { color: 'rgba(126,142,160,.13)' }, ticks: { color: '#70817c', callback: (value: string | number) => formatMdl(Number(value)) } },
    y: { grid: { display: false }, ticks: { color: '#405a53', font: { size: 11 } } },
  },
  plugins: {
    legend: { display: false },
    tooltip: { callbacks: { label: (context: { parsed: { x: number | null } }) => formatMdl(context.parsed.x) } },
  },
}
</script>

<template>
  <div class="chart-container chart-container--groups">
    <Bar v-if="groups.length" :data="data" :options="options" />
    <div v-else class="chart-empty">Для сравнения недостаточно данных</div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { Bar } from 'vue-chartjs'
import { BarElement, CategoryScale, Chart as ChartJS, LinearScale, Tooltip } from 'chart.js'
import { formatDecimal, formatInteger } from '../utils/format'

ChartJS.register(CategoryScale, LinearScale, BarElement, Tooltip)

export interface LocationBar {
  label: string
  value: number | null
  listings: number
  highlight?: boolean
}

const props = defineProps<{ bars: LocationBar[]; unit: string; hideListings?: boolean }>()

const height = computed(() => `${Math.max(220, props.bars.length * 30 + 50)}px`)
const data = computed(() => ({
  labels: props.bars.map((bar) => bar.label),
  datasets: [{
    data: props.bars.map((bar) => bar.value),
    backgroundColor: props.bars.map((bar) => bar.highlight ? '#16856d' : '#86b9ab'),
    borderRadius: 5,
    borderSkipped: false,
    maxBarThickness: 24,
  }],
}))
const options = computed(() => ({
  responsive: true,
  maintainAspectRatio: false,
  indexAxis: 'y' as const,
  scales: {
    x: { beginAtZero: true, grid: { color: 'rgba(126,142,160,.13)' },
      ticks: { color: '#70817c', callback: (value: string | number) => `${formatDecimal(Number(value))} ${props.unit}` } },
    y: { grid: { display: false }, ticks: { color: '#405a53', font: { size: 11 } } },
  },
  plugins: {
    legend: { display: false },
    tooltip: {
      callbacks: {
        label: (context: { parsed: { x: number | null }; dataIndex: number }) =>
          `${formatDecimal(context.parsed.x)} ${props.unit}` + (props.hideListings ? '' : ` · ${formatInteger(props.bars[context.dataIndex].listings)} объявл.`),
      },
    },
  },
}))
</script>

<template>
  <div class="chart-container" :style="{ height }">
    <Bar v-if="bars.length" :data="data" :options="options" />
    <div v-else class="chart-empty">Недостаточно объявлений для сравнения</div>
  </div>
</template>

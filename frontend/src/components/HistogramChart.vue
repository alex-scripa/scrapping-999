<script setup lang="ts">
import { computed } from 'vue'
import { Bar } from 'vue-chartjs'
import { BarElement, CategoryScale, Chart as ChartJS, LinearScale, Tooltip } from 'chart.js'
import type { HistogramBin } from '../api/types'
import { formatCompact, formatInteger, formatMdl } from '../utils/format'

ChartJS.register(CategoryScale, LinearScale, BarElement, Tooltip)

const props = defineProps<{ bins: HistogramBin[]; kind: 'price' | 'area' }>()

const labelFor = (value: number) => props.kind === 'price' ? formatCompact(value) : `${formatCompact(value)} м²`
const data = computed(() => ({
  labels: props.bins.map((bin) => `${labelFor(bin.from)}–${labelFor(bin.to)}`),
  datasets: [{
    data: props.bins.map((bin) => bin.count),
    backgroundColor: props.kind === 'price' ? '#1b9278' : '#4b6ec5',
    borderRadius: 5,
    borderSkipped: false,
    maxBarThickness: 42,
  }],
}))

const options = {
  responsive: true,
  maintainAspectRatio: false,
  scales: {
    x: { grid: { display: false }, ticks: { color: '#70817c', maxRotation: 45, minRotation: 0, font: { size: 10 } } },
    y: { beginAtZero: true, grid: { color: 'rgba(126,142,160,.13)' }, ticks: { color: '#70817c' } },
  },
  plugins: {
    legend: { display: false },
    tooltip: {
      callbacks: {
        title: (items: Array<{ dataIndex: number }>) => {
          const bin = props.bins[items[0]?.dataIndex ?? 0]
          if (!bin) return ''
          return props.kind === 'price'
            ? `${formatMdl(bin.from)} — ${formatMdl(bin.to)}`
            : `${bin.from} — ${bin.to} м²`
        },
        label: (context: { parsed: { y: number | null } }) => `${formatInteger(context.parsed.y)} объявлений`,
      },
    },
  },
}
</script>

<template>
  <div class="chart-container chart-container--histogram">
    <Bar v-if="bins.length" :data="data" :options="options" />
    <div v-else class="chart-empty">Для распределения недостаточно данных</div>
  </div>
</template>

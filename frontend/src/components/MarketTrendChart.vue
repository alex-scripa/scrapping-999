<script setup lang="ts">
import { computed } from 'vue'
import { Line } from 'vue-chartjs'
import { CategoryScale, Chart as ChartJS, Legend, LinearScale, LineElement, PointElement, Tooltip } from 'chart.js'
import type { TimeSeriesPoint } from '../api/types'
import { formatDate, formatInteger, formatMdl } from '../utils/format'

ChartJS.register(CategoryScale, LinearScale, LineElement, PointElement, Tooltip, Legend)

const props = defineProps<{ points: TimeSeriesPoint[] }>()

const data = computed(() => ({
  labels: props.points.map((point) => formatDate(point.date, false)),
  datasets: [
    {
      label: 'Новые объявления',
      data: props.points.map((point) => point.newListings),
      yAxisID: 'listings',
      borderColor: '#16856d',
      backgroundColor: '#16856d',
      pointRadius: 3,
      tension: 0.25,
    },
    {
      label: 'Медиана за м²',
      data: props.points.map((point) => point.medianPricePerM2Mdl),
      yAxisID: 'price',
      borderColor: '#4166c5',
      backgroundColor: '#4166c5',
      pointRadius: 3,
      tension: 0.25,
      spanGaps: true,
    },
  ],
}))

const options = {
  responsive: true,
  maintainAspectRatio: false,
  interaction: { mode: 'index' as const, intersect: false },
  scales: {
    x: { grid: { display: false }, ticks: { color: '#70817c' } },
    listings: {
      beginAtZero: true,
      position: 'left' as const,
      grid: { color: 'rgba(126,142,160,.13)' },
      ticks: { color: '#16856d', callback: (value: string | number) => formatInteger(Number(value)) },
    },
    price: {
      beginAtZero: true,
      position: 'right' as const,
      grid: { drawOnChartArea: false },
      ticks: { color: '#4166c5', callback: (value: string | number) => formatMdl(Number(value)) },
    },
  },
  plugins: {
    legend: { position: 'bottom' as const, labels: { usePointStyle: true, boxWidth: 8 } },
    tooltip: {
      callbacks: {
        label: (context: { datasetIndex: number; parsed: { y: number | null } }) => context.datasetIndex === 0
          ? `${formatInteger(context.parsed.y)} новых объявлений`
          : `${formatMdl(context.parsed.y)} за м²`,
      },
    },
  },
}
</script>

<template>
  <div class="chart-container chart-container--trend">
    <Line v-if="points.length" :data="data" :options="options" />
    <div v-else class="chart-empty">Временная история ещё не накоплена</div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import {
  CategoryScale,
  Chart as ChartJS,
  Filler,
  Legend,
  LineElement,
  LinearScale,
  PointElement,
  Tooltip,
} from 'chart.js'
import { Line } from 'vue-chartjs'
import type { PriceHistoryPoint } from '../api/types'
import { formatDate, formatMdl } from '../utils/format'

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Filler, Tooltip, Legend)

const props = defineProps<{ points: PriceHistoryPoint[] }>()

const data = computed(() => ({
  labels: props.points.map((point) => formatDate(point.validFrom, false)),
  datasets: [
    {
      label: 'Цена в MDL',
      data: props.points.map((point) => point.amountMdl),
      borderColor: '#168b72',
      backgroundColor: 'rgba(22, 139, 114, 0.12)',
      pointBackgroundColor: '#168b72',
      pointBorderColor: '#ffffff',
      pointBorderWidth: 2,
      pointRadius: 4,
      pointHoverRadius: 6,
      tension: 0.28,
      fill: true,
    },
  ],
}))

const options = {
  responsive: true,
  maintainAspectRatio: false,
  interaction: { intersect: false, mode: 'index' as const },
  scales: {
    x: { grid: { display: false }, ticks: { color: '#7a8796' } },
    y: {
      beginAtZero: false,
      grid: { color: 'rgba(126, 142, 160, .14)' },
      ticks: { color: '#7a8796', callback: (value: string | number) => formatMdl(Number(value)) },
    },
  },
  plugins: {
    legend: { display: false },
    tooltip: {
      callbacks: { label: (context: { parsed: { y: number | null } }) => formatMdl(context.parsed.y) },
    },
  },
}
</script>

<template>
  <div class="chart-container chart-container--line">
    <Line v-if="points.length" :data="data" :options="options" />
    <div v-else class="chart-empty">История цены ещё не накоплена</div>
  </div>
</template>

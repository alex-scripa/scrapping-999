<script setup lang="ts">
import { computed } from 'vue'
import { Line } from 'vue-chartjs'
import { CategoryScale, Chart as ChartJS, Legend, LinearScale, LineElement, PointElement, Tooltip } from 'chart.js'
import type { MarketPoint } from '../api/types'
import { formatDate, formatDecimal, formatInteger } from '../utils/format'

ChartJS.register(CategoryScale, LinearScale, LineElement, PointElement, Tooltip, Legend)

export interface WeeklyLine {
  label: string
  points: MarketPoint[]
}

const props = defineProps<{
  lines: WeeklyLine[]
  metric: 'medianPrice' | 'medianPricePerM2' | 'listings'
  unit: string
}>()

const COLORS = ['#16856d', '#4166c5', '#d0782a', '#9a4fb8', '#c2414f', '#2b9bb3', '#7a8b2e', '#5d6b78', '#e0a21b', '#3f8f4f']

const weeks = computed(() => [...new Set(props.lines.flatMap((line) => line.points.map((point) => point.week)))].sort())
const data = computed(() => ({
  labels: weeks.value.map((week) => formatDate(week, false)),
  datasets: props.lines.map((line, index) => {
    const byWeek = new Map(line.points.map((point) => [point.week, point]))
    const color = COLORS[index % COLORS.length]
    return {
      label: line.label,
      data: weeks.value.map((week) => byWeek.get(week)?.[props.metric] ?? null),
      borderColor: color,
      backgroundColor: color,
      pointRadius: weeks.value.map((week) => byWeek.get(week)?.partial ? 5 : 2.5),
      pointStyle: weeks.value.map((week) => byWeek.get(week)?.partial ? 'rectRot' : 'circle'),
      tension: 0.2,
      spanGaps: true,
      segment: {
        borderDash: (context: { p1DataIndex: number }) => byWeek.get(weeks.value[context.p1DataIndex])?.partial ? [5, 4] : undefined,
      },
    }
  }),
}))

const options = computed(() => ({
  responsive: true,
  maintainAspectRatio: false,
  interaction: { mode: 'index' as const, intersect: false },
  scales: {
    x: { grid: { display: false }, ticks: { color: '#70817c', maxRotation: 0, autoSkip: true } },
    y: {
      beginAtZero: props.metric === 'listings',
      grid: { color: 'rgba(126,142,160,.13)' },
      ticks: { color: '#70817c', callback: (value: string | number) => `${formatDecimal(Number(value))} ${props.unit}`.trim() },
    },
  },
  plugins: {
    legend: { position: 'bottom' as const, labels: { usePointStyle: true, boxWidth: 8 } },
    tooltip: {
      callbacks: {
        label: (context: { dataset: { label?: string }; parsed: { y: number | null }; datasetIndex: number; dataIndex: number }) => {
          const point = props.lines[context.datasetIndex].points.find((item) => item.week === weeks.value[context.dataIndex])
          const suffix = point ? ` · ${formatInteger(point.listings)} объявл.${point.partial ? ' · неделя не завершена' : ''}` : ''
          return `${context.dataset.label}: ${formatDecimal(context.parsed.y)} ${props.unit}${suffix}`
        },
      },
    },
  },
}))
</script>

<template>
  <div class="chart-container chart-container--trend">
    <Line v-if="lines.some((line) => line.points.length)" :data="data" :options="options" />
    <div v-else class="chart-empty">Нет недельных данных для выбранных мест</div>
  </div>
</template>

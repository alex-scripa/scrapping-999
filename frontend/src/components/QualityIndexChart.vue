<script setup lang="ts">
import { computed } from 'vue'
import { Line } from 'vue-chartjs'
import { CategoryScale, Chart as ChartJS, Filler, Legend, LinearScale, LineElement, PointElement, Tooltip } from 'chart.js'
import type { ChartOptions, LegendItem, TooltipItem } from 'chart.js'
import type { MarketIndexPoint } from '../api/types'
import { formatDate, formatDecimal, formatInteger } from '../utils/format'

ChartJS.register(CategoryScale, LinearScale, LineElement, PointElement, Tooltip, Legend, Filler)

export interface IndexLine {
  label: string
  points: MarketIndexPoint[]
}

const props = defineProps<{ lines: IndexLine[] }>()

const COLORS = ['#16856d', '#4166c5', '#d0782a', '#9a4fb8', '#c2414f', '#2b9bb3', '#7a8b2e', '#5d6b78', '#e0a21b', '#3f8f4f']

const weeks = computed(() => [...new Set(props.lines.flatMap((line) => line.points.map((point) => point.week)))].sort())

// Each line gets an invisible lower bound and an upper bound filled down to it: a shaded 90% band.
const data = computed(() => ({
  labels: weeks.value.map((week) => formatDate(week, false)),
  datasets: props.lines.flatMap((line, index) => {
    const byWeek = new Map(line.points.map((point) => [point.week, point]))
    const color = COLORS[index % COLORS.length]
    const band = props.lines.length <= 3
    const values = (pick: (point: MarketIndexPoint) => number) => weeks.value.map((week) => {
      const point = byWeek.get(week)
      return point ? pick(point) : null
    })
    const main = {
      label: line.label,
      data: values((point) => point.index),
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
    if (!band) return [main]
    const bandStyle = { borderWidth: 0, pointRadius: 0, pointHitRadius: 0, tension: 0.2, spanGaps: true, band: true }
    return [
      main,
      { ...bandStyle, label: `${line.label} · низ`, data: values((point) => point.low90), borderColor: 'transparent', backgroundColor: 'transparent', fill: false },
      { ...bandStyle, label: `${line.label} · верх`, data: values((point) => point.high90), borderColor: 'transparent', backgroundColor: `${color}22`, fill: '-1' },
    ]
  }),
}))

const options = computed<ChartOptions<'line'>>(() => ({
  responsive: true,
  maintainAspectRatio: false,
  interaction: { mode: 'index', intersect: false },
  scales: {
    x: { grid: { display: false }, ticks: { color: '#70817c', maxRotation: 0, autoSkip: true } },
    y: { grid: { color: 'rgba(126,142,160,.13)' }, ticks: { color: '#70817c' } },
  },
  plugins: {
    legend: {
      position: 'bottom',
      labels: { usePointStyle: true, boxWidth: 8, filter: (item: LegendItem) => !item.text.includes(' · ') },
    },
    tooltip: {
      filter: (item: TooltipItem<'line'>) => !(item.dataset as { band?: boolean }).band,
      callbacks: {
        label: (context: TooltipItem<'line'>) => {
          const line = props.lines.find((item) => item.label === context.dataset.label)
          const point = line?.points.find((item) => item.week === weeks.value[context.dataIndex])
          if (!point) return `${context.dataset.label}: —`
          const change = point.index - 100
          return `${context.dataset.label}: ${formatDecimal(point.index)} (${change >= 0 ? '+' : ''}${formatDecimal(change)}%)`
            + ` · 90%: ${formatDecimal(point.low90)}–${formatDecimal(point.high90)} · ${formatInteger(point.listings)} новых`
            + (point.partial ? ' · неделя не завершена' : '')
        },
      },
    },
  },
}))
</script>

<template>
  <div class="chart-container chart-container--trend">
    <Line v-if="lines.some((line) => line.points.length)" :data="data" :options="options" />
    <div v-else class="chart-empty">Недостаточно объявлений для индекса</div>
  </div>
</template>

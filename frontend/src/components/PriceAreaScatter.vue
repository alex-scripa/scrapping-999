<script setup lang="ts">
import { computed } from 'vue'
import { Scatter } from 'vue-chartjs'
import { Chart as ChartJS, Legend, LinearScale, PointElement, Tooltip } from 'chart.js'
import type { ScatterPoint } from '../api/types'
import { formatDecimal, formatMdl, offerLabel, propertyLabel } from '../utils/format'

ChartJS.register(LinearScale, PointElement, Tooltip, Legend)

const props = defineProps<{ points: ScatterPoint[] }>()
type ChartPoint = { x: number; y: number; sourceListingId: string; rooms: number | null; location: string; offerType: string }

const dataset = (propertyType: string, color: string) => ({
  label: propertyLabel(propertyType),
  data: props.points.filter((point) => point.propertyType === propertyType).map((point): ChartPoint => ({
    x: point.areaM2,
    y: point.priceMdl,
    sourceListingId: point.sourceListingId,
    rooms: point.rooms,
    location: [point.city, point.region].filter(Boolean).join(', ') || 'Локация не указана',
    offerType: point.offerType,
  })),
  backgroundColor: color,
  pointRadius: 3.5,
  pointHoverRadius: 6,
})

const data = computed(() => ({ datasets: [dataset('APARTMENT', 'rgba(22,133,109,.65)'), dataset('HOUSE', 'rgba(65,102,197,.65)')] }))
const options = {
  responsive: true,
  maintainAspectRatio: false,
  parsing: false as const,
  scales: {
    x: { type: 'linear' as const, title: { display: true, text: 'Площадь, м²', color: '#60756e' }, grid: { color: 'rgba(126,142,160,.13)' }, ticks: { color: '#70817c' } },
    y: { type: 'linear' as const, title: { display: true, text: 'Цена, MDL', color: '#60756e' }, grid: { color: 'rgba(126,142,160,.13)' }, ticks: { color: '#70817c', callback: (value: string | number) => formatMdl(Number(value)) } },
  },
  plugins: {
    legend: { position: 'bottom' as const, labels: { usePointStyle: true, pointStyle: 'circle', color: '#526072' } },
    tooltip: {
      callbacks: {
        label: (context: { raw: unknown }) => {
          const point = context.raw as ChartPoint
          return [`999.md: ${point.sourceListingId}`, `${formatDecimal(point.x)} м² · ${formatMdl(point.y)}`, `${offerLabel(point.offerType)} · ${point.location}`]
        },
      },
    },
  },
}
</script>

<template>
  <div class="chart-container chart-container--scatter">
    <Scatter v-if="points.length" :data="data" :options="options" />
    <div v-else class="chart-empty">Для диаграммы недостаточно данных</div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { Scatter } from 'vue-chartjs'
import { Chart as ChartJS, Legend, LinearScale, PointElement, Tooltip } from 'chart.js'
import type { GeoPoint } from '../api/types'
import { formatMdl } from '../utils/format'

ChartJS.register(LinearScale, PointElement, Tooltip, Legend)

const props = defineProps<{ points: GeoPoint[] }>()
type PlottedPoint = { x: number; y: number; source: GeoPoint }
const group = (propertyType: string): PlottedPoint[] => props.points
  .filter((point) => point.propertyType === propertyType)
  .map((point) => ({ x: point.longitude, y: point.latitude, source: point }))
const data = computed(() => ({
  datasets: [
    { label: 'Квартиры', data: group('APARTMENT'), backgroundColor: 'rgba(22,133,109,.5)', pointRadius: 3 },
    { label: 'Дома', data: group('HOUSE'), backgroundColor: 'rgba(65,102,197,.55)', pointRadius: 3 },
  ],
}))
const options = {
  responsive: true,
  maintainAspectRatio: false,
  scales: {
    x: { min: 26, max: 31, title: { display: true, text: 'Долгота' }, grid: { color: 'rgba(126,142,160,.12)' } },
    y: { min: 45, max: 49, title: { display: true, text: 'Широта' }, grid: { color: 'rgba(126,142,160,.12)' } },
  },
  plugins: {
    legend: { position: 'bottom' as const, labels: { usePointStyle: true, boxWidth: 8 } },
    tooltip: {
      callbacks: {
        label: (context: { raw: unknown }) => {
          const point = context.raw as PlottedPoint
          return `${point.source.city || point.source.region || point.source.sourceListingId}: ${formatMdl(point.source.pricePerM2Mdl)} за м²`
        },
      },
    },
  },
}
</script>

<template>
  <div class="chart-container chart-container--geo">
    <Scatter v-if="points.length" :data="data" :options="options" />
    <div v-else class="chart-empty">В выбранном срезе нет пригодных координат</div>
  </div>
</template>

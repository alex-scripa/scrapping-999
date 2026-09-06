<script setup lang="ts">
import { computed } from 'vue'
import { ArcElement, Chart as ChartJS, Legend, Tooltip } from 'chart.js'
import { Doughnut } from 'vue-chartjs'

ChartJS.register(ArcElement, Tooltip, Legend)

const props = defineProps<{
  labels: string[]
  values: number[]
  colors?: string[]
}>()

const data = computed(() => ({
  labels: props.labels,
  datasets: [
    {
      data: props.values,
      backgroundColor: props.colors || ['#16a085', '#4468c6', '#e29a36', '#8d65c5', '#d85d65'],
      borderWidth: 0,
      hoverOffset: 5,
    },
  ],
}))

const options = {
  responsive: true,
  maintainAspectRatio: false,
  cutout: '68%',
  plugins: {
    legend: {
      position: 'bottom' as const,
      labels: { usePointStyle: true, pointStyle: 'circle', padding: 18, color: '#526072', font: { size: 12 } },
    },
    tooltip: {
      callbacks: {
        label: (context: { label?: string; formattedValue: string }) =>
          `${context.label || ''}: ${context.formattedValue}`,
      },
    },
  },
}
</script>

<template>
  <div class="chart-container chart-container--donut">
    <Doughnut v-if="values.some(Boolean)" :data="data" :options="options" />
    <div v-else class="chart-empty">Пока нет данных</div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { CorrelationMatrix } from '../api/types'
import { formatInteger } from '../utils/format'

const props = defineProps<{ matrix: CorrelationMatrix }>()

const cells = computed(() => new Map(props.matrix.cells.map((cell) => [`${cell.x}:${cell.y}`, cell])))
const cell = (x: string, y: string) => cells.value.get(`${x}:${y}`)
const color = (value: number | null | undefined) => {
  if (value === null || value === undefined) return '#eef2f0'
  const alpha = 0.14 + Math.abs(value) * 0.78
  return value < 0 ? `rgba(65,102,197,${alpha})` : `rgba(196,74,74,${alpha})`
}
const textColor = (value: number | null | undefined) => Math.abs(value || 0) > 0.55 ? '#fff' : '#29423b'
</script>

<template>
  <div v-if="matrix.features.length" class="heatmap-scroll">
    <div class="correlation-grid" :style="{ gridTemplateColumns: `145px repeat(${matrix.features.length}, minmax(58px, 1fr))` }">
      <div class="correlation-corner">Признак</div>
      <div v-for="feature in matrix.features" :key="`head-${feature.code}`" class="correlation-head" :title="`${feature.label}: заполнено ${formatInteger(feature.present)}`">
        {{ feature.label }}
      </div>
      <template v-for="row in matrix.features" :key="row.code">
        <div class="correlation-label">{{ row.label }}</div>
        <div
          v-for="column in matrix.features"
          :key="`${row.code}-${column.code}`"
          class="correlation-cell"
          :style="{ backgroundColor: color(cell(column.code, row.code)?.value), color: textColor(cell(column.code, row.code)?.value) }"
          :title="`${row.label} ↔ ${column.label}: ${cell(column.code, row.code)?.value ?? 'недостаточно данных'}; n=${formatInteger(cell(column.code, row.code)?.sampleSize)}`"
        >
          {{ cell(column.code, row.code)?.value?.toFixed(2) ?? '—' }}
        </div>
      </template>
    </div>
    <div class="heatmap-legend"><span>−1 сильная обратная</span><i /><span>0</span><i /><span>+1 сильная прямая</span></div>
  </div>
  <div v-else class="chart-empty">Для корреляции недостаточно числовых признаков</div>
</template>

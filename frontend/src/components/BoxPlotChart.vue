<script setup lang="ts">
import { computed } from 'vue'
import type { BoxPlotStatistics } from '../api/types'
import { formatInteger, formatMdl } from '../utils/format'

const props = defineProps<{ groups: BoxPlotStatistics[]; labelKind: 'rooms' | 'region' }>()

const minimum = computed(() => Math.min(...props.groups.map((group) => group.lowerWhisker), 0))
const maximum = computed(() => Math.max(...props.groups.map((group) => group.upperWhisker), 1))
const position = (value: number) => `${Math.max(0, Math.min(100, ((value - minimum.value) / (maximum.value - minimum.value)) * 100))}%`
const width = (from: number, to: number) => `${Math.max(0.7, ((to - from) / (maximum.value - minimum.value)) * 100)}%`
const label = (key: string) => props.labelKind === 'rooms' ? `${key} комн.` : key
</script>

<template>
  <div v-if="groups.length" class="boxplot-list">
    <div v-for="group in groups" :key="group.key" class="boxplot-row">
      <div class="boxplot-label"><strong>{{ label(group.key) }}</strong><span>n={{ formatInteger(group.count) }}</span></div>
      <div
        class="boxplot-track"
        :title="`${label(group.key)}: Q1 ${formatMdl(group.q1)}, медиана ${formatMdl(group.median)}, Q3 ${formatMdl(group.q3)}`"
      >
        <span class="boxplot-whisker" :style="{ left: position(group.lowerWhisker), width: width(group.lowerWhisker, group.upperWhisker) }" />
        <span class="boxplot-box" :style="{ left: position(group.q1), width: width(group.q1, group.q3) }" />
        <span class="boxplot-median" :style="{ left: position(group.median) }" />
      </div>
      <strong class="boxplot-value">{{ formatMdl(group.median) }}</strong>
    </div>
    <div class="boxplot-axis"><span>{{ formatMdl(minimum) }}</span><span>{{ formatMdl(maximum) }}</span></div>
  </div>
  <div v-else class="chart-empty">Для box plot недостаточно данных</div>
</template>

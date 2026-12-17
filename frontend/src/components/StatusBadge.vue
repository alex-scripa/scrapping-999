<script setup lang="ts">
import { computed } from 'vue'
import { statusLabel } from '../utils/format'

const props = defineProps<{ status: string }>()

const tone = computed(() => {
  // Tones match the .status-badge--* classes in style.css.
  if (['SUCCESS', 'SUCCEEDED', 'COMPLETED'].includes(props.status)) return 'green'
  if (['RUNNING', 'PROCESSING'].includes(props.status)) return 'blue'
  if (['QUEUED', 'PENDING', 'CANCELLING', 'RETRY', 'PARTIAL_SUCCESS'].includes(props.status)) return 'amber'
  if (['FAILED'].includes(props.status)) return 'red'
  return 'gray'
})
</script>

<template>
  <span class="status-badge" :class="`status-badge--${tone}`">
    <span class="status-dot" />
    {{ statusLabel(status) }}
  </span>
</template>

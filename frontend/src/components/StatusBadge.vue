<script setup lang="ts">
import { computed } from 'vue'
import { statusLabel } from '../utils/format'

const props = defineProps<{ status: string }>()

const tone = computed(() => {
  if (['SUCCESS', 'COMPLETED'].includes(props.status)) return 'success'
  if (['RUNNING', 'PROCESSING'].includes(props.status)) return 'info'
  if (['QUEUED', 'PENDING', 'CANCELLING', 'RETRY', 'PARTIAL_SUCCESS'].includes(props.status)) return 'warning'
  if (['FAILED'].includes(props.status)) return 'danger'
  return 'neutral'
})
</script>

<template>
  <span class="status-badge" :class="`status-badge--${tone}`">
    <span class="status-dot" />
    {{ statusLabel(status) }}
  </span>
</template>

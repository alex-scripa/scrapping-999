<script setup lang="ts">
withDefaults(defineProps<{
  label: string
  direction?: 'asc' | 'desc' | null
}>(), { direction: null })

const emit = defineEmits<{ sort: [] }>()
</script>

<template>
  <th :aria-sort="direction === 'asc' ? 'ascending' : direction === 'desc' ? 'descending' : 'none'">
    <button class="table-sort" type="button" @click="emit('sort')">
      <span>{{ label }}</span>
      <span class="table-sort__icon" aria-hidden="true">{{ direction === 'asc' ? '↑' : direction === 'desc' ? '↓' : '↕' }}</span>
    </button>
  </th>
</template>

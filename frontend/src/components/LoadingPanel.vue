<script setup lang="ts">
defineProps<{ text?: string }>()
</script>

<template>
  <div class="loading-panel" role="status">
    <span class="spinner" />
    <span>{{ text || 'Загружаем данные…' }}</span>
  </div>
</template>

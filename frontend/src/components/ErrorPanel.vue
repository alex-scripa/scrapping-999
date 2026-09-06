<script setup lang="ts">
defineProps<{ message: string }>()
defineEmits<{ retry: [] }>()
</script>

<template>
  <div class="error-panel" role="alert">
    <div>
      <strong>Не удалось получить данные</strong>
      <p>{{ message }}</p>
    </div>
    <button class="button button--secondary" type="button" @click="$emit('retry')">Повторить</button>
  </div>
</template>

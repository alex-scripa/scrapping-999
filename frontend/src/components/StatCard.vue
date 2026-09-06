<script setup lang="ts">
import type { Component } from 'vue'

defineProps<{
  label: string
  value: string
  hint?: string
  icon: Component
  tone?: 'green' | 'blue' | 'amber' | 'violet'
}>()
</script>

<template>
  <article class="stat-card" :class="`stat-card--${tone || 'green'}`">
    <div class="stat-card__head">
      <span>{{ label }}</span>
      <span class="stat-card__icon"><component :is="icon" :size="18" /></span>
    </div>
    <strong>{{ value }}</strong>
    <small v-if="hint">{{ hint }}</small>
  </article>
</template>

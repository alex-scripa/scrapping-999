<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import {
  BadgePercent,
  Eye,
  Scale,
  BrainCircuit,
  BarChart3,
  Building2,
  ChartScatter,
  DatabaseZap,
  ExternalLink,
  LayoutDashboard,
  Map,
  Menu,
  ShieldCheck,
  TrendingUp,
  X,
} from '@lucide/vue'

const route = useRoute()
const mobileOpen = ref(false)

const navigation = [
  { to: '/', label: 'Обзор', icon: LayoutDashboard },
  { to: '/estimate', label: 'Проверка цены', icon: Scale },
  { to: '/bargains', label: 'Выгодные', icon: BadgePercent },
  { to: '/watchlist', label: 'Отслеживаемые', icon: Eye },
  { to: '/listings', label: 'Объявления', icon: Building2 },
  { to: '/map', label: 'Карта объявлений', icon: Map },
  { to: '/market', label: 'Цены и динамика', icon: TrendingUp },
  { to: '/model', label: 'Модель цены', icon: BrainCircuit },
  { to: '/eda', label: 'Исследование (EDA)', icon: ChartScatter },
  { to: '/collection', label: 'Сбор данных', icon: DatabaseZap },
  { to: '/admin/listing-reviews', label: 'Проверка версий', icon: ShieldCheck },
  { to: '/quality', label: 'Качество данных', icon: ShieldCheck },
]

// Every page is a child of '/', so the root item must match exactly; others match their path prefix.
const isActive = (to: string) => (to === '/' ? route.path === '/' : route.path === to || route.path.startsWith(`${to}/`))

const pageTitle = computed(() => String(route.meta.title || 'Платформа недвижимости'))
</script>

<template>
  <div class="app-shell">
    <aside class="sidebar" :class="{ 'sidebar--open': mobileOpen }">
      <div class="brand">
        <div class="brand__mark"><BarChart3 :size="22" /></div>
        <div>
          <strong>Estate Pulse</strong>
          <span>Moldova Research</span>
        </div>
        <button class="icon-button sidebar__close" type="button" aria-label="Закрыть меню" @click="mobileOpen = false">
          <X :size="20" />
        </button>
      </div>

      <nav class="nav-list" aria-label="Основная навигация">
        <RouterLink
          v-for="item in navigation"
          :key="item.to"
          :to="item.to"
          class="nav-item"
          :class="{ 'nav-item--active': isActive(item.to) }"
          @click="mobileOpen = false"
        >
          <component :is="item.icon" :size="19" />
          <span>{{ item.label }}</span>
        </RouterLink>
      </nav>

      <div class="sidebar__footer">
        <a href="/swagger-ui.html" target="_blank" rel="noreferrer">
          <ExternalLink :size="16" /> Swagger API
        </a>
        <span>Источник: 999.md · курс НБМ</span>
      </div>
    </aside>

    <div v-if="mobileOpen" class="sidebar-overlay" @click="mobileOpen = false" />

    <main class="main-area">
      <header class="topbar">
        <button class="icon-button menu-button" type="button" aria-label="Открыть меню" @click="mobileOpen = true">
          <Menu :size="21" />
        </button>
        <div>
          <span class="eyebrow">Исследовательская платформа</span>
          <h1>{{ pageTitle }}</h1>
        </div>
        <div class="system-status"><span /> Система подключена</div>
      </header>

      <div class="page-container">
        <RouterView />
      </div>
    </main>
  </div>
</template>

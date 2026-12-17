import { createRouter, createWebHistory } from 'vue-router'
import AppShell from './layout/AppShell.vue'
import CollectionView from './views/CollectionView.vue'
import DashboardView from './views/DashboardView.vue'
import EdaView from './views/EdaView.vue'
import ListingDetailView from './views/ListingDetailView.vue'
import ListingsView from './views/ListingsView.vue'
import QualityView from './views/QualityView.vue'

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/',
      component: AppShell,
      children: [
        { path: '', component: DashboardView, meta: { title: 'Обзор рынка' } },
        { path: 'listings', component: ListingsView, meta: { title: 'Объявления' } },
        { path: 'listings/:id', component: ListingDetailView, meta: { title: 'Карточка объявления' } },
        { path: 'map', component: () => import('./views/MapView.vue'), meta: { title: 'Карта объявлений по Молдове' } },
        { path: 'estimate', component: () => import('./views/EstimateView.vue'), meta: { title: 'Проверка цены' } },
        { path: 'bargains', component: () => import('./views/BargainsView.vue'), meta: { title: 'Выгодные предложения' } },
        { path: 'watchlist', component: () => import('./views/WatchlistView.vue'), meta: { title: 'Отслеживаемые объявления' } },
        { path: 'model', component: () => import('./views/ModelView.vue'), meta: { title: 'Модель цены: мониторинг и переобучение' } },
        { path: 'market', component: () => import('./views/MarketView.vue'), meta: { title: 'Цены по городам и районам' } },
        { path: 'eda', component: EdaView, meta: { title: 'Исследование данных (EDA)' } },
        { path: 'collection', component: CollectionView, meta: { title: 'Сбор данных' } },
        { path: 'admin/listing-reviews', component: () => import('./views/ListingReviewsView.vue'), meta: { title: 'Проверка версий объявлений' } },
        { path: 'quality', component: QualityView, meta: { title: 'Качество данных' } },
      ],
    },
  ],
  scrollBehavior: () => ({ top: 0 }),
})

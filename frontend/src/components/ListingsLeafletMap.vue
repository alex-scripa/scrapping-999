<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import type { ListingMapCell, ListingMapMarker, MapPoint } from '../api/types'

const props = defineProps<{
  cells?: ListingMapCell[]
  listing?: ListingMapMarker | null
  mapPoints?: MapPoint[]
  focusedPoint?: MapPoint | null
  height?: number
}>()
const emit = defineEmits<{
  zoom: [value: number]
  viewport: [value: { zoom: number; minLatitude: number; maxLatitude: number; minLongitude: number; maxLongitude: number }]
  cellSelect: [value: ListingMapCell & { zoom: number }]
  pointSelect: [value: MapPoint]
}>()

const element = ref<HTMLDivElement | null>(null)
let map: L.Map | undefined
let points: L.LayerGroup | undefined
let zoomTimeout: ReturnType<typeof setTimeout> | undefined
let renderedPointsKey = ''

const escapePopupText = (value: string) => {
  const node = document.createElement('span')
  node.textContent = value
  return node
}

function popup(title: string, detail: string, count?: number) {
  const content = document.createElement('div')
  content.className = 'listing-map-popup'
  const heading = document.createElement('strong')
  heading.append(escapePopupText(title))
  const line = document.createElement('span')
  line.append(escapePopupText(detail))
  content.append(heading, line)
  if (count !== undefined) {
    const total = document.createElement('b')
    total.append(escapePopupText(`${count.toLocaleString('ru-RU')} объявлений в ячейке`))
    content.append(total)
  }
  return content
}

function pointPopup(point: MapPoint) {
  const content = document.createElement('div')
  content.className = 'listing-map-popup'
  const heading = document.createElement('strong')
  heading.textContent = point.title || `Объявление ${point.sourceListingId}`
  const address = document.createElement('span')
  address.textContent = point.addressRaw || [point.city, point.district, point.street, point.streetNumber].filter(Boolean).join(', ') || 'Адрес не указан'
  const coords = document.createElement('span')
  coords.textContent = `Координаты из записи: ${point.latitude.toFixed(6)}, ${point.longitude.toFixed(6)}`
  const link = document.createElement('a')
  link.className = 'map-external-link'
  link.textContent = `Открыть 999.md · ID ${point.sourceListingId}`
  try {
    const url = new URL(point.canonicalUrl)
    if (url.protocol === 'https:' && url.hostname === '999.md') {
      link.href = url.toString()
      link.target = '_blank'
      link.rel = 'noreferrer'
    }
  } catch {
    // Keep the untrusted URL non-clickable when it is malformed.
  }
  content.append(heading, address, coords, link)
  return content
}

function drawPoints() {
  if (!map || !points) return

  // Fetching the same viewport again must not replace the marker currently
  // holding an open popup. In particular, a long multi-listing popup used to
  // auto-pan the map, trigger a viewport fetch, and disappear on redraw.
  const nextKey = JSON.stringify({
    listing: props.listing,
    mapPoints: props.mapPoints?.map(({ id, sourceListingId, canonicalUrl, title, addressRaw, city, district, street, streetNumber, latitude, longitude }) =>
      [id, sourceListingId, canonicalUrl, title, addressRaw, city, district, street, streetNumber, latitude, longitude],
    ).sort((left, right) => Number(left[0]) - Number(right[0])),
    cells: props.cells?.map(({ gridX, gridY, latitude, longitude, listingCount }) =>
      [gridX, gridY, latitude, longitude, listingCount],
    ).sort((left, right) => Number(left[0]) - Number(right[0]) || Number(left[1]) - Number(right[1])),
  })
  if (nextKey === renderedPointsKey) return
  renderedPointsKey = nextKey
  points.clearLayers()

  if (props.listing) {
    const { latitude, longitude, title, subtitle, precision } = props.listing
    const marker = L.circleMarker([latitude, longitude], {
      radius: 9, color: '#fff', weight: 2, fillColor: '#0b8068', fillOpacity: 0.95,
    })
    marker.bindPopup(popup(title, `${subtitle} · точность: ${precision}`), {
      autoPan: false,
      maxHeight: 320,
    })
    points.addLayer(marker)
    return
  }

  if (props.mapPoints) {
    const coordinateGroups = new Map<string, MapPoint[]>()
    for (const item of props.mapPoints) {
      const key = `${item.latitude},${item.longitude}`
      const group = coordinateGroups.get(key) || []
      group.push(item)
      coordinateGroups.set(key, group)
    }
    for (const group of coordinateGroups.values()) {
      const first = group[0]
      const marker = L.circleMarker([first.latitude, first.longitude], {
        radius: group.length > 1 ? Math.min(14, 7 + Math.sqrt(group.length)) : 6,
        color: '#fff', weight: 1.5, fillColor: '#135f9b', fillOpacity: 0.9,
      })
      if (group.length === 1) {
        marker.bindPopup(pointPopup(first), { autoPan: false, maxHeight: 320 })
        marker.on('click', () => emit('pointSelect', first))
      } else {
        const list = document.createElement('div')
        list.className = 'listing-map-popup'
        const title = document.createElement('strong')
        title.textContent = `${group.length} объявления в одной точке`
        list.append(title)
        for (const item of group) list.append(pointPopup(item))
        marker.bindPopup(list, { autoPan: false, maxHeight: 320, maxWidth: 360 })
        marker.on('click', () => emit('pointSelect', first))
      }
      points.addLayer(marker)
    }
    return
  }

  for (const cell of props.cells || []) {
    const radius = Math.min(22, 5 + Math.sqrt(cell.listingCount) * 1.25)
    const marker = L.circleMarker([cell.latitude, cell.longitude], {
      radius, color: '#fff', weight: 1, fillColor: '#16856d', fillOpacity: 0.57,
    })
    marker.bindPopup(popup('Скопление объявлений', `Ячейка ${cell.latitude.toFixed(3)}, ${cell.longitude.toFixed(3)} · нажмите круг, чтобы открыть список`, cell.listingCount), {
      autoPan: false,
      maxHeight: 320,
    })
    marker.on('click', () => emit('cellSelect', { ...cell, zoom: map?.getZoom() ?? 7 }))
    points.addLayer(marker)
  }
}

onMounted(() => {
  if (!element.value) return
  const selected = props.listing
  map = L.map(element.value, { scrollWheelZoom: true, preferCanvas: true, minZoom: 6, maxZoom: 19 })
    .setView(selected ? [selected.latitude, selected.longitude] : [47.02, 28.83], selected ? 16 : 7)
  L.tileLayer(import.meta.env.VITE_MAP_TILE_URL || 'https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    minZoom: 6,
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap contributors</a>',
  }).addTo(map)
  points = L.layerGroup().addTo(map)
  drawPoints()
  map.on('moveend', () => {
    if (zoomTimeout) clearTimeout(zoomTimeout)
    zoomTimeout = setTimeout(() => {
      if (!map) return
      const zoom = map.getZoom()
      const bounds = map.getBounds()
      emit('zoom', zoom)
      emit('viewport', {
        zoom,
        minLatitude: bounds.getSouth(),
        maxLatitude: bounds.getNorth(),
        minLongitude: bounds.getWest(),
        maxLongitude: bounds.getEast(),
      })
    }, 180)
  })
  requestAnimationFrame(() => {
    map?.invalidateSize()
    map?.fire('moveend')
  })
})

watch(() => [props.cells, props.listing, props.mapPoints] as const, drawPoints, { deep: true })
watch(() => props.focusedPoint, (value) => {
  if (!value || !map) return
  map.flyTo([value.latitude, value.longitude], Math.max(map.getZoom(), 16), { duration: 0.45 })
}, { deep: true })

onBeforeUnmount(() => {
  if (zoomTimeout) clearTimeout(zoomTimeout)
  map?.remove()
  map = undefined
  points = undefined
  renderedPointsKey = ''
})
</script>

<template>
  <div ref="element" class="leaflet-map" :style="{ height: `${height || 560}px` }" />
</template>

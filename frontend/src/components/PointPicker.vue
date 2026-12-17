<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as L from 'leaflet'
import 'leaflet/dist/leaflet.css'

// A small map where a click puts the property's point; the parent may also move it (e.g. to a district centre).
const props = defineProps<{ latitude: number | null; longitude: number | null; height?: number }>()
const emit = defineEmits<{ pick: [latitude: number, longitude: number] }>()

const element = ref<HTMLDivElement | null>(null)
let map: L.Map | undefined
let marker: L.CircleMarker | undefined

function place(lat: number | null, lon: number | null, pan: boolean) {
  if (!map) return
  if (lat === null || lon === null) {
    marker?.remove()
    marker = undefined
    return
  }
  if (!marker) marker = L.circleMarker([lat, lon], { radius: 9, color: '#0d5f4e', weight: 3, fillColor: '#16856d', fillOpacity: 0.85 }).addTo(map)
  else marker.setLatLng([lat, lon])
  if (pan) map.setView([lat, lon], Math.max(map.getZoom(), 14))
}

onMounted(() => {
  if (!element.value) return
  map = L.map(element.value, { scrollWheelZoom: false, minZoom: 6, maxZoom: 19 })
    .setView([props.latitude ?? 47.0105, props.longitude ?? 28.8638], props.latitude !== null ? 15 : 12)
  L.tileLayer(import.meta.env.VITE_MAP_TILE_URL || 'https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap contributors</a>',
  }).addTo(map)
  map.on('click', (event: L.LeafletMouseEvent) => emit('pick', event.latlng.lat, event.latlng.lng))
  place(props.latitude, props.longitude, false)
})

watch(() => [props.latitude, props.longitude] as const, ([lat, lon]) => place(lat, lon, true))

onBeforeUnmount(() => map?.remove())
</script>

<template>
  <div ref="element" class="leaflet-map point-picker" :style="{ height: `${height || 280}px` }"
       role="application" aria-label="Карта: нажмите, чтобы указать место объекта" />
</template>

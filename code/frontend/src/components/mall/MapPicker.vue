<template>
  <div class="map-picker" :style="{ height: height || '220px' }">
    <div v-if="!hasKey" class="map-fallback">
      地图未配置，可手动填写经纬度
    </div>
    <div v-else ref="mapEl" class="map"></div>
    <div v-if="hasKey" class="map-hint">点击地图选择位置，或拖动标记微调</div>
  </div>
</template>

<script setup lang="ts">
/** 管理端地图选点：点击/拖动标记设置自提点经纬度 */
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { hasMapKey as keyExists, tdtTileUrl } from '@/utils/map'

const props = defineProps<{
  lng?: number | null
  lat?: number | null
  height?: string
}>()
const emit = defineEmits<{ (e: 'change', lng: number, lat: number): void }>()

const hasKey = keyExists()
const mapEl = ref<HTMLDivElement>()
let map: L.Map | null = null
let marker: L.Marker | null = null

function icon() {
  return L.divIcon({
    className: 'tdt-marker-wrap',
    html: '<div class="tdt-marker pickup">📍</div>',
    iconSize: [34, 34], iconAnchor: [17, 34],
  })
}

function setMarker(lng: number, lat: number) {
  if (!map) return
  if (marker) marker.setLatLng([lat, lng])
  else {
    marker = L.marker([lat, lng], { icon: icon(), draggable: true }).addTo(map)
    marker.on('dragend', () => {
      const p = marker!.getLatLng()
      emit('change', Number(p.lng.toFixed(6)), Number(p.lat.toFixed(6)))
    })
  }
}

function initMap() {
  if (!hasKey || !mapEl.value || map) return
  const hasCoord = props.lng != null && props.lat != null
  const center: [number, number] = hasCoord ? [Number(props.lat), Number(props.lng)] : [39.9087, 116.3975]
  map = L.map(mapEl.value).setView(center, hasCoord ? 16 : 14)
  L.tileLayer(tdtTileUrl('vec'), {
    subdomains: '01234567', maxZoom: 18,
    attribution: '&copy; <a href="https://www.tianditu.gov.cn/" target="_blank">天地图</a>',
  }).addTo(map)
  L.tileLayer(tdtTileUrl('cva'), { subdomains: '01234567', maxZoom: 18 }).addTo(map)
  if (hasCoord) setMarker(Number(props.lng), Number(props.lat))
  map.on('click', (e: L.LeafletMouseEvent) => {
    setMarker(e.latlng.lng, e.latlng.lat)
    emit('change', Number(e.latlng.lng.toFixed(6)), Number(e.latlng.lat.toFixed(6)))
  })
}

onMounted(() => { nextTick(initMap) })
watch(() => [props.lng, props.lat], () => {
  if (props.lng != null && props.lat != null) setMarker(Number(props.lng), Number(props.lat))
})
onBeforeUnmount(() => {
  map?.remove()
  map = null
  marker = null
})
</script>

<style scoped>
.map-picker { width: 100%; border-radius: 8px; overflow: hidden; position: relative; }
.map { width: 100%; height: 100%; }
.map-fallback {
  height: 100%; display: flex; align-items: center; justify-content: center;
  background: #f5f7fa; color: #909399; font-size: 13px;
}
.map-hint {
  position: absolute; left: 8px; bottom: 8px; z-index: 500;
  background: rgba(255,255,255,.92); color: #606266; font-size: 12px;
  padding: 3px 8px; border-radius: 6px; box-shadow: 0 1px 4px rgba(0,0,0,.12);
}
</style>

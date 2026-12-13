<template>
  <div class="map-wrap" :class="{ clickable }" :style="{ height: height || '360px' }">
    <div v-if="!hasKey" class="map-fallback">
      <div class="fb-icon">🗺️</div>
      <div>地图未配置（VITE_TIANDITU_KEY）</div>
      <div class="fb-sub">不影响下单，请在下方自提点列表中选择</div>
    </div>
    <div v-else ref="mapEl" class="map"></div>
  </div>
</template>

<script setup lang="ts">
/** 自提点地图（Leaflet + 天地图 WMTS 瓦片；失败时由父级提供列表降级） */
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import type { MallPoi, PickupPoint } from '@/api/types'
import { hasMapKey as keyExists, tdtTileUrl, distanceMeters, escapeHtml } from '@/utils/map'

const props = defineProps<{
  points: PickupPoint[]
  home?: { lng?: number | null; lat?: number | null; address?: string | null } | null
  /** 浏览器实时定位坐标 */
  current?: { lng?: number | null; lat?: number | null } | null
  /** 天地图周边 POI（如多多买菜自提点） */
  pois?: MallPoi[]
  /** 是否允许点击地图选点（居民添加自提点） */
  clickable?: boolean
  height?: string
}>()

const emit = defineEmits<{ (e: 'pick', lng: number, lat: number): void }>()

const hasKey = keyExists()
const mapEl = ref<HTMLDivElement>()
let map: L.Map | null = null
let layerGroup: L.LayerGroup | null = null

function markerIcon(emoji: string, cls: string) {
  return L.divIcon({
    className: 'tdt-marker-wrap',
    html: `<div class="tdt-marker ${cls}">${emoji}</div>`,
    iconSize: [34, 34],
    iconAnchor: [17, 34],
  })
}

function initMap() {
  if (!hasKey || !mapEl.value || map) return
  const pts = props.points.filter(p => p.lng != null && p.lat != null)
  const home = props.home && props.home.lng != null && props.home.lat != null ? props.home : null
  const current = props.current && props.current.lng != null && props.current.lat != null ? props.current : null
  const center: [number, number] = current
    ? [Number(current.lat), Number(current.lng)]
    : pts.length ? [Number(pts[0].lat), Number(pts[0].lng)]
      : home ? [Number(home.lat), Number(home.lng)] : [39.9087, 116.3975]
  map = L.map(mapEl.value, { zoomControl: true, attributionControl: true }).setView(center, 15)
  L.tileLayer(tdtTileUrl('vec'), {
    subdomains: '01234567', maxZoom: 18,
    attribution: '&copy; <a href="https://www.tianditu.gov.cn/" target="_blank">天地图</a>',
  }).addTo(map)
  L.tileLayer(tdtTileUrl('cva'), { subdomains: '01234567', maxZoom: 18 }).addTo(map)
  layerGroup = L.layerGroup().addTo(map)
  map.on('click', (e: L.LeafletMouseEvent) => {
    if (props.clickable) {
      emit('pick', Number(e.latlng.lng.toFixed(6)), Number(e.latlng.lat.toFixed(6)))
    }
  })
  refresh()
}

function refresh() {
  if (!map || !layerGroup) return
  layerGroup.clearLayers()
  const pts = props.points.filter(p => p.lng != null && p.lat != null)
  const home = props.home && props.home.lng != null && props.home.lat != null ? props.home : null
  const current = props.current && props.current.lng != null && props.current.lat != null ? props.current : null
  const origin = current || home
  const allBounds: L.LatLngExpression[] = []    // 无实时定位时的视野
  const focusBounds: L.LatLngExpression[] = []  // 有实时定位时：只框住“我 + 周边POI”

  if (current) {
    L.marker([Number(current.lat), Number(current.lng)], { icon: markerIcon('📍', 'current') })
      .bindPopup('<b>我的位置</b><br/>浏览器实时定位')
      .addTo(layerGroup as L.LayerGroup)
    focusBounds.push([Number(current.lat), Number(current.lng)])
  }

  ;(props.pois || []).forEach(p => {
    const dist = origin
      ? distanceMeters(Number(origin.lng), Number(origin.lat), Number(p.lng), Number(p.lat))
      : p.distance
    L.marker([Number(p.lat), Number(p.lng)], { icon: markerIcon('🛒', 'poi') })
      .bindPopup(`<b>${escapeHtml(p.name)}</b><br/>${escapeHtml(p.address)}<br/>` +
        `距${current ? '您' : '家'}约 ${dist >= 1000 ? (dist / 1000).toFixed(1) + ' 公里' : dist + ' 米'}` +
        '<br/><span style="color:#909399">数据来自天地图</span>')
      .addTo(layerGroup as L.LayerGroup)
    focusBounds.push([Number(p.lat), Number(p.lng)])
  })

  pts.forEach(p => {
    let dist = ''
    if (origin) {
      const d = distanceMeters(Number(origin.lng), Number(origin.lat), Number(p.lng), Number(p.lat))
      dist = `<br/>距${current ? '您' : '家庭地址'}约 ${d >= 1000 ? (d / 1000).toFixed(1) + ' 公里' : d + ' 米'}`
    }
    const html = `<b>${escapeHtml(p.name)}</b><br/>${escapeHtml(p.address)}` +
      (p.open_hours ? `<br/>开放时间：${escapeHtml(p.open_hours)}` : '') +
      (p.phone ? `<br/>电话：${escapeHtml(p.phone)}` : '') + dist
    L.marker([Number(p.lat), Number(p.lng)], { icon: markerIcon('🏪', 'pickup') })
      .bindPopup(html).addTo(layerGroup as L.LayerGroup)
    allBounds.push([Number(p.lat), Number(p.lng)])
  })

  if (home) {
    L.marker([Number(home.lat), Number(home.lng)], { icon: markerIcon('🏠', 'home') })
      .bindPopup(`<b>我的家</b><br/>${escapeHtml(home.address || '')}`)
      .addTo(layerGroup as L.LayerGroup)
    allBounds.push([Number(home.lat), Number(home.lng)])
  }

  if (current) {
    if (focusBounds.length > 1) {
      map.fitBounds(L.latLngBounds(focusBounds).pad(0.3), { maxZoom: 16 })
    } else {
      map.setView([Number(current.lat), Number(current.lng)], 15)
    }
  } else if (allBounds.length > 1) {
    map.fitBounds(L.latLngBounds(allBounds).pad(0.25), { maxZoom: 17 })
  } else if (allBounds.length === 1) {
    map.setView(allBounds[0], 16)
  }
}

onMounted(() => { nextTick(initMap) })
watch(() => [props.points, props.home, props.current, props.pois], () => { refresh() }, { deep: true })
onBeforeUnmount(() => {
  map?.remove()
  map = null
  layerGroup = null
})
</script>

<style scoped>
.map-wrap { width: 100%; border-radius: 10px; overflow: hidden; position: relative; }
.map-wrap.clickable :deep(.leaflet-container) { cursor: crosshair; }
.map { width: 100%; height: 100%; }
.map-fallback {
  height: 100%; display: flex; flex-direction: column; align-items: center; justify-content: center;
  gap: 6px; background: #f5f7fa; color: #606266; font-size: 14px;
}
.fb-icon { font-size: 40px; }
.fb-sub { color: #909399; font-size: 12px; }
</style>

<style>
.tdt-marker-wrap { background: none; border: none; }
.tdt-marker {
  width: 34px; height: 34px; border-radius: 50% 50% 50% 4px;
  transform: rotate(-45deg);
  display: flex; align-items: center; justify-content: center;
  color: #fff; font-size: 16px; box-shadow: 0 3px 10px rgba(0,0,0,.25);
}
.tdt-marker > * { transform: rotate(45deg); }
.tdt-marker.pickup { background: #2f9e5b; }
.tdt-marker.home { background: #409eff; }
.tdt-marker.current { background: #409eff; }
.tdt-marker.poi { background: #e6802e; }
</style>

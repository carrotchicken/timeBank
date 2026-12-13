/**
 * 天地图地图工具（WMTS 瓦片）
 * - 密钥来自 .env.local 的 VITE_TIANDITU_KEY（浏览器端密钥，属正常暴露范围）
 * - 地图仅作增强：无密钥/瓦片加载失败时，页面使用自提点列表，不影响下单
 */
export const TIANDITU_KEY = (import.meta.env.VITE_TIANDITU_KEY || '').trim()

export function hasMapKey() {
  return !!TIANDITU_KEY
}

/** 天地图 WMTS 瓦片地址（layer: vec 矢量底图 / cva 注记） */
export function tdtTileUrl(layer: 'vec' | 'cva') {
  return `https://t{s}.tianditu.gov.cn/${layer}_w/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0` +
    `&LAYER=${layer}&STYLE=default&TILEMATRIXSET=w&FORMAT=tiles` +
    `&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}&tk=${TIANDITU_KEY}`
}

/** 两点间距离（米，Haversine） */
export function distanceMeters(aLng: number, aLat: number, bLng: number, bLat: number): number {
  const R = 6371000
  const rad = (d: number) => (d * Math.PI) / 180
  const dLat = rad(bLat - aLat)
  const dLng = rad(bLng - aLng)
  const s = Math.sin(dLat / 2) ** 2 +
    Math.cos(rad(aLat)) * Math.cos(rad(bLat)) * Math.sin(dLng / 2) ** 2
  return Math.round(2 * R * Math.asin(Math.sqrt(s)))
}

// ---------- 实时定位缓存（刷新页面后仍沿用上次定位） ----------
const LIVE_LOCATION_KEY = 'tb-live-location'

export function loadCachedLocation(): { lng: number; lat: number } | null {
  try {
    const raw = localStorage.getItem(LIVE_LOCATION_KEY)
    if (!raw) return null
    const d = JSON.parse(raw)
    if (typeof d.lng === 'number' && typeof d.lat === 'number') {
      return { lng: d.lng, lat: d.lat }
    }
  } catch { /* 忽略 */ }
  return null
}

export function saveCachedLocation(loc: { lng: number; lat: number } | null) {
  if (loc) localStorage.setItem(LIVE_LOCATION_KEY, JSON.stringify(loc))
  else localStorage.removeItem(LIVE_LOCATION_KEY)
}

export function escapeHtml(s?: string | null) {
  return (s || '').replace(/[&<>"']/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  }[c] as string))
}

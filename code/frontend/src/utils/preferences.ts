/**
 * 显示偏好：系统主题（主色 + 页面底色）与字体缩放
 * - 主题通过覆盖 Element Plus 的 --el-color-primary 系列变量实现整站换色；
 * - 字体缩放通过 html 的 zoom 实现，Element Plus 组件与弹窗（挂载在 body 下）一并缩放；
 * - 偏好保存在用户账号（后端）并缓存到 localStorage，刷新/换设备登录均可恢复。
 */

export interface ThemeDef {
  key: string
  name: string
  primary: string
  bg: string
}

export const THEMES: ThemeDef[] = [
  { key: 'blue', name: '海洋蓝', primary: '#409eff', bg: '#f4f7fc' },
  { key: 'green', name: '生机绿', primary: '#2f9e5b', bg: '#f4faf6' },
  { key: 'orange', name: '暖心橙', primary: '#e6802e', bg: '#fdf8f3' },
  { key: 'purple', name: '紫罗兰', primary: '#7b61ff', bg: '#f7f5ff' },
  { key: 'red', name: '中国红', primary: '#d64545', bg: '#fdf6f6' },
]

function hexToRgb(hex: string): [number, number, number] {
  const h = hex.replace('#', '')
  const v = h.length === 3 ? h.split('').map(c => c + c).join('') : h
  return [parseInt(v.slice(0, 2), 16), parseInt(v.slice(2, 4), 16), parseInt(v.slice(4, 6), 16)]
}

function rgbToHex(rgb: [number, number, number]): string {
  return '#' + rgb.map(v => Math.round(v).toString(16).padStart(2, '0')).join('')
}

/** 将 color 与 mixColor 按比例混合（ratio 为 mixColor 占比 0-1） */
function mix(color: string, mixColor: string, ratio: number): string {
  const a = hexToRgb(color)
  const b = hexToRgb(mixColor)
  return rgbToHex([
    a[0] + (b[0] - a[0]) * ratio,
    a[1] + (b[1] - a[1]) * ratio,
    a[2] + (b[2] - a[2]) * ratio,
  ])
}

export function getTheme(key?: string | null): ThemeDef {
  return THEMES.find(t => t.key === key) || THEMES[0]
}

/** 应用主题（主色 + 页面底色） */
export function applyTheme(key?: string | null) {
  const theme = getTheme(key)
  const root = document.documentElement
  root.style.setProperty('--el-color-primary', theme.primary)
  root.style.setProperty('--el-color-primary-light-3', mix(theme.primary, '#ffffff', 0.3))
  root.style.setProperty('--el-color-primary-light-5', mix(theme.primary, '#ffffff', 0.5))
  root.style.setProperty('--el-color-primary-light-7', mix(theme.primary, '#ffffff', 0.7))
  root.style.setProperty('--el-color-primary-light-8', mix(theme.primary, '#ffffff', 0.8))
  root.style.setProperty('--el-color-primary-light-9', mix(theme.primary, '#ffffff', 0.9))
  root.style.setProperty('--el-color-primary-dark-2', mix(theme.primary, '#000000', 0.2))
  root.style.setProperty('--tb-bg', theme.bg)
  localStorage.setItem('tb-theme', theme.key)
}

/** 应用字体缩放（80% - 130%） */
export function applyFontScale(scale?: number | null) {
  const s = Math.min(130, Math.max(80, Number(scale) || 100))
  document.documentElement.style.setProperty('zoom', String(s / 100))
  localStorage.setItem('tb-font-scale', String(s))
}

/** 根据登录用户信息应用偏好（登录 / 刷新用户信息后调用） */
export function applyPreferences(user?: { theme?: string | null; font_scale?: number | null } | null) {
  if (user?.theme) applyTheme(user.theme)
  if (user?.font_scale) applyFontScale(user.font_scale)
}

/** 页面启动时从本地缓存恢复（避免登录页/刷新时闪烁） */
export function loadLocalPreferences() {
  applyTheme(localStorage.getItem('tb-theme') || 'blue')
  applyFontScale(Number(localStorage.getItem('tb-font-scale') || 100))
}

// ---------- 默认头像：圆底纯色 + 姓名首字 ----------
export const AVATAR_COLORS = [
  '#5b8def', '#3aa675', '#e08b3e', '#8a6cf0',
  '#d95c5c', '#2f9e9e', '#b56bd9', '#6b7f99',
]

/** 根据账号稳定地取一个头像底色（同一用户每次一致） */
export function avatarColor(seed?: string | null): string {
  const text = seed || 'user'
  let hash = 0
  for (let i = 0; i < text.length; i++) {
    hash = (hash * 31 + text.charCodeAt(i)) >>> 0
  }
  return AVATAR_COLORS[hash % AVATAR_COLORS.length]
}

/** 头像文字：取姓名的第一个字 */
export function avatarText(name?: string | null, username?: string | null): string {
  const text = (name || username || '?').trim()
  return text.slice(0, 1)
}

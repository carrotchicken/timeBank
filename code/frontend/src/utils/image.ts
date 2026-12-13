/**
 * 图片占位工具：在没有真实图片时生成一个 SVG 占位图（data URI），
 * 之后可在管理后台填写图片 URL 或直接更新数据库 image 字段替换。
 */
function escapeXml(s: string) {
  return s.replace(/[&<>"']/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  }[c] as string))
}

export function placeholderImage(emoji = '🛍️', text = '', bg = '#eef4fb') {
  const label = escapeXml((text || '').slice(0, 12))
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="320" height="220">
    <rect width="320" height="220" rx="14" fill="${bg}"/>
    <text x="160" y="108" font-size="64" text-anchor="middle">${emoji}</text>
    <text x="160" y="162" font-size="18" fill="#7b8494"
      font-family="Microsoft YaHei, PingFang SC, sans-serif" text-anchor="middle">${label}</text>
  </svg>`
  return 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg)
}

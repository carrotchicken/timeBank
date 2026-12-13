/**
 * 闲置养老资源分类与占位图 emoji（用户端 / 管理端共用）
 * 分类名称需与后端 resource_categories.py、数据库 resources.category 保持一致。
 */
export const RESOURCE_CATEGORIES = [
  { name: '康复助行', emoji: '🦽', description: '轮椅、助行器、拐杖、洗澡椅等' },
  { name: '健康监测', emoji: '🩺', description: '血压计、血氧仪、血糖仪、理疗仪等' },
  { name: '居家生活', emoji: '🏠', description: '买菜车、取物器、放大镜、适老餐具等' },
  { name: '文娱休闲', emoji: '🎭', description: '棋牌、太极、书法、乐器等文娱用品' },
  { name: '活动场地', emoji: '🏟️', description: '棋牌室、书画室、休息室等活动场地' },
  { name: '便民工具', emoji: '🧰', description: '工具箱、手推车、理发工具等低频工具' },
]

/** 分类卡片背景色（浅色，保证老人阅读对比度） */
export const RESOURCE_CATEGORY_BG: Record<string, string> = {
  康复助行: '#eef7ff',
  健康监测: '#fff1f0',
  居家生活: '#f0f9eb',
  文娱休闲: '#fdf6ec',
  活动场地: '#f2f3f5',
  便民工具: '#f0f2ff',
}

const CATEGORY_EMOJI: Record<string, string> = Object.fromEntries(
  RESOURCE_CATEGORIES.map(c => [c.name, c.emoji]),
)

/** 按名称关键词挑选 emoji，让资源列表更直观 */
const NAME_EMOJI: Array<[RegExp, string]> = [
  [/轮椅/, '🦽'],
  [/助行|拐杖|腋拐/, '🦯'],
  [/洗澡椅/, '🪑'],
  [/坐便/, '🚽'],
  [/血压/, '🩺'],
  [/血氧/, '🫁'],
  [/血糖/, '🩸'],
  [/体温/, '🌡️'],
  [/理疗|艾灸/, '🔦'],
  [/按摩/, '💆'],
  [/手拉车|购物车/, '🛒'],
  [/手推车/, '🛒'],
  [/取物/, '🦾'],
  [/放大镜/, '🔍'],
  [/电话/, '☎️'],
  [/餐具|勺/, '🥄'],
  [/棋牌室/, '🀄'],
  [/象棋|围棋/, '♟️'],
  [/麻将/, '🀄'],
  [/太极|扇/, '🪭'],
  [/书法|毛笔/, '🖌️'],
  [/唱戏|收音/, '📻'],
  [/书画室/, '🎨'],
  [/休息室|床位/, '🛏️'],
  [/乒乓球/, '🏓'],
  [/图书|阅览/, '📚'],
  [/菜园/, '🌱'],
  [/理发/, '💈'],
  [/工具箱|工具/, '🧰'],
  [/电钻/, '🪛'],
  [/急救|应急/, '🧯'],
]

export function resourceEmoji(name?: string | null, category?: string | null) {
  for (const [re, emoji] of NAME_EMOJI) {
    if (re.test(name || '')) return emoji
  }
  return CATEGORY_EMOJI[category || ''] || '📦'
}

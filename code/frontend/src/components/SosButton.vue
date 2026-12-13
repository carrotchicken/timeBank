<template>
  <!-- 老人端全局悬浮「一键呼救」按钮（可拖动，位置自动记忆） -->
  <div ref="wrapRef" class="sos-wrap" :class="{ dragging }" :style="wrapStyle"
    title="按住可拖动到任意位置" @click="onClick"
    @pointerdown="onPointerDown" @pointermove="onPointerMove"
    @pointerup="onPointerUp" @pointercancel="onPointerUp">
    <div class="sos-btn">
      <div class="sos-icon">🆘</div>
      <div class="sos-text">一键呼救</div>
    </div>
  </div>

  <!-- 呼救确认 -->
  <el-dialog v-model="confirmVisible" title="紧急呼救" width="480px" :close-on-click-modal="false" class="sos-dialog">
    <el-alert type="warning" :closable="false" show-icon class="tips"
      title="点击下方红色按钮后，社区管理员和在线的志愿者会立即收到您的呼救信息" />
    <el-alert v-if="!info.address" type="error" :closable="false" show-icon class="tips"
      title="还没有填写家庭住址，志愿者将无法快速找到您"
      description="建议先到「平安打卡」页填写紧急信息（住址、联系人、病史）" />
    <div class="reason-label">请选择情况：</div>
    <el-radio-group v-model="reason" class="reason-group">
      <el-radio-button value="身体不适">身体不适</el-radio-button>
      <el-radio-button value="摔倒受伤">摔倒受伤</el-radio-button>
      <el-radio-button value="其他紧急情况">其他紧急情况</el-radio-button>
    </el-radio-group>
    <template #footer>
      <el-button size="large" @click="confirmVisible = false">取消</el-button>
      <el-button type="danger" size="large" :loading="sending" @click="onCall">立即呼救</el-button>
    </template>
  </el-dialog>

  <!-- 呼救状态（轮询 + WebSocket 实时更新） -->
  <el-dialog v-model="statusVisible" title="呼救进行中" width="460px" :close-on-click-modal="false"
    :show-close="call && (call.status === 'handled' || call.status === 'cancelled')">
    <div v-if="call" class="status-body">
      <div class="status-icon">
        <template v-if="call.status === 'triggered'">📢</template>
        <template v-else-if="call.status === 'responding'">🏃</template>
        <template v-else-if="call.status === 'handled'">✅</template>
        <template v-else>ℹ️</template>
      </div>
      <div class="status-title">{{ statusText }}</div>
      <div class="status-sub">
        <template v-if="call.status === 'triggered'">社区正在通知附近的志愿者，请保持电话畅通</template>
        <template v-else-if="call.status === 'responding'">志愿者 <b>{{ call.responder_name }}</b> 正在赶来（{{ fmt(call.responded_at) }} 响应）</template>
        <template v-else-if="call.status === 'handled'">{{ call.handle_note || '社区已处置完成' }}</template>
        <template v-else>本次呼救已取消</template>
      </div>
      <div class="status-addr">📍 {{ call.address || '（未填写住址）' }}</div>
    </div>
    <template #footer>
      <el-button v-if="call && (call.status === 'triggered' || call.status === 'responding')"
        @click="onCancel">取消呼救（误报）</el-button>
      <el-button type="primary" @click="statusVisible = false">关闭</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
/**
 * 老人端「一键呼救」：全局悬浮按钮 → 呼救（住址/病史自动快照）→ WebSocket 广播给在线志愿者
 * → 弹窗实时显示状态（谁在赶来 / 是否已处置），可取消误报。
 */
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { emergencyApi } from '@/api/modules'
import type { EmergencyCall } from '@/api/types'

const SOS_POS_KEY = 'tb-sos-position'

// ---------- 悬浮按钮拖动（鼠标 + 触屏） ----------
const wrapRef = ref<HTMLElement>()
const dragging = ref(false)
const pos = ref<{ left: number; top: number } | null>(loadSavedPos())
let dragState: {
  pointerId: number
  startX: number
  startY: number
  offsetX: number
  offsetY: number
  moved: boolean
} | null = null
let suppressClick = false

const wrapStyle = computed(() => pos.value
  ? { left: `${pos.value.left}px`, top: `${pos.value.top}px`, right: 'auto', bottom: 'auto' }
  : {})

function loadSavedPos(): { left: number; top: number } | null {
  try {
    const raw = localStorage.getItem(SOS_POS_KEY)
    if (!raw) return null
    const d = JSON.parse(raw)
    if (typeof d.left === 'number' && typeof d.top === 'number') return d
  } catch { /* 忽略 */ }
  return null
}

function clampPos(left: number, top: number) {
  const el = wrapRef.value
  const w = el?.offsetWidth || 116
  const h = el?.offsetHeight || 116
  const maxLeft = Math.max(4, window.innerWidth - w - 4)
  const maxTop = Math.max(4, window.innerHeight - h - 4)
  return {
    left: Math.min(Math.max(4, left), maxLeft),
    top: Math.min(Math.max(4, top), maxTop),
  }
}

function onPointerDown(e: PointerEvent) {
  if (e.button !== 0 && e.pointerType === 'mouse') return
  const el = wrapRef.value
  if (!el) return
  const rect = el.getBoundingClientRect()
  dragState = {
    pointerId: e.pointerId,
    startX: e.clientX,
    startY: e.clientY,
    offsetX: e.clientX - rect.left,
    offsetY: e.clientY - rect.top,
    moved: false,
  }
  dragging.value = true
  try { el.setPointerCapture?.(e.pointerId) } catch { /* 旧浏览器忽略 */ }
}

function onPointerMove(e: PointerEvent) {
  if (!dragState || e.pointerId !== dragState.pointerId) return
  const dx = e.clientX - dragState.startX
  const dy = e.clientY - dragState.startY
  if (!dragState.moved && Math.abs(dx) < 5 && Math.abs(dy) < 5) return
  dragState.moved = true
  pos.value = clampPos(e.clientX - dragState.offsetX, e.clientY - dragState.offsetY)
}

function onPointerUp(e: PointerEvent) {
  if (!dragState || e.pointerId !== dragState.pointerId) return
  const moved = dragState.moved
  dragState = null
  dragging.value = false
  try { wrapRef.value?.releasePointerCapture?.(e.pointerId) } catch { /* 忽略 */ }
  if (moved) {
    suppressClick = true
    if (pos.value) {
      localStorage.setItem(SOS_POS_KEY, JSON.stringify(pos.value))
    }
    // 触屏/部分浏览器不触发 click 时，稍后自动解除抑制
    window.setTimeout(() => { suppressClick = false }, 400)
  }
}

function onClick() {
  if (suppressClick) {
    suppressClick = false
    return
  }
  open()
}

function onResize() {
  if (pos.value) pos.value = clampPos(pos.value.left, pos.value.top)
}

onMounted(() => {
  window.addEventListener('resize', onResize)
  if (pos.value) pos.value = clampPos(pos.value.left, pos.value.top)
})

const confirmVisible = ref(false)
const statusVisible = ref(false)
const sending = ref(false)
const reason = ref('身体不适')
const call = ref<EmergencyCall | null>(null)
const info = ref<{ address?: string | null }>({})

let pollTimer: number | undefined

const statusText = computed(() => {
  switch (call.value?.status) {
    case 'triggered': return '呼救已发出，等待响应…'
    case 'responding': return '志愿者已响应！'
    case 'handled': return '已处置完成'
    case 'cancelled': return '呼救已取消'
    default: return ''
  }
})

function fmt(t?: string | null) {
  return t ? t.replace('T', ' ').slice(0, 16) : ''
}

async function open() {
  // 有进行中的呼救 → 直接看状态；否则发起新呼救
  const mine = await emergencyApi.mine()
  const active = mine.find(c => c.status === 'triggered' || c.status === 'responding')
  if (active) {
    call.value = active
    statusVisible.value = true
    startPoll()
    return
  }
  info.value = await emergencyApi.info()
  reason.value = '身体不适'
  confirmVisible.value = true
}

async function onCall() {
  sending.value = true
  try {
    const res = await emergencyApi.call(reason.value)
    call.value = res.call
    confirmVisible.value = false
    statusVisible.value = true
    ElMessage.success(res.message)
    startPoll()
  } finally {
    sending.value = false
  }
}

async function refreshStatus() {
  if (!call.value) return
  const fresh = await emergencyApi.detail(call.value.id)
  call.value = fresh
  if (fresh.status === 'handled' || fresh.status === 'cancelled') stopPoll()
}

function startPoll() {
  stopPoll()
  pollTimer = window.setInterval(refreshStatus, 5000)
}
function stopPoll() {
  if (pollTimer) { window.clearInterval(pollTimer); pollTimer = undefined }
}

async function onCancel() {
  if (!call.value) return
  await ElMessageBox.confirm('确定取消本次呼救吗？（仅当是误报时使用）', '取消呼救', { type: 'warning' })
  const res = await emergencyApi.cancel(call.value.id)
  call.value = res.call
  ElMessage.info(res.message)
  stopPoll()
}

// WebSocket 实时更新（由 EmergencyAlert 的全局事件转发）
function onWsEvent(e: Event) {
  const msg = (e as CustomEvent).detail
  if (msg?.call && call.value && msg.call.id === call.value.id && statusVisible.value) {
    call.value = msg.call
    if (msg.call.status === 'handled' || msg.call.status === 'cancelled') stopPoll()
  }
}

onMounted(() => window.addEventListener('tb-emergency', onWsEvent))
onUnmounted(() => {
  window.removeEventListener('tb-emergency', onWsEvent)
  window.removeEventListener('resize', onResize)
  stopPoll()
})
</script>

<style scoped>
.sos-wrap {
  position: fixed; right: 28px; bottom: 32px; z-index: 3000;
  cursor: grab; touch-action: none; user-select: none;
  will-change: left, top;
}
.sos-wrap.dragging { cursor: grabbing; }
.sos-wrap.dragging .sos-btn { transform: scale(1.04); transition: none; }
.sos-btn {
  width: 108px; height: 108px; border-radius: 50%;
  background: #d9001b;
  color: #fff; display: flex; flex-direction: column; align-items: center; justify-content: center;
  box-shadow: 0 8px 28px rgba(217, 0, 27, .5);
  border: 4px solid #fff;
  animation: sos-pulse 2s infinite;
  transition: transform .15s;
}
.sos-btn:hover { transform: scale(1.06); }
.sos-icon { font-size: 30px; line-height: 1; }
.sos-text { font-size: 16px; font-weight: 800; margin-top: 4px; letter-spacing: 1px; }
@keyframes sos-pulse {
  0% { box-shadow: 0 8px 28px rgba(217, 0, 27, .5); }
  50% { box-shadow: 0 8px 28px rgba(217, 0, 27, .5), 0 0 0 14px rgba(217, 0, 27, .12); }
  100% { box-shadow: 0 8px 28px rgba(217, 0, 27, .5); }
}
.tips { margin-bottom: 12px; }
.reason-label { margin: 4px 0 10px; color: #606266; font-size: 15px; }
.reason-group :deep(.el-radio-button__inner) { font-size: 15px; padding: 10px 18px; }
.status-body { text-align: center; padding: 8px 0 4px; }
.status-icon { font-size: 52px; }
.status-title { font-size: 22px; font-weight: 700; margin-top: 8px; color: #303133; }
.status-sub { color: #606266; margin-top: 8px; font-size: 15px; }
.status-addr { margin-top: 10px; color: #909399; }
</style>

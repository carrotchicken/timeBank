<template>
  <!-- 志愿者：收到呼救弹窗，可直接响应 -->
  <el-dialog v-model="alertVisible" title="🆘 收到紧急呼救" width="520px" :close-on-click-modal="false"
    class="sos-dialog">
    <div v-if="alertCall" class="sos-body">
      <el-alert type="error" :closable="false" show-icon
        :title="`${alertCall.elder_name} 发出紧急呼救`" :description="alertCall.reason || '紧急求助'" />
      <div class="sos-info">
        <div class="row"><span class="lbl">家庭住址</span><b class="addr">{{ alertCall.address || '（未填写）' }}</b></div>
        <div class="row"><span class="lbl">联系电话</span><span>{{ alertCall.elder_phone || '（未填写）' }}</span></div>
        <div class="row"><span class="lbl">紧急联系人</span><span>{{ alertCall.emergency_contact || '（未填写）' }}</span></div>
        <div class="row"><span class="lbl">病史/过敏</span><span>{{ alertCall.medical_note || '（未填写）' }}</span></div>
        <div class="row"><span class="lbl">呼救时间</span><span>{{ fmt(alertCall.created_at) }}</span></div>
      </div>
      <el-alert v-if="otherResponder" type="success" :closable="false" show-icon
        :title="`已有志愿者响应：${otherResponder}`" description="感谢配合，可前往协助或关注后续情况" />
    </div>
    <template #footer>
      <el-button @click="alertVisible = false">关闭</el-button>
      <el-button v-if="!otherResponder" type="danger" size="large" :loading="responding" @click="onRespond">
        我马上前往救助
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
/**
 * 全局紧急呼救实时提醒（挂在 MainLayout）：
 * - 用 JWT 建立 WebSocket 长连接，接收紧急呼救广播；
 * - 管理员：弹出通知，点击跳转「紧急呼救」处置页；
 * - 志愿者：弹出呼救详情弹窗，可一键「我马上前往救助」；
 * - 其他页面（老人端呼救弹窗、管理端列表）通过 window 事件 'tb-emergency' 联动刷新。
 */
import { onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElNotification } from 'element-plus'
import { emergencyApi } from '@/api/modules'
import type { EmergencyCall } from '@/api/types'
import { useUserStore } from '@/stores/user'

const userStore = useUserStore()
const router = useRouter()

const alertVisible = ref(false)
const alertCall = ref<EmergencyCall | null>(null)
const otherResponder = ref('')
const responding = ref(false)

let ws: WebSocket | null = null
let pingTimer: number | undefined
let reconnectTimer: number | undefined

function fmt(t?: string | null) {
  return t ? t.replace('T', ' ').slice(0, 16) : ''
}

function connect() {
  if (!userStore.isLoggedIn) return
  const token = localStorage.getItem('token') || ''
  const proto = location.protocol === 'https:' ? 'wss' : 'ws'
  try {
    ws = new WebSocket(`${proto}://${location.host}/api/ws?token=${encodeURIComponent(token)}`)
  } catch {
    scheduleReconnect()
    return
  }
  ws.onopen = () => {
    pingTimer = window.setInterval(() => {
      if (ws && ws.readyState === WebSocket.OPEN) ws.send('ping')
    }, 30000)
  }
  ws.onmessage = (ev) => {
    if (ev.data === 'pong') return
    let msg: any
    try { msg = JSON.parse(ev.data) } catch { return }
    // 广播给页面：老人端呼救弹窗 / 管理端列表自动刷新
    window.dispatchEvent(new CustomEvent('tb-emergency', { detail: msg }))
    handleMessage(msg)
  }
  ws.onclose = () => scheduleReconnect()
  ws.onerror = () => ws?.close()
}

function scheduleReconnect() {
  if (pingTimer) window.clearInterval(pingTimer)
  if (reconnectTimer) window.clearTimeout(reconnectTimer)
  reconnectTimer = window.setTimeout(connect, 5000)
}

function handleMessage(msg: any) {
  const call: EmergencyCall = msg?.call
  if (!call) return
  const me = userStore.user
  if (!me || me.id === call.elder_id) return          // 自己的呼救由老人端弹窗处理

  if (me.role === 'admin') {
    if (msg.type === 'emergency_new') {
      ElNotification({
        title: '🆘 紧急呼救', type: 'error', duration: 0,
        dangerouslyUseHTMLString: true,
        message: `<b>${call.elder_name}</b>（${call.address || '地址未填写'}）发出呼救：${call.reason || '紧急求助'}<br/>点击进入处置页面`,
        onClick: () => router.push('/admin/emergency'),
      })
    } else if (msg.type === 'emergency_update') {
      const statusText: Record<string, string> = {
        responding: `已被 ${call.responder_name} 响应`, handled: '已处置完成', cancelled: '已取消（误报）',
      }
      const text = statusText[call.status] || call.status
      ElNotification({ title: '呼救状态更新', type: 'warning', duration: 5000,
        message: `${call.elder_name} 的呼救：${text}`, onClick: () => router.push('/admin/emergency') })
    }
    return
  }

  if (me.role === 'volunteer') {
    if (msg.type === 'emergency_new') {
      alertCall.value = call
      otherResponder.value = ''
      alertVisible.value = true
    } else if (msg.type === 'emergency_update' && alertVisible.value && alertCall.value?.id === call.id) {
      alertCall.value = call
      otherResponder.value = call.responder_id && call.responder_id !== me.id ? (call.responder_name || '其他志愿者') : ''
    }
  }
}

async function onRespond() {
  if (!alertCall.value) return
  responding.value = true
  try {
    const res = await emergencyApi.respond(alertCall.value.id)
    ElMessage.success(res.message)
    alertVisible.value = false
  } finally {
    responding.value = false
  }
}

onMounted(connect)
onUnmounted(() => {
  if (pingTimer) window.clearInterval(pingTimer)
  if (reconnectTimer) window.clearTimeout(reconnectTimer)
  ws?.close()
})
</script>

<style scoped>
.sos-body { display: flex; flex-direction: column; gap: 12px; }
.sos-info { background: #fef0f0; border-radius: 8px; padding: 12px 16px; }
.sos-info .row { display: flex; padding: 4px 0; font-size: 15px; }
.sos-info .lbl { color: #909399; width: 90px; flex-shrink: 0; }
.sos-info .addr { color: #f56c6c; }
</style>

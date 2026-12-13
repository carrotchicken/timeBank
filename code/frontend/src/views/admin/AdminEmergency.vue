<template>
  <div>
    <el-card shadow="never">
      <div class="head-row">
        <span class="hint">紧急呼救台账：WebSocket 实时接收呼救，处置后可填写记录并从蓄水池向响应志愿者发放救助补助</span>
        <div>
          <el-radio-group v-model="statusFilter" @change="load">
            <el-radio-button value="">全部</el-radio-button>
            <el-radio-button value="triggered">待响应</el-radio-button>
            <el-radio-button value="responding">已响应</el-radio-button>
            <el-radio-button value="handled">已处置</el-radio-button>
            <el-radio-button value="cancelled">已取消</el-radio-button>
          </el-radio-group>
          <el-button type="primary" class="refresh" @click="load">刷新</el-button>
        </div>
      </div>

      <el-table :data="list" stripe :header-cell-style="{ background: '#f5f7fa' }"
        :row-class-name="rowClass">
        <el-table-column label="状态" width="110">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)" effect="dark">{{ statusText(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="elder_name" label="呼救人" width="100" />
        <el-table-column prop="elder_phone" label="联系电话" width="130" />
        <el-table-column prop="reason" label="呼救说明" min-width="140" show-overflow-tooltip />
        <el-table-column label="住址" min-width="160" show-overflow-tooltip>
          <template #default="{ row }">{{ row.address || '（未填写）' }}</template>
        </el-table-column>
        <el-table-column label="响应志愿者" width="120">
          <template #default="{ row }">
            <span v-if="row.responder_name">{{ row.responder_name }}</span>
            <span v-else class="hint">—</span>
          </template>
        </el-table-column>
        <el-table-column label="呼救时间" width="160">
          <template #default="{ row }">{{ fmt(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button size="small" @click="openDetail(row)">详情</el-button>
            <el-button v-if="isActive(row)" type="danger" size="small" @click="openHandle(row)">处置</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 详情（含病史/紧急联系人快照） -->
    <el-dialog v-model="detailVisible" title="呼救详情" width="560px">
      <el-descriptions v-if="current" :column="1" border>
        <el-descriptions-item label="呼救人">
          {{ current.elder_name }}（{{ current.elder_phone || '电话未填' }}）
        </el-descriptions-item>
        <el-descriptions-item label="呼救说明">{{ current.reason || '—' }}</el-descriptions-item>
        <el-descriptions-item label="家庭住址">{{ current.address || '（未填写）' }}</el-descriptions-item>
        <el-descriptions-item label="紧急联系人">{{ current.emergency_contact || '（未填写）' }}</el-descriptions-item>
        <el-descriptions-item label="病史/过敏">
          <span class="medical">{{ current.medical_note || '（未填写）' }}</span>
        </el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="statusType(current.status)">{{ statusText(current.status) }}</el-tag>
          <span v-if="current.responder_name" class="ml">响应：{{ current.responder_name }}（{{ fmt(current.responded_at) }}）</span>
        </el-descriptions-item>
        <el-descriptions-item label="处置记录">
          {{ current.handle_note || '—' }}
          <span v-if="current.reward_amount" class="ml">已发放救助补助 {{ current.reward_amount }} 时间分</span>
        </el-descriptions-item>
      </el-descriptions>
      <template #footer>
        <el-button v-if="current && isActive(current)" @click="onCancelCall">核实为误报，取消呼救</el-button>
        <el-button type="primary" @click="detailVisible = false">关闭</el-button>
      </template>
    </el-dialog>

    <!-- 处置 -->
    <el-dialog v-model="handleVisible" title="处置呼救" width="520px" :close-on-click-modal="false">
      <div v-if="current" class="handle-body">
        <el-alert type="warning" :closable="false" show-icon
          :title="`${current.elder_name} · ${current.address || '地址未填写'}`"
          :description="`电话：${current.elder_phone || '未填'}｜病史：${current.medical_note || '未填'}`" />
        <el-alert v-if="!current.responder_name" type="info" :closable="false" class="mt"
          title="尚无志愿者响应：可先电话联系老人或直接上门核实" />
        <el-form label-width="110px" class="mt">
          <el-form-item label="处置记录" required>
            <el-input v-model="handleForm.note" type="textarea" :rows="3" maxlength="200" show-word-limit
              placeholder="如：已电话核实，老人安好 / 已上门送医…" />
          </el-form-item>
          <el-form-item label="救助补助">
            <el-input-number v-model="handleForm.reward_amount" :min="0" :max="600" :step="10" :precision="0"
              :disabled="!current.responder_name" />
            <span class="hint ml">分，从公共蓄水池发放给响应志愿者（1 小时 = 60 分，0=不发放）</span>
          </el-form-item>
        </el-form>
      </div>
      <template #footer>
        <el-button @click="handleVisible = false">取消</el-button>
        <el-button type="danger" :loading="handling" @click="onHandle">确认处置</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
/**
 * 紧急呼救处置台：WebSocket 实时刷新（监听全局 'tb-emergency' 事件）+ 定时兜底轮询
 */
import { onMounted, onUnmounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { adminApi, emergencyApi } from '@/api/modules'
import type { EmergencyCall } from '@/api/types'

const list = ref<EmergencyCall[]>([])
const statusFilter = ref('')
const detailVisible = ref(false)
const handleVisible = ref(false)
const handling = ref(false)
const current = ref<EmergencyCall | null>(null)
const handleForm = reactive({ note: '', reward_amount: 0 })

let timer: number | undefined

function fmt(t?: string | null) {
  return t ? t.replace('T', ' ').slice(0, 16) : '—'
}
function isActive(c: EmergencyCall) {
  return c.status === 'triggered' || c.status === 'responding'
}
function statusText(s: string) {
  return { triggered: '待响应', responding: '已响应', handled: '已处置', cancelled: '已取消' }[s] || s
}
function statusType(s: string) {
  return ({ triggered: 'danger', responding: 'warning', handled: 'success', cancelled: 'info' } as Record<string, any>)[s] || 'info'
}
function rowClass({ row }: { row: EmergencyCall }) {
  return isActive(row) ? 'active-row' : ''
}

async function load() {
  list.value = await adminApi.emergencyCalls({ status: statusFilter.value || undefined })
}

function openDetail(row: EmergencyCall) {
  current.value = row
  detailVisible.value = true
}

function openHandle(row: EmergencyCall) {
  current.value = row
  handleForm.note = ''
  handleForm.reward_amount = row.responder_name ? 60 : 0
  handleVisible.value = true
}

async function onHandle() {
  if (!current.value) return
  if (!handleForm.note.trim()) {
    ElMessage.warning('请填写处置记录')
    return
  }
  handling.value = true
  try {
    const res = await adminApi.handleEmergency(current.value.id, handleForm.note, handleForm.reward_amount)
    ElMessage.success(res.message)
    handleVisible.value = false
    detailVisible.value = false
    load()
  } finally {
    handling.value = false
  }
}

async function onCancelCall() {
  if (!current.value) return
  await ElMessageBox.confirm('确认将该呼救标记为误报并取消吗？', '取消呼救', { type: 'warning' })
  const res = await emergencyApi.cancel(current.value.id)
  ElMessage.info(res.message)
  detailVisible.value = false
  load()
}

function onWsEvent() {
  load()
}

onMounted(() => {
  load()
  window.addEventListener('tb-emergency', onWsEvent)
  timer = window.setInterval(load, 15000)   // 兜底轮询
})
onUnmounted(() => {
  window.removeEventListener('tb-emergency', onWsEvent)
  if (timer) window.clearInterval(timer)
})
</script>

<style scoped>
.head-row { display: flex; justify-content: space-between; align-items: center; margin-bottom: 14px; }
.refresh { margin-left: 12px; }
.hint { color: #909399; font-size: 13px; }
.medical { color: #f56c6c; }
.ml { margin-left: 12px; }
.mt { margin-top: 12px; }
.handle-body { display: flex; flex-direction: column; }
:deep(.active-row) { background: #fef0f0 !important; }
</style>

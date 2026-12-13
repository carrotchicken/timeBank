<template>
  <div>
    <el-tabs v-model="tab" @tab-change="load">
      <el-tab-pane label="服务审核" name="services">
        <el-table :data="services" stripe>
          <el-table-column prop="title" label="服务标题" min-width="200" />
          <el-table-column prop="category" label="类型" width="100" />
          <el-table-column prop="publisher_name" label="发布人" width="100" />
          <el-table-column label="服务时间" width="170">
            <template #default="{ row }">{{ fmt(row.service_time) }}</template>
          </el-table-column>
          <el-table-column prop="address" label="地点" min-width="150" show-overflow-tooltip />
          <el-table-column prop="estimated_hours" label="时长(h)" width="80" />
          <el-table-column label="需支付(分)" width="100">
            <template #default="{ row }">{{ row.need_points }}</template>
          </el-table-column>
          <el-table-column label="发布人余额(分)" width="130">
            <template #default="{ row }">
              <el-tag :type="row.enough_balance ? 'success' : 'danger'" size="small">
                {{ row.enough_balance ? '余额充足' : '余额不足' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="230">
            <template #default="{ row }">
              <el-button size="small" @click="openDetail(row)">详情</el-button>
              <el-button type="success" size="small" @click="auditService(row, true)">通过</el-button>
              <el-button type="danger" size="small" @click="auditService(row, false)">驳回</el-button>
            </template>
          </el-table-column>
        </el-table>
        <el-empty v-if="!services.length" description="暂无待审核的服务" />
      </el-tab-pane>

      <el-tab-pane label="资源审核" name="resources">
        <el-table :data="resources" stripe>
          <el-table-column prop="name" label="资源名称" min-width="160" />
          <el-table-column prop="category" label="分类" width="110" />
          <el-table-column prop="publisher_name" label="共享人" width="110" />
          <el-table-column prop="location" label="位置" min-width="160" />
          <el-table-column prop="price_per_slot" label="价格(币/档)" width="110" />
          <el-table-column label="操作" width="170">
            <template #default="{ row }">
              <el-button type="success" size="small" @click="auditResource(row.id, true)">通过</el-button>
              <el-button type="danger" size="small" @click="auditResource(row.id, false)">驳回</el-button>
            </template>
          </el-table-column>
        </el-table>
        <el-empty v-if="!resources.length" description="暂无待审核的资源" />
      </el-tab-pane>

      <el-tab-pane label="活动审核" name="activities">
        <el-table :data="activities" stripe>
          <el-table-column prop="title" label="活动标题" min-width="180" show-overflow-tooltip />
          <el-table-column prop="category" label="分类" width="110" />
          <el-table-column prop="organizer_name" label="发起人" width="110" />
          <el-table-column label="活动时间" width="170">
            <template #default="{ row }">{{ fmt(row.start_time) }}</template>
          </el-table-column>
          <el-table-column prop="location" label="地点" min-width="150" show-overflow-tooltip />
          <el-table-column label="人数上限" width="100">
            <template #default="{ row }">{{ row.capacity || '不限' }}</template>
          </el-table-column>
          <el-table-column label="志愿岗位" width="150">
            <template #default="{ row }">
              <template v-if="row.need_volunteer">
                <span>{{ row.volunteer_slots }} 个 / 补助 {{ row.volunteer_reward }} 分</span>
                <el-tag v-if="row.allow_elder_volunteer" size="small" type="success" effect="plain">允许银龄</el-tag>
              </template>
              <span v-else class="hint">无</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="170">
            <template #default="{ row }">
              <el-button type="success" size="small" @click="auditActivity(row, true)">通过</el-button>
              <el-button type="danger" size="small" @click="auditActivity(row, false)">驳回</el-button>
            </template>
          </el-table-column>
        </el-table>
        <el-empty v-if="!activities.length" description="暂无待审核的活动" />
      </el-tab-pane>
    </el-tabs>

    <!-- 服务需求详情弹窗：核对内容 + 发布人余额是否够支付 -->
    <el-dialog v-model="detailVisible" title="服务需求详情" width="640px">
      <template v-if="current">
        <el-descriptions :column="isMobile ? 1 : 2" border>
          <el-descriptions-item label="服务标题" :span="2">
            <b>{{ current.title }}</b>
          </el-descriptions-item>
          <el-descriptions-item label="服务类型">{{ current.category }}</el-descriptions-item>
          <el-descriptions-item label="服务时间">{{ fmt(current.service_time) }}</el-descriptions-item>
          <el-descriptions-item label="服务地点">{{ current.address }}</el-descriptions-item>
          <el-descriptions-item label="预估时长">
            {{ hoursText(current.estimated_hours) }} 小时（需 {{ current.need_points }} 分）
          </el-descriptions-item>
          <el-descriptions-item label="发布人">
            {{ current.publisher_name }}（{{ current.publisher_username }}）
          </el-descriptions-item>
          <el-descriptions-item label="时间分余额">
            <b :style="{ color: current.enough_balance ? '#67c23a' : '#f56c6c' }">
              {{ current.publisher_balance }} 分
            </b>
          </el-descriptions-item>
          <el-descriptions-item label="需求描述" :span="2">
            {{ current.description || '（未填写）' }}
          </el-descriptions-item>
        </el-descriptions>

        <el-alert v-if="current.enough_balance" type="success" :closable="false" show-icon class="balance-tip"
          title="发布人时间分余额充足"
          :description="`当前余额 ${current.publisher_balance} 分，足以支付本需求（需 ${current.need_points} 分），内容合规即可通过。`" />
        <el-alert v-else type="error" :closable="false" show-icon class="balance-tip"
          title="发布人时间分余额不足"
          :description="`当前余额 ${current.publisher_balance} 分，不足以支付本需求（需 ${current.need_points} 分）。建议驳回，并提示其通过接单或向好友借时间分补充。`" />

        <div class="dialog-actions">
          <el-button type="danger" @click="auditService(current, false)">驳回</el-button>
          <el-button type="success" @click="auditService(current, true)">审核通过</el-button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { adminApi } from '@/api/modules'
import { useIsMobile } from '@/composables/useIsMobile'

const isMobile = useIsMobile()

const tab = ref('services')
const services = ref<any[]>([])
const resources = ref<any[]>([])
const activities = ref<any[]>([])
const detailVisible = ref(false)
const current = ref<any>(null)

function fmt(t: string) {
  return t ? t.replace('T', ' ').slice(0, 16) : ''
}
function hoursText(v: number | string) {
  const n = Number(v)
  return Number.isInteger(n) ? String(n) : n.toFixed(1)
}

async function load() {
  if (tab.value === 'services') {
    services.value = await adminApi.pendingServices()
  } else if (tab.value === 'resources') {
    resources.value = await adminApi.pendingResources()
  } else {
    activities.value = await adminApi.pendingActivities()
  }
}

async function auditActivity(row: any, approve: boolean) {
  let remark = ''
  if (approve) {
    remark = '内容合规'
  } else {
    try {
      const { value } = await ElMessageBox.prompt('请填写驳回原因（发起人可见）：', '驳回活动', {
        inputValue: '活动信息不完整',
        inputValidator: (v: string) => (v && v.trim().length >= 2) || '请填写驳回原因（至少 2 个字）',
        confirmButtonText: '确认驳回',
        cancelButtonText: '取消',
      })
      remark = value
    } catch {
      return
    }
  }
  await adminApi.auditActivity(row.id, approve, remark)
  ElMessage.success(approve ? '已通过，活动发布' : '已驳回')
  load()
}

function openDetail(row: any) {
  current.value = row
  detailVisible.value = true
}

async function auditService(row: any, approve: boolean) {
  let remark = ''
  if (approve) {
    // 余额不足时二次提醒（审核通过后仍需余额充足才能结算）
    if (!row.enough_balance) {
      try {
        await ElMessageBox.confirm(
          `发布人「${row.publisher_name}」当前余额 ${row.publisher_balance} 分，不足以支付本需求（需 ${row.need_points} 分）。\n通过后若余额仍不足，将无法完成结算。确定通过吗？`,
          '余额不足提醒',
          { type: 'warning', confirmButtonText: '仍要通过', cancelButtonText: '取消' },
        )
      } catch {
        return
      }
    }
    remark = '内容合规'
  } else {
    try {
      const { value } = await ElMessageBox.prompt('请填写驳回原因（发布者可见）：', '驳回需求', {
        inputValue: row.enough_balance
          ? '不符合发布规范'
          : `时间分余额不足（当前 ${row.publisher_balance} 分，本需求需 ${row.need_points} 分），请通过接单或向好友借时间分补充后再发布`,
        inputValidator: (v: string) => (v && v.trim().length >= 2) || '请填写驳回原因（至少 2 个字）',
        confirmButtonText: '确认驳回',
        cancelButtonText: '取消',
      })
      remark = value
    } catch {
      return
    }
  }
  await adminApi.auditService(row.id, approve, remark)
  ElMessage.success(approve ? '已通过' : '已驳回')
  detailVisible.value = false
  load()
}

async function auditResource(id: number, approve: boolean) {
  await adminApi.auditResource(id, approve, approve ? '信息完整' : '信息不完整')
  ElMessage.success(approve ? '已通过' : '已驳回')
  load()
}

onMounted(load)
</script>

<style scoped>
.balance-tip { margin-top: 16px; }
.dialog-actions { margin-top: 20px; text-align: right; }
.hint { color: #909399; font-size: 13px; }
</style>

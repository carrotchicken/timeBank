<template>
  <div class="admin-pool">
    <!-- 池子总览 -->
    <el-row :gutter="16">
      <el-col :xs="24" :sm="8">
        <el-card shadow="never" class="balance-card">
          <div class="bc-label">蓄水池当前余额</div>
          <div class="bc-num">{{ overview.balance }}</div>
          <div class="bc-tip">时间分 · 仅可用于补助特困老人</div>
        </el-card>
      </el-col>
      <el-col :xs="24" :sm="8">
        <el-card shadow="never" class="stat-card">
          <div class="stat-num" style="color: #67c23a">+{{ overview.total_donated }}</div>
          <div class="stat-label">累计捐赠（{{ overview.donor_count }} 位爱心居民）</div>
        </el-card>
      </el-col>
      <el-col :xs="24" :sm="8">
        <el-card shadow="never" class="stat-card">
          <div class="stat-num" style="color: #e6a23c">-{{ overview.total_granted }}</div>
          <div class="stat-label">累计补助（{{ overview.aided_count }} 位受助老人）</div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 发放补助 -->
    <el-card shadow="never">
      <template #header><span>发放补助（从蓄水池定向补助特困老人）</span></template>
      <el-alert type="warning" :closable="false" show-icon class="grant-tip"
        title="补助对象应为无能力通过服务赚取时间分的特困老人；补助理由会写入公开台账，所有居民可见" />
      <el-form :model="grantForm" label-width="110px" class="grant-form">
        <el-form-item label="受助老人">
          <el-select v-model="grantForm.user_id" filterable placeholder="搜索姓名或账号" style="width: 280px">
            <el-option v-for="u in candidates" :key="u.id"
              :label="`${u.real_name}（${u.username}）`" :value="u.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="补助数量">
          <el-input-number v-model="grantForm.amount" :min="10" :step="10" :precision="0" :max="overview.balance || 10" />
          <span class="hint">当前池子余额 {{ overview.balance }}</span>
        </el-form-item>
        <el-form-item label="补助理由">
          <el-input v-model="grantForm.reason" type="textarea" :rows="2" maxlength="100" show-word-limit
            placeholder="如：特困老人，无行动能力无法参与服务赚取时间分" style="width: 520px" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="submitting" @click="onGrant">确认发放</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 公开台账 -->
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>蓄水池台账（捐赠与补助全记录）</span>
          <el-radio-group v-model="filter" size="small">
            <el-radio-button value="">全部</el-radio-button>
            <el-radio-button value="pool_donate">捐赠</el-radio-button>
            <el-radio-button value="pool_grant">补助</el-radio-button>
          </el-radio-group>
        </div>
      </template>
      <el-table :data="records" stripe>
        <el-table-column label="类型" width="130">
          <template #default="{ row }">
            <el-tag :type="row.type === 'pool_donate' ? 'success' : 'warning'">{{ row.type_text }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="user_name" label="捐赠人 / 受助人" width="140" />
        <el-table-column label="时间分" width="110">
          <template #default="{ row }">
            <span :style="{ color: row.type === 'pool_donate' ? '#67c23a' : '#e6a23c', fontWeight: 700 }">
              {{ row.type === 'pool_donate' ? '+' : '-' }}{{ row.amount }}
            </span>
          </template>
        </el-table-column>
        <el-table-column prop="remark" label="留言 / 补助理由" min-width="280" show-overflow-tooltip />
        <el-table-column label="时间" width="170">
          <template #default="{ row }">{{ fmt(row.created_at) }}</template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!records.length" description="暂无记录" />
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { adminApi, poolApi } from '@/api/modules'
import type { PoolOverview, PoolRecord, User } from '@/api/types'

const overview = ref<PoolOverview>({
  balance: 0, total_donated: 0, total_granted: 0, donor_count: 0, aided_count: 0, my_donated: 0,
})
const allRecords = ref<PoolRecord[]>([])
const users = ref<User[]>([])
const submitting = ref(false)
const filter = ref('')
const grantForm = reactive({ user_id: undefined as number | undefined, amount: 5, reason: '' })

const records = computed(() =>
  filter.value ? allRecords.value.filter(r => r.type === filter.value) : allRecords.value)
const candidates = computed(() => users.value.filter(u => u.role !== 'admin'))
const currentUser = computed(() => users.value.find(u => u.id === grantForm.user_id))

function fmt(t?: string | null) {
  return t ? t.replace('T', ' ').slice(0, 16) : '—'
}

async function load() {
  const [ov, rec, us] = await Promise.all([
    poolApi.overview(),
    poolApi.records({ page: 1, size: 50 }),
    adminApi.users({ page: 1, size: 100 }),
  ])
  overview.value = ov
  allRecords.value = rec.items
  users.value = us.items
}

async function onGrant() {
  if (!grantForm.user_id) {
    ElMessage.warning('请选择受助老人')
    return
  }
  if (!grantForm.reason.trim() || grantForm.reason.trim().length < 2) {
    ElMessage.warning('请填写补助理由（会写入公开台账）')
    return
  }
  await ElMessageBox.confirm(
    `确认从蓄水池发放 ${grantForm.amount} 时间分给「${currentUser.value?.real_name}」？该记录将写入公开台账。`,
    '发放补助', { type: 'warning' },
  )
  submitting.value = true
  try {
    const res = await adminApi.poolGrant({
      user_id: grantForm.user_id, amount: grantForm.amount, reason: grantForm.reason.trim(),
    })
    ElMessage.success(res.message)
    grantForm.reason = ''
    grantForm.user_id = undefined
    grantForm.amount = 60
    await load()
  } finally {
    submitting.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.admin-pool { display: flex; flex-direction: column; gap: 16px; }
.balance-card { background: #e6a23c; color: #fff; }
.balance-card :deep(.el-card__body) { padding: 18px 20px; }
.bc-label { font-size: 14px; opacity: .95; }
.bc-num { font-size: 40px; font-weight: 800; margin: 6px 0; }
.bc-tip { font-size: 12px; opacity: .9; }
.stat-card { text-align: center; }
.stat-num { font-size: 30px; font-weight: 700; margin-top: 6px; }
.stat-label { color: #909399; font-size: 13px; margin-top: 6px; }
.grant-tip { margin-bottom: 16px; }
.grant-form { margin-top: 4px; }
.hint { color: #909399; font-size: 12px; margin-left: 8px; }
.card-header { display: flex; justify-content: space-between; align-items: center; }
</style>

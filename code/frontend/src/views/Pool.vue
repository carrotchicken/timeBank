<template>
  <div class="pool-page">
    <!-- 池子总览卡片 -->
    <el-card shadow="never" class="overview-card">
      <div class="ov-left">
        <div class="ov-label">社区公共互助蓄水池 · 当前余额</div>
        <div class="ov-num">{{ overview.balance }}</div>
        <div class="ov-tip">由社区居民自愿捐赠，经管理员审核后定向补助特困老人</div>
      </div>
      <div class="ov-right">
        <el-button type="warning" size="large" class="donate-btn" @click="donateVisible = true">
          ❤ 我要捐赠
        </el-button>
        <div class="my-donated">我已累计捐赠 <b>{{ overview.my_donated }}</b> 时间分</div>
      </div>
    </el-card>

    <!-- 统计 -->
    <el-row :gutter="16">
      <el-col :xs="12" :sm="6">
        <el-card shadow="never" class="stat-card">
          <div class="stat-num" style="color: #67c23a">+{{ overview.total_donated }}</div>
          <div class="stat-label">累计捐赠</div>
        </el-card>
      </el-col>
      <el-col :xs="12" :sm="6">
        <el-card shadow="never" class="stat-card">
          <div class="stat-num" style="color: #e6a23c">-{{ overview.total_granted }}</div>
          <div class="stat-label">累计补助</div>
        </el-card>
      </el-col>
      <el-col :xs="12" :sm="6">
        <el-card shadow="never" class="stat-card">
          <div class="stat-num">{{ overview.donor_count }}</div>
          <div class="stat-label">爱心捐赠人（位）</div>
        </el-card>
      </el-col>
      <el-col :xs="12" :sm="6">
        <el-card shadow="never" class="stat-card">
          <div class="stat-num">{{ overview.aided_count }}</div>
          <div class="stat-label">受助老人（位）</div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 说明 -->
    <el-alert type="info" :closable="false" show-icon class="rule-tip"
      title="蓄水池规则（公开透明）"
      description="① 捐赠完全自愿，捐赠的时间分进入公共池后不可指定给某个人（防止人情寻租）；② 池中的每一笔支出都由管理员填写理由并记入台账，所有人都能查看；③ 补助对象为无能力赚取时间分的特困老人。" />

    <!-- 公开台账 -->
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>公开台账（每一笔捐赠与补助都可追溯）</span>
          <el-radio-group v-model="filter" size="small" @change="load">
            <el-radio-button value="">全部</el-radio-button>
            <el-radio-button value="pool_donate">只看捐赠</el-radio-button>
            <el-radio-button value="pool_grant">只看补助</el-radio-button>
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
        <el-table-column prop="remark" label="留言 / 补助理由" min-width="260" show-overflow-tooltip />
        <el-table-column label="时间" width="170">
          <template #default="{ row }">{{ fmt(row.created_at) }}</template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!records.length" description="蓄水池还没有记录，欢迎成为第一位捐赠人 ❤" />
      <el-pagination v-model:current-page="page" :page-size="10" :total="total" layout="prev, pager, next"
        class="pager" @current-change="load" />
    </el-card>

    <!-- 捐赠弹窗 -->
    <el-dialog v-model="donateVisible" title="向社区互助蓄水池捐赠时间分" width="480px">
      <el-form label-width="90px">
        <el-form-item label="捐赠数量">
          <el-input-number v-model="donateAmount" :min="10" :step="10" :precision="0" :max="userStore.balance || 6000" />
          <span class="hint">我的余额：{{ userStore.balance }}</span>
        </el-form-item>
        <el-form-item label="捐赠留言">
          <el-input v-model="donateRemark" type="textarea" :rows="3" maxlength="50" show-word-limit
            placeholder="如：给社区的老人们出点力（选填）" />
        </el-form-item>
      </el-form>
      <el-alert type="warning" :closable="false" class="dlg-tip"
        title="捐赠后时间分将进入公共池，不可撤回、不可指定受益人" />
      <template #footer>
        <el-button @click="donateVisible = false">取消</el-button>
        <el-button type="warning" :loading="submitting" @click="onDonate">确认捐赠</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { poolApi } from '@/api/modules'
import type { PoolOverview, PoolRecord } from '@/api/types'
import { useUserStore } from '@/stores/user'

const userStore = useUserStore()
const overview = ref<PoolOverview>({
  balance: 0, total_donated: 0, total_granted: 0, donor_count: 0, aided_count: 0, my_donated: 0,
})
const allRecords = ref<PoolRecord[]>([])
const page = ref(1)
const total = ref(0)
const filter = ref('')
const donateVisible = ref(false)
const donateAmount = ref(60)
const donateRemark = ref('')
const submitting = ref(false)

const records = computed(() =>
  filter.value ? allRecords.value.filter(r => r.type === filter.value) : allRecords.value)

function fmt(t?: string | null) {
  return t ? t.replace('T', ' ').slice(0, 16) : '—'
}

async function load() {
  const [ov, rec] = await Promise.all([poolApi.overview(), poolApi.records({ page: page.value, size: 10 })])
  overview.value = ov
  allRecords.value = rec.items
  total.value = rec.total
}

async function onDonate() {
  if (!donateAmount.value || donateAmount.value <= 0) {
    ElMessage.warning('请填写捐赠数量')
    return
  }
  submitting.value = true
  try {
    await poolApi.donate(donateAmount.value, donateRemark.value || undefined)
    ElMessage.success(`已捐赠 ${donateAmount.value} 时间分，感谢您的爱心 ❤`)
    donateVisible.value = false
    donateRemark.value = ''
    donateAmount.value = 60
    await userStore.refresh()
    await load()
  } finally {
    submitting.value = false
  }
}

onMounted(async () => {
  await userStore.refresh()
  await load()
})
</script>

<style scoped>
.pool-page { display: flex; flex-direction: column; gap: 16px; }
.overview-card {
  background: #e6a23c; color: #fff; border: none;
}
.overview-card :deep(.el-card__body) { display: flex; align-items: center; justify-content: space-between; }
.ov-label { font-size: 15px; opacity: .95; }
.ov-num { font-size: 52px; font-weight: 800; margin: 6px 0; }
.ov-tip { font-size: 12.5px; opacity: .9; }
.ov-right { text-align: center; }
.donate-btn { font-size: 17px; padding: 22px 26px; }
.my-donated { margin-top: 10px; font-size: 13px; }
.stat-card { text-align: center; }
.stat-num { font-size: 30px; font-weight: 700; }
.stat-label { color: #909399; font-size: 13px; margin-top: 4px; }
.rule-tip { border-radius: 8px; }
.card-header { display: flex; justify-content: space-between; align-items: center; }
.pager { margin-top: 16px; justify-content: flex-end; }
.hint { color: #909399; font-size: 12px; margin-left: 8px; }
.dlg-tip { margin-top: 4px; }
</style>

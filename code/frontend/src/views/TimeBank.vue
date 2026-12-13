<template>
  <div class="timebank">
    <!-- 余额卡片 -->
    <el-row :gutter="16" class="top-cards">
      <el-col :xs="24" :sm="8">
        <el-card shadow="never" class="balance-card">
          <div class="balance-label">我的时间分余额</div>
          <div class="balance-num">{{ userStore.balance }}</div>
          <div class="balance-tip">通过提供服务赚取，用于预约资源与兑换</div>
        </el-card>
      </el-col>
      <el-col :xs="24" :sm="8">
        <el-card shadow="never" class="stat-card">
          <div class="stat-label">累计收入</div>
          <div class="stat-num" style="color: #67c23a">+{{ income }}</div>
        </el-card>
      </el-col>
      <el-col :xs="24" :sm="8">
        <el-card shadow="never" class="stat-card">
          <div class="stat-label">累计支出</div>
          <div class="stat-num" style="color: #f56c6c">{{ expense > 0 ? '-' + expense : '0' }}</div>
        </el-card>
      </el-col>
    </el-row>

    <el-card shadow="never">
      <el-tabs v-model="tab" @tab-change="onTabChange">
        <!-- 收支明细 -->
        <el-tab-pane label="收支明细" name="tx">
          <div class="card-header">
            <span>收支明细</span>
            <el-select v-model="typeFilter" placeholder="全部类型" clearable style="width: 160px" @change="load">
              <el-option v-for="(t, k) in typeMap" :key="k" :label="t" :value="k" />
            </el-select>
          </div>
          <el-table :data="transactions" stripe>
            <el-table-column label="类型" width="140">
              <template #default="{ row }">
                <el-tag :type="tagType(row.type)">{{ typeMap[row.type as string] }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="remark" label="说明" min-width="240" show-overflow-tooltip />
            <el-table-column label="变动" width="120" align="right">
              <template #default="{ row }">
                <span :style="{ color: row.amount > 0 ? '#67c23a' : '#f56c6c', fontWeight: 700 }">
                  {{ row.amount > 0 ? '+' : '' }}{{ row.amount }}
                </span>
              </template>
            </el-table-column>
            <el-table-column label="变动后余额" width="120" align="right">
              <template #default="{ row }">{{ row.balance_after }}</template>
            </el-table-column>
            <el-table-column label="时间" width="170">
              <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
            </el-table-column>
          </el-table>
          <el-pagination v-model:current-page="page" :page-size="10" :total="total" layout="prev, pager, next"
            class="pager" @current-change="load" />
        </el-tab-pane>

        <!-- 我的借条 -->
        <el-tab-pane name="loans">
          <template #label>我的借条{{ pendingLoanCount ? `（${pendingLoanCount}）` : '' }}</template>
          <div class="card-header">
            <span>好友之间的时间分借还记录</span>
            <el-button type="primary" @click="borrowVisible = true">发起借分</el-button>
          </div>

          <h4 class="sub-title">我借入的（{{ borrowed.length }}）</h4>
          <el-table :data="borrowed" stripe>
            <el-table-column label="出借人" width="120">
              <template #default="{ row }">{{ row.lender_name }}</template>
            </el-table-column>
            <el-table-column label="金额" width="90">
              <template #default="{ row }">{{ row.amount }}</template>
            </el-table-column>
            <el-table-column label="用途" min-width="150" show-overflow-tooltip>
              <template #default="{ row }">{{ row.purpose || '—' }}</template>
            </el-table-column>
            <el-table-column label="约定偿还" width="130">
              <template #default="{ row }">
                <span :style="{ color: row.overdue ? '#f56c6c' : '' }">{{ row.repay_date }}</span>
              </template>
            </el-table-column>
            <el-table-column label="偿还方式" width="150">
              <template #default="{ row }">
                {{ row.repay_method === 'coin' ? '用时间分偿还' : `自行协商（${row.repay_note || '—'}）` }}
              </template>
            </el-table-column>
            <el-table-column label="状态" width="110">
              <template #default="{ row }">
                <el-tag :type="loanStatusType(row)">{{ loanStatusText(row) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="110">
              <template #default="{ row }">
                <el-button v-if="row.status === 'active'" type="success" size="small" @click="onRepay(row)">
                  偿还
                </el-button>
                <span v-else-if="row.status === 'pending'" class="hint">等待对方处理</span>
              </template>
            </el-table-column>
          </el-table>
          <el-empty v-if="!borrowed.length" description="暂无借入记录" :image-size="70" />

          <h4 class="sub-title">我借出的（{{ lent.length }}）</h4>
          <el-table :data="lent" stripe>
            <el-table-column label="借款人" width="120">
              <template #default="{ row }">{{ row.borrower_name }}</template>
            </el-table-column>
            <el-table-column label="金额" width="90">
              <template #default="{ row }">{{ row.amount }}</template>
            </el-table-column>
            <el-table-column label="用途" min-width="150" show-overflow-tooltip>
              <template #default="{ row }">{{ row.purpose || '—' }}</template>
            </el-table-column>
            <el-table-column label="约定偿还" width="130">
              <template #default="{ row }">
                <span :style="{ color: row.overdue ? '#f56c6c' : '' }">{{ row.repay_date }}</span>
              </template>
            </el-table-column>
            <el-table-column label="偿还方式" width="150">
              <template #default="{ row }">
                {{ row.repay_method === 'coin' ? '用时间分偿还' : `自行协商（${row.repay_note || '—'}）` }}
              </template>
            </el-table-column>
            <el-table-column label="状态" width="110">
              <template #default="{ row }">
                <el-tag :type="loanStatusType(row)">{{ loanStatusText(row) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="150">
              <template #default="{ row }">
                <template v-if="row.status === 'pending'">
                  <el-button type="primary" size="small" @click="onAcceptLoan(row)">同意</el-button>
                  <el-button size="small" @click="onRejectLoan(row)">拒绝</el-button>
                </template>
                <span v-else-if="row.status === 'active' && row.overdue" class="hint danger">
                  已逾期，待对方归还
                </span>
                <span v-else-if="row.status === 'active'" class="hint">待对方归还</span>
              </template>
            </el-table-column>
          </el-table>
          <el-empty v-if="!lent.length" description="暂无借出记录" :image-size="70" />
        </el-tab-pane>

        <!-- 亲情时间分月供 -->
        <el-tab-pane name="family">
          <template #label>
            亲情月供{{ pendingFamilyCount ? `（${pendingFamilyCount}）` : '' }}
          </template>
          <div class="card-header">
            <div>
              <span>亲情时间分月供</span>
              <div class="family-tip">
                亲友每月自动赠送时间分，<b>不是借款、不需要偿还</b>；受赠方余额低于
                {{ family.low_threshold }} 分时，系统会提醒赠送方。
              </div>
            </div>
            <el-button type="primary" @click="openFamilyCreate">＋ 设置亲情月供</el-button>
          </div>

          <h4 class="sub-title">我收到的月供（{{ family.as_receiver.length }}）</h4>
          <el-table v-if="family.as_receiver.length" :data="family.as_receiver" stripe>
            <el-table-column label="赠送人" width="140">
              <template #default="{ row }">
                <span class="person">
                  <UserAvatar :user="{ username: row.payer_name, real_name: row.payer_name, avatar: row.payer_avatar }" :size="26" />
                  {{ row.payer_name || '—' }}
                </span>
              </template>
            </el-table-column>
            <el-table-column prop="relation" label="关系" width="80" />
            <el-table-column label="每月" width="95">
              <template #default="{ row }">{{ row.monthly_amount }} 分</template>
            </el-table-column>
            <el-table-column label="状态" width="100">
              <template #default="{ row }">
                <el-tag :type="familyStatusType(row.status)" size="small">{{ familyStatusText(row.status) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="上次转入" width="120">
              <template #default="{ row }">{{ row.last_transfer_month || '—' }}</template>
            </el-table-column>
            <el-table-column label="累计" width="90">
              <template #default="{ row }">{{ row.total_amount }} 分</template>
            </el-table-column>
            <el-table-column label="操作" width="150">
              <template #default="{ row }">
                <template v-if="row.status === 'pending'">
                  <el-button type="success" size="small" @click="onFamilyRespond(row, true)">接受</el-button>
                  <el-button size="small" @click="onFamilyRespond(row, false)">拒绝</el-button>
                </template>
                <span v-else class="hint">无需操作</span>
              </template>
            </el-table-column>
          </el-table>
          <el-empty v-else description="还没有收到亲情月供" :image-size="70" />

          <h4 class="sub-title">我设置的月供（{{ family.as_payer.length }}）</h4>
          <el-table v-if="family.as_payer.length" :data="family.as_payer" stripe>
            <el-table-column label="受赠人" width="140">
              <template #default="{ row }">
                <span class="person">
                  <UserAvatar :user="{ username: row.receiver_name, real_name: row.receiver_name, avatar: row.receiver_avatar }" :size="26" />
                  {{ row.receiver_name || '—' }}
                </span>
              </template>
            </el-table-column>
            <el-table-column prop="relation" label="关系" width="80" />
            <el-table-column label="每月" width="95">
              <template #default="{ row }">{{ row.monthly_amount }} 分</template>
            </el-table-column>
            <el-table-column label="状态" width="100">
              <template #default="{ row }">
                <el-tag :type="familyStatusType(row.status)" size="small">{{ familyStatusText(row.status) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="上次转入" width="120">
              <template #default="{ row }">{{ row.last_transfer_month || '—' }}</template>
            </el-table-column>
            <el-table-column label="累计" width="90">
              <template #default="{ row }">{{ row.total_amount }} 分</template>
            </el-table-column>
            <el-table-column label="操作" width="300" fixed="right">
              <template #default="{ row }">
                <el-button v-if="row.status === 'active' && !row.current_month_transferred"
                  type="success" size="small" @click="onFamilyTransfer(row)">立即赠送</el-button>
                <el-button v-if="row.status !== 'closed'" size="small" @click="openFamilyEdit(row)">修改</el-button>
                <el-button v-if="row.status === 'active'" size="small" @click="onFamilyStatus(row, 'paused')">暂停</el-button>
                <el-button v-if="row.status === 'paused'" type="success" size="small"
                  @click="onFamilyStatus(row, 'active')">恢复</el-button>
                <el-button v-if="row.status !== 'closed'" type="danger" text size="small"
                  @click="onFamilyClose(row)">关闭</el-button>
              </template>
            </el-table-column>
          </el-table>
          <el-empty v-else description="还没有设置亲情月供" :image-size="70" />
        </el-tab-pane>
      </el-tabs>
    </el-card>

    <BorrowDialog v-model="borrowVisible" @done="loadLoans" />

    <!-- 亲情月供设置 / 修改 -->
    <el-dialog v-model="familyDialog" :title="familyEditingId ? '修改亲情月供' : '设置亲情月供'" width="500px">
      <el-form label-width="100px">
        <el-form-item label="选择亲友" required>
          <el-select v-model="familyForm.receiver_id" filterable :disabled="!!familyEditingId"
            placeholder="从好友中选择" style="width: 100%">
            <el-option v-for="f in availableFriends" :key="f.id"
              :label="`${f.real_name}（${f.username}）`" :value="f.id" />
          </el-select>
          <div v-if="!availableFriends.length" class="hint family-tip">
            暂无可选择的好友，请先到「好友消息」添加好友。
          </div>
        </el-form-item>
        <el-form-item label="亲情关系">
          <el-select v-model="familyForm.relation" style="width: 100%">
            <el-option v-for="r in relations" :key="r" :label="r" :value="r" />
          </el-select>
        </el-form-item>
        <el-form-item label="每月金额">
          <el-input-number v-model="familyForm.monthly_amount" :min="30" :max="6000" :step="30" :precision="0" />
          <span class="hint" style="margin-left: 8px">时间分/月（1 小时 = 60 分）</span>
        </el-form-item>
        <el-alert type="info" :closable="false" show-icon
          title="亲情月供是赠与，不需要偿还。设置后需对方确认，每月 1 日自动转入；对方余额不足时系统会提醒你。" />
      </el-form>
      <template #footer>
        <el-button @click="familyDialog = false">取消</el-button>
        <el-button type="primary" :loading="familySaving" @click="saveFamily">
          {{ familyEditingId ? '保存修改' : '发起设置' }}
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { accountApi, familyApi, friendApi, loanApi } from '@/api/modules'
import type { FamilySupportItem, FamilySupportOverview, FriendItem, LoanItem, TimeTransaction } from '@/api/types'
import BorrowDialog from '@/components/BorrowDialog.vue'
import UserAvatar from '@/components/UserAvatar.vue'
import { useUserStore } from '@/stores/user'

const userStore = useUserStore()
const tab = ref('tx')
const transactions = ref<TimeTransaction[]>([])
const typeFilter = ref('')
const page = ref(1)
const total = ref(0)
const borrowed = ref<LoanItem[]>([])
const lent = ref<LoanItem[]>([])
const borrowVisible = ref(false)

// 亲情月供
const family = ref<FamilySupportOverview>({
  as_receiver: [], as_payer: [], current_month: '', low_threshold: 120,
})
const friendOptions = ref<FriendItem[]>([])
const familyDialog = ref(false)
const familyEditingId = ref<number | null>(null)
const familySaving = ref(false)
const relations = ['子女', '父母', '亲属', '朋友', '其他']
const familyForm = reactive({
  receiver_id: undefined as number | undefined,
  relation: '子女',
  monthly_amount: 60,
})
const pendingFamilyCount = computed(() =>
  family.value.as_receiver.filter(f => f.status === 'pending').length)
const availableFriends = computed(() => {
  if (familyEditingId.value) return friendOptions.value
  const used = new Set(family.value.as_payer.filter(f => f.status !== 'closed').map(f => f.receiver_id))
  return friendOptions.value.filter(f => !used.has(f.id))
})

const typeMap: Record<string, string> = {
  earn_service: '服务所得', spend_service: '服务支出', spend_resource: '资源预约',
  exchange: '时间分兑换', refund: '退款退回', admin_adjust: '管理员调整',
  mall_exchange: '商城兑换', mall_delivery: '商城配送',
  loan_in: '借入时间分', loan_out: '借出时间分', loan_repay: '归还借款', loan_recover: '收回借款',
  pool_donate: '捐赠入池', pool_grant: '池补助', family_support: '亲情月供',
}

const income = computed(() => transactions.value.filter(t => t.amount > 0).reduce((s, t) => s + Number(t.amount), 0))
const expense = computed(() => transactions.value.filter(t => t.amount < 0).reduce((s, t) => s + -Number(t.amount), 0))
const pendingLoanCount = computed(() => lent.value.filter(l => l.status === 'pending').length)

function tagType(t: string) {
  return ({
    earn_service: 'success', spend_service: 'warning', spend_resource: 'warning',
    exchange: 'danger', refund: 'primary', admin_adjust: 'info',
    loan_in: 'success', loan_out: 'warning', loan_repay: 'warning', loan_recover: 'success',
    pool_donate: 'success', pool_grant: 'primary', family_support: 'success',
  } as Record<string, any>)[t] || 'info'
}
function familyStatusText(s: string) {
  return ({ pending: '待确认', active: '生效中', paused: '已暂停', closed: '已关闭' } as Record<string, string>)[s] || s
}
function familyStatusType(s: string) {
  return ({ pending: 'warning', active: 'success', paused: 'info', closed: 'info' } as Record<string, any>)[s] || 'info'
}
function loanStatusText(l: LoanItem) {
  if (l.overdue) return '已逾期'
  return ({ pending: '待处理', active: '未还清', repaid: '已还清', rejected: '已拒绝' } as Record<string, string>)[l.status] || l.status
}
function loanStatusType(l: LoanItem) {
  if (l.overdue) return 'danger'
  return ({ pending: 'warning', active: 'primary', repaid: 'success', rejected: 'info' } as Record<string, any>)[l.status] || 'info'
}
function formatTime(t?: string) {
  return t ? t.replace('T', ' ').slice(0, 16) : ''
}

async function load() {
  const data = await accountApi.transactions({ type: typeFilter.value || undefined, page: page.value, size: 10 })
  transactions.value = data.items
  total.value = data.total
}

async function loadLoans() {
  const data = await loanApi.mine()
  borrowed.value = data.borrowed
  lent.value = data.lent
}

async function loadFamily() {
  family.value = await familyApi.mine()
}

async function ensureFriends() {
  if (!friendOptions.value.length) friendOptions.value = await friendApi.friends()
}

function onTabChange(name: string | number) {
  if (name === 'loans') loadLoans()
  if (name === 'family') loadFamily()
}

async function onAcceptLoan(row: LoanItem) {
  await ElMessageBox.confirm(
    `同意借出 ${row.amount} 时间分给「${row.borrower_name}」？款项将立即转给对方。`,
    '同意借出', { type: 'warning' },
  )
  await loanApi.accept(row.id)
  ElMessage.success('已借出，时间分已转给对方')
  userStore.refresh()
  loadLoans()
}

async function onRejectLoan(row: LoanItem) {
  await ElMessageBox.confirm(`拒绝「${row.borrower_name}」的借分申请？`, '拒绝申请', { type: 'info' })
  await loanApi.reject(row.id)
  ElMessage.success('已拒绝')
  loadLoans()
}

async function onRepay(row: LoanItem) {
  await ElMessageBox.confirm(
    `归还 ${row.amount} 时间分给「${row.lender_name}」？`,
    '偿还借款', { type: 'success' },
  )
  await loanApi.repay(row.id)
  ElMessage.success('已归还，借条结清')
  userStore.refresh()
  loadLoans()
}

// ---------- 亲情月供 ----------
async function openFamilyCreate() {
  await ensureFriends()
  familyEditingId.value = null
  Object.assign(familyForm, { receiver_id: undefined, relation: '子女', monthly_amount: 60 })
  familyDialog.value = true
}

function openFamilyEdit(row: FamilySupportItem) {
  familyEditingId.value = row.id
  Object.assign(familyForm, {
    receiver_id: row.receiver_id,
    relation: row.relation,
    monthly_amount: row.monthly_amount,
  })
  familyDialog.value = true
}

async function saveFamily() {
  if (!familyForm.receiver_id) {
    ElMessage.warning('请选择一位好友')
    return
  }
  familySaving.value = true
  try {
    if (familyEditingId.value) {
      await familyApi.update(familyEditingId.value, {
        monthly_amount: familyForm.monthly_amount,
        relation: familyForm.relation,
      })
      ElMessage.success('亲情月供已修改')
    } else {
      await familyApi.create({
        receiver_id: familyForm.receiver_id,
        relation: familyForm.relation,
        monthly_amount: familyForm.monthly_amount,
      })
      ElMessage.success('已发起，等待对方确认')
    }
    familyDialog.value = false
    await loadFamily()
  } finally {
    familySaving.value = false
  }
}

async function onFamilyRespond(row: FamilySupportItem, accept: boolean) {
  await ElMessageBox.confirm(
    accept
      ? `接受「${row.payer_name}」每月 ${row.monthly_amount} 时间分的亲情月供？`
      : `拒绝「${row.payer_name}」的亲情月供设置？`,
    accept ? '接受月供' : '拒绝月供',
    { type: accept ? 'success' : 'warning' },
  )
  await familyApi.respond(row.id, accept)
  ElMessage.success(accept ? '已接受，每月 1 日自动转入' : '已拒绝')
  await loadFamily()
}

async function onFamilyTransfer(row: FamilySupportItem) {
  await ElMessageBox.confirm(
    `立即从你的账户向「${row.receiver_name}」转出 ${row.monthly_amount} 时间分？本月只能转出一次。`,
    '立即赠送本月月供', { type: 'warning' },
  )
  await familyApi.transfer(row.id)
  ElMessage.success('本月月供已转出')
  await loadFamily()
  userStore.refresh()
}

async function onFamilyStatus(row: FamilySupportItem, status: 'active' | 'paused') {
  await familyApi.update(row.id, { status })
  ElMessage.success(status === 'paused' ? '已暂停月供' : '已恢复月供')
  await loadFamily()
}

async function onFamilyClose(row: FamilySupportItem) {
  await ElMessageBox.confirm(
    `关闭对「${row.receiver_name}」的亲情月供？关闭后本月起不再自动转入。`,
    '关闭月供', { type: 'warning' },
  )
  await familyApi.update(row.id, { status: 'closed' })
  ElMessage.success('已关闭')
  await loadFamily()
}

onMounted(async () => {
  await userStore.refresh()
  load()
  loadFamily()
})
</script>

<style scoped>
.timebank { display: flex; flex-direction: column; gap: 16px; }
.balance-card { background: var(--el-color-primary); color: #fff; }
.balance-label { font-size: 14px; opacity: .9; }
.balance-num { font-size: 48px; font-weight: 800; margin: 8px 0; }
.balance-tip { font-size: 12px; opacity: .85; }
.stat-card { text-align: center; }
.stat-label { color: #909399; font-size: 14px; }
.stat-num { font-size: 32px; font-weight: 700; margin-top: 8px; }
.card-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
.pager { margin-top: 16px; justify-content: flex-end; }
.sub-title { margin: 16px 0 8px; color: #303133; font-size: 15px; }
.hint { color: #909399; font-size: 12px; }
.hint.danger { color: #f56c6c; }
.person { display: flex; align-items: center; gap: 6px; }
.family-tip { color: #909399; font-size: 12px; line-height: 1.6; margin-top: 2px; }
</style>

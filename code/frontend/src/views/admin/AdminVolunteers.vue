<template>
  <div>
    <el-card shadow="never" class="toolbar">
      <div class="row">
        <el-input v-model="keyword" placeholder="搜索姓名 / 账号" clearable style="width: 220px"
          @keyup.enter="load" @clear="load" />
        <el-radio-group v-model="status" @change="load">
          <el-radio-button value="">全部</el-radio-button>
          <el-radio-button value="pending">待审核</el-radio-button>
          <el-radio-button value="approved">已通过</el-radio-button>
          <el-radio-button value="rejected">已驳回</el-radio-button>
          <el-radio-button value="suspended">已暂停</el-radio-button>
          <el-radio-button value="expired">已过期</el-radio-button>
        </el-radio-group>
        <el-button type="primary" @click="load">查询</el-button>
      </div>
    </el-card>

    <el-card shadow="never">
      <el-alert type="info" :closable="false" show-icon class="tip"
        title="银龄志愿者准入标准"
        description="60–69 岁可申请；70–79 岁最高 B 级；80 岁及以上不开放接单资格（仅活动志愿岗）。能力评估参照 GB/T 42195-2022 四维度简化版，资格有效期 6 个月；医疗陪护、重体力家政不对银龄志愿者开放。" />
      <el-table :data="list" stripe :header-cell-style="{ background: '#f5f7fa' }">
        <el-table-column label="老人" min-width="180">
          <template #default="{ row }">
            <div class="user-cell">
              <UserAvatar :user="row" :size="32" />
              <div>
                <div class="user-name">
                  {{ row.real_name }}
                  <el-tag v-if="row.living_alone" type="danger" size="small">独居</el-tag>
                </div>
                <div class="user-sub">{{ row.gender || '—' }} · {{ row.age || '—' }} 岁 · @{{ row.username }}</div>
              </div>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="评估" width="130">
          <template #default="{ row }">
            <b>{{ row.score }}</b> / 16
            <div class="user-sub">建议 {{ row.level || '—' }} 级</div>
          </template>
        </el-table-column>
        <el-table-column label="等级" width="90">
          <template #default="{ row }">
            <el-tag v-if="row.level" :type="levelType(row.level)" effect="dark">{{ row.level }} 级</el-tag>
            <span v-else class="hint">—</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)">{{ statusText(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="有效期至" width="120">
          <template #default="{ row }">{{ row.valid_until || '—' }}</template>
        </el-table-column>
        <el-table-column label="申请时间" width="160">
          <template #default="{ row }">{{ fmt(row.applied_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="220" fixed="right">
          <template #default="{ row }">
            <el-button size="small" @click="openDetail(row)">详情</el-button>
            <template v-if="row.status === 'pending'">
              <el-button type="success" size="small" @click="openReview(row)">审核</el-button>
            </template>
            <template v-else-if="row.status === 'approved'">
              <el-button type="danger" size="small" @click="onSuspend(row)">暂停</el-button>
            </template>
            <template v-else-if="row.status === 'suspended'">
              <el-button type="primary" size="small" @click="onResume(row)">恢复</el-button>
            </template>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!list.length" description="暂无银龄志愿者申请" />
    </el-card>

    <!-- 评估详情 -->
    <el-dialog v-model="detailVisible" title="银龄志愿者评估详情" width="660px" top="6vh">
      <div v-if="current" class="detail-body">
        <div class="detail-head">
          <UserAvatar :user="current" :size="44" />
          <div>
            <div class="detail-name">
              {{ current.real_name }}
              <el-tag v-if="current.living_alone" type="danger" size="small">独居</el-tag>
              <el-tag :type="statusType(current.status)">{{ statusText(current.status) }}</el-tag>
            </div>
            <div class="user-sub">
              {{ current.gender || '—' }} · {{ current.age || '—' }} 岁 · {{ current.phone || '未登记电话' }}
            </div>
          </div>
        </div>
        <el-descriptions :column="2" border size="small">
          <el-descriptions-item label="紧急联系人">
            {{ current.emergency_contact_name || '—' }}（{{ current.emergency_contact_phone || '—' }}）
          </el-descriptions-item>
          <el-descriptions-item label="评估得分">{{ current.score }} / 16</el-descriptions-item>
          <el-descriptions-item label="等级">{{ current.level || '—' }} 级</el-descriptions-item>
          <el-descriptions-item label="有效期至">{{ current.valid_until || '—' }}</el-descriptions-item>
          <el-descriptions-item label="可接服务" :span="2">
            {{ current.allowed_categories.length ? current.allowed_categories.join('、') : '—' }}
          </el-descriptions-item>
          <el-descriptions-item label="审核意见" :span="2">{{ current.review_note || '—' }}</el-descriptions-item>
          <el-descriptions-item v-if="current.suspended_reason" label="暂停原因" :span="2">
            {{ current.suspended_reason }}
          </el-descriptions-item>
        </el-descriptions>
        <div class="section-title">能力评估明细</div>
        <el-table :data="answerRows" size="small" border>
          <el-table-column prop="dimension" label="维度" width="130" />
          <el-table-column prop="text" label="评估项" min-width="260" />
          <el-table-column prop="scoreText" label="自评结果" width="160" />
        </el-table>
      </div>
    </el-dialog>

    <!-- 审核 -->
    <el-dialog v-model="reviewVisible" title="审核银龄志愿者申请" width="560px" top="8vh">
      <div v-if="current" class="review-body">
        <el-alert type="info" :closable="false" show-icon
          :title="`${current.real_name}（${current.age} 岁）· 得分 ${current.score}/16 · 建议 ${current.level} 级`"
          description="70–79 岁最高 B 级；等级决定可接服务类型与单次时长。" />
        <el-form label-width="110px" class="review-form">
          <el-form-item label="核定等级">
            <el-radio-group v-model="reviewForm.level">
              <el-radio-button value="A">A 级（生活照料等）</el-radio-button>
              <el-radio-button value="B">B 级（代办/陪伴）</el-radio-button>
              <el-radio-button value="C">C 级（仅陪伴）</el-radio-button>
            </el-radio-group>
          </el-form-item>
          <el-form-item label="有效期">
            <el-input-number v-model="reviewForm.valid_months" :min="1" :max="12" :precision="0" />
            <span class="hint">个月（默认 6 个月）</span>
          </el-form-item>
          <el-form-item label="审核意见">
            <el-input v-model="reviewForm.note" type="textarea" :rows="2" maxlength="200" show-word-limit
              placeholder="通过可留空；驳回必须填写原因" />
          </el-form-item>
        </el-form>
      </div>
      <template #footer>
        <el-button @click="reviewVisible = false">取消</el-button>
        <el-button type="danger" @click="onReview(false)">驳回</el-button>
        <el-button type="success" @click="onReview(true)">通过</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
/**
 * 管理端 · 银龄志愿者资格审核
 * 依据「年龄分层 + 能力评估 + 分级授权 + 动态复核」标准审核老人接单资格。
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { adminApi, volunteerApi } from '@/api/modules'
import type { AdminSilverQualification, SilverMine } from '@/api/types'
import UserAvatar from '@/components/UserAvatar.vue'

const list = ref<AdminSilverQualification[]>([])
const keyword = ref('')
const status = ref('')
const meta = ref<SilverMine | null>(null)

const detailVisible = ref(false)
const reviewVisible = ref(false)
const current = ref<AdminSilverQualification | null>(null)
const reviewForm = reactive({ level: 'B', valid_months: 6, note: '' })

const answerRows = computed(() => {
  if (!current.value || !meta.value) return []
  return meta.value.questions.map(q => ({
    dimension: q.dimension,
    text: q.text,
    scoreText: `${current.value?.answers?.[q.key] ?? '—'} 分`,
  }))
})

function fmt(t?: string | null) {
  return t ? t.replace('T', ' ').slice(0, 16) : '—'
}
function statusText(s: string) {
  return { pending: '待审核', approved: '已通过', rejected: '已驳回', suspended: '已暂停', expired: '已过期' }[s] || s
}
function statusType(s: string) {
  return ({ pending: 'warning', approved: 'success', rejected: 'danger', suspended: 'danger', expired: 'info' } as Record<string, any>)[s] || 'info'
}
function levelType(l: string) {
  return ({ A: 'success', B: 'primary', C: 'warning' } as Record<string, any>)[l] || 'info'
}

async function load() {
  list.value = await adminApi.volunteerQualifications({
    status: status.value || undefined,
    keyword: keyword.value || undefined,
  })
}

function openDetail(row: AdminSilverQualification) {
  current.value = row
  detailVisible.value = true
}

function openReview(row: AdminSilverQualification) {
  current.value = row
  reviewForm.level = row.level || 'B'
  reviewForm.valid_months = 6
  reviewForm.note = ''
  reviewVisible.value = true
}

async function onReview(approve: boolean) {
  if (!current.value) return
  if (!approve && !reviewForm.note.trim()) {
    ElMessage.warning('驳回时必须填写原因')
    return
  }
  const res = await adminApi.reviewQualification(current.value.id, {
    approve,
    level: reviewForm.level,
    valid_months: reviewForm.valid_months,
    note: reviewForm.note || undefined,
  })
  ElMessage.success(res.message)
  reviewVisible.value = false
  load()
}

async function onSuspend(row: AdminSilverQualification) {
  try {
    const { value } = await ElMessageBox.prompt(
      `暂停「${row.real_name}」的银龄志愿者资格？请填写原因（如：健康状况变化、居民投诉、事故复核）`,
      '暂停资格',
      { inputValidator: (v: string) => (v && v.trim().length >= 2) || '请填写原因（至少 2 个字）' },
    )
    await adminApi.suspendQualification(row.id, value.trim())
    ElMessage.success('资格已暂停')
    load()
  } catch { /* 取消 */ }
}

async function onResume(row: AdminSilverQualification) {
  try {
    await ElMessageBox.confirm(`恢复「${row.real_name}」的银龄志愿者资格？`, '恢复资格', { type: 'info' })
  } catch { return }
  await adminApi.resumeQualification(row.id)
  ElMessage.success('资格已恢复')
  load()
}

onMounted(async () => {
  load()
  try { meta.value = await volunteerApi.mine() } catch { /* 忽略 */ }
})
</script>

<style scoped>
.toolbar { margin-bottom: 16px; }
.toolbar .row { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.tip { margin-bottom: 12px; }
.user-cell { display: flex; align-items: center; gap: 8px; }
.user-name { display: flex; align-items: center; gap: 6px; font-weight: 600; }
.user-sub { color: #909399; font-size: 12px; }
.hint { color: #909399; font-size: 12px; margin-left: 8px; }
.detail-body { display: flex; flex-direction: column; gap: 12px; }
.detail-head { display: flex; align-items: center; gap: 10px; }
.detail-name { display: flex; align-items: center; gap: 8px; font-weight: 700; }
.section-title { font-weight: 800; color: #303133; margin-top: 4px; }
.review-body { display: flex; flex-direction: column; gap: 12px; }
.review-form { margin-top: 4px; }
</style>

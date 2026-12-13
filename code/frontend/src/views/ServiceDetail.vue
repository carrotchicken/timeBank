<template>
  <el-card shadow="never" v-if="detail">
    <el-page-header content="服务需求详情" @back="$router.back()" class="header" />
    <el-descriptions :column="isMobile ? 1 : 2" border class="info">
      <el-descriptions-item label="服务标题" :span="2">
        <b>{{ detail.title }}</b>
        <el-tag v-if="detail.audit_status === 0" type="warning" size="small" style="margin-left: 8px">待审核</el-tag>
        <el-tag v-else-if="detail.audit_status === 2" type="danger" size="small" style="margin-left: 8px">已驳回</el-tag>
      </el-descriptions-item>
      <el-descriptions-item label="服务类型">{{ detail.category }}</el-descriptions-item>
      <el-descriptions-item label="发布人">{{ detail.publisher_name }}</el-descriptions-item>
      <el-descriptions-item label="服务时间">{{ formatTime(detail.service_time) }}</el-descriptions-item>
      <el-descriptions-item label="服务地点">{{ detail.address }}</el-descriptions-item>
      <el-descriptions-item label="预估时长">{{ detail.estimated_hours }} 小时</el-descriptions-item>
      <el-descriptions-item label="当前状态">
        <el-tag :type="statusTagType(detail.status)">{{ statusText(detail.status) }}</el-tag>
        <span v-if="detail.settled_amount" style="margin-left: 8px; color: #e6a23c">
          已结算 {{ detail.settled_amount }} 时间分给 {{ detail.acceptor_name }}
        </span>
      </el-descriptions-item>
      <el-descriptions-item label="承接志愿者">
        {{ detail.acceptor_name || '（暂无人承接）' }}
      </el-descriptions-item>
      <el-descriptions-item label="需求描述" :span="2">{{ detail.description || '无' }}</el-descriptions-item>
    </el-descriptions>

    <el-alert v-if="detail.audit_status === 2 && detail.audit_remark" type="error" :closable="false" show-icon
      title="审核未通过" :description="detail.audit_remark" class="reject-tip" />

    <!-- 操作区：按角色与状态机显示可执行操作 -->
    <div class="actions">
      <template v-if="isPublisher && detail.audit_status === 1 && detail.status === 'pending'">
        <el-button type="danger" @click="onCancel">取消需求</el-button>
      </template>
      <template v-if="canApply && detail.audit_status === 1 && detail.status === 'pending' && !hasApplied">
        <el-button type="primary" size="large" @click="openApply">申请接单</el-button>
        <el-tag v-if="silverApproved" type="success" effect="plain" size="large">
          银龄志愿者 · {{ silver?.qualification?.level }} 级
        </el-tag>
      </template>
      <template v-if="isVolunteer && isAcceptor && detail.status === 'in_progress'">
        <el-button type="success" size="large" @click="onComplete">标记服务完成</el-button>
      </template>
      <template v-if="isPublisher && detail.status === 'confirming'">
        <el-button type="success" size="large" @click="onConfirm">确认完成并结算时间分</el-button>
      </template>
    </div>

    <!-- 智能推荐接单人（发布者视角）：匹配分 = 信用分60% + 同类服务好评率30% + 近30天活跃度10% -->
    <div v-if="isPublisher && detail.audit_status === 1 && detail.status === 'pending'" class="recommend">
      <h3>智能推荐接单人
        <span class="hint">按匹配分排序（信用分 60% + 同类服务好评率 30% + 近30天活跃度 10%）</span>
      </h3>
      <el-table v-if="recommend.items.length" :data="recommend.items" stripe>
        <el-table-column prop="volunteer_name" label="志愿者" width="110" />
        <el-table-column label="匹配分" width="100">
          <template #default="{ row }">
            <el-tag type="warning" effect="dark">{{ row.score }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="信用评价" width="140">
          <template #default="{ row }">
            <span v-if="row.review_count">{{ row.credit_score }} 分 · {{ row.review_count }} 条</span>
            <span v-else class="hint">新志愿者</span>
          </template>
        </el-table-column>
        <el-table-column label="推荐理由" min-width="220">
          <template #default="{ row }">
            <el-tag v-for="t in row.tags" :key="t" size="small" effect="plain" class="mtag">{{ t }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="130">
          <template #default="{ row }">
            <el-button type="primary" size="small" :disabled="invitedIds.includes(row.volunteer_id)"
              @click="onInvite(row)">
              {{ invitedIds.includes(row.volunteer_id) ? '已邀请' : '邀请接单' }}
            </el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-else description="暂无可用推荐（志愿者已全部申请或已被邀请）" :image-size="60" />
    </div>

    <!-- 老人接单准入提示：未取得银龄志愿者资格时 -->
    <el-alert v-if="userStore.role === 'elder' && detail.audit_status === 1 && detail.status === 'pending'
      && !hasApplied && !silverApproved" type="info" :closable="false" show-icon class="silver-tip"
      title="您当前是老人身份，如需接单请先申请「银龄志愿者资格」"
      description="通过年龄与能力评估后，可按等级承接低风险服务；不申请也不影响您发布需求、参加社区活动。">
      <el-button type="primary" size="small" @click="openSilver">申请银龄志愿者资格</el-button>
    </el-alert>

    <!-- 申请列表（发布者视角：选人） -->
    <div v-if="isPublisher && detail.orders?.length" class="orders">
      <h3>接单申请（{{ detail.orders.length }}）</h3>
      <el-table :data="detail.orders" stripe>
        <el-table-column label="志愿者" width="150">
          <template #default="{ row }">
            {{ row.volunteer_name }}
            <el-tag v-if="row.silver_level" size="small" type="success" effect="plain">
              银龄{{ row.silver_level }}级
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="智能匹配分" width="120">
          <template #default="{ row }">
            <el-tooltip :content="(row.match_tags || []).join(' · ')" placement="top">
              <el-tag v-if="row.match_score != null" type="warning" effect="plain">{{ row.match_score }}</el-tag>
              <span v-else class="hint">—</span>
            </el-tooltip>
          </template>
        </el-table-column>
        <el-table-column label="信用评价" width="150">
          <template #default="{ row }">
            <el-tag v-if="row.volunteer_review_count" :type="creditTagType(row.volunteer_credit)" size="small">
              {{ row.volunteer_credit }} 分 · {{ row.volunteer_review_count }} 条
            </el-tag>
            <span v-else class="hint">暂无评价</span>
          </template>
        </el-table-column>
        <el-table-column prop="applied_at" label="申请时间" width="170">
          <template #default="{ row }">{{ formatTime(row.applied_at) }}</template>
        </el-table-column>
        <el-table-column label="状态" width="110">
          <template #default="{ row }">
            <el-tag :type="row.status === 'accepted' ? 'success' : row.status === 'applied' ? 'primary' : 'info'">
              {{ { applied: '申请中', accepted: '已承接', rejected: '未选中', cancelled: '已取消' }[row.status as string] }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="120">
          <template #default="{ row }">
            <el-button v-if="row.status === 'applied'" type="primary" size="small" @click="onAccept(row.volunteer_id)">
              选定接单
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- 服务评价：完成后双方互评，驱动信用分 -->
    <div v-if="reviewState && (reviewState.reviews.length || reviewState.can_review)" class="reviews">
      <h3>服务评价</h3>
      <el-alert v-if="reviewState.can_review" type="success" :closable="false" class="review-tip"
        :title="`本次服务已完成，可以为「${detail?.acceptor_name || detail?.publisher_name}」评价（${reviewState.reason}）`">
        <el-button type="primary" size="small" @click="openReview">去评价</el-button>
      </el-alert>
      <div v-for="r in reviewState.reviews" :key="r.id" class="review-item">
        <div class="review-head">
          <b>{{ r.reviewer_name }}</b>
          <el-rate :model-value="r.score" disabled size="small" />
          <span class="review-time">{{ formatTime(r.created_at) }}</span>
        </div>
        <div v-if="r.tags.length" class="review-tags">
          <el-tag v-for="t in r.tags" :key="t" size="small" type="info" effect="plain">{{ t }}</el-tag>
        </div>
        <div v-if="r.content" class="review-content">{{ r.content }}</div>
      </div>
      <el-empty v-if="!reviewState.reviews.length" description="暂无评价" :image-size="60" />
    </div>

    <!-- 评价弹窗 -->
    <el-dialog v-model="reviewVisible" title="评价本次服务" width="500px">
      <div class="rate-row">
        <span class="rate-label">总体评分：</span>
        <el-rate v-model="reviewForm.score" size="large" show-text
          :texts="['很不满意', '不满意', '一般', '满意', '非常满意']" />
      </div>
      <div class="rate-row">
        <span class="rate-label">印象标签：</span>
        <el-checkbox-group v-model="reviewForm.tags">
          <el-checkbox v-for="t in currentTags" :key="t" :value="t" border size="small" class="tag-box">{{ t }}</el-checkbox>
        </el-checkbox-group>
      </div>
      <el-input v-model="reviewForm.content" type="textarea" :rows="3" maxlength="200" show-word-limit
        placeholder="再补充说点什么吧（选填）" />
      <template #footer>
        <el-button @click="reviewVisible = false">取消</el-button>
        <el-button type="primary" @click="onSubmitReview">提交评价</el-button>
      </template>
    </el-dialog>

    <!-- 申请接单：可选同时发送好友申请（建立联系） -->
    <el-dialog v-model="applyVisible" title="申请接单" width="470px">
      <el-checkbox v-model="alsoFriend">同时向发布者发送好友申请（方便沟通服务细节）</el-checkbox>
      <el-input v-if="alsoFriend" v-model="greetText" type="textarea" :rows="3" class="greet-input"
        maxlength="100" show-word-limit placeholder="打招呼消息" />
      <template #footer>
        <el-button @click="applyVisible = false">取消</el-button>
        <el-button type="primary" @click="onApply">确认申请</el-button>
      </template>
    </el-dialog>
  </el-card>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { friendApi, reviewApi, serviceApi, volunteerApi } from '@/api/modules'
import type { MatchItem, RequestReviewState, ServiceRequest, SilverMine } from '@/api/types'
import { useIsMobile } from '@/composables/useIsMobile'
import { useUserStore } from '@/stores/user'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const isMobile = useIsMobile()

// 银龄志愿者资格（老人接单准入）
const silver = ref<SilverMine | null>(null)
const silverApproved = computed(() => silver.value?.qualification?.status === 'approved')
const canApply = computed(() => isVolunteer.value || silverApproved.value)

async function loadSilver() {
  if (userStore.role !== 'elder') return
  try { silver.value = await volunteerApi.mine() } catch { /* 忽略 */ }
}

function openSilver() {
  window.dispatchEvent(new CustomEvent('tb-open-silver'))
}
const detail = ref<ServiceRequest | null>(null)

const isPublisher = computed(() => detail.value?.publisher_id === userStore.user?.id)
const isVolunteer = computed(() => userStore.user?.role === 'volunteer')
const isAcceptor = computed(() => detail.value?.acceptor_id === userStore.user?.id)
const hasApplied = computed(() => detail.value?.orders?.some(o => o.volunteer_id === userStore.user?.id))

function statusText(s: string) {
  return { pending: '待接单', in_progress: '进行中', confirming: '待确认', completed: '已完成', cancelled: '已取消' }[s] || s
}
function statusTagType(s: string) {
  return ({ pending: 'primary', in_progress: 'success', confirming: 'warning', completed: 'info', cancelled: 'danger' } as Record<string, any>)[s] || 'info'
}
function formatTime(t?: string | null) {
  return t ? t.replace('T', ' ').slice(0, 16) : ''
}

async function load() {
  detail.value = await serviceApi.detail(Number(route.params.id))
  await loadReviews()
  await loadRecommend()
  await loadSilver()
}

// ---- 智能推荐接单人（发布者、待接单、已过审时展示） ----
const recommend = ref<{ items: MatchItem[]; message?: string }>({ items: [] })
const invitedIds = ref<number[]>([])

async function loadRecommend() {
  if (!detail.value) return
  if (isPublisher.value && detail.value.audit_status === 1 && detail.value.status === 'pending') {
    recommend.value = await serviceApi.recommend(detail.value.id)
  } else {
    recommend.value = { items: [] }
  }
}

async function onInvite(row: MatchItem) {
  const res = await serviceApi.invite(detail.value!.id, row.volunteer_id)
  ElMessage.success(res.message)
  invitedIds.value.push(row.volunteer_id)
}

// ---- 评价与信用分 ----
const reviewState = ref<RequestReviewState | null>(null)
const reviewVisible = ref(false)
const reviewForm = reactive({ score: 5, tags: [] as string[], content: '' })
const currentTags = computed(() =>
  reviewState.value?.target_role ? reviewState.value.tags[reviewState.value.target_role] : [])

function creditTagType(score?: number | null) {
  const s = Number(score ?? 5)
  return s >= 4.5 ? 'success' : s >= 3 ? 'warning' : 'danger'
}

async function loadReviews() {
  if (!detail.value) return
  reviewState.value = await reviewApi.forRequest(detail.value.id)
}

function openReview() {
  reviewForm.score = 5
  reviewForm.tags = []
  reviewForm.content = ''
  reviewVisible.value = true
}

async function onSubmitReview() {
  if (!reviewForm.score) {
    ElMessage.warning('请先选择评分')
    return
  }
  await reviewApi.submit({
    request_id: detail.value!.id,
    score: reviewForm.score,
    tags: reviewForm.tags,
    content: reviewForm.content || undefined,
  })
  ElMessage.success('评价成功，感谢你的反馈！')
  reviewVisible.value = false
  await load()
}

// ---- 申请接单（志愿者）：可选同时发送好友申请 ----
const applyVisible = ref(false)
const alsoFriend = ref(true)
const greetText = ref('')

function openApply() {
  greetText.value = `你好，我想接下您的需求「${detail.value?.title}」，方便的话加个好友沟通服务细节`
  applyVisible.value = true
}

async function onApply() {
  await serviceApi.apply(detail.value!.id)
  let friendTip = ''
  if (alsoFriend.value && detail.value) {
    try {
      await friendApi.sendRequest(detail.value.publisher_id, greetText.value)
      friendTip = '，已同时发送好友申请'
    } catch {
      friendTip = ''   // 已是好友或已有申请，不影响接单
    }
  }
  ElMessage.success('申请成功，等待发布者选定' + friendTip)
  applyVisible.value = false
  load()
}

// ---- 选定接单（发布者）：按好友状态衔接"是否加为好友 → 进入聊天" ----
async function onAccept(volunteerId: number) {
  await ElMessageBox.confirm('选定后其他申请将自动失效，确定选择该志愿者吗？', '选定接单', { type: 'warning' })
  const res = await serviceApi.accept(detail.value!.id, volunteerId)
  const order = res.orders?.find(o => o.volunteer_id === volunteerId)
  const name = order?.volunteer_name || '该志愿者'
  const status = order?.friend_status || 'none'
  ElMessage.success('已选定志愿者，需求进入进行中')
  await load()
  await afterAccept(volunteerId, name, status)
}

async function afterAccept(volunteerId: number, name: string, status: string) {
  const title = detail.value?.title || '本次服务'
  if (status === 'friend') {
    // 已是好友 → 直接询问是否去沟通
    try {
      await ElMessageBox.confirm(`已选定「${name}」。是否现在和 TA 沟通服务细节？`, '可以开始沟通了', {
        confirmButtonText: '去沟通', cancelButtonText: '稍后', type: 'success',
      })
      router.push(`/friends?chat=${volunteerId}`)
    } catch { /* 稍后 */ }
    return
  }
  if (status === 'requested') {
    // 对方已发来好友申请 → 询问是否通过，通过后进入聊天 + 自动系统招呼
    try {
      await ElMessageBox.confirm(
        `「${name}」申请加你为好友。通过后可以与 TA 聊天，沟通服务细节。`,
        '好友申请', { confirmButtonText: '通过并聊天', cancelButtonText: '暂不', type: 'info' },
      )
      const list = await friendApi.requests()
      const req = list.find(r => r.from_id === volunteerId)
      if (req) {
        await friendApi.accept(req.id, `你发布的「${title}」已由 ${name} 承接`)
        ElMessage.success('已通过好友申请')
        router.push(`/friends?chat=${volunteerId}`)
      }
    } catch { /* 暂不 */ }
    return
  }
  if (status === 'sent') {
    ElMessage.info(`你已向 ${name} 发送过好友申请，对方通过后即可聊天`)
    return
  }
  // 没有任何关系 → 询问是否发送好友申请
  try {
    await ElMessageBox.confirm(
      `已选定「${name}」。是否向 TA 发送好友申请，方便沟通服务细节？`,
      '是否加为好友', { confirmButtonText: '发送申请', cancelButtonText: '暂不', type: 'info' },
    )
    await friendApi.sendRequest(volunteerId, `你好，我发布的「${title}」由你承接，方便沟通服务细节`)
    ElMessage.success('好友申请已发送，对方通过后即可聊天')
  } catch { /* 暂不 */ }
}

async function onComplete() {
  await ElMessageBox.confirm('确认已完成本次服务？完成后等待发布者确认结算。', '服务完成', { type: 'info' })
  await serviceApi.complete(detail.value!.id)
  ElMessage.success('已标记完成，等待发布者确认')
  load()
}

async function onConfirm() {
  await ElMessageBox.confirm(
    `确认服务已完成？系统将向志愿者 ${detail.value?.acceptor_name} 发放 ${Number(detail.value?.estimated_hours) * 60} 分（1 小时 = 60 分）。`,
    '确认完成并结算', { type: 'success' },
  )
  await serviceApi.confirm(detail.value!.id)
  ElMessage.success('结算成功！时间分已发放给志愿者')
  userStore.refresh()
  load()
}

async function onCancel() {
  await ElMessageBox.confirm('确定取消该需求吗？', '取消需求', { type: 'warning' })
  await serviceApi.cancel(detail.value!.id)
  ElMessage.success('已取消')
  load()
}

onMounted(load)
</script>

<style scoped>
.header { margin-bottom: 16px; }
.info { margin-bottom: 16px; }
.reject-tip { margin-bottom: 16px; }
.greet-input { margin-top: 12px; }
.reviews { margin-top: 8px; }
.reviews h3 { margin-bottom: 12px; }
.review-tip { margin-bottom: 12px; }
.review-item { padding: 10px 0; border-bottom: 1px dashed #ebeef5; }
.review-head { display: flex; align-items: center; gap: 10px; }
.review-time { color: #c0c4cc; font-size: 12px; margin-left: auto; }
.review-tags { margin-top: 6px; display: flex; gap: 6px; flex-wrap: wrap; }
.review-content { margin-top: 6px; color: #606266; font-size: 14px; }
.rate-row { display: flex; align-items: center; gap: 8px; margin-bottom: 16px; }
.rate-label { color: #606266; flex-shrink: 0; width: 76px; }
.tag-box { margin-right: 8px; }
.hint { color: #909399; font-size: 12px; }
.actions { margin-bottom: 16px; }
.orders h3 { margin-bottom: 12px; }
.silver-tip { margin-bottom: 16px; }
.recommend { margin-top: 8px; margin-bottom: 16px; }
.recommend h3 { margin-bottom: 12px; }
.recommend .hint { font-weight: 400; }
.mtag { margin-right: 6px; }
</style>

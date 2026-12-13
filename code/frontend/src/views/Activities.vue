<template>
  <div>
    <el-card shadow="never" class="toolbar">
      <div class="toolbar-row">
        <el-select v-model="category" placeholder="活动分类" clearable style="width: 150px" @change="load">
          <el-option v-for="c in categories" :key="c" :label="c" :value="c" />
        </el-select>
        <el-input v-model="keyword" placeholder="搜索活动名称" clearable style="width: 200px"
          @keyup.enter="load" @clear="load" />
        <el-button type="primary" @click="load">查询</el-button>
        <el-button type="success" @click="openCreate">＋ 发起社区活动</el-button>
        <el-radio-group v-model="tab" class="tabs" @change="load">
          <el-radio-button value="all">全部活动</el-radio-button>
          <el-radio-button value="joined">我报名的</el-radio-button>
          <el-radio-button value="organized">我发起的</el-radio-button>
        </el-radio-group>
      </div>
    </el-card>

    <!-- 活动卡片列表 -->
    <div class="grid">
      <el-card v-for="a in list" :key="a.id" shadow="hover" class="act-card" @click="openDetail(a.id)">
        <div class="card-head">
          <span class="act-title">{{ a.title }}</span>
          <el-tag :type="statusType(a.status)" effect="dark" size="small">{{ statusText(a.status) }}</el-tag>
        </div>
        <div class="card-tags">
          <el-tag size="small" effect="plain">{{ a.category }}</el-tag>
          <el-tag v-if="a.audit_status === 0" size="small" type="warning">待审核</el-tag>
          <el-tag v-if="a.audit_status === 2" size="small" type="danger">已驳回</el-tag>
        </div>
        <div class="card-line">🕐 {{ fmt(a.start_time) }}</div>
        <div class="card-line">📍 {{ a.location }}</div>
        <div class="card-line">
          👥 已接龙 <b class="num">{{ a.signup_count }}</b><span v-if="a.capacity">/{{ a.capacity }}</span> 人
          <template v-if="a.need_volunteer">
            　🧑🍳 志愿岗 <b class="num">{{ a.volunteer_count }}</b>/{{ a.volunteer_slots }}
          </template>
        </div>
        <div class="card-foot">
          <span class="organizer">由 {{ a.organizer_name }} 发起</span>
          <div class="foot-actions" @click.stop>
            <el-tag v-if="a.my_signup" :type="a.my_signup.is_volunteer ? 'warning' : 'success'" size="small">
              {{ a.my_signup.is_volunteer ? '已认领志愿岗' : '已接龙' }}（NO.{{ a.my_signup.seq }}）
            </el-tag>
            <el-button v-else-if="canSignup(a)" type="primary" size="small" @click="openDetail(a.id)">我要接龙</el-button>
            <el-button size="small" text type="primary" @click="openDetail(a.id)">查看详情</el-button>
          </div>
        </div>
      </el-card>
      <el-empty v-if="!list.length" description="暂无活动，点击「发起社区活动」组织一场吧" class="empty" />
    </div>

    <!-- 活动详情 + 接龙名单 + 相册 -->
    <el-dialog v-model="detailVisible" :title="detail?.title" width="720px" top="6vh">
      <div v-if="detail" class="detail-body">
        <div class="detail-head">
          <el-tag :type="statusType(detail.status)" effect="dark">{{ statusText(detail.status) }}</el-tag>
          <el-tag effect="plain">{{ detail.category }}</el-tag>
          <span class="dim">由 {{ detail.organizer_name }} 发起</span>
          <el-tag v-if="detail.audit_status === 0" type="warning">待审核</el-tag>
          <el-tag v-if="detail.audit_status === 2" type="danger">已驳回：{{ detail.audit_remark }}</el-tag>
        </div>
        <el-descriptions :column="isMobile ? 1 : 2" border size="small">
          <el-descriptions-item label="活动时间">{{ fmt(detail.start_time) }}（开始后报名截止）</el-descriptions-item>
          <el-descriptions-item label="活动地点">{{ detail.location }}</el-descriptions-item>
          <el-descriptions-item label="人数上限">{{ detail.capacity || '不限' }} 人（已接龙 {{ detail.signup_count }} 人）</el-descriptions-item>
          <el-descriptions-item label="志愿岗位">
            <template v-if="detail.need_volunteer">
              {{ detail.volunteer_slots }} 个（已认领 {{ detail.volunteer_count }}），补助 {{ detail.volunteer_reward }} 时间分/人（由社区蓄水池发放）
            </template>
            <template v-else>本次不招募志愿者</template>
          </el-descriptions-item>
          <el-descriptions-item v-if="detail.description" label="活动说明" :span="2">{{ detail.description }}</el-descriptions-item>
        </el-descriptions>
        <el-alert v-if="detail.need_volunteer && detail.volunteer_desc" type="warning" :closable="false" show-icon
          :title="`志愿岗位：${detail.volunteer_desc}`"
          description="认领志愿岗位并到场服务后，补助将由公共蓄水池发放" />
        <el-alert v-if="detail.need_volunteer && detail.allow_elder_volunteer" type="success" :closable="false" show-icon
          title="本活动允许银龄志愿者参与（低风险）"
          description="未取得银龄志愿者资格的老人也可报名活动志愿岗；现场安全由活动组织者负责。" />

        <!-- 接龙名单（微信接龙式） -->
        <div class="signup-block">
          <h4>📋 接龙名单（{{ detail.signups?.length || 0 }} 人）</h4>
          <div v-if="detail.signups?.length" class="signup-list">
            <div v-for="s in detail.signups" :key="s.id" class="signup-item">
              <span class="seq">{{ s.seq }}.</span>
              <span class="name">{{ s.user_name }}</span>
              <el-tag v-if="s.is_volunteer" size="small" type="warning" effect="plain">志愿岗</el-tag>
              <span v-if="s.remark" class="remark">{{ s.remark }}</span>
              <el-tag v-if="s.rewarded" size="small" type="success" effect="plain">已发补助</el-tag>
              <el-tag v-else-if="s.attended" size="small" type="success" effect="plain">已到场</el-tag>
            </div>
          </div>
          <div v-else class="dim">还没有人接龙，快来当第一个吧～</div>
          <div v-if="detail.my_signup" class="my-seq">
            我参加了：接龙号 NO.{{ detail.my_signup.seq }}
            <el-tag v-if="detail.my_signup.is_volunteer" size="small" type="warning">志愿岗</el-tag>
            <el-tag v-if="detail.my_signup.remark" size="small" effect="plain">备注：{{ detail.my_signup.remark }}</el-tag>
          </div>
        </div>

        <!-- 活动相册 -->
        <div v-if="detail.photos?.length" class="photo-block">
          <h4>📷 活动相册（{{ detail.photos.length }}）</h4>
          <div class="photo-grid">
            <el-image v-for="p in detail.photos" :key="p.id" :src="p.path" fit="cover"
              :preview-src-list="detail.photos.map(x => x.path)" class="photo" />
          </div>
        </div>
      </div>

      <template #footer>
        <div class="footer-actions">
          <!-- 发起人操作（管理员可管理任何活动，与后端权限一致） -->
          <template v-if="detail && (detail.is_organizer || isAdmin)">
            <el-button v-if="isAdmin && detail.status === 'signup'" type="primary" plain @click="onForceStart">
              ⏩ 立即开始（演示）
            </el-button>
            <el-upload v-if="detail.status === 'ongoing' || detail.status === 'finished'"
              :show-file-list="false" :http-request="onUploadPhoto" multiple accept="image/*" class="uploader">
              <el-button type="info" plain>📷 上传活动照片</el-button>
            </el-upload>
            <el-button v-if="detail.status === 'signup' || detail.status === 'ongoing'" type="warning" @click="openSettle">
              结束活动{{ detail.volunteer_count ? '并结算志愿补助' : '' }}
            </el-button>
            <el-button v-if="detail.status === 'signup' || detail.status === 'ongoing'" type="danger" plain @click="onCancelActivity">
              取消活动
            </el-button>
          </template>
          <!-- 居民操作 -->
          <template v-else-if="detail">
            <template v-if="detail.my_signup">
              <el-button v-if="detail.status === 'signup'" type="danger" plain @click="onLeave">取消报名</el-button>
            </template>
            <el-button v-else-if="canSignup(detail)" type="primary" size="large" @click="openSignup">
              ✋ 我要接龙报名
            </el-button>
            <span v-else-if="detail.status === 'signup'" class="dim">您是发起人，无需报名</span>
            <span v-else class="dim">报名已截止</span>
          </template>
          <el-button @click="detailVisible = false">关闭</el-button>
        </div>
      </template>
    </el-dialog>

    <!-- 接龙报名 -->
    <el-dialog v-model="signupVisible" title="接龙报名" width="480px">
      <template v-if="detail?.need_volunteer">
        <el-checkbox v-model="signupForm.is_volunteer" :disabled="elderCannotVolunteer" class="volunteer-check">
          我要认领志愿岗位（{{ detail?.volunteer_desc || '活动志愿服务' }}，补助 {{ detail?.volunteer_reward }} 时间分）
        </el-checkbox>
        <el-alert v-if="elderCannotVolunteer" type="info" :closable="false" show-icon class="volunteer-tip"
          title="该活动未开放银龄志愿岗，您可正常接龙参加活动"
          description="如需认领志愿岗位，请先申请银龄志愿者资格。" />
        <el-alert v-else-if="userStore.role === 'elder' && !silverApproved && detail?.allow_elder_volunteer"
          type="success" :closable="false" show-icon class="volunteer-tip"
          title="本活动开放银龄参与（低风险），您可以直接认领志愿岗" />
      </template>
      <el-input v-model="signupForm.remark" maxlength="50" show-word-limit
        placeholder="接龙备注（选填，如：带老伴一起去）" class="remark-input" />
      <template #footer>
        <el-button @click="signupVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="onSignup">确认接龙</el-button>
      </template>
    </el-dialog>

    <!-- 结束活动：确认到场志愿者，蓄水池发放补助 -->
    <el-dialog v-model="settleVisible" title="结束活动" width="560px">
      <div v-if="detail" class="settle-body">
        <el-alert v-if="volunteers.length" type="warning" :closable="false" show-icon
          :title="`请勾选实际到场的志愿者（每人补助 ${detail.volunteer_reward} 时间分，由公共蓄水池发放）`"
          description="未勾选的志愿者不发放补助；活动只能结算一次" />
        <el-alert v-else type="info" :closable="false" show-icon
          title="本活动没有认领志愿岗位的居民" description="确认后活动将标记为已结束" />
        <el-checkbox-group v-if="volunteers.length" v-model="settleForm.volunteer_ids" class="volunteer-list">
          <el-checkbox v-for="s in volunteers" :key="s.id" :value="s.id" border class="volunteer-item">
            {{ s.user_name }}（NO.{{ s.seq }}）{{ s.remark ? '· ' + s.remark : '' }}
          </el-checkbox>
        </el-checkbox-group>
      </div>
      <template #footer>
        <el-button @click="settleVisible = false">取消</el-button>
        <el-button type="warning" :loading="submitting" @click="onFinish">确认结束活动</el-button>
      </template>
    </el-dialog>

    <!-- 发起活动 -->
    <el-dialog v-model="createVisible" title="发起社区活动" width="600px" :close-on-click-modal="false">
      <el-form :model="createForm" label-width="100px">
        <el-form-item label="活动标题" required>
          <el-input v-model="createForm.title" maxlength="50" placeholder="如：重阳节包饺子活动" />
        </el-form-item>
        <el-form-item label="活动分类" required>
          <el-select v-model="createForm.category" style="width: 200px" placeholder="选择分类">
            <el-option v-for="c in categories" :key="c" :label="c" :value="c" />
          </el-select>
        </el-form-item>
        <el-form-item label="活动时间" required>
          <el-date-picker v-model="createForm.start_time" type="datetime" placeholder="活动开始时间（同时也是报名截止时间）"
            style="width: 100%" :disabled-date="(d: Date) => d.getTime() < Date.now() - 86400000" />
        </el-form-item>
        <el-form-item label="活动地点" required>
          <el-input v-model="createForm.location" placeholder="如：社区活动中心·一楼食堂" />
        </el-form-item>
        <el-form-item label="人数上限">
          <el-input-number v-model="createForm.capacity" :min="0" :max="200" />
          <span class="hint">人（0 = 不限）</span>
        </el-form-item>
        <el-form-item label="活动说明">
          <el-input v-model="createForm.description" type="textarea" :rows="3"
            placeholder="介绍一下活动内容、注意事项等" />
        </el-form-item>
        <el-form-item label="招募志愿者">
          <el-switch v-model="createForm.need_volunteer" active-text="需要" inactive-text="不需要" />
        </el-form-item>
        <template v-if="createForm.need_volunteer">
          <el-form-item label="银龄参与">
            <el-switch v-model="createForm.allow_elder_volunteer" active-text="允许" inactive-text="不允许" />
            <span class="hint">低风险活动可允许银龄（含未取得资格的老人）参与志愿岗</span>
          </el-form-item>
          <el-form-item label="岗位数">
            <el-input-number v-model="createForm.volunteer_slots" :min="1" :max="20" />
            <span class="hint">个（如：2名帮厨、1名摄影）</span>
          </el-form-item>
          <el-form-item label="补助/人">
            <el-input-number v-model="createForm.volunteer_reward" :min="0" :max="300" :step="10" :precision="0" />
            <span class="hint">时间分（1 小时 = 60 分；活动结束后由公共蓄水池发放给到场志愿者）</span>
          </el-form-item>
          <el-form-item label="岗位说明">
            <el-input v-model="createForm.volunteer_desc" maxlength="100"
              placeholder="如：需要2名帮厨、1名摄影志愿者" />
          </el-form-item>
        </template>
      </el-form>
      <template #footer>
        <el-button @click="createVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="onCreate">提交（居民发起需管理员审核）</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
/**
 * 社区活动 · 接龙报名（微信"群接龙"式）：
 * 发起活动（可选招募志愿者）→ 居民接龙报名/认领志愿岗 → 活动开始自动截止报名 →
 * 上传活动照片 → 结束活动时确认到场志愿者，由公共蓄水池发放志愿补助。
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { activityApi, adminApi, volunteerApi } from '@/api/modules'
import type { ActivityItem, ActivitySignupItem, SilverMine } from '@/api/types'
import { useIsMobile } from '@/composables/useIsMobile'
import { useUserStore } from '@/stores/user'

const userStore = useUserStore()
const isAdmin = computed(() => userStore.user?.role === 'admin')
const isMobile = useIsMobile()

// 银龄志愿者资格（决定老人能否认领活动志愿岗）
const silver = ref<SilverMine | null>(null)
const silverApproved = computed(() => silver.value?.qualification?.status === 'approved')
const elderCannotVolunteer = computed(() =>
  userStore.role === 'elder' && !silverApproved.value && !detail.value?.allow_elder_volunteer)

async function loadSilver() {
  if (userStore.role !== 'elder') return
  try { silver.value = await volunteerApi.mine() } catch { /* 忽略 */ }
}

const list = ref<ActivityItem[]>([])
const categories = ref<string[]>(['文体娱乐', '健康义诊', '节日聚会', '学习讲座', '志愿服务', '其他'])
const category = ref('')
const keyword = ref('')
const tab = ref('all')
const detailVisible = ref(false)
const detail = ref<ActivityItem | null>(null)

function fmt(t?: string | null) {
  return t ? t.replace('T', ' ').slice(0, 16) : ''
}
function statusText(s: string) {
  return { signup: '报名中', ongoing: '进行中', finished: '已结束', cancelled: '已取消' }[s] || s
}
function statusType(s: string) {
  return ({ signup: 'success', ongoing: 'primary', finished: 'info', cancelled: 'danger' } as Record<string, any>)[s] || 'info'
}
function canSignup(a: ActivityItem) {
  return a.audit_status === 1 && a.status === 'signup' && !a.is_organizer
}

async function load() {
  if (tab.value === 'organized') {
    list.value = (await activityApi.mine()).organized
  } else if (tab.value === 'joined') {
    list.value = (await activityApi.mine()).joined
  } else {
    list.value = await activityApi.list({
      category: category.value || undefined,
      keyword: keyword.value || undefined,
    })
  }
}

async function openDetail(id: number) {
  detail.value = await activityApi.detail(id)
  detailVisible.value = true
}

// ---- 接龙报名 / 取消报名 ----
const signupVisible = ref(false)
const signupForm = reactive({ is_volunteer: false, remark: '' })

function openSignup() {
  signupForm.is_volunteer = false
  signupForm.remark = ''
  signupVisible.value = true
}

const submitting = ref(false)

async function onSignup() {
  if (!detail.value) return
  submitting.value = true
  try {
    const res = await activityApi.signup(detail.value.id, { ...signupForm })
    ElMessage.success(res.message)
    signupVisible.value = false
    await openDetail(detail.value.id)
    load()
  } finally {
    submitting.value = false
  }
}

async function onLeave() {
  if (!detail.value) return
  await ElMessageBox.confirm('确定取消报名吗？名额会释放给其他邻居。', '取消报名', { type: 'warning' })
  const res = await activityApi.leave(detail.value.id)
  ElMessage.info(res.message)
  await openDetail(detail.value.id)
  load()
}

// ---- 结束活动（结算志愿补助） ----
const settleVisible = ref(false)
const settleForm = reactive({ volunteer_ids: [] as number[] })
const volunteers = ref<ActivitySignupItem[]>([])

function openSettle() {
  const vs = (detail.value?.signups || []).filter(s => s.is_volunteer && !s.rewarded)
  volunteers.value = vs
  settleForm.volunteer_ids = vs.map(s => s.id)
  settleVisible.value = true
}

async function onFinish() {
  if (!detail.value) return
  submitting.value = true
  try {
    const res = await activityApi.finish(detail.value.id, settleForm.volunteer_ids)
    ElMessage.success(res.message)
    settleVisible.value = false
    await openDetail(detail.value.id)
    userStore.refresh()
    load()
  } finally {
    submitting.value = false
  }
}

async function onCancelActivity() {
  if (!detail.value) return
  await ElMessageBox.confirm('确定取消该活动吗？已报名的居民请自行通知。', '取消活动', { type: 'warning' })
  const res = await activityApi.cancel(detail.value.id)
  ElMessage.info(res.message)
  await openDetail(detail.value.id)
  load()
}

/** 【演示用】立即开始活动（真实场景由定时任务在到达开始时间后自动流转） */
async function onForceStart() {
  if (!detail.value) return
  await ElMessageBox.confirm(
    '演示用：将立即把活动时间改为当前并进入"进行中"（报名截止，可上传照片和结束结算）。确定吗？',
    '立即开始活动', { type: 'info' },
  )
  const res = await adminApi.startActivity(detail.value.id)
  ElMessage.success(res.message)
  await openDetail(detail.value.id)
  load()
}

async function onUploadPhoto(options: any) {
  if (!detail.value) return
  const fd = new FormData()
  fd.append('files', options.file)
  try {
    const res = await activityApi.uploadPhotos(detail.value.id, fd)
    ElMessage.success(res.message)
    await openDetail(detail.value.id)
  } catch {
    /* 错误已由拦截器提示 */
  }
}

// ---- 发起活动 ----
const createVisible = ref(false)
const createForm = reactive({
  title: '', category: '', start_time: '', location: '', capacity: 0, description: '',
  need_volunteer: false, allow_elder_volunteer: false,
  volunteer_slots: 1, volunteer_reward: 60, volunteer_desc: '',
})

function openCreate() {
  Object.assign(createForm, {
    title: '', category: '', start_time: '', location: '', capacity: 0, description: '',
    need_volunteer: false, allow_elder_volunteer: false,
    volunteer_slots: 1, volunteer_reward: 60, volunteer_desc: '',
  })
  createVisible.value = true
}

async function onCreate() {
  if (!createForm.title || !createForm.category || !createForm.start_time || !createForm.location) {
    ElMessage.warning('请填写活动标题、分类、时间和地点')
    return
  }
  submitting.value = true
  try {
    const res = await activityApi.create({
      ...createForm,
      start_time: new Date(createForm.start_time).toISOString(),
    })
    ElMessage.success(res.message)
    createVisible.value = false
    tab.value = 'organized'
    load()
  } finally {
    submitting.value = false
  }
}

onMounted(async () => {
  load()
  loadSilver()
  try {
    categories.value = await activityApi.categories()
  } catch { /* 使用默认分类 */ }
})
</script>

<style scoped>
.toolbar { margin-bottom: 16px; }
.toolbar-row { display: flex; gap: 12px; align-items: center; }
.tabs { margin-left: auto; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(340px, 1fr)); gap: 16px; }
@media (max-width: 768px) {
  .grid { grid-template-columns: 1fr; }
}
.act-card { cursor: pointer; border-radius: 10px; }
.act-card :deep(.el-card__body) { padding: 16px; }
.card-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.act-title { font-size: 17px; font-weight: 700; color: #303133; }
.card-tags { display: flex; gap: 6px; margin: 10px 0 8px; }
.card-line { color: #606266; font-size: 14px; line-height: 2; }
.num { color: #e6a23c; }
.card-foot {
  display: flex; justify-content: space-between; align-items: center;
  margin-top: 10px; padding-top: 10px; border-top: 1px dashed #ebeef5;
}
.organizer { color: #909399; font-size: 12px; }
.foot-actions { display: flex; align-items: center; gap: 6px; }
.empty { grid-column: 1 / -1; }
.detail-body { display: flex; flex-direction: column; gap: 14px; }
.detail-head { display: flex; align-items: center; gap: 10px; }
.dim { color: #909399; font-size: 13px; }
.signup-block h4, .photo-block h4 { margin-bottom: 8px; }
.signup-list { display: flex; flex-direction: column; gap: 6px; max-height: 220px; overflow: auto; }
.signup-item { display: flex; align-items: center; gap: 8px; font-size: 15px; padding: 4px 8px; border-radius: 6px; background: #f7f9fb; }
.signup-item .seq { color: var(--el-color-primary); font-weight: 700; width: 26px; }
.signup-item .name { font-weight: 600; }
.signup-item .remark { color: #909399; font-size: 13px; }
.my-seq { margin-top: 8px; color: #67c23a; font-size: 14px; display: flex; align-items: center; gap: 6px; }
.photo-grid { display: flex; flex-wrap: wrap; gap: 8px; }
.photo { width: 92px; height: 92px; border-radius: 8px; }
.footer-actions { display: flex; justify-content: flex-end; align-items: center; gap: 10px; flex-wrap: wrap; }
.uploader { display: inline-block; }
.volunteer-check { margin-bottom: 12px; white-space: normal; height: auto; }
.volunteer-tip { margin-bottom: 12px; }
.remark-input { margin-top: 4px; }
.settle-body { display: flex; flex-direction: column; gap: 12px; }
.volunteer-list { display: flex; flex-direction: column; gap: 8px; }
.volunteer-item { margin-right: 0 !important; }
.hint { color: #909399; font-size: 12px; margin-left: 8px; }
</style>

<template>
  <div>
    <el-card shadow="never" class="toolbar">
      <div class="toolbar-row">
        <el-input v-model="keyword" placeholder="搜索服务关键词" clearable style="width: 240px"
          @keyup.enter="load" @clear="load" />
        <el-select v-model="category" placeholder="服务类型" clearable style="width: 160px" @change="load">
          <el-option v-for="c in categories" :key="c" :label="c" :value="c" />
        </el-select>
        <el-button type="primary" @click="load">查询</el-button>
        <el-button type="success" @click="dialogVisible = true">＋ 发布服务需求</el-button>
        <el-radio-group v-model="tab" class="tabs" @change="load">
          <el-radio-button value="all">全部需求</el-radio-button>
          <el-radio-button v-if="!isAdmin" :value="isVolunteer ? 'applied' : 'mine'">
            {{ isVolunteer ? '我申请的' : '我发布的' }}
          </el-radio-button>
          <el-radio-button v-if="isVolunteer" value="invites">
            接单邀请<span v-if="pendingInvites" class="invite-num">（{{ pendingInvites }}）</span>
          </el-radio-button>
        </el-radio-group>
      </div>
    </el-card>

    <!-- 接单邀请（智能匹配推荐 / 系统超时派单） -->
    <el-card v-if="tab === 'invites'" shadow="never">
      <el-alert type="info" :closable="false" show-icon class="invite-tip"
        title="接单邀请：发布者从「智能推荐」中选中了您，或需求超时无人接单由系统按匹配分自动派单"
        description="接受后会自动提交接单申请，等待发布者选定" />
      <el-table :data="invites" stripe :header-cell-style="{ background: '#f5f7fa' }">
        <el-table-column label="服务标题" min-width="200" show-overflow-tooltip>
          <template #default="{ row }">
            <a class="link" @click="goDetailById(row.request_id)">{{ row.title }}</a>
          </template>
        </el-table-column>
        <el-table-column prop="category" label="类型" width="100" />
        <el-table-column prop="publisher_name" label="发布人" width="100" />
        <el-table-column label="服务时间" width="165">
          <template #default="{ row }">{{ formatTime(row.service_time) }}</template>
        </el-table-column>
        <el-table-column prop="address" label="地点" min-width="150" show-overflow-tooltip />
        <el-table-column label="匹配分" width="110">
          <template #default="{ row }">
            <el-tooltip :content="row.reason || ''" placement="top">
              <el-tag type="warning" effect="plain">{{ row.match_score ?? '—' }} 分</el-tag>
            </el-tooltip>
          </template>
        </el-table-column>
        <el-table-column label="来源" width="110">
          <template #default="{ row }">
            <el-tag :type="row.source === 'auto' ? 'success' : 'primary'" size="small">{{ row.source_text }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="inviteStatusType(row.status)" size="small">{{ inviteStatusText(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="170">
          <template #default="{ row }">
            <template v-if="row.status === 'pending'">
              <el-button type="success" size="small" @click="onAcceptInvite(row)">接受</el-button>
              <el-button size="small" @click="onIgnoreInvite(row)">忽略</el-button>
            </template>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-card v-else shadow="never">
      <el-table :data="list" stripe :header-cell-style="{ background: '#f5f7fa' }" @row-click="goDetail">
        <el-table-column prop="title" label="服务标题" min-width="220" show-overflow-tooltip>
          <template #default="{ row }">
            <span class="title">{{ row.title }}</span>
            <el-tag v-if="row.audit_status === 0" type="warning" size="small">待审核</el-tag>
            <el-tag v-else-if="row.audit_status === 2" type="danger" size="small">已驳回</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="category" label="类型" width="100" />
        <el-table-column prop="publisher_name" label="发布人" width="100" />
        <el-table-column label="服务时间" width="170">
          <template #default="{ row }">{{ formatTime(row.service_time) }}</template>
        </el-table-column>
        <el-table-column prop="address" label="地点" min-width="160" show-overflow-tooltip />
        <el-table-column prop="estimated_hours" label="时长(h)" width="90" />
        <el-table-column label="状态" width="110">
          <template #default="{ row }">
            <el-tag :type="statusTagType(row.status)">{{ statusText(row.status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="申请" width="80" align="center">
          <template #default="{ row }">
            <span v-if="row.order_count" class="apply-count" :title="`${row.order_count} 人申请`">
              <el-icon :size="18"><User /></el-icon>
              <span class="apply-num">{{ row.order_count > 99 ? '99+' : row.order_count }}</span>
            </span>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 发布需求对话框 -->
    <el-dialog v-model="dialogVisible" title="发布服务需求" width="560px">
      <el-form :model="form" label-width="100px">
        <el-form-item label="服务标题" required>
          <el-input v-model="form.title" placeholder="如：明天上午陪我去医院复诊" />
        </el-form-item>
        <el-form-item label="服务类型" required>
          <el-select v-model="form.category" placeholder="选择类型" style="width: 100%">
            <el-option v-for="c in categories" :key="c" :label="c" :value="c" />
          </el-select>
        </el-form-item>
        <el-form-item label="服务时间" required>
          <el-date-picker v-model="form.service_time" type="datetime" placeholder="选择期望时间"
            style="width: 100%" :disabled-date="(d: Date) => d.getTime() < Date.now()" />
        </el-form-item>
        <el-form-item label="服务地点" required>
          <el-input v-model="form.address" placeholder="如：阳光社区3栋102" />
        </el-form-item>
        <el-form-item label="预估时长">
          <el-input-number v-model="form.estimated_hours" :min="0.5" :max="24" :step="0.5" />
          <span class="hint">小时（完成后按 {{ form.estimated_hours * 60 }} 分结算，1 小时 = 60 分）</span>
        </el-form-item>
        <el-form-item label="详细描述">
          <el-input v-model="form.description" type="textarea" :rows="3"
            placeholder="请描述需求细节，便于志愿者了解情况" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="onPublish">提交（待管理员审核）</el-button>
      </template>
    </el-dialog>

    <!-- 余额不足时引导借时间分 -->
    <BorrowDialog v-model="borrowVisible" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { User } from '@element-plus/icons-vue'
import { serviceApi } from '@/api/modules'
import type { InviteItem, ServiceRequest } from '@/api/types'
import BorrowDialog from '@/components/BorrowDialog.vue'
import { useUserStore } from '@/stores/user'

const router = useRouter()
const userStore = useUserStore()

const isAdmin = computed(() => userStore.user?.role === 'admin')
const isVolunteer = computed(() => userStore.user?.role === 'volunteer')

const list = ref<ServiceRequest[]>([])
const invites = ref<InviteItem[]>([])
const keyword = ref('')
const category = ref('')
const tab = ref('all')
const categories = ['生活照料', '医疗陪护', '家政服务', '代办跑腿', '精神陪伴', '其他']
const dialogVisible = ref(false)
const submitting = ref(false)
const borrowVisible = ref(false)

const pendingInvites = computed(() => invites.value.filter(i => i.status === 'pending').length)

const form = reactive({
  title: '', category: '', service_time: '', address: '', estimated_hours: 1, description: '',
})

function statusText(s: string) {
  return { pending: '待接单', in_progress: '进行中', confirming: '待确认', completed: '已完成', cancelled: '已取消' }[s] || s
}
function statusTagType(s: string) {
  return ({ pending: 'primary', in_progress: 'success', confirming: 'warning', completed: 'info', cancelled: 'danger' } as Record<string, any>)[s] || 'info'
}
function inviteStatusText(s: string) {
  return { pending: '待处理', accepted: '已接受', ignored: '已忽略', expired: '已失效' }[s] || s
}
function inviteStatusType(s: string) {
  return ({ pending: 'warning', accepted: 'success', ignored: 'info', expired: 'info' } as Record<string, any>)[s] || 'info'
}
function formatTime(t: string) {
  return t ? t.replace('T', ' ').slice(0, 16) : ''
}

async function load() {
  if (tab.value === 'invites') {
    invites.value = await serviceApi.myInvites()
  } else if (tab.value === 'mine') {
    list.value = await serviceApi.mine()
  } else if (tab.value === 'applied') {
    list.value = await serviceApi.applied()
  } else {
    list.value = await serviceApi.list({ status: 'approved', category: category.value || undefined, keyword: keyword.value || undefined })
  }
}

async function onAcceptInvite(row: InviteItem) {
  const res = await serviceApi.acceptInvite(row.id)
  ElMessage.success(res.message + '（可在「我申请的」中查看进度）')
  await load()
}

async function onIgnoreInvite(row: InviteItem) {
  await ElMessageBox.confirm('确定忽略这条接单邀请吗？忽略后仍可在"全部需求"中手动申请。', '忽略邀请', { type: 'info' })
  await serviceApi.ignoreInvite(row.id)
  ElMessage.info('已忽略该邀请')
  await load()
}

function goDetailById(id: number) {
  router.push(`/services/${id}`)
}

async function onPublish() {
  if (!form.title || !form.category || !form.service_time || !form.address) {
    ElMessage.warning('请填写完整信息')
    return
  }
  submitting.value = true
  try {
    await serviceApi.create({ ...form, service_time: new Date(form.service_time).toISOString() })
    ElMessage.success('发布成功，等待管理员审核')
    dialogVisible.value = false
    Object.assign(form, { title: '', category: '', service_time: '', address: '', estimated_hours: 1, description: '' })
    if (tab.value === 'mine') load()
  } catch (e: any) {
    // 余额不足 → 引导向好友借时间分
    const detail: string = e?.response?.data?.detail || ''
    if (detail.includes('余额不足')) {
      try {
        await ElMessageBox.confirm(
          `${detail}\n\n解决方式：向好友借时间分\n· 用时间分偿还：到期后归还时间分\n· 其他方式：与好友自行协商（如以劳务抵扣）`,
          '时间分不足，暂时无法发布', { confirmButtonText: '去借时间分', cancelButtonText: '知道了', type: 'warning' },
        )
        borrowVisible.value = true
      } catch { /* 点击了"知道了" */ }
    }
  } finally {
    submitting.value = false
  }
}

function goDetail(row: ServiceRequest) {
  router.push(`/services/${row.id}`)
}

onMounted(load)
</script>

<style scoped>
.toolbar { margin-bottom: 16px; }
.toolbar-row { display: flex; gap: 12px; align-items: center; }
.tabs { margin-left: auto; }
.title { font-weight: 600; margin-right: 8px; }
.hint { color: #909399; font-size: 12px; margin-left: 8px; }
.invite-num { color: #e6a23c; font-weight: 700; }
.invite-tip { margin-bottom: 12px; }
.link { color: var(--el-color-primary); cursor: pointer; }
.link:hover { text-decoration: underline; }
.apply-count { display: inline-flex; align-items: center; justify-content: center; color: #606266; }
.apply-num {
  min-width: 18px; height: 18px; padding: 0 5px; margin-left: -3px;
  border-radius: 9px; background: var(--el-color-primary); color: #fff;
  font-size: 11px; font-weight: 600; line-height: 18px; text-align: center;
  box-shadow: 0 0 0 2px #fff; white-space: nowrap;
}
</style>

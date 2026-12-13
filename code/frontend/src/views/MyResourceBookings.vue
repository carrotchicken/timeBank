<template>
  <div class="my-bookings">
    <!-- 候补队列 -->
    <el-card v-if="activeWaitlist.length" shadow="never" class="waitlist-card">
      <template #header>
        <div class="head">
          <div>
            <span class="title">我的资源候补（{{ activeWaitlist.length }}）</span>
            <span class="sub">有人取消预约后会按排队顺序通知你</span>
          </div>
        </div>
      </template>
      <el-table :data="activeWaitlist" stripe>
        <el-table-column label="资源" min-width="200">
          <template #default="{ row }">
            <div class="res-cell">
              <el-image class="thumb" fit="cover"
                :src="row.resource_image || placeholderImage(resourceEmoji(row.resource_name, row.resource_category), '', '#eef4fb')" />
              <div>
                <div class="res-name">{{ row.resource_name }}</div>
                <div class="res-sub">{{ row.resource_category || '—' }}</div>
              </div>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="候补时段" width="180">
          <template #default="{ row }">{{ row.booking_date }} {{ row.start_time.slice(0, 5) }}</template>
        </el-table-column>
        <el-table-column label="状态" width="110">
          <template #default="{ row }">
            <el-tag :type="row.status === 'notified' ? 'warning' : 'info'" size="small">
              {{ row.status === 'notified' ? '已通知' : '排队中' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="通知时间" width="160">
          <template #default="{ row }">{{ formatTime(row.notified_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="120">
          <template #default="{ row }">
            <el-button size="small" text type="danger" @click="onCancelWaitlist(row)">取消候补</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-card shadow="never">
      <template #header>
        <div class="head">
          <div>
            <span class="title">我的预约记录</span>
            <span class="sub">查看、筛选并归还你预约的社区共享资源</span>
          </div>
          <el-button @click="router.push('/resources')">← 返回资源列表</el-button>
        </div>
      </template>

      <!-- 统计 -->
      <div class="stat-grid">
        <div class="stat"><div class="stat-num">{{ stats.total }}</div><div class="stat-label">全部预约</div></div>
        <div class="stat"><div class="stat-num primary">{{ stats.booked }}</div><div class="stat-label">待归还</div></div>
        <div class="stat"><div class="stat-num green">{{ stats.returned }}</div><div class="stat-label">已归还</div></div>
        <div class="stat"><div class="stat-num red">{{ stats.overdue }}</div><div class="stat-label">已逾期</div></div>
      </div>

      <!-- 筛选 -->
      <div class="filters">
        <el-input v-model="keyword" placeholder="资源名称" clearable style="width: 170px" />
        <el-select v-model="category" placeholder="全部分类" clearable style="width: 130px">
          <el-option v-for="c in RESOURCE_CATEGORIES" :key="c.name" :label="c.name" :value="c.name" />
        </el-select>
        <el-select v-model="status" placeholder="全部状态" clearable style="width: 130px">
          <el-option label="待归还" value="booked" />
          <el-option label="已归还" value="returned" />
          <el-option label="已取消" value="cancelled" />
        </el-select>
        <el-date-picker v-model="dateRange" type="daterange" value-format="YYYY-MM-DD"
          start-placeholder="预约开始日期" end-placeholder="预约结束日期" style="width: 260px" />
        <el-input-number v-model="minCost" :min="0" :max="6000" :precision="0" placeholder="最低分"
          controls-position="right" style="width: 120px" />
        <span class="range-sep">—</span>
        <el-input-number v-model="maxCost" :min="0" :max="6000" :precision="0" placeholder="最高分"
          controls-position="right" style="width: 120px" />
        <el-select v-model="sortBy" style="width: 165px">
          <el-option label="预约时间（新→旧）" value="date_desc" />
          <el-option label="预约时间（旧→新）" value="date_asc" />
          <el-option label="价格（低→高）" value="cost_asc" />
          <el-option label="价格（高→低）" value="cost_desc" />
        </el-select>
        <el-button type="primary" @click="load">查询</el-button>
        <el-button link @click="resetFilters">重置</el-button>
      </div>

      <el-table v-loading="loading" :data="filtered" stripe>
        <el-table-column label="资源" min-width="220">
          <template #default="{ row }">
            <div class="res-cell">
              <el-image class="thumb" fit="cover"
                :src="row.resource_image || placeholderImage(resourceEmoji(row.resource_name, row.resource_category), '', '#eef4fb')" />
              <div>
                <div class="res-name">{{ row.resource_name || '资源' }}</div>
                <div class="res-sub">{{ row.resource_category || '—' }} · {{ row.resource_location || '位置待定' }}</div>
              </div>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="预约日期" width="120">
          <template #default="{ row }">{{ row.booking_date }}</template>
        </el-table-column>
        <el-table-column label="时段" width="130">
          <template #default="{ row }">{{ row.start_time.slice(0, 5) }} - {{ row.end_time.slice(0, 5) }}</template>
        </el-table-column>
        <el-table-column label="价格" width="100">
          <template #default="{ row }"><span class="price">{{ row.cost }} 分</span></template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="statusType(row)" size="small">{{ statusText(row) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="归还信息" min-width="210">
          <template #default="{ row }">
            <div v-if="row.returned_at" class="return-info">
              <span>{{ formatTime(row.returned_at) }}</span>
              <el-image v-if="row.return_photo" class="return-thumb" fit="cover"
                :src="row.return_photo" :preview-src-list="[row.return_photo]" preview-teleported />
              <el-tag v-if="row.return_condition" size="small"
                :type="row.return_condition === 'good' ? 'success' : 'danger'">
                {{ row.return_condition === 'good' ? '管理员：完好' : '管理员：有损坏' }}
              </el-tag>
              <span v-if="row.return_review_note" class="review-note">{{ row.return_review_note }}</span>
            </div>
            <span v-else-if="row.overdue" class="overdue-text">已超过预约时段，请尽快归还</span>
            <span v-else class="hint">—</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="170" fixed="right">
          <template #default="{ row }">
            <el-button v-if="row.status === 'booked'" type="success" size="small" @click="openReturn(row)">
              归还
            </el-button>
            <el-button v-if="row.status === 'booked'" type="danger" text size="small" @click="onCancel(row)">
              取消
            </el-button>
            <el-button v-if="row.return_photo" link type="primary" size="small"
              @click="previewReturn(row.return_photo)">查看照片</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!loading && !filtered.length" description="没有符合条件的预约记录" />
    </el-card>

    <!-- 归还弹框 -->
    <el-dialog v-model="returnVisible" title="归还资源" width="560px" @closed="resetReturn">
      <div v-if="returning" class="return-res">
        <el-image class="return-res-img" fit="cover"
          :src="returning.resource_image || placeholderImage(resourceEmoji(returning.resource_name, returning.resource_category), '', '#eef4fb')" />
        <div>
          <div class="return-res-name">{{ returning.resource_name }}</div>
          <div class="hint">{{ returning.booking_date }} {{ returning.start_time.slice(0, 5) }} - {{ returning.end_time.slice(0, 5) }}</div>
          <div class="hint">归还前请检查物件是否完好，并上传一张归还照片。</div>
        </div>
      </div>
      <el-form label-width="90px">
        <el-form-item label="归还时间" required>
          <el-date-picker v-model="returnForm.returned_at" type="datetime"
            value-format="YYYY-MM-DDTHH:mm:ss" placeholder="选择归还时间" style="width: 100%" />
        </el-form-item>
        <el-form-item label="归还照片" required>
          <el-upload ref="uploadRef" v-model:file-list="photoList" :auto-upload="false" :limit="1"
            accept="image/jpeg,image/png,image/webp" list-type="picture-card"
            :on-change="onPhotoChange" :on-remove="onPhotoRemove" :on-exceed="onPhotoExceed">
            <div class="upload-inner">＋<br /><span>上传照片</span></div>
          </el-upload>
          <div class="hint">支持 jpg/png/webp，单张不超过 5MB；照片用于社区留档，避免损坏纠纷。</div>
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="returnForm.note" type="textarea" :rows="2" maxlength="255"
            placeholder="如：物件完好 / 有轻微磨损，请说明" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="returnVisible = false">取消</el-button>
        <el-button type="success" :loading="submitting" @click="submitReturn">确认归还</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
/** 我的资源预约记录：分类/时间/价格筛选 + 归还时间与照片上传 */
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { UploadFile, UploadFiles, UploadInstance, UploadUserFile } from 'element-plus'
import { resourceApi } from '@/api/modules'
import type { ResourceBooking, ResourceWaitlistItem } from '@/api/types'
import { placeholderImage } from '@/utils/image'
import { RESOURCE_CATEGORIES, resourceEmoji } from '@/utils/resource'
import { useUserStore } from '@/stores/user'

const router = useRouter()
const userStore = useUserStore()
const list = ref<ResourceBooking[]>([])
const waitlist = ref<ResourceWaitlistItem[]>([])
const loading = ref(false)
const keyword = ref('')
const category = ref('')
const status = ref('')
const dateRange = ref<string[]>([])
const minCost = ref<number>()
const maxCost = ref<number>()
const sortBy = ref('date_desc')

const returnVisible = ref(false)
const returning = ref<ResourceBooking | null>(null)
const submitting = ref(false)
const photoFile = ref<File | null>(null)
const photoList = ref<UploadUserFile[]>([])
const uploadRef = ref<UploadInstance>()
const returnForm = reactive({ returned_at: '', note: '' })

const activeWaitlist = computed(() =>
  waitlist.value.filter(w => w.status === 'waiting' || w.status === 'notified'))

const stats = computed(() => ({
  total: list.value.length,
  booked: list.value.filter(b => b.status === 'booked').length,
  returned: list.value.filter(b => b.status === 'returned' || b.status === 'finished').length,
  overdue: list.value.filter(b => b.status === 'booked' && b.overdue).length,
}))

const filtered = computed(() => {
  const kw = keyword.value.trim()
  const [from, to] = (dateRange.value?.length === 2) ? dateRange.value : ['', '']
  const rows = list.value.filter(b => {
    if (kw && !(b.resource_name || '').includes(kw)) return false
    if (category.value && b.resource_category !== category.value) return false
    if (status.value === 'returned') {
      if (b.status !== 'returned' && b.status !== 'finished') return false
    } else if (status.value && b.status !== status.value) return false
    if (from && b.booking_date < from) return false
    if (to && b.booking_date > to) return false
    if (minCost.value != null && b.cost < minCost.value) return false
    if (maxCost.value != null && b.cost > maxCost.value) return false
    return true
  })
  return rows.slice().sort((a, b) => {
    if (sortBy.value === 'cost_asc') return a.cost - b.cost
    if (sortBy.value === 'cost_desc') return b.cost - a.cost
    const ka = `${a.booking_date} ${a.start_time}`
    const kb = `${b.booking_date} ${b.start_time}`
    return sortBy.value === 'date_asc' ? ka.localeCompare(kb) : kb.localeCompare(ka)
  })
})

function statusText(b: ResourceBooking) {
  if (b.status === 'booked' && b.overdue) return '已逾期'
  return ({ booked: '待归还', returned: '已归还', finished: '已归还', cancelled: '已取消' } as Record<string, string>)[b.status] || b.status
}
function statusType(b: ResourceBooking) {
  if (b.status === 'booked' && b.overdue) return 'danger'
  return ({ booked: 'primary', returned: 'success', finished: 'info', cancelled: 'info' } as Record<string, string>)[b.status] || 'info'
}
function formatTime(t?: string | null) {
  return t ? t.replace('T', ' ').slice(0, 16) : '—'
}
function nowLocal() {
  const d = new Date()
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`
}

async function load() {
  loading.value = true
  try {
    const [bookings, waits] = await Promise.all([
      resourceApi.myBookings(),
      resourceApi.myWaitlist(),
    ])
    list.value = bookings
    waitlist.value = waits
  } finally {
    loading.value = false
  }
}

async function onCancelWaitlist(row: ResourceWaitlistItem) {
  await ElMessageBox.confirm(`取消「${row.resource_name}」${row.booking_date} 的候补？`, '取消候补', { type: 'info' })
  await resourceApi.cancelWaitlist(row.id)
  ElMessage.success('已取消候补')
  await load()
}

function resetFilters() {
  keyword.value = ''
  category.value = ''
  status.value = ''
  dateRange.value = []
  minCost.value = undefined
  maxCost.value = undefined
  sortBy.value = 'date_desc'
}

async function onCancel(row: ResourceBooking) {
  await ElMessageBox.confirm('取消后时段将释放，时间分将退回，确定取消该预约？', '取消预约', { type: 'warning' })
  await resourceApi.cancelBooking(row.id)
  ElMessage.success('已取消，时间分已退回')
  await load()
  userStore.refresh()
}

function openReturn(row: ResourceBooking) {
  returning.value = row
  returnForm.returned_at = nowLocal()
  returnForm.note = ''
  photoFile.value = null
  photoList.value = []
  returnVisible.value = true
}

function onPhotoChange(file: UploadFile, files: UploadFiles) {
  photoList.value = files.slice(-1)
  photoFile.value = (file.raw as File) || null
}
function onPhotoRemove() {
  photoFile.value = null
  photoList.value = []
}
function onPhotoExceed() {
  ElMessage.warning('只能上传一张归还照片')
}

function resetReturn() {
  returning.value = null
  photoFile.value = null
  photoList.value = []
  returnForm.returned_at = ''
  returnForm.note = ''
}

async function submitReturn() {
  if (!returning.value) return
  if (!returnForm.returned_at) {
    ElMessage.warning('请选择归还时间')
    return
  }
  if (!photoFile.value) {
    ElMessage.warning('请上传一张归还照片')
    return
  }
  submitting.value = true
  try {
    const fd = new FormData()
    fd.append('file', photoFile.value)
    fd.append('returned_at', returnForm.returned_at)
    if (returnForm.note.trim()) fd.append('note', returnForm.note.trim())
    await resourceApi.returnBooking(returning.value.id, fd)
    ElMessage.success('归还成功，已记录归还时间与照片')
    returnVisible.value = false
    await load()
  } finally {
    submitting.value = false
  }
}

function previewReturn(url: string) {
  const img = new Image()
  img.src = url
  const w = window.open('', '_blank')
  if (w) {
    w.document.write(`<title>归还照片</title><img src="${url}" style="max-width:100%" />`)
    w.document.close()
  }
}

onMounted(load)
</script>

<style scoped>
.my-bookings { display: flex; flex-direction: column; gap: 16px; }
.head { display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; }
.title { font-size: 18px; font-weight: 700; }
.sub { color: #909399; font-size: 13px; margin-left: 10px; }
.stat-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 16px; }
.stat { background: #f7f8fa; border-radius: 10px; padding: 14px; text-align: center; }
.stat-num { font-size: 26px; font-weight: 800; color: #606266; }
.stat-num.primary { color: var(--el-color-primary); }
.stat-num.green { color: #2f9e5b; }
.stat-num.red { color: #e60012; }
.stat-label { color: #909399; font-size: 12.5px; margin-top: 2px; }
.filters { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; margin-bottom: 14px; }
.range-sep { color: #909399; }
.res-cell { display: flex; align-items: center; gap: 10px; }
.thumb { width: 44px; height: 44px; border-radius: 8px; flex: none; background: #eef4fb; }
.res-name { font-weight: 700; }
.res-sub { color: #909399; font-size: 12px; margin-top: 2px; }
.price { color: #e6a23c; font-weight: 600; }
.return-info { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 12px; color: #606266; }
.return-thumb { width: 38px; height: 38px; border-radius: 6px; cursor: pointer; }
.overdue-text { color: #e60012; font-size: 12px; }
.review-note { color: #909399; font-size: 12px; max-width: 160px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.hint { color: #909399; font-size: 12px; }
.return-res { display: flex; gap: 12px; padding: 10px; background: #f7f8fa; border-radius: 8px; margin-bottom: 14px; }
.return-res-img { width: 76px; height: 64px; border-radius: 8px; flex: none; background: #eef4fb; }
.return-res-name { font-weight: 700; margin-bottom: 6px; }
.upload-inner { color: #909399; font-size: 12px; line-height: 1.4; text-align: center; }

@media (max-width: 768px) {
  .stat-grid { grid-template-columns: repeat(2, 1fr); }
  .filters :deep(.el-input), .filters :deep(.el-select), .filters :deep(.el-date-editor) {
    width: 100% !important;
  }
  .filters :deep(.el-input-number) { width: calc(50% - 18px) !important; }
  .sub { display: block; margin: 4px 0 0; }
}
</style>

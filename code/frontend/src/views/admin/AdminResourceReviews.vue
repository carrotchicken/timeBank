<template>
  <div class="review-page">
    <el-row :gutter="16" class="stat-row">
      <el-col :xs="12" :sm="6"><el-card shadow="never" class="stat-card">
        <div class="stat-num warn">{{ stats.pending }}</div><div class="stat-label">待审核</div>
      </el-card></el-col>
      <el-col :xs="12" :sm="6"><el-card shadow="never" class="stat-card">
        <div class="stat-num ok">{{ stats.good }}</div><div class="stat-label">审核完好</div>
      </el-card></el-col>
      <el-col :xs="12" :sm="6"><el-card shadow="never" class="stat-card">
        <div class="stat-num danger">{{ stats.damaged }}</div><div class="stat-label">有损坏</div>
      </el-card></el-col>
      <el-col :xs="12" :sm="6"><el-card shadow="never" class="stat-card">
        <div class="stat-num">{{ list.length }}</div><div class="stat-label">归还记录</div>
      </el-card></el-col>
    </el-row>

    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>资源归还审核</span>
          <span class="hint">居民归还时上传照片，管理员核对后标记“完好 / 有损坏”，结果会通知居民。</span>
        </div>
      </template>
      <div class="toolbar-row">
        <el-input v-model="keyword" placeholder="资源 / 预约人" clearable style="width: 200px" />
        <el-select v-model="reviewFilter" placeholder="全部审核状态" clearable style="width: 150px">
          <el-option label="待审核" value="pending" />
          <el-option label="完好" value="good" />
          <el-option label="有损坏" value="damaged" />
        </el-select>
        <el-button type="primary" @click="load">刷新</el-button>
        <el-button plain @click="checkOverdue">检查逾期并提醒</el-button>
      </div>

      <el-table v-if="filtered.length" v-loading="loading" :data="filtered" stripe>
        <el-table-column label="资源" min-width="190">
          <template #default="{ row }">
            <div class="res-name">{{ row.resource_name }}</div>
            <div class="res-sub">{{ row.resource_category || '—' }}</div>
          </template>
        </el-table-column>
        <el-table-column label="预约人" width="110">
          <template #default="{ row }">{{ row.user_name || row.username }}</template>
        </el-table-column>
        <el-table-column label="预约时段" width="190">
          <template #default="{ row }">
            {{ row.booking_date }} {{ row.start_time.slice(0, 5) }}-{{ row.end_time.slice(0, 5) }}
          </template>
        </el-table-column>
        <el-table-column label="归还时间" width="160">
          <template #default="{ row }">{{ fmt(row.returned_at) }}</template>
        </el-table-column>
        <el-table-column label="归还照片" width="100">
          <template #default="{ row }">
            <el-image v-if="row.return_photo" class="thumb" fit="cover" :src="row.return_photo"
              :preview-src-list="[row.return_photo]" preview-teleported />
            <span v-else class="hint">—</span>
          </template>
        </el-table-column>
        <el-table-column label="归还备注" min-width="150" show-overflow-tooltip>
          <template #default="{ row }">{{ row.return_note || '—' }}</template>
        </el-table-column>
        <el-table-column label="审核结果" width="140">
          <template #default="{ row }">
            <el-tag v-if="row.return_condition === 'good'" type="success" size="small">完好</el-tag>
            <el-tag v-else-if="row.return_condition === 'damaged'" type="danger" size="small">有损坏</el-tag>
            <el-tag v-else type="warning" size="small">待审核</el-tag>
            <div v-if="row.return_review_note" class="res-sub">{{ row.return_review_note }}</div>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="110" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" size="small" @click="openReview(row)">
              {{ row.return_condition ? '重新审核' : '审核' }}
            </el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-else :description="loading ? '加载中…' : '暂无需要审核的归还记录'" />
    </el-card>

    <el-dialog v-model="reviewVisible" title="归还审核" width="600px">
      <div v-if="current" class="review-body">
        <el-descriptions :column="2" border size="small">
          <el-descriptions-item label="资源">{{ current.resource_name }}</el-descriptions-item>
          <el-descriptions-item label="预约人">{{ current.user_name || current.username }}</el-descriptions-item>
          <el-descriptions-item label="预约时段" :span="2">
            {{ current.booking_date }} {{ current.start_time.slice(0, 5) }}-{{ current.end_time.slice(0, 5) }}
          </el-descriptions-item>
          <el-descriptions-item label="归还时间" :span="2">{{ fmt(current.returned_at) }}</el-descriptions-item>
          <el-descriptions-item label="居民备注" :span="2">{{ current.return_note || '—' }}</el-descriptions-item>
        </el-descriptions>
        <div class="photo-wrap">
          <el-image v-if="current.return_photo" class="review-photo" fit="contain"
            :src="current.return_photo" :preview-src-list="[current.return_photo]" preview-teleported />
          <el-empty v-else description="居民未上传照片" :image-size="60" />
        </div>
        <el-form label-width="90px">
          <el-form-item label="审核结果" required>
            <el-radio-group v-model="reviewForm.condition">
              <el-radio value="good">完好</el-radio>
              <el-radio value="damaged">有损坏</el-radio>
            </el-radio-group>
          </el-form-item>
          <el-form-item label="审核备注">
            <el-input v-model="reviewForm.note" type="textarea" :rows="2" maxlength="255"
              placeholder="如：轮椅完好；左脚踏板轻微变形等" />
          </el-form-item>
        </el-form>
      </div>
      <template #footer>
        <el-button @click="reviewVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitReview">保存审核</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
/** 管理端 · 资源归还审核（查看归还照片、标记完好/损坏） */
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { adminApi } from '@/api/modules'
import type { AdminResourceBooking } from '@/api/types'

const list = ref<AdminResourceBooking[]>([])
const loading = ref(false)
const keyword = ref('')
const reviewFilter = ref('')
const reviewVisible = ref(false)
const saving = ref(false)
const current = ref<AdminResourceBooking | null>(null)
const reviewForm = reactive<{ condition: 'good' | 'damaged'; note: string }>({
  condition: 'good', note: '',
})

const stats = computed(() => ({
  pending: list.value.filter(x => !x.return_condition).length,
  good: list.value.filter(x => x.return_condition === 'good').length,
  damaged: list.value.filter(x => x.return_condition === 'damaged').length,
}))

const filtered = computed(() => {
  const kw = keyword.value.trim()
  return list.value.filter(x => {
    if (kw && !(`${x.resource_name || ''}${x.user_name || ''}${x.username || ''}`.includes(kw))) return false
    if (reviewFilter.value === 'pending' && x.return_condition) return false
    if (reviewFilter.value === 'good' && x.return_condition !== 'good') return false
    if (reviewFilter.value === 'damaged' && x.return_condition !== 'damaged') return false
    return true
  })
})

function fmt(t?: string | null) {
  return t ? t.replace('T', ' ').slice(0, 16) : '—'
}

async function load() {
  loading.value = true
  try {
    list.value = await adminApi.resourceBookings({ status: 'returned' })
  } finally {
    loading.value = false
  }
}

function openReview(row: AdminResourceBooking) {
  current.value = row
  reviewForm.condition = row.return_condition === 'damaged' ? 'damaged' : 'good'
  reviewForm.note = row.return_review_note || ''
  reviewVisible.value = true
}

async function submitReview() {
  if (!current.value) return
  saving.value = true
  try {
    await adminApi.reviewResourceBooking(current.value.id, reviewForm.condition, reviewForm.note.trim())
    ElMessage.success('审核结果已保存，并已通知居民')
    reviewVisible.value = false
    await load()
  } finally {
    saving.value = false
  }
}

async function checkOverdue() {
  const res = await adminApi.checkOverdueBookings()
  ElMessage.success(res.reminded ? `本次发出 ${res.reminded} 条逾期提醒` : '当前没有需要提醒的逾期预约')
}

onMounted(load)
</script>

<style scoped>
.review-page { display: flex; flex-direction: column; gap: 16px; }
.stat-row { margin-bottom: 0; }
.stat-card { text-align: center; }
.stat-num { font-size: 26px; font-weight: 700; color: var(--el-color-primary); }
.stat-num.warn { color: #e6a23c; }
.stat-num.ok { color: #2f9e5b; }
.stat-num.danger { color: #e60012; }
.stat-label { color: #909399; font-size: 13px; margin-top: 4px; }
.card-header { display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; }
.hint { color: #909399; font-size: 12px; }
.toolbar-row { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 12px; }
.res-name { font-weight: 700; }
.res-sub { color: #909399; font-size: 12px; margin-top: 2px; }
.thumb { width: 48px; height: 48px; border-radius: 6px; background: #f5f7fa; }
.review-body { display: flex; flex-direction: column; gap: 14px; }
.photo-wrap { text-align: center; background: #f7f8fa; border-radius: 8px; padding: 10px; }
.review-photo { max-width: 100%; max-height: 300px; }
@media (max-width: 768px) {
  .toolbar-row :deep(.el-input), .toolbar-row :deep(.el-select) { width: 100% !important; }
}
</style>

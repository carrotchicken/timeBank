<template>
  <div class="admin-resources">
    <!-- 统计 -->
    <el-row :gutter="16" class="stat-row">
      <el-col :xs="12" :sm="6"><el-card shadow="never" class="stat-card">
        <div class="stat-num">{{ summary.total }}</div><div class="stat-label">资源总数</div>
      </el-card></el-col>
      <el-col :xs="12" :sm="6"><el-card shadow="never" class="stat-card">
        <div class="stat-num ok">{{ summary.online }}</div><div class="stat-label">在架可约</div>
      </el-card></el-col>
      <el-col :xs="12" :sm="6"><el-card shadow="never" class="stat-card">
        <div class="stat-num warn">{{ summary.pending }}</div><div class="stat-label">待审核</div>
      </el-card></el-col>
      <el-col :xs="12" :sm="6"><el-card shadow="never" class="stat-card">
        <div class="stat-num muted">{{ summary.offline }}</div><div class="stat-label">已下架</div>
      </el-card></el-col>
    </el-row>

    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>养老资源管理</span>
          <span class="hint">管理员录入的资源默认审核通过；已有预约记录的资源只能下架，不能删除。</span>
        </div>
      </template>

      <div class="toolbar-row">
        <el-input v-model="keyword" placeholder="搜索资源名称" clearable style="width: 190px"
          @keyup.enter="load" @clear="load" />
        <el-select v-model="category" placeholder="全部分类" clearable style="width: 140px" @change="load">
          <el-option v-for="c in RESOURCE_CATEGORIES" :key="c.name"
            :label="`${c.emoji} ${c.name}`" :value="c.name" />
        </el-select>
        <el-select v-model="status" placeholder="上架状态" clearable style="width: 130px" @change="load">
          <el-option label="已上架" :value="1" />
          <el-option label="已下架" :value="0" />
        </el-select>
        <el-select v-model="auditStatus" placeholder="审核状态" clearable style="width: 130px" @change="load">
          <el-option label="已通过" :value="1" />
          <el-option label="待审核" :value="0" />
          <el-option label="已驳回" :value="2" />
        </el-select>
        <el-button type="primary" @click="load">查询</el-button>
        <el-button v-if="hasFilter" link @click="resetFilters">清除筛选</el-button>
        <el-button type="success" class="add-btn" @click="openCreate">＋ 新增资源</el-button>
      </div>

      <el-table v-loading="loading" :data="data.items" stripe>
        <el-table-column label="资源" min-width="210">
          <template #default="{ row }">
            <div class="res-cell">
              <el-image class="thumb" fit="cover"
                :src="row.image || placeholderImage(resourceEmoji(row.name, row.category), '', RESOURCE_CATEGORY_BG[row.category] || '#eef4fb')" />
              <div class="res-main">
                <div class="res-name">
                  {{ row.name }}
                  <span v-if="row.booking_count" class="book-badge">预约 {{ row.booking_count }}</span>
                </div>
                <div class="res-desc">
                  <span class="res-source">{{ row.publisher_name || '社区录入' }}</span> · {{ row.description || '暂无描述' }}
                </div>
              </div>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="category" label="分类" width="90" />
        <el-table-column label="价格" width="90">
          <template #default="{ row }">
            <span class="price">{{ row.price_per_slot }} 分/档</span>
          </template>
        </el-table-column>
        <el-table-column prop="location" label="存放位置" min-width="135" show-overflow-tooltip />
        <el-table-column label="审核" width="85">
          <template #default="{ row }">
            <el-tag :type="auditType(row.audit_status)" size="small">{{ auditText(row.audit_status) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="上架" width="90">
          <template #default="{ row }">
            <el-switch v-model="row.status" :active-value="1" :inactive-value="0"
              inline-prompt active-text="上架" inactive-text="下架" @change="onToggleStatus(row)" />
          </template>
        </el-table-column>
        <el-table-column label="操作" width="130" fixed="right">
          <template #default="{ row }">
            <el-button size="small" @click="openEdit(row)">编辑</el-button>
            <el-button size="small" type="danger" text style="margin-left: 4px" @click="onDelete(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!loading && !data.items.length" description="没有符合条件的资源" />
    </el-card>

    <!-- 新增 / 编辑 -->
    <el-dialog v-model="dialogVisible" :title="editingId ? '编辑养老资源' : '新增养老资源'" width="620px" top="6vh">
      <el-form label-width="100px">
        <el-form-item label="资源名称" required>
          <el-input v-model="form.name" maxlength="100" placeholder="如：轻便折叠轮椅" />
        </el-form-item>
        <div class="grid2">
          <el-form-item label="资源分类" required>
            <el-select v-model="form.category" style="width: 100%">
              <el-option v-for="c in RESOURCE_CATEGORIES" :key="c.name"
                :label="`${c.emoji} ${c.name}`" :value="c.name" />
            </el-select>
          </el-form-item>
          <el-form-item label="每档价格">
            <el-input-number v-model="form.price_per_slot" :min="10" :max="6000" :step="10"
              :precision="0" style="width: 100%" />
          </el-form-item>
        </div>
        <el-form-item label="存放位置">
          <el-input v-model="form.location" maxlength="255" placeholder="如：社区服务中心·器材间" />
        </el-form-item>
        <el-form-item label="图片 URL">
          <el-input v-model="form.image" maxlength="500"
            placeholder="https://...（留空显示占位图，后续可换在线图片）" />
        </el-form-item>
        <el-form-item v-if="form.image" label="图片预览">
          <el-image :src="form.image" fit="cover"
            style="width: 140px; height: 100px; border-radius: 8px" />
        </el-form-item>
        <el-form-item label="资源描述">
          <el-input v-model="form.description" type="textarea" :rows="3" maxlength="500" show-word-limit />
        </el-form-item>
        <div class="grid2">
          <el-form-item label="审核状态">
            <el-select v-model="form.audit_status" style="width: 100%">
              <el-option label="审核通过" :value="1" />
              <el-option label="待审核" :value="0" />
              <el-option label="已驳回" :value="2" />
            </el-select>
          </el-form-item>
          <el-form-item label="上架状态">
            <el-switch v-model="form.status" :active-value="1" :inactive-value="0"
              active-text="上架" inactive-text="下架" />
          </el-form-item>
        </div>
        <div class="form-tip">价格单位：时间分，1 小时 = 60 分；每个预约时段为 2 小时。</div>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
/** 管理端 · 闲置养老资源管理（增删改查） */
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { adminApi } from '@/api/modules'
import type { AdminResource, AdminResourceList, AdminResourcePayload } from '@/api/types'
import { placeholderImage } from '@/utils/image'
import { RESOURCE_CATEGORIES, RESOURCE_CATEGORY_BG, resourceEmoji } from '@/utils/resource'

const data = ref<AdminResourceList>({
  total: 0,
  summary: { total: 0, online: 0, pending: 0, offline: 0 },
  items: [],
})
const summary = computed(() => data.value.summary)
const keyword = ref('')
const category = ref('')
const status = ref<number | ''>('')
const auditStatus = ref<number | ''>('')
const loading = ref(false)
const saving = ref(false)
const dialogVisible = ref(false)
const editingId = ref<number | null>(null)

const form = reactive<AdminResourcePayload>({
  name: '', category: '康复助行', description: '', location: '', image: '',
  price_per_slot: 60, status: 1, audit_status: 1,
})

function toNum(v: number | '' | null | undefined): number | undefined {
  return v === '' || v == null ? undefined : Number(v)
}

const hasFilter = computed(() =>
  !!(keyword.value.trim() || category.value || toNum(status.value) !== undefined || toNum(auditStatus.value) !== undefined))

function auditText(v: number) {
  return ({ 0: '待审核', 1: '已通过', 2: '已驳回' } as Record<number, string>)[v] || '未知'
}
function auditType(v: number) {
  return ({ 0: 'warning', 1: 'success', 2: 'danger' } as Record<number, 'warning' | 'success' | 'danger'>)[v] || 'info'
}

async function load() {
  loading.value = true
  try {
    data.value = await adminApi.resources({
      keyword: keyword.value.trim() || undefined,
      category: category.value || undefined,
      status: toNum(status.value),
      audit_status: toNum(auditStatus.value),
    })
  } finally {
    loading.value = false
  }
}

function resetFilters() {
  keyword.value = ''
  category.value = ''
  status.value = ''
  auditStatus.value = ''
  load()
}

function openCreate() {
  editingId.value = null
  Object.assign(form, {
    name: '', category: '康复助行', description: '', location: '', image: '',
    price_per_slot: 60, status: 1, audit_status: 1,
  })
  dialogVisible.value = true
}

function openEdit(row: AdminResource) {
  editingId.value = row.id
  Object.assign(form, {
    name: row.name,
    category: row.category,
    description: row.description || '',
    location: row.location || '',
    image: row.image || '',
    price_per_slot: row.price_per_slot,
    status: row.status,
    audit_status: row.audit_status,
  })
  dialogVisible.value = true
}

async function save() {
  if (!form.name.trim()) {
    ElMessage.warning('请输入资源名称')
    return
  }
  if (!form.category) {
    ElMessage.warning('请选择资源分类')
    return
  }
  saving.value = true
  try {
    if (editingId.value) {
      await adminApi.updateResource(editingId.value, { ...form })
      ElMessage.success('资源已更新')
    } else {
      await adminApi.createResource({ ...form })
      ElMessage.success('资源已新增')
    }
    dialogVisible.value = false
    await load()
  } finally {
    saving.value = false
  }
}

async function onToggleStatus(row: AdminResource) {
  const target = row.status
  try {
    await adminApi.updateResource(row.id, {
      name: row.name, category: row.category,
      description: row.description || '', location: row.location || '',
      image: row.image || '', price_per_slot: row.price_per_slot,
      status: target, audit_status: row.audit_status,
    })
    ElMessage.success(target === 1 ? '已上架' : '已下架')
    await load()
  } catch {
    row.status = target === 1 ? 0 : 1   // 失败回滚开关
  }
}

async function onDelete(row: AdminResource) {
  if (row.booking_count > 0) {
    ElMessage.warning(`该资源已有 ${row.booking_count} 条预约记录，不能删除；可在编辑中改为下架。`)
    return
  }
  await ElMessageBox.confirm(`确定删除资源「${row.name}」吗？删除后不可恢复。`, '删除资源',
    { type: 'warning', confirmButtonText: '确定删除', cancelButtonText: '取消' })
  await adminApi.deleteResource(row.id)
  ElMessage.success('资源已删除')
  await load()
}

onMounted(load)
</script>

<style scoped>
.stat-row { margin-bottom: 16px; }
.stat-card { text-align: center; }
.stat-num { font-size: 26px; font-weight: 700; color: var(--el-color-primary); }
.stat-num.ok { color: #2f9e5b; }
.stat-num.warn { color: #e6a23c; }
.stat-num.muted { color: #909399; }
.stat-label { color: #909399; font-size: 13px; margin-top: 4px; }

.card-header { display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; }
.hint { color: #909399; font-size: 12px; }
.toolbar-row { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; margin-bottom: 12px; }
.add-btn { margin-left: auto; }

.res-cell { display: flex; align-items: center; gap: 10px; }
.res-main { min-width: 0; }
.thumb { width: 46px; height: 46px; border-radius: 8px; flex: none; background: #f5f7fa; }
.res-name { font-weight: 700; margin-bottom: 2px; display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.res-desc { color: #909399; font-size: 12px; max-width: 260px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.res-source { color: #606266; }
.book-badge { color: #909399; font-size: 12px; font-weight: 400; }
.price { color: #e6a23c; font-weight: 600; }

.grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 0 12px; }
.form-tip { color: #909399; font-size: 12px; padding-left: 100px; }

@media (max-width: 768px) {
  .toolbar-row :deep(.el-input), .toolbar-row :deep(.el-select) { width: 100% !important; }
  .add-btn { margin-left: 0; width: 100%; }
  .grid2 { grid-template-columns: 1fr; }
  .form-tip { padding-left: 0; }
}
</style>

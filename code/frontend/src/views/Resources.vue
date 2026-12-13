<template>
  <div class="resources">
    <!-- 分类展示 + 资源列表 -->
    <el-card shadow="never" class="list-card">
      <template #header>
        <div class="card-header">
          <div class="header-title">
            <span class="title">闲置养老资源</span>
            <span class="subtitle">邻里共享 · 按需预约 · 用完归还</span>
          </div>
          <div class="header-actions">
            <el-input v-model="keyword" class="search-input" placeholder="搜索资源名称" clearable
              @keyup.enter="load" @clear="load">
              <template #prefix>🔍</template>
            </el-input>
            <el-button plain type="primary" @click="goBookings">📋 我的预约记录</el-button>
            <el-button type="success" @click="shareVisible = true">＋ 共享闲置资源</el-button>
          </div>
        </div>
      </template>

      <!-- 六大分类 -->
      <div class="cat-grid">
        <button v-for="c in categories" :key="c.name" type="button"
          class="cat-item" :class="{ active: category === c.name }"
          :style="{ background: CATEGORY_BG[c.name] || '#f7f8fa' }"
          :aria-pressed="category === c.name"
          @click="pickCategory(c.name)">
          <span class="cat-emoji">{{ c.emoji }}</span>
          <span class="cat-main">
            <span class="cat-name">
              {{ c.name }}<span class="cat-count">{{ c.count }}</span>
            </span>
            <span class="cat-desc">{{ c.description }}</span>
          </span>
        </button>
      </div>
      <div class="cat-hint">
        点击分类可筛选资源，再次点击取消筛选。
        <el-button v-if="category" link type="primary" @click="pickCategory(category)">
          查看全部 {{ totalCount }} 件
        </el-button>
      </div>

      <!-- 当前筛选结果 -->
      <div class="result-head">
        <span class="result-title">{{ category || '全部资源' }}</span>
        <span class="result-count">共 {{ displayResources.length }} 件</span>
        <span v-if="keyword" class="result-keyword">搜索“{{ keyword }}”</span>
        <el-checkbox v-model="favoriteOnly" class="fav-filter">⭐ 只看收藏</el-checkbox>
        <el-button v-if="category || keyword" link type="primary" @click="resetFilter">清除筛选</el-button>
      </div>

      <el-row v-if="displayResources.length" :gutter="16">
        <el-col v-for="r in displayResources" :key="r.id" :xs="24" :sm="12" :md="8" class="res-col">
          <el-card shadow="hover" class="res-card" :class="{ active: current?.id === r.id }" @click="selectResource(r)">
            <button type="button" class="fav-btn" :class="{ active: r.is_favorite }"
              :title="r.is_favorite ? '取消收藏' : '收藏，常用资源会置顶'"
              @click.stop="toggleFavorite(r)">{{ r.is_favorite ? '★' : '☆' }}</button>
            <el-image class="res-img" fit="cover"
              :src="r.image || placeholderImage(resourceEmoji(r.name, r.category), '', CATEGORY_BG[r.category] || '#eef4fb')" />
            <div class="res-name">{{ r.name }}</div>
            <div class="res-meta">
              <el-tag size="small" effect="plain">{{ r.category }}</el-tag>
              <span class="price">{{ r.price_per_slot }} 分/档</span>
            </div>
            <div class="res-desc">{{ r.description || '暂无描述' }}</div>
            <div class="res-loc">📍 {{ r.location || '待定' }}</div>
          </el-card>
        </el-col>
      </el-row>
      <el-empty v-else :description="favoriteOnly ? '还没有收藏的资源，点击卡片右上角 ☆ 收藏' : (keyword ? `没有找到与“${keyword}”相关的资源` : '该分类暂无资源，换个分类看看吧')" />
    </el-card>

    <!-- 预约弹框 -->
    <el-dialog v-model="bookVisible" :title="current ? `预约「${current.name}」` : '预约资源'"
      width="720px" top="6vh" destroy-on-close @closed="onBookDialogClosed">
      <div v-if="current" class="book-dialog">
        <div class="book-res">
          <el-image class="book-img" fit="cover"
            :src="current.image || placeholderImage(resourceEmoji(current.name, current.category), '', CATEGORY_BG[current.category] || '#eef4fb')" />
          <div class="book-info">
            <div class="book-name">
              {{ current.name }}
              <el-tag size="small" effect="plain">{{ current.category }}</el-tag>
            </div>
            <div class="book-meta">📍 {{ current.location || '待定' }} · {{ current.price_per_slot }} 分/档（2 小时）</div>
            <div class="book-desc">{{ current.description || '暂无描述' }}</div>
          </div>
        </div>
        <ResourceCalendar :price-per-slot="Number(current.price_per_slot)" :slots="slots"
          :selected-date="selectedDate" allow-waitlist
          @date-change="onDateChange" @slot-change="selectedSlot = $event"
          @waitlist="onWaitlist" />
        <div class="book-footer">
          <el-button @click="bookVisible = false">取消</el-button>
          <el-button type="primary" size="large" :disabled="!selectedSlot" :loading="booking" @click="onBook">
            确认预约（{{ current.price_per_slot }} 时间分）
          </el-button>
        </div>
      </div>
    </el-dialog>

    <!-- 共享资源对话框 -->
    <el-dialog v-model="shareVisible" title="共享闲置资源" width="520px">
      <el-form :model="shareForm" label-width="100px">
        <el-form-item label="资源名称" required>
          <el-input v-model="shareForm.name" placeholder="如：闲置轮椅" />
        </el-form-item>
        <el-form-item label="资源分类" required>
          <el-select v-model="shareForm.category" style="width: 100%">
            <el-option v-for="c in categories" :key="c.name" :label="`${c.emoji} ${c.name}`" :value="c.name" />
          </el-select>
        </el-form-item>
        <el-form-item label="每档价格">
          <el-input-number v-model="shareForm.price_per_slot" :min="10" :max="6000" :step="10" :precision="0" />
          <span class="hint">分/时段（1 小时 = 60 分）</span>
        </el-form-item>
        <el-form-item label="存放位置">
          <el-input v-model="shareForm.location" placeholder="如：社区服务中心器材间" />
        </el-form-item>
        <el-form-item label="图片 URL">
          <el-input v-model="shareForm.image" maxlength="500"
            placeholder="https://...（选填；留空显示占位图）" />
        </el-form-item>
        <el-form-item label="资源描述">
          <el-input v-model="shareForm.description" type="textarea" :rows="3" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="shareVisible = false">取消</el-button>
        <el-button type="primary" @click="onShare">提交（待管理员审核）</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { resourceApi } from '@/api/modules'
import type { Resource, ResourceCategory, Slot } from '@/api/types'
import { placeholderImage } from '@/utils/image'
import { RESOURCE_CATEGORY_BG as CATEGORY_BG, resourceEmoji } from '@/utils/resource'
import ResourceCalendar from '@/components/ResourceCalendar.vue'
import { useUserStore } from '@/stores/user'

const router = useRouter()
const userStore = useUserStore()
const categories = ref<ResourceCategory[]>([])
const totalCount = ref(0)
const resources = ref<Resource[]>([])
const current = ref<Resource | null>(null)
const slots = ref<Slot[]>([])
const selectedDate = ref(today())
const selectedSlot = ref('')
const booking = ref(false)
const shareVisible = ref(false)
const bookVisible = ref(false)
const category = ref('')
const keyword = ref('')
const favoriteOnly = ref(false)

const displayResources = computed(() => {
  const rows = favoriteOnly.value ? resources.value.filter(r => r.is_favorite) : resources.value
  return rows.slice().sort((a, b) => Number(b.is_favorite) - Number(a.is_favorite))
})

const shareForm = reactive({
  name: '', category: '康复助行', price_per_slot: 60, location: '', image: '', description: '',
})

function today() {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

async function loadCategories() {
  const data = await resourceApi.categories()
  categories.value = data.categories
  totalCount.value = data.total
}

async function load() {
  resources.value = await resourceApi.list({
    category: category.value || undefined,
    keyword: keyword.value.trim() || undefined,
  })
}

function goBookings() {
  router.push('/resources/bookings')
}

function pickCategory(name: string) {
  category.value = category.value === name ? '' : name
  load()
}

function resetFilter() {
  category.value = ''
  keyword.value = ''
  favoriteOnly.value = false
  load()
}

async function toggleFavorite(r: Resource) {
  if (r.is_favorite) {
    await resourceApi.removeFavorite(r.id)
    r.is_favorite = false
    ElMessage.success('已取消收藏')
  } else {
    await resourceApi.addFavorite(r.id)
    r.is_favorite = true
    ElMessage.success('已收藏，常用资源会排在前面')
  }
}

async function onWaitlist(start: string) {
  if (!current.value) return
  await resourceApi.joinWaitlist(current.value.id, {
    date: selectedDate.value,
    start_time: start + ':00',
  })
  ElMessage.success('已加入候补，有人取消时会通知你')
}

async function selectResource(r: Resource) {
  current.value = r
  selectedDate.value = today()
  selectedSlot.value = ''
  slots.value = []
  bookVisible.value = true
  await loadSlots()
}

function onBookDialogClosed() {
  current.value = null
  slots.value = []
  selectedSlot.value = ''
}

async function loadSlots() {
  if (!current.value) return
  const data = await resourceApi.slots(current.value.id, selectedDate.value)
  slots.value = data.slots
}

async function onDateChange(d: string) {
  selectedDate.value = d
  await loadSlots()
}

async function onBook() {
  if (!current.value || !selectedSlot.value) return
  booking.value = true
  try {
    await resourceApi.book(current.value.id, { date: selectedDate.value, start_time: selectedSlot.value + ':00' })
    ElMessage.success('预约成功，已扣除时间分；可在「我的预约记录」中查看或归还')
    bookVisible.value = false
    selectedSlot.value = ''
    userStore.refresh()
  } finally {
    booking.value = false
  }
}

async function onShare() {
  if (!shareForm.name) {
    ElMessage.warning('请输入资源名称')
    return
  }
  await resourceApi.share({ ...shareForm })
  ElMessage.success('共享成功，等待管理员审核')
  shareVisible.value = false
}

onMounted(async () => {
  await loadCategories()
  await load()
})
</script>

<style scoped>
.resources { display: flex; flex-direction: column; gap: 16px; }
.card-header { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; }
.header-title { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.title { font-size: 17px; font-weight: 700; }
.subtitle { color: #909399; font-size: 13px; }
.header-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.search-input { width: 200px; }

/* 分类卡片 */
.cat-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}
@media (max-width: 1100px) {
  .cat-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
.cat-item {
  display: flex; align-items: flex-start; gap: 10px;
  padding: 14px 14px 12px;
  border: 2px solid transparent; border-radius: 12px;
  cursor: pointer; text-align: left; font-family: inherit;
  transition: transform .15s, border-color .15s, box-shadow .15s;
}
.cat-item:hover { transform: translateY(-2px); box-shadow: 0 4px 14px rgba(0, 0, 0, .08); }
.cat-item.active {
  border-color: var(--el-color-primary);
  box-shadow: 0 0 0 3px var(--el-color-primary-light-8);
}
.cat-emoji { font-size: 30px; line-height: 1.2; }
.cat-main { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
.cat-name { font-size: 16px; font-weight: 700; color: #303133; display: flex; align-items: center; gap: 6px; }
.cat-count {
  min-width: 22px; height: 20px; padding: 0 6px; border-radius: 10px;
  background: #fff; color: #606266; font-size: 12px; font-weight: 600;
  display: inline-flex; align-items: center; justify-content: center;
}
.cat-desc { font-size: 12.5px; color: #606266; line-height: 1.5; }
.cat-hint { margin-top: 10px; color: #909399; font-size: 12.5px; display: flex; align-items: center; gap: 4px; flex-wrap: wrap; }

.result-head { display: flex; align-items: center; gap: 10px; margin: 18px 0 12px; flex-wrap: wrap; }
.result-title { font-size: 16px; font-weight: 700; }
.result-count { color: #909399; font-size: 13px; }
.result-keyword { color: var(--el-color-primary); font-size: 13px; }
.fav-filter { margin-left: auto; }
.fav-filter :deep(.el-checkbox__label) { font-size: 13px; color: #606266; }

.res-col { margin-bottom: 16px; }
.res-card { position: relative; cursor: pointer; transition: all .2s; }
.fav-btn {
  position: absolute; top: 18px; right: 18px; z-index: 2;
  width: 32px; height: 32px; border: none; border-radius: 50%;
  background: rgba(255, 255, 255, .92); color: #909399;
  font-size: 19px; line-height: 1; cursor: pointer;
  display: flex; align-items: center; justify-content: center;
  box-shadow: 0 2px 8px rgba(0, 0, 0, .12);
}
.fav-btn:hover { transform: scale(1.08); }
.fav-btn.active { color: #e6a23c; }
.res-card.active { border-color: var(--el-color-primary); box-shadow: 0 0 0 2px var(--el-color-primary-light-7); }
.res-img { width: 100%; height: 130px; border-radius: 8px; margin-bottom: 8px; display: block; }
.res-name { font-size: 17px; font-weight: 700; margin-bottom: 8px; }
.res-meta { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
.price { color: #e6a23c; font-weight: 600; }
.res-desc {
  color: #606266; font-size: 13px; margin-bottom: 6px; min-height: 38px;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
}
.res-loc { color: #909399; font-size: 12px; }
.hint { color: #909399; font-size: 12px; margin-left: 8px; }
.book-dialog { display: flex; flex-direction: column; gap: 4px; }
.book-res {
  display: flex; gap: 14px; padding: 12px; margin-bottom: 8px;
  background: #f7f8fa; border-radius: 10px;
}
.book-img { width: 96px; height: 80px; border-radius: 8px; flex: none; background: #eef4fb; }
.book-info { min-width: 0; }
.book-name { font-size: 18px; font-weight: 700; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.book-meta { color: #606266; font-size: 13px; margin: 6px 0; }
.book-desc { color: #909399; font-size: 12.5px; line-height: 1.6; }
.book-footer { margin-top: 16px; display: flex; justify-content: flex-end; gap: 8px; }

@media (max-width: 768px) {
  .header-actions { width: 100%; }
  .search-input { flex: 1; width: auto; }
  .cat-grid { grid-template-columns: repeat(2, 1fr); gap: 10px; }
  .cat-item { padding: 12px 10px; }
  .cat-emoji { font-size: 26px; }
  .cat-name { font-size: 15px; }
  .cat-desc { font-size: 12px; }
  .book-footer :deep(.el-button) { width: 100%; }
}
</style>

<template>
  <div>
    <!-- 统计 -->
    <el-row :gutter="16" class="stat-row">
      <el-col :xs="12" :sm="4"><el-card shadow="never" class="stat-card">
        <div class="stat-num">{{ stats.total_orders }}</div><div class="stat-label">总订单</div>
      </el-card></el-col>
      <el-col :xs="12" :sm="4"><el-card shadow="never" class="stat-card">
        <div class="stat-num warn">{{ stats.pending_pickup }}</div><div class="stat-label">待自提</div>
      </el-card></el-col>
      <el-col :xs="12" :sm="4"><el-card shadow="never" class="stat-card">
        <div class="stat-num warn">{{ stats.pending_delivery + stats.delivering }}</div><div class="stat-label">待配送/配送中</div>
      </el-card></el-col>
      <el-col :xs="12" :sm="4"><el-card shadow="never" class="stat-card">
        <div class="stat-num">{{ stats.today_orders }}</div><div class="stat-label">今日订单</div>
      </el-card></el-col>
      <el-col :xs="12" :sm="4"><el-card shadow="never" class="stat-card">
        <div class="stat-num">{{ stats.gmv }}</div><div class="stat-label">累计商品分</div>
      </el-card></el-col>
      <el-col :xs="12" :sm="4"><el-card shadow="never" class="stat-card">
        <div class="stat-num">{{ stats.mall_balance }}</div><div class="stat-label">商城托管余额</div>
      </el-card></el-col>
    </el-row>

    <el-card shadow="never">
      <el-tabs v-model="tab" @tab-change="onTabChange">
        <!-- 商品管理 -->
        <el-tab-pane label="商品管理" name="items">
          <div class="toolbar-row">
            <el-input v-model="itemKeyword" placeholder="搜索商品名称" clearable style="width: 200px"
              @keyup.enter="loadItems" @clear="loadItems" />
            <el-button type="primary" @click="loadItems">查询</el-button>
            <el-button type="success" @click="openItem()">＋ 新增商品</el-button>
          </div>
          <el-table :data="items" stripe>
            <el-table-column label="商品" min-width="180">
              <template #default="{ row }">
                <span class="emoji">{{ row.emoji || '🛍️' }}</span>{{ row.name }}
                <span class="hint">{{ row.unit }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="category_name" label="分类" width="110" />
            <el-table-column label="价格" width="100">
              <template #default="{ row }">{{ row.price }} 分</template>
            </el-table-column>
            <el-table-column prop="stock" label="库存" width="80" />
            <el-table-column prop="sales" label="销量" width="80" />
            <el-table-column label="状态" width="90">
              <template #default="{ row }">
                <el-tag :type="row.status === 1 ? 'success' : 'info'">{{ row.status === 1 ? '上架' : '下架' }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="100">
              <template #default="{ row }">
                <el-button size="small" @click="openItem(row)">编辑</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>

        <!-- 分类管理 -->
        <el-tab-pane label="分类管理" name="categories">
          <div class="toolbar-row">
            <el-button type="success" @click="openCategory()">＋ 新增分类</el-button>
          </div>
          <el-table :data="categories" stripe>
            <el-table-column prop="name" label="分类名称" min-width="160" />
            <el-table-column prop="sort" label="排序" width="90" />
            <el-table-column label="状态" width="100">
              <template #default="{ row }">
                <el-tag :type="row.status === 1 ? 'success' : 'info'">{{ row.status === 1 ? '启用' : '停用' }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="100">
              <template #default="{ row }">
                <el-button size="small" @click="openCategory(row)">编辑</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>

        <!-- 自提点管理 -->
        <el-tab-pane label="自提点管理" name="pickups">
          <div class="toolbar-row">
            <el-button type="success" @click="openPickup()">＋ 新增自提点</el-button>
            <span class="hint">自提点坐标用于天地图展示与“离我最近”排序；可点击地图选点。</span>
          </div>
          <el-table :data="pickups" stripe>
            <el-table-column prop="name" label="名称" min-width="160" />
            <el-table-column prop="address" label="地址" min-width="200" />
            <el-table-column label="坐标" width="180">
              <template #default="{ row }">
                {{ row.lng != null ? `${row.lng}, ${row.lat}` : '未设置' }}
              </template>
            </el-table-column>
            <el-table-column prop="open_hours" label="开放时间" width="130" />
            <el-table-column prop="phone" label="电话" width="130" />
            <el-table-column label="来源" width="100">
              <template #default="{ row }">
                <el-tag v-if="row.creator_id" type="warning" size="small">居民添加</el-tag>
                <span v-else class="hint">管理员</span>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="100">
              <template #default="{ row }">
                <el-button size="small" @click="openPickup(row)">编辑</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>

        <!-- 订单管理 -->
        <el-tab-pane label="订单管理" name="orders">
          <div class="toolbar-row">
            <el-input v-model="orderKeyword" placeholder="订单号 / 用户姓名" clearable style="width: 200px"
              @keyup.enter="loadOrders" @clear="loadOrders" />
            <el-select v-model="orderStatus" placeholder="全部状态" clearable style="width: 140px" @change="loadOrders">
              <el-option label="待自提" value="pending_pickup" />
              <el-option label="待配送" value="pending_delivery" />
              <el-option label="配送中" value="delivering" />
              <el-option label="已完成" value="completed" />
              <el-option label="已取消" value="cancelled" />
            </el-select>
            <el-button type="primary" @click="loadOrders">查询</el-button>
            <span class="verify-box">
              <el-input v-model="verifyCode" placeholder="输入 6 位提货码" style="width: 160px" maxlength="6" />
              <el-button type="success" @click="onVerify">核销提货</el-button>
            </span>
          </div>
          <el-table :data="orders" stripe>
            <el-table-column prop="order_no" label="订单号" width="190" />
            <el-table-column prop="user_name" label="用户" width="100" />
            <el-table-column label="履约方式" width="110">
              <template #default="{ row }">
                <el-tag :type="row.fulfillment === 'pickup' ? 'primary' : 'warning'">
                  {{ row.fulfillment === 'pickup' ? '自提' : '送货上门' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="金额" width="100">
              <template #default="{ row }">{{ row.total_amount }} 分</template>
            </el-table-column>
            <el-table-column label="状态" width="100">
              <template #default="{ row }">
                <el-tag :type="orderStatusType(row.status)">{{ orderStatusText(row.status) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="courier_name" label="配送志愿者" width="110" />
            <el-table-column label="下单时间" width="160">
              <template #default="{ row }">{{ fmt(row.created_at) }}</template>
            </el-table-column>
            <el-table-column label="操作" width="150" fixed="right">
              <template #default="{ row }">
                <el-button size="small" @click="openOrder(row)">详情</el-button>
                <el-button v-if="['pending_pickup', 'pending_delivery'].includes(row.status)"
                  type="danger" size="small" @click="onCancelOrder(row)">取消</el-button>
              </template>
            </el-table-column>
          </el-table>
          <el-pagination v-model:current-page="orderPage" :page-size="20" :total="orderTotal"
            layout="prev, pager, next" class="pager" @current-change="loadOrders" />
        </el-tab-pane>
      </el-tabs>
    </el-card>

    <!-- 商品编辑 -->
    <el-dialog v-model="itemVisible" :title="itemForm.id ? '编辑商品' : '新增商品'" width="580px">
      <el-form label-width="90px">
        <el-form-item label="商品名称" required>
          <el-input v-model="itemForm.name" maxlength="100" />
        </el-form-item>
        <div class="grid2">
          <el-form-item label="分类">
            <el-select v-model="itemForm.category_id" clearable style="width: 100%">
              <el-option v-for="c in categories" :key="c.id" :label="c.name" :value="c.id" />
            </el-select>
          </el-form-item>
          <el-form-item label="图标">
            <el-input v-model="itemForm.emoji" maxlength="4" placeholder="如 🍎" />
          </el-form-item>
          <el-form-item label="价格（分）">
            <el-input-number v-model="itemForm.price" :min="1" :max="60000" :precision="0" style="width: 100%" />
          </el-form-item>
          <el-form-item label="库存">
            <el-input-number v-model="itemForm.stock" :min="0" :max="99999" :precision="0" style="width: 100%" />
          </el-form-item>
          <el-form-item label="规格">
            <el-input v-model="itemForm.unit" maxlength="30" placeholder="如 500g/份" />
          </el-form-item>
          <el-form-item label="排序">
            <el-input-number v-model="itemForm.sort" :min="0" :max="999" :precision="0" style="width: 100%" />
          </el-form-item>
        </div>
        <el-form-item label="图片 URL">
          <el-input v-model="itemForm.image" maxlength="500"
            placeholder="https://...（留空则显示占位图；后续可换成在线图片）" />
        </el-form-item>
        <el-form-item v-if="itemForm.image" label="图片预览">
          <el-image :src="itemForm.image" fit="cover" style="width: 120px; height: 90px; border-radius: 8px" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="itemForm.description" maxlength="200" />
        </el-form-item>
        <el-form-item label="规格参数">
          <el-input v-model="itemForm.attributes" type="textarea" :rows="4" maxlength="2000"
            placeholder="每行一个参数，如：&#10;产地：本地&#10;保质期：2-3天&#10;储存方式：冷藏保存" />
        </el-form-item>
        <el-form-item label="状态">
          <el-switch v-model="itemForm.status" :active-value="1" :inactive-value="0"
            active-text="上架" inactive-text="下架" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="itemVisible = false">取消</el-button>
        <el-button type="primary" @click="saveItem">保存</el-button>
      </template>
    </el-dialog>

    <!-- 分类编辑 -->
    <el-dialog v-model="categoryVisible" :title="categoryForm.id ? '编辑分类' : '新增分类'" width="420px">
      <el-form label-width="80px">
        <el-form-item label="名称" required><el-input v-model="categoryForm.name" maxlength="50" /></el-form-item>
        <el-form-item label="排序"><el-input-number v-model="categoryForm.sort" :min="0" :max="999" /></el-form-item>
        <el-form-item label="状态">
          <el-switch v-model="categoryForm.status" :active-value="1" :inactive-value="0"
            active-text="启用" inactive-text="停用" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="categoryVisible = false">取消</el-button>
        <el-button type="primary" @click="saveCategory">保存</el-button>
      </template>
    </el-dialog>

    <!-- 自提点编辑（含地图选点） -->
    <el-dialog v-model="pickupVisible" :title="pickupForm.id ? '编辑自提点' : '新增自提点'" width="680px" top="6vh">
      <el-form label-width="90px">
        <el-form-item label="名称" required><el-input v-model="pickupForm.name" maxlength="100" /></el-form-item>
        <el-form-item label="地址" required>
          <el-input v-model="pickupForm.address" maxlength="255" />
          <el-button type="primary" plain size="small" class="geo-btn" :loading="geocoding" @click="onGeocode">
            根据地址定位
          </el-button>
        </el-form-item>
        <div class="grid2">
          <el-form-item label="经度"><el-input-number v-model="pickupForm.lng" :precision="6" :step="0.0001" style="width: 100%" /></el-form-item>
          <el-form-item label="纬度"><el-input-number v-model="pickupForm.lat" :precision="6" :step="0.0001" style="width: 100%" /></el-form-item>
          <el-form-item label="开放时间"><el-input v-model="pickupForm.open_hours" maxlength="100" placeholder="如 08:00-18:00" /></el-form-item>
          <el-form-item label="电话"><el-input v-model="pickupForm.phone" maxlength="20" /></el-form-item>
        </div>
        <el-form-item label="地图选点">
          <MapPicker :lng="pickupForm.lng" :lat="pickupForm.lat" height="240px"
            @change="(lng: number, lat: number) => { pickupForm.lng = lng; pickupForm.lat = lat }" />
        </el-form-item>
        <el-form-item label="状态">
          <el-switch v-model="pickupForm.status" :active-value="1" :inactive-value="0"
            active-text="启用" inactive-text="停用" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="pickupVisible = false">取消</el-button>
        <el-button type="primary" @click="savePickup">保存</el-button>
      </template>
    </el-dialog>

    <!-- 订单详情 -->
    <el-dialog v-model="orderVisible" title="订单详情" width="620px">
      <div v-if="currentOrder" class="order-detail">
        <el-descriptions :column="2" border size="small">
          <el-descriptions-item label="订单号" :span="2">{{ currentOrder.order_no }}</el-descriptions-item>
          <el-descriptions-item label="用户">{{ currentOrder.user_name }}（{{ currentOrder.user_phone || '—' }}）</el-descriptions-item>
          <el-descriptions-item label="状态">{{ orderStatusText(currentOrder.status) }}</el-descriptions-item>
          <el-descriptions-item label="履约方式">
            {{ currentOrder.fulfillment === 'pickup' ? '自提' : '送货上门' }}
          </el-descriptions-item>
          <el-descriptions-item label="金额">{{ currentOrder.total_amount }} 分</el-descriptions-item>
          <el-descriptions-item v-if="currentOrder.fulfillment === 'pickup'" label="自提点" :span="2">
            {{ currentOrder.pickup_point_name }}（{{ currentOrder.pickup_point_address }}）
          </el-descriptions-item>
          <el-descriptions-item v-else label="送货地址" :span="2">{{ currentOrder.delivery_address }}</el-descriptions-item>
          <el-descriptions-item label="提货码">{{ currentOrder.pickup_code || '—' }}</el-descriptions-item>
          <el-descriptions-item label="配送志愿者">{{ currentOrder.courier_name || '—' }}</el-descriptions-item>
          <el-descriptions-item label="备注" :span="2">{{ currentOrder.remark || '—' }}</el-descriptions-item>
        </el-descriptions>
        <el-table :data="currentOrder.items" size="small" border class="mt">
          <el-table-column prop="item_name" label="商品" />
          <el-table-column prop="price" label="单价" width="90" />
          <el-table-column prop="quantity" label="数量" width="80" />
          <el-table-column prop="subtotal" label="小计" width="90" />
        </el-table>
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
/** 管理端 · 时间分商城管理（商品/分类/自提点/订单核销） */
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { adminApi, mallApi } from '@/api/modules'
import type { MallCategory, MallItem, MallOrder, MallStats, PickupPoint } from '@/api/types'
import MapPicker from '@/components/mall/MapPicker.vue'

const stats = ref<MallStats>({
  total_orders: 0, pending_pickup: 0, pending_delivery: 0, delivering: 0,
  completed: 0, cancelled: 0, today_orders: 0, gmv: 0, mall_balance: 0,
  item_count: 0, pickup_count: 0,
})
const tab = ref('items')

const categories = ref<MallCategory[]>([])
const items = ref<MallItem[]>([])
const pickups = ref<PickupPoint[]>([])
const orders = ref<MallOrder[]>([])
const itemKeyword = ref('')
const orderKeyword = ref('')
const orderStatus = ref('')
const orderPage = ref(1)
const orderTotal = ref(0)
const verifyCode = ref('')

const itemVisible = ref(false)
const categoryVisible = ref(false)
const pickupVisible = ref(false)
const orderVisible = ref(false)
const geocoding = ref(false)
const currentOrder = ref<MallOrder | null>(null)

const itemForm = reactive({
  id: 0, name: '', price: 100, stock: 10, category_id: undefined as number | undefined,
  unit: '', emoji: '🛍️', image: '', attributes: '', description: '', status: 1, sort: 0,
})
const categoryForm = reactive({ id: 0, name: '', sort: 0, status: 1 })
const pickupForm = reactive({
  id: 0, name: '', address: '', lng: null as number | null, lat: null as number | null,
  open_hours: '08:00-18:00', phone: '', status: 1,
})

function fmt(t?: string | null) {
  return t ? t.replace('T', ' ').slice(0, 16) : ''
}
function orderStatusText(s: string) {
  return {
    pending_pickup: '待自提', pending_delivery: '待配送', delivering: '配送中',
    completed: '已完成', cancelled: '已取消',
  }[s] || s
}
function orderStatusType(s: string) {
  return ({
    pending_pickup: 'warning', pending_delivery: 'warning', delivering: 'primary',
    completed: 'success', cancelled: 'info',
  } as Record<string, any>)[s] || 'info'
}

async function loadStats() { stats.value = await adminApi.mallStats() }
async function loadCategories() { categories.value = await adminApi.mallCategories() }
async function loadItems() {
  items.value = await adminApi.mallItems({ keyword: itemKeyword.value || undefined })
}
async function loadPickups() { pickups.value = await adminApi.mallPickupPoints() }
async function loadOrders() {
  const data = await adminApi.mallOrders({
    keyword: orderKeyword.value || undefined,
    status: orderStatus.value || undefined,
    page: orderPage.value, size: 20,
  })
  orders.value = data.items
  orderTotal.value = data.total
}

function onTabChange() {
  if (tab.value === 'items') loadItems()
  else if (tab.value === 'categories') loadCategories()
  else if (tab.value === 'pickups') loadPickups()
  else loadOrders()
}

// ---- 商品 ----
function openItem(row?: MallItem) {
  Object.assign(itemForm, row ? {
    id: row.id, name: row.name, price: row.price, stock: row.stock,
    category_id: row.category_id || undefined, unit: row.unit || '',
    emoji: row.emoji || '🛍️', image: row.image || '',
    attributes: row.attributes || '', description: row.description || '',
    status: row.status, sort: row.sort,
  } : {
    id: 0, name: '', price: 100, stock: 10, category_id: undefined,
    unit: '', emoji: '🛍️', image: '', attributes: '', description: '', status: 1, sort: 0,
  })
  itemVisible.value = true
}
async function saveItem() {
  if (!itemForm.name.trim()) { ElMessage.warning('请填写商品名称'); return }
  const payload = {
    name: itemForm.name, price: itemForm.price, stock: itemForm.stock,
    category_id: itemForm.category_id || null, unit: itemForm.unit || undefined,
    emoji: itemForm.emoji || undefined, image: itemForm.image || undefined,
    attributes: itemForm.attributes || undefined,
    description: itemForm.description || undefined,
    status: itemForm.status, sort: itemForm.sort,
  }
  if (itemForm.id) await adminApi.updateMallItem(itemForm.id, payload)
  else await adminApi.createMallItem(payload)
  ElMessage.success('已保存')
  itemVisible.value = false
  loadItems(); loadStats()
}

// ---- 分类 ----
function openCategory(row?: MallCategory) {
  Object.assign(categoryForm, row ? {
    id: row.id, name: row.name, sort: row.sort, status: row.status,
  } : { id: 0, name: '', sort: 0, status: 1 })
  categoryVisible.value = true
}
async function saveCategory() {
  if (!categoryForm.name.trim()) { ElMessage.warning('请填写分类名称'); return }
  const payload = { name: categoryForm.name, sort: categoryForm.sort, status: categoryForm.status }
  if (categoryForm.id) await adminApi.updateMallCategory(categoryForm.id, payload)
  else await adminApi.createMallCategory(payload)
  ElMessage.success('已保存')
  categoryVisible.value = false
  loadCategories()
}

// ---- 自提点 ----
function openPickup(row?: PickupPoint) {
  Object.assign(pickupForm, row ? {
    id: row.id, name: row.name, address: row.address,
    lng: row.lng ?? null, lat: row.lat ?? null,
    open_hours: row.open_hours || '', phone: row.phone || '', status: row.status,
  } : {
    id: 0, name: '', address: '', lng: null, lat: null,
    open_hours: '08:00-18:00', phone: '', status: 1,
  })
  pickupVisible.value = true
}
async function onGeocode() {
  if (!pickupForm.address.trim()) { ElMessage.warning('请先填写地址'); return }
  geocoding.value = true
  try {
    const res = await mallApi.geocode(pickupForm.address)
    if (res.lng == null || res.lat == null) {
      ElMessage.warning('未找到该地址，请在地图上手动选点')
    } else {
      pickupForm.lng = res.lng
      pickupForm.lat = res.lat
      ElMessage.success('已根据地址定位')
    }
  } finally {
    geocoding.value = false
  }
}
async function savePickup() {
  if (!pickupForm.name.trim() || !pickupForm.address.trim()) {
    ElMessage.warning('请填写名称和地址')
    return
  }
  const payload = {
    name: pickupForm.name, address: pickupForm.address,
    lng: pickupForm.lng, lat: pickupForm.lat,
    open_hours: pickupForm.open_hours || undefined, phone: pickupForm.phone || undefined,
    status: pickupForm.status,
  }
  if (pickupForm.id) await adminApi.updateMallPickupPoint(pickupForm.id, payload)
  else await adminApi.createMallPickupPoint(payload)
  ElMessage.success('已保存')
  pickupVisible.value = false
  loadPickups(); loadStats()
}

// ---- 订单 ----
function openOrder(row: MallOrder) {
  currentOrder.value = row
  orderVisible.value = true
}
async function onVerify() {
  if (!verifyCode.value.trim()) { ElMessage.warning('请输入提货码'); return }
  const res = await adminApi.mallVerify(verifyCode.value.trim())
  ElMessage.success(res.message)
  verifyCode.value = ''
  await Promise.all([loadOrders(), loadStats()])
}
async function onCancelOrder(row: MallOrder) {
  try {
    await ElMessageBox.confirm(`确定取消订单 ${row.order_no} 吗？将原路退款。`, '取消订单', { type: 'warning' })
  } catch { return }
  await mallApi.cancelOrder(row.id)
  ElMessage.success('订单已取消')
  await Promise.all([loadOrders(), loadStats()])
}

onMounted(async () => {
  await Promise.all([loadStats(), loadCategories()])
  loadItems()
  loadOrders()
})
</script>

<style scoped>
.stat-row { margin-bottom: 16px; }
.stat-card { text-align: center; }
.stat-num { font-size: 26px; font-weight: 800; color: #303133; }
.stat-num.warn { color: #e6a23c; }
.stat-label { color: #909399; font-size: 12px; margin-top: 4px; }
.toolbar-row { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 12px; }
.hint { color: #909399; font-size: 12px; }
.emoji { font-size: 18px; margin-right: 4px; }
.verify-box { display: flex; gap: 8px; margin-left: auto; }
.grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 0 12px; }
.geo-btn { margin-top: 6px; }
.pager { margin-top: 12px; justify-content: flex-end; }
.mt { margin-top: 12px; }
.order-detail { display: flex; flex-direction: column; gap: 8px; }
</style>

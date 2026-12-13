<template>
  <div class="mall-page">
    <!-- 顶部：标题 + 操作 + 分类/搜索/页签 -->
    <el-card shadow="never" class="top-card">
      <div class="mall-head">
        <div>
          <div class="mall-title">🛒 时间分商城</div>
          <div class="mall-sub">社区自提 · 送货上门 · 志愿者配送</div>
        </div>
        <div class="mall-actions">
          <el-button @click="openMap">🗺️ 自提点地图</el-button>
          <el-badge :value="cart.count" :hidden="!cart.count">
            <el-button type="primary" @click="tab = 'cart'">🛒 购物车</el-button>
          </el-badge>
        </div>
      </div>
      <div class="mall-toolbar">
        <el-input v-model="keyword" placeholder="搜索商品" clearable style="width: 220px"
          @keyup.enter="loadItems" @clear="loadItems" />
        <el-button @click="loadItems">搜索</el-button>
        <el-radio-group v-model="tab" class="tabs" @change="onTabChange">
          <el-radio-button value="shop">商城</el-radio-button>
          <el-radio-button value="cart">购物车{{ cart.count ? `(${cart.count})` : '' }}</el-radio-button>
          <el-radio-button value="orders">我的订单</el-radio-button>
          <el-radio-button v-if="isVolunteer" value="delivery">
            配送任务{{ deliveryCount ? `(${deliveryCount})` : '' }}
          </el-radio-button>
        </el-radio-group>
      </div>
    </el-card>

    <!-- 商城 -->
    <template v-if="tab === 'shop'">
      <el-card shadow="never" class="cat-card">
        <div class="cat-row">
          <div class="cat-item" :class="{ active: categoryId === null }" @click="selectCategory(null)">全部</div>
          <div v-for="c in categories" :key="c.id" class="cat-item"
            :class="{ active: categoryId === c.id }" @click="selectCategory(c.id)">
            {{ categoryEmoji(c.name) }} {{ c.name }}
          </div>
        </div>
      </el-card>
      <div class="goods-grid">
        <el-card v-for="it in items" :key="it.id" shadow="hover" class="goods-card">
          <el-image class="goods-img clickable" :src="it.image || placeholderImage(it.emoji || '🛍️', it.name)"
            fit="cover" @click="goItem(it.id)">
            <template #error>
              <div class="goods-img-fallback">{{ it.emoji || '🛍️' }}</div>
            </template>
          </el-image>
          <div class="goods-name clickable" @click="goItem(it.id)">{{ it.name }}</div>
          <div class="goods-unit">{{ it.unit || '—' }}</div>
          <div class="goods-price">💰 {{ it.price }} 分</div>
          <div class="goods-meta">库存 {{ it.stock }} · 已兑 {{ it.sales }}</div>
          <el-button type="primary" class="goods-btn" :disabled="it.stock <= 0" @click="onAdd(it)">
            {{ it.stock > 0 ? '加入购物车' : '已售罄' }}
          </el-button>
        </el-card>
      </div>
      <el-empty v-if="!items.length" description="暂无商品" />
    </template>

    <!-- 购物车 -->
    <el-card v-else-if="tab === 'cart'" shadow="never">
      <el-table :data="cart.items" stripe>
        <el-table-column label="商品" min-width="180">
          <template #default="{ row }">
            <span class="ci-emoji">{{ row.emoji || '🛍️' }}</span>
            <b>{{ row.name }}</b>
            <span class="hint">{{ row.unit }}</span>
          </template>
        </el-table-column>
        <el-table-column label="单价" width="110">
          <template #default="{ row }">{{ row.price }} 分</template>
        </el-table-column>
        <el-table-column label="数量" width="160">
          <template #default="{ row }">
            <el-input-number :model-value="row.quantity" :min="1" :max="row.stock" :precision="0"
              size="small" @change="(v: number) => onUpdateQty(row, v)" />
          </template>
        </el-table-column>
        <el-table-column label="小计" width="110">
          <template #default="{ row }">{{ row.subtotal }} 分</template>
        </el-table-column>
        <el-table-column label="操作" width="90">
          <template #default="{ row }">
            <el-button text type="danger" @click="onRemove(row)">移除</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!cart.items.length" description="购物车是空的，去商城逛逛吧" />
      <div v-if="cart.items.length" class="cart-foot">
        <div>共 <b>{{ cart.count }}</b> 件，商品合计 <b class="price">{{ cart.goods_amount }}</b> 分</div>
        <el-button type="success" size="large" @click="openCheckout">去结算</el-button>
      </div>
    </el-card>

    <!-- 我的订单 -->
    <el-card v-else-if="tab === 'orders'" shadow="never">
      <div class="filter-row">
        <el-radio-group v-model="orderStatus" @change="loadOrders">
          <el-radio-button value="">全部</el-radio-button>
          <el-radio-button value="pending_pickup">待自提</el-radio-button>
          <el-radio-button value="pending_delivery">待配送</el-radio-button>
          <el-radio-button value="delivering">配送中</el-radio-button>
          <el-radio-button value="completed">已完成</el-radio-button>
          <el-radio-button value="cancelled">已取消</el-radio-button>
        </el-radio-group>
        <el-button @click="loadOrders">刷新</el-button>
      </div>

      <div v-for="o in orders" :key="o.id" class="order-card">
        <div class="order-head">
          <span class="order-no">订单 {{ o.order_no }}</span>
          <el-tag :type="statusType(o.status)">{{ statusText(o.status) }}</el-tag>
          <span class="order-time">{{ fmt(o.created_at) }}</span>
        </div>
        <div class="order-items">
          <span v-for="x in o.items" :key="x.id" class="order-item">
            {{ x.item_name }} ×{{ x.quantity }}（{{ x.subtotal }} 分）
          </span>
        </div>
        <div class="order-info">
          <span v-if="o.fulfillment === 'pickup'">
            🏪 自提点：{{ o.pickup_point_name }}（{{ o.pickup_point_address }}）
          </span>
          <span v-else>🚚 送货上门：{{ o.delivery_address }}（配送费 {{ o.delivery_fee }} 分）</span>
          <span>合计：<b class="price">{{ o.total_amount }}</b> 分</span>
          <span v-if="o.courier_name">配送志愿者：{{ o.courier_name }}</span>
        </div>
        <div v-if="o.fulfillment === 'pickup' && o.status === 'pending_pickup'" class="pickup-code">
          🔑 提货码：<b>{{ o.pickup_code }}</b>
          <span class="hint">预计 {{ o.pickup_date }} 起可到「{{ o.pickup_point_name }}」自提</span>
        </div>
        <div class="order-foot">
          <el-button v-if="['pending_pickup', 'pending_delivery'].includes(o.status)" size="small"
            @click="onCancelOrder(o)">取消订单</el-button>
        </div>
      </div>
      <el-empty v-if="!orders.length" description="暂无订单" />
    </el-card>

    <!-- 配送任务（志愿者） -->
    <el-card v-else-if="tab === 'delivery' && isVolunteer" shadow="never">
      <el-alert type="info" :closable="false" show-icon class="tip"
        title="配送任务说明"
        :description="`只有选择「送货上门」的订单会出现在这里（自提订单请在「我的订单」查看提货码）；接单后请尽快送达，确认后配送费 ${deliveryFee} 分自动转入您的时间分账户。`" />
      <h4 class="sub-title">待抢单（{{ tasks.pending.length }}）</h4>
      <div v-for="o in tasks.pending" :key="o.id" class="delivery-card">
        <div class="order-head">
          <span class="order-no">订单 {{ o.order_no }}</span>
          <el-tag type="warning">待配送</el-tag>
        </div>
        <div class="order-info">
          <span>📍 送至：{{ o.delivery_address }}</span>
          <span>👤 {{ o.user_name }}（{{ o.user_phone || '未留电话' }}）</span>
          <span>📦 {{ orderItemsText(o) }}</span>
          <span>💰 配送费 {{ o.delivery_fee }} 分</span>
        </div>
        <el-button type="primary" size="small" @click="onClaim(o)">接单配送</el-button>
      </div>
      <el-empty v-if="!tasks.pending.length" description="暂无待配送订单" :image-size="50" />

      <h4 class="sub-title">我的配送中（{{ tasks.mine.length }}）</h4>
      <div v-for="o in tasks.mine" :key="o.id" class="delivery-card">
        <div class="order-head">
          <span class="order-no">订单 {{ o.order_no }}</span>
          <el-tag type="success">配送中</el-tag>
        </div>
        <div class="order-info">
          <span>📍 送至：{{ o.delivery_address }}</span>
          <span>👤 {{ o.user_name }}（{{ o.user_phone || '未留电话' }}）</span>
          <span>💰 配送费 {{ o.delivery_fee }} 分</span>
        </div>
        <el-button type="success" size="small" @click="onComplete(o)">确认送达</el-button>
      </div>
      <el-empty v-if="!tasks.mine.length" description="暂无进行中的配送" :image-size="50" />
    </el-card>

    <!-- 结算弹窗 -->
    <el-dialog v-model="checkoutVisible" title="确认兑换" width="580px">
      <div class="checkout-goods">
        <div v-for="l in cart.items" :key="l.id" class="checkout-line">
          <span>{{ l.emoji || '🛍️' }} {{ l.name }} ×{{ l.quantity }}</span>
          <span>{{ l.subtotal }} 分</span>
        </div>
      </div>

      <el-radio-group v-model="checkout.fulfillment" class="fulfillment">
        <el-radio-button value="pickup">🏪 社区自提</el-radio-button>
        <el-radio-button value="delivery">🚚 送货上门（配送费 {{ deliveryFee }} 分）</el-radio-button>
      </el-radio-group>

      <template v-if="checkout.fulfillment === 'pickup'">
        <el-select v-model="checkout.pickup_point_id" placeholder="选择自提点" style="width: 100%"
          class="pickup-select">
          <el-option v-for="p in sortedPickups" :key="p.id" :value="p.id"
            :label="`${p.name}${p.distance != null ? '（约 ' + fmtDistance(p.distance) + '）' : ''}`" />
        </el-select>
        <div class="hint">预计 {{ pickupDate }} 起可自提；到店后向工作人员出示提货码。</div>
        <el-button text type="primary" @click="openMap">在地图上查看自提点</el-button>
      </template>
      <template v-else>
        <el-alert v-if="!homeAddress" type="warning" :closable="false" show-icon
          title="请先在个人资料中填写家庭住址，才能送货上门"
          description="可到右上角头像 → 个人资料中完善住址后再下单。" />
        <div v-else class="delivery-to">
          🚚 送货地址：<b>{{ homeAddress }}</b>
          <span class="hint">（限本社区，配送费 {{ deliveryFee }} 分）</span>
        </div>
      </template>

      <el-input v-model="checkout.remark" maxlength="100" show-word-limit
        placeholder="订单备注（选填，如：放门口即可）" class="remark" />

      <div class="checkout-total">
        商品 {{ cart.goods_amount }} 分
        <template v-if="checkout.fulfillment === 'delivery'"> + 配送费 {{ deliveryFee }} 分</template>
        = <b class="price">{{ checkoutTotal }}</b> 分
      </div>

      <template #footer>
        <el-button @click="checkoutVisible = false">取消</el-button>
        <el-button type="success" :loading="submitting" @click="onSubmitOrder">确认兑换</el-button>
      </template>
    </el-dialog>

    <!-- 自提点地图 -->
    <el-dialog v-model="mapVisible" title="社区自提点地图" width="760px">
      <div class="map-actions">
        <el-button type="primary" :loading="locating" @click="locateMe">📍 定位我的位置</el-button>
        <el-button type="warning" plain :loading="poiLoading" @click="searchPois">🔎 搜索周边多多买菜自提点</el-button>
        <span v-if="geoMessage" class="hint">{{ geoMessage }}</span>
      </div>
      <PickupMap :points="pickupData.items" :home="pickupData.home" :current="liveLocation"
        :pois="pois" :clickable="true" height="420px" @pick="onMapPick" />
      <div class="map-hint-text">💡 搜索不到合适的自提点？直接点击地图上的位置，可将其设为新的自提点。</div>
      <div class="distance-source">
        距离计算依据：<b>{{ locationLabel }}</b>
        <template v-if="!liveLocation">
          <span class="hint">（未获取实时定位；如定位不准则点击上方「定位我的位置」）</span>
        </template>
      </div>
      <div class="pickup-list">
        <div v-for="p in sortedPickups" :key="p.id" class="pickup-item">
          <div class="pickup-name">🏪 {{ p.name }}
            <el-tag v-if="p.distance != null" size="small" type="info">
              {{ distanceLabel }}{{ fmtDistance(p.distance) }}
            </el-tag>
          </div>
          <div class="hint">{{ p.address }} · {{ p.open_hours || '开放时间未填写' }} · {{ p.phone || '' }}</div>
        </div>
      </div>

      <div v-if="pois.length || poiMessage" class="poi-section">
        <h4>周边自提点（天地图搜索“多多买菜”）</h4>
        <div v-for="(p, i) in pois" :key="i" class="pickup-item">
          <div class="pickup-name">🛒 {{ p.name }}
            <el-tag size="small" type="warning">约 {{ fmtDistance(p.distance) }}</el-tag>
          </div>
          <div class="hint">{{ p.address || '地址未提供' }}（数据来自天地图，仅供参考）</div>
        </div>
        <div v-if="poiMessage" class="hint">{{ poiMessage }}</div>
      </div>

      <el-alert v-if="!pickupData.home.lng && !liveLocation" type="info" :closable="false" show-icon class="tip"
        title="未获取到位置"
        description="请允许浏览器定位，或在个人资料中完善家庭住址后重新保存；地图仅作辅助，不影响下单。" />
    </el-dialog>

    <!-- 地图点选添加自提点 -->
    <el-dialog v-model="addPickupVisible" title="添加自提点" width="480px">
      <el-form label-width="90px">
        <el-form-item label="名称" required>
          <el-input v-model="addPickupForm.name" maxlength="100" placeholder="如：3栋楼下快递柜旁" />
        </el-form-item>
        <el-form-item label="地址" required>
          <el-input v-model="addPickupForm.address" maxlength="255" placeholder="请填写具体位置说明" />
        </el-form-item>
        <el-form-item label="开放时间">
          <el-input v-model="addPickupForm.open_hours" maxlength="100" placeholder="如 08:00-18:00" />
        </el-form-item>
        <el-form-item label="电话">
          <el-input v-model="addPickupForm.phone" maxlength="20" placeholder="选填" />
        </el-form-item>
        <el-form-item label="坐标">
          <span class="hint">{{ addPickupForm.lng }}, {{ addPickupForm.lat }}</span>
        </el-form-item>
      </el-form>
      <el-alert type="info" :closable="false" show-icon
        title="居民添加的自提点会立即出现在列表中，管理员可在后台修改或停用" />
      <template #footer>
        <el-button @click="addPickupVisible = false">取消</el-button>
        <el-button type="primary" :loading="addingPickup" @click="submitPickup">确认添加</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
/**
 * 时间分商城（多多买菜式社区商城）
 * - 商品分类 / 购物车多商品结算
 * - 自提（提货码）或送货上门（配送费）
 * - 志愿者抢配送单，送达后获得配送费
 * - 天地图自提点地图（可选增强，失败不影响下单）
 */
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { mallApi } from '@/api/modules'
import type {
  CartData, CartLine, DeliveryTasks, MallCategory, MallItem, MallOrder, MallPoi,
  PickupPointData,
} from '@/api/types'
import PickupMap from '@/components/mall/PickupMap.vue'
import { useUserStore } from '@/stores/user'
import { placeholderImage } from '@/utils/image'
import { distanceMeters, loadCachedLocation, saveCachedLocation } from '@/utils/map'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const isVolunteer = computed(() => userStore.user?.role === 'volunteer')

function goItem(id: number) {
  router.push(`/exchange/${id}`)
}

const tab = ref('shop')
const categoryId = ref<number | null>(null)
const keyword = ref('')
const categories = ref<MallCategory[]>([])
const items = ref<MallItem[]>([])

const cart = ref<CartData>({ items: [], goods_amount: 0, count: 0 })
const orders = ref<MallOrder[]>([])
const orderStatus = ref('')
const tasks = ref<DeliveryTasks>({ pending: [], mine: [], delivery_fee: 30 })
const deliveryFee = computed(() => tasks.value.delivery_fee || 30)
const deliveryCount = computed(() => tasks.value.pending.length)

const pickupData = ref<PickupPointData>({ items: [], home: {} })
const homeAddress = computed(() => pickupData.value.home.address || '')

// 浏览器实时定位 + 周边多多买菜自提点（天地图）
const liveLocation = ref<{ lng: number; lat: number } | null>(loadCachedLocation())
const locating = ref(false)
const geoMessage = ref('')
const pois = ref<MallPoi[]>([])
const poiLoading = ref(false)
const poiMessage = ref('')

const effectiveLocation = computed(() => {
  if (liveLocation.value) return liveLocation.value
  const h = pickupData.value.home
  if (h.lng != null && h.lat != null) return { lng: Number(h.lng), lat: Number(h.lat) }
  return null
})

const locationLabel = computed(() => {
  if (liveLocation.value) return '实时定位'
  if (pickupData.value.home.lng != null) return '家庭地址'
  return '未定位'
})

const distanceLabel = computed(() => {
  if (liveLocation.value) return '距您约 '
  if (pickupData.value.home.lng != null) return '距家庭地址约 '
  return ''
})

const mapVisible = ref(false)
const addPickupVisible = ref(false)
const addingPickup = ref(false)
const addPickupForm = reactive({
  name: '', address: '', lng: 0, lat: 0, open_hours: '08:00-18:00', phone: '',
})
const checkoutVisible = ref(false)
const submitting = ref(false)
const checkout = reactive({
  fulfillment: 'pickup' as 'pickup' | 'delivery',
  pickup_point_id: undefined as number | undefined,
  remark: '',
})

const categoryEmojiMap: Record<string, string> = {
  新鲜果蔬: '🥬', 肉禽蛋奶: '🥩', 粮油调味: '🍚',
  日用百货: '🧻', 休闲零食: '🍪', 社区助农: '🌾',
}
function categoryEmoji(name?: string | null) {
  return categoryEmojiMap[name || ''] || '🛍️'
}

function fmt(t?: string | null) {
  return t ? t.replace('T', ' ').slice(0, 16) : ''
}
function fmtDistance(m?: number | null) {
  if (m == null) return ''
  return m >= 1000 ? (m / 1000).toFixed(1) + ' 公里' : m + ' 米'
}
function statusText(s: string) {
  return {
    pending_pickup: '待自提', pending_delivery: '待配送', delivering: '配送中',
    completed: '已完成', cancelled: '已取消',
  }[s] || s
}
function statusType(s: string) {
  return ({
    pending_pickup: 'warning', pending_delivery: 'warning', delivering: 'primary',
    completed: 'success', cancelled: 'info',
  } as Record<string, any>)[s] || 'info'
}
function orderItemsText(o: MallOrder) {
  return o.items.map(x => `${x.item_name}×${x.quantity}`).join('、')
}

const pickupDate = computed(() => {
  const d = new Date()
  d.setDate(d.getDate() + 1)
  return d.toISOString().slice(0, 10)
})

const sortedPickups = computed(() => {
  const origin = effectiveLocation.value
  return pickupData.value.items
    .map(p => ({
      ...p,
      distance: origin && p.lng != null && p.lat != null
        ? distanceMeters(origin.lng, origin.lat, Number(p.lng), Number(p.lat))
        : null,
    }))
    .sort((a, b) => {
      if (a.distance == null && b.distance == null) return a.id - b.id
      if (a.distance == null) return 1
      if (b.distance == null) return -1
      return a.distance - b.distance
    })
})

const checkoutTotal = computed(() =>
  cart.value.goods_amount + (checkout.fulfillment === 'delivery' ? deliveryFee.value : 0))

async function loadCategories() {
  categories.value = await mallApi.categories()
}
async function loadItems() {
  items.value = await mallApi.items({
    category_id: categoryId.value || undefined,
    keyword: keyword.value || undefined,
  })
}
async function loadCart() {
  cart.value = await mallApi.cart()
}
async function loadOrders() {
  orders.value = await mallApi.myOrders({ status: orderStatus.value || undefined })
}
async function loadPickups() {
  pickupData.value = await mallApi.pickupPoints()
}
async function loadTasks() {
  if (!isVolunteer.value) return
  try { tasks.value = await mallApi.deliveryTasks() } catch { /* 忽略 */ }
}

function selectCategory(id: number | null) {
  categoryId.value = id
  loadItems()
}
function onTabChange() {
  if (tab.value === 'cart') loadCart()
  else if (tab.value === 'orders') loadOrders()
  else if (tab.value === 'delivery') loadTasks()
}

async function onAdd(item: MallItem) {
  try {
    cart.value = await mallApi.addCart(item.id, 1)
    ElMessage.success(`已加入购物车：${item.name}`)
  } catch { /* 拦截器已提示 */ }
}

async function onUpdateQty(line: CartLine, qty: number) {
  cart.value = await mallApi.updateCart(line.item_id, qty)
}
async function onRemove(line: CartLine) {
  cart.value = await mallApi.removeCart(line.item_id)
}

async function openCheckout() {
  if (!cart.value.items.length) {
    ElMessage.warning('购物车是空的')
    return
  }
  await loadPickups()
  checkout.fulfillment = 'pickup'
  checkout.pickup_point_id = sortedPickups.value[0]?.id
  checkout.remark = ''
  checkoutVisible.value = true
}

async function onSubmitOrder() {
  if (checkout.fulfillment === 'pickup' && !checkout.pickup_point_id) {
    ElMessage.warning('请选择自提点')
    return
  }
  if (checkout.fulfillment === 'delivery' && !homeAddress.value) {
    ElMessage.warning('请先在个人资料中填写家庭住址')
    return
  }
  submitting.value = true
  try {
    const order = await mallApi.createOrder({
      fulfillment: checkout.fulfillment,
      pickup_point_id: checkout.fulfillment === 'pickup' ? checkout.pickup_point_id : undefined,
      remark: checkout.remark || undefined,
    })
    ElMessage.success(`兑换成功，订单号 ${order.order_no}`)
    checkoutVisible.value = false
    await Promise.all([loadCart(), loadItems(), loadOrders(), userStore.refresh()])
    tab.value = 'orders'
  } finally {
    submitting.value = false
  }
}

async function onCancelOrder(o: MallOrder) {
  try {
    await ElMessageBox.confirm(`确定取消订单 ${o.order_no} 吗？时间分会原路退回。`, '取消订单', { type: 'warning' })
  } catch { return }
  await mallApi.cancelOrder(o.id)
  ElMessage.success('订单已取消，时间分已退回')
  await Promise.all([loadOrders(), loadItems(), userStore.refresh()])
}

async function onClaim(o: MallOrder) {
  await mallApi.claimDelivery(o.id)
  ElMessage.success('接单成功，请尽快送达')
  await loadTasks()
}
async function onComplete(o: MallOrder) {
  try {
    await ElMessageBox.confirm(`确认已将订单 ${o.order_no} 送达？`, '确认送达', { type: 'success' })
  } catch { return }
  const res = await mallApi.completeDelivery(o.id)
  ElMessage.success(res.message)
  await Promise.all([loadTasks(), userStore.refresh()])
}

async function openMap() {
  await loadPickups()
  mapVisible.value = true
  if (!liveLocation.value) locateMe()
}

async function onMapPick(lng: number, lat: number) {
  try {
    await ElMessageBox.confirm(
      `是否将地图上的这个位置（${lng.toFixed(4)}, ${lat.toFixed(4)}）设为自提点？`,
      '设为自提点', { confirmButtonText: '是', cancelButtonText: '否', type: 'info' },
    )
  } catch { return }
  addPickupForm.name = '地图选点自提点'
  addPickupForm.address = ''
  addPickupForm.lng = lng
  addPickupForm.lat = lat
  addPickupForm.open_hours = '08:00-18:00'
  addPickupForm.phone = ''
  addPickupVisible.value = true
}

async function submitPickup() {
  if (!addPickupForm.name.trim() || !addPickupForm.address.trim()) {
    ElMessage.warning('请填写自提点名称和地址')
    return
  }
  addingPickup.value = true
  try {
    const p = await mallApi.createPickupPoint({
      name: addPickupForm.name,
      address: addPickupForm.address,
      lng: addPickupForm.lng,
      lat: addPickupForm.lat,
      open_hours: addPickupForm.open_hours || undefined,
      phone: addPickupForm.phone || undefined,
    })
    await loadPickups()
    checkout.pickup_point_id = p.id
    addPickupVisible.value = false
    ElMessage.success('已添加并选用该自提点')
    // 若还没有实时定位，尝试定位一次，让距离显示以“您的位置”为基准
    if (!liveLocation.value) locateMe()
  } finally {
    addingPickup.value = false
  }
}

function locateMe() {
  if (!navigator.geolocation) {
    geoMessage.value = '当前浏览器不支持定位'
    return
  }
  locating.value = true
  navigator.geolocation.getCurrentPosition(
    (pos) => {
      liveLocation.value = {
        lng: Number(pos.coords.longitude.toFixed(6)),
        lat: Number(pos.coords.latitude.toFixed(6)),
      }
      saveCachedLocation(liveLocation.value)
      geoMessage.value = `已定位（精度约 ${Math.round(pos.coords.accuracy)} 米）`
      locating.value = false
      // 定位成功后自动搜索周边多多买菜自提点
      if (mapVisible.value) searchPois()
    },
    (err) => {
      locating.value = false
      geoMessage.value = err.code === 1
        ? '定位权限被拒绝，请允许浏览器定位后重试'
        : '定位失败：浏览器定位需要 localhost 或 HTTPS 访问'
      // 定位失败时用家庭地址搜索周边（如有）
      if (mapVisible.value && effectiveLocation.value) searchPois()
    },
    { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 },
  )
}

async function searchPois() {
  const loc = effectiveLocation.value
  if (!loc) {
    ElMessage.warning('请先定位，或在个人资料中填写家庭住址')
    return
  }
  poiLoading.value = true
  try {
    const res = await mallApi.poi(loc.lng, loc.lat, '多多买菜', 8)
    pois.value = res.items
    poiMessage.value = res.message || ''
    if (!res.items.length) {
      ElMessage.info(res.message || '附近未找到多多买菜自提点')
    }
  } finally {
    poiLoading.value = false
  }
}

onMounted(async () => {
  await Promise.all([loadCategories(), loadItems(), loadCart(), loadPickups(), loadOrders()])
  loadTasks()
  // 从商品详情页“去购物车”跳转回来时，自动切到对应页签
  const qTab = String(route.query.tab || '')
  if (['shop', 'cart', 'orders', 'delivery'].includes(qTab)) {
    tab.value = qTab
  }
})
</script>

<style scoped>
.mall-page { display: flex; flex-direction: column; gap: 16px; }
.top-card { margin-bottom: 0; }
.mall-head { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; }
.mall-title { font-size: 22px; font-weight: 800; color: #303133; }
.mall-sub { color: #909399; font-size: 13px; margin-top: 4px; }
.mall-actions { display: flex; align-items: center; gap: 10px; }
.mall-toolbar { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; margin-top: 14px; }
.tabs { margin-left: auto; }
.cat-card :deep(.el-card__body) { padding: 10px 14px; }
.cat-row { display: flex; gap: 8px; flex-wrap: wrap; }
.cat-item {
  padding: 7px 14px; border-radius: 18px; background: #f5f7fa; color: #606266;
  cursor: pointer; font-size: 14px;
}
.cat-item.active { background: var(--el-color-primary); color: #fff; }
.goods-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 14px; }
.goods-card { text-align: center; }
.goods-img { width: 100%; height: 120px; border-radius: 8px; background: #f5f7fa; display: block; }
.goods-img-fallback {
  width: 100%; height: 120px; display: flex; align-items: center; justify-content: center;
  font-size: 44px; background: #f5f7fa; border-radius: 8px;
}
.clickable { cursor: pointer; }
.map-hint-text { margin-top: 8px; color: #909399; font-size: 12.5px; }
.goods-name { font-weight: 700; font-size: 16px; margin-top: 6px; }
.goods-unit { color: #909399; font-size: 12px; margin-top: 2px; }
.goods-price { color: #e6a23c; font-weight: 800; font-size: 17px; margin-top: 6px; }
.goods-meta { color: #909399; font-size: 12px; margin: 4px 0 10px; }
.goods-btn { width: 100%; }
.ci-emoji { font-size: 18px; margin-right: 6px; }
.hint { color: #909399; font-size: 12px; margin-left: 6px; }
.cart-foot {
  display: flex; justify-content: flex-end; align-items: center; gap: 20px;
  margin-top: 14px; padding-top: 14px; border-top: 1px solid #ebeef5;
}
.price { color: #e6a23c; }
.filter-row { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px; margin-bottom: 12px; }
.order-card { border: 1px solid #ebeef5; border-radius: 10px; padding: 14px; margin-bottom: 12px; }
.order-head { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.order-no { font-weight: 700; color: #303133; }
.order-time { color: #909399; font-size: 12px; margin-left: auto; }
.order-items { margin: 8px 0; color: #606266; display: flex; flex-wrap: wrap; gap: 12px; }
.order-info { display: flex; flex-wrap: wrap; gap: 14px; color: #606266; font-size: 13px; }
.pickup-code {
  margin-top: 10px; background: #f0f9eb; border: 1px dashed #b3e19d; border-radius: 8px;
  padding: 8px 12px; color: #3f6b2a; display: flex; flex-wrap: wrap; gap: 10px; align-items: center;
}
.pickup-code b { font-size: 20px; letter-spacing: 3px; color: #2f9e5b; }
.order-foot { margin-top: 10px; display: flex; justify-content: flex-end; }
.sub-title { margin: 16px 0 10px; color: #303133; }
.delivery-card { border: 1px solid #ebeef5; border-radius: 10px; padding: 12px 14px; margin-bottom: 10px; }
.tip { margin-bottom: 12px; }
.checkout-goods { background: #f7f9fc; border-radius: 8px; padding: 10px 14px; margin-bottom: 14px; }
.checkout-line { display: flex; justify-content: space-between; padding: 4px 0; color: #606266; }
.fulfillment { margin-bottom: 14px; }
.pickup-select { margin-bottom: 8px; }
.delivery-to { background: #f7f9fc; border-radius: 8px; padding: 10px 14px; margin-bottom: 10px; color: #606266; }
.remark { margin-top: 12px; }
.checkout-total { margin-top: 14px; text-align: right; font-size: 15px; }
.checkout-total b { font-size: 20px; }
.pickup-list { margin-top: 12px; display: flex; flex-direction: column; gap: 8px; max-height: 180px; overflow-y: auto; }
.pickup-item { border: 1px solid #ebeef5; border-radius: 8px; padding: 8px 12px; }
.pickup-name { font-weight: 600; color: #303133; display: flex; align-items: center; gap: 8px; }
.map-actions { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 10px; }
.distance-source { margin-top: 10px; color: #606266; font-size: 13px; }
.distance-source .hint { margin-left: 6px; }
.poi-section { margin-top: 14px; border-top: 1px dashed #ebeef5; padding-top: 10px; }
.poi-section h4 { margin-bottom: 8px; color: #303133; }
@media (max-width: 768px) {
  .goods-grid { grid-template-columns: repeat(2, 1fr); gap: 10px; }
  .tabs { margin-left: 0; width: 100%; display: flex; }
  .tabs .el-radio-button { flex: 1; }
}
</style>

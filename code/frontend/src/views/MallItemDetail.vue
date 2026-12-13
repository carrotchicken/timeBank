<template>
  <div v-if="item" class="detail-page">
    <el-card shadow="never">
      <el-page-header content="商品详情" @back="$router.push('/exchange')" class="header" />
      <div class="detail-main">
        <div class="gallery">
          <el-image class="main-img" :src="item.image || placeholderImage(item.emoji || '🛍️', item.name)"
            fit="cover">
            <template #error>
              <div class="img-fallback">{{ item.emoji || '🛍️' }}</div>
            </template>
          </el-image>
          <div class="service-badges">
            <el-tag type="success" effect="plain">社区自提</el-tag>
            <el-tag type="warning" effect="plain">送货上门</el-tag>
            <el-tag type="info" effect="plain">次日自提</el-tag>
          </div>
        </div>

        <div class="info">
          <div class="name">{{ item.name }}</div>
          <div class="meta-row">
            <el-tag size="small">{{ item.category_name || '未分类' }}</el-tag>
            <span class="unit">规格：{{ item.unit || '—' }}</span>
          </div>
          <div class="price-box">
            <span class="price">💰 {{ item.price }}</span>
            <span class="price-unit">时间分</span>
            <span class="sales">已兑 {{ item.sales }} 件</span>
          </div>
          <div class="stock-line">
            库存：<b :class="{ low: item.stock <= 5 }">{{ item.stock }}</b> 件
            <span v-if="item.stock <= 0" class="low">（已售罄）</span>
          </div>
          <div class="qty-line">
            <span>数量：</span>
            <el-input-number v-model="quantity" :min="1" :max="Math.max(item.stock, 1)" :precision="0" />
            <span class="subtotal">小计：<b>{{ item.price * quantity }}</b> 分</span>
          </div>
          <div class="actions">
            <el-button type="primary" size="large" :disabled="item.stock <= 0" :loading="adding" @click="addToCart(false)">
              加入购物车
            </el-button>
            <el-button type="success" size="large" :disabled="item.stock <= 0" :loading="adding" @click="addToCart(true)">
              立即兑换
            </el-button>
          </div>
          <div class="tips">
            <div>🏪 可选择社区自提点自提（提货码核销）；🚚 也可送货上门（配送费 30 分）。</div>
            <div>图片仅供参考，请以实际商品为准。</div>
          </div>
        </div>
      </div>
    </el-card>

    <el-card shadow="never" class="section">
      <template #header><span>规格参数</span></template>
      <el-descriptions :column="2" border size="small">
        <el-descriptions-item label="商品名称">{{ item.name }}</el-descriptions-item>
        <el-descriptions-item label="商品分类">{{ item.category_name || '—' }}</el-descriptions-item>
        <el-descriptions-item label="规格">{{ item.unit || '—' }}</el-descriptions-item>
        <el-descriptions-item label="累计兑换">{{ item.sales }} 件</el-descriptions-item>
        <el-descriptions-item label="当前库存">{{ item.stock }} 件</el-descriptions-item>
        <el-descriptions-item label="上架状态">{{ item.status === 1 ? '在售' : '已下架' }}</el-descriptions-item>
        <el-descriptions-item v-for="row in attrRows" :key="row.label" :label="row.label">
          {{ row.value || '—' }}
        </el-descriptions-item>
      </el-descriptions>
    </el-card>

    <el-card shadow="never" class="section">
      <template #header><span>商品详情</span></template>
      <div class="desc">{{ item.description || '暂无更多描述' }}</div>
      <div class="desc-note">
        温馨提示：本商品由社区合作商超/助农基地提供，兑换后请在约定时间到自提点领取，或等待志愿者送货上门；
        如需帮助请联系社区管理员。
      </div>
    </el-card>
  </div>
  <el-empty v-else description="商品不存在或已下架" />
</template>

<script setup lang="ts">
/**
 * 商品详情页（生活应用式详情：大图、价格、规格、库存、销量、参数、服务说明）
 */
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { mallApi } from '@/api/modules'
import type { MallItem } from '@/api/types'
import { placeholderImage } from '@/utils/image'

const route = useRoute()
const router = useRouter()
const item = ref<MallItem | null>(null)
const quantity = ref(1)
const adding = ref(false)

const attrRows = computed(() => {
  const text = item.value?.attributes || ''
  return text.split(/\r?\n/).map(s => s.trim()).filter(Boolean).map(line => {
    const m = line.match(/^([^：:]+)[：:]\s*(.*)$/)
    return m ? { label: m[1].trim(), value: m[2].trim() } : { label: line, value: '' }
  })
})

async function load() {
  item.value = await mallApi.item(Number(route.params.id))
  quantity.value = 1
}

async function addToCart(goCart: boolean) {
  if (!item.value) return
  adding.value = true
  try {
    await mallApi.addCart(item.value.id, quantity.value)
    ElMessage.success(`已加入购物车：${item.value.name} ×${quantity.value}`)
    if (goCart) router.push({ path: '/exchange', query: { tab: 'cart' } })
  } finally {
    adding.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.detail-page { display: flex; flex-direction: column; gap: 16px; max-width: 1100px; }
.header { margin-bottom: 16px; }
.detail-main { display: grid; grid-template-columns: 400px 1fr; gap: 28px; }
.gallery { display: flex; flex-direction: column; gap: 10px; }
.main-img {
  width: 100%; height: 300px; border-radius: 12px; background: #f5f7fa;
  border: 1px solid #ebeef5;
}
.img-fallback {
  width: 100%; height: 300px; display: flex; align-items: center; justify-content: center;
  font-size: 90px; background: #f5f7fa;
}
.service-badges { display: flex; gap: 8px; flex-wrap: wrap; }
.info { display: flex; flex-direction: column; gap: 14px; }
.name { font-size: 26px; font-weight: 800; color: #303133; line-height: 1.4; }
.meta-row { display: flex; align-items: center; gap: 12px; }
.unit { color: #909399; font-size: 14px; }
.price-box { display: flex; align-items: baseline; gap: 8px; background: #fff8ec; border-radius: 10px; padding: 12px 16px; }
.price { color: #e6a23c; font-size: 34px; font-weight: 800; }
.price-unit { color: #e6a23c; font-size: 14px; }
.sales { color: #909399; font-size: 13px; margin-left: auto; }
.stock-line { color: #606266; font-size: 15px; }
.stock-line b { color: #303133; font-size: 17px; }
.low { color: #f56c6c; }
.qty-line { display: flex; align-items: center; gap: 10px; color: #606266; }
.subtotal { margin-left: 12px; color: #606266; }
.subtotal b { color: #e6a23c; font-size: 18px; }
.actions { display: flex; gap: 12px; flex-wrap: wrap; }
.tips { color: #909399; font-size: 13px; line-height: 1.8; border-top: 1px dashed #ebeef5; padding-top: 10px; }
.section { margin-top: 0; }
.desc { color: #606266; line-height: 1.9; font-size: 15px; white-space: pre-wrap; }
.desc-note { margin-top: 12px; color: #909399; font-size: 13px; line-height: 1.8; }
@media (max-width: 768px) {
  .detail-main { grid-template-columns: 1fr; gap: 16px; }
  .main-img, .img-fallback { height: 220px; }
  .name { font-size: 21px; }
  .price { font-size: 28px; }
}
</style>

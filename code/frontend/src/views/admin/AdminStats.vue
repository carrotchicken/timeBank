<template>
  <div class="stats">
    <!-- 核心指标卡片 -->
    <el-row :gutter="16">
      <el-col :xs="12" :sm="6"><el-card shadow="never" class="stat-card">
        <div class="stat-label">注册用户</div><div class="stat-num">{{ overview.user_count ?? '-' }}</div>
      </el-card></el-col>
      <el-col :xs="12" :sm="6"><el-card shadow="never" class="stat-card">
        <div class="stat-label">服务需求总数</div><div class="stat-num">{{ overview.service_count ?? '-' }}</div>
      </el-card></el-col>
      <el-col :xs="12" :sm="6"><el-card shadow="never" class="stat-card">
        <div class="stat-label">资源预约次数</div><div class="stat-num">{{ overview.booking_count ?? '-' }}</div>
      </el-card></el-col>
      <el-col :xs="12" :sm="6"><el-card shadow="never" class="stat-card">
        <div class="stat-label">时间分累计发放</div><div class="stat-num coin">{{ overview.coin_issued ?? '-' }}</div>
      </el-card></el-col>
    </el-row>

    <!-- 图表区（ECharts） -->
    <el-row :gutter="16">
      <el-col :xs="24" :sm="12">
        <el-card shadow="never">
          <template #header><span>近 7 日服务发布趋势</span></template>
          <div ref="trendRef" class="chart"></div>
        </el-card>
      </el-col>
      <el-col :xs="24" :sm="12">
        <el-card shadow="never">
          <template #header><span>资源使用率</span></template>
          <div ref="usageRef" class="chart"></div>
        </el-card>
      </el-col>
    </el-row>

    <el-card shadow="never">
      <template #header><span>时间分流入 / 流出</span></template>
      <div ref="flowRef" class="chart"></div>
    </el-card>

    <!-- 信用分统计 -->
    <el-row :gutter="16">
      <el-col :xs="24" :sm="12">
        <el-card shadow="never">
          <template #header><span>用户信用分分布</span></template>
          <div ref="creditRef" class="chart"></div>
        </el-card>
      </el-col>
      <el-col :xs="24" :sm="12">
        <el-card shadow="never">
          <template #header><span>低信用用户（低于 3.0 分，需重点监管）</span></template>
          <el-table :data="lowCredit" stripe height="270">
            <el-table-column prop="real_name" label="姓名" width="100" />
            <el-table-column prop="username" label="账号" width="110" />
            <el-table-column label="角色" width="90">
              <template #default="{ row }">{{ { elder: '老人', volunteer: '志愿者' }[row.role as string] || row.role }}</template>
            </el-table-column>
            <el-table-column label="信用分" width="90">
              <template #default="{ row }">
                <el-tag type="danger" size="small">{{ row.credit_score }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="review_count" label="评价数" width="90" />
          </el-table>
          <el-empty v-if="!lowCredit.length" description="暂无低信用用户" :image-size="60" />
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import * as echarts from 'echarts'
import { adminApi } from '@/api/modules'

const overview = ref<any>({})
const trendRef = ref<HTMLDivElement>()
const usageRef = ref<HTMLDivElement>()
const flowRef = ref<HTMLDivElement>()
const creditRef = ref<HTMLDivElement>()
const lowCredit = ref<any[]>([])
let charts: echarts.ECharts[] = []

function disposeCharts() {
  charts.forEach((c) => c.dispose())
  charts = []
}

// 窗口尺寸变化（含手机横竖屏切换）时自适应重绘
function onResize() {
  charts.forEach((c) => c.resize())
}

// ECharts 不能直接使用 CSS 变量，读取当前主题主色
function primaryColor() {
  return getComputedStyle(document.documentElement)
    .getPropertyValue('--el-color-primary').trim() || '#409eff'
}

function renderTrend(trend: { date: string; count: number }[]) {
  if (!trendRef.value) return
  const chart = echarts.init(trendRef.value)
  charts.push(chart)
  chart.setOption({
    tooltip: { trigger: 'axis' },
    grid: { left: 40, right: 20, top: 30, bottom: 30 },
    xAxis: { type: 'category', data: trend.map((t) => t.date.slice(5)) },
    yAxis: { type: 'value', minInterval: 1 },
    series: [{
      name: '服务数', type: 'bar', data: trend.map((t) => t.count),
      itemStyle: { color: primaryColor(), borderRadius: [4, 4, 0, 0] },
    }],
  })
}

function renderUsage(usage: { name: string; usage_rate: number }[]) {
  if (!usageRef.value) return
  const chart = echarts.init(usageRef.value)
  charts.push(chart)
  chart.setOption({
    tooltip: { trigger: 'item', formatter: '{b}: {c}%' },
    series: [{
      type: 'pie', radius: ['40%', '68%'], center: ['50%', '52%'],
      label: { formatter: '{b}\n{d}%' },
      data: usage.map((u) => ({ name: u.name, value: Number((u.usage_rate * 100).toFixed(1)) })),
    }],
  })
}

function renderFlow(flow: { date: string; inflow: number; outflow: number }[]) {
  if (!flowRef.value) return
  const chart = echarts.init(flowRef.value)
  charts.push(chart)
  chart.setOption({
    tooltip: { trigger: 'axis' },
    legend: { data: ['流入', '流出'] },
    grid: { left: 50, right: 20, top: 40, bottom: 30 },
    xAxis: { type: 'category', data: flow.map((f) => f.date.slice(5)) },
    yAxis: { type: 'value' },
    series: [
      { name: '流入', type: 'line', smooth: true, data: flow.map((f) => f.inflow), itemStyle: { color: '#67c23a' }, areaStyle: { opacity: .15 } },
      { name: '流出', type: 'line', smooth: true, data: flow.map((f) => f.outflow), itemStyle: { color: '#f56c6c' }, areaStyle: { opacity: .15 } },
    ],
  })
}

function renderCredit(distribution: { range: string; count: number }[]) {
  if (!creditRef.value) return
  const chart = echarts.init(creditRef.value)
  charts.push(chart)
  chart.setOption({
    tooltip: { trigger: 'axis' },
    grid: { left: 50, right: 20, top: 30, bottom: 30 },
    xAxis: { type: 'category', data: distribution.map((d) => d.range) },
    yAxis: { type: 'value', minInterval: 1 },
    series: [{
      name: '人数', type: 'bar', barWidth: '45%',
      data: distribution.map((d) => ({
        value: d.count,
        itemStyle: { color: d.range === '2.0以下' ? '#f56c6c' : d.range === '暂无评价' ? '#c0c4cc' : '#67c23a', borderRadius: [4, 4, 0, 0] },
      })),
      label: { show: true, position: 'top' },
    }],
  })
}

async function load() {
  disposeCharts()
  const [ov, flow, credit] = await Promise.all([
    adminApi.overview(), adminApi.coinFlow(), adminApi.credit(),
  ])
  overview.value = ov
  renderTrend(ov.service_trend || [])
  renderUsage(ov.resource_usage || [])
  renderFlow(flow || [])
  renderCredit(credit.distribution || [])
  lowCredit.value = credit.low_credit_users || []
}

onMounted(() => {
  load()
  window.addEventListener('resize', onResize)
})
onUnmounted(() => {
  window.removeEventListener('resize', onResize)
  disposeCharts()
})
</script>

<style scoped>
.stats { display: flex; flex-direction: column; gap: 16px; }
.stat-card { text-align: center; }
.stat-label { color: #909399; font-size: 14px; }
.stat-num { font-size: 34px; font-weight: 800; color: #303133; margin-top: 6px; }
.stat-num.coin { color: #e6a23c; }
.chart { height: 300px; }
@media (max-width: 768px) {
  .chart { height: 240px; }
  .stat-num { font-size: 28px; }
}
</style>

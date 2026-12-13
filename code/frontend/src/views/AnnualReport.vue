<template>
  <div class="annual-report">
    <!-- 顶部：年份选择 -->
    <el-card shadow="never" class="head-card">
      <div class="report-head">
        <div>
          <div class="report-title">我的互助年报</div>
          <div class="report-sub">把这一年的时间分、帮助与陪伴，整理成一份属于你的社区回忆</div>
        </div>
        <div class="report-actions">
          <el-select v-model="year" style="width: 130px" @change="load">
            <el-option v-for="y in years" :key="y" :label="`${y} 年`" :value="y" />
          </el-select>
          <el-button type="primary" :loading="loading" @click="load">生成年报</el-button>
        </div>
      </div>
    </el-card>

    <template v-if="report">
      <!-- 年度封面 -->
      <el-card shadow="never" class="hero-card">
        <div class="hero-top">
          <div>
            <div class="hero-year">{{ report.year }} 年度</div>
            <div class="hero-name">{{ report.user_name }} 的互助时光</div>
            <div class="hero-badges">
              <el-tag v-for="b in report.badges" :key="b.label" effect="plain" class="badge-tag">
                🏅 {{ b.label }}
              </el-tag>
            </div>
          </div>
          <div class="hero-actions">
            <el-button type="primary" @click="speakNarrative">🔊 朗读年报</el-button>
            <el-button v-if="speaking" @click="stopSpeak">停止朗读</el-button>
          </div>
        </div>

        <div class="hero-stats">
          <div class="hero-stat">
            <div class="hs-num green">+{{ report.summary.earned }}</div>
            <div class="hs-label">赚取时间分</div>
          </div>
          <div class="hero-stat">
            <div class="hs-num red">{{ report.summary.spent > 0 ? '-' + report.summary.spent : '0' }}</div>
            <div class="hs-label">支出时间分</div>
          </div>
          <div class="hero-stat">
            <div class="hs-num">{{ report.summary.balance }}</div>
            <div class="hs-label">当前余额</div>
          </div>
          <div class="hero-stat">
            <div class="hs-num">{{ report.summary.volunteer_hours }}</div>
            <div class="hs-label">志愿服务小时</div>
          </div>
        </div>

        <div class="narrative">{{ report.narrative }}</div>
      </el-card>

      <!-- 月度时间分流向 -->
      <el-card shadow="never">
        <template #header><span>我的时间分流向</span></template>
        <div ref="flowRef" class="chart chart-lg"></div>
      </el-card>

      <el-row :gutter="16">
        <el-col :xs="24" :md="12">
          <el-card shadow="never" class="chart-card">
            <template #header><span>志愿服务分类</span></template>
            <div v-if="report.service_categories.length" ref="serviceRef" class="chart"></div>
            <el-empty v-else description="这一年还没有志愿服务记录" :image-size="70" />
          </el-card>
        </el-col>
        <el-col :xs="24" :md="12">
          <el-card shadow="never" class="chart-card">
            <template #header><span>社区活动分类</span></template>
            <div v-if="report.activity_categories.length" ref="activityRef" class="chart"></div>
            <el-empty v-else description="这一年还没有参加社区活动" :image-size="70" />
          </el-card>
        </el-col>
      </el-row>

      <!-- 年度数字 -->
      <el-card shadow="never">
        <template #header><span>我的年度数字</span></template>
        <div class="metric-grid">
          <div class="metric">
            <div class="metric-num">{{ report.summary.volunteer_service_count }}</div>
            <div class="metric-label">志愿服务次数</div>
          </div>
          <div class="metric">
            <div class="metric-num">{{ report.summary.helped_people }}</div>
            <div class="metric-label">帮助过的邻居</div>
          </div>
          <div class="metric">
            <div class="metric-num">{{ report.summary.received_service_count }}</div>
            <div class="metric-label">接受邻里帮助</div>
          </div>
          <div class="metric">
            <div class="metric-num">{{ report.summary.activity_count }}</div>
            <div class="metric-label">参加社区活动</div>
          </div>
          <div class="metric">
            <div class="metric-num">{{ report.summary.resource_booking_count }}</div>
            <div class="metric-label">预约共享资源</div>
          </div>
          <div class="metric">
            <div class="metric-num">{{ report.summary.mall_order_count }}</div>
            <div class="metric-label">商城兑换次数</div>
          </div>
          <div class="metric">
            <div class="metric-num">{{ report.summary.donation_points }}</div>
            <div class="metric-label">捐赠时间分</div>
          </div>
          <div class="metric">
            <div class="metric-num">{{ report.summary.new_friends }}</div>
            <div class="metric-label">新认识的邻居</div>
          </div>
        </div>
      </el-card>

      <div class="report-foot">生成时间：{{ formatTime(report.generated_at) }} · 数据实时统计自你的互助记录</div>
    </template>

    <el-empty v-else-if="!loading" description="选择年份后生成你的互助年报" />
  </div>
</template>

<script setup lang="ts">
/** 个人互助年度报告：实时聚合 + ECharts 可视化 + 语音朗读 */
import { nextTick, onMounted, onUnmounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import * as echarts from 'echarts'
import { reportApi } from '@/api/modules'
import type { YearlyReport } from '@/api/types'

const nowYear = new Date().getFullYear()
const year = ref(nowYear)
const years = ref<number[]>([nowYear, nowYear - 1, nowYear - 2])
const report = ref<YearlyReport | null>(null)
const loading = ref(false)
const speaking = ref(false)
const flowRef = ref<HTMLDivElement>()
const serviceRef = ref<HTMLDivElement>()
const activityRef = ref<HTMLDivElement>()
let charts: echarts.ECharts[] = []

function disposeCharts() {
  charts.forEach(c => c.dispose())
  charts = []
}

function onResize() {
  charts.forEach(c => c.resize())
}

function primaryColor() {
  return getComputedStyle(document.documentElement).getPropertyValue('--el-color-primary').trim() || '#409eff'
}

function renderFlow() {
  if (!flowRef.value || !report.value) return
  const chart = echarts.init(flowRef.value)
  charts.push(chart)
  const data = report.value.monthly_flow
  chart.setOption({
    tooltip: { trigger: 'axis' },
    legend: { data: ['赚取', '支出'] },
    grid: { left: 45, right: 20, top: 42, bottom: 30 },
    xAxis: { type: 'category', data: data.map(m => `${m.month}月`) },
    yAxis: { type: 'value', minInterval: 1 },
    series: [
      {
        name: '赚取', type: 'bar', data: data.map(m => m.earned),
        itemStyle: { color: '#2f9e5b', borderRadius: [4, 4, 0, 0] },
      },
      {
        name: '支出', type: 'bar', data: data.map(m => m.spent),
        itemStyle: { color: '#e6a23c', borderRadius: [4, 4, 0, 0] },
      },
    ],
  })
}

function renderService() {
  if (!serviceRef.value || !report.value) return
  const chart = echarts.init(serviceRef.value)
  charts.push(chart)
  chart.setOption({
    tooltip: { trigger: 'item', formatter: '{b}：{c} 次（{d}%）' },
    series: [{
      type: 'pie', radius: ['38%', '66%'], center: ['50%', '52%'],
      itemStyle: { borderRadius: 6, borderColor: '#fff', borderWidth: 2 },
      label: { formatter: '{b}\n{c} 次' },
      data: report.value.service_categories.map(c => ({ name: c.name, value: c.count })),
    }],
    color: [primaryColor(), '#2f9e5b', '#e6a23c', '#8a6cf0', '#d95c5c'],
  })
}

function renderActivity() {
  if (!activityRef.value || !report.value) return
  const chart = echarts.init(activityRef.value)
  charts.push(chart)
  const data = report.value.activity_categories
  chart.setOption({
    tooltip: { trigger: 'axis' },
    grid: { left: 100, right: 30, top: 20, bottom: 24 },
    xAxis: { type: 'value', minInterval: 1 },
    yAxis: { type: 'category', data: data.map(c => c.name) },
    series: [{
      type: 'bar', data: data.map(c => c.count),
      itemStyle: { color: '#8a6cf0', borderRadius: [0, 4, 4, 0] },
      label: { show: true, position: 'right' },
    }],
  })
}

function renderCharts() {
  disposeCharts()
  nextTick(() => {
    renderFlow()
    renderService()
    renderActivity()
    onResize()
  })
}

async function load() {
  loading.value = true
  try {
    report.value = await reportApi.yearly(year.value)
    years.value = report.value.available_years
    renderCharts()
  } finally {
    loading.value = false
  }
}

function formatTime(t?: string) {
  return t ? t.replace('T', ' ').slice(0, 16) : ''
}

function speakNarrative() {
  if (!report.value) return
  if (!('speechSynthesis' in window)) {
    ElMessage.warning('当前浏览器不支持语音朗读，请使用 Chrome 或 Edge')
    return
  }
  speechSynthesis.cancel()
  const u = new SpeechSynthesisUtterance(report.value.narrative)
  u.lang = 'zh-CN'
  u.rate = 0.9
  u.onend = () => { speaking.value = false }
  u.onerror = () => { speaking.value = false }
  speaking.value = true
  speechSynthesis.speak(u)
}

function stopSpeak() {
  speechSynthesis?.cancel?.()
  speaking.value = false
}

onMounted(() => {
  load()
  window.addEventListener('resize', onResize)
})
onUnmounted(() => {
  stopSpeak()
  disposeCharts()
  window.removeEventListener('resize', onResize)
})
</script>

<style scoped>
.annual-report { display: flex; flex-direction: column; gap: 16px; }
.report-head { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; }
.report-title { font-size: 20px; font-weight: 700; }
.report-sub { color: #909399; font-size: 13px; margin-top: 4px; }
.report-actions { display: flex; gap: 8px; align-items: center; }
.hero-card { border: none; background: var(--el-color-primary); color: #fff; }
.hero-card :deep(.el-card__body) { padding: 24px; }
.hero-top { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; flex-wrap: wrap; }
.hero-year { font-size: 14px; opacity: .9; }
.hero-name { font-size: 26px; font-weight: 800; margin: 6px 0 10px; }
.hero-badges { display: flex; gap: 8px; flex-wrap: wrap; }
.badge-tag { background: rgba(255, 255, 255, .18); border-color: rgba(255, 255, 255, .5); color: #fff; }
.hero-actions { display: flex; gap: 8px; }
.hero-stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin: 22px 0 16px; }
.hero-stat { background: rgba(255, 255, 255, .16); border-radius: 10px; padding: 12px; text-align: center; }
.hs-num { font-size: 26px; font-weight: 800; }
.hs-num.green { color: #d8ffd8; }
.hs-num.red { color: #ffe0b3; }
.hs-label { font-size: 12px; opacity: .9; margin-top: 2px; }
.narrative {
  background: rgba(255, 255, 255, .16); border-radius: 10px; padding: 14px 16px;
  line-height: 1.9; font-size: 15px;
}
.chart-card { margin-bottom: 16px; }
.chart { width: 100%; height: 300px; }
.chart-lg { height: 330px; }
.metric-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 12px; }
.metric { background: #f7f8fa; border-radius: 10px; padding: 16px 10px; text-align: center; }
.metric-num { font-size: 28px; font-weight: 800; color: var(--el-color-primary); }
.metric-label { font-size: 13px; color: #606266; margin-top: 4px; }
.report-foot { color: #909399; font-size: 12px; text-align: center; padding: 4px 0 10px; }

@media (max-width: 768px) {
  .hero-name { font-size: 21px; }
  .hero-stats { grid-template-columns: repeat(2, 1fr); }
  .hero-actions { width: 100%; }
  .hero-actions :deep(.el-button) { flex: 1; }
  .chart { height: 260px; }
  .chart-lg { height: 280px; }
  .report-actions { width: 100%; }
  .report-actions :deep(.el-select) { flex: 1; }
}
</style>

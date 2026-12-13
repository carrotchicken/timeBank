<template>
  <div class="care-page">
    <!-- 打卡主卡片（适老化：大按钮、大字号） -->
    <el-card shadow="never" class="checkin-card" :class="{ done: status.checked_today }">
      <div class="card-head">
        <span class="title">独居关怀 · 每日报平安</span>
        <el-switch v-model="enabled" active-text="已开启" inactive-text="未开启" @change="onToggle" />
      </div>

      <div class="checkin-body">
        <template v-if="status.checked_today">
          <div class="done-icon">✅</div>
          <div class="done-text">今天已报平安</div>
          <div class="done-time">打卡时间：{{ fmt(status.last_checkin_at) }}</div>
        </template>
        <template v-else>
          <el-button type="success" class="big-btn" :disabled="!enabled" @click="onCheckin">
            今日平安
          </el-button>
          <div class="hint-text">
            {{ enabled ? '每天点一下，让社区知道您一切安好' : '请先打开右上角开关，开启每日关怀打卡' }}
          </div>
        </template>
      </div>

      <div class="stat-row">
        <div class="stat">
          <div class="num">{{ status.checkin_streak }}</div>
          <div class="lbl">连续打卡（天）</div>
        </div>
        <div class="stat">
          <div class="num">{{ status.total_checkins }}</div>
          <div class="lbl">累计打卡（次）</div>
        </div>
        <div class="stat">
          <div class="num" :class="{ warn: status.silent_days > 0 }">{{ status.silent_days }}</div>
          <div class="lbl">已静默（天）</div>
        </div>
      </div>
    </el-card>

    <!-- 已达预警线提示 -->
    <el-alert v-if="status.at_risk" type="error" :closable="false" show-icon class="risk-alert"
      title="社区已收到您的关怀提醒"
      :description="`您已连续 ${status.silent_days} 天未打卡，社区工作人员会尽快与您联系；如果一切安好，请点击上方「今日平安」。`" />

    <!-- 关怀设置 -->
    <el-card shadow="never">
      <template #header><span>关怀设置</span></template>
      <el-form label-width="200px">
        <el-form-item label="连续几天未打卡提醒社区">
          <el-select v-model="warnDays" style="width: 140px" @change="onSaveDays">
            <el-option v-for="d in [1, 2, 3, 4, 5, 6, 7]" :key="d" :label="`${d} 天`" :value="d" />
          </el-select>
        </el-form-item>
        <el-form-item label="功能说明">
          <div class="desc">
            开启后，社区会关注您的打卡情况：连续 <b>{{ warnDays }}</b> 天没有报平安，
            系统会自动提醒社区工作人员电话或上门关怀。<br>
            每天只需点一下「今日平安」按钮，<b>不用打字、不用填内容</b>。
          </div>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 紧急信息（一键呼救时自动发送给赶来救助的志愿者） -->
    <el-card shadow="never">
      <template #header><span>紧急信息（一键呼救时提供给救助志愿者）</span></template>
      <el-descriptions :column="1" border size="small">
        <el-descriptions-item label="家庭住址">{{ profile?.address || '未填写' }}</el-descriptions-item>
        <el-descriptions-item label="紧急联系人">{{ profile?.emergency_contact || '未设置' }}</el-descriptions-item>
        <el-descriptions-item label="患病 / 用药">{{ profile?.medical_note || '未填写' }}</el-descriptions-item>
      </el-descriptions>
      <el-alert v-if="profile && (!profile.emergency_contact_name || !profile.emergency_contact_phone)"
        type="warning" :closable="false" show-icon class="risk-alert"
        title="还没有设置紧急联系人"
        description="一键呼救时社区需要联系您的家人，请点击下方按钮完善个人资料。" />
      <div class="info-actions">
        <el-button type="primary" @click="openProfile">打开个人资料完善</el-button>
        <span class="hint">遇到紧急情况，点击右下角红色「一键呼救」按钮，这些信息会自动发给志愿者</span>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { careApi, userApi } from '@/api/modules'
import type { CareStatus, UserProfile } from '@/api/types'

const status = ref<CareStatus>({
  enabled: false, warn_days: 2, checked_today: false,
  checkin_streak: 0, total_checkins: 0, silent_days: 0, at_risk: false,
})
const enabled = ref(false)
const warnDays = ref(2)

// 紧急信息（在右上角头像 → 个人资料侧边栏维护）
const profile = ref<UserProfile | null>(null)

async function loadProfile() {
  profile.value = await userApi.profile()
}

function openProfile() {
  window.dispatchEvent(new CustomEvent('tb-open-profile'))
}

function fmt(t?: string | null) {
  return t ? t.replace('T', ' ').slice(0, 16) : '—'
}

async function load() {
  status.value = await careApi.status()
  enabled.value = status.value.enabled
  warnDays.value = status.value.warn_days
}

async function onCheckin() {
  const res = await careApi.checkin()
  if (!res.ok) {
    ElMessage.info(res.message)
  } else {
    ElMessage.success(res.message)
  }
  status.value = res
  enabled.value = res.enabled
}

async function onToggle(val: boolean) {
  status.value = await careApi.settings({ enabled: val, warn_days: warnDays.value })
  ElMessage.success(val ? '已开启关怀打卡，请每天记得报平安' : '已关闭关怀打卡')
}

async function onSaveDays(val: number) {
  status.value = await careApi.settings({ enabled: enabled.value, warn_days: val })
  ElMessage.success(`已设置：连续 ${val} 天未打卡将提醒社区`)
}

onMounted(() => {
  load()
  loadProfile()
})
</script>

<style scoped>
.care-page { display: flex; flex-direction: column; gap: 16px; max-width: 760px; }
.checkin-card { border: 2px solid #e4e7ed; }
.checkin-card.done { border-color: #67c23a; background: #f0f9eb; }
.card-head { display: flex; justify-content: space-between; align-items: center; }
.title { font-size: 20px; font-weight: 700; color: #303133; }
.checkin-body { text-align: center; padding: 28px 0 20px; }
.big-btn {
  width: 240px; height: 240px; border-radius: 50%;
  font-size: 40px; font-weight: 800; letter-spacing: 4px;
  box-shadow: 0 8px 24px rgba(103, 194, 58, .35);
}
.big-btn.is-disabled { box-shadow: none; }
.hint-text { margin-top: 16px; color: #909399; font-size: 15px; }
.done-icon { font-size: 64px; }
.done-text { font-size: 28px; font-weight: 700; color: #67c23a; margin-top: 8px; }
.done-time { color: #909399; margin-top: 8px; }
.stat-row { display: flex; justify-content: space-around; padding-top: 16px; border-top: 1px dashed #ebeef5; }
.stat { text-align: center; }
.stat .num { font-size: 28px; font-weight: 700; color: var(--el-color-primary); }
.stat .num.warn { color: #e6a23c; }
.stat .lbl { color: #909399; font-size: 13px; margin-top: 4px; }
.risk-alert { border-radius: 8px; }
.desc { color: #606266; line-height: 1.8; }
.hint { color: #909399; font-size: 13px; margin-left: 12px; }
.info-actions { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-top: 12px; }
</style>

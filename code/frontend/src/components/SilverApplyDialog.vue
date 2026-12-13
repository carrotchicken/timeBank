<template>
  <el-dialog v-model="visible" title="银龄志愿者资格" width="680px" top="5vh" class="silver-dialog">
    <div v-loading="loading" class="silver-body">
      <template v-if="data">
        <!-- 已通过：展示资格卡 -->
        <template v-if="qual && qual.status === 'approved'">
          <el-result icon="success" title="您已取得银龄志愿者资格">
            <template #sub-title>
              <div class="qual-summary">
                <div>能力等级：<el-tag type="success" effect="dark">{{ qual.level }} 级</el-tag></div>
                <div>有效期至：<b>{{ qual.valid_until }}</b>（到期前请重新评估）</div>
                <div>可接服务：{{ qual.allowed_categories.join('、') }}</div>
                <div>单次最长：{{ qual.max_hours }} 小时，服务时段 08:00–18:00</div>
                <div>评估得分：{{ qual.score }} / 16</div>
              </div>
            </template>
          </el-result>
          <el-alert type="info" :closable="false" show-icon
            title="接单说明"
            description="您可以在「服务互助」中申请符合等级要求的服务；医疗陪护、重体力家政不在银龄志愿者可接范围内。活动志愿岗不受此限制。" />
        </template>

        <!-- 审核中 -->
        <template v-else-if="qual && qual.status === 'pending'">
          <el-result icon="info" title="申请已提交，等待管理员审核">
            <template #sub-title>
              评估得分 {{ qual.score }} 分（建议 {{ qual.level }} 级），申请时间 {{ fmt(qual.applied_at) }}
            </template>
          </el-result>
        </template>

        <!-- 已暂停 -->
        <template v-else-if="qual && qual.status === 'suspended'">
          <el-result icon="warning" title="资格已被暂停">
            <template #sub-title>
              <div>暂停原因：{{ qual.suspended_reason || '—' }}</div>
              <div>如需恢复，请联系社区管理员。</div>
            </template>
          </el-result>
        </template>

        <!-- 驳回/过期：展示原因 + 重新申请 -->
        <template v-else>
          <el-alert v-if="qual && qual.status === 'rejected'" type="error" :closable="false" show-icon class="tip"
            :title="`上次申请未通过：${qual.review_note || '—'}`" description="您可以根据自身情况重新评估后再次提交。" />
          <el-alert v-if="qual && qual.status === 'expired'" type="warning" :closable="false" show-icon class="tip"
            title="资格已过期" description="资格有效期为 6 个月，请重新评估后提交申请。" />

          <!-- 不满足申请前置条件 -->
          <template v-if="!data.can_apply">
            <el-alert type="warning" :closable="false" show-icon class="tip"
              :title="data.role !== 'elder' ? '当前角色无需申请' : '暂不能申请'" :description="data.apply_reason" />
            <div v-if="data.role === 'elder'" class="actions">
              <el-button type="primary" @click="goProfile">去完善个人资料</el-button>
            </div>
          </template>

          <!-- 申请表单 -->
          <template v-else>
            <el-alert type="info" :closable="false" class="tip"
              title="银龄志愿者准入标准"
              :description="`60–69 岁可申请（按能力分级）；70–79 岁最高 B 级；80 岁及以上不开放接单资格，可参加社区活动志愿岗。资格有效期 ${data.age_rules.valid_months} 个月。`" />

            <div class="section-title">一、能力自评（8 题，每题 2/1/0 分）</div>
            <div v-for="(q, idx) in data.questions" :key="q.key" class="question">
              <div class="q-head">
                <span class="q-no">{{ idx + 1 }}</span>
                <el-tag size="small" effect="plain">{{ q.dimension }}</el-tag>
                <span class="q-text">{{ q.text }}</span>
              </div>
              <el-radio-group v-model="answers[q.key]" class="q-options">
                <el-radio v-for="opt in data.score_options" :key="opt.value" :value="opt.value" border>
                  {{ opt.label }}
                </el-radio>
              </el-radio-group>
            </div>

            <div class="section-title">二、健康情况确认</div>
            <el-alert type="warning" :closable="false" show-icon
              title="如存在以下任一情况，请暂缓申请，待身体恢复后再评估" />
            <el-checkbox-group v-model="exclusions" class="exclusion-list">
              <el-checkbox v-for="e in data.exclusions" :key="e.key" :value="e.key" class="exclusion">
                {{ e.label }}
              </el-checkbox>
            </el-checkbox-group>

            <div class="section-title">三、知情同意</div>
            <el-checkbox v-model="consent" class="consent">
              我已了解银龄志愿服务的风险与责任，本人自愿参加，并已与紧急联系人沟通确认；服务过程中如感身体不适会立即停止并求助。
            </el-checkbox>

            <div class="preview-card">
              <span>当前评估：</span>
              <b>{{ answeredCount }}/8 题</b>
              <span class="sep">｜</span>
              <span>得分 <b>{{ score }}</b> / 16</span>
              <span class="sep">｜</span>
              <span v-if="suggestedLevel">预计等级 <el-tag type="success">{{ suggestedLevel }} 级</el-tag></span>
              <span v-else-if="answeredCount === 8" class="low">未达到最低要求（6 分）</span>
              <span v-else class="hint">请完成全部题目</span>
            </div>
          </template>
        </template>
      </template>

      <el-empty v-else-if="!loading" description="暂无资格信息" />
    </div>

    <template #footer>
      <el-button @click="visible = false">关闭</el-button>
      <el-button v-if="showApplyButton" type="primary" :loading="submitting"
        :disabled="!canSubmit" @click="onSubmit">
        提交申请
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
/**
 * 银龄志愿者资格申请 / 状态查看
 * - 老人完成 8 题能力自评 + 健康排除项确认 + 知情同意后提交，等待管理员审核；
 * - 管理员审核通过后按等级开放相应服务类型（服务端强制校验）。
 */
import { computed, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { volunteerApi } from '@/api/modules'
import type { SilverMine } from '@/api/types'

const props = defineProps<{ modelValue: boolean }>()
const emit = defineEmits<{ (e: 'update:modelValue', v: boolean): void }>()
const visible = computed({
  get: () => props.modelValue,
  set: (v: boolean) => emit('update:modelValue', v),
})

const loading = ref(false)
const submitting = ref(false)
const data = ref<SilverMine | null>(null)
const answers = reactive<Record<string, number | null>>({})
const exclusions = ref<string[]>([])
const consent = ref(false)

const qual = computed(() => data.value?.qualification || null)

const answeredCount = computed(() =>
  (data.value?.questions || []).filter(q => answers[q.key] !== null && answers[q.key] !== undefined).length)

const score = computed(() =>
  (data.value?.questions || []).reduce((sum, q) => sum + Number(answers[q.key] || 0), 0))

const suggestedLevel = computed(() => {
  if (!data.value || answeredCount.value < 8) return ''
  const rules = data.value.level_rules
  const s = score.value
  if (s >= rules.A.min_score) return 'A'
  if (s >= rules.B.min_score) return 'B'
  if (s >= rules.C.min_score) return 'C'
  return ''
})

const isElder = computed(() => data.value?.role === 'elder')
const showApplyButton = computed(() =>
  !!data.value && isElder.value && data.value.can_apply && (!qual.value ||
    ['rejected', 'expired'].includes(qual.value.status)))

const canSubmit = computed(() =>
  showApplyButton.value && answeredCount.value === 8 && exclusions.value.length === 0 && consent.value)

function fmt(t?: string | null) {
  return t ? t.replace('T', ' ').slice(0, 16) : '—'
}

function resetForm() {
  answers && Object.keys(answers).forEach(k => delete answers[k])
  if (data.value) {
    data.value.questions.forEach(q => { answers[q.key] = null })
  }
  exclusions.value = []
  consent.value = false
}

async function load() {
  loading.value = true
  try {
    data.value = await volunteerApi.mine()
    resetForm()
  } finally {
    loading.value = false
  }
}

watch(() => props.modelValue, (v) => { if (v) load() })

function goProfile() {
  visible.value = false
  window.dispatchEvent(new CustomEvent('tb-open-profile'))
}

async function onSubmit() {
  if (!data.value) return
  if (exclusions.value.length) {
    ElMessage.warning('存在健康排除项，暂不符合申请条件')
    return
  }
  if (!consent.value) {
    ElMessage.warning('请先阅读并勾选知情同意')
    return
  }
  const payload: Record<string, number> = {}
  for (const q of data.value.questions) payload[q.key] = Number(answers[q.key])
  submitting.value = true
  try {
    const res = await volunteerApi.apply({ answers: payload, exclusions: exclusions.value, consent: true })
    ElMessage.success(res.message)
    await load()
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped>
.silver-body { max-height: 64vh; overflow-y: auto; padding-right: 4px; }
.tip { margin-bottom: 12px; }
.qual-summary { display: flex; flex-direction: column; gap: 6px; font-size: 14px; color: #606266; }
.section-title { font-size: 15px; font-weight: 800; color: #303133; margin: 16px 0 8px; }
.question { padding: 10px 0; border-bottom: 1px dashed #ebeef5; }
.q-head { display: flex; align-items: center; gap: 8px; font-size: 15px; }
.q-no {
  width: 22px; height: 22px; border-radius: 50%; background: var(--el-color-primary);
  color: #fff; font-size: 12px; display: inline-flex; align-items: center; justify-content: center;
  flex-shrink: 0;
}
.q-text { color: #303133; }
.q-options { margin-top: 8px; display: flex; flex-wrap: wrap; gap: 8px; }
.q-options :deep(.el-radio) { margin-right: 0; border-radius: 8px; }
.exclusion-list { display: flex; flex-direction: column; gap: 6px; margin-top: 8px; }
.exclusion { white-space: normal; height: auto; }
.consent { white-space: normal; height: auto; line-height: 1.6; margin-top: 4px; }
.preview-card {
  margin-top: 14px; background: #f7f9fc; border: 1px dashed #dcdfe6; border-radius: 8px;
  padding: 10px 14px; font-size: 14px; color: #606266;
}
.preview-card b { color: #303133; }
.sep { margin: 0 8px; color: #c0c4cc; }
.low { color: #f56c6c; font-weight: 600; }
.hint { color: #909399; }
.actions { margin-top: 12px; }
</style>

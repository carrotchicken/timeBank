<template>
  <el-dialog :model-value="modelValue" title="向好友借时间分" width="500px"
    @update:model-value="$emit('update:modelValue', $event)">
    <el-alert type="info" :closable="false" show-icon class="tip"
      title="时间分只能在好友之间借还"
      description="还没有好友？到「好友消息 → 添加好友」搜索对方账号，加为好友后再来借。" />

    <el-form label-width="100px" class="form">
      <el-form-item label="出借好友">
        <el-select v-model="form.lender_id" placeholder="选择一位好友" style="width: 100%">
          <el-option v-for="f in friends" :key="f.id"
            :label="`${f.real_name}（${f.username}）`" :value="f.id" />
        </el-select>
      </el-form-item>
      <el-form-item label="借取金额">
        <el-input-number v-model="form.amount" :min="10" :step="10" :precision="0" />
        <span class="hint">时间分（1 小时服务 = 60 分）</span>
      </el-form-item>
      <el-form-item label="借款用途">
        <el-input v-model="form.purpose" placeholder="如：发布陪诊需求（选填）" maxlength="50" />
      </el-form-item>
      <el-form-item label="偿还日期">
        <el-date-picker v-model="form.repay_date" type="date" value-format="YYYY-MM-DD"
          placeholder="约定什么时候还" :disabled-date="disabledDate" style="width: 100%" />
      </el-form-item>
      <el-form-item label="偿还方式">
        <el-radio-group v-model="form.repay_method">
          <el-radio value="coin">用时间分偿还</el-radio>
          <el-radio value="other">自行协商其他方式</el-radio>
        </el-radio-group>
      </el-form-item>
      <el-form-item v-if="form.repay_method === 'other'" label="方式说明">
        <el-input v-model="form.repay_note" placeholder="如：下次帮忙做一次家务抵扣" maxlength="50" />
      </el-form-item>
    </el-form>

    <template #footer>
      <el-button @click="$emit('update:modelValue', false)">取消</el-button>
      <el-button type="primary" :loading="submitting" @click="onSubmit">发送借分申请</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { friendApi, loanApi } from '@/api/modules'
import type { FriendItem } from '@/api/types'

const props = defineProps<{ modelValue: boolean; presetLender?: number | null }>()
const emit = defineEmits<{
  (e: 'update:modelValue', v: boolean): void
  (e: 'done'): void
}>()

const friends = ref<FriendItem[]>([])
const submitting = ref(false)
const form = reactive({
  lender_id: undefined as number | undefined,
  amount: 5,
  purpose: '',
  repay_date: '',
  repay_method: 'coin',
  repay_note: '',
})

function disabledDate(d: Date) {
  return d.getTime() < Date.now() - 86400000
}

/** 默认偿还日期：两周后 */
function defaultRepayDate() {
  const d = new Date(Date.now() + 14 * 86400000)
  return d.toISOString().slice(0, 10)
}

watch(() => props.modelValue, async (visible) => {
  if (!visible) return
  friends.value = await friendApi.friends()
  form.repay_date = defaultRepayDate()
  form.amount = 60
  form.purpose = ''
  form.repay_note = ''
  form.repay_method = 'coin'
  form.lender_id = props.presetLender && friends.value.some(f => f.id === props.presetLender)
    ? props.presetLender
    : friends.value[0]?.id
})

async function onSubmit() {
  if (!form.lender_id) {
    ElMessage.warning('请选择一位出借好友')
    return
  }
  if (!form.amount || form.amount <= 0) {
    ElMessage.warning('请填写借取金额')
    return
  }
  if (!form.repay_date) {
    ElMessage.warning('请选择偿还日期')
    return
  }
  if (form.repay_method === 'other' && !form.repay_note.trim()) {
    ElMessage.warning('选择"其他方式"时请填写方式说明')
    return
  }
  submitting.value = true
  try {
    await loanApi.create({
      lender_id: form.lender_id,
      amount: form.amount,
      purpose: form.purpose || undefined,
      repay_date: form.repay_date,
      repay_method: form.repay_method,
      repay_note: form.repay_method === 'other' ? form.repay_note : undefined,
    })
    ElMessage.success('借分申请已发送，等待好友同意')
    emit('update:modelValue', false)
    emit('done')
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped>
.tip { margin-bottom: 16px; }
.hint { color: #909399; font-size: 12px; margin-left: 8px; }
</style>

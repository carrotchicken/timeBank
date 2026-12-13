<template>
  <div class="admin-care">
    <el-card shadow="never" class="toolbar">
      <div class="row">
        <span class="tip">系统每天 09:00 自动扫描未打卡老人并生成预警；演示时可手动触发：</span>
        <el-button type="primary" :loading="scanning" @click="onScan">立即检查</el-button>
        <el-checkbox v-model="onlyAlone">只看重点关注老人</el-checkbox>
        <el-tag type="danger" effect="plain">重点关注老人（独居且≥60岁）：{{ aloneCount }} 人</el-tag>
      </div>
    </el-card>

    <!-- 待处理预警 -->
    <el-card shadow="never">
      <template #header>
        <span class="card-title">
          待处理预警
          <el-tag v-if="pendingList.length" type="danger" size="small" class="badge">{{ pendingList.length }}</el-tag>
        </span>
      </template>
      <el-table :data="filteredPending" stripe>
        <el-table-column label="老人" width="140">
          <template #default="{ row }">
            {{ row.user_name }}
            <el-tag v-if="row.key_focus" type="danger" effect="dark" size="small">重点关注</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="username" label="账号" width="110" />
        <el-table-column label="联系电话" width="150">
          <template #default="{ row }">{{ row.phone || '未登记' }}</template>
        </el-table-column>
        <el-table-column label="已静默" width="100">
          <template #default="{ row }">
            <el-tag type="danger" size="small">{{ row.silent_days }} 天</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="预警时间" width="170">
          <template #default="{ row }">{{ fmt(row.warn_time) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="160">
          <template #default="{ row }">
            <el-button type="primary" size="small" @click="openHandle(row)">填写关怀记录</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!pendingList.length" description="暂无待处理预警，社区一切平安 👍" />
    </el-card>

    <!-- 关怀台账 -->
    <el-card shadow="never">
      <template #header><span>关怀台账（已处理）</span></template>
      <el-table :data="filteredHandled" stripe>
        <el-table-column prop="user_name" label="老人" width="110" />
        <el-table-column label="静默时长" width="100">
          <template #default="{ row }">{{ row.silent_days }} 天</template>
        </el-table-column>
        <el-table-column prop="handle_note" label="关怀记录" min-width="260" show-overflow-tooltip />
        <el-table-column prop="handler_name" label="处理人" width="110" />
        <el-table-column label="处理时间" width="170">
          <template #default="{ row }">{{ fmt(row.handled_at) }}</template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!handledList.length" description="暂无关怀记录" />
    </el-card>

    <!-- 关怀老人名单 -->
    <el-card shadow="never">
      <template #header><span>关怀名单（已开启每日报平安的老人）</span></template>
      <el-table :data="filteredElders" stripe>
        <el-table-column prop="real_name" label="姓名" width="110" />
        <el-table-column prop="username" label="账号" width="110" />
        <el-table-column label="联系电话" width="150">
          <template #default="{ row }">{{ row.phone || '未登记' }}</template>
        </el-table-column>
        <el-table-column label="重点关注" width="110">
          <template #default="{ row }">
            <el-tag v-if="row.key_focus" type="danger" effect="dark" size="small">重点关注</el-tag>
            <span v-else class="tip">—</span>
          </template>
        </el-table-column>
        <el-table-column label="最近打卡" width="170">
          <template #default="{ row }">{{ fmt(row.last_checkin_at) }}</template>
        </el-table-column>
        <el-table-column label="连续打卡" width="100">
          <template #default="{ row }">{{ row.checkin_streak }} 天</template>
        </el-table-column>
        <el-table-column label="静默天数" width="100">
          <template #default="{ row }">
            <span :style="{ color: row.silent_days >= row.warn_days ? '#f56c6c' : '#606266', fontWeight: 600 }">
              {{ row.silent_days }} 天
            </span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.at_risk ? 'danger' : 'success'" size="small">
              {{ row.at_risk ? '需关注' : '正常' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="150">
          <template #default="{ row }">
            <el-tooltip content="演示用：把该老人的最后打卡时间回拨几天，便于现场展示预警效果" placement="top">
              <el-button size="small" text type="warning" @click="onSimulate(row)">模拟未打卡</el-button>
            </el-tooltip>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!elders.length" description="暂无老人开启关怀打卡" />
    </el-card>

    <!-- 关怀记录弹窗 -->
    <el-dialog v-model="handleVisible" title="填写关怀记录" width="540px">
      <p class="dlg-tip">
        为 <b>{{ current?.user_name }}</b>（静默 {{ current?.silent_days }} 天）登记本次关怀情况：
      </p>
      <el-input v-model="note" type="textarea" :rows="4" maxlength="200" show-word-limit
        placeholder="如：已电话联系本人，老人一切正常；已请邻居多留意，明日上午再回访" />
      <template #footer>
        <el-button @click="handleVisible = false">取消</el-button>
        <el-button type="primary" @click="onSubmitHandle">提交并标记已关怀</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { adminApi } from '@/api/modules'
import type { CareElderItem, CareWarningItem } from '@/api/types'

const warnings = ref<CareWarningItem[]>([])
const elders = ref<CareElderItem[]>([])
const scanning = ref(false)
const handleVisible = ref(false)
const current = ref<CareWarningItem | null>(null)
const note = ref('')

const pendingList = computed(() => warnings.value.filter(w => w.status === 'pending'))
const handledList = computed(() => warnings.value.filter(w => w.status === 'handled'))

// 重点关注筛选（只看独居老人）
const onlyAlone = ref(false)
const aloneCount = computed(() => elders.value.filter(e => e.key_focus).length)
const filteredPending = computed(() => onlyAlone.value ? pendingList.value.filter(w => w.key_focus) : pendingList.value)
const filteredHandled = computed(() => onlyAlone.value ? handledList.value.filter(w => w.key_focus) : handledList.value)
const filteredElders = computed(() => onlyAlone.value ? elders.value.filter(e => e.key_focus) : elders.value)

function fmt(t?: string | null) {
  return t ? t.replace('T', ' ').slice(0, 16) : '—'
}

async function load() {
  const [ws, es] = await Promise.all([adminApi.careWarnings(), adminApi.careElders()])
  warnings.value = ws
  elders.value = es
}

async function onScan() {
  scanning.value = true
  try {
    const res = await adminApi.scanCare()
    ElMessage.success(res.created ? `本次扫描生成 ${res.created} 条预警` : '扫描完成，没有新的预警')
    await load()
  } finally {
    scanning.value = false
  }
}

async function onSimulate(row: CareElderItem) {
  try {
    const { value } = await ElMessageBox.prompt(
      `把「${row.real_name}」的最后打卡时间回拨几天？（演示用，回拨后点「立即检查」即可看到预警）`,
      '模拟未打卡',
      { inputValue: '3', inputPattern: /^[1-7]$/, inputErrorMessage: '请输入 1-7 的整数' },
    )
    await adminApi.simulateSilence(row.user_id, Number(value))
    ElMessage.success(`已模拟 ${value} 天未打卡，点「立即检查」生成预警`)
    load()
  } catch { /* 取消 */ }
}

function openHandle(row: CareWarningItem) {
  current.value = row
  note.value = ''
  handleVisible.value = true
}

async function onSubmitHandle() {
  if (!note.value.trim() || note.value.trim().length < 2) {
    ElMessage.warning('请填写关怀情况（至少 2 个字）')
    return
  }
  await adminApi.handleCareWarning(current.value!.id, note.value.trim())
  ElMessage.success('已记录，该预警标记为已关怀')
  handleVisible.value = false
  load()
}

onMounted(load)
</script>

<style scoped>
.admin-care { display: flex; flex-direction: column; gap: 16px; }
.toolbar .row { display: flex; align-items: center; gap: 12px; }
.tip { color: #909399; font-size: 13px; }
.card-title { display: flex; align-items: center; gap: 8px; }
.badge { margin-left: 4px; }
.dlg-tip { margin-bottom: 12px; color: #606266; }
</style>

<template>
  <div>
    <el-card shadow="never" class="toolbar">
      <div class="row">
        <el-input v-model="keyword" placeholder="搜索姓名/用户名" clearable style="width: 220px" @keyup.enter="load" @clear="load" />
        <el-checkbox v-model="onlyAlone" @change="onFilterChange">只看重点关注老人</el-checkbox>
        <el-tag type="danger" effect="plain" class="alone-tag">重点关注老人（独居且≥60岁）：{{ aloneTotal }} 人</el-tag>
        <el-button type="primary" @click="load">查询</el-button>
      </div>
    </el-card>
    <el-card shadow="never">
      <el-table :data="users" stripe>
        <el-table-column label="头像" width="70">
          <template #default="{ row }">
            <UserAvatar :user="row" :size="32" />
          </template>
        </el-table-column>
        <el-table-column prop="id" label="ID" width="70" />
        <el-table-column prop="username" label="用户名" width="120" />
        <el-table-column prop="real_name" label="姓名" width="110" />
        <el-table-column prop="phone" label="电话" width="140" />
        <el-table-column label="重点关注" width="110">
          <template #default="{ row }">
            <el-tag v-if="row.key_focus" type="danger" effect="dark" size="small">重点关注</el-tag>
            <span v-else class="hint">—</span>
          </template>
        </el-table-column>
        <el-table-column label="角色" width="100">
          <template #default="{ row }">
            <el-tag :type="{ admin: 'danger', volunteer: 'success', elder: 'primary' }[row.role as string]">
              {{ { admin: '管理员', volunteer: '志愿者', elder: '老人' }[row.role as string] }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.status === 1 ? 'success' : 'danger'">
              {{ row.status === 1 ? '正常' : '已禁用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="240">
          <template #default="{ row }">
            <el-button v-if="row.role !== 'admin'" :type="row.status === 1 ? 'danger' : 'success'" size="small"
              @click="toggleStatus(row)">
              {{ row.status === 1 ? '禁用' : '启用' }}
            </el-button>
            <el-button v-if="row.role !== 'admin'" type="warning" size="small" @click="openAdjust(row)">
              补偿 / 纠错
            </el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-pagination v-model:current-page="page" :page-size="20" :total="total" layout="prev, pager, next"
        class="pager" @current-change="load" />
    </el-card>

    <el-dialog v-model="adjustVisible" :title="`时间分补偿 / 纠错 - ${currentUser?.real_name}`" width="460px">
      <el-alert type="warning" :closable="false" show-icon class="adjust-tip"
        title="该操作会全额计入该用户的时间银行流水"
        description="每笔补偿/纠错都会记录操作管理员、原因和变动后余额，用户本人可在「时间银行」中看到，请仅在系统故障补偿、纠纷处理等必要场景使用。" />
      <el-form label-width="90px" class="adjust-form">
        <el-form-item label="变动数额">
          <el-input-number v-model="adjustAmount" :step="10" :precision="0" />
          <span class="hint">正数为补发，负数为扣减</span>
        </el-form-item>
        <el-form-item label="原因（必填）">
          <el-input v-model="adjustRemark" placeholder="如：结算异常补偿、社区活动奖励" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="adjustVisible = false">取消</el-button>
        <el-button type="primary" @click="onAdjust">确认提交</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { adminApi } from '@/api/modules'
import type { User } from '@/api/types'
import UserAvatar from '@/components/UserAvatar.vue'

const users = ref<User[]>([])
const keyword = ref('')
const onlyAlone = ref(false)
const aloneTotal = ref(0)
const page = ref(1)
const total = ref(0)
const adjustVisible = ref(false)
const currentUser = ref<User | null>(null)
const adjustAmount = ref(60)
const adjustRemark = ref('')

async function load() {
  const data = await adminApi.users({
    keyword: keyword.value || undefined,
    key_focus: onlyAlone.value || undefined,
    page: page.value, size: 20,
  })
  users.value = data.items
  total.value = data.total
  aloneTotal.value = data.key_focus_total || 0
}

function onFilterChange() {
  page.value = 1
  load()
}

async function toggleStatus(row: User) {
  await ElMessageBox.confirm(
    row.status === 1 ? `确定禁用「${row.real_name}」？该用户将无法登录。` : `确定启用「${row.real_name}」？`,
    '状态变更', { type: 'warning' },
  )
  await adminApi.setUserStatus(row.id, row.status === 1 ? 0 : 1)
  ElMessage.success('操作成功')
  load()
}

function openAdjust(row: User) {
  currentUser.value = row
  adjustAmount.value = 60
  adjustRemark.value = ''
  adjustVisible.value = true
}

async function onAdjust() {
  if (!adjustAmount.value || !adjustRemark.value) {
    ElMessage.warning('请填写数额与原因')
    return
  }
  await adminApi.adjust(currentUser.value!.id, adjustAmount.value, adjustRemark.value)
  ElMessage.success('调整成功，流水已记录')
  adjustVisible.value = false
  load()
}

onMounted(load)
</script>

<style scoped>
.toolbar { margin-bottom: 16px; }
.toolbar .row { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.alone-tag { font-weight: 600; }
.hint { color: #909399; font-size: 13px; }
.row { display: flex; gap: 12px; }
.pager { margin-top: 16px; justify-content: flex-end; }
.hint { color: #909399; font-size: 12px; margin-left: 8px; }
.adjust-tip { margin-bottom: 16px; }
.adjust-form { margin-top: 4px; }
</style>

<template>
  <div>
    <!-- 使用统计 -->
    <el-row :gutter="16" class="stat-row">
      <el-col :xs="12" :sm="6">
        <el-card shadow="never" class="stat-card">
          <div class="stat-num">{{ stats.user_count }}</div>
          <div class="stat-label">使用 AI 的用户</div>
        </el-card>
      </el-col>
      <el-col :xs="12" :sm="6">
        <el-card shadow="never" class="stat-card">
          <div class="stat-num">{{ stats.conversation_count }}</div>
          <div class="stat-label">会话总数</div>
        </el-card>
      </el-col>
      <el-col :xs="12" :sm="6">
        <el-card shadow="never" class="stat-card">
          <div class="stat-num">{{ stats.message_count }}</div>
          <div class="stat-label">消息总数</div>
        </el-card>
      </el-col>
      <el-col :xs="12" :sm="6">
        <el-card shadow="never" class="stat-card">
          <div class="stat-num today">{{ stats.today_user_count }}</div>
          <div class="stat-label">今日使用人数 / {{ stats.today_message_count }} 条消息</div>
        </el-card>
      </el-col>
    </el-row>

    <el-card shadow="never">
      <el-alert type="info" :closable="false" show-icon class="tip"
        title="AI 使用记录仅用于社区服务管理与安全审计，请勿外泄居民对话内容" />
      <div class="toolbar-row">
        <el-input v-model="keyword" placeholder="搜索用户姓名 / 账号 / 会话标题" clearable
          style="width: 280px" @keyup.enter="onSearch" @clear="onSearch" />
        <el-select v-model="role" placeholder="全部角色" clearable style="width: 140px" @change="onSearch">
          <el-option label="老人" value="elder" />
          <el-option label="志愿者" value="volunteer" />
        </el-select>
        <el-button type="primary" @click="onSearch">查询</el-button>
        <el-button @click="load">刷新</el-button>
      </div>

      <el-table :data="list" stripe :header-cell-style="{ background: '#f5f7fa' }">
        <el-table-column label="用户" min-width="190">
          <template #default="{ row }">
            <div class="user-cell">
              <UserAvatar :user="row" :size="32" />
              <div>
                <div class="user-name">
                  {{ row.real_name }}
                  <el-tag size="small" :type="roleTagType(row.role)">{{ roleText(row.role) }}</el-tag>
                </div>
                <div class="user-sub">@{{ row.username }}</div>
              </div>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="title" label="会话标题" min-width="220" show-overflow-tooltip />
        <el-table-column prop="message_count" label="消息数" width="90" align="center" />
        <el-table-column label="创建时间" width="160">
          <template #default="{ row }">{{ fmt(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="最后使用" width="160">
          <template #default="{ row }">{{ fmt(row.updated_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="110" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" size="small" @click="openConversation(row)">查看记录</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!list.length" description="暂无 AI 使用记录" />
      <el-pagination v-model:current-page="page" :page-size="20" :total="total"
        layout="prev, pager, next" class="pager" @current-change="load" />
    </el-card>

    <!-- 聊天记录详情 -->
    <el-dialog v-model="detailVisible" width="720px" top="6vh" :title="current ? `${current.real_name} 的 AI 对话` : 'AI 对话'">
      <div v-if="current" class="detail-head">
        <UserAvatar :user="current" :size="40" />
        <div>
          <div class="detail-name">
            {{ current.real_name }}
            <el-tag size="small" :type="roleTagType(current.role)">{{ roleText(current.role) }}</el-tag>
            <span class="detail-sub">@{{ current.username }}</span>
          </div>
          <div class="detail-sub">
            会话：{{ current.title }} · 共 {{ messages.length }} 条消息
          </div>
        </div>
      </div>
      <el-scrollbar class="msg-scroll">
        <div v-for="m in messages" :key="m.id" class="msg" :class="m.role">
          <template v-if="m.role === 'assistant'">
            <div class="avatar ai">🤖</div>
            <div class="msg-body">
              <div class="bubble md" v-html="renderMarkdown(m.content)"></div>
              <div class="msg-time">{{ fmt(m.created_at) }}</div>
            </div>
          </template>
          <template v-else>
            <div class="msg-body user">
              <div class="bubble user-bubble">{{ m.content }}</div>
              <div class="msg-time">{{ fmt(m.created_at) }}</div>
            </div>
            <div class="avatar user-avatar-label">{{ current?.real_name?.slice(0, 1) }}</div>
          </template>
        </div>
        <el-empty v-if="!messages.length" description="该会话暂无消息" :image-size="60" />
      </el-scrollbar>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
/**
 * 管理端 · AI 使用记录
 * 查看所有用户与社区小助手的会话时间、会话标题与完整聊天内容（用于服务管理与安全审计）。
 */
import { onMounted, ref } from 'vue'
import { marked } from 'marked'
import DOMPurify from 'dompurify'
import { adminApi } from '@/api/modules'
import type { AdminAiConversation, AiMessage } from '@/api/types'
import UserAvatar from '@/components/UserAvatar.vue'

const stats = ref({
  user_count: 0, conversation_count: 0, message_count: 0,
  today_user_count: 0, today_message_count: 0,
})
const list = ref<AdminAiConversation[]>([])
const keyword = ref('')
const role = ref('')
const page = ref(1)
const total = ref(0)

const detailVisible = ref(false)
const current = ref<AdminAiConversation | null>(null)
const messages = ref<AiMessage[]>([])

function fmt(t?: string | null) {
  return t ? t.replace('T', ' ').slice(0, 16) : '—'
}
function roleText(r?: string | null) {
  return { admin: '管理员', volunteer: '志愿者', elder: '老人' }[r || ''] || r || '—'
}
function roleTagType(r?: string | null) {
  return ({ admin: 'danger', volunteer: 'success', elder: 'primary' } as Record<string, any>)[r || ''] || 'info'
}

async function load() {
  const data = await adminApi.aiConversations({
    keyword: keyword.value || undefined,
    role: role.value || undefined,
    page: page.value, size: 20,
  })
  list.value = data.items
  total.value = data.total
}

async function loadStats() {
  stats.value = await adminApi.aiStats()
}

function onSearch() {
  page.value = 1
  load()
}

async function openConversation(row: AdminAiConversation) {
  const res = await adminApi.aiConversationMessages(row.id)
  current.value = res.conversation
  messages.value = res.messages
  detailVisible.value = true
}

function renderMarkdown(text: string) {
  return DOMPurify.sanitize(marked.parse(text, { breaks: true, gfm: true }) as string)
}

onMounted(() => {
  load()
  loadStats()
})
</script>

<style scoped>
.stat-row { margin-bottom: 16px; }
.stat-card { text-align: center; }
.stat-num { font-size: 30px; font-weight: 800; color: #303133; }
.stat-num.today { color: var(--el-color-primary); }
.stat-label { color: #909399; font-size: 13px; margin-top: 4px; }
.tip { margin-bottom: 12px; }
.toolbar-row { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; margin-bottom: 12px; }
.user-cell { display: flex; align-items: center; gap: 8px; }
.user-name { font-weight: 600; display: flex; align-items: center; gap: 6px; }
.user-sub { color: #909399; font-size: 12px; }
.pager { margin-top: 12px; justify-content: flex-end; }
.detail-head { display: flex; align-items: center; gap: 10px; padding-bottom: 12px; border-bottom: 1px solid #f0f2f5; margin-bottom: 12px; }
.detail-name { display: flex; align-items: center; gap: 8px; font-weight: 700; }
.detail-sub { color: #909399; font-size: 12px; }
.msg-scroll { max-height: 58vh; padding: 4px 2px; }
.msg { display: flex; gap: 10px; margin-bottom: 14px; }
.msg.user { justify-content: flex-end; }
.avatar.ai {
  width: 34px; height: 34px; border-radius: 50%; background: #eaf3ff;
  display: flex; align-items: center; justify-content: center; font-size: 18px; flex-shrink: 0;
}
.user-avatar-label {
  width: 34px; height: 34px; border-radius: 50%; background: var(--el-color-primary);
  color: #fff; display: flex; align-items: center; justify-content: center;
  font-weight: 700; flex-shrink: 0;
}
.msg-body { max-width: 82%; }
.bubble { padding: 10px 14px; border-radius: 10px; line-height: 1.7; font-size: 14.5px; word-break: break-word; }
.msg.assistant .bubble { background: #f7f9fc; border: 1px solid #edf1f7; }
.user-bubble { background: var(--el-color-primary); color: #fff; }
.msg-time { font-size: 11px; color: #c0c4cc; margin-top: 4px; }
.msg.user .msg-time { text-align: right; }
.bubble.md :deep(p) { margin: 0 0 8px; }
.bubble.md :deep(p:last-child) { margin-bottom: 0; }
.bubble.md :deep(ul), .bubble.md :deep(ol) { padding-left: 20px; margin: 6px 0; }
.bubble.md :deep(code) { background: #eef1f5; border-radius: 4px; padding: 1px 5px; }
.bubble.md :deep(strong) { color: #1f2d3d; }
</style>

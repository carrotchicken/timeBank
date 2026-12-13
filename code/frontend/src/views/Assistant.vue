<template>
  <div class="assistant-page">
    <!-- 移动端遮罩 -->
    <div v-if="sidebarOpen" class="side-mask" @click="sidebarOpen = false"></div>

    <!-- 左侧：会话列表 -->
    <aside class="chat-side" :class="{ open: sidebarOpen }">
      <div class="side-head">
        <div class="brand">
          <span class="brand-icon">🤖</span>
          <div>
            <div class="b1">社区小助手</div>
            <div class="b2">AI 智能问答</div>
          </div>
        </div>
        <el-button type="primary" class="new-btn" @click="newChat">＋ 新对话</el-button>
      </div>

      <div class="conv-list">
        <template v-if="groupedConversations.length">
          <div v-for="group in groupedConversations" :key="group.label" class="conv-group">
            <div class="group-label">{{ group.label }}</div>
            <div v-for="c in group.items" :key="c.id" class="conv-item"
              :class="{ active: c.id === activeId }" @click="openConversation(c)">
              <span class="conv-title">{{ c.title }}</span>
              <span class="conv-actions" @click.stop>
                <el-button text size="small" @click="renameConversation(c)" title="重命名">✎</el-button>
                <el-button text size="small" @click="removeConversation(c)" title="删除">🗑</el-button>
              </span>
            </div>
          </div>
        </template>
        <div v-else class="conv-empty">还没有对话，点「新对话」开始吧</div>
      </div>

      <div class="side-foot">
        <el-avatar :size="32" class="foot-avatar">{{ userStore.user?.real_name?.slice(-2) }}</el-avatar>
        <span class="foot-name">{{ userStore.user?.real_name }}</span>
        <el-tag size="small" effect="plain">{{ roleText }}</el-tag>
      </div>
    </aside>

    <!-- 右侧：对话区 -->
    <section class="chat-main">
      <div class="chat-top">
        <el-button class="menu-btn" text @click="sidebarOpen = true">☰</el-button>
        <div class="chat-title">{{ activeConversation?.title || '社区小助手' }}</div>
        <el-radio-group v-model="fontMode" size="small" class="font-toggle">
          <el-radio-button value="normal">标准字</el-radio-button>
          <el-radio-button value="large">大字</el-radio-button>
        </el-radio-group>
      </div>

      <div ref="scrollRef" class="chat-scroll" :class="{ large: fontMode === 'large' }">
        <!-- 欢迎页 -->
        <div v-if="!messages.length" class="welcome">
          <div class="welcome-icon">🤖</div>
          <div class="welcome-title">您好，{{ userStore.user?.real_name }}！我是社区小助手</div>
          <div class="welcome-sub">社区里的事，问我就行：怎么赚时间分、怎么报名活动、怎么报平安……</div>
          <div class="suggest-grid">
            <div v-for="q in suggestions" :key="q.text" class="suggest-card" @click="ask(q.text)">
              <span class="s-icon">{{ q.icon }}</span>
              <span class="s-text">{{ q.text }}</span>
            </div>
          </div>
        </div>

        <!-- 消息列表 -->
        <div v-for="(m, idx) in messages" :key="m.id ?? ('tmp-' + idx)" class="msg" :class="m.role">
          <template v-if="m.role === 'assistant'">
            <div class="avatar ai">🤖</div>
            <div class="msg-body">
              <div class="bubble md" v-html="m.content ? renderMarkdown(m.content) : '正在思考…'"></div>
              <div class="msg-actions" v-if="!streaming || idx !== messages.length - 1">
                <el-button text size="small" @click="copyText(m.content)">复制</el-button>
                <el-button text size="small" @click="speak(m.content)">🔊 朗读</el-button>
                <el-button v-if="idx === messages.length - 1 && !streaming" text size="small"
                  @click="regenerate">↻ 重新生成</el-button>
              </div>
            </div>
          </template>
          <template v-else>
            <div class="bubble user-bubble">{{ m.content }}</div>
          </template>
        </div>
      </div>

      <!-- 输入区 -->
      <div class="composer">
        <div class="composer-box">
          <el-button class="mic-btn" text :class="{ recording }" @click="toggleVoice"
            :title="micTitle">{{ recording ? '⏺' : '🎤' }}</el-button>
          <el-input v-model="input" type="textarea" :autosize="{ minRows: 1, maxRows: 5 }" resize="none"
            class="composer-input" placeholder="请输入您的问题，比如：怎么赚时间分？"
            @keydown.enter.exact.prevent="onSend" />
          <el-button v-if="streaming" class="send-btn" type="danger" @click="stop">■ 停止</el-button>
          <el-button v-else class="send-btn" type="primary" :disabled="!input.trim()" @click="onSend">
            发送
          </el-button>
        </div>
        <div class="composer-tip">
          AI 回答仅供参考；紧急情况请拨打 120 或使用「一键呼救」。按 Enter 发送，Shift + Enter 换行。
        </div>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
/**
 * AI 智能助手（社区小助手）
 * - 仿主流 AI 应用：左侧历史会话 + 右侧流式对话 + 常用问题快捷卡片
 * - 面向中老年：大字模式、语音输入、朗读回复、简短分步骤回答
 * - 后端转接 DeepSeek，API Key 不暴露给前端
 */
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { marked } from 'marked'
import DOMPurify from 'dompurify'
import { aiApi } from '@/api/modules'
import type { AiConversation, AiMessage } from '@/api/types'
import { useUserStore } from '@/stores/user'

const userStore = useUserStore()

const suggestions = [
  { icon: '💰', text: '怎么赚时间分？' },
  { icon: '🚩', text: '怎么报名社区活动？' },
  { icon: '🤝', text: '怎么向好友借时间分？' },
  { icon: '🆘', text: '一键呼救怎么用？' },
  { icon: '♿', text: '怎么预约轮椅？' },
  { icon: '⏰', text: '平安打卡怎么设置？' },
]

const roleText = computed(() => {
  switch (userStore.user?.role) {
    case 'admin': return '管理员'
    case 'volunteer': return '志愿者'
    default: return '老人'
  }
})

// ---------- 会话 ----------
const conversations = ref<AiConversation[]>([])
const activeId = ref<number | null>(null)
const messages = ref<AiMessage[]>([])
const sidebarOpen = ref(false)

const activeConversation = computed(() => conversations.value.find(c => c.id === activeId.value) || null)

const groupedConversations = computed(() => {
  const groups: { label: string; items: AiConversation[] }[] = []
  const today = new Date(); today.setHours(0, 0, 0, 0)
  const yesterday = new Date(today); yesterday.setDate(today.getDate() - 1)
  const buckets: Record<string, AiConversation[]> = { 今天: [], 昨天: [], 更早: [] }
  for (const c of conversations.value) {
    const t = new Date(c.updated_at || c.created_at || '')
    if (t >= today) buckets['今天'].push(c)
    else if (t >= yesterday) buckets['昨天'].push(c)
    else buckets['更早'].push(c)
  }
  for (const label of ['今天', '昨天', '更早']) {
    if (buckets[label].length) groups.push({ label, items: buckets[label] })
  }
  return groups
})

async function loadConversations() {
  conversations.value = await aiApi.conversations()
}

function newChat() {
  stop()
  activeId.value = null
  messages.value = []
  sidebarOpen.value = false
}

async function openConversation(c: AiConversation) {
  if (activeId.value === c.id && messages.value.length) { sidebarOpen.value = false; return }
  stop()
  activeId.value = c.id
  messages.value = await aiApi.messages(c.id)
  sidebarOpen.value = false
  scrollToBottom()
}

async function renameConversation(c: AiConversation) {
  try {
    const { value } = await ElMessageBox.prompt('请输入新的会话名称', '重命名会话', {
      inputValue: c.title, confirmButtonText: '保存', cancelButtonText: '取消',
      inputValidator: (v: string) => (v && v.trim().length > 0) || '名称不能为空',
    })
    await aiApi.rename(c.id, value.trim())
    await loadConversations()
  } catch { /* 取消 */ }
}

async function removeConversation(c: AiConversation) {
  try {
    await ElMessageBox.confirm(`确定删除会话「${c.title}」吗？删除后无法恢复。`, '删除会话', { type: 'warning' })
  } catch { return }
  await aiApi.remove(c.id)
  conversations.value = conversations.value.filter(x => x.id !== c.id)
  if (activeId.value === c.id) newChat()
  ElMessage.success('会话已删除')
}

// ---------- 流式对话 ----------
const input = ref('')
const streaming = ref(false)
let abortCtrl: AbortController | null = null
let aborted = false
const scrollRef = ref<HTMLDivElement>()

function scrollToBottom() {
  nextTick(() => {
    const el = scrollRef.value
    if (el) el.scrollTop = el.scrollHeight
  })
}

function ask(text: string) {
  input.value = text
  onSend()
}

async function onSend() {
  const text = input.value.trim()
  if (!text || streaming.value) return
  input.value = ''
  await sendMessage(text, false)
}

async function sendMessage(text: string, regenerate: boolean) {
  let convId = activeId.value
  if (!convId) {
    const c = await aiApi.create()
    conversations.value.unshift(c)
    activeId.value = c.id
    convId = c.id
  }

  if (!regenerate) {
    messages.value.push({ id: -Date.now(), role: 'user', content: text })
  }
  messages.value.push({ id: -(Date.now() + 1), role: 'assistant', content: '' })
  // 重要：必须通过响应式数组取回代理对象再更新，直接改原始对象 Vue 追踪不到，
  // 会导致流式内容在结束时才一次性显示（类似普通聊天）。
  const assistant = messages.value[messages.value.length - 1]
  streaming.value = true
  aborted = false
  abortCtrl = new AbortController()
  scrollToBottom()

  try {
    const token = localStorage.getItem('token') || ''
    const res = await fetch(`/api/ai/conversations/${convId}/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
      body: JSON.stringify({ content: text, regenerate }),
      signal: abortCtrl.signal,
    })
    if (!res.ok) {
      const err = await res.json().catch(() => ({}))
      assistant.content = `（${err.detail || '请求失败，请稍后再试'}）`
      return
    }
    const reader = res.body?.getReader()
    if (!reader) throw new Error('no stream')
    const decoder = new TextDecoder('utf-8')
    let buffer = ''
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const parts = buffer.split('\n\n')
      buffer = parts.pop() || ''
      for (const part of parts) {
        const line = part.split('\n').find(l => l.startsWith('data:'))
        if (!line) continue
        const payload = line.slice(5).trim()
        if (payload === '[DONE]') continue
        try {
          const chunk = JSON.parse(payload)
          if (chunk.content) {
            assistant.content += chunk.content
            scrollToBottom()
          }
        } catch { /* 忽略不完整片段 */ }
      }
    }
  } catch (e: any) {
    if (e?.name !== 'AbortError') {
      assistant.content += '\n\n（网络连接中断，请稍后重试）'
    }
  } finally {
    streaming.value = false
    abortCtrl = null
    if (!aborted) {
      // 与后端同步一次，拿到正式的消息 id 与保存结果
      try {
        messages.value = await aiApi.messages(convId)
        await loadConversations()
      } catch { /* 忽略同步失败 */ }
      scrollToBottom()
    }
  }
}

function stop() {
  aborted = true
  abortCtrl?.abort()
  streaming.value = false
}

async function regenerate() {
  if (streaming.value) return
  const lastUser = [...messages.value].reverse().find(m => m.role === 'user')
  if (!lastUser || !activeId.value) return
  while (messages.value.length && messages.value[messages.value.length - 1].role === 'assistant') {
    messages.value.pop()
  }
  await sendMessage(lastUser.content, true)
}

// ---------- Markdown 渲染 ----------
function renderMarkdown(text: string) {
  const html = marked.parse(text, { breaks: true, gfm: true }) as string
  return DOMPurify.sanitize(html)
}

// ---------- 复制 / 朗读 ----------
async function copyText(text: string) {
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success('已复制')
  } catch {
    ElMessage.warning('复制失败，请手动选择文字复制')
  }
}

function plainText(md: string) {
  return md
    .replace(/```[\s\S]*?```/g, '')
    .replace(/[#>*`_~\-]/g, '')
    .replace(/\[(.*?)\]\(.*?\)/g, '$1')
    .replace(/\n{2,}/g, '\n')
    .trim()
}

function speak(text: string) {
  if (!('speechSynthesis' in window)) {
    ElMessage.warning('当前浏览器不支持语音朗读，请使用 Chrome 或 Edge')
    return
  }
  speechSynthesis.cancel()
  const u = new SpeechSynthesisUtterance(plainText(text))
  u.lang = 'zh-CN'
  u.rate = 0.92
  speechSynthesis.speak(u)
}

// ---------- 语音输入 ----------
const recording = ref(false)
let recognition: any = null
const micTitle = computed(() => recording.value ? '正在聆听，点击停止' : '语音输入')

function toggleVoice() {
  const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition
  if (!SR) {
    ElMessage.warning('当前浏览器不支持语音输入，请使用 Chrome 或 Edge 浏览器')
    return
  }
  if (recording.value) {
    recognition?.stop()
    recording.value = false
    return
  }
  recognition = new SR()
  recognition.lang = 'zh-CN'
  recognition.interimResults = true
  recognition.continuous = false
  recognition.onresult = (e: any) => {
    let text = ''
    for (let i = e.resultIndex; i < e.results.length; i++) {
      text += e.results[i][0].transcript
    }
    input.value = text
  }
  recognition.onend = () => { recording.value = false }
  recognition.onerror = () => {
    recording.value = false
    ElMessage.warning('语音识别失败，请重试或直接打字')
  }
  recognition.start()
  recording.value = true
}

// ---------- 大字模式 ----------
const fontMode = ref(localStorage.getItem('ai-font-mode') || 'normal')
watch(fontMode, (v) => localStorage.setItem('ai-font-mode', v))

onMounted(loadConversations)
onUnmounted(() => {
  abortCtrl?.abort()
  speechSynthesis?.cancel?.()
  recognition?.stop?.()
})
</script>

<style scoped>
.assistant-page {
  display: flex; height: calc(100vh - 100px); background: #fff; border-radius: 12px;
  overflow: hidden; box-shadow: 0 4px 20px rgba(31, 45, 61, .08);
}

/* ---------- 左侧会话栏 ---------- */
.chat-side {
  width: 270px; flex-shrink: 0; background: #f7f8fa; border-right: 1px solid #ebeef5;
  display: flex; flex-direction: column;
}
.side-head { padding: 16px 14px 12px; display: flex; flex-direction: column; gap: 12px; }
.brand { display: flex; align-items: center; gap: 10px; }
.brand-icon { font-size: 26px; }
.b1 { font-size: 16px; font-weight: 800; color: #1f2d3d; }
.b2 { font-size: 12px; color: #909399; }
.new-btn { width: 100%; }
.conv-list { flex: 1; overflow-y: auto; padding: 4px 8px 12px; }
.conv-group { margin-bottom: 8px; }
.group-label { font-size: 12px; color: #a0a6b0; padding: 8px 8px 4px; }
.conv-item {
  display: flex; align-items: center; gap: 6px; padding: 9px 10px; border-radius: 8px;
  cursor: pointer; color: #4a5568; font-size: 14px;
}
.conv-item:hover { background: #eef1f5; }
.conv-item.active { background: #e6f0fb; color: #2b6cb0; font-weight: 600; }
.conv-title { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.conv-actions { display: none; gap: 0; }
.conv-item:hover .conv-actions, .conv-item.active .conv-actions { display: flex; }
.conv-actions .el-button { padding: 2px 4px; margin-left: 0; }
.conv-empty { color: #a0a6b0; font-size: 13px; padding: 24px 10px; text-align: center; }
.side-foot {
  display: flex; align-items: center; gap: 8px; padding: 12px 14px;
  border-top: 1px solid #ebeef5; font-size: 14px;
}
.foot-avatar { background: var(--el-color-primary); font-size: 12px; }
.foot-name { flex: 1; }

/* ---------- 右侧对话区 ---------- */
.chat-main { flex: 1; display: flex; flex-direction: column; min-width: 0; background: #fff; }
.chat-top {
  height: 54px; flex-shrink: 0; display: flex; align-items: center; gap: 10px;
  padding: 0 18px; border-bottom: 1px solid #f0f2f5;
}
.menu-btn { display: none; font-size: 20px; }
.chat-title { flex: 1; font-size: 16px; font-weight: 700; color: #303133; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.chat-scroll { flex: 1; overflow-y: auto; padding: 20px 16px 8px; scroll-behavior: smooth; }
.welcome { max-width: 720px; margin: 4vh auto 0; text-align: center; padding: 0 8px; }
.welcome-icon { font-size: 60px; }
.welcome-title { font-size: 22px; font-weight: 800; color: #1f2d3d; margin-top: 10px; }
.welcome-sub { color: #7b8494; font-size: 15px; margin-top: 8px; line-height: 1.7; }
.suggest-grid {
  display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; margin: 26px auto 0;
  max-width: 620px; text-align: left;
}
.suggest-card {
  display: flex; align-items: center; gap: 10px; padding: 13px 14px; border-radius: 10px;
  border: 1px solid #e6ebf2; background: #fbfcfe; cursor: pointer; font-size: 15px; color: #3c4654;
  transition: all .15s;
}
.suggest-card:hover { border-color: var(--el-color-primary); background: #f4f9ff; transform: translateY(-1px); }
.s-icon { font-size: 20px; }
.msg { display: flex; gap: 10px; margin: 0 auto 16px; max-width: 760px; }
.msg.user { justify-content: flex-end; }
.avatar.ai {
  width: 34px; height: 34px; border-radius: 50%; background: #eaf3ff; display: flex;
  align-items: center; justify-content: center; font-size: 18px; flex-shrink: 0;
}
.msg-body { max-width: 86%; min-width: 0; }
.bubble {
  padding: 12px 16px; border-radius: 12px; line-height: 1.75; font-size: 15.5px;
  color: #303133; word-break: break-word;
}
.msg.assistant .bubble { background: #f7f9fc; border: 1px solid #edf1f7; border-top-left-radius: 4px; }
.user-bubble { background: var(--el-color-primary); color: #fff; border-top-right-radius: 4px; max-width: 86%; padding: 11px 16px; border-radius: 12px; line-height: 1.7; font-size: 15.5px; }
.msg-actions { display: flex; gap: 2px; margin-top: 4px; }
.msg-actions .el-button { color: #909399; font-size: 12px; padding: 0 6px; }
.chat-scroll.large { font-size: 17px; }
.chat-scroll.large .bubble { font-size: 18px; line-height: 1.9; }
.chat-scroll.large .welcome-title { font-size: 25px; }
.chat-scroll.large .welcome-sub { font-size: 17px; }

/* markdown 内容 */
.bubble.md :deep(p) { margin: 0 0 8px; }
.bubble.md :deep(p:last-child) { margin-bottom: 0; }
.bubble.md :deep(ul), .bubble.md :deep(ol) { padding-left: 22px; margin: 6px 0; }
.bubble.md :deep(li) { margin: 3px 0; }
.bubble.md :deep(code) { background: #eef1f5; border-radius: 4px; padding: 1px 5px; font-size: .92em; }
.bubble.md :deep(pre) { background: #f0f2f5; border-radius: 8px; padding: 10px; overflow-x: auto; }
.bubble.md :deep(strong) { color: #1f2d3d; }

/* ---------- 输入区 ---------- */
.composer { flex-shrink: 0; padding: 10px 16px 12px; border-top: 1px solid #f0f2f5; background: #fff; }
.composer-box {
  max-width: 760px; margin: 0 auto; display: flex; align-items: flex-end; gap: 6px;
  border: 1px solid #dfe6ef; border-radius: 14px; padding: 6px 8px; background: #fff;
  box-shadow: 0 2px 10px rgba(31, 45, 61, .06);
}
.composer-box:focus-within { border-color: var(--el-color-primary); }
.composer-input { flex: 1; }
.composer-input :deep(.el-textarea__inner) {
  border: none; box-shadow: none; background: transparent; font-size: 15.5px;
  line-height: 1.7; padding: 6px 4px; min-height: 38px !important;
}
.mic-btn { font-size: 19px; padding: 6px; }
.mic-btn.recording { color: #f56c6c; animation: pulse 1s infinite; }
@keyframes pulse { 50% { opacity: .45; } }
.send-btn { height: 38px; border-radius: 10px; }
.composer-tip { max-width: 760px; margin: 6px auto 0; font-size: 12px; color: #a0a6b0; text-align: center; }

/* ---------- 移动端 ---------- */
.side-mask { display: none; }
@media (max-width: 768px) {
  .assistant-page {
    height: calc(100dvh - 74px);
    border-radius: 0; box-shadow: none;
  }
  .chat-side {
    position: fixed; top: 0; left: 0; bottom: 0; z-index: 2001; width: 78vw; max-width: 320px;
    transform: translateX(-100%); transition: transform .25s ease;
    box-shadow: 6px 0 24px rgba(0, 0, 0, .25);
  }
  .chat-side.open { transform: translateX(0); }
  .side-mask { display: block; position: fixed; inset: 0; background: rgba(0, 0, 0, .45); z-index: 2000; }
  .menu-btn { display: inline-flex; }
  .font-toggle { display: none; }
  .chat-scroll { padding: 14px 10px 6px; }
  .msg-body { max-width: 88%; }
  .suggest-grid { grid-template-columns: 1fr; margin-top: 20px; }
  .welcome { margin-top: 2vh; }
  .welcome-title { font-size: 19px; }
  .composer { padding: 8px 10px 10px; }
  .composer-tip { font-size: 11px; }
}
</style>

<template>
  <div class="friends-page">
    <!-- 左侧：好友列表 / 好友申请 / 添加好友 -->
    <el-card shadow="never" class="left">
      <el-tabs v-model="tab">
        <el-tab-pane name="friends">
          <template #label>好友（{{ friends.length }}）</template>
          <el-scrollbar height="520px">
            <div v-for="f in friends" :key="f.id" class="row-item" :class="{ active: current?.id === f.id }"
              @click="openChat(f)">
              <UserAvatar :user="f" :size="38" />
              <div class="row-main">
                <div class="row-name">
                  {{ f.real_name }}
                  <el-tag size="small" effect="plain"
                    :type="f.role === 'volunteer' ? 'success' : f.role === 'admin' ? 'danger' : 'primary'">
                    {{ f.role === 'volunteer' ? '志愿者' : f.role === 'admin' ? '管理员' : '老人' }}
                  </el-tag>
                </div>
                <div class="row-sub">{{ f.last_message || '还没有聊过，打个招呼吧' }}</div>
              </div>
              <el-badge v-if="f.unread" :value="f.unread" />
            </div>
            <el-empty v-if="!friends.length" description="还没有好友，去「添加好友」搜搜看" />
          </el-scrollbar>
        </el-tab-pane>

        <el-tab-pane name="requests">
          <template #label>好友申请{{ requestCount ? `（${requestCount}）` : '' }}</template>
          <el-scrollbar height="520px">
            <div v-for="r in requests" :key="r.id" class="request-item">
              <div class="req-head">
                <UserAvatar :user="reqUser(r)" :size="30" />
                <b>{{ r.from_name }}</b>
                <span class="row-sub">（{{ r.from_username }}）</span>
                <span class="row-sub req-time">{{ fmtTime(r.created_at) }}</span>
              </div>
              <div class="req-msg">“{{ r.message || '你好，我想加你为好友' }}”</div>
              <div class="req-actions">
                <el-button type="primary" size="small" @click="onAccept(r)">通过</el-button>
                <el-button size="small" @click="onReject(r)">拒绝</el-button>
              </div>
            </div>
            <el-empty v-if="!requests.length" description="暂无新的好友申请" />
          </el-scrollbar>
        </el-tab-pane>

        <el-tab-pane label="添加好友" name="search">
          <el-input v-model="keyword" placeholder="输入账号或姓名搜索" @keyup.enter="doSearch">
            <template #append><el-button @click="doSearch">搜索</el-button></template>
          </el-input>
          <el-scrollbar height="460px" class="search-list">
            <div v-for="u in results" :key="u.id" class="row-item">
              <UserAvatar :user="u" :size="38" />
              <div class="row-main">
                <div class="row-name">{{ u.real_name }}</div>
                <div class="row-sub">{{ u.username }}</div>
              </div>
              <el-button v-if="u.relation === 'none'" type="primary" size="small" @click="openAdd(u)">加好友</el-button>
              <el-button v-else-if="u.relation === 'incoming'" type="primary" size="small" @click="acceptByUser(u)">
                通过申请
              </el-button>
              <el-tag v-else-if="u.relation === 'friend'" type="success" size="small">已是好友</el-tag>
              <el-tag v-else type="info" size="small">已申请，等待通过</el-tag>
            </div>
            <el-empty v-if="searched && !results.length" description="没有找到该用户" />
          </el-scrollbar>
        </el-tab-pane>
      </el-tabs>
    </el-card>

    <!-- 右侧：聊天窗口 -->
    <el-card shadow="never" class="right">
      <template v-if="current">
        <div class="chat-header">
          <UserAvatar :user="current" :size="32" />
          <b>{{ current.real_name }}</b>
          <span class="row-sub">（{{ current.username }}）</span>
          <el-button v-if="!userStore.isAdmin" type="warning" size="small" plain class="chat-borrow"
            @click="borrowVisible = true">
            借时间分
          </el-button>
        </div>
        <el-scrollbar ref="scrollRef" height="430px" class="chat-body">
          <div v-for="m in messages" :key="m.id" class="msg-row"
            :class="m.is_system ? 'sys' : (m.from_id === myId ? 'mine' : 'theirs')">
            <div class="bubble">{{ m.content }}</div>
            <div v-if="!m.is_system" class="msg-time">{{ fmtTime(m.created_at) }}</div>
          </div>
        </el-scrollbar>
        <div class="chat-input">
          <el-input v-model="draft" placeholder="输入消息，回车发送" @keyup.enter="onSend" />
          <el-button type="primary" @click="onSend">发送</el-button>
        </div>
      </template>
      <el-empty v-else description="从左边选择一位好友开始聊天" />
    </el-card>

    <!-- 向当前好友借时间分 -->
    <BorrowDialog v-model="borrowVisible" :preset-lender="current?.id" />

    <!-- 发送好友申请 -->
    <el-dialog v-model="addVisible" title="发送好友申请" width="440px">
      <p class="add-tip">向 <b>{{ addTarget?.real_name }}</b>（{{ addTarget?.username }}）发送好友申请：</p>
      <el-input v-model="greet" type="textarea" :rows="3" maxlength="100" show-word-limit
        placeholder="说点什么，让对方认识你…" />
      <template #footer>
        <el-button @click="addVisible = false">取消</el-button>
        <el-button type="primary" @click="doSendRequest">发送申请</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { nextTick, onMounted, onUnmounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { friendApi } from '@/api/modules'
import type { ChatMessage, FriendItem, FriendRequestItem, FriendSearchItem, User } from '@/api/types'
import BorrowDialog from '@/components/BorrowDialog.vue'
import UserAvatar from '@/components/UserAvatar.vue'
import { useUserStore } from '@/stores/user'

const route = useRoute()
const userStore = useUserStore()
const myId = userStore.user?.id

/** 好友申请里的申请人（用于显示头像） */
function reqUser(r: FriendRequestItem): User {
  return {
    id: r.from_id || 0, username: r.from_username || '', real_name: r.from_name || '',
    avatar: r.from_avatar || null, role: (r.from_role as User['role']) || 'elder', status: 1,
  }
}

const tab = ref('friends')
const friends = ref<FriendItem[]>([])
const requests = ref<FriendRequestItem[]>([])
const requestCount = ref(0)
const keyword = ref('')
const results = ref<FriendSearchItem[]>([])
const searched = ref(false)
const current = ref<FriendItem | null>(null)
const messages = ref<ChatMessage[]>([])
const draft = ref('')
const scrollRef = ref<any>(null)
const addVisible = ref(false)
const addTarget = ref<FriendSearchItem | null>(null)
const greet = ref('')
const borrowVisible = ref(false)
let timer: number | undefined

function fmtTime(t?: string) {
  return t ? t.replace('T', ' ').slice(5, 16) : ''
}

async function loadFriends() {
  friends.value = await friendApi.friends()
}

async function loadRequests() {
  const [list, count] = await Promise.all([friendApi.requests(), friendApi.requestsCount()])
  requests.value = list
  requestCount.value = count.requests
}

function scrollToBottom() {
  nextTick(() => {
    const el = scrollRef.value?.wrapRef
    if (el) el.scrollTop = el.scrollHeight
  })
}

async function openChat(f: FriendItem) {
  current.value = f
  messages.value = await friendApi.conversation(f.id)
  f.unread = 0
  scrollToBottom()
}

async function loadMessages(silent = false) {
  if (!current.value) return
  const list = await friendApi.conversation(current.value.id)
  const changed = list.length !== messages.value.length
  messages.value = list
  if (changed && !silent) scrollToBottom()
}

async function onSend() {
  const text = draft.value.trim()
  if (!text || !current.value) return
  draft.value = ''
  await friendApi.send(current.value.id, text)
  await loadMessages()
}

async function doSearch() {
  const kw = keyword.value.trim()
  if (!kw) return
  results.value = await friendApi.search(kw)
  searched.value = true
}

function openAdd(u: FriendSearchItem) {
  addTarget.value = u
  greet.value = '你好，我是社区里的邻居，想加你为好友'
  addVisible.value = true
}

async function doSendRequest() {
  if (!addTarget.value) return
  await friendApi.sendRequest(addTarget.value.id, greet.value)
  ElMessage.success('好友申请已发送，等待对方通过')
  addVisible.value = false
  doSearch()
}

async function acceptByUser(u: FriendSearchItem) {
  const list = await friendApi.requests()
  const req = list.find(r => r.from_id === u.id)
  if (!req) {
    ElMessage.warning('申请已处理，请刷新后重试')
    return
  }
  await friendApi.accept(req.id)
  ElMessage.success(`已通过 ${u.real_name} 的好友申请`)
  await Promise.all([loadFriends(), loadRequests()])
  doSearch()
  tab.value = 'friends'
}

async function onAccept(r: FriendRequestItem) {
  const res = await friendApi.accept(r.id, '通过好友申请时建立联系')
  ElMessage.success(`已通过 ${r.from_name} 的好友申请`)
  await Promise.all([loadFriends(), loadRequests()])
  const f = friends.value.find(x => x.id === (r.from_id ?? res.friend_id))
  if (f) openChat(f)
}

async function onReject(r: FriendRequestItem) {
  await friendApi.reject(r.id)
  ElMessage.success('已拒绝该申请')
  loadRequests()
}

onMounted(async () => {
  await Promise.all([loadFriends(), loadRequests()])
  // 支持从服务详情页直接跳进某个好友的聊天（?chat=好友id）
  const chatId = Number(route.query.chat)
  if (chatId) {
    const f = friends.value.find(x => x.id === chatId)
    if (f) await openChat(f)
  }
  // 轮询：5 秒刷新会话与好友列表（简单可靠的实时效果）
  timer = window.setInterval(() => {
    loadMessages(true)
    loadFriends()
    loadRequests()
  }, 5000)
})

onUnmounted(() => {
  if (timer) window.clearInterval(timer)
})
</script>

<style scoped>
.friends-page { display: flex; gap: 16px; align-items: flex-start; }
.left { width: 380px; flex-shrink: 0; }
.right { flex: 1; min-height: 560px; }

/* 移动端：好友列表与聊天窗口上下排列 */
@media (max-width: 768px) {
  .friends-page { flex-direction: column; }
  .left, .right { width: 100%; flex: none; }
  .right { min-height: auto; }
  .chat-body { max-height: 52vh; }
}

.row-item {
  display: flex; align-items: center; gap: 10px; padding: 10px 8px;
  border-radius: 8px; cursor: pointer;
}
.row-item:hover { background: #f5f7fa; }
.row-item.active { background: #ecf5ff; }
.row-main { flex: 1; min-width: 0; }
.row-name { font-size: 15px; font-weight: 600; display: flex; align-items: center; gap: 6px; }
.row-sub {
  font-size: 12px; color: #909399; overflow: hidden; text-overflow: ellipsis;
  white-space: nowrap;
}
.request-item { padding: 12px; border-bottom: 1px solid #f0f2f5; }
.req-head { display: flex; align-items: center; gap: 6px; }
.req-time { margin-left: auto; }
.req-msg { margin: 8px 0; color: #606266; font-size: 14px; }
.req-actions { display: flex; gap: 8px; }
.search-list { margin-top: 12px; }
.chat-header {
  padding-bottom: 10px; border-bottom: 1px solid #f0f2f5; font-size: 16px;
  display: flex; align-items: center; gap: 6px;
}
.chat-borrow { margin-left: auto; }
.chat-body { padding: 12px 4px; }
.msg-row { display: flex; flex-direction: column; margin-bottom: 12px; }
.msg-row .bubble {
  max-width: 70%; padding: 8px 12px; border-radius: 10px; font-size: 14px;
  line-height: 1.5; word-break: break-word; background: #f4f4f5; color: #303133;
}
.msg-row.mine { align-items: flex-end; }
.msg-row.mine .bubble { background: var(--el-color-primary); color: #fff; }
.msg-row.theirs { align-items: flex-start; }
.msg-row.sys { align-items: center; }
.msg-row.sys .bubble { background: #f0f2f5; color: #909399; font-size: 12px; }
.msg-time { font-size: 11px; color: #c0c4cc; margin-top: 4px; }
.chat-input { display: flex; gap: 8px; padding-top: 10px; border-top: 1px solid #f0f2f5; }
.add-tip { margin-bottom: 10px; color: #606266; }
</style>

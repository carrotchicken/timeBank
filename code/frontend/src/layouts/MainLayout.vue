<template>
  <el-container class="layout">
    <!-- 移动端：侧边导航遮罩 -->
    <div v-if="navOpen" class="nav-mask" @click="navOpen = false"></div>
    <el-aside width="220px" class="aside" :class="{ open: navOpen }">
      <div class="logo">
        <span class="logo-icon">⏰</span>
        <div>
          <div class="logo-title">时间银行</div>
          <div class="logo-sub">社区互助养老平台</div>
        </div>
      </div>
      <el-menu :default-active="activeMenu" router background-color="#2b3a4a" text-color="#c8d4e0"
        active-text-color="#ffffff" class="menu">
        <el-menu-item index="/services">
          <el-icon><Service /></el-icon>
          <span>服务互助</span>
          <span v-if="inviteBadge" class="menu-count">{{ inviteBadge > 99 ? '99+' : inviteBadge }}</span>
        </el-menu-item>
        <el-menu-item index="/resources">
          <el-icon><Calendar /></el-icon><span>资源预约</span>
        </el-menu-item>
        <el-menu-item index="/timebank">
          <el-icon><Wallet /></el-icon><span>时间银行</span>
        </el-menu-item>
        <el-menu-item index="/report">
          <el-icon><TrendCharts /></el-icon><span>互助年报</span>
        </el-menu-item>
        <el-menu-item index="/exchange">
          <el-icon><Present /></el-icon><span>时间分商城</span>
        </el-menu-item>
        <el-menu-item index="/activities">
          <el-icon><Flag /></el-icon><span>社区活动</span>
        </el-menu-item>
        <el-menu-item index="/assistant">
          <el-icon><MagicStick /></el-icon><span>AI 小助手</span>
        </el-menu-item>
        <el-menu-item index="/friends">
          <el-icon><ChatDotRound /></el-icon>
          <span>好友消息</span>
          <span v-if="badgeTotal" class="menu-count">{{ badgeTotal > 99 ? '99+' : badgeTotal }}</span>
        </el-menu-item>
        <el-menu-item v-if="!userStore.isAdmin" index="/care">
          <el-icon><AlarmClock /></el-icon><span>平安打卡</span>
        </el-menu-item>
        <el-menu-item v-if="!userStore.isAdmin" index="/pool">
          <el-icon><Coin /></el-icon><span>互助蓄水池</span>
        </el-menu-item>
        <el-menu-item v-if="userStore.isAdmin" index="/admin">
          <el-icon><Setting /></el-icon><span>管理后台</span>
        </el-menu-item>
      </el-menu>
    </el-aside>
    <el-container>
      <el-header class="header" :class="{ 'admin-mode': isAdminRoute }">
        <div class="header-left">
          <el-button class="mobile-menu-btn" text @click="navOpen = true">☰</el-button>
          <div class="page-title">{{ route.meta.title }}</div>
        </div>
        <div class="user-info">
          <el-tag v-if="userStore.user" class="role-tag"
            :type="userStore.isAdmin ? 'danger' : userStore.role === 'volunteer' ? 'success' : 'primary'" size="large">
            {{ roleText }} · {{ userStore.user.real_name }}
          </el-tag>
          <el-tag v-if="userStore.user" class="coin-tag" type="warning" size="large" effect="plain">
            时间分：{{ userStore.balance }}
          </el-tag>
          <el-tag v-if="userStore.user && !userStore.isAdmin" class="credit-tag" :type="creditTagType" size="large" effect="plain">
            信用分：{{ creditText }}
          </el-tag>
          <!-- 字体快捷调节：A− / A+（不需要打开资料面板） -->
          <div class="font-quick">
            <el-button text size="small" class="fq-btn" title="字体缩小" @click="quickFont(-5)">A−</el-button>
            <span class="font-pct">{{ fontPct }}%</span>
            <el-button text size="small" class="fq-btn" title="字体放大" @click="quickFont(5)">A+</el-button>
          </div>
          <!-- 头像：点击打开个人资料侧边栏；未设置紧急联系人时显示小红点 -->
          <el-badge is-dot :hidden="!showContactDot" class="avatar-badge">
            <div class="avatar-btn" :title="showContactDot ? '个人资料（请完善紧急联系人）' : '个人资料'"
              @click="profileOpen = true">
              <UserAvatar :user="userStore.user" :size="38" />
            </div>
          </el-badge>
          <el-button class="logout-btn" text @click="onLogout">退出登录</el-button>
        </div>
      </el-header>
      <el-main class="main">
        <router-view />
      </el-main>
    </el-container>
  </el-container>

  <!-- 全局：紧急呼救 WebSocket 实时提醒（志愿者弹窗响应 / 管理员通知） -->
  <EmergencyAlert v-if="userStore.isLoggedIn" />
  <!-- 全局：老人端一键呼救悬浮按钮（任何页面可用） -->
  <SosButton v-if="userStore.role === 'elder'" />
  <!-- 个人资料侧边栏（右上角头像打开） -->
  <ProfileDrawer v-model="profileOpen" />
  <!-- 银龄志愿者资格申请 / 查看 -->
  <SilverApplyDialog v-model="silverOpen" />
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { AlarmClock, Calendar, ChatDotRound, Coin, Flag, MagicStick, Present, Service, Setting, TrendCharts, Wallet } from '@element-plus/icons-vue'
import { friendApi, userApi } from '@/api/modules'
import EmergencyAlert from '@/components/EmergencyAlert.vue'
import ProfileDrawer from '@/components/ProfileDrawer.vue'
import SilverApplyDialog from '@/components/SilverApplyDialog.vue'
import SosButton from '@/components/SosButton.vue'
import UserAvatar from '@/components/UserAvatar.vue'
import { useUserStore } from '@/stores/user'
import { applyFontScale } from '@/utils/preferences'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

// 子页面（如资源预约记录）也高亮对应的一级菜单
const activeMenu = computed(() => {
  if (route.path.startsWith('/resources')) return '/resources'
  if (route.path.startsWith('/services')) return '/services'
  return route.path
})

// 移动端：抽屉式侧边导航
const navOpen = ref(false)
const isAdminRoute = computed(() => route.path.startsWith('/admin'))
watch(() => route.path, () => { navOpen.value = false })

// 个人资料侧边栏（其他页面可通过 window 事件 'tb-open-profile' 打开）
const profileOpen = ref(false)
function onOpenProfile() { profileOpen.value = true }

// 银龄志愿者资格对话框（其他页面可通过 window 事件 'tb-open-silver' 打开）
const silverOpen = ref(false)
function onOpenSilver() { silverOpen.value = true }

// 头像红点：未设置紧急联系人时提醒补全（管理员不需要）
const showContactDot = computed(() =>
  !!userStore.user && !userStore.isAdmin && userStore.user.has_emergency_contact === false)

// 顶栏字体快捷调节
const fontPct = computed(() => userStore.user?.font_scale || 100)

async function quickFont(delta: number) {
  const next = Math.min(130, Math.max(80, fontPct.value + delta))
  if (next === fontPct.value) return
  applyFontScale(next)
  if (userStore.user) {
    userStore.user.font_scale = next
    localStorage.setItem('user', JSON.stringify(userStore.user))
  }
  try {
    const theme = userStore.user?.theme || localStorage.getItem('tb-theme') || 'blue'
    await userApi.savePreferences({ font_scale: next, theme })
  } catch { /* 本地已生效，保存失败不打断操作 */ }
}

// 好友申请 + 未读消息红点（定时轮询）
const badgeTotal = ref(0)
const inviteBadge = ref(0)
let timer: number | undefined

async function loadBadge() {
  if (!userStore.user) return
  const d = await friendApi.requestsCount()
  // 好友申请 + 未读消息 + 待处理借条
  badgeTotal.value = d.requests + d.messages + d.loans
  // 待处理接单邀请（智能匹配/自动派单）
  inviteBadge.value = d.invites || 0
}

onMounted(() => {
  loadBadge()
  timer = window.setInterval(loadBadge, 15000)
  window.addEventListener('tb-open-profile', onOpenProfile)
  window.addEventListener('tb-open-silver', onOpenSilver)
  // 刷新一次用户信息，获取最新的紧急联系人状态（头像红点）与余额
  if (userStore.isLoggedIn) userStore.refresh().catch(() => { /* 忽略 */ })
})
onUnmounted(() => {
  if (timer) window.clearInterval(timer)
  window.removeEventListener('tb-open-profile', onOpenProfile)
  window.removeEventListener('tb-open-silver', onOpenSilver)
})

// 信用分展示（暂无评价时显示"暂无"）
const creditText = computed(() => {
  const u = userStore.user as any
  if (!u || !u.review_count) return '暂无'
  return Number(u.credit_score ?? 5).toFixed(1)
})
const creditTagType = computed(() => {
  const u = userStore.user as any
  if (!u || !u.review_count) return 'info'
  const s = Number(u.credit_score ?? 5)
  return s >= 4.5 ? 'success' : s >= 3 ? 'warning' : 'danger'
})

const roleText = computed(() => {
  switch (userStore.user?.role) {
    case 'admin': return '管理员'
    case 'volunteer': return '志愿者'
    default: return '老人'
  }
})

function onLogout() {
  userStore.logout()
  router.push('/login')
}
</script>

<style scoped>
.layout { height: 100vh; }
.aside { background: #2b3a4a; display: flex; flex-direction: column; }
.logo {
  display: flex; align-items: center; gap: 10px; padding: 20px 16px; color: #fff;
  border-bottom: 1px solid rgba(255, 255, 255, .1);
}
.logo-icon { font-size: 28px; }
.logo-title { font-size: 18px; font-weight: 700; }
.logo-sub { font-size: 12px; color: #8fa3b5; }
.menu { border-right: none; flex: 1; }
.menu :deep(.el-menu-item) { height: 52px; font-size: 15px; }
.menu :deep(.el-menu-item:hover),
.menu :deep(.el-menu-item.is-active) { background: rgba(255, 255, 255, .08); }
.menu-count {
  margin-left: auto; flex: none;
  min-width: 20px; height: 20px; padding: 0 6px;
  border-radius: 10px; background: #e93323; color: #fff;
  font-size: 12px; font-weight: 600; line-height: 20px; text-align: center;
}
.header {
  display: flex; align-items: center; justify-content: space-between;
  background: #fff; border-bottom: 1px solid #e4e7ed; height: 60px;
}
.page-title { font-size: 20px; font-weight: 600; color: #303133; }
.user-info { display: flex; align-items: center; gap: 12px; }
.main { padding: 20px; }
.header-left { display: flex; align-items: center; gap: 8px; }
.mobile-menu-btn { display: none; font-size: 22px; padding: 4px 8px; }
.nav-mask { display: none; }
.avatar-btn { cursor: pointer; display: flex; align-items: center; border-radius: 50%; transition: transform .15s; }
.avatar-btn:hover { transform: scale(1.06); }
.avatar-badge { display: inline-flex; }
.font-quick { display: flex; align-items: center; gap: 0; }
.fq-btn { padding: 2px 4px; font-weight: 800; color: #606266; }
.font-pct { font-size: 12px; color: #909399; width: 38px; text-align: center; }

/* ---------- 移动端（≤768px）：抽屉导航 + 紧凑顶栏 ---------- */
@media (max-width: 768px) {
  .aside {
    position: fixed; top: 0; left: 0; bottom: 0; z-index: 2001;
    transform: translateX(-100%); transition: transform .25s ease;
    box-shadow: 6px 0 24px rgba(0, 0, 0, .25);
  }
  .aside.open { transform: translateX(0); }
  .nav-mask { display: block; position: fixed; inset: 0; background: rgba(0, 0, 0, .45); z-index: 2000; }
  .mobile-menu-btn { display: inline-flex; }
  .header {
    height: auto; min-height: 54px; padding: 6px 10px;
    flex-wrap: wrap; gap: 6px;
  }
  /* 管理后台页面使用 AdminLayout 自己的顶栏，隐藏外层顶栏避免重复 */
  .header.admin-mode { display: none; }
  .page-title { font-size: 16px; }
  .user-info { gap: 6px; flex-wrap: wrap; }
  .user-info .el-tag { height: 26px; padding: 0 8px; font-size: 12px; }
  .role-tag, .credit-tag { display: none; }
  .font-quick { display: none; }
  .main { padding: 10px !important; }
}
</style>

<template>
  <el-container class="layout">
    <div v-if="navOpen" class="nav-mask" @click="navOpen = false"></div>
    <el-aside width="200px" class="aside" :class="{ open: navOpen }">
      <div class="logo">🛡️ 管理后台</div>
      <el-menu :default-active="route.path" router background-color="#2b3a4a" text-color="#c8d4e0"
        active-text-color="#ffffff" class="menu">
        <el-menu-item index="/admin/audit"><el-icon><DocumentChecked /></el-icon><span>审核管理</span></el-menu-item>
        <el-menu-item index="/admin/users"><el-icon><User /></el-icon><span>用户管理</span></el-menu-item>
        <el-menu-item index="/admin/volunteers"><el-icon><Avatar /></el-icon><span>银龄志愿者</span></el-menu-item>
        <el-menu-item index="/admin/resources"><el-icon><Box /></el-icon><span>资源管理</span></el-menu-item>
        <el-menu-item index="/admin/resource-reviews"><el-icon><CircleCheck /></el-icon><span>归还审核</span></el-menu-item>
        <el-menu-item index="/admin/mall"><el-icon><ShoppingCart /></el-icon><span>商城管理</span></el-menu-item>
        <el-menu-item index="/admin/ai"><el-icon><ChatDotRound /></el-icon><span>AI 使用记录</span></el-menu-item>
        <el-menu-item index="/admin/stats"><el-icon><DataAnalysis /></el-icon><span>数据看板</span></el-menu-item>
        <el-menu-item index="/admin/care"><el-icon><Bell /></el-icon><span>关怀预警</span></el-menu-item>
        <el-menu-item index="/admin/emergency"><el-icon><Warning /></el-icon><span>紧急呼救</span></el-menu-item>
        <el-menu-item index="/admin/pool"><el-icon><Coin /></el-icon><span>蓄水池管理</span></el-menu-item>
        <el-menu-item index="/services"><el-icon><Back /></el-icon><span>返回用户端</span></el-menu-item>
      </el-menu>
    </el-aside>
    <el-container>
      <el-header class="header">
        <div class="header-left">
          <el-button class="mobile-menu-btn" text @click="navOpen = true">☰</el-button>
          <span class="page-title">{{ route.meta.title }}</span>
        </div>
        <div class="admin-right">
          <span class="admin-name">管理员：{{ userStore.user?.real_name }}</span>
          <div class="avatar-btn" title="个人资料" @click="openProfile">
            <UserAvatar :user="userStore.user" :size="34" />
          </div>
        </div>
      </el-header>
      <el-main class="main">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { Avatar, Back, Bell, Box, ChatDotRound, CircleCheck, Coin, DataAnalysis, DocumentChecked, ShoppingCart, User, Warning } from '@element-plus/icons-vue'
import UserAvatar from '@/components/UserAvatar.vue'
import { useUserStore } from '@/stores/user'

const route = useRoute()
const userStore = useUserStore()

// 移动端：抽屉式管理菜单
const navOpen = ref(false)
watch(() => route.path, () => { navOpen.value = false })

// 打开个人资料侧边栏（由 MainLayout 监听事件后打开抽屉）
function openProfile() {
  window.dispatchEvent(new CustomEvent('tb-open-profile'))
}
</script>

<style scoped>
.layout { height: 100vh; }
.aside { background: #2b3a4a; }
.logo { color: #fff; font-size: 16px; font-weight: 700; padding: 20px 16px; }
.menu { border-right: none; }
.menu :deep(.el-menu-item) { height: 50px; }
.menu :deep(.el-menu-item:hover),
.menu :deep(.el-menu-item.is-active) { background: rgba(255, 255, 255, .08); }
.header {
  display: flex; align-items: center; justify-content: space-between;
  background: #fff; border-bottom: 1px solid #e4e7ed; height: 60px;
}
.page-title { font-size: 20px; font-weight: 600; }
.admin-name { color: #909399; }
.main { padding: 20px; }
.header-left { display: flex; align-items: center; gap: 8px; }
.admin-right { display: flex; align-items: center; gap: 10px; }
.avatar-btn { cursor: pointer; display: flex; align-items: center; border-radius: 50%; }
.avatar-btn:hover { transform: scale(1.06); }
.mobile-menu-btn { display: none; font-size: 22px; padding: 4px 8px; }
.nav-mask { display: none; }

/* ---------- 移动端（≤768px）：抽屉式管理菜单 ---------- */
@media (max-width: 768px) {
  .aside {
    position: fixed; top: 0; left: 0; bottom: 0; z-index: 2001;
    transform: translateX(-100%); transition: transform .25s ease;
    box-shadow: 6px 0 24px rgba(0, 0, 0, .25);
  }
  .aside.open { transform: translateX(0); }
  .nav-mask { display: block; position: fixed; inset: 0; background: rgba(0, 0, 0, .45); z-index: 2000; }
  .mobile-menu-btn { display: inline-flex; }
  .header { height: auto; min-height: 52px; padding: 6px 10px; }
  .page-title { font-size: 16px; }
  .admin-name { font-size: 12px; }
  .main { padding: 10px !important; }
}
</style>

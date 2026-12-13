/**
 * 路由配置 + 全局前置守卫（答辩技术点：Vue Router 守卫做权限控制）
 */
import { createRouter, createWebHashHistory } from 'vue-router'
import { useUserStore } from '@/stores/user'

const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: '/login', component: () => import('@/views/Login.vue'), meta: { public: true, title: '登录' } },
    {
      path: '/',
      component: () => import('@/layouts/MainLayout.vue'),
      children: [
        { path: '', redirect: '/services' },
        { path: 'services', component: () => import('@/views/Services.vue'), meta: { title: '服务互助' } },
        { path: 'services/:id', component: () => import('@/views/ServiceDetail.vue'), meta: { title: '服务详情' } },
        { path: 'resources', component: () => import('@/views/Resources.vue'), meta: { title: '资源预约' } },
        { path: 'resources/bookings', component: () => import('@/views/MyResourceBookings.vue'), meta: { title: '我的预约记录' } },
        { path: 'timebank', component: () => import('@/views/TimeBank.vue'), meta: { title: '时间银行' } },
        { path: 'report', component: () => import('@/views/AnnualReport.vue'), meta: { title: '互助年报' } },
        { path: 'exchange', component: () => import('@/views/Exchange.vue'), meta: { title: '时间分商城' } },
        { path: 'exchange/:id', component: () => import('@/views/MallItemDetail.vue'), meta: { title: '商品详情' } },
        { path: 'friends', component: () => import('@/views/Friends.vue'), meta: { title: '好友消息' } },
        { path: 'care', component: () => import('@/views/Care.vue'), meta: { title: '平安打卡' } },
        { path: 'pool', component: () => import('@/views/Pool.vue'), meta: { title: '互助蓄水池' } },
        { path: 'activities', component: () => import('@/views/Activities.vue'), meta: { title: '社区活动' } },
        { path: 'assistant', component: () => import('@/views/Assistant.vue'), meta: { title: 'AI 小助手' } },
        {
          path: 'admin',
          component: () => import('@/layouts/AdminLayout.vue'),
          meta: { admin: true, title: '管理后台' },
          children: [
            { path: '', redirect: '/admin/audit' },
            { path: 'audit', component: () => import('@/views/admin/AdminAudit.vue'), meta: { title: '审核管理' } },
            { path: 'users', component: () => import('@/views/admin/AdminUsers.vue'), meta: { title: '用户管理' } },
            { path: 'volunteers', component: () => import('@/views/admin/AdminVolunteers.vue'), meta: { title: '银龄志愿者' } },
            { path: 'resources', component: () => import('@/views/admin/AdminResources.vue'), meta: { title: '资源管理' } },
            { path: 'resource-reviews', component: () => import('@/views/admin/AdminResourceReviews.vue'), meta: { title: '归还审核' } },
            { path: 'mall', component: () => import('@/views/admin/AdminMall.vue'), meta: { title: '商城管理' } },
            { path: 'ai', component: () => import('@/views/admin/AdminAi.vue'), meta: { title: 'AI 使用记录' } },
            { path: 'stats', component: () => import('@/views/admin/AdminStats.vue'), meta: { title: '数据看板' } },
            { path: 'care', component: () => import('@/views/admin/AdminCare.vue'), meta: { title: '关怀预警' } },
            { path: 'emergency', component: () => import('@/views/admin/AdminEmergency.vue'), meta: { title: '紧急呼救' } },
            { path: 'pool', component: () => import('@/views/admin/AdminPool.vue'), meta: { title: '蓄水池管理' } },
          ],
        },
      ],
    },
    { path: '/:pathMatch(.*)*', redirect: '/services' },
  ],
})

/** 路由守卫：未登录跳登录页；admin 路由校验管理员角色 */
router.beforeEach((to) => {
  const store = useUserStore()
  document.title = (to.meta.title ? to.meta.title + ' · ' : '') + '时间银行平台'
  if (to.meta.public) {
    return store.isLoggedIn ? '/' : true
  }
  if (!store.isLoggedIn) {
    return { path: '/login' }
  }
  if (to.meta.admin && !store.isAdmin) {
    return { path: '/services' }
  }
  return true
})

export default router

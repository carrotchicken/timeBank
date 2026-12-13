/**
 * Pinia 用户状态：登录态、角色权限、余额刷新
 */
import { defineStore } from 'pinia'
import { authApi } from '@/api/modules'
import type { Role, User } from '@/api/types'
import { applyPreferences } from '@/utils/preferences'

interface UserState {
  token: string
  user: User | null
}

export const useUserStore = defineStore('user', {
  state: (): UserState => ({
    token: localStorage.getItem('token') || '',
    user: JSON.parse(localStorage.getItem('user') || 'null'),
  }),
  getters: {
    isLoggedIn: (s) => !!s.token,
    role: (s): Role | '' => s.user?.role || '',
    isAdmin: (s) => s.user?.role === 'admin',
    balance: (s) => s.user?.balance ?? 0,
  },
  actions: {
    async login(username: string, password: string) {
      const { access_token, user } = await authApi.login({ username, password })
      this.token = access_token
      this.user = user
      localStorage.setItem('token', access_token)
      localStorage.setItem('user', JSON.stringify(user))
      // 登录后应用该账号保存的主题与字体大小
      applyPreferences(user)
    },
    logout() {
      this.token = ''
      this.user = null
      localStorage.removeItem('token')
      localStorage.removeItem('user')
    },
    /** 刷新用户信息与余额 */
    async refresh() {
      if (!this.token) return
      const me = await authApi.me()
      this.user = { ...this.user, ...me }
      localStorage.setItem('user', JSON.stringify(this.user))
      applyPreferences(this.user)
    },
  },
})

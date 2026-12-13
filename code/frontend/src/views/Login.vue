<template>
  <div class="login-page">
    <div class="login-card">
      <div class="brand">
        <div class="brand-icon">⏰</div>
        <h1>时间银行</h1>
        <p>社区互助养老与资源共享平台</p>
      </div>
      <el-tabs v-model="tab">
        <el-tab-pane label="登录" name="login">
          <el-form :model="loginForm" label-position="top" size="large" @submit.prevent="onLogin">
            <el-form-item label="用户名">
              <el-input v-model="loginForm.username" placeholder="请输入用户名" autofocus />
            </el-form-item>
            <el-form-item label="密码">
              <el-input v-model="loginForm.password" type="password" show-password placeholder="请输入密码" @keyup.enter="onLogin" />
            </el-form-item>
            <el-button type="primary" size="large" class="submit" :loading="loading" @click="onLogin">
              登 录
            </el-button>
          </el-form>
        </el-tab-pane>
        <el-tab-pane label="注册" name="register">
          <el-form :model="regForm" label-position="top" size="large">
            <el-form-item label="用户名">
              <el-input v-model="regForm.username" placeholder="3-50位字母数字" />
            </el-form-item>
            <el-form-item label="真实姓名">
              <el-input v-model="regForm.real_name" placeholder="请输入真实姓名" />
            </el-form-item>
            <el-form-item label="密码">
              <el-input v-model="regForm.password" type="password" show-password placeholder="至少6位" />
            </el-form-item>
            <el-form-item label="角色">
              <el-radio-group v-model="regForm.role">
                <el-radio value="elder">老人</el-radio>
                <el-radio value="volunteer">志愿者</el-radio>
              </el-radio-group>
            </el-form-item>
            <el-button type="success" size="large" class="submit" :loading="loading" @click="onRegister">
              注 册
            </el-button>
          </el-form>
        </el-tab-pane>
      </el-tabs>
      <div class="demo-tip">
        演示账号：老人 zhang / 志愿者 li / 管理员 admin（密码均 123456）
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { authApi } from '@/api/modules'
import { useUserStore } from '@/stores/user'

const router = useRouter()
const userStore = useUserStore()
const tab = ref('login')
const loading = ref(false)

const loginForm = reactive({ username: '', password: '' })
const regForm = reactive({ username: '', real_name: '', password: '', role: 'elder' })

async function onLogin() {
  if (!loginForm.username || !loginForm.password) {
    ElMessage.warning('请输入用户名和密码')
    return
  }
  loading.value = true
  try {
    await userStore.login(loginForm.username, loginForm.password)
    ElMessage.success('登录成功')
    router.push(userStore.isAdmin ? '/admin' : '/services')
  } finally {
    loading.value = false
  }
}

async function onRegister() {
  if (!regForm.username || !regForm.real_name || regForm.password.length < 6) {
    ElMessage.warning('请完整填写信息（密码至少6位）')
    return
  }
  loading.value = true
  try {
    await authApi.register(regForm)
    ElMessage.success('注册成功，请登录')
    tab.value = 'login'
    loginForm.username = regForm.username
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-page {
  height: 100vh; display: flex; align-items: center; justify-content: center;
  background: #2b6cb0;
}
.login-card {
  width: 420px; background: #fff; border-radius: 12px; padding: 36px 40px;
  box-shadow: 0 20px 60px rgba(0,0,0,.25);
}
.brand { text-align: center; margin-bottom: 24px; }
.brand-icon { font-size: 44px; }
.brand h1 { font-size: 26px; margin: 8px 0 4px; color: #2b6cb0; }
.brand p { color: #909399; font-size: 14px; }
.submit { width: 100%; margin-top: 8px; }
.demo-tip {
  margin-top: 16px; font-size: 12px; color: #909399; text-align: center;
  background: #f5f7fa; border-radius: 6px; padding: 8px;
}

@media (max-width: 768px) {
  .login-page { padding: 16px; align-items: flex-start; padding-top: 8vh; }
  .login-card { width: 100%; max-width: 420px; padding: 24px 20px; }
  .brand-icon { font-size: 38px; }
  .brand h1 { font-size: 23px; }
  .el-form-item { margin-bottom: 16px; }
}
</style>

import { fileURLToPath, URL } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// 开发环境代理：/api 请求（含 WebSocket）与 /media 静态资源（电台录音）转发到 FastAPI 后端
export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    port: 5173,
    host: true,               // 允许同一局域网内的手机访问（手机调试/演示用）
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        ws: true,               // 紧急呼救 WebSocket 实时推送
      },
      '/media': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,     // 电台录音等静态文件
      },
    },
  },
})

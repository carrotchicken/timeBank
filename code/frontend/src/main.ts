import { createApp } from 'vue'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import App from './App.vue'
import router from './router'
import './styles/theme.css'    // 主题与页面底色
import './styles/mobile.css'   // 移动端适配（≤768px）
import { loadLocalPreferences } from './utils/preferences'

// 启动时先恢复本机保存的主题与字体大小（避免刷新闪烁）
loadLocalPreferences()

const app = createApp(App)
app.use(createPinia())
app.use(router)
app.use(ElementPlus, { locale: zhCn })
app.mount('#app')

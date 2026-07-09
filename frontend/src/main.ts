import { createApp } from 'vue'
import { createPinia } from 'pinia'
import piniaPluginPersistedstate from 'pinia-plugin-persistedstate'
import { MotionPlugin } from '@vueuse/motion'
import { autoAnimatePlugin } from '@formkit/auto-animate/vue'
import 'virtual:uno.css'
import 'vant/lib/index.css'
import './styles/global.css'

import App from './App.vue'
import { router } from './router'

const pinia = createPinia()
pinia.use(piniaPluginPersistedstate)

const app = createApp(App)
app.use(pinia)
app.use(router)
app.use(MotionPlugin)          // v-motion 声明式进出场
app.use(autoAnimatePlugin)     // v-auto-animate 列表/条件渲染自动过渡
app.mount('#app')

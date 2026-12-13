import { createApp } from 'vue'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'
import zhCn from 'element-plus/dist/locale/zh-cn.mjs'

import { useAccountStore } from './stores/account'
import App from './App.vue'
import KnowledgeTag from './components/KnowledgeTag.vue'
import ListActions from './components/ListActions.vue'
import router from './router'
import './styles/variables.css'

const app = createApp(App)

// 注册所有图标
for (const [key, component] of Object.entries(ElementPlusIconsVue)) {
  app.component(key, component)
}

app.component('KnowledgeTag', KnowledgeTag)
app.component('ListActions', ListActions)
const pinia = createPinia()
app.use(pinia)
app.use(router)
app.use(ElementPlus, { locale: zhCn })

useAccountStore(pinia).load().finally(() => app.mount('#app'))

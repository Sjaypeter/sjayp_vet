import { createApp } from 'vue'
import App from './App.vue'
import router from './router'
import { loadSession } from './session'
import './style.css'

document.documentElement.setAttribute('data-theme', 'light')

loadSession().finally(() => {
	createApp(App).use(router).mount('#app')
})
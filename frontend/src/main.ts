import {createApp} from 'vue'
import {createPinia} from 'pinia'
import PrimeVue from 'primevue/config'
import Aura from '@primeuix/themes/aura'
import App from './App.vue'
import './style.css'
createApp(App).use(createPinia()).use(PrimeVue,{theme:{preset:Aura,options:{darkModeSelector:false}}}).mount('#app')
if(import.meta.env.PROD && 'serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js')

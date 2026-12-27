import {defineConfig} from '@playwright/test'
export default defineConfig({
 testDir:'./e2e',workers:1,timeout:45000,
 use:{baseURL:process.env.E2E_URL||'http://127.0.0.1:5173',trace:'retain-on-failure',screenshot:'only-on-failure',
 launchOptions:process.env.CHROMIUM_EXECUTABLE?{executablePath:process.env.CHROMIUM_EXECUTABLE,args:['--no-sandbox','--disable-dev-shm-usage','--single-process','--no-zygote']}:{}},
 reporter:[['list'],['html',{open:'never'}]],
 outputDir:'test-results',
})

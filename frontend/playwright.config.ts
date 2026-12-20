import {defineConfig} from '@playwright/test'

const real=process.env.TEST_REAL==='true'
export default defineConfig({
  testDir:'./tests',
  testMatch:real?'real.spec.ts':'demo.spec.ts',
  fullyParallel:false,
  workers:1,
  use:{
    baseURL:'http://127.0.0.1:5178',
    viewport:{width:1440,height:1000},
    launchOptions:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE?{executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE}:{},
    trace:'retain-on-failure',
  },
  webServer:{
    command:'npm run dev -- --port 5178 --strictPort',
    url:'http://127.0.0.1:5178',
    env:{VITE_DEMO:real?'false':'true'},
    reuseExistingServer:false,
    timeout:30000,
  },
})

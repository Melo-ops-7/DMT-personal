import { fileURLToPath, URL } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url))
    }
  },
  server: {
    port: 5174,
    host: '127.0.0.1',
    proxy: {
      // 原项目的后端
      '/api': {
        target: process.env.VITE_API_PROXY_TARGET || 'http://127.0.0.1:8001',
        changeOrigin: true
      },
      // 大码头平台：登录 / 会员信息 / 已购课程（和旧前端同一套上游）
      '/educenter': {
        target: 'https://www.mbz-edu.cn',
        changeOrigin: true,
        secure: false
      },
      '/eduservice': {
        target: 'https://www.mbz-edu.cn',
        changeOrigin: true,
        secure: false
      },
      '/eduvod': {
        target: 'https://www.mbz-edu.cn',
        changeOrigin: true,
        secure: false
      }
    }
  }
})

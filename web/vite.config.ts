import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
export default defineConfig({ base: '/next/', plugins: [vue()], build: { target: 'es2020' } })

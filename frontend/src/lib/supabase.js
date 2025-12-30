// Supabase 客户端配置
import { createClient } from '@supabase/supabase-js'

// 从环境变量获取配置 (Vite 使用 import.meta.env)
const supabaseUrl = import.meta.env.VITE_SUPABASE_URL
const supabaseAnonKey = import.meta.env.VITE_SUPABASE_ANON_KEY

if (!supabaseUrl || !supabaseAnonKey) {
  console.error('缺少 Supabase 环境变量配置')
}

export const supabase = createClient(supabaseUrl, supabaseAnonKey)

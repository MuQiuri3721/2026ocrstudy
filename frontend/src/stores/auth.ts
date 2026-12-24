import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import type { UserProfile } from '@/types/domain'

const TOKEN_KEY = 'zhiyue_token'
const DEMO_KEY = 'zhiyue_demo_mode_v2'
const PROFILE_KEY = 'zhiyue_profile'
const LIVE_TOKEN_BACKUP_KEY = 'zhiyue_live_token_backup'
const LIVE_PROFILE_BACKUP_KEY = 'zhiyue_live_profile_backup'

export const useAuthStore = defineStore('auth', () => {
  const token = ref<string>(localStorage.getItem(TOKEN_KEY) || '')
  const demoMode = ref<boolean>(localStorage.getItem(DEMO_KEY) === 'true')
  const profile = ref<UserProfile | null>(
    (() => {
      try {
        const raw = localStorage.getItem(PROFILE_KEY)
        return raw ? (JSON.parse(raw) as UserProfile) : null
      } catch {
        return null
      }
    })()
  )

  const isAuthenticated = computed(() => Boolean(token.value) || demoMode.value)

  function setSession(newToken: string, user: UserProfile, isDemo = false) {
    if (!isDemo) {
      localStorage.removeItem(LIVE_TOKEN_BACKUP_KEY)
      localStorage.removeItem(LIVE_PROFILE_BACKUP_KEY)
    }
    token.value = newToken
    profile.value = user
    demoMode.value = isDemo
    localStorage.setItem(TOKEN_KEY, newToken)
    localStorage.setItem(PROFILE_KEY, JSON.stringify(user))
    localStorage.setItem(DEMO_KEY, String(isDemo))
  }

  function enterDemoMode() {
    if (token.value && !token.value.startsWith('demo-jwt') && profile.value) {
      localStorage.setItem(LIVE_TOKEN_BACKUP_KEY, token.value)
      localStorage.setItem(LIVE_PROFILE_BACKUP_KEY, JSON.stringify(profile.value))
    }
    setSession(
      'demo-jwt-zhiyue-2026',
      {
        userId: 1001,
        username: 'demo_student',
        email: 'demo@zhiyue.local',
        nickname: '示例同学 · 课程复盘'
      },
      true
    )
  }

  function restoreLiveSession(): boolean {
    if (token.value && !token.value.startsWith('demo-jwt')) {
      setDemoMode(false)
      return true
    }
    const savedToken = localStorage.getItem(LIVE_TOKEN_BACKUP_KEY) || ''
    const savedProfileRaw = localStorage.getItem(LIVE_PROFILE_BACKUP_KEY)
    if (savedToken && !savedToken.startsWith('demo-jwt') && savedProfileRaw) {
      try {
        const savedProfile = JSON.parse(savedProfileRaw) as UserProfile
        setSession(savedToken, savedProfile, false)
        return true
      } catch {
        // ignore corrupt backup
      }
    }
    return false
  }

  function setDemoMode(enabled: boolean) {
    demoMode.value = enabled
    localStorage.setItem(DEMO_KEY, String(enabled))
    if (enabled && !profile.value) {
      enterDemoMode()
    }
  }

  function logout() {
    token.value = ''
    profile.value = null
    demoMode.value = false
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(PROFILE_KEY)
    localStorage.removeItem(LIVE_TOKEN_BACKUP_KEY)
    localStorage.removeItem(LIVE_PROFILE_BACKUP_KEY)
    localStorage.setItem(DEMO_KEY, 'false')
  }

  // 真实 token 优先于演示标记：避免登录过真实账号、却被残留的 demo 标记挡住真实数据
  if (token.value && !token.value.startsWith('demo-jwt') && demoMode.value) {
    demoMode.value = false
    localStorage.setItem(DEMO_KEY, 'false')
  }

  // 反过来的脏状态：残留的演示 token 但已退出演示 → 清掉，回登录页，避免拿着假 token 打真接口
  if (!demoMode.value && token.value.startsWith('demo-jwt')) {
    token.value = ''
    profile.value = null
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(PROFILE_KEY)
  }

  // 默认初始化演示画像，保证首次打开即可流畅浏览或切换真实登录
  if (demoMode.value && !profile.value) {
    enterDemoMode()
  }

  return {
    token,
    demoMode,
    profile,
    isAuthenticated,
    setSession,
    enterDemoMode,
    restoreLiveSession,
    setDemoMode,
    logout
  }
})

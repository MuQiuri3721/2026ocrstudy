import { Capacitor } from '@capacitor/core'
import { App as CapApp } from '@capacitor/app'
import { Haptics, ImpactStyle } from '@capacitor/haptics'
import { StatusBar, Style } from '@capacitor/status-bar'
import type { Router } from 'vue-router'
import { toast } from 'vue-sonner'

let nativeInitialized = false
let lastBackPressAt = 0

export function isNativeApp(): boolean {
  try {
    return Capacitor.isNativePlatform()
  } catch {
    return false
  }
}

export async function triggerNativeHaptic(level: 'light' | 'medium' = 'light'): Promise<void> {
  if (!isNativeApp()) return
  try {
    await Haptics.impact({
      style: level === 'medium' ? ImpactStyle.Medium : ImpactStyle.Light
    })
  } catch {
    // 忽略不支持震动马达的设备
  }
}

export function initNativeBridge(router: Router): void {
  if (nativeInitialized || !isNativeApp()) return
  nativeInitialized = true

  document.documentElement.classList.add('zhiyue-native-app')

  void (async () => {
    try {
      await StatusBar.setOverlaysWebView({ overlay: false })
      await StatusBar.setStyle({ style: Style.Dark })
      await StatusBar.setBackgroundColor({ color: '#141E2B' })
    } catch {
      // 某些低版本 WebView 或桌面模拟器不支持 StatusBar 插件
    }
  })()

  void CapApp.addListener('backButton', ({ canGoBack }) => {
    const currentPath = router.currentRoute.value.path
    const isRootTab = currentPath === '/' || currentPath === '/login' || currentPath === '/dashboard'
    if (!isRootTab && (canGoBack || window.history.length > 1)) {
      router.back()
      return
    }
    const now = Date.now()
    if (now - lastBackPressAt < 2000) {
      void CapApp.exitApp()
      return
    }
    lastBackPressAt = now
    toast('再按一次返回键退出知阅启思', { duration: 1800 })
  })
}

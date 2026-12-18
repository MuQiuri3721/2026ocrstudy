export type HapticKind = 'light' | 'medium' | 'success' | 'warning'

const HAPTIC_PATTERNS: Record<HapticKind, number | number[]> = {
  light: 10,
  medium: 22,
  success: [14, 40, 20],
  warning: [30, 35, 30]
}

/**
 * 移动端触觉反馈（Android Chrome / PWA 原生支持，桌面或不支持浏览器安全忽略）。
 */
export function triggerHaptic(kind: HapticKind = 'light'): boolean {
  if (typeof navigator === 'undefined' || typeof navigator.vibrate !== 'function') {
    return false
  }
  try {
    return navigator.vibrate(HAPTIC_PATTERNS[kind])
  } catch {
    return false
  }
}

export interface StudySharePayload {
  title: string
  text: string
  url?: string
}

/**
 * 优先调用手机系统原生分享面板（Web Share API），桌面或不支持环境自动回落到剪贴板复制。
 */
export async function shareStudySummary(
  payload: StudySharePayload
): Promise<'shared' | 'copied' | 'failed'> {
  if (typeof navigator !== 'undefined' && typeof navigator.share === 'function') {
    try {
      await navigator.share({
        title: payload.title,
        text: payload.text,
        url: payload.url
      })
      return 'shared'
    } catch (err) {
      if (err instanceof Error && err.name === 'AbortError') {
        return 'failed'
      }
    }
  }

  const fullText = [payload.title, payload.text, payload.url].filter(Boolean).join('\n')
  if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(fullText)
      return 'copied'
    } catch {
      return 'failed'
    }
  }
  return 'failed'
}

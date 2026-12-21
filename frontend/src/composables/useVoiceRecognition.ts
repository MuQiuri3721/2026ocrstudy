import { ref } from 'vue'

interface Recognition {
  lang: string
  interimResults: boolean
  maxAlternatives: number
  onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null
  onerror: ((event: { error?: string }) => void) | null
  onend: (() => void) | null
  start(): void
  stop(): void
}

type RecognitionConstructor = new () => Recognition

export function useVoiceRecognition(onTranscript: (text: string) => void, onError: (message: string) => void) {
  const host = typeof window === 'undefined' ? undefined : window as unknown as {
    SpeechRecognition?: RecognitionConstructor
    webkitSpeechRecognition?: RecognitionConstructor
  }
  const Ctor = host?.SpeechRecognition || host?.webkitSpeechRecognition
  const supported = Boolean(Ctor)
  const listening = ref(false)
  let active: Recognition | null = null

  function stop() {
    const current = active
    active = null
    listening.value = false
    if (current) {
      current.onresult = current.onerror = current.onend = null
      try { current.stop() } catch { /* 浏览器可能已结束识别。 */ }
    }
  }

  function start() {
    if (!Ctor) {
      onError('当前浏览器不支持语音识别，请使用文字输入')
      return
    }
    if (listening.value) return
    try {
      const current = new Ctor()
      active = current
      current.lang = 'zh-CN'
      current.interimResults = false
      current.maxAlternatives = 1
      current.onresult = (event) => {
        const text = event.results?.[0]?.[0]?.transcript?.trim()
        stop()
        if (text) onTranscript(text)
      }
      current.onerror = (event) => {
        stop()
        onError(event.error === 'not-allowed'
          ? '麦克风权限未开启，请允许麦克风访问后重试'
          : '语音识别未成功，请重试或使用文字输入')
      }
      current.onend = stop
      listening.value = true
      current.start()
    } catch {
      stop()
      onError('无法启动语音识别，请重试或使用文字输入')
    }
  }

  return { supported, listening, start, stop }
}

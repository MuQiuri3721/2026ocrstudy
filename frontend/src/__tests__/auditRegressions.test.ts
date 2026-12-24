import { beforeEach, describe, expect, it } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { useAuthStore } from '@/stores/auth'
import { parseMarkdown } from '@/utils/markdownBlocks'
import { adaptLiveMasteryOverview, adaptLiveAnalysis } from '@/api/liveAdapters'

describe('audit regressions', () => {
  beforeEach(() => {
    const store = new Map<string, string>()
    Object.defineProperty(globalThis, 'localStorage', {
      configurable: true,
      value: {
        getItem: (k: string) => store.get(k) ?? null,
        setItem: (k: string, v: string) => {
          store.set(k, String(v))
        },
        removeItem: (k: string) => {
          store.delete(k)
        },
        clear: () => {
          store.clear()
        }
      }
    })
    setActivePinia(createPinia())
  })

  it('parses inline $$...$$ without producing empty $ math tokens', () => {
    const { blocks } = parseMarkdown('行内块公式 $$a^2 + b^2 = c^2$$ 结束')
    expect(blocks[0].type).toBe('para')
    if (blocks[0].type === 'para') {
      expect(blocks[0].inlines.some((seg) => seg.type === 'math' && seg.value === 'a^2 + b^2 = c^2')).toBe(true)
    }
  })

  it('preserves live JWT and profile when toggling to demo mode and back', () => {
    const auth = useAuthStore()
    auth.setSession('real-jwt-token', {
      userId: 7,
      username: 'alice',
      email: 'alice@example.com',
      nickname: 'Alice'
    })
    auth.enterDemoMode()
    expect(auth.demoMode).toBe(true)
    expect(auth.token).toBe('demo-jwt-zhiyue-2026')

    const restored = auth.restoreLiveSession()
    expect(restored).toBe(true)
    expect(auth.demoMode).toBe(false)
    expect(auth.token).toBe('real-jwt-token')
    expect(auth.profile?.username).toBe('alice')
  })

  it('does not fabricate analyzedTasks from distribution counts', () => {
    const overview = adaptLiveMasteryOverview({
      overallMastery: 0.62,
      distribution: [{ bucket: 'mastered', count: 5 }]
    })
    expect(overview.analyzedTasks).toBe(0)
  })

  it('keeps empty errorType instead of fabricating 待确认 when omitted', () => {
    const bundle = adaptLiveAnalysis({
      items: [{ questionId: 10, qid: 'Q1', claimsJson: '[]', isRefused: false }]
    }, 1)
    expect(bundle.questionAnalyses[0].errorType).toBe('')
  })
})

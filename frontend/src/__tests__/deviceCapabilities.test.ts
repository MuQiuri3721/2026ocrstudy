import { describe, expect, it, vi } from 'vitest'
import { shareStudySummary, triggerHaptic } from '@/utils/deviceCapabilities'

describe('deviceCapabilities', () => {
  it('triggerHaptic safely calls navigator.vibrate when present and skips otherwise', () => {
    const orig = navigator.vibrate
    const spy = vi.fn().mockReturnValue(true)
    Object.defineProperty(navigator, 'vibrate', { value: spy, configurable: true })
    expect(triggerHaptic('success')).toBe(true)
    expect(spy).toHaveBeenCalledWith([14, 40, 20])

    Object.defineProperty(navigator, 'vibrate', { value: undefined, configurable: true })
    expect(triggerHaptic('light')).toBe(false)

    Object.defineProperty(navigator, 'vibrate', { value: orig, configurable: true })
  })

  it('shareStudySummary falls back to clipboard when navigator.share is unavailable', async () => {
    const origShare = navigator.share
    const origClip = navigator.clipboard
    Object.defineProperty(navigator, 'share', { value: undefined, configurable: true })
    const writeText = vi.fn().mockResolvedValue(undefined)
    Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true })

    const outcome = await shareStudySummary({ title: '知阅启思', text: '高等数学掌握度 78%' })
    expect(outcome).toBe('copied')
    expect(writeText).toHaveBeenCalledWith('知阅启思\n高等数学掌握度 78%')

    Object.defineProperty(navigator, 'share', { value: origShare, configurable: true })
    Object.defineProperty(navigator, 'clipboard', { value: origClip, configurable: true })
  })
})

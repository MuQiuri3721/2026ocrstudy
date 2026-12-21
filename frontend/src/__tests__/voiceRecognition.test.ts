import { afterEach, describe, expect, it, vi } from 'vitest'
import { useVoiceRecognition } from '@/composables/useVoiceRecognition'

afterEach(() => vi.unstubAllGlobals())

function setup(failStart = false) {
  let engine: any
  class FakeRecognition {
    onresult: any
    onerror: any
    onend: any
    start = vi.fn(() => { if (failStart) throw new Error('unavailable') })
    stop = vi.fn()
    constructor() { engine = this }
  }
  vi.stubGlobal('window', { SpeechRecognition: FakeRecognition })
  const transcript = vi.fn()
  const error = vi.fn()
  const voice = useVoiceRecognition(transcript, error)
  voice.start()
  return { voice, engine, transcript, error }
}

describe('voice input lifecycle', () => {
  it('never pretends to listen on an unsupported browser', () => {
    vi.stubGlobal('window', {})
    const error = vi.fn()
    const voice = useVoiceRecognition(vi.fn(), error)
    voice.start()
    expect(voice.supported).toBe(false)
    expect(voice.listening.value).toBe(false)
    expect(error).toHaveBeenCalledOnce()
  })

  it('returns the actual recognition transcript and releases the session', () => {
    const { voice, engine, transcript } = setup()
    expect(voice.listening.value).toBe(true)
    engine.onresult({ results: [[{ transcript: '  函数单调性  ' }]] })
    expect(transcript).toHaveBeenCalledWith('函数单调性')
    expect(voice.listening.value).toBe(false)
    expect(engine.stop).toHaveBeenCalledOnce()
  })

  it('stops listening after a permission denial instead of keeping a fake animation', () => {
    const { voice, engine, error } = setup()
    engine.onerror({ error: 'not-allowed' })
    expect(voice.listening.value).toBe(false)
    expect(error).toHaveBeenCalledWith(expect.stringContaining('权限'))
  })

  it('cleans up when the browser fails to start recognition', () => {
    const { voice, error } = setup(true)
    expect(voice.listening.value).toBe(false)
    expect(error).toHaveBeenCalledOnce()
  })

  it('ignores late recognition events after leaving the page', () => {
    const { voice, engine, transcript } = setup()
    voice.stop()
    expect(engine.onresult).toBeNull()
    expect(voice.listening.value).toBe(false)
    expect(transcript).not.toHaveBeenCalled()
  })
})

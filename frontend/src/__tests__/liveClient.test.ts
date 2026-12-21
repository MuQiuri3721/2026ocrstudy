import { afterEach, describe, expect, it, vi } from 'vitest'
import { AI_REQUEST_TIMEOUT_MS, NOTE_OCR_TIMEOUT_MS, api, http } from '@/api/client'

vi.mock('@/stores/auth', () => ({ useAuthStore: () => ({ demoMode: false }) }))
vi.mock('vue-sonner', () => ({ toast: { error: vi.fn(), success: vi.fn(), info: vi.fn() } }))

afterEach(() => vi.restoreAllMocks())

describe('live task archive', () => {
  it('loads every backend page so older tasks remain searchable', async () => {
    const first = Array.from({ length: 50 }, (_, i) => ({ id: i + 1, subject: 'math_high' }))
    const get = vi.spyOn(http, 'get')
      .mockResolvedValueOnce({ data: { code: 0, data: { records: first, total: 51 } } })
      .mockResolvedValueOnce({ data: { code: 0, data: { records: [{ id: 51 }], total: 51 } } })

    const tasks = await api.listTasks('SUCCEEDED', 'math_high')

    expect(tasks).toHaveLength(51)
    expect(tasks[50].id).toBe(51)
    expect(get).toHaveBeenNthCalledWith(2, '/tasks', {
      params: { page: 2, size: 50, status: 'SUCCEEDED', subject: 'math_high' }
    })
  })

  it('propagates a later-page failure instead of presenting an incomplete archive', async () => {
    vi.spyOn(http, 'get')
      .mockResolvedValueOnce({ data: { code: 0, data: { records: [{ id: 1 }], total: 2 } } })
      .mockRejectedValueOnce(new Error('网络中断'))
    await expect(api.listTasks()).rejects.toThrow('网络中断')
  })

  it('accepts an empty archive without inventing tasks', async () => {
    vi.spyOn(http, 'get').mockResolvedValue({ data: { code: 0, data: { records: [], total: 0 } } })
    expect(await api.listTasks()).toEqual([])
  })
})

describe('AI request budgets', () => {
  it('gives AI operations a longer budget while retaining the normal API timeout', async () => {
    const post = vi.spyOn(http, 'post').mockResolvedValue({ data: { code: 0, data: {} } })
    const get = vi.spyOn(http, 'get').mockResolvedValue({ data: { code: 0, data: {} } })
    await api.chat({ mode: 'direct', messages: [{ role: 'user', content: '题目' }] })
    await api.requestSocraticHint(1, 1, '')
    await api.practiceVariant(1, { userAnswer: '2' })
    await api.getLearnerProfile('math_high')
    expect(post.mock.calls.slice(0, 3).map((call) => call[2]?.timeout)).toEqual(Array(3).fill(AI_REQUEST_TIMEOUT_MS))
    expect(get).toHaveBeenCalledWith('/profile/overview', { params: { subject: 'math_high' }, timeout: AI_REQUEST_TIMEOUT_MS })
    expect(AI_REQUEST_TIMEOUT_MS).toBeGreaterThan(65000)
    expect(NOTE_OCR_TIMEOUT_MS).toBeGreaterThan(120000)
    expect(http.defaults.timeout).toBe(15000)
  })
})

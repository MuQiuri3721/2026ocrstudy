import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '@/api/client'

vi.mock('@/stores/auth', () => ({ useAuthStore: () => ({ demoMode: true }) }))
vi.mock('vue-sonner', () => ({ toast: { error: vi.fn(), success: vi.fn(), info: vi.fn() } }))

beforeEach(() => {
  const storage = new Map<string, string>()
  vi.stubGlobal('localStorage', {
    getItem: (key: string) => storage.get(key) || null,
    setItem: (key: string, value: string) => storage.set(key, value)
  })
})
afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals() })

describe('offline note persistence', () => {
  it('retains saved edits across API module reloads and includes them in the Vault and ZIP export', async () => {
    const saved = await api.saveNote({ title: '我的手写复盘', markdown: '# 校对后的笔记\n\n保留公式 $x^2$。' })
    vi.resetModules()
    const reloaded = (await import('@/api/client')).api
    const notes = await reloaded.listUserNotes()
    expect(notes.find((note) => note.id === saved.id)?.content).toContain('$x^2$')
    const vault = await reloaded.getObsidianPreview()
    expect(vault.files.find((file) => file.path === notes[0].noteKey)?.content).toContain('校对后的笔记')
    expect(vault.totalFiles).toBe(vault.files.length)
    const zip = await reloaded.downloadObsidianVault()
    expect(new TextDecoder().decode(await zip.arrayBuffer())).toContain('校对后的笔记')
  })

  it('does not return a successful save when browser storage is full', async () => {
    vi.spyOn(localStorage, 'setItem').mockImplementation(() => { throw new Error('quota') })
    await expect(api.saveNote({ title: '不能丢失', markdown: '保留本段' })).rejects.toThrow('浏览器无法保存笔记')
  })

  it('rejects empty content without creating a ghost note', async () => {
    await expect(api.saveNote({ title: '空笔记', markdown: '  ' })).rejects.toThrow('笔记内容不能为空')
    expect(await api.listUserNotes()).toEqual([])
  })
})

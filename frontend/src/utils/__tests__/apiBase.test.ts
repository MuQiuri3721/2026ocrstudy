import { describe, expect, it } from 'vitest'
import { resolveApiAssetUrl, resolveApiBaseUrl, resolveApiOrigin } from '../apiBase'

describe('apiBase helpers', () => {
  it('defaults to relative /api in standard web builds', () => {
    expect(resolveApiBaseUrl(undefined)).toBe('/api')
    expect(resolveApiBaseUrl('')).toBe('/api')
    expect(resolveApiOrigin('/api')).toBe('')
    expect(resolveApiAssetUrl('/api/files/12/preview', '/api')).toBe('/api/files/12/preview')
  })

  it('prefixes relative /api asset URLs when built with absolute native API base', () => {
    const base = resolveApiBaseUrl('https://zhiyue.dreamlast.cn/api/')
    expect(base).toBe('https://zhiyue.dreamlast.cn/api')
    expect(resolveApiOrigin(base)).toBe('https://zhiyue.dreamlast.cn')
    expect(resolveApiAssetUrl('/api/files/12/preview', base)).toBe(
      'https://zhiyue.dreamlast.cn/api/files/12/preview'
    )
    expect(resolveApiAssetUrl('https://cdn.example.com/a.png', base)).toBe('https://cdn.example.com/a.png')
    expect(resolveApiAssetUrl('data:image/png;base64,AAA', base)).toBe('data:image/png;base64,AAA')
    expect(resolveApiAssetUrl('demo/paper-2.png', base)).toBe('')
  })
})

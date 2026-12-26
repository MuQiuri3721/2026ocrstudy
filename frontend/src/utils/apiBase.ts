export function resolveApiBaseUrl(raw: string | undefined = import.meta.env.VITE_API_BASE_URL): string {
  const trimmed = typeof raw === 'string' ? raw.trim() : ''
  if (!trimmed) return '/api'
  return trimmed.replace(/\/+$/, '') || '/api'
}

export function resolveApiOrigin(apiBase: string = resolveApiBaseUrl()): string {
  const match = apiBase.match(/^(https?:\/\/[^/]+)/i)
  return match ? match[1] : ''
}

export function resolveApiAssetUrl(
  rawPath: unknown,
  apiBase: string = resolveApiBaseUrl()
): string {
  const s = typeof rawPath === 'string' ? rawPath.trim() : ''
  if (!s) return ''
  if (s.startsWith('http://') || s.startsWith('https://') || s.startsWith('data:')) {
    return s
  }
  if (s.startsWith('/api/')) {
    const origin = resolveApiOrigin(apiBase)
    return origin ? `${origin}${s}` : s
  }
  return ''
}

export const API_BASE_URL = resolveApiBaseUrl()

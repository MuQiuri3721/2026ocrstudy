/**
 * 构建指纹与「旧构建」检测。
 *
 * 背景：生产演示用的是 `vite preview`（静态产物，不热更新）。浏览器标签页一旦打开，
 * 就会一直跑当时加载的那份 bundle；后续重新构建，标签页并不会自动换新。
 * 旧 bundle 意味着旧的动效实现与旧的性能优化，体感就是「滚动卡、切页卡」。
 *
 * 机制：
 * - 构建时把唯一 id 注入 index.html 的 <meta name="zhiyue-build-id">，并产出 build-info.json；
 * - 运行时读取本地 id，再 no-store 拉取服务端 build-info.json，两者不一致即为「跑的是旧包」。
 */

export interface BuildInfo {
  id: string
  builtAt: string
}

const META_NAME = 'zhiyue-build-id'
const INFO_URL = '/build-info.json'

/** 当前页面实际加载的构建 id（dev 模式无指纹，返回空串）。 */
export function localBuildId(): string {
  if (typeof document === 'undefined') return ''
  const el = document.querySelector(`meta[name="${META_NAME}"]`)
  return el?.getAttribute('content') || ''
}

/** 拉取服务端当前构建信息。带时间戳 + no-store，绕开浏览器与代理缓存。 */
export async function fetchRemoteBuild(): Promise<BuildInfo | null> {
  try {
    const res = await fetch(`${INFO_URL}?_=${Date.now()}`, { cache: 'no-store' })
    if (!res.ok) return null
    const data = (await res.json()) as Partial<BuildInfo>
    if (!data || typeof data.id !== 'string' || !data.id) return null
    return { id: data.id, builtAt: typeof data.builtAt === 'string' ? data.builtAt : '' }
  } catch {
    return null
  }
}

/**
 * 检测「当前页面跑的是旧构建」。
 * 返回 null 表示：已是最新、dev 模式、或无法获取服务端信息（此时不打扰用户）。
 */
export async function detectStaleBuild(): Promise<{ local: string; remote: BuildInfo } | null> {
  if (import.meta.env.VITE_CAPACITOR) return null
  const local = localBuildId()
  if (!local) return null
  const remote = await fetchRemoteBuild()
  if (!remote || remote.id === local) return null
  return { local, remote }
}

/** 把「服务端最新构建时间」格式化成人类可读文本。 */
export function formatBuiltAt(iso: string): string {
  if (!iso) return ''
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

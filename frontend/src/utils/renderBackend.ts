/**
 * 渲染后端自检：区分「硬件加速」与「软件渲染（SwiftShader / llvmpipe）」。
 *
 * 背景：本项目在 GPU 合成正常时实测 240 FPS、0 掉帧；
 * 一旦浏览器退回软件渲染（双显卡机器跑在核显、远程桌面 / 虚拟显示器、
 * 或显卡驱动禁用硬件加速），大面积渐变 / 模糊 / 阴影 / canvas 粒子会全部
 * 退化为 CPU 光栅化，整页只有 26–39 FPS，鼠标划过卡片时体感最明显。
 * 这里做一个一次性的轻量检测，把根因直接暴露给使用者。
 */

export type RenderBackend = 'hardware' | 'software' | 'unknown'

let cached: RenderBackend | null = null

/** 通过 WebGL 的 UNMASKED_RENDERER 字符串判断是否走了软件光栅化。 */
export function detectRenderBackend(): RenderBackend {
  if (cached) return cached
  if (typeof window === 'undefined') return 'unknown'
  try {
    const canvas = document.createElement('canvas')
    const gl =
      (canvas.getContext('webgl2') as WebGL2RenderingContext | null) ??
      (canvas.getContext('webgl') as WebGLRenderingContext | null)
    if (!gl) {
      cached = 'unknown'
      return cached
    }
    const ext = gl.getExtension('WEBGL_debug_renderer_info')
    const renderer = ext
      ? String(gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) ?? '')
      : String(gl.getParameter(gl.RENDERER) ?? '')
    const software = /swiftshader|llvmpipe|software|basic render|microsoft basic/i.test(renderer)
    cached = software ? 'software' : 'hardware'
    return cached
  } catch {
    cached = 'unknown'
    return cached
  }
}

/** 渲染后端的中文说明，供界面提示使用。 */
export function renderBackendLabel(backend: RenderBackend): string {
  if (backend === 'software') return '软件渲染（未启用 GPU 硬件加速）'
  if (backend === 'hardware') return '硬件加速'
  return '未知'
}

/**
 * 在页面加载时做一次检测：软件渲染时打一条警告并给 <html> 打标记，
 * 供样式层与开发者排查使用；不会改变任何既有元素的显示。
 */
export function reportRenderBackend(): RenderBackend {
  const backend = detectRenderBackend()
  if (backend === 'software') {
    document.documentElement.dataset.render = 'software'
    console.warn(
      '[知阅启思] 检测到浏览器当前使用**软件渲染**（SwiftShader / llvmpipe）。' +
        '此时大面积渐变、模糊、阴影与 canvas 粒子会全部退化为 CPU 光栅化，' +
        '整页帧率会从 240 FPS 掉到 30 FPS 左右，鼠标划过卡片时最明显。' +
        '解决办法：在浏览器设置里开启「使用图形加速功能」，并在显卡控制面板中把浏览器指定到独立显卡。'
    )
  } else if (backend === 'hardware') {
    document.documentElement.dataset.render = 'hardware'
  }
  return backend
}

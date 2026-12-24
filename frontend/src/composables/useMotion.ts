import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

/**
 * 极简动作层：不引入任何动画框架依赖，只用 rAF + 指针事件。
 * 所有效果在 prefers-reduced-motion 下自动退化为静态。
 */
/* 媒体查询实例缓存：matchMedia 每次调用都会新建一个 MediaQueryList，
   而 reduceMotion 在动效钩子里会被反复调用，缓存后只建一次。 */
let reducedQuery: MediaQueryList | null = null
const reducedMedia = (): MediaQueryList | null => {
  if (typeof window === 'undefined') return null
  if (!reducedQuery) reducedQuery = window.matchMedia('(prefers-reduced-motion: reduce)')
  return reducedQuery
}

export const reduceMotion = () =>
  typeof window !== 'undefined' && (reducedMedia()?.matches ?? false)

const easeOutCubic = (t: number) => 1 - Math.pow(1 - t, 3)

/**
 * 滚动节能开关的配套恢复钩子。
 * 主画布滚动时 html 会挂上 is-scrolling，帧循环据此主动停摆；
 * 停滚之后必须有东西把它们叫醒，否则画布会一直停在最后一帧。
 */
export function useScrollResume(resume: () => void, idle = 200) {
  let cleanup: (() => void) | null = null
  onMounted(() => {
    if (typeof window === 'undefined') return
    let timer = 0
    const onScroll = () => {
      if (timer) window.clearTimeout(timer)
      timer = window.setTimeout(() => {
        timer = 0
        resume()
      }, idle)
    }
    window.addEventListener('scroll', onScroll, { capture: true, passive: true })
    cleanup = () => {
      window.removeEventListener('scroll', onScroll, { capture: true })
      if (timer) window.clearTimeout(timer)
    }
  })
  onBeforeUnmount(() => {
    cleanup?.()
    cleanup = null
  })
}


/** 数字滚动：来源变化时从当前显示值缓动到目标值 */
export function useCountUp(source: () => number, duration = 820) {
  const value = ref(0)
  let raf = 0
  let from = 0
  let startedAt = 0

  const cancel = () => {
    if (raf) cancelAnimationFrame(raf)
    raf = 0
  }

  const run = (to: number) => {
    cancel()
    if (!Number.isFinite(to)) {
      value.value = 0
      return
    }
    if (reduceMotion()) {
      value.value = to
      return
    }
    from = value.value
    startedAt = 0
    const step = (now: number) => {
      if (!startedAt) startedAt = now
      const p = Math.min(1, (now - startedAt) / duration)
      value.value = from + (to - from) * easeOutCubic(p)
      if (p < 1) raf = requestAnimationFrame(step)
      else {
        value.value = to
        raf = 0
      }
    }
    raf = requestAnimationFrame(step)
  }

  watch(source, (next) => run(next))
  onMounted(() => run(source()))
  onBeforeUnmount(cancel)
  return value
}

/** 磁吸：指针靠近时元素向指针偏移，离开弹回 */export function useMagnetic(el: () => HTMLElement | null, strength = 0.22) {
  let cleanup: (() => void) | null = null
  onMounted(() => {
    const node = el()
    if (!node || reduceMotion()) return
    /* 指针事件频率高于帧率，而 getBoundingClientRect 会强制同步布局；
       用 rAF 合并到每帧一次，既保持「跟手」的视觉，又避免高频强制重排。 */
    let pending: PointerEvent | null = null
    let raf = 0
    const apply = () => {
      raf = 0
      const e = pending
      pending = null
      if (!e) return
      const r = node.getBoundingClientRect()
      const dx = e.clientX - (r.left + r.width / 2)
      const dy = e.clientY - (r.top + r.height / 2)
      node.style.transform = `translate3d(${(dx * strength).toFixed(1)}px, ${(dy * strength).toFixed(1)}px, 0)`
    }
    const move = (e: PointerEvent) => {
      pending = e
      if (!raf) raf = requestAnimationFrame(apply)
    }
    const reset = () => {
      if (raf) {
        cancelAnimationFrame(raf)
        raf = 0
      }
      pending = null
      node.style.transform = ''
    }
    node.addEventListener('pointermove', move)
    node.addEventListener('pointerleave', reset)
    cleanup = () => {
      node.removeEventListener('pointermove', move)
      node.removeEventListener('pointerleave', reset)
      if (raf) cancelAnimationFrame(raf)
    }
  })
  onBeforeUnmount(() => {
    cleanup?.()
    cleanup = null
  })
}

/** 卡片 3D 倾斜：跟随指针做很小的俯仰，离开归位 */
export function useTilt(el: () => HTMLElement | null, max = 3.2) {
  let cleanup: (() => void) | null = null
  onMounted(() => {
    const node = el()
    if (!node || reduceMotion()) return
    /* 同 useMagnetic：rAF 合并指针事件，避免高频 getBoundingClientRect 触发强制同步布局 */
    let pending: PointerEvent | null = null
    let raf = 0
    const apply = () => {
      raf = 0
      const e = pending
      pending = null
      if (!e) return
      const r = node.getBoundingClientRect()
      const px = (e.clientX - r.left) / r.width - 0.5
      const py = (e.clientY - r.top) / r.height - 0.5
      node.style.transform = `perspective(1100px) rotateX(${(-py * max).toFixed(2)}deg) rotateY(${(px * max).toFixed(2)}deg)`
    }
    const move = (e: PointerEvent) => {
      pending = e
      if (!raf) raf = requestAnimationFrame(apply)
    }
    const reset = () => {
      if (raf) {
        cancelAnimationFrame(raf)
        raf = 0
      }
      pending = null
      node.style.transform = ''
    }
    node.addEventListener('pointermove', move)
    node.addEventListener('pointerleave', reset)
    cleanup = () => {
      node.removeEventListener('pointermove', move)
      node.removeEventListener('pointerleave', reset)
      if (raf) cancelAnimationFrame(raf)
    }
  })
  onBeforeUnmount(() => {
    cleanup?.()
    cleanup = null
  })
}

/** 卡片聚光：全局指针委托，只给声明了 data-spotlight 的元素写 --mx/--my */
export function useCardSpotlight() {
  let cleanup: (() => void) | null = null
  onMounted(() => {
    if (reduceMotion()) return
    /* rAF 合并：指针事件可高于帧率，而每次都要读一次 getBoundingClientRect（强制同步布局） */
    let pending: PointerEvent | null = null
    let raf = 0
    const apply = () => {
      raf = 0
      const e = pending
      pending = null
      if (!e) return
      const target = e.target as HTMLElement | null
      const card = target?.closest?.('[data-spotlight]') as HTMLElement | null
      if (!card) return
      const r = card.getBoundingClientRect()
      card.style.setProperty('--mx', `${e.clientX - r.left}px`)
      card.style.setProperty('--my', `${e.clientY - r.top}px`)
    }
    const onMove = (e: PointerEvent) => {
      pending = e
      if (!raf) raf = requestAnimationFrame(apply)
    }
    window.addEventListener('pointermove', onMove, { passive: true })
    cleanup = () => {
      window.removeEventListener('pointermove', onMove)
      if (raf) cancelAnimationFrame(raf)
    }
  })
  onBeforeUnmount(() => {
    cleanup?.()
    cleanup = null
  })
}

const SCRAMBLE_POOL = '知阅启思学情诊断看板考纲图谱墨纸朱印'

/**
 * 标题解码：目标文本从左到右逐个「落定」，未落定的位置用同宽汉字乱跳。
 * 只在汉字池里取字，避免拉丁字母造成宽度抖动。
 */
export function useScramble(source: () => string, duration = 1000) {
  const out = ref(source())
  let raf = 0

  const cancel = () => {
    if (raf) cancelAnimationFrame(raf)
    raf = 0
  }

  const run = () => {
    cancel()
    const target = source()
    if (!target || reduceMotion()) {
      out.value = target
      return
    }
    const startedAt = performance.now()
    const step = (now: number) => {
      const p = Math.min(1, (now - startedAt) / duration)
      const keep = Math.floor(p * target.length)
      if (p >= 1) {
        out.value = target
        raf = 0
        return
      }
      let s = target.slice(0, keep)
      for (let i = keep; i < target.length; i += 1) {
        s += SCRAMBLE_POOL[Math.floor(Math.random() * SCRAMBLE_POOL.length)]
      }
      out.value = s
      raf = requestAnimationFrame(step)
    }
    raf = requestAnimationFrame(step)
  }

  watch(source, run, { flush: 'post' })
  onMounted(run)
  onBeforeUnmount(cancel)
  return out
}

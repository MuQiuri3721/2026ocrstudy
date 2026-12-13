import { onBeforeUnmount, onMounted, ref, type Ref } from 'vue'

/**
 * 统一的 Canvas 可见性与节能调度：
 * - 元素滚出视口（IntersectionObserver）或标签页切后台（visibilitychange）时自动暂停 RAF，零后台空转
 * - 回到可见状态时立即恢复渲染回调
 */
export function useCanvasVisibility(
  elRef: Ref<HTMLElement | null>,
  onResume?: () => void
) {
  const isVisible = ref(true)
  let inViewport = true
  let io: IntersectionObserver | null = null

  function sync() {
    const next = inViewport && !document.hidden
    const wasHidden = !isVisible.value
    isVisible.value = next
    if (next && wasHidden) {
      onResume?.()
    }
  }

  function onVisChange() {
    sync()
  }

  onMounted(() => {
    document.addEventListener('visibilitychange', onVisChange)
    if (elRef.value && typeof IntersectionObserver !== 'undefined') {
      io = new IntersectionObserver(
        (entries) => {
          inViewport = entries[0]?.isIntersecting ?? true
          sync()
        },
        { rootMargin: '60px' }
      )
      io.observe(elRef.value)
    }
    sync()
  })

  onBeforeUnmount(() => {
    document.removeEventListener('visibilitychange', onVisChange)
    io?.disconnect()
    io = null
  })

  return { isVisible }
}

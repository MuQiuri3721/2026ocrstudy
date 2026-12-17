import { ref } from 'vue'

/**
 * 页面级「加载失败」状态。
 *
 * 用法（每个数据页三处改动）：
 *   const { error: loadError, capture, clear } = useLoadError('加载历史试卷失败')
 *   ...catch (err) { capture(err) }        // 记录失败（toast 之外再留一份持久态）
 *   clear()                                // 重新加载前清掉
 *   <LoadErrorState v-if="loadError" :message="loadError" @retry="loadTasks" />
 *
 * 要点：失败态必须与空态分开渲染。两者混在一起时，
 * 后端故障会被显示成「暂无数据」，用户既不知道为什么，也无处重试。
 */
export function useLoadError(defaultMessage: string) {
  const error = ref<string | null>(null)

  /** 记录一次失败，返回可直接展示的文案。 */
  function capture(err: unknown, fallback: string = defaultMessage): string {
    const msg = err instanceof Error && err.message ? err.message : fallback
    error.value = msg
    return msg
  }

  /** 清空失败态（重新加载前调用，避免旧错误与新数据并存）。 */
  function clear(): void {
    error.value = null
  }

  return { error, capture, clear }
}

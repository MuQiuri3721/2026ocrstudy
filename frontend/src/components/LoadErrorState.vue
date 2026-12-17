<script setup lang="ts">
import { ServerCrash } from 'lucide-vue-next'

/**
 * 数据加载失败态。
 *
 * 为什么需要它：之前多数页面只在 catch 里弹一个 toast（vue-sonner 4 秒后消失），
 * 然后页面继续显示「空列表 / 暂无数据」。后端一挂，用户看到的就是一张空表，
 * 分不清是「真的没数据」还是「服务挂了」，甚至被空态文案引导去做无用操作
 * （例如归因页提示「请先上传试卷」）。toast 不是错误态，只是通知。
 *
 * 范式参考 KnowledgeView 的 vault-empty 失败态（它是唯一做对的一页），
 * 这里抽成通用组件，让「失败」和「空」在所有页面都能被区分。
 */
withDefaults(
  defineProps<{
    /** 后端返回的原始错误信息 */
    message?: string
    /** 失败态标题 */
    title?: string
    /** 重试按钮文案 */
    retryLabel?: string
    /** 重试进行中 */
    loading?: boolean
  }>(),
  {
    message: '',
    title: '数据没能加载出来',
    retryLabel: '重新加载',
    loading: false
  }
)

const emit = defineEmits<{ (e: 'retry'): void }>()
</script>

<template>
  <div class="load-error" role="alert">
    <div class="load-error__icon"><ServerCrash :size="22" /></div>
    <p class="load-error__title">{{ title }}</p>
    <p class="load-error__desc">
      {{ message || '接口暂时不可用，请确认后端服务已启动后重试。' }}
    </p>
    <el-button type="primary" size="small" :loading="loading" @click="emit('retry')">
      {{ retryLabel }}
    </el-button>
  </div>
</template>

<style scoped>
.load-error {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 26px 20px;
  border: 1px solid var(--border-hairline);
  border-radius: 12px;
  background: var(--bg-surface-inset);
  text-align: center;
}

.load-error__icon {
  color: var(--vermilion);
  opacity: 0.85;
}

.load-error__title {
  margin: 0;
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-primary);
}

.load-error__desc {
  margin: 0;
  max-width: 420px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--ink-secondary);
}
</style>

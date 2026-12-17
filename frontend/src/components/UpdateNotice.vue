<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { detectStaleBuild, formatBuiltAt } from '@/utils/buildVersion'

/**
 * 新版本提示条。
 * 只在「服务器上的构建比当前页面新」时出现；正常情况下完全不渲染，零视觉影响。
 * 出现时绝对定位在底部，不占据布局、不推动既有内容。
 */
const visible = ref(false)
const builtAt = ref('')
const staleId = ref('')

onMounted(async () => {
  const stale = await detectStaleBuild()
  if (!stale) return
  staleId.value = stale.remote.id
  try {
    if (sessionStorage.getItem('zhiyue_update_dismissed') === stale.remote.id) return
  } catch {
    /* 隐私模式等场景下 storage 不可用，忽略即可 */
  }
  builtAt.value = formatBuiltAt(stale.remote.builtAt)
  visible.value = true
})

function reloadNow() {
  try {
    sessionStorage.removeItem('zhiyue_update_dismissed')
  } catch {
    /* ignore */
  }
  window.location.reload()
}

function dismiss() {
  visible.value = false
  try {
    sessionStorage.setItem('zhiyue_update_dismissed', staleId.value)
  } catch {
    /* ignore */
  }
}
</script>

<template>
  <div v-if="visible" class="update-notice" role="status">
    <span class="update-notice__text">
      检测到新版本<template v-if="builtAt">（{{ builtAt }} 构建）</template>，当前页面仍是旧构建，
      可能出现滚动/切换卡顿或功能异常。
    </span>
    <button type="button" class="update-notice__btn update-notice__btn--primary" @click="reloadNow">
      立即刷新
    </button>
    <button type="button" class="update-notice__btn" @click="dismiss">稍后</button>
  </div>
</template>

<style scoped>
.update-notice {
  position: fixed;
  left: 50%;
  bottom: 18px;
  transform: translateX(-50%);
  z-index: 1200;
  display: flex;
  align-items: center;
  gap: 10px;
  width: max-content;
  max-width: min(760px, calc(100vw - 24px));
  padding: 9px 12px;
  border: 1px solid rgba(47, 148, 234, 0.45);
  border-radius: 10px;
  background: rgba(9, 16, 28, 0.95);
  color: var(--ink-secondary);
  font-size: 12px;
  line-height: 1.55;
  box-shadow: 0 10px 30px rgba(3, 8, 16, 0.55);
}

.update-notice__text {
  flex: 1;
  min-width: 0;
}

.update-notice__btn {
  flex-shrink: 0;
  padding: 4px 10px;
  border: 1px solid rgba(47, 148, 234, 0.45);
  border-radius: 999px;
  background: transparent;
  color: var(--primary);
  font-size: 11.5px;
  cursor: pointer;
  white-space: nowrap;
}

.update-notice__btn:hover {
  background: rgba(47, 148, 234, 0.12);
}

.update-notice__btn--primary {
  border-color: var(--primary);
  background: var(--primary);
  color: var(--primary-foreground);
}

.update-notice__btn--primary:hover {
  background: #2682d2;
}
</style>

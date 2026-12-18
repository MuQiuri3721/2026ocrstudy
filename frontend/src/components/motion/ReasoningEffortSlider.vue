<script setup lang="ts">
import { computed, onBeforeUnmount, ref } from 'vue'
import { Compass, Sparkles, Zap } from 'lucide-vue-next'

export type EffortLevel = 'light' | 'socratic' | 'deep'

const props = defineProps<{
  modelValue: EffortLevel
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', val: EffortLevel): void
}>()

const levels: Array<{ id: EffortLevel; label: string; tip: string }> = [
  { id: 'light', label: '轻提示', tip: '点拨关键一步' },
  { id: 'socratic', label: '苏格拉底引导', tip: '循序反问推演' },
  { id: 'deep', label: '深度拆解', tip: '完整规范解答' }
]

const stretching = ref(false)
let stretchTimer: number | null = null

const activeIdx = computed(() => {
  const i = levels.findIndex((l) => l.id === props.modelValue)
  return i === -1 ? 1 : i
})

function select(id: EffortLevel) {
  if (id === props.modelValue) return
  stretching.value = true
  if (stretchTimer) window.clearTimeout(stretchTimer)
  stretchTimer = window.setTimeout(() => {
    stretching.value = false
  }, 260)
  emit('update:modelValue', id)
}

onBeforeUnmount(() => {
  if (stretchTimer) window.clearTimeout(stretchTimer)
})
</script>

<template>
  <div class="effort-slider" role="radiogroup" aria-label="思维讲解深度">
    <div class="effort-stars" aria-hidden="true" />
    <span
      class="effort-thumb"
      :class="[`tier-${modelValue}`, { 'is-stretching': stretching }]"
      :style="{ transform: `translateX(${activeIdx * 100}%)` }"
      aria-hidden="true"
    />
    <button
      v-for="item in levels"
      :key="item.id"
      type="button"
      role="radio"
      :aria-checked="modelValue === item.id"
      :title="item.tip"
      class="effort-btn"
      :class="{ 'is-active': modelValue === item.id }"
      @click="select(item.id)"
    >
      <Zap v-if="item.id === 'light'" :size="12" />
      <Compass v-else-if="item.id === 'socratic'" :size="12" />
      <Sparkles v-else :size="12" />
      <span>{{ item.label }}</span>
    </button>
  </div>
</template>

<style scoped>
.effort-slider {
  position: relative;
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  padding: 3px;
  border-radius: 10px;
  background: rgba(13, 22, 34, 0.88);
  border: 1px solid rgba(64, 96, 130, 0.52);
  overflow: hidden;
  min-width: 288px;
}

.effort-stars {
  position: absolute;
  inset: 0;
  background-image:
    radial-gradient(1px 1px at 14% 35%, rgba(160, 218, 255, 0.55), transparent),
    radial-gradient(1px 1px at 42% 72%, rgba(94, 234, 212, 0.5), transparent),
    radial-gradient(1px 1px at 78% 28%, rgba(160, 218, 255, 0.5), transparent),
    radial-gradient(1.5px 1.5px at 90% 68%, rgba(125, 211, 252, 0.45), transparent);
  opacity: 0.7;
  pointer-events: none;
  will-change: transform, opacity;
  animation: star-drift 8s linear infinite;
}

@keyframes star-drift {
  0%, 100% { transform: translate3d(0, 0, 0); opacity: 0.55; }
  50% { transform: translate3d(4px, 0, 0); opacity: 0.9; }
}

.effort-thumb {
  position: absolute;
  top: 3px;
  bottom: 3px;
  left: 3px;
  width: calc((100% - 6px) / 3);
  border-radius: 7px;
  background: linear-gradient(135deg, rgba(75, 163, 227, 0.32), rgba(61, 165, 153, 0.24));
  border: 1px solid rgba(114, 196, 250, 0.5);
  box-shadow:
    inset 0 1px 0 rgba(215, 240, 255, 0.35),
    0 2px 10px rgba(34, 114, 178, 0.28);
  transition: transform 0.34s cubic-bezier(0.34, 1.45, 0.64, 1), filter 0.2s ease;
  pointer-events: none;
}

.effort-thumb.tier-deep {
  background: linear-gradient(135deg, rgba(61, 165, 153, 0.34), rgba(75, 163, 227, 0.28));
  border-color: rgba(94, 234, 212, 0.52);
}

.effort-thumb.is-stretching {
  filter: brightness(1.18);
}

.effort-btn {
  position: relative;
  z-index: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  padding: 5px 10px;
  border: none;
  background: transparent;
  color: #8ca8c5;
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  white-space: nowrap;
  transition: color 0.2s ease;
}

.effort-btn:hover:not(.is-active) {
  color: #cde0f2;
}

.effort-btn.is-active {
  color: #f0f8ff;
  font-weight: 600;
}

@media (max-width: 640px) {
  .effort-slider {
    min-width: 0;
    width: 100%;
  }

  .effort-btn {
    padding: 5px 6px;
    font-size: 11.5px;
    gap: 4px;
  }
}
</style>

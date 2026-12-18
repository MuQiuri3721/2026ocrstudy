<script setup lang="ts">
import { Layers, SkipForward } from 'lucide-vue-next'

defineProps<{
  cardKey: string | number
  remaining: number
  nextTitle?: string
  swapping?: boolean
}>()

const emit = defineEmits<{
  (e: 'skip'): void
}>()
</script>

<template>
  <div class="swap-deck">
    <div v-if="remaining > 2" class="deck-ghost deck-ghost--2" aria-hidden="true" />
    <div v-if="remaining > 1" class="deck-ghost deck-ghost--1" aria-hidden="true">
      <span v-if="nextTitle" class="ghost-label">下一题：{{ nextTitle }}</span>
    </div>

    <div class="deck-bar">
      <span class="deck-badge num-tabular">
        <Layers :size="12" />牌堆剩余 {{ remaining }} 张
      </span>
      <button
        v-if="remaining > 1"
        type="button"
        class="deck-skip"
        title="暂将当前卡片切至牌堆底部"
        @click="emit('skip')"
      >
        <SkipForward :size="12" />切至牌底
      </button>
    </div>

    <Transition name="card-swap" mode="out-in">
      <div :key="cardKey" class="deck-front" :class="{ 'is-swapping': swapping }">
        <slot />
      </div>
    </Transition>
  </div>
</template>

<style scoped>
.swap-deck {
  position: relative;
  padding-top: 28px;
  width: 100%;
  max-width: 100%;
  min-width: 0;
  box-sizing: border-box;
}

.deck-bar {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  z-index: 5;
}

.deck-badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11.5px;
  font-weight: 600;
  color: #8ab4d8;
}

.deck-skip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 9px;
  border-radius: 7px;
  border: 1px solid rgba(72, 108, 146, 0.45);
  background: rgba(20, 32, 48, 0.85);
  color: #a9c2dc;
  font-size: 11.5px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.deck-skip:hover {
  border-color: rgba(75, 163, 227, 0.7);
  color: #eef6ff;
  transform: translateX(2px);
}

.deck-ghost {
  position: absolute;
  left: 14px;
  right: 14px;
  top: 32px;
  bottom: -10px;
  border-radius: 16px;
  border: 1px solid rgba(68, 102, 138, 0.35);
  background: rgba(19, 31, 46, 0.72);
  pointer-events: none;
  transition: transform 0.35s cubic-bezier(0.22, 1, 0.36, 1);
}

.deck-ghost--1 {
  transform: translateY(10px) rotate(1.1deg) scale(0.985);
  z-index: 1;
}

.deck-ghost--2 {
  transform: translateY(18px) rotate(-1.3deg) scale(0.965);
  opacity: 0.65;
  z-index: 0;
}

.ghost-label {
  position: absolute;
  right: 14px;
  bottom: 6px;
  font-size: 11.5px;
  color: #6b88a5;
}

.deck-front {
  position: relative;
  z-index: 3;
  width: 100%;
  max-width: 100%;
  min-width: 0;
}

.card-swap-enter-active {
  transition:
    transform 0.36s cubic-bezier(0.22, 1, 0.36, 1),
    opacity 0.28s ease;
}

.card-swap-leave-active {
  transition:
    transform 0.3s cubic-bezier(0.55, 0.06, 0.68, 0.19),
    opacity 0.24s ease;
}

.card-swap-enter-from {
  opacity: 0;
  transform: translateY(16px) scale(0.97);
}

.card-swap-leave-to {
  opacity: 0;
  transform: translateX(52px) rotate(3.5deg) scale(0.94);
}
</style>

<script setup lang="ts">
import { FolderOpen } from 'lucide-vue-next'

export interface FolderCardItem {
  folder: string
  label?: string
  count: number
  previews: string[]
  accent: string
}

defineProps<{
  item: FolderCardItem
  active?: boolean
}>()

const emit = defineEmits<{
  (e: 'select', folder: string): void
}>()
</script>

<template>
  <button
    type="button"
    class="gf-card"
    :class="{ 'is-active': active }"
    :style="{ '--gf-accent': item.accent }"
    @click="emit('select', item.folder)"
  >
    <div class="gf-fan" aria-hidden="true">
      <div
        v-for="(title, idx) in item.previews.slice(0, 3)"
        :key="`${title}-${idx}`"
        class="gf-sheet"
        :class="`gf-sheet--${idx}`"
      >
        <span v-if="idx === Math.min(2, item.previews.length - 1)" class="gf-sheet-line">{{ title }}</span>
      </div>
    </div>

    <div class="gf-pocket">
      <div class="gf-pocket-top">
        <span class="gf-icon"><FolderOpen :size="14" /></span>
        <span class="gf-count num-tabular">{{ item.count }} 篇</span>
      </div>
      <div class="gf-name">{{ item.label || item.folder }}</div>
    </div>
  </button>
</template>

<style scoped>
.gf-card {
  position: relative;
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  min-height: 112px;
  padding: 0;
  border-radius: 14px;
  border: 1px solid rgba(68, 102, 138, 0.42);
  background: linear-gradient(180deg, rgba(21, 33, 49, 0.72) 0%, rgba(16, 26, 39, 0.94) 100%);
  cursor: pointer;
  overflow: hidden;
  text-align: left;
  transition:
    transform 0.28s cubic-bezier(0.22, 1, 0.36, 1),
    border-color 0.25s ease,
    box-shadow 0.28s ease;
}

.gf-card:hover,
.gf-card.is-active {
  transform: translateY(-2px);
  border-color: var(--gf-accent, #4ba3e3);
  box-shadow: 0 10px 24px rgba(8, 15, 25, 0.42);
}

.gf-fan {
  position: relative;
  height: 54px;
  width: 100%;
  pointer-events: none;
}

.gf-sheet {
  position: absolute;
  left: 12px;
  right: 12px;
  bottom: -6px;
  height: 40px;
  padding: 6px 9px;
  border-radius: 8px 8px 4px 4px;
  background: rgba(34, 52, 74, 0.92);
  border: 1px solid rgba(114, 158, 200, 0.35);
  box-shadow: 0 -2px 8px rgba(0, 0, 0, 0.22);
  transform-origin: center bottom;
  transition: transform 0.34s cubic-bezier(0.22, 1, 0.36, 1), opacity 0.24s ease;
}

.gf-sheet--0 {
  transform: translateY(4px) scale(0.92);
  opacity: 0.72;
}

.gf-sheet--1 {
  transform: translateY(8px) scale(0.96);
  opacity: 0.86;
}

.gf-sheet--2 {
  transform: translateY(12px) scale(1);
}

.gf-card:hover .gf-sheet--0,
.gf-card.is-active .gf-sheet--0 {
  transform: translate(-8px, -10px) rotate(-6deg) scale(0.93);
  opacity: 0.92;
}

.gf-card:hover .gf-sheet--1,
.gf-card.is-active .gf-sheet--1 {
  transform: translate(8px, -7px) rotate(5deg) scale(0.96);
  opacity: 0.96;
}

.gf-card:hover .gf-sheet--2,
.gf-card.is-active .gf-sheet--2 {
  transform: translateY(-4px) scale(1.01);
  border-color: color-mix(in srgb, var(--gf-accent, #4ba3e3) 55%, transparent);
}

.gf-sheet-line {
  display: block;
  font-size: 11.5px;
  color: #b7d0e8;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.gf-pocket {
  position: relative;
  z-index: 2;
  padding: 10px 13px 11px;
  background: linear-gradient(180deg, rgba(24, 38, 56, 0.88), rgba(18, 29, 43, 0.98));
  backdrop-filter: blur(10px);
  border-top: 1px solid rgba(110, 152, 194, 0.25);
}

.gf-pocket-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 4px;
}

.gf-icon {
  color: var(--gf-accent, #4ba3e3);
  display: inline-flex;
}

.gf-count {
  font-size: 11px;
  font-weight: 600;
  color: #9bb7d2;
  background: rgba(12, 21, 33, 0.72);
  padding: 1px 7px;
  border-radius: 99px;
  border: 1px solid rgba(75, 114, 152, 0.3);
}

.gf-name {
  font-size: 12.5px;
  font-weight: 600;
  color: #e8f3ff;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
</style>

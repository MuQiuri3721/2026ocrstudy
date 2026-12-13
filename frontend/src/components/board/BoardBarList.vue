<script setup lang="ts">
export interface BoardBarItem {
  id: string
  title: string
  subtitle?: string
  value: number // 0..100
  badge?: string
  color?: string
}

defineProps<{
  items: BoardBarItem[]
}>()

const emit = defineEmits<{
  (e: 'select', item: BoardBarItem): void
}>()

function barTone(item: BoardBarItem): string {
  if (item.color) return item.color
  if (item.value < 50) return 'rgba(217, 107, 118, 0.16)'
  if (item.value < 70) return 'rgba(212, 162, 76, 0.15)'
  return 'rgba(75, 163, 227, 0.15)'
}

function accentTone(item: BoardBarItem): string {
  if (item.value < 50) return '#E07A84'
  if (item.value < 70) return '#D9AE5F'
  return '#5FAEE3'
}
</script>

<template>
  <div class="board-bar-list">
    <button
      v-for="(item, idx) in items"
      :key="item.id"
      type="button"
      class="bar-row"
      @click="emit('select', item)"
    >
      <span
        class="bar-fill"
        :style="{
          width: `${Math.max(10, Math.min(100, item.value))}%`,
          background: barTone(item),
          borderRightColor: accentTone(item)
        }"
      />
      <span class="bar-rank num-tabular">0{{ idx + 1 }}</span>
      <span class="bar-copy">
        <strong class="bar-title">{{ item.title }}</strong>
        <span v-if="item.subtitle" class="bar-sub">{{ item.subtitle }}</span>
      </span>
      <span v-if="item.badge" class="bar-badge">{{ item.badge }}</span>
      <strong class="bar-val num-tabular" :style="{ color: accentTone(item) }">
        {{ Math.round(item.value) }}%
      </strong>
    </button>
  </div>
</template>

<style scoped>
.board-bar-list {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.bar-row {
  position: relative;
  overflow: hidden;
  width: 100%;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 11px;
  border-radius: 6px;
  border: 1px solid var(--border-hairline);
  background: rgba(16, 26, 38, 0.65);
  text-align: left;
  cursor: pointer;
  font-family: var(--font-sans);
  transition: border-color 0.16s ease, transform 0.16s ease;
}

.bar-row:hover {
  border-color: rgba(56, 189, 248, 0.48);
  transform: translateX(2px);
}

.bar-fill {
  position: absolute;
  top: 0;
  bottom: 0;
  left: 0;
  border-right: 2px solid transparent;
  pointer-events: none;
  transition: width 0.7s cubic-bezier(0.16, 1, 0.3, 1);
}

.bar-rank,
.bar-copy,
.bar-badge,
.bar-val {
  position: relative;
  z-index: 1;
}

.bar-rank {
  font-family: var(--font-mono);
  font-size: 10.5px;
  color: var(--ink-subtle);
  flex-shrink: 0;
}

.bar-copy {
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: baseline;
  gap: 8px;
}

.bar-title {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.bar-sub {
  font-size: 11px;
  color: var(--ink-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.bar-badge {
  font-size: 10.5px;
  padding: 1px 6px;
  border-radius: 4px;
  background: rgba(16, 26, 38, 0.75);
  border: 1px solid var(--border-hairline);
  color: var(--ink-secondary);
  white-space: nowrap;
}

.bar-val {
  font-size: 13px;
  font-weight: 700;
  flex-shrink: 0;
}
</style>

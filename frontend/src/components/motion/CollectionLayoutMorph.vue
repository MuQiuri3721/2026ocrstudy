<script setup lang="ts">
import { ref } from 'vue'
import { Layers, LayoutGrid, List } from 'lucide-vue-next'

export interface MorphCardItem {
  id: string
  title: string
  subtitle: string
  badge: string
  meta: string
  active?: boolean
}

defineProps<{
  items: MorphCardItem[]
  title?: string
}>()

const emit = defineEmits<{
  (e: 'select', id: string): void
}>()

const layout = ref<'grid' | 'list' | 'deck'>('grid')
</script>

<template>
  <div class="clm-wrap">
    <div class="clm-head">
      <span class="clm-title">{{ title || '学科分片知识包' }}</span>
      <div class="clm-switcher" role="group" aria-label="切换视图形态">
        <button type="button" :class="{ active: layout === 'list' }" title="列表视图" @click="layout = 'list'">
          <List :size="13" /><span>列表</span>
        </button>
        <button type="button" :class="{ active: layout === 'grid' }" title="卡片行视图" @click="layout = 'grid'">
          <LayoutGrid :size="13" /><span>卡片</span>
        </button>
        <button type="button" :class="{ active: layout === 'deck' }" title="叠放卡组视图" @click="layout = 'deck'">
          <Layers :size="13" /><span>卡组</span>
        </button>
      </div>
    </div>

    <TransitionGroup name="clm-morph" tag="div" class="clm-stage" :class="`mode-${layout}`">
      <button
        v-for="(item, idx) in items"
        :key="item.id"
        type="button"
        class="clm-card"
        :class="{ 'is-active': item.active }"
        :style="{ '--deck-i': idx }"
        @click="emit('select', item.id)"
      >
        <div class="clm-card__top">
          <span class="clm-card__title">{{ item.title }}</span>
          <span class="clm-card__badge num-tabular">{{ item.badge }}</span>
        </div>
        <div class="clm-card__sub">{{ item.subtitle }}</div>
        <div class="clm-card__meta num-tabular">{{ item.meta }}</div>
      </button>
    </TransitionGroup>
  </div>
</template>

<style scoped>
.clm-wrap {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.clm-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.clm-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-primary, #e6eff8);
}

.clm-switcher {
  display: inline-flex;
  gap: 3px;
  padding: 3px;
  border-radius: 9px;
  background: rgba(15, 24, 36, 0.85);
  border: 1px solid rgba(64, 96, 130, 0.45);
}

.clm-switcher button {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 9px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: #8ca8c5;
  font-size: 11.5px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s ease;
}

.clm-switcher button.active {
  background: rgba(75, 163, 227, 0.24);
  color: #eef6ff;
  box-shadow: inset 0 0 0 1px rgba(114, 196, 250, 0.45);
}

.clm-stage {
  display: grid;
  gap: 10px;
  transition: all 0.32s cubic-bezier(0.22, 1, 0.36, 1);
}

.clm-stage.mode-grid {
  grid-template-columns: repeat(auto-fill, minmax(185px, 1fr));
}

.clm-stage.mode-list {
  grid-template-columns: 1fr;
  gap: 6px;
}

.clm-stage.mode-deck {
  display: flex;
  flex-wrap: nowrap;
  overflow-x: auto;
  padding: 16px 8px 18px;
  gap: 0;
}

.clm-card {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 5px;
  padding: 11px 13px;
  border-radius: 11px;
  border: 1px solid rgba(64, 96, 130, 0.42);
  background: rgba(20, 32, 47, 0.88);
  text-align: left;
  cursor: pointer;
  transition:
    transform 0.32s cubic-bezier(0.22, 1, 0.36, 1),
    margin 0.32s cubic-bezier(0.22, 1, 0.36, 1),
    border-color 0.2s ease,
    background-color 0.2s ease,
    box-shadow 0.24s ease;
}

.clm-card:hover,
.clm-card.is-active {
  border-color: rgba(75, 163, 227, 0.72);
  background: rgba(26, 44, 66, 0.95);
  box-shadow: 0 8px 20px rgba(8, 15, 25, 0.38);
}

.mode-list .clm-card {
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  padding: 9px 14px;
}

.mode-list .clm-card__top {
  gap: 10px;
}

.mode-list .clm-card__sub {
  flex: 1;
  margin: 0 12px;
}

.mode-deck .clm-card {
  flex: 0 0 220px;
  width: 220px;
  max-width: 220px;
  min-width: 0;
  overflow: hidden;
  transform: rotate(calc((var(--deck-i, 0) - 2) * 1.4deg));
  box-shadow: -6px 6px 18px rgba(7, 13, 22, 0.48);
}

.mode-deck .clm-card + .clm-card {
  margin-left: -38px;
}

.mode-deck .clm-card:hover {
  transform: translateY(-8px) rotate(0deg) scale(1.03);
  z-index: 10;
}

.clm-card__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.clm-card__title {
  font-size: 13px;
  font-weight: 600;
  color: #eaf4ff;
}

.clm-card__badge {
  font-size: 10.5px;
  padding: 1px 7px;
  border-radius: 99px;
  background: rgba(75, 163, 227, 0.16);
  color: #8ccbf5;
  border: 1px solid rgba(75, 163, 227, 0.32);
  white-space: nowrap;
}

.clm-card__sub {
  font-size: 11.5px;
  color: #8ea9c4;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.clm-card__meta {
  font-size: 11px;
  color: #6b88a5;
}

.clm-morph-move {
  transition: transform 0.34s cubic-bezier(0.22, 1, 0.36, 1);
}
</style>

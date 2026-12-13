<script setup lang="ts">
import { computed } from 'vue'

export interface SailingTocItem {
  id: string
  text: string
  level: number
}

const props = defineProps<{
  items: SailingTocItem[]
  activeId: string
}>()

const emit = defineEmits<{
  (e: 'select', id: string): void
}>()

const activeIndex = computed(() => {
  const idx = props.items.findIndex((i) => i.id === props.activeId)
  return idx >= 0 ? idx : 0
})

const markerY = computed(() => activeIndex.value * 28 + 9)
</script>

<template>
  <nav v-if="items.length" class="sailing-toc" aria-label="本页目录">
    <div class="sailing-head">本页航线目录</div>
    <div class="sailing-track-wrap">
      <span class="sailing-rail" aria-hidden="true" />
      <span
        class="sailing-marker"
        aria-hidden="true"
        :style="{ transform: `translateY(${markerY}px)` }"
      />
      <ul class="sailing-list">
        <li v-for="item in items" :key="item.id">
          <button
            type="button"
            class="sailing-link"
            :class="{
              active: item.id === activeId,
              'sailing-link--sub': item.level >= 3
            }"
            :title="item.text"
            @click="emit('select', item.id)"
          >
            {{ item.text }}
          </button>
        </li>
      </ul>
    </div>
  </nav>
</template>

<style scoped>
.sailing-toc {
  position: sticky;
  top: 14px;
}

.sailing-head {
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.04em;
  color: var(--ink-subtle);
  margin-bottom: 8px;
}

.sailing-track-wrap {
  position: relative;
  padding-left: 14px;
}

.sailing-rail {
  position: absolute;
  left: 3px;
  top: 6px;
  bottom: 6px;
  width: 0;
  border-left: 1.5px dashed rgba(95, 174, 227, 0.28);
}

.sailing-marker {
  position: absolute;
  left: 0;
  top: 0;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #4ba3e3;
  box-shadow: 0 0 10px rgba(75, 163, 227, 0.85);
  transition: transform 0.34s cubic-bezier(0.16, 1, 0.3, 1);
  pointer-events: none;
}

.sailing-list {
  list-style: none;
  margin: 0;
  padding: 0;
}

.sailing-list li {
  height: 28px;
  display: flex;
  align-items: center;
}

.sailing-link {
  width: 100%;
  border: none;
  background: transparent;
  padding: 0 4px;
  text-align: left;
  font-size: 12px;
  color: var(--ink-muted);
  font-family: var(--font-sans);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  cursor: pointer;
  transition: color 0.16s ease, transform 0.16s ease;
}

.sailing-link--sub {
  padding-left: 12px;
  font-size: 11.5px;
}

.sailing-link:hover {
  color: var(--ink-primary);
}

.sailing-link.active {
  color: #5faee3;
  font-weight: 600;
  transform: translateX(2px);
}
</style>

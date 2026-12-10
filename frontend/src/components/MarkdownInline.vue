<script setup lang="ts">
import type { InlineSeg } from '@/utils/markdownBlocks'
import { renderLatex } from '@/utils/mathRender'

defineProps<{ segs: InlineSeg[] }>()
const emit = defineEmits<{ (e: 'wikilink', value: string): void }>()

/** 双链目标常带 TSK-20261210-0104- 前缀，展示时压缩成「0104 · 试卷归档」 */
function shortLabel(value: string): string {
  const m = /^TSK-\d{8}-(\d{4})-(.+)$/.exec(value)
  return m ? `${m[1]} · ${m[2]}` : value
}
</script>

<template>
  <template v-for="(seg, i) in segs" :key="i">
    <button
      v-if="seg.type === 'wikilink'"
      type="button"
      class="md-wikilink"
      :title="seg.value"
      @click="emit('wikilink', seg.value)"
    >
      [[{{ shortLabel(seg.value) }}]]
    </button>
    <strong v-else-if="seg.type === 'strong'" class="md-strong">{{ seg.value }}</strong>
    <code v-else-if="seg.type === 'code'" class="md-code">{{ seg.value }}</code>
    <span v-else-if="seg.type === 'math'" class="md-math" v-html="renderLatex(seg.value, false)"></span>
    <template v-else>{{ seg.value }}</template>
  </template>
</template>

<style scoped>
.md-wikilink {
  display: inline;
  padding: 1px 6px;
  margin: 0 1px;
  border: none;
  border-radius: 6px;
  background: var(--bg-surface-muted);
  color: var(--ink-primary);
  font-family: var(--font-mono);
  font-size: 0.88em;
  cursor: pointer;
  box-decoration-break: clone;
}

.md-wikilink:hover {
  background: var(--ink-primary);
  color: var(--ink-inverse);
}

.md-strong {
  font-weight: 600;
  color: var(--ink-primary);
}

.md-code {
  padding: 1px 5px;
  border-radius: 4px;
  background: var(--bg-surface-muted);
  font-family: var(--font-mono);
  font-size: 0.86em;
  color: var(--ink-secondary);
}
</style>

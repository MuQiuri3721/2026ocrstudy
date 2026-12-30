<script setup lang="ts">
import type { InlineSeg } from '@/utils/markdownBlocks'
import { renderBareMathInline, renderLatex } from '@/utils/mathRender'

defineProps<{ segs: InlineSeg[] }>()
const emit = defineEmits<{ (e: 'wikilink', value: string): void }>()

/** 双链目标常带 TSK-20261210-0104- 前缀，展示时压缩成「0104 · 试卷归档」 */
function shortLabel(value: string): string {
  const m = /^TSK-\d{8}-(\d{4})-(.+)$/.exec(value)
  return m ? `${m[1]} · ${m[2]}` : value
}

/**
 * 按双链指向的对象类型上色，让阅读时能一眼分清
 * 「考点 / 试卷归档 / 错题卡 / 画像地图」，而不是满屏同色灰块。
 */
function linkKind(value: string): string {
  if (/(学习地图|画像|攻坚处方)/.test(value)) return 'map'
  if (/^TSK-\d{8}-\d{4}-试卷归档/.test(value)) return 'exam'
  if (/^TSK-\d{8}-\d{4}-\d+/.test(value)) return 'mistake'
  if (/^[A-Z]{2,4}-[A-Z0-9]{2,6}-\d{2}/.test(value)) return 'kp'
  return 'plain'
}
</script>

<template>
  <template v-for="(seg, i) in segs" :key="i">
    <button
      v-if="seg.type === 'wikilink'"
      type="button"
      class="md-wikilink"
      :class="`md-wikilink--${linkKind(seg.value)}`"
      :title="seg.value"
      @click="emit('wikilink', seg.value)"
    >
      [[{{ shortLabel(seg.value) }}]]
    </button>
    <strong v-else-if="seg.type === 'strong'" class="md-strong">{{ seg.value }}</strong>
    <code v-else-if="seg.type === 'code'" class="md-code">{{ seg.value }}</code>
    <span v-else-if="seg.type === 'math'" class="md-math" v-html="renderLatex(seg.value, false)"></span>
    <span v-else v-html="renderBareMathInline(seg.value)"></span>
  </template>
</template>

<style scoped>
.md-wikilink {
  display: inline;
  padding: 1px 6px;
  margin: 0 1px;
  border: 1px solid transparent;
  border-radius: 6px;
  font-family: var(--font-mono);
  font-size: 0.88em;
  cursor: pointer;
  box-decoration-break: clone;
  transition: background-color 0.14s ease, border-color 0.14s ease, color 0.14s ease;
}

/* 未识别的普通双链：保持中性，不抢正文注意力 */
.md-wikilink--plain {
  border-color: var(--border-hairline);
  background: var(--bg-surface-muted);
  color: var(--ink-secondary);
}

.md-wikilink--plain:hover {
  border-color: var(--ink-primary);
  background: var(--ink-primary);
  color: var(--ink-inverse);
}

/* 考点：墨绿 */
.md-wikilink--kp {
  border-color: var(--jade-border);
  background: var(--jade-soft);
  color: var(--jade);
}

.md-wikilink--kp:hover {
  border-color: var(--jade);
  background: var(--jade);
  color: #ffffff;
}

/* 试卷归档：墨黑 */
.md-wikilink--exam {
  border-color: var(--border-strong);
  background: var(--bg-surface-inset);
  color: var(--ink-primary);
}

.md-wikilink--exam:hover {
  border-color: var(--ink-primary);
  background: var(--ink-primary);
  color: var(--ink-inverse);
}

/* 错题卡：朱红 */
.md-wikilink--mistake {
  border-color: var(--vermilion-border);
  background: var(--vermilion-soft);
  color: var(--vermilion);
}

.md-wikilink--mistake:hover {
  border-color: var(--vermilion);
  background: var(--vermilion);
  color: #ffffff;
}

/* 画像 / 学习地图：琥珀 */
.md-wikilink--map {
  border-color: var(--amber-border);
  background: var(--amber-soft);
  color: var(--amber);
}

.md-wikilink--map:hover {
  border-color: var(--amber);
  background: var(--amber);
  color: #ffffff;
}

.md-strong {
  font-weight: 600;
  color: var(--ink-primary);
}

.md-code {
  padding: 1px 5px;
  border: 1px solid var(--border-hairline);
  border-radius: 5px;
  background: #131d2a;
  font-family: var(--font-mono);
  font-size: 0.86em;
  color: #7cd4fd;
}

.md-math {
  color: var(--ink-primary);
}
</style>

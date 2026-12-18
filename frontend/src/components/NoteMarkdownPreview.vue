<script setup lang="ts">
import { computed } from 'vue'
import MarkdownInline from '@/components/MarkdownInline.vue'
import { parseMarkdown } from '@/utils/markdownBlocks'
import { renderLatex } from '@/utils/mathRender'

const props = defineProps<{ markdown: string }>()

const blocks = computed(() => parseMarkdown(props.markdown || '').blocks.filter((b) => b.type !== 'frontmatter'))
</script>

<template>
  <div class="note-preview">
    <template v-for="(b, index) in blocks" :key="index">
      <h1 v-if="b.type === 'heading' && b.level === 1" class="np-h1">
        <MarkdownInline :segs="b.inlines" />
      </h1>
      <h2 v-else-if="b.type === 'heading' && b.level === 2" class="np-h2">
        <MarkdownInline :segs="b.inlines" />
      </h2>
      <h3 v-else-if="b.type === 'heading'" class="np-h3">
        <MarkdownInline :segs="b.inlines" />
      </h3>

      <p v-else-if="b.type === 'para'" class="np-p">
        <MarkdownInline :segs="b.inlines" />
      </p>

      <ul v-else-if="b.type === 'list'" class="np-list">
        <li v-for="(item, i) in b.items" :key="i">
          <MarkdownInline :segs="item" />
        </li>
      </ul>

      <blockquote v-else-if="b.type === 'quote'" class="np-quote">
        <MarkdownInline :segs="b.inlines" />
      </blockquote>

      <div v-else-if="b.type === 'callout'" class="np-callout">
        <div class="np-callout__title"><MarkdownInline :segs="b.title" /></div>
        <p v-for="(line, i) in b.lines" :key="i" class="np-p"><MarkdownInline :segs="line" /></p>
      </div>

      <div v-else-if="b.type === 'code' && b.lang?.toLowerCase() === 'dataview'" class="np-callout">
        <div class="np-callout__title">Obsidian 动态汇总视图</div>
        <p class="np-p">导出至 Obsidian 并启用 Dataview 插件后，此处将自动生成学科错题与批改透视表。</p>
      </div>

      <pre v-else-if="b.type === 'code'" class="np-code"><code>{{ b.text }}</code></pre>

      <div v-else-if="b.type === 'math'" class="np-math" v-html="renderLatex(b.text, true)" />

      <hr v-else-if="b.type === 'hr'" class="np-hr" />
    </template>
  </div>
</template>

<style scoped>
.note-preview {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 12.5px;
  line-height: 1.8;
  color: var(--ink-secondary);
}

.np-h1 {
  margin: 6px 0 4px;
  font-size: 17px;
  font-weight: 600;
  color: var(--ink-primary);
}

.np-h2 {
  margin: 14px 0 4px;
  padding-top: 8px;
  border-top: 1px solid var(--border-hairline);
  font-size: 14px;
  font-weight: 600;
  color: var(--ink-primary);
}

.np-h3 {
  margin: 10px 0 2px;
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-primary);
}

.np-p {
  margin: 0;
  white-space: pre-line;
  word-break: break-word;
}

.np-list {
  margin: 0;
  padding-left: 18px;
}

.np-list li {
  margin-bottom: 2px;
}

.np-quote {
  margin: 0;
  padding: 6px 10px;
  border-left: 2px solid var(--ink-primary);
  background: var(--bg-surface-muted);
  border-radius: 0 6px 6px 0;
}

.np-callout {
  padding: 8px 12px;
  border-left: 2px solid var(--accent-indigo-border);
  background: var(--bg-surface-muted);
  border-radius: 0 6px 6px 0;
}

.np-callout__title {
  font-weight: 600;
  color: var(--ink-primary);
}

.np-code {
  margin: 0;
  padding: 8px 10px;
  border-radius: 8px;
  background: var(--bg-surface-inset);
  font-family: var(--font-mono);
  font-size: 11.5px;
  overflow-x: auto;
}

.np-math {
  overflow-x: auto;
  overflow-y: hidden;
  padding: 2px 0;
}

.np-hr {
  margin: 8px 0;
  border: none;
  border-top: 1px solid var(--border-hairline);
}
</style>

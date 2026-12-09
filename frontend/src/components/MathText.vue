<script setup lang="ts">
import { computed } from 'vue'
import katex from 'katex'

const props = withDefaults(
  defineProps<{
    content: string
    block?: boolean
  }>(),
  { block: false }
)

function escapeHtml(raw: string): string {
  return raw
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

function renderLatex(expr: string, displayMode: boolean): string {
  try {
    return katex.renderToString(expr.trim(), {
      displayMode,
      throwOnError: false,
      strict: 'ignore'
    })
  } catch {
    return `<code>${escapeHtml(expr)}</code>`
  }
}

const renderedHtml = computed(() => {
  if (!props.content) return ''
  // 1. 先提取块级/行内 LaTeX 公式并替换为无特殊字符占位符，确保 **含公式粗体** 也能跨公式正确匹配
  const mathSlots: string[] = []
  const withPlaceholders = props.content.replace(
    /\$\$([\s\S]+?)\$\$|\$([^\n$]+?)\$/g,
    (_match, blockExpr: string | undefined, inlineExpr: string | undefined) => {
      const idx = mathSlots.length
      if (blockExpr !== undefined) {
        mathSlots.push(renderLatex(blockExpr, true))
      } else {
        mathSlots.push(`<span class="katex-inline">${renderLatex(inlineExpr || '', false)}</span>`)
      }
      return `@@ZHIYUE_MATH_${idx}@@`
    }
  )

  // 2. 转义纯文本、渲染加粗与换行
  const formatted = escapeHtml(withPlaceholders)
    .replace(/\*\*([\s\S]+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\n/g, '<br />')

  // 3. 还原 KaTeX HTML
  return formatted.replace(/@@ZHIYUE_MATH_(\d+)@@/g, (_m, i: string) => mathSlots[Number(i)] || '')
})
</script>

<template>
  <component :is="block ? 'div' : 'span'" class="math-text" v-html="renderedHtml" />
</template>

<style scoped>
.math-text {
  word-break: break-word;
  line-height: 1.75;
}
.math-text :deep(strong) {
  font-weight: 600;
  color: var(--ink-primary);
}
</style>

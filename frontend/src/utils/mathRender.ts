import katex from 'katex'

export function escapeHtml(raw: string): string {
  return raw
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

export function renderLatex(expr: string, displayMode: boolean): string {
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

/**
 * 将含 LaTeX（$...$ / $$...$$）与 **粗体** 的学术文本安全渲染为 HTML：
 * 先将公式提取为占位符，保证 **含公式粗体** 跨公式正确匹配，同时避免 XSS。
 */
export function renderMathHtml(content: string): string {
  if (!content) return ''
  const mathSlots: string[] = []
  const withPlaceholders = content.replace(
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

  const formatted = escapeHtml(withPlaceholders)
    .replace(/\*\*([\s\S]+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\n/g, '<br />')

  return formatted.replace(/@@ZHIYUE_MATH_(\d+)@@/g, (_m, i: string) => mathSlots[Number(i)] || '')
}

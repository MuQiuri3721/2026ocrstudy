import { describe, expect, it } from 'vitest'
import { renderMathHtml } from '@/utils/mathRender'

describe('renderMathHtml', () => {
  it('renders inline $...$, display $$...$$, \\(...\\), and \\[...\\]', () => {
    const html = renderMathHtml(
      String.raw`行内 $x^2+1$，括号 \(\theta \le \pi\)，块级 $$\frac{a}{b}$$，方括号 \[\sqrt{5}\]`
    )
    expect(html).toContain('katex')
    expect(html).not.toContain(String.raw`\(`)
    expect(html).not.toContain(String.raw`\[`)
    expect(html).toContain('katex-display')
  })

  it('renders bare LaTeX commands without $ delimiters', () => {
    const html = renderMathHtml(String.raw`1. 设 \frac{1}{2} \times \sqrt{5} \ge \theta，且 \nabla u \neq 0`)
    expect(html).toContain('katex-html')
    expect(html).not.toContain('katex-error')
    expect(html).toContain('<span class="mfrac">')
    expect(html).toContain('θ')
    expect(html).toContain('∇')
  })

  it('escapes HTML tags while keeping rendered KaTeX intact', () => {
    const html = renderMathHtml('<script>alert(1)</script> **$x+1$**')
    expect(html).toContain('&lt;script&gt;')
    expect(html).toContain('<strong>')
    expect(html).toContain('katex')
  })

  it('renders bare math subscripts and superscripts without breaking snake_case identifiers', () => {
    const html = renderMathHtml(String.raw`H_0: σ^2 \le 0.005^2，S_x^2=3.46，user_id 与 task_no 保留原文`)
    expect(html).toContain('katex-html')
    expect(html).not.toContain('katex-error')
    expect(html).toContain('user_id 与 task_no')
  })
})

import { describe, expect, it } from 'vitest'
import { renderBareMathInline, renderMathHtml } from '@/utils/mathRender'
import { sanitizeProfileNarrative } from '@/utils/displayLabels'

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

  it('renders bare subscripts and superscripts immediately preceded by numeric coefficients', () => {
    const html = renderMathHtml('递推式 a_{n+1}=2a_n+1 与多项式 3x^2-6x+1，且保持 foo_bar 不变')
    expect(html).toContain('katex-html')
    expect(html).not.toContain('2a_n')
    expect(html).not.toContain('3x^2')
    expect(html).toContain('foo_bar')
  })

  it('renders logic gate and boolean symbols like \\oplus without leaking raw LaTeX', () => {
    const html = renderMathHtml(String.raw`特性方程 Q_{n+1} = T \oplus Q_n，以及 A \land B \lor \neg C`)
    const visible = html.replace(/<annotation[^>]*>[\s\S]*?<\/annotation>/g, '')
    expect(html).toContain('katex-html')
    expect(html).not.toContain('katex-error')
    expect(visible).toContain('⊕')
    expect(visible).toContain('∧')
    expect(visible).toContain('∨')
    expect(visible).toContain('¬')
    expect(visible).not.toContain(String.raw`\oplus`)
    expect(visible).not.toContain(String.raw`\land`)
    expect(visible).not.toContain(String.raw`\neg`)
  })

  it('renders bare polynomials inside markdown inline plain text (M-09)', () => {
    const html = renderBareMathInline('例：求函数 f(x)=x^3-3x+1 的单调区间')
    const visible = html.replace(/<annotation[^>]*>[\s\S]*?<\/annotation>/g, '')
    expect(html).toContain('katex-html')
    expect(html).not.toContain('katex-error')
    expect(visible).not.toContain('x^3')
    expect(visible).toContain('-3x+1')
  })

  it('sanitizes internal field tokens and kpCodes in profile narratives (M-18)', () => {
    const cleaned = sanitizeProfileNarrative('根据 leverageTargets，cnm_h099 mastery为0.206，方法缺失 ratio为60.9, count为14，score为76')
    expect(cleaned).not.toContain('leverageTargets')
    expect(cleaned).not.toContain('cnm_h099')
    expect(cleaned).not.toContain('mastery')
    expect(cleaned).toContain('掌握度 21%')
    expect(cleaned).toContain('占比 60.9%')
    expect(cleaned).toContain('14 题')
    expect(cleaned).toContain('评分 76')
  })
})

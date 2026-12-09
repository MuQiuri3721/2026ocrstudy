import { describe, expect, it } from 'vitest'
import { escapeHtml, renderMathHtml } from '@/utils/mathRender'

describe('mathRender', () => {
  it('returns empty string for empty input', () => {
    expect(renderMathHtml('')).toBe('')
  })

  it('renders inline and display LaTeX with KaTeX', () => {
    const inline = renderMathHtml('已知 $f(x)=x^2+1$ 恒大于零')
    expect(inline).toContain('katex-inline')
    expect(inline).toContain('katex')

    const block = renderMathHtml('$$\\int_0^1 x\\,dx = \\frac{1}{2}$$')
    expect(block).toContain('katex-display')
  })

  it('renders bold spans that cross inline math formulas', () => {
    const html = renderMathHtml('核心结论：**当 $x > 0$ 时 $f\'(x) > 0$ 单调递增**')
    expect(html).toContain('<strong>当 <span class="katex-inline">')
    expect(html).toContain('单调递增</strong>')
    expect(html).not.toContain('**')
  })

  it('escapes raw HTML to prevent XSS while preserving newlines', () => {
    const html = renderMathHtml('<script>alert("xss")</script>\n第二行 & 结论')
    expect(html).not.toContain('<script>')
    expect(html).toContain('&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;<br />第二行 &amp; 结论')
    expect(escapeHtml("a'b")).toBe('a&#39;b')
  })
})

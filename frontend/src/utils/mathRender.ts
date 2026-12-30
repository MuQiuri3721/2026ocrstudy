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
 * 匹配标准 4 种 LaTeX 定界符：$$...$$、\[...\]、$...$、\(...\)。
 */
const DELIMITED_MATH_RE =
  /\$\$([\s\S]+?)\$\$|\\\[([\s\S]+?)\\\]|\$([^\n$]+?)\$|\\\(([\s\S]+?)\\\)/g

/**
 * 在未加 $...$ 定界符的文本中兜底识别裸 LaTeX 公式片段与符号命令，
 * 避免如 \frac{1}{2}、\sqrt{5}、\theta、\le、\times 直接显示为反斜杠源码。
 */
const BARE_LATEX_RE =
  /\\(?:frac|dfrac|tfrac)\{[^{}]*\}\{[^{}]*\}|\\(?:sqrt|vec|bar|overline|underline|hat|tilde|dot|ddot|boxed)(?:\[[^\]]*\])?\{[^{}]*\}|\\(?:alpha|beta|gamma|delta|epsilon|varepsilon|zeta|eta|theta|vartheta|lambda|mu|nu|xi|pi|rho|sigma|tau|phi|varphi|chi|psi|omega|Gamma|Delta|Theta|Lambda|Sigma|Phi|Psi|Omega|infty|pm|mp|times|div|cdot|ast|star|oplus|otimes|odot|neg|lnot|land|lor|wedge|vee|le|leq|ge|geq|ne|neq|approx|equiv|sim|simeq|cong|propto|perp|parallel|angle|triangle|circ|degree|partial|nabla|int|iint|iiint|oint|sum|prod|lim|to|mapsto|rightarrow|leftarrow|leftrightarrow|Rightarrow|Leftarrow|Leftrightarrow|implies|iff|forall|exists|nexists|in|notin|subset|subseteq|supset|supseteq|cup|cap|setminus|emptyset|varnothing|therefore|because|cdots|ldots|vdots|ddots)\b(?:\s*(?:_|\^)\s*(?:\{[^{}]*\}|[A-Za-z0-9+-]+))*/g

/**
 * 兜底匹配未加 $...$ 的常见裸数学上下标（如 H_0、S_x^2、2a_n、σ^2、0.005^2），
 * 允许数字系数紧贴变量（如 2a_n、3x^2），同时避开代码下划线变量名（user_id、task_no 等）与占位符（@@ZHIYUE_MATH_0@@）。
 */
const BARE_SCRIPT_RE =
  /(?<![A-Za-z_@])(?:\([A-Za-z0-9+\-*/\s]+\)\^(?:\{[^{}]+\}|[+-]?[0-9]+|[A-Za-z0-9](?![A-Za-z0-9_]))|[A-Za-zα-ωΑ-Ω](?:_(?:\{[^{}]+\}|[+-]?[0-9]+|[A-Za-z0-9](?![A-Za-z0-9_]))|\^(?:\{[^{}]+\}|[+-]?[0-9]+|[A-Za-z0-9](?![A-Za-z0-9_]))){1,2}|\d+(?:\.\d+)?\^(?:\{[^{}]+\}|[+-]?[0-9]+|[A-Za-z0-9](?![A-Za-z0-9_])))/g

/**
 * 将含 LaTeX（$...$ / $$...$$ / \(...\) / \[...\] 及裸符号/上下标）与 **粗体** 的文本安全渲染为 HTML：
 * 先将公式提取为占位符，保证 **含公式粗体** 跨公式正确匹配，同时避免 XSS。
 */
export function renderMathHtml(content: string): string {
  if (!content) return ''
  const mathSlots: string[] = []
  const pushSlot = (expr: string, displayMode: boolean): string => {
    const idx = mathSlots.length
    if (displayMode) {
      mathSlots.push(renderLatex(expr, true))
    } else {
      mathSlots.push(`<span class="katex-inline">${renderLatex(expr, false)}</span>`)
    }
    return `@@ZHIYUE_MATH_${idx}@@`
  }

  let withPlaceholders = content.replace(
    DELIMITED_MATH_RE,
    (
      _match,
      ddExpr: string | undefined,
      bracketExpr: string | undefined,
      inlineExpr: string | undefined,
      parenExpr: string | undefined
    ) => {
      if (ddExpr !== undefined) return pushSlot(ddExpr, true)
      if (bracketExpr !== undefined) return pushSlot(bracketExpr, true)
      if (inlineExpr !== undefined) return pushSlot(inlineExpr, false)
      return pushSlot(parenExpr || '', false)
    }
  )

  withPlaceholders = withPlaceholders.replace(BARE_LATEX_RE, (bareExpr) => pushSlot(bareExpr, false))
  withPlaceholders = withPlaceholders.replace(BARE_SCRIPT_RE, (scriptExpr) => pushSlot(scriptExpr, false))

  const formatted = escapeHtml(withPlaceholders)
    .replace(/\*\*([\s\S]+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\n/g, '<br />')

  return formatted.replace(/@@ZHIYUE_MATH_(\d+)@@/g, (_m, i: string) => mathSlots[Number(i)] || '')
}

/**
 * 渲染行内纯文本中未包裹 $...$ 的裸 LaTeX 命令与上下标（如 f(x)=x^3-3x+1、Q_{n+1}、\oplus），
 * 供 MarkdownInline 渲染知识卡片正文时复用，不改动加粗或换行结构。
 */
export function renderBareMathInline(content: string): string {
  if (!content) return ''
  const mathSlots: string[] = []
  const pushSlot = (expr: string): string => {
    const idx = mathSlots.length
    mathSlots.push(`<span class="katex-inline">${renderLatex(expr, false)}</span>`)
    return `@@ZHIYUE_MATH_${idx}@@`
  }

  let withPlaceholders = content.replace(BARE_LATEX_RE, (bareExpr) => pushSlot(bareExpr))
  withPlaceholders = withPlaceholders.replace(BARE_SCRIPT_RE, (scriptExpr) => pushSlot(scriptExpr))
  if (!mathSlots.length) return escapeHtml(content)

  return escapeHtml(withPlaceholders).replace(
    /@@ZHIYUE_MATH_(\d+)@@/g,
    (_m, i: string) => mathSlots[Number(i)] || ''
  )
}

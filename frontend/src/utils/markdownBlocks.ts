/**
 * 轻量 Markdown 解析：把 Obsidian 双链笔记拆成可排版的结构块。
 * 只覆盖本项目 Vault 实际用到的语法（frontmatter / 标题 / 列表 / 引用 / callout / 代码围栏 / 双链 / 粗体 / 行内代码），
 * 不引入第三方 parser，避免为阅读器再增加一份体积。
 */

export type InlineSeg =
  | { type: 'text'; value: string }
  | { type: 'strong'; value: string }
  | { type: 'code'; value: string }
  | { type: 'math'; value: string }
  | { type: 'wikilink'; value: string }

export type MdBlock =
  | { type: 'frontmatter'; entries: Array<{ key: string; value: string }> }
  | { type: 'heading'; level: 1 | 2 | 3; anchor: string; inlines: InlineSeg[] }
  | { type: 'para'; inlines: InlineSeg[] }
  | { type: 'list'; items: InlineSeg[][] }
  | { type: 'quote'; inlines: InlineSeg[] }
  | { type: 'callout'; kind: string; title: InlineSeg[]; collapsed: boolean; lines: InlineSeg[][] }
  | { type: 'math'; text: string }
  | { type: 'code'; lang: string; text: string }
  | { type: 'hr' }

export interface MdOutlineItem {
  level: 1 | 2 | 3
  anchor: string
  text: string
}

const WIKILINK_RE = /^\[\[([^\]]+)\]\]/

function splitInline(raw: string): InlineSeg[] {
  const segs: InlineSeg[] = []
  let buf = ''
  let i = 0

  const flush = () => {
    if (buf) {
      segs.push({ type: 'text', value: buf })
      buf = ''
    }
  }

  while (i < raw.length) {
    const rest = raw.slice(i)

    if (rest.startsWith('[[')) {
      const hit = WIKILINK_RE.exec(rest)
      if (hit) {
        flush()
        segs.push({ type: 'wikilink', value: hit[1] })
        i += hit[0].length
        continue
      }
    }

    if (rest.startsWith('**')) {
      const end = raw.indexOf('**', i + 2)
      if (end > i + 2) {
        flush()
        segs.push({ type: 'strong', value: raw.slice(i + 2, end) })
        i = end + 2
        continue
      }
    }

    if (rest.startsWith('$$')) {
      const end = raw.indexOf('$$', i + 2)
      if (end > i + 2) {
        flush()
        segs.push({ type: 'math', value: raw.slice(i + 2, end).trim() })
        i = end + 2
        continue
      }
    }

    if (rest.startsWith('\\[')) {
      const end = raw.indexOf('\\]', i + 2)
      if (end > i + 2) {
        flush()
        segs.push({ type: 'math', value: raw.slice(i + 2, end).trim() })
        i = end + 2
        continue
      }
    }

    if (rest.startsWith('\\(')) {
      const end = raw.indexOf('\\)', i + 2)
      if (end > i + 2) {
        flush()
        segs.push({ type: 'math', value: raw.slice(i + 2, end).trim() })
        i = end + 2
        continue
      }
    }

    if (rest.startsWith('$')) {
      const end = raw.indexOf('$', i + 1)
      if (end > i + 1) {
        flush()
        segs.push({ type: 'math', value: raw.slice(i + 1, end) })
        i = end + 1
        continue
      }
    }

    const bareEnvMatch = /^\\begin\{(array|aligned|align\*?|matrix|pmatrix|bmatrix|vmatrix|Bmatrix|Vmatrix|cases|split|gather\*?|equation\*?)\}/.exec(rest)
    if (bareEnvMatch) {
      const envName = bareEnvMatch[1]
      const endTag = `\\end{${envName}}`
      const endIdx = raw.indexOf(endTag, i + bareEnvMatch[0].length)
      if (endIdx > i) {
        flush()
        segs.push({ type: 'math', value: raw.slice(i, endIdx + endTag.length).trim() })
        i = endIdx + endTag.length
        continue
      }
    }

    if (rest.startsWith('`')) {
      const end = raw.indexOf('`', i + 1)
      if (end > i + 1) {
        flush()
        segs.push({ type: 'code', value: raw.slice(i + 1, end) })
        i = end + 1
        continue
      }
    }

    buf += raw[i]
    i += 1
  }
  flush()
  return segs.length ? segs : [{ type: 'text', value: '' }]
}

export function inlineToText(inlines: InlineSeg[]): string {
  return inlines
    .map((s) => {
      if (s.type === 'wikilink') return `[[${s.value}]]`
      if (s.type === 'math') return `$${s.value}$`
      return s.value
    })
    .join('')
}

/** 去掉 Obsidian 保留区用的 HTML 注释，避免阅读时出现脚手架 */
function stripHtmlComments(line: string): string {
  return line.replace(/<!--[\s\S]*?-->/g, '').trim()
}

export function parseMarkdown(raw: string): { blocks: MdBlock[]; outline: MdOutlineItem[] } {
  const lines = (raw || '').replace(/\r\n/g, '\n').split('\n')
  const blocks: MdBlock[] = []
  const outline: MdOutlineItem[] = []
  let headingSeq = 0

  let i = 0

  // 1. YAML frontmatter
  if (lines[0]?.trim() === '---') {
    let end = -1
    for (let k = 1; k < Math.min(lines.length, 40); k += 1) {
      if (lines[k].trim() === '---') {
        end = k
        break
      }
    }
    if (end > 0) {
      const entries: Array<{ key: string; value: string }> = []
      for (let k = 1; k < end; k += 1) {
        const m = /^([A-Za-z_][\w-]*):\s*(.*)$/.exec(lines[k].trim())
        if (m) entries.push({ key: m[1], value: m[2] })
      }
      if (entries.length) blocks.push({ type: 'frontmatter', entries })
      i = end + 1
    }
  }

  while (i < lines.length) {
    const rawLine = lines[i]
    const line = stripHtmlComments(rawLine)
    const trimmed = line.trim()

    if (!trimmed) {
      i += 1
      continue
    }

    // 行间公式 $$ ... $$（支持同行收尾及末尾带句点等标点）
    if (trimmed.startsWith('$$')) {
      const body: string[] = []
      const afterOpen = trimmed.slice(2)
      const closeIdx = afterOpen.indexOf('$$')
      if (closeIdx >= 0) {
        body.push(afterOpen.slice(0, closeIdx))
        i += 1
      } else {
        if (afterOpen.trim()) body.push(afterOpen)
        i += 1
        while (i < lines.length && !lines[i].includes('$$')) {
          body.push(lines[i])
          i += 1
        }
        if (i < lines.length) {
          const endLine = lines[i]
          const endIdx = endLine.indexOf('$$')
          body.push(endIdx >= 0 ? endLine.slice(0, endIdx) : endLine)
          i += 1
        }
      }
      blocks.push({ type: 'math', text: body.join('\n').trim() })
      continue
    }

    // 行间公式 \[ ... \]
    if (trimmed.startsWith('\\[')) {
      const body: string[] = []
      const afterOpen = trimmed.slice(2)
      const closeIdx = afterOpen.indexOf('\\]')
      if (closeIdx >= 0) {
        body.push(afterOpen.slice(0, closeIdx))
        i += 1
      } else {
        if (afterOpen.trim()) body.push(afterOpen)
        i += 1
        while (i < lines.length && !lines[i].includes('\\]')) {
          body.push(lines[i])
          i += 1
        }
        if (i < lines.length) {
          const endLine = lines[i]
          const endIdx = endLine.indexOf('\\]')
          body.push(endIdx >= 0 ? endLine.slice(0, endIdx) : endLine)
          i += 1
        }
      }
      blocks.push({ type: 'math', text: body.join('\n').trim() })
      continue
    }

    // 未包 $$ 的裸块级 LaTeX 环境（如 \begin{array}...\end{array}、A = \left[ \begin{array}...）
    const envOpen = /\\begin\{(array|aligned|align\*?|matrix|pmatrix|bmatrix|vmatrix|Bmatrix|Vmatrix|cases|split|gather\*?|equation\*?)\}/.exec(trimmed)
    if (envOpen && !trimmed.includes('$')) {
      const envName = envOpen[1]
      const endTag = `\\end{${envName}}`
      const body: string[] = [trimmed]
      i += 1
      if (!trimmed.includes(endTag)) {
        while (i < lines.length) {
          body.push(lines[i])
          if (lines[i].includes(endTag)) {
            i += 1
            break
          }
          i += 1
        }
      }
      blocks.push({ type: 'math', text: body.join('\n').trim() })
      continue
    }

    // 代码围栏
    if (trimmed.startsWith('```')) {
      const lang = trimmed.slice(3).trim()
      const body: string[] = []
      i += 1
      while (i < lines.length && !lines[i].trim().startsWith('```')) {
        body.push(lines[i])
        i += 1
      }
      i += 1
      blocks.push({ type: 'code', lang, text: body.join('\n') })
      continue
    }

    // 分割线
    if (/^(-{3,}|\*{3,}|_{3,})$/.test(trimmed)) {
      blocks.push({ type: 'hr' })
      i += 1
      continue
    }

    // 标题
    const heading = /^(#{1,6})\s+(.*)$/.exec(trimmed)
    if (heading) {
      const level = Math.min(3, heading[1].length) as 1 | 2 | 3
      const anchor = `md-h-${headingSeq++}`
      const inlines = splitInline(heading[2].trim())
      blocks.push({ type: 'heading', level, anchor, inlines })
      outline.push({ level, anchor, text: inlineToText(inlines) })
      i += 1
      continue
    }

    // Callout：> [!info] 标题 / > [!tip]- 折叠
    const callout = /^>\s*\[!(\w+)\]([+-]?)\s*(.*)$/.exec(trimmed)
    if (callout) {
      const kind = callout[1].toLowerCase()
      const collapsed = callout[2] === '-'
      const title = splitInline(callout[3].trim() || kind)
      const body: InlineSeg[][] = []
      i += 1
      while (i < lines.length && lines[i].trim().startsWith('>')) {
        const content = stripHtmlComments(lines[i].trim().replace(/^>\s?/, ''))
        if (content) body.push(splitInline(content))
        i += 1
      }
      blocks.push({ type: 'callout', kind, title, collapsed, lines: body })
      continue
    }

    // 普通引用
    if (trimmed.startsWith('>')) {
      const buf: string[] = []
      while (i < lines.length && lines[i].trim().startsWith('>')) {
        const content = stripHtmlComments(lines[i].trim().replace(/^>\s?/, ''))
        if (content) buf.push(content)
        i += 1
      }
      blocks.push({ type: 'quote', inlines: splitInline(buf.join('\n')) })
      continue
    }

    // 无序列表（含任务列表语法）
    if (/^[-*]\s+/.test(trimmed)) {
      const items: InlineSeg[][] = []
      while (i < lines.length && /^[-*]\s+/.test(lines[i].trim())) {
        const content = stripHtmlComments(lines[i].trim().replace(/^[-*]\s+/, ''))
        items.push(splitInline(content))
        i += 1
      }
      blocks.push({ type: 'list', items })
      continue
    }

    // 段落：连续非空行合并，保留换行
    const para: string[] = [trimmed]
    i += 1
    while (i < lines.length) {
      const next = stripHtmlComments(lines[i])
      const t = next.trim()
      if (!t) break
      if (/^(#{1,6})\s+/.test(t) || /^[-*]\s+/.test(t) || t.startsWith('>') || t.startsWith('```') || t.startsWith('$$') || t.startsWith('\\[')) break
      if (/\\begin\{(array|aligned|align\*?|matrix|pmatrix|bmatrix|vmatrix|Bmatrix|Vmatrix|cases|split|gather\*?|equation\*?)\}/.test(t) && !t.includes('$')) break
      if (/^(-{3,}|\*{3,}|_{3,})$/.test(t)) break
      para.push(t)
      i += 1
    }
    blocks.push({ type: 'para', inlines: splitInline(para.join('\n')) })
  }

  return { blocks, outline }
}

/** frontmatter 里挑出适合展示为标签的字段 */
export function pickFrontmatter(blocks: MdBlock[]): {
  tags: string[]
  meta: Array<{ key: string; label: string; value: string }>
  entries: Array<{ key: string; value: string }>
} {
  const fm = blocks.find((b) => b.type === 'frontmatter') as Extract<MdBlock, { type: 'frontmatter' }> | undefined
  if (!fm) return { tags: [], meta: [], entries: [] }

  const labelMap: Record<string, string> = {
    type: '类型',
    subject: '学科',
    mastery: '掌握度',
    error_type: '错因',
    mark: '批改',
    qid: '题号',
    task_no: '任务号',
    archetype: '原型',
    updated: '更新',
    created: '创建'
  }
  const typeMap: Record<string, string> = {
    'exam-archive': '试卷归档',
    'mistake-card': '错题原子卡',
    'knowledge-point': '知识考点',
    'learner-profile': '个人画像',
    moc: '总图',
    map: '总图'
  }

  const markMap: Record<string, string> = {
    wrong: '错误',
    half: '半对',
    right: '正确',
    correct: '正确',
    blank: '未答'
  }

  const tags: string[] = []
  const meta: Array<{ key: string; label: string; value: string }> = []
  for (const entry of fm.entries) {
    if (entry.key === 'tags') {
      tags.push(
        ...entry.value
          .replace(/^\[|\]$/g, '')
          .split(',')
          .map((t) => t.trim())
          .filter(Boolean)
      )
      continue
    }
    const label = labelMap[entry.key]
    if (!label) continue
    let value = entry.value
    if (entry.key === 'type') value = typeMap[value] || value
    if (entry.key === 'mark') value = markMap[value] || value
    if (entry.key === 'mastery') {
      const num = Number(value)
      value = Number.isFinite(num) ? `${Math.round(num * 100)}%` : value
    }
    if (value) meta.push({ key: entry.key, label, value })
  }
  return { tags, meta, entries: fm.entries }
}

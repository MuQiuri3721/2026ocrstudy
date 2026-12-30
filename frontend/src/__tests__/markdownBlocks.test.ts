import { describe, expect, it } from 'vitest'
import { inlineToText, parseMarkdown, pickFrontmatter } from '@/utils/markdownBlocks'

const SAMPLE = `---
type: mistake-card
subject: physics_high
mastery: 0.62
error_type: 概念混淆
tags: [zhiyue/mistake, flashcard]
---

# PHY-01 · 电场强度

> 来源：[[试卷归档]] ｜ [[知阅学习地图]]

## 题干

质量 \`m\` 的带电粒子以速度 **v** 垂直射入匀强磁场。

## 关联考点与先修双链

- 核心考点：[[PHY-01-电场强度]]
- 先修根因链：[[PHY-00-矢量合成]] → [[PHY-01-电场强度]]

> [!info] CHUNK-001 · 人教版必修三
> 电场强度定义为单位正电荷所受电场力。

> [!tip]- 点击展开参考答案与解析
> **参考答案**：半径 R = mv/qB

<!-- zhiyue:user-notes-start -->
## 我的复盘批注（增量同步保留区）

<!-- zhiyue:user-notes-end -->
`

describe('markdownBlocks', () => {
  it('解析 frontmatter 并映射为可读元信息', () => {
    const { blocks } = parseMarkdown(SAMPLE)
    const { tags, meta, entries } = pickFrontmatter(blocks)
    expect(tags).toEqual(['zhiyue/mistake', 'flashcard'])
    expect(meta.find((m) => m.key === 'type')?.value).toBe('错题原子卡')
    expect(meta.find((m) => m.key === 'mastery')?.value).toBe('62%')
    expect(meta.find((m) => m.key === 'error_type')?.value).toBe('概念混淆')
    // entries 保留原始值，供“加入复习/切学科”这类动作使用
    expect(entries.find((e) => e.key === 'type')?.value).toBe('mistake-card')
    expect(entries.find((e) => e.key === 'subject')?.value).toBe('physics_high')
  })

  it('生成标题区块与目录', () => {
    const { blocks, outline } = parseMarkdown(SAMPLE)
    const headings = blocks.filter((b) => b.type === 'heading')
    expect(headings).toHaveLength(4)
    expect(outline.map((o) => o.text)).toEqual([
      'PHY-01 · 电场强度',
      '题干',
      '关联考点与先修双链',
      '我的复盘批注（增量同步保留区）'
    ])
    expect(outline[0].level).toBe(1)
    expect(outline[0].anchor).toBe('md-h-0')
  })

  it('把 Obsidian callout 解析成结构化块', () => {
    const { blocks } = parseMarkdown(SAMPLE)
    const callouts = blocks.filter((b) => b.type === 'callout')
    expect(callouts).toHaveLength(2)
    if (callouts[0].type !== 'callout' || callouts[1].type !== 'callout') throw new Error('unexpected block')
    expect(callouts[0].kind).toBe('info')
    expect(callouts[0].collapsed).toBe(false)
    expect(inlineToText(callouts[0].title)).toContain('CHUNK-001')
    expect(callouts[1].collapsed).toBe(true)
  })

  it('列表项保留双链、粗体与行内代码', () => {
    const { blocks } = parseMarkdown(SAMPLE)
    const list = blocks.find((b) => b.type === 'list')
    if (!list || list.type !== 'list') throw new Error('list block missing')
    expect(list.items).toHaveLength(2)
    const second = list.items[1]
    expect(second.filter((s) => s.type === 'wikilink').map((s) => (s as { value: string }).value)).toEqual([
      'PHY-00-矢量合成',
      'PHY-01-电场强度'
    ])
  })

  it('隐藏 Obsidian 保留区 HTML 注释，且不产生空区块', () => {
    const { blocks, outline } = parseMarkdown(SAMPLE)
    const all = JSON.stringify(blocks)
    expect(all).not.toContain('zhiyue:user-notes-start')
    expect(outline).toHaveLength(4)
  })

  it('段落内保留粗体与行内代码片段', () => {
    const { blocks } = parseMarkdown(SAMPLE)
    const para = blocks.find((b) => b.type === 'para')
    if (!para || para.type !== 'para') throw new Error('para block missing')
    expect(para.inlines.some((s) => s.type === 'strong')).toBe(true)
    expect(para.inlines.some((s) => s.type === 'code')).toBe(true)
  })

  it('识别行内公式与行间公式', () => {
    const { blocks } = parseMarkdown('半径 $R = \\frac{mv}{qB}$ 恒定。\n\n$$\nT = \\frac{2\\pi m}{qB}\n$$\n')
    const para = blocks.find((b) => b.type === 'para')
    if (!para || para.type !== 'para') throw new Error('para block missing')
    expect(para.inlines.some((s) => s.type === 'math')).toBe(true)
    const mathBlock = blocks.find((b) => b.type === 'math')
    if (!mathBlock || mathBlock.type !== 'math') throw new Error('math block missing')
    expect(mathBlock.text).toContain('\\frac{2\\pi m}{qB}')
  })

  it('识别 \\[...\\]、\\(...\\) 与裸 \\begin{array} 矩阵块公式', () => {
    const raw = [
      '反对称矩阵满足 \\(a_{ij} = -a_{ji}\\)。',
      '\\[',
      'A = \\left[ \\begin{array}{ccc} 0 & a & b \\\\ -a & 0 & c \\\\ -b & -c & 0 \\end{array} \\right]',
      '\\]',
      '\\begin{array}{l}',
      'a_{ii} = 0',
      '\\end{array}'
    ].join('\n')
    const { blocks } = parseMarkdown(raw)
    const para = blocks.find((b) => b.type === 'para')
    if (!para || para.type !== 'para') throw new Error('para block missing')
    expect(para.inlines.some((s) => s.type === 'math' && s.value.includes('a_{ij}'))).toBe(true)
    const mathBlocks = blocks.filter((b) => b.type === 'math')
    expect(mathBlocks).toHaveLength(2)
    expect(mathBlocks[0].type === 'math' && mathBlocks[0].text).toContain('\\begin{array}{ccc}')
    expect(mathBlocks[1].type === 'math' && mathBlocks[1].text).toContain('a_{ii} = 0')
  })
})

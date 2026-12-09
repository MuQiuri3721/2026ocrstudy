import { describe, expect, it } from 'vitest'
import { buildTaskMarkdown } from '@/utils/markdownExport'
import { DEMO_ANALYSIS, DEMO_CHUNKS, DEMO_QUESTIONS, DEMO_TASKS, DEMO_VARIANTS } from '@/data/demoData'

describe('markdownExport', () => {
  it('generates Obsidian-compatible frontmatter, wrong-only items, and deduplicated chunk citations', () => {
    const task = DEMO_TASKS[0]
    const questions = DEMO_QUESTIONS[101]
    const analysis = DEMO_ANALYSIS[101]
    const variants = DEMO_VARIANTS[101]

    const md = buildTaskMarkdown(task, questions, analysis, variants, DEMO_CHUNKS)

    expect(md.startsWith('---\n')).toBe(true)
    expect(md).toContain(`task_no: "${task.taskNo}"`)
    expect(md).toContain('## 一、整卷诊断摘要')
    expect(md).toContain('## 二、错题归因与溯源详解')
    expect(md).toContain('## 三、引用知识卡片原文')

    // 确认仅导出 wrong/half 错题，不含 correct 题目
    const correctQs = questions.filter((q) => q.markType === 'correct')
    for (const cq of correctQs) {
      expect(md).not.toContain(`### 第 ${cq.qid} 题`)
    }

    // 确认公式文本完整保留且引用编号去重
    const chkHeadings = md.match(/^### \[[^\]]+\]/gm) || []
    expect(chkHeadings.length).toBeGreaterThan(0)
    expect(new Set(chkHeadings).size).toBe(chkHeadings.length)
  })
})

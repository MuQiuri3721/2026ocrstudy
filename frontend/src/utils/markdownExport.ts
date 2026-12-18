import type {
  KnowledgeChunkDetail,
  ParseTaskItem,
  QuestionItem,
  TaskAnalysisBundle,
  VariantQuestionItem
} from '@/types/domain'

/** 生成兼容 Obsidian / Notion 的结构化 Markdown 错题与知识卡片笔记 */
export function buildTaskMarkdown(
  task: ParseTaskItem,
  questions: QuestionItem[],
  analysis: TaskAnalysisBundle,
  variants: VariantQuestionItem[],
  chunks: Record<string, KnowledgeChunkDetail>
): string {
  const wrongQuestions = questions.filter((q) => q.markType === 'wrong' || q.markType === 'half')
  const usedChunkCodes = new Set<string>()
  const lines: string[] = [
    `---`,
    `title: "${task.fileName} · 错题归因与知识卡片"`,
    `task_no: "${task.taskNo}"`,
    `subject: "${task.subjectName || '多学科研学'}"`,
    `created_at: "${task.createdAt}"`,
    `tags: [知阅启思, ${task.subjectName || '多学科研学'}, 错题归因]`,
    `---`,
    ``,
    `# ${task.fileName} — 智能诊断笔记`,
    ``,
    `> 任务编号：\`${task.taskNo}\`　|　链路追踪：\`${task.traceId}\`　|　生成模型：${analysis.model}`,
    ``,
    `## 一、整卷诊断摘要`,
    ``,
    analysis.summary,
    ``,
    `### 薄弱知识点优先级（含考纲权重）`,
    ``,
    `| 知识点 | 章节 | 掌握度 | 考纲权重 | 上游先修根因 |`,
    `|---|---|---:|---:|---|`,
    ...analysis.weakPoints.map(
      (w) =>
        `| ${w.kpName} (\`${w.kpCode}\`) | ${w.chapter} | ${Math.round(w.mastery * 100)}% | ${w.examWeight.toFixed(2)} | ${w.rootCauseName || '—'} |`
    ),
    ``,
    `## 二、错题归因与溯源详解`,
    ``
  ]

  for (const q of wrongQuestions) {
    const qa = analysis.questionAnalyses.find((a) => a.questionId === q.id)
    const qVariants = variants.filter((v) => v.questionId === q.id)
    const scoreLabel = q.score != null ? `得分 ${q.score}/${q.fullScore}` : '未批改'
    lines.push(`### 第 ${q.qid} 题（${qa?.errorType || '待归因'} · ${scoreLabel}）`)
    lines.push(``)
    lines.push(`- **题干**：${q.stem.replace(/\n/g, ' ')}`)
    lines.push(`- **原卷作答**：${q.answerText}`)
    if (qa) {
      lines.push(`- **诊断建议**：${qa.diagnosticAdvice}`)
      lines.push(`- **双校验归因结论**（最低语义支撑度 ${qa.minSupportSim.toFixed(3)}）：`)
      for (const c of qa.claims) {
        c.chunkCodes.forEach((code) => usedChunkCodes.add(code))
        const refs = c.chunkCodes.map((code) => `\`[${code}]\``).join(' ')
        lines.push(`  - ${c.text} ${refs}`)
      }
      if (qa.rootCauseChain.length > 0) {
        const pathStr = [...qa.rootCauseChain]
          .sort((a, b) => b.depth - a.depth)
          .map((n) => `${n.name}(${Math.round(n.mastery * 100)}%)`)
          .join(' -> ')
        lines.push(`- **先修根因链路**：${pathStr}`)
      }
    }
    if (qVariants.length > 0) {
      lines.push(``)
      lines.push(`#### 同考点变式巩固（${qVariants.length} 题）`)
      qVariants.forEach((v, idx) => {
        lines.push(`${idx + 1}. ${v.stem}`)
        lines.push(`   - **参考答案**：${v.answer}`)
        lines.push(`   - **解析**：${v.explanation}`)
      })
    }
    lines.push(``)
  }

  if (usedChunkCodes.size > 0) {
    lines.push(`## 三、引用知识卡片原文`)
    lines.push(``)
    for (const code of usedChunkCodes) {
      const ch = chunks[code]
      if (!ch) continue
      lines.push(`### [${ch.chunkCode}] ${ch.kpName}`)
      lines.push(`- **章节**：${ch.chapter}　|　**出处**：${ch.source}`)
      lines.push(`- **课标要求**：${ch.curriculumRef}`)
      lines.push(`- **卡片正文**：${ch.content}`)
      lines.push(``)
    }
  }

  return lines.join('\n')
}

export function triggerMarkdownDownload(filename: string, content: string): void {
  const blob = new Blob([content], { type: 'text/markdown;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename.endsWith('.md') ? filename : `${filename}.md`
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  window.setTimeout(() => URL.revokeObjectURL(url), 1500)
}

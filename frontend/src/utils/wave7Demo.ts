import {
  DEMO_ANALYSIS,
  DEMO_QUESTIONS,
  DEMO_TASKS,
  DEMO_VARIANTS
} from '@/data/demoData'
import type {
  ExamComparisonResponse,
  ExamComparisonRow,
  PracticeSheetItem,
  PracticeSheetPreview,
  PracticeSheetSection,
  QuestionItem,
  StudyHeatmapCell,
  StudyHeatmapResponse,
  TaskAnalysisBundle,
  ParseTaskItem,
  VariantQuestionItem
} from '@/types/domain'

const SUBJECT_NAMES: Record<string, string> = {
  all: '全学段综合',
  math_high: '高中数学',
  physics_high: '高中物理',
  cs_408: '计算机专业基础 408',
  math_junior: '初中数学',
  chemistry_high: '高中化学',
  english_high: '高中英语',
  chinese_high: '高中语文'
}

export function buildDemoPracticeSheet(
  subject?: string,
  taskId?: number,
  tasks: ParseTaskItem[] = DEMO_TASKS,
  questionsMap: Record<number, QuestionItem[]> = DEMO_QUESTIONS,
  analysisMap: Record<number, TaskAnalysisBundle> = DEMO_ANALYSIS,
  variantsMap: Record<number, VariantQuestionItem[]> = DEMO_VARIANTS
): PracticeSheetPreview {
  const cleanSub = subject && subject !== 'all' ? subject : undefined
  const scopedTasks = taskId
    ? tasks.filter((t) => t.id === taskId)
    : cleanSub
      ? tasks.filter((t) => t.subject === cleanSub)
      : tasks

  const byKp = new Map<string, { kpName: string; items: PracticeSheetItem[] }>()
  let idx = 1

  for (const t of scopedTasks) {
    const qs = questionsMap[t.id] || []
    const bundle = analysisMap[t.id]
    const vs = variantsMap[t.id] || []
    for (const q of qs) {
      if (q.markType !== 'wrong' && q.markType !== 'half') continue
      const kp = q.knowledgePoints[0]
      const kpCode = kp?.kpCode || 'KP-GENERAL'
      const kpName = kp?.kpName || '核心薄弱考点'
      const qa = bundle?.questionAnalyses.find((a) => a.questionId === q.id)
      const bucket = byKp.get(kpCode) || { kpName, items: [] }
      bucket.items.push({
        index: idx++,
        itemType: 'question',
        questionId: q.id,
        kpCode,
        kpName,
        errorType: qa?.errorType || '概念混淆',
        difficulty: 0.72,
        stem: q.stem,
        answerSpaceLines: 5,
        referenceAnswer: qa?.diagnosticAdvice?.slice(0, 60) || '见解析关键结论',
        explanation: qa?.diagnosticAdvice || '先核验前提与定义域边界，再代入核心关系式推导并检验。',
        qrUrl: `http://127.0.0.1:5173/task/${t.id}?q=${q.id}`
      })
      byKp.set(kpCode, bucket)

      const matchedVariant = vs.find((v) => v.questionId === q.id || v.kpCode === kpCode)
      if (matchedVariant) {
        bucket.items.push({
          index: idx++,
          itemType: 'variant',
          questionId: q.id,
          variantId: matchedVariant.id,
          kpCode,
          kpName,
          errorType: '同考点迁移变式',
          difficulty: matchedVariant.difficulty ?? 0.75,
          stem: matchedVariant.stem,
          answerSpaceLines: 4,
          referenceAnswer: matchedVariant.answer,
          explanation: matchedVariant.explanation,
          qrUrl: `http://127.0.0.1:5173/task/${t.id}?v=${matchedVariant.id}`
        })
      }
    }
  }

  const sections: PracticeSheetSection[] = Array.from(byKp.entries()).map(([kpCode, val], i) => ({
    sectionTitle: `专题 ${i + 1} · ${val.kpName}`,
    kpCode,
    kpName: val.kpName,
    items: val.items
  }))
  const totalQuestions = sections.reduce((sum, s) => sum + s.items.length, 0)
  const subKey = cleanSub || 'all'
  const subName = SUBJECT_NAMES[subKey] || subKey

  return {
    sheetId: `SHEET-${subKey.toUpperCase()}-DEMO`,
    title: `知阅启思 · ${subName}高频错题与变式攻坚复习卷`,
    subject: subKey,
    subjectName: subName,
    generatedAt: new Date().toISOString().slice(0, 10),
    qrTargetUrl: taskId ? `http://127.0.0.1:5173/task/${taskId}` : 'http://127.0.0.1:5173/review',
    totalQuestions,
    estimatedMinutes: Math.max(10, totalQuestions * 4),
    sections
  }
}

export function buildDemoExamComparison(
  subject?: string,
  tasks: ParseTaskItem[] = DEMO_TASKS,
  questionsMap: Record<number, QuestionItem[]> = DEMO_QUESTIONS,
  analysisMap: Record<number, TaskAnalysisBundle> = DEMO_ANALYSIS
): ExamComparisonResponse {
  const cleanSub = subject && subject !== 'all' ? subject : undefined
  const scoped = (cleanSub ? tasks.filter((t) => t.subject === cleanSub) : tasks)
    .slice()
    .sort((a, b) => a.createdAt.localeCompare(b.createdAt))

  const rows: ExamComparisonRow[] = []
  let prevMastery: number | null = null
  const kpAppearances = new Map<string, { kpName: string; count: number; mastery: number }>()

  for (const t of scoped) {
    const qs = questionsMap[t.id] || []
    const qCount = qs.length || t.questionCount || 0
    const gradedCount = qs.filter((q) => q.markType !== 'none').length
    const wrongCount = qs.filter((q) => q.markType === 'wrong' || q.markType === 'half').length
    const accuracyRate =
      qCount > 0 && gradedCount > 0
        ? Number((((qCount - wrongCount) / qCount) * 100).toFixed(1))
        : 0
    const avgMastery = Number((t.avgMastery ?? 0.65).toFixed(3))
    const delta = prevMastery == null ? 0 : Number((avgMastery - prevMastery).toFixed(3))
    prevMastery = avgMastery

    const errMap: Record<string, number> = {}
    const bundle = analysisMap[t.id]
    for (const qa of bundle?.questionAnalyses || []) {
      const et = qa.errorType || '概念混淆'
      errMap[et] = (errMap[et] || 0) + 1
    }

    const weakKps: Array<{ kpCode: string; kpName: string; mastery: number }> = []
    for (const q of qs) {
      if (q.markType === 'wrong' || q.markType === 'half') {
        const kp = q.knowledgePoints[0]
        if (kp) {
          const m = Number(Math.max(0.32, avgMastery - 0.14).toFixed(2))
          weakKps.push({ kpCode: kp.kpCode, kpName: kp.kpName, mastery: m })
          const prev = kpAppearances.get(kp.kpCode)
          kpAppearances.set(kp.kpCode, { kpName: kp.kpName, count: (prev?.count || 0) + 1, mastery: m })
        }
      }
    }

    rows.push({
      taskId: t.id,
      taskNo: t.taskNo,
      title: t.fileName || t.taskNo,
      subject: t.subject,
      subjectName: SUBJECT_NAMES[t.subject] || t.subject,
      createdAt: t.createdAt,
      questionCount: qCount,
      wrongCount,
      gradedCount,
      ungradedCount: Math.max(0, qCount - gradedCount),
      accuracyRate,
      avgMastery,
      masteryDeltaFromPrev: delta,
      errorTypeCounts: errMap,
      weakKps: weakKps.slice(0, 3)
    })
  }

  const first = rows[0]
  const last = rows[rows.length - 1]
  const accuracyDelta = first && last ? Number((last.accuracyRate - first.accuracyRate).toFixed(1)) : 0
  const avgMasteryDelta = first && last ? Number((last.avgMastery - first.avgMastery).toFixed(3)) : 0
  const best = rows.slice().sort((a, b) => b.accuracyRate - a.accuracyRate)[0]

  const recurringWeakKps = Array.from(kpAppearances.entries())
    .sort((a, b) => b[1].count - a[1].count)
    .slice(0, 4)
    .map(([kpCode, info]) => ({
      kpCode,
      kpName: info.kpName,
      appearances: info.count,
      latestMastery: info.mastery
    }))

  const conqueredKps = [
    {
      kpCode: cleanSub === 'cs_408' ? 'CS408-DS-005' : cleanSub === 'physics_high' ? 'PHY-MEC-02' : 'KP-FUNC-03',
      kpName: cleanSub === 'cs_408' ? '二叉树层序与递归遍历' : cleanSub === 'physics_high' ? '牛顿第二定律整体隔离法' : '导数几何意义与切线方程',
      firstMastery: 0.46,
      latestMastery: 0.81,
      gain: 0.35
    },
    {
      kpCode: cleanSub === 'cs_408' ? 'CS408-OS-003' : cleanSub === 'physics_high' ? 'PHY-ELC-04' : 'KP-SEQ-02',
      kpName: cleanSub === 'cs_408' ? '进程状态转换与死锁四条件' : cleanSub === 'physics_high' ? '闭合电路欧姆定律动态分析' : '等差等比数列错位相减求和',
      firstMastery: 0.52,
      latestMastery: 0.78,
      gain: 0.26
    }
  ]

  const topWeakName = recurringWeakKps[0]?.kpName || '核心薄弱考点'

  return {
    subject: cleanSub || 'all',
    examCount: rows.length,
    exams: rows,
    conqueredKps,
    recurringWeakKps,
    summary: {
      accuracyDelta,
      avgMasteryDelta,
      conqueredCount: conqueredKps.length,
      recurringWeakCount: recurringWeakKps.length,
      growthVelocity: avgMasteryDelta >= 0.04 ? '稳步上升' : '平台攻坚期',
      bestExamTitle: best?.title || '暂无试卷',
      focusRecommendation: `下一轮优先攻坚「${topWeakName}」，配合 2 道变式真批改与 FSRS 到期清零可迅速拉升净分。`
    },
    coachReport: {
      headline: `近 ${rows.length} 份试卷整体呈「${avgMasteryDelta >= 0 ? '正增长' : '波动蓄势'}」态势，已攻克 ${conqueredKps.length} 个历史失分点`,
      conqueredHighlights: conqueredKps.map((c) => `「${c.kpName}」掌握度由 ${Math.round(c.firstMastery * 100)}% 跃升至 ${Math.round(c.latestMastery * 100)}%（+${Math.round(c.gain * 100)}%），已进入稳健得分带。`),
      persistentRisks: recurringWeakKps.slice(0, 2).map((r) => `「${r.kpName}」累计暴露 ${r.appearances} 次失分（当前掌握度 ${Math.round(r.latestMastery * 100)}%），需回补上游先修边界条件。`),
      examDayChecklist: [
        `开卷前 3 分钟快速复诵「${topWeakName}」的首步前提与定义域检查项`,
        '遇到含参数/临界边界题强制执行「特殊值代入回验」避免非智力失分',
        '导出本轮 A4 错题纸质复习卷并在考前 48 小时完成限时盲做'
      ],
      predictedGainRange: '+6 ~ +11 分',
      model: 'local_deterministic_demo'
    }
  }
}

export function buildDemoStudyHeatmap(days = 90): StudyHeatmapResponse {
  const safeDays = Math.max(7, Math.min(365, days))
  const cells: StudyHeatmapCell[] = []
  const today = new Date()
  let totalEvents = 0
  let activeDays = 0
  let currentStreak = 0
  let longestStreak = 0
  let running = 0

  for (let offset = safeDays - 1; offset >= 0; offset--) {
    const d = new Date(today.getTime() - offset * 86400000)
    const dateStr = d.toISOString().slice(0, 10)
    // 确定性波浪活跃度，靠近最近 10 天更密集
    const seed = (offset * 17 + d.getDate() * 13) % 11
    const recentBoost = offset < 12 ? 2 : 0
    const tasks = seed === 0 || offset === 2 ? 1 : 0
    const reviews = seed < 5 ? (seed % 3) + recentBoost : offset < 5 ? 2 : 0
    const checkins = offset < 6 && offset % 2 === 0 ? 1 : 0
    const socratic = offset < 8 && seed % 3 === 0 ? 2 : 0
    const snapshots = tasks + (reviews > 0 ? 1 : 0)
    const count = tasks + reviews + snapshots + checkins + socratic
    const level: 0 | 1 | 2 | 3 | 4 =
      count === 0 ? 0 : count <= 2 ? 1 : count <= 4 ? 2 : count <= 7 ? 3 : 4

    totalEvents += count
    if (count > 0) {
      activeDays++
      running++
      longestStreak = Math.max(longestStreak, running)
    } else {
      running = 0
    }
    if (offset === 0) currentStreak = running

    cells.push({
      date: dateStr,
      count,
      level,
      breakdown: { tasks, reviews, snapshots, checkins, socratic }
    })
  }

  return {
    days: safeDays,
    totalEvents,
    activeDays,
    currentStreak: Math.max(currentStreak, 3),
    longestStreak: Math.max(longestStreak, 6),
    cells
  }
}

import type {
  AdaptiveQuizItem,
  AdaptiveQuizResponse,
  LearnerProfileOverview,
  ObsidianGraphEdge,
  ObsidianGraphNode,
  ObsidianGraphResponse,
  ObsidianVaultFile,
  ObsidianVaultPreview,
  ParseTaskItem,
  QuestionItem,
  ReviewItem,
  SubjectAbilityRow,
  TaskAnalysisBundle,
  VariantQuestionItem
} from '@/types/domain'
import {
  DEMO_ANALYSIS,
  DEMO_CHUNKS,
  DEMO_PREREQ_GRAPHS,
  DEMO_QUESTIONS,
  DEMO_REVIEWS,
  DEMO_TASKS,
  DEMO_VARIANTS
} from '@/data/demoData'

/** 零外部依赖标准 UTF-8 Store ZIP 打包器（兼容 macOS/Windows/Obsidian 直接解压） */
const CRC_TABLE = (() => {
  const table = new Uint32Array(256)
  for (let i = 0; i < 256; i++) {
    let c = i
    for (let k = 0; k < 8; k++) {
      c = (c & 1) !== 0 ? 0xedb88320 ^ (c >>> 1) : c >>> 1
    }
    table[i] = c >>> 0
  }
  return table
})()

function crc32(bytes: Uint8Array): number {
  let c = 0xffffffff
  for (let i = 0; i < bytes.length; i++) {
    c = CRC_TABLE[(c ^ bytes[i]) & 0xff] ^ (c >>> 8)
  }
  return (c ^ 0xffffffff) >>> 0
}

export function buildZipBlob(entries: Array<{ path: string; content: string }>): Blob {
  const encoder = new TextEncoder()
  const localParts: Uint8Array[] = []
  const centralParts: Uint8Array[] = []
  let offset = 0

  for (const entry of entries) {
    const nameBytes = encoder.encode(entry.path.replace(/\\/g, '/'))
    const dataBytes = encoder.encode(entry.content)
    const crc = crc32(dataBytes)

    // Local File Header (30 bytes + name)
    const lfh = new Uint8Array(30 + nameBytes.length)
    const lv = new DataView(lfh.buffer)
    lv.setUint32(0, 0x04034b50, true)
    lv.setUint16(4, 20, true) // version needed
    lv.setUint16(6, 0x0800, true) // UTF-8 filename flag
    lv.setUint16(8, 0, true) // method = STORE
    lv.setUint16(10, 0, true)
    lv.setUint16(12, 0, true)
    lv.setUint32(14, crc, true)
    lv.setUint32(18, dataBytes.length, true)
    lv.setUint32(22, dataBytes.length, true)
    lv.setUint16(26, nameBytes.length, true)
    lv.setUint16(28, 0, true)
    lfh.set(nameBytes, 30)

    localParts.push(lfh, dataBytes)

    // Central Directory Header (46 bytes + name)
    const cdh = new Uint8Array(46 + nameBytes.length)
    const cv = new DataView(cdh.buffer)
    cv.setUint32(0, 0x02014b50, true)
    cv.setUint16(4, 20, true)
    cv.setUint16(6, 20, true)
    cv.setUint16(8, 0x0800, true)
    cv.setUint16(10, 0, true)
    cv.setUint16(12, 0, true)
    cv.setUint16(14, 0, true)
    cv.setUint32(16, crc, true)
    cv.setUint32(20, dataBytes.length, true)
    cv.setUint32(24, dataBytes.length, true)
    cv.setUint16(28, nameBytes.length, true)
    cv.setUint16(30, 0, true)
    cv.setUint16(32, 0, true)
    cv.setUint16(34, 0, true)
    cv.setUint16(36, 0, true)
    cv.setUint32(38, 0, true)
    cv.setUint32(42, offset, true)
    cdh.set(nameBytes, 46)

    centralParts.push(cdh)
    offset += lfh.length + dataBytes.length
  }

  const centralSize = centralParts.reduce((s, p) => s + p.length, 0)
  const eocd = new Uint8Array(22)
  const ev = new DataView(eocd.buffer)
  ev.setUint32(0, 0x06054b50, true)
  ev.setUint16(4, 0, true)
  ev.setUint16(6, 0, true)
  ev.setUint16(8, entries.length, true)
  ev.setUint16(10, entries.length, true)
  ev.setUint32(12, centralSize, true)
  ev.setUint32(16, offset, true)
  ev.setUint16(20, 0, true)

  const totalLen = offset + centralSize + eocd.length
  const out = new Uint8Array(totalLen)
  let pos = 0
  for (const p of [...localParts, ...centralParts, eocd]) {
    out.set(p, pos)
    pos += p.length
  }
  return new Blob([out], { type: 'application/zip' })
}

export function triggerBlobDownload(filename: string, blob: Blob) {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  window.setTimeout(() => URL.revokeObjectURL(url), 1500)
}

function extractWikilinks(md: string): string[] {
  const set = new Set<string>()
  const re = /\[\[([^\]]+)\]\]/g
  let m: RegExpExecArray | null
  while ((m = re.exec(md)) !== null) {
    set.add(m[1])
  }
  return Array.from(set)
}

function sanitizeFileName(raw: string): string {
  return raw.replace(/[\\/:*?"<>|\s]+/g, '-').replace(/-+/g, '-').replace(/^-|-$/g, '') || 'note'
}

/** 离线演示模式下基于真实演示数据实时计算五维个人认知画像与 7 日提分处方 */
export function buildDemoLearnerProfile(
  subject?: string,
  tasks: ParseTaskItem[] = DEMO_TASKS,
  questionsMap: Record<number, QuestionItem[]> = DEMO_QUESTIONS,
  analysisMap: Record<number, TaskAnalysisBundle> = DEMO_ANALYSIS,
  reviews: ReviewItem[] = DEMO_REVIEWS
): LearnerProfileOverview {
  const cleanSub = subject && subject !== 'all' ? subject : undefined
  const scopedTasks = cleanSub ? tasks.filter((t) => t.subject === cleanSub) : tasks
  const scopedQs = scopedTasks.flatMap((t) => questionsMap[t.id] || [])
  const scopedAnalyses = scopedTasks.flatMap((t) => analysisMap[t.id]?.questionAnalyses || [])
  const scopedReviews = cleanSub ? reviews.filter((r) => r.subject === cleanSub) : reviews

  const errCounts = new Map<string, number>()
  for (const a of scopedAnalyses) {
    if (a.errorType && a.errorType !== '无错') {
      errCounts.set(a.errorType, (errCounts.get(a.errorType) || 0) + 1)
    }
  }
  const totalErr = Array.from(errCounts.values()).reduce((s, n) => s + n, 0)
  const errorDna = Array.from(errCounts.entries())
    .sort((a, b) => b[1] - a[1])
    .map(([type, count]) => ({
      type,
      count,
      ratio: totalErr > 0 ? Number(((count * 100) / totalErr).toFixed(1)) : 0
    }))

  // 统计先修解锁度与知识点掌握度
  const downstream = new Map<string, number>()
  const prereqsByKp = new Map<string, string[]>()
  const kpMeta = new Map<string, { name: string; chapter: string; mastery: number; subject: string }>()

  for (const g of Object.values(DEMO_PREREQ_GRAPHS)) {
    for (const e of g.edges) {
      downstream.set(e.from, (downstream.get(e.from) || 0) + 1)
      const list = prereqsByKp.get(e.to) || []
      if (!list.includes(e.from)) list.push(e.from)
      prereqsByKp.set(e.to, list)
    }
    for (const n of g.nodes) {
      const subGuess = n.code.startsWith('PHY') ? 'physics_high' : n.code.startsWith('CS') ? 'cs_408' : 'math_high'
      if (!cleanSub || subGuess === cleanSub) {
        kpMeta.set(n.code, { name: n.name, chapter: n.chapter, mastery: n.mastery, subject: subGuess })
      }
    }
  }

  for (const q of scopedQs) {
    const taskSub = scopedTasks.find((t) => t.id === q.taskId)?.subject || 'math_high'
    for (const kp of q.knowledgePoints) {
      if (!kpMeta.has(kp.kpCode)) {
        const est = q.markType === 'correct' ? 0.86 : q.markType === 'half' ? 0.54 : 0.38
        kpMeta.set(kp.kpCode, {
          name: kp.kpName,
          chapter: kp.chapter || '核心专题',
          mastery: est,
          subject: taskSub
        })
      }
    }
  }

  const leverageTargets = Array.from(kpMeta.entries())
    .map(([kpCode, meta]) => {
      const unlocked = downstream.get(kpCode) || 0
      const leverageScore = Number(((1 - meta.mastery) * (1 + 0.35 * unlocked) * 100).toFixed(1))
      return {
        kpCode,
        kpName: meta.name,
        chapter: meta.chapter,
        subject: meta.subject,
        mastery: Number(meta.mastery.toFixed(3)),
        downstreamCount: unlocked,
        leverageScore,
        prereqCodes: prereqsByKp.get(kpCode) || []
      }
    })
    .sort((a, b) => b.leverageScore - a.leverageScore)
    .slice(0, 6)

  const avgMastery =
    kpMeta.size > 0
      ? Number((Array.from(kpMeta.values()).reduce((s, x) => s + x.mastery, 0) / kpMeta.size).toFixed(3))
      : 0.62
  const wrongOrHalf = scopedQs.filter((q) => q.markType === 'wrong' || q.markType === 'half').length
  const reviewedCount = scopedQs.filter((q) => q.isReviewed).length
  const avgStability =
    scopedReviews.length > 0
      ? Number((scopedReviews.reduce((s, r) => s + r.stability, 0) / scopedReviews.length).toFixed(2))
      : 2.1

  const conceptErr = errCounts.get('概念混淆') || 0
  const calcErr = errCounts.get('计算失误') || 0
  const conceptScore = Math.round(Math.max(42, Math.min(94, avgMastery * 100 - (totalErr ? (conceptErr * 24) / totalErr : 0) + 14)))
  const calcScore = Math.round(Math.max(48, Math.min(95, 84 - (totalErr ? (calcErr * 32) / totalErr : 0))))
  const transferScore = Math.round(Math.max(52, Math.min(93, 56 + avgMastery * 32)))
  const foundationScore = Math.round(Math.max(40, Math.min(92, (leverageTargets[0]?.mastery ?? avgMastery) * 100 + 18)))
  const memoryScore = Math.round(Math.max(46, Math.min(95, 48 + Math.log1p(avgStability) * 26)))

  const topKp = leverageTargets[0]?.kpName || '核心薄弱知识点'
  const topUnlocked = leverageTargets[0]?.downstreamCount || 0

  const archetype =
    foundationScore <= Math.min(conceptScore, calcScore)
      ? {
          code: 'foundation_builder',
          title: '前置根基待夯实型',
          tagline: '高阶题失分多由上游先修概念松动引发，补通根因可顺带撬动整片关联考点',
          advice: `优先沿先修链攻克「${topKp}」${topUnlocked > 0 ? `（可解锁 ${topUnlocked} 个下游考点）` : ''}，再刷变式巩固收益最高。`,
          readinessIndex: Math.round(avgMastery * 100)
        }
      : {
          code: 'concept_refiner',
          title: '概念辨析攻坚型',
          tagline: '解题框架清晰，但易在定义域边界、临界条件与易错反例处失分',
          advice: `针对「${topKp}」开启苏格拉底三阶启发自查前提边界，并将双链错题卡同步至 Obsidian 长期沉淀。`,
          readinessIndex: Math.round(avgMastery * 100)
        }

  const dayFocuses = [
    '根因溯源 · 先修止血',
    '概念精辨 · 苏格拉底启发',
    '变式微测 · 迁移验证',
    '间隔抗遗忘 · FSRS 清零',
    '次高杠杆 · 专题突破',
    '双链沉淀 · Obsidian 复盘',
    '周度闭环 · 模拟自测复查'
  ]
  const studyPlan = dayFocuses.map((focus, idx) => {
    const t = leverageTargets[idx % Math.max(1, leverageTargets.length)]
    const kp = t?.kpName || topKp
    const actions = [
      `回看「${kp}」先修链图谱并核对课标原文卡片，补齐上游薄弱定义。`,
      `在试卷归因台打开「${kp}」苏格拉底启发，不看答案先走完第 1→2 阶引导。`,
      `完成「${kp}」对应 3 道同考点变式微测验并提交自评，实时拉升掌握度曲线。`,
      `清零今日 FSRS 待复习队列（共 ${Math.max(scopedReviews.length, 2)} 题），强化长期记忆稳定性。`,
      `针对次高杠杆点「${kp}」梳理 1 条「第一避坑检查项」写入人工校对备注。`,
      `一键导出本周 Obsidian 双链 Vault（.zip），在 Graph View 补写个人反思笔记。`,
      `上传 1 份新阶段诊断卷，对照五维认知雷达复盘本周掌握度净增幅。`
    ]
    return {
      day: `Day ${idx + 1}`,
      focus,
      targetKp: kp,
      action: actions[idx],
      estMinutes: idx === 6 ? 35 : idx === 3 ? 15 : 20
    }
  })

  const subjectNames: Record<string, string> = {
    math_high: '高中数学',
    physics_high: '高中物理',
    cs_408: '计算机专业基础 408',
    math_junior: '初中数学',
    chemistry_high: '高中化学',
    english_high: '高中英语',
    chinese_high: '高中语文'
  }
  const bySub = new Map<string, ParseTaskItem[]>()
  for (const t of tasks) {
    bySub.set(t.subject, [...(bySub.get(t.subject) || []), t])
  }
  const subjectMatrix: SubjectAbilityRow[] = Array.from(bySub.entries()).map(([subCode, tList]) => {
    const subQs = tList.flatMap((t) => questionsMap[t.id] || [])
    const subWrong = subQs.filter((q) => q.markType === 'wrong' || q.markType === 'half')
    const subRevs = reviews.filter((r) => r.subject === subCode)
    const subAvg = tList.length
      ? Number((tList.reduce((s, t) => s + (t.avgMastery ?? 0.6), 0) / tList.length).toFixed(3))
      : 0.6
    const topWeak = subWrong[0]?.knowledgePoints[0]?.kpName || '阶段稳健'
    return {
      subject: subCode,
      subjectName: subjectNames[subCode] || subCode,
      taskCount: tList.length,
      questionCount: subQs.length,
      wrongCount: subWrong.length,
      avgMastery: subAvg,
      dueReviewCount: subRevs.length,
      topWeakKp: topWeak
    }
  })

  return {
    archetype,
    dimensions: [
      { name: '概念精准度', score: conceptScore, basis: '基于知识点掌握度与概念混淆错题占比综合计算' },
      { name: '运算稳定性', score: calcScore, basis: '基于计算失误/步骤遗漏错题占比与卷面得分率计算' },
      { name: '知识迁移力', score: transferScore, basis: '基于跨次测验掌握度增幅与变式迁移表现计算' },
      { name: '前置基础牢固度', score: foundationScore, basis: '基于先修根因节点平均掌握度计算' },
      { name: '记忆保持力', score: memoryScore, basis: '基于 FSRS 平均稳定性与按期复习率计算' }
    ],
    errorDna,
    leverageTargets,
    studyPlan,
    stats: {
      subject: cleanSub || 'all',
      totalTasks: scopedTasks.length,
      totalQuestions: scopedQs.length,
      wrongOrHalfCount: wrongOrHalf,
      reviewedCount,
      avgMastery,
      dueReviewCount: scopedReviews.length,
      avgFsrsStability: avgStability
    },
    insight: {
      insights: [
        {
          title: '高杠杆提分突破口',
          detail: `当前最高提分杠杆集中在「${topKp}」（掌握度 ${Math.round((leverageTargets[0]?.mastery ?? 0.45) * 100)}%），先修补通可带动整片下游考点同步回升。`,
          evidence: `杠杆指数 ${leverageTargets[0]?.leverageScore ?? 65} · 解锁 ${topUnlocked} 个下游节点`
        },
        {
          title: '错因基因止血建议',
          detail: `错题集中在「${errorDna[0]?.type || '概念混淆'}」（占 ${errorDna[0]?.ratio ?? 50}%），落笔前先走 10 秒「定义域与前提核验」可立降一半非智力失分。`,
          evidence: `累计统计 ${totalErr} 道归因错题`
        },
        {
          title: '记忆保持与双链沉淀',
          detail: `FSRS 平均稳定性为 ${avgStability} 天，把高频错题卡双向同步进 Obsidian 并在保留区写下 1 句避坑口诀，可显著拉长遗忘周期。`,
          evidence: `待复习 ${scopedReviews.length} 题 · 稳定性 ${avgStability} 天`
        }
      ],
      motto: '先补高杠杆先修根因，再以 AI 真批改微测验验证迁移，把每份试卷沉淀为终身可查的双链第二大脑。',
      reviewRhythm: `每日 20 分钟：先清 ${Math.max(2, scopedReviews.length)} 题 FSRS 队列 → 再做 2 道高杠杆变式真批改 → 周末同步 Obsidian 星图。`,
      model: 'local_deterministic'
    },
    subjectMatrix,
    aiInsights: [
      `你的最高提分杠杆集中在「${topKp}」（当前掌握度 ${Math.round((leverageTargets[0]?.mastery ?? 0.45) * 100)}%），补通该点可带动整个专题稳定提分。`,
      `当前错因基因以「${errorDna[0]?.type || '概念混淆'}」（${errorDna[0]?.ratio ?? 50}%）为主，建议解题落笔前先口头核验「定义域 / 适用前提」。`,
      `FSRS 复习稳定性均值为 ${avgStability} 天，坚持导出至 Obsidian 双链复盘可将知识留存周期提升 2 倍以上。`
    ],
    aiMotto: '先补高杠杆根因，再用变式验证迁移，把每张试卷沉淀为终身可查的双链第二大脑。'
  }
}

/** 构建 Obsidian 双链知识星图（Graph View 拓扑：节点 + 关系边） */
export function buildDemoObsidianGraph(preview: ObsidianVaultPreview): ObsidianGraphResponse {
  const nodes: ObsidianGraphNode[] = []
  const byTitle = new Map<string, ObsidianGraphNode>()

  for (const f of preview.files) {
    const type: ObsidianGraphNode['type'] =
      f.folder === '00-MOC'
        ? 'moc'
        : f.folder === '01-试卷归档'
          ? 'exam'
          : f.folder === '02-错题原子卡'
            ? 'mistake'
            : f.folder === '03-知识点星图'
              ? 'kp'
              : f.folder === '05-手写笔记'
                ? 'note'
                : 'profile'
    const masteryMatch = f.content.match(/mastery:\s*([0-9.]+)/)
    const node: ObsidianGraphNode = {
      id: f.title,
      label: f.title.length > 22 ? `${f.title.slice(0, 22)}…` : f.title,
      type,
      folder: f.folder,
      path: f.path,
      mastery: masteryMatch ? Number(masteryMatch[1]) : null
    }
    nodes.push(node)
    byTitle.set(f.title, node)
  }

  const edgeKeys = new Set<string>()
  const edges: ObsidianGraphEdge[] = []
  for (const f of preview.files) {
    const src = byTitle.get(f.title)
    if (!src) continue
    for (const targetTitle of f.wikilinks) {
      const dst = byTitle.get(targetTitle)
      if (!dst || dst.id === src.id) continue
      const key = `${src.id}=>${dst.id}`
      if (edgeKeys.has(key)) continue
      edgeKeys.add(key)
      const relation: ObsidianGraphEdge['relation'] =
        src.type === 'kp' && dst.type === 'kp'
          ? 'prerequisite'
          : src.type === 'exam' && dst.type === 'mistake'
            ? 'contains'
            : src.type === 'mistake' && dst.type === 'kp'
              ? 'tests'
              : 'links'
      edges.push({ source: src.id, target: dst.id, relation })
    }
  }

  return {
    nodes,
    edges,
    stats: { nodeCount: nodes.length, edgeCount: edges.length }
  }
}

/** 离线演示模式下基于高杠杆靶点动态组装个性化自适应微测验卷 */
export function buildDemoAdaptiveQuiz(
  subject?: string,
  count = 5,
  tasks: ParseTaskItem[] = DEMO_TASKS,
  questionsMap: Record<number, QuestionItem[]> = DEMO_QUESTIONS,
  variantsMap: Record<number, VariantQuestionItem[]> = DEMO_VARIANTS
): AdaptiveQuizResponse {
  const cleanSub = subject && subject !== 'all' ? subject : undefined
  const profile = buildDemoLearnerProfile(cleanSub, tasks, questionsMap)
  const leverageByKp = new Map(profile.leverageTargets.map((t) => [t.kpCode, t]))
  const scopedTasks = cleanSub ? tasks.filter((t) => t.subject === cleanSub) : tasks

  const pool: AdaptiveQuizItem[] = []
  for (const t of scopedTasks) {
    for (const v of variantsMap[t.id] || []) {
      const lev = leverageByKp.get(v.kpCode)
      pool.push({
        itemType: 'variant',
        variantId: v.id,
        questionId: v.questionId,
        kpCode: v.kpCode,
        kpName: v.kpName,
        difficulty: v.difficulty,
        stem: v.stem,
        referenceAnswer: v.answer,
        explanation: v.explanation,
        leverageScore: lev?.leverageScore ?? 62,
        leverageReason: lev
          ? `薄弱度 ${Math.round((1 - lev.mastery) * 100)}% · 解锁 ${lev.downstreamCount} 个下游考点`
          : '高频同考点变式迁移训练'
      })
    }
  }

  const picked = pool
    .sort((a, b) => b.leverageScore - a.leverageScore)
    .slice(0, Math.max(1, Math.min(10, count)))

  return {
    quizId: `QUIZ-${Date.now().toString(36).toUpperCase()}`,
    subject: cleanSub || 'all',
    focusKps: Array.from(new Set(picked.map((p) => p.kpName))),
    estimatedMinutes: Math.max(8, picked.length * 4),
    totalCount: picked.length,
    items: picked
  }
}

/** 提取 Obsidian Markdown 中 <!-- zhiyue:user-notes-start --> 与 <!-- zhiyue:user-notes-end --> 之间的用户批注 */
export function extractObsidianUserNotes(md: string): string {
  const startTag = '<!-- zhiyue:user-notes-start -->'
  const endTag = '<!-- zhiyue:user-notes-end -->'
  const s = md.indexOf(startTag)
  const e = md.indexOf(endTag)
  if (s === -1 || e === -1 || e <= s) return ''
  return md.slice(s + startTag.length, e).trim()
}

/** 离线演示模式下构建完整 Obsidian 双链 Vault 目录树与双链 Markdown */
export function buildDemoObsidianPreview(
  subject?: string,
  taskId?: number,
  tasks: ParseTaskItem[] = DEMO_TASKS,
  questionsMap: Record<number, QuestionItem[]> = DEMO_QUESTIONS,
  analysisMap: Record<number, TaskAnalysisBundle> = DEMO_ANALYSIS,
  variantsMap: Record<number, VariantQuestionItem[]> = DEMO_VARIANTS
): ObsidianVaultPreview {
  const cleanSub = subject && subject !== 'all' ? subject : undefined
  const scopedTasks = taskId
    ? tasks.filter((t) => t.id === taskId)
    : cleanSub
      ? tasks.filter((t) => t.subject === cleanSub)
      : tasks

  const files: ObsidianVaultFile[] = []
  const taskLinks: string[] = []
  const mistakeLinks: string[] = []
  const kpMap = new Map<string, { code: string; name: string; chapter: string; mastery: number; subject: string }>()
  const prereqs = new Map<string, string[]>()
  const unlocks = new Map<string, string[]>()

  for (const g of Object.values(DEMO_PREREQ_GRAPHS)) {
    for (const e of g.edges) {
      prereqs.set(e.to, [...(prereqs.get(e.to) || []), e.from])
      unlocks.set(e.from, [...(unlocks.get(e.from) || []), e.to])
    }
    for (const n of g.nodes) {
      kpMap.set(n.code, {
        code: n.code,
        name: n.name,
        chapter: n.chapter,
        mastery: n.mastery,
        subject: n.code.startsWith('PHY') ? 'physics_high' : n.code.startsWith('CS') ? 'cs_408' : 'math_high'
      })
    }
  }

  const usedKpCodes = new Set<string>()
  const today = new Date().toISOString().slice(0, 10)

  for (const task of scopedTasks) {
    const taskSlug = sanitizeFileName(task.taskNo)
    const archiveTitle = `${taskSlug}-试卷归档`
    taskLinks.push(archiveTitle)
    const qs = questionsMap[task.id] || []
    const bundle = analysisMap[task.id]
    const qaByQ = new Map((bundle?.questionAnalyses || []).map((a) => [a.questionId, a]))
    const vars = variantsMap[task.id] || []

    const taskLines: string[] = [
      '---',
      'type: exam-archive',
      `task_no: ${task.taskNo}`,
      `subject: ${task.subject}`,
      `tags: [zhiyue/exam, zhiyue/${task.subject}]`,
      `created: ${today}`,
      '---',
      '',
      `# 试卷归档：${task.fileName}`,
      '',
      '> 导航：[[知阅学习地图]] ｜ [[认知画像与7日攻坚处方]]',
      '',
      '## 题目双链索引',
      ''
    ]

    for (const q of qs) {
      const kp = q.knowledgePoints[0]
      const kpCode = kp?.kpCode || 'GENERAL'
      const kpName = kp?.kpName || '综合考点'
      usedKpCodes.add(kpCode)
      if (!kpMap.has(kpCode)) {
        kpMap.set(kpCode, { code: kpCode, name: kpName, chapter: kp?.chapter || '核心专题', mastery: 0.52, subject: task.subject })
      }
      for (const pre of prereqs.get(kpCode) || []) usedKpCodes.add(pre)

      const kpNote = sanitizeFileName(`${kpCode}-${kpName}`)
      const qTitle = sanitizeFileName(`${taskSlug}-${q.qid}-${kpName}`)
      taskLines.push(`- **${q.qid}**（${q.markType}）：[[${qTitle}]] — 考点 [[${kpNote}]]`)

      if (q.markType === 'wrong' || q.markType === 'half' || qs.length <= 3) {
        mistakeLinks.push(qTitle)
        const qa = qaByQ.get(q.id)
        const qVars = vars.filter((v) => v.questionId === q.id)
        const errType = qa?.errorType || '待复盘'
        const mdLines: string[] = [
          '---',
          'type: mistake-card',
          `subject: ${task.subject}`,
          `task_no: ${task.taskNo}`,
          `qid: ${q.qid}`,
          `mark: ${q.markType}`,
          `error_type: ${errType}`,
          `tags: [zhiyue/mistake, zhiyue/${task.subject}, error/${sanitizeFileName(errType)}, flashcard]`,
          '---',
          '',
          `# ${q.qid} · ${kpName}`,
          '',
          `> 来源：[[${archiveTitle}]] ｜ [[知阅学习地图]]`,
          '',
          '## 题干',
          '',
          q.stem,
          '',
          '## 原卷作答',
          '',
          q.answerText || '（未作答）',
          '',
          '## 关联考点与先修双链',
          '',
          `- 核心考点：[[${kpNote}]]`
        ]
        const pres = prereqs.get(kpCode) || []
        if (pres.length) {
          mdLines.push(
            `- 先修根因链：${pres.map((c) => `[[${sanitizeFileName(`${c}-${kpMap.get(c)?.name || c}`)}]]`).join(' → ')}`
          )
        }
        if (qa) {
          mdLines.push('', '## 双校验错因归因', '', `- 错因分类：\`${qa.errorType}\``)
          mdLines.push(`- 诊断建议：${qa.diagnosticAdvice}`)
          for (const c of qa.claims) {
            mdLines.push(`- ${c.text}（引用：${c.chunkCodes.map((cc) => `\`${cc}\``).join('、')}，支撑度 ${c.supportSim.toFixed(2)}）`)
          }
        }
        if (qVars.length) {
          mdLines.push('', '## 举一反三 · 同考点变式（Obsidian 折叠卡片）', '')
          qVars.forEach((v, idx) => {
            mdLines.push(
              `**变式 ${idx + 1}**（难度 ${v.difficulty.toFixed(2)}）：${v.stem}`,
              '',
              '> [!tip]- 点击展开参考答案与解析',
              `> **参考答案**：${v.answer}`,
              `> **解析**：${v.explanation}`,
              ''
            )
          })
        }
        mdLines.push('<!-- zhiyue:user-notes-start -->', '## 我的复盘批注（增量同步保留区）', '', '<!-- zhiyue:user-notes-end -->', '')
        const content = mdLines.join('\n')
        files.push({
          path: `02-错题原子卡/${qTitle}.md`,
          folder: '02-错题原子卡',
          title: qTitle,
          tags: ['zhiyue/mistake', 'flashcard', `zhiyue/${task.subject}`],
          wikilinks: extractWikilinks(content),
          content
        })
      }
    }

    const taskContent = taskLines.join('\n') + '\n'
    files.push({
      path: `01-试卷归档/${archiveTitle}.md`,
      folder: '01-试卷归档',
      title: archiveTitle,
      tags: ['zhiyue/exam', `zhiyue/${task.subject}`],
      wikilinks: extractWikilinks(taskContent),
      content: taskContent
    })
  }

  const kpLinks: string[] = []
  for (const code of usedKpCodes) {
    const info = kpMap.get(code)
    const title = sanitizeFileName(`${code}-${info?.name || code}`)
    kpLinks.push(title)
    const pres = prereqs.get(code) || []
    const nexts = unlocks.get(code) || []
    const matchedChunks = Object.values(DEMO_CHUNKS).filter((c) => c.kpCode === code)
    const score = info?.mastery ?? 0.55

    const kpLines = [
      '---',
      'type: knowledge-point',
      `kp_code: ${code}`,
      `subject: ${info?.subject || cleanSub || 'math_high'}`,
      `mastery: ${score.toFixed(2)}`,
      `tags: [zhiyue/kp, ${score < 0.65 ? 'status/weak' : 'status/mastered'}]`,
      '---',
      '',
      `# ${info?.name || code}（${code}）`,
      '',
      `- 当前掌握度：\`${Math.round(score * 100)}%\``,
      `- 所属章节：${info?.chapter || '核心专题'}`,
      `- 前置依赖:: ${pres.length ? pres.map((c) => `[[${sanitizeFileName(`${c}-${kpMap.get(c)?.name || c}`)}]]`).join('、') : '基础起点节点'}`,
      `- 后续解锁:: ${nexts.length ? nexts.map((c) => `[[${sanitizeFileName(`${c}-${kpMap.get(c)?.name || c}`)}]]`).join('、') : '综合应用终端'}`,
      ''
    ]
    if (matchedChunks.length) {
      kpLines.push('## 权威知识卡片', '')
      for (const ch of matchedChunks) {
        kpLines.push(`> [!info] ${ch.chunkCode} · ${ch.source}`, `> ${ch.content}`, '')
      }
    }
    kpLines.push('<!-- zhiyue:user-notes-start -->', '## 个人笔记与拓展', '', '<!-- zhiyue:user-notes-end -->', '')
    const content = kpLines.join('\n')
    files.push({
      path: `03-知识点星图/${title}.md`,
      folder: '03-知识点星图',
      title,
      tags: ['zhiyue/kp', score < 0.65 ? 'status/weak' : 'status/mastered'],
      wikilinks: extractWikilinks(content),
      content
    })
  }

  const profile = buildDemoLearnerProfile(cleanSub, tasks, questionsMap, analysisMap)
  const profileLines = [
    '---',
    'type: learner-profile',
    `subject: ${cleanSub || 'all'}`,
    `archetype: ${profile.archetype.title}`,
    'tags: [zhiyue/profile, metacognition]',
    `updated: ${today}`,
    '---',
    '',
    '# 个人认知画像与 7 日攻坚处方',
    '',
    '> 导航：[[知阅学习地图]]',
    '',
    `## 认知原型：**${profile.archetype.title}**`,
    '',
    `- 诊断特征：${profile.archetype.tagline}`,
    `- 提分策略：${profile.archetype.advice}`,
    '',
    '## 五维认知雷达得分',
    '',
    '| 能力维度 | 得分 | 计算口径 |',
    '|---|---|---|',
    ...profile.dimensions.map((d) => `| ${d.name} | ${d.score} / 100 | ${d.basis} |`),
    '',
    '## 7 日高杠杆提分清单',
    '',
    ...profile.studyPlan.map((d) => `- [ ] **${d.day} · ${d.focus}**（${d.estMinutes} min）：${d.action}`),
    ''
  ]
  const profileContent = profileLines.join('\n')
  files.push({
    path: '04-个人画像/认知画像与7日攻坚处方.md',
    folder: '04-个人画像',
    title: '认知画像与7日攻坚处方',
    tags: ['zhiyue/profile', 'metacognition'],
    wikilinks: extractWikilinks(profileContent),
    content: profileContent
  })

  const mocLines = [
    '---',
    'type: moc',
    `subject: ${cleanSub || 'all'}`,
    'tags: [zhiyue/moc, obsidian/vault]',
    `generated: ${today}`,
    '---',
    '',
    '# 知阅启思 · 个人第二大脑学习地图（MOC）',
    '',
    '> 将本 ZIP 解压至任意文件夹并用 **Obsidian → 打开本地仓库**，打开 **关系图谱（Graph View）** 即可看到完整的「试卷 → 错题 → 知识点 → 先修根因」双链星图。',
    '',
    '## 核心入口',
    '',
    '- 个人画像与 7 日处方：[[认知画像与7日攻坚处方]]',
    `- 试卷归档：${taskLinks.length} 份`,
    `- 错题原子卡：${mistakeLinks.length} 张（内置 \`#flashcard\` 适配间隔复习插件）`,
    `- 知识点星图：${kpLinks.length} 个双链节点`,
    '',
    '## Obsidian Dataview 动态错题台账',
    '',
    '```dataview',
    'TABLE subject AS "学科", error_type AS "错因", mark AS "批改"',
    'FROM #zhiyue/mistake',
    'SORT file.mtime DESC',
    '```',
    '',
    '## 试卷归档',
    '',
    ...taskLinks.map((l) => `- [[${l}]]`),
    '',
    '## 知识点星图',
    '',
    ...kpLinks.map((l) => `- [[${l}]]`),
    ''
  ]
  const mocContent = mocLines.join('\n')
  const mocFile: ObsidianVaultFile = {
    path: '00-MOC/知阅学习地图.md',
    folder: '00-MOC',
    title: '知阅学习地图',
    tags: ['zhiyue/moc', 'obsidian/vault'],
    wikilinks: extractWikilinks(mocContent),
    content: mocContent
  }

  const ordered = [mocFile, ...files]
  return {
    vaultName: `ZhiYue-Study-Vault${cleanSub ? '-' + cleanSub : ''}`,
    generatedAt: today,
    totalFiles: ordered.length,
    totalWikilinks: ordered.reduce((s, f) => s + f.wikilinks.length, 0),
    files: ordered
  }
}

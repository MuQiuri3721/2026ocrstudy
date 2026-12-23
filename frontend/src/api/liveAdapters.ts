import type {
  AnalysisClaim,
  KnowledgeChunkDetail,
  MarkType,
  MasteryOverview,
  MasteryTrendPoint,
  ParseTaskItem,
  PrerequisiteEdge,
  PrerequisiteGraph,
  PrerequisiteNode,
  QuestionAnalysisItem,
  QuestionBbox,
  QuestionItem,
  ReviewItem,
  TaskAnalysisBundle,
  TaskStatus,
  VariantQuestionItem
} from '@/types/domain'
import { DEFAULT_SUBJECT_PACKS } from '@/stores/subject'

const SUBJECT_NAME_MAP: Record<string, string> = Object.fromEntries(
  DEFAULT_SUBJECT_PACKS.map((p) => [p.code, p.name])
)

export function resolveSubjectDisplayName(code: unknown): string {
  const s = typeof code === 'string' && code.trim() ? code.trim() : 'math_high'
  return SUBJECT_NAME_MAP[s] || s
}

type AnyRec = Record<string, unknown>

function parseJsonSafe<T>(val: unknown, fallback: T): T {
  if (val == null) return fallback
  if (typeof val !== 'string') return val as T
  try {
    return JSON.parse(val) as T
  } catch {
    return fallback
  }
}

function normalizeBbox(raw: unknown, pageSize?: { w?: number; h?: number }): QuestionBbox {
  const parsed = parseJsonSafe<unknown>(raw, null)
  if (Array.isArray(parsed) && parsed.length >= 4) {
    const nums = parsed.slice(0, 4).map(Number)
    if (nums.some((n) => !Number.isFinite(n))) {
      return { x: 0.12, y: 0.15, w: 0.38, h: 0.14 }
    }
    const maxVal = Math.max(...nums)
    // 像素坐标要按页图真实宽高分别换算：A4 卷 1000×1400 若统一除 1000，题框会整体下移 40%
    const px = maxVal > 1.5
    const sx = px ? (pageSize?.w && pageSize.w > 0 ? pageSize.w : 1000) : 1
    const sy = px ? (pageSize?.h && pageSize.h > 0 ? pageSize.h : 1000) : 1
    const x1 = nums[0] / sx
    const y1 = nums[1] / sy
    const x2 = nums[2] / sx
    const y2 = nums[3] / sy
    return {
      x: Number(Math.max(0, Math.min(0.95, x1)).toFixed(4)),
      y: Number(Math.max(0, Math.min(0.95, y1)).toFixed(4)),
      w: Number(Math.max(0.05, Math.min(1 - x1, x2 > x1 ? x2 - x1 : x2)).toFixed(4)),
      h: Number(Math.max(0.04, Math.min(1 - y1, y2 > y1 ? y2 - y1 : y2)).toFixed(4))
    }
  }
  if (parsed && typeof parsed === 'object') {
    const o = parsed as AnyRec
    return {
      x: Number(o.x ?? 0.12),
      y: Number(o.y ?? 0.15),
      w: Number(o.w ?? 0.38),
      h: Number(o.h ?? 0.12)
    }
  }
  return { x: 0.12, y: 0.16, w: 0.38, h: 0.12 }
}

function resolvePageImageUrl(raw: unknown): string {
  const s = typeof raw === 'string' ? raw.trim() : ''
  if (!s) return ''
  if (s.startsWith('http://') || s.startsWith('https://') || s.startsWith('data:') || s.startsWith('/api/')) {
    return s
  }
  // 服务器上传件（含 demo/ 种子卷）：先留空，等带鉴权的 blob 到位再显示。
  // 这里如果回落成内置演示卷，真实题框就会画在另一张卷子上，看起来就是"框错了"。
  return ''
}

const KNOWN_KP_NAMES: Record<string, string> = {
  'HS-M-FUNC-001': '函数的概念与表示',
  'HS-M-FUNC-002': '函数的单调性',
  'HS-M-FUNC-003': '二次函数的图象与性质',
  'HS-M-DER-001': '导数的概念',
  'HS-M-DER-002': '导数的运算',
  'HS-M-DER-003': '导数与函数单调性',
  'HS-M-TRI-001': '三角函数的定义与图象',
  'HS-M-TRI-002': '三角恒等变换',
  'HS-M-TRI-003': '解三角形',
  'HS-M-SEQ-001': '数列的概念',
  'HS-M-SEQ-002': '等差数列',
  'HS-M-SEQ-003': '等比数列',
  'HS-M-SOL-001': '空间几何体与三视图',
  'HS-M-SOL-002': '线面平行与垂直',
  'HS-M-SOL-003': '空间向量与立体几何',
  'HS-M-ANA-001': '直线的方程',
  'HS-M-ANA-002': '圆的方程',
  'HS-M-ANA-003': '圆锥曲线',
  'HS-M-PRO-001': '计数原理',
  'HS-M-PRO-002': '概率的基本性质',
  'HS-M-PRO-003': '统计与抽样',
  'HS-M-VEC-001': '平面向量的概念',
  'HS-M-VEC-002': '向量的线性运算',
  'HS-M-VEC-003': '向量的数量积与应用',
  'HS-M-INE-001': '不等式的性质',
  'HS-M-INE-002': '一元二次不等式',
  'HS-M-INE-003': '基本不等式',
  'PHY-H-MECH-001': '牛顿第二定律',
  'PHY-H-MECH-002': '圆周运动',
  'PHY-H-ELEC-001': '电磁感应',
  'CS408-OS-011': '虚拟内存',
  'CS408-CO-014': '页表',
  'CS408-DS-012': '堆',
  'CS408-NET-012': 'TCP 可靠传输'
}

function isFetchableServerImagePath(raw: unknown): string | undefined {
  const s = typeof raw === 'string' ? raw.trim() : ''
  if (!s) return undefined
  if (s.startsWith('http://') || s.startsWith('https://') || s.startsWith('data:')) {
    return undefined
  }
  return s
}

export function adaptLiveTask(raw: AnyRec, fallbackName?: string): ParseTaskItem {
  const pagesRaw = Array.isArray(raw.pages) ? (raw.pages as AnyRec[]) : []
  const pages = pagesRaw.map((p, idx) => ({
        id: Number(p.id ?? idx + 1),
        pageNo: Number(p.pageNo ?? idx + 1),
        rawImageUrl: resolvePageImageUrl(p.rawImageUrl || p.rawImagePath),
        processedImageUrl: resolvePageImageUrl(p.processedImageUrl || p.processedImagePath),
        serverRawPath: isFetchableServerImagePath(p.rawImagePath),
        serverProcessedPath: isFetchableServerImagePath(p.processedImagePath),
        layoutType: (p.layoutType === 'single_column' ? 'single_column' : 'double_column') as 'single_column' | 'double_column',
        width: Number(p.width ?? p.processedWidth ?? 960),
        height: Number(p.height ?? p.processedHeight ?? 1280),
        avgConfidence: Number(p.avgConfidence ?? 0.92)
      }))

  return {
    id: Number(raw.id ?? 0),
    taskNo: String(raw.taskNo || `TSK-${raw.id ?? 'LIVE'}`),
    traceId: String(raw.traceId || 'tr-live'),
    fileId: Number(raw.fileId ?? 0),
    fileName: String(raw.fileName || raw.originalName || fallbackName || raw.taskNo || '课程试卷文档'),
    subject: String(raw.subject || 'math_high'),
    subjectName: String(raw.subjectName || resolveSubjectDisplayName(raw.subject)),
    pageRange: String(raw.pageRange || '1-10'),
    status: (String(raw.status || 'CREATED') as TaskStatus),
    stage: String(raw.stage || raw.status || 'CREATED'),
    progress: Number(raw.progress ?? 0),
    retryCount: Number(raw.retryCount ?? 0),
    errorMsg: raw.errorMsg ? String(raw.errorMsg) : null,
    createdAt: raw.createdAt ? String(raw.createdAt).replace('T', ' ').slice(0, 19) : '',
    finishedAt: raw.finishedAt ? String(raw.finishedAt).replace('T', ' ').slice(0, 19) : null,
    questionCount: raw.questionCount != null ? Number(raw.questionCount) : undefined,
    wrongCount: raw.wrongCount != null ? Number(raw.wrongCount) : undefined,
    avgMastery: raw.avgMastery != null ? Number(raw.avgMastery) : undefined,
    pages
  }
}

export function adaptLiveQuestion(raw: AnyRec, taskId: number, idx: number): QuestionItem {
  const kpCodes = Array.isArray(raw.kpCodes) ? (raw.kpCodes as string[]) : []
  const markRaw = String(raw.markType || 'none')
  const markType: MarkType = ['correct', 'wrong', 'half', 'none'].includes(markRaw) ? (markRaw as MarkType) : 'none'
  const stem = String(raw.stem || '')
  const ans = String(raw.answerText || '')
  const rawQid = String(raw.qid || idx + 1).replace(/^[Qq]\s*/, '')
  return {
    id: Number(raw.id ?? idx + 1),
    taskId: Number(raw.taskId ?? taskId),
    pageId: Number(raw.pageId ?? 1),
    pageNo: Number(raw.pageNo ?? 1),
    qid: rawQid || String(idx + 1),
    bbox: normalizeBbox(raw.bbox ?? raw.bboxCoord, {
      w: raw.pageWidth != null ? Number(raw.pageWidth) : undefined,
      h: raw.pageHeight != null ? Number(raw.pageHeight) : undefined
    }),
    stem,
    originalStem: String(raw.originalStem || stem),
    options: parseJsonSafe<string[] | undefined>(raw.options, undefined),
    answerText: ans,
    originalAnswer: String(raw.originalAnswer || ans),
    markType,
    score: raw.score != null ? Number(raw.score) : null,
    fullScore: Number(raw.fullScore ?? 5),
    difficulty: Number(raw.difficulty ?? 1.0),
    ocrConfidence: Number(raw.ocrConfidence ?? 0.9),
    needsReview: Boolean(raw.needsReview),
    isReviewed: Boolean(raw.isReviewed),
    reviewedAt: raw.reviewedAt ? String(raw.reviewedAt) : null,
    vlmCandidateStem: raw.vlmCandidateStem != null ? String(raw.vlmCandidateStem) : null,
    vlmCandidateAnswer: raw.vlmCandidateAnswer != null ? String(raw.vlmCandidateAnswer) : null,
    reviewReason: raw.reviewReason != null ? String(raw.reviewReason) : null,
    vlmEditRatio: raw.vlmEditRatio != null ? Number(raw.vlmEditRatio) : null,
    source: (String(raw.source || 'ocr_paper_api') as QuestionItem['source']),
    knowledgePoints: kpCodes.map((code) => ({
      kpCode: code,
      kpName: KNOWN_KP_NAMES[code] || code,
      confidence: 0.92
    }))
  }
}

export function adaptLiveAnalysis(raw: AnyRec, taskId: number): TaskAnalysisBundle {
  const weakRaw = parseJsonSafe<AnyRec[]>(raw.weakPoints, [])
  const itemsRaw = Array.isArray(raw.items) ? (raw.items as AnyRec[]) : []

  const questionAnalyses: QuestionAnalysisItem[] = itemsRaw.map((item, idx) => {
    const claimsArr = parseJsonSafe<AnyRec[]>(item.claimsJson, [])
    const citesArr = parseJsonSafe<AnyRec[]>(item.citationsJson, [])
    const citeMap = new Map<string, string[]>()
    for (const c of citesArr) {
      const cid = String(c.claim_id ?? c.claimId ?? '')
      const codes = Array.isArray(c.chunk_codes ?? c.chunkCodes)
        ? ((c.chunk_codes ?? c.chunkCodes) as string[])
        : []
      if (cid) citeMap.set(cid, codes)
    }

    const minSim = Number(item.minSupportSim ?? 0.85)
    const claims: AnalysisClaim[] = claimsArr.map((c, i) => {
      const cid = String(c.claim_id ?? c.claimId ?? `c${i + 1}`)
      return {
        claimId: cid,
        text: String(c.text || ''),
        chunkCodes: citeMap.get(cid) || [],
        supportSim: Number(c.supportSim ?? minSim)
      }
    })

    const rootRaw = parseJsonSafe<AnyRec[]>(item.rootCauseChain, [])
    const hasExplicitOrder = rootRaw.some((n) => n.isTarget === true || Number(n.depth) === 0)
    const normalizedRoot = hasExplicitOrder
      ? [...rootRaw].sort((a, b) => Number(a.depth ?? 0) - Number(b.depth ?? 0))
      : [...rootRaw].sort((a, b) => Number(a.depth ?? 1) - Number(b.depth ?? 1))
    const maxRootDepth = Math.max(...normalizedRoot.map((n) => Number(n.depth ?? 1)), 1)
    const rootCauseChain: PrerequisiteNode[] = normalizedRoot.map((n, i) => {
      const code = String(n.code || `KP-${i + 1}`)
      const depth = Number(n.depth ?? i)
      return {
        code,
        name: String(n.name || KNOWN_KP_NAMES[code] || code || '先修知识点'),
        chapter: String(n.chapter || n.module || '对应学科章节'),
        depth,
        mastery: Number(n.mastery ?? 0.5),
        examWeight: Number(n.examWeight ?? 1.0),
        isTarget: n.isTarget != null ? Boolean(n.isTarget) : (hasExplicitOrder ? depth === 0 : i === 0),
        isRootCause:
          n.isRootCause != null
            ? Boolean(n.isRootCause)
            : normalizedRoot.length > 1 && depth === maxRootDepth && i === normalizedRoot.length - 1
      }
    })

    const rootCauseEdges: PrerequisiteEdge[] = []
    for (let i = 0; i < rootCauseChain.length - 1; i++) {
      rootCauseEdges.push({
        from: rootCauseChain[i + 1].code,
        to: rootCauseChain[i].code,
        edgeType: 'hard'
      })
    }

    return {
      questionId: Number(item.questionId ?? idx + 1),
      qid: String(item.qid || item.questionId || idx + 1),
      errorType: (String(item.errorType || '待确认') as QuestionAnalysisItem['errorType']),
      claims,
      rootCauseChain,
      rootCauseEdges,
      minSupportSim: minSim,
      isRefused: Boolean(item.isRefused),
      diagnosticAdvice: claims[0]?.text || '请结合双校验归因结论与知识卡片复盘本题关键步骤。'
    }
  })

  const taskStatus = String(raw.status || '')
  const defaultSummary =
    taskStatus === 'FAILED'
      ? ''
      : taskStatus === 'PARTIAL'
        ? '部分题目已完成解析，请检查识别结果或重试。'
        : ['CREATED', 'QUEUED', 'PARSING', 'RETRIEVING', 'GENERATING'].includes(taskStatus)
          ? '正在解析试卷并生成双校验归因…'
          : '已完成整卷结构化解析与双校验归因分析。'

  return {
    taskId,
    summary: String(raw.summary || defaultSummary),
    weakPoints: weakRaw.map((w) => ({
      kpCode: String(w.kpCode ?? w.code ?? 'KP'),
      kpName: String(w.kpName ?? w.name ?? w.kpCode ?? '核心知识点'),
      chapter: String(w.chapter || '对应学科章节'),
      mastery: Number(w.mastery ?? 0.5),
      examWeight: Number(w.examWeight ?? 1.0),
      priorityScore: Number(w.priorityScore ?? w.priority ?? 0.5),
      wrongCount: Number(w.wrongCount ?? 1),
      rootCauseName: w.rootCauseName ? String(w.rootCauseName) : undefined
    })),
    vlmTriggerRate: Number(raw.vlmTriggerRate ?? 0),
    citationViolationRate: Number(raw.citationViolationRate ?? 0),
    refusalRate: Number(raw.refusalRate ?? 0),
    model: String(raw.model || '未记录'),
    promptVer: String(raw.promptVer || 'v1'),
    questionAnalyses
  }
}

export function adaptLiveVariant(raw: AnyRec, idx: number): VariantQuestionItem {
  return {
    id: Number(raw.id ?? idx + 1),
    questionId: Number(raw.questionId ?? 0),
    qid: String(raw.qid || raw.questionId || idx + 1),
    kpCode: String(raw.kpCode || 'KP'),
    kpName: String(raw.kpName || raw.kpCode || '同考点变式'),
    difficulty: Number(raw.difficulty ?? 1.0),
    stem: String(raw.stem || ''),
    options: parseJsonSafe<string[] | undefined>(raw.options, undefined),
    answer: String(raw.answer || ''),
    explanation: String(raw.explanation || '')
  }
}

export function adaptLiveChunk(raw: AnyRec): KnowledgeChunkDetail {
  const kpCode = String(raw.kpCode || '')
  return {
    chunkCode: String(raw.chunkCode || ''),
    kpCode,
    kpName: String(raw.kpName || KNOWN_KP_NAMES[kpCode] || kpCode || '知识卡片'),
    chapter: String(raw.chapter || '对应学科章节'),
    chunkType: (String(raw.chunkType || 'definition') as KnowledgeChunkDetail['chunkType']),
    content: String(raw.content || ''),
    source: String(raw.source || '对应学科课程大纲'),
    curriculumRef: String(raw.curriculumRef || '核心知识点大纲要求')
  }
}

export function adaptLiveGraph(raw: AnyRec, targetCode: string): PrerequisiteGraph {
  const nodesRaw = Array.isArray(raw.nodes) ? (raw.nodes as AnyRec[]) : []
  const edgesRaw = Array.isArray(raw.edges) ? (raw.edges as AnyRec[]) : []

  const edges: PrerequisiteEdge[] = edgesRaw.map((e) => ({
    from: String(e.from ?? e.source ?? ''),
    to: String(e.to ?? e.target ?? ''),
    edgeType: e.edgeType === 'soft' ? 'soft' : 'hard'
  }))

  // 反向 BFS 计算各节点距离 targetCode 的深度
  const depthMap = new Map<string, number>([[targetCode, 0]])
  const q = [targetCode]
  while (q.length) {
    const cur = q.shift()!
    const d = depthMap.get(cur) || 0
    for (const e of edges) {
      if (e.to === cur && !depthMap.has(e.from)) {
        depthMap.set(e.from, d + 1)
        q.push(e.from)
      }
    }
  }

  const maxDepth = Math.max(...Array.from(depthMap.values()), 0)
  const nodes: PrerequisiteNode[] = nodesRaw.map((n) => {
    const code = String(n.code || '')
    const depth = depthMap.get(code) ?? 1
    return {
      code,
      name: String(n.name || code),
      chapter: String(n.chapter || n.module || '对应学科章节'),
      depth,
      mastery: n.mastery != null ? Number(n.mastery) : 0.5,
      untested: n.mastery == null,
      examWeight: Number(n.examWeight ?? 1.0),
      isTarget: code === targetCode,
      isRootCause: depth === maxDepth && maxDepth > 0
    }
  })

  return { targetCode, nodes, edges }
}

export function adaptLiveMasteryOverview(raw: AnyRec): MasteryOverview {
  const weakTop = Array.isArray(raw.weakTop) ? (raw.weakTop as AnyRec[]) : []
  const dist = Array.isArray(raw.distribution) ? (raw.distribution as AnyRec[]) : []
  const errs = Array.isArray(raw.errorTypes) ? (raw.errorTypes as AnyRec[]) : []

  const avgMastery =
    raw.overallMastery != null
      ? Number(raw.overallMastery)
      : weakTop.length
        ? weakTop.reduce((s, w) => s + Number(w.mastery ?? 0.6), 0) / weakTop.length
        : 0

  // 优先按真实 chapter 聚合展示（若无 chapter 字段则退化为知识点短名）
  const chapterBucket = new Map<string, { sum: number; cnt: number }>()
  for (const w of weakTop) {
    const label = String(w.chapter || w.name || w.kpCode || '知识点').slice(0, 8)
    const cur = chapterBucket.get(label) || { sum: 0, cnt: 0 }
    cur.sum += Number(w.mastery ?? 0.5)
    cur.cnt += 1
    chapterBucket.set(label, cur)
  }

  const backendChapters = Array.isArray(raw.chapterDistribution)
    ? (raw.chapterDistribution as AnyRec[])
    : []

  return {
    overallMastery: Number(avgMastery.toFixed(3)),
    analyzedTasks:
      raw.analyzedTasks != null
        ? Number(raw.analyzedTasks)
        : dist.reduce((s, d) => s + Number(d.count ?? 0), 0),
    totalQuestions:
      raw.totalQuestions != null
        ? Number(raw.totalQuestions)
        : Math.max(weakTop.length, errs.reduce((s, e) => s + Number(e.cnt ?? e.count ?? 0), 0)),
    // 后端未返回时按 0 处理：空账号必须显示空，不能兜底成 85% 冒充已有学情
    reviewedRate: raw.reviewedRate != null ? Number(raw.reviewedRate) : 0,
    // 后端未返回时按 0 处理，不再拿薄弱点数量冒充待复习数（会与复习页条数矛盾）
    dueReviewCount: raw.dueReviewCount != null ? Number(raw.dueReviewCount) : 0,
    chapterDistribution: backendChapters.length
      ? backendChapters.slice(0, 7).map((c) => ({
          chapter: String(c.chapter || '专题').slice(0, 8),
          mastery: Number(Number(c.avgMastery ?? c.mastery ?? 0).toFixed(3)),
          questionCount: Number(c.count ?? c.questionCount ?? 1)
        }))
      : Array.from(chapterBucket.entries())
          .slice(0, 7)
          .map(([chapter, b]) => ({
            chapter,
            mastery: Number((b.sum / Math.max(1, b.cnt)).toFixed(3)),
            questionCount: b.cnt
          })),
    errorTypeDistribution: errs.map((e) => ({
      type: String(e.error_type ?? e.type ?? e.errorType ?? '待确认'),
      count: Number(e.cnt ?? e.count ?? 0)
    })),
    weakTopList: weakTop.map((w) => {
      const m = Number(w.mastery ?? 0.5)
      const explicitWeight = w.examWeight != null ? Number(w.examWeight) : null
      const inferredWeight = w.priority
        ? Number(Math.min(1.5, Math.max(0.8, Number(w.priority) / Math.max(0.1, 1 - m))).toFixed(2))
        : 1.0
      return {
        kpCode: String(w.kpCode || ''),
        kpName: String(w.name || w.kpName || KNOWN_KP_NAMES[String(w.kpCode || '')] || w.kpCode || ''),
        chapter: String(w.chapter || '对应学科章节'),
        mastery: m,
        examWeight: explicitWeight ?? inferredWeight,
        evidenceStatus: (w.evidenceStatus === 'insufficient' ? 'insufficient' : 'sufficient') as 'sufficient' | 'insufficient'
      }
    })
  }
}

export function adaptLiveTrend(raw: AnyRec[]): MasteryTrendPoint[] {
  const byDate = new Map<string, { scores: number[]; series: Record<string, number> }>()
  for (const item of raw) {
    const date = String(item.createdAt || '').slice(5, 10) || '近期'
    const entry = byDate.get(date) || { scores: [], series: {} }
    const val = Number(item.masteryAfter ?? item.examScore ?? 0.6)
    entry.scores.push(val)
    const name = String(item.kpName || item.kpCode || '专题').slice(0, 8)
    entry.series[name] = val
    byDate.set(date, entry)
  }
  return Array.from(byDate.entries()).map(([date, info], idx) => ({
    date,
    taskNo: `SNAP-${idx + 1}`,
    label: `第${idx + 1}次记录`,
    overall: Number((info.scores.reduce((a, b) => a + b, 0) / Math.max(1, info.scores.length)).toFixed(3)),
    series: info.series
  }))
}

function extractReadableExplanation(raw: AnyRec): string {
  const candidate = raw.explanation ?? raw.solution ?? raw.correctSolution ?? raw.diagnosticAdvice
  if (typeof candidate === 'string' && candidate.trim()) {
    const trimmed = candidate.trim()
    if (trimmed.startsWith('[')) {
      const parsed = parseJsonSafe<AnyRec[]>(trimmed, [])
      const texts = parsed
        .map((c) => String(c.text ?? c.claim ?? '').trim())
        .filter(Boolean)
      if (texts.length) {
        return texts.length === 1 ? texts[0] : texts.map((t, i) => `${i + 1}. ${t}`).join('\n')
      }
    }
    return trimmed
  }
  return '完成回忆后请如实评定 1–4 档提取难度，系统将自动推算下一次复习时间。'
}

export function adaptLiveReviewItem(raw: AnyRec): ReviewItem {
  const rawQid = String(raw.qid ?? raw.questionId ?? '').replace(/^[Qq]\s*/, '')
  const kpCode = String(raw.kpCode || 'KP')
  const rawCites = parseJsonSafe<unknown>(raw.citations ?? raw.chunkCodes, [])
  const citations: string[] = Array.isArray(rawCites)
    ? rawCites.map((c) => String(c)).filter(Boolean)
    : []
  return {
    id: Number(raw.id ?? 0),
    questionId: Number(raw.questionId ?? 0),
    taskId: Number(raw.taskId ?? 1),
    taskTitle: String(raw.taskTitle || raw.fileName || '历史错题复盘'),
    subject: raw.subject ? String(raw.subject) : undefined,
    subjectName: raw.subject ? resolveSubjectDisplayName(raw.subject) : undefined,
    qid: rawQid ? `Q${rawQid}` : `Q${raw.questionId ?? ''}`,
    kpCode,
    kpName: String(raw.kpName || KNOWN_KP_NAMES[kpCode] || 'FSRS 间隔复习题'),
    stem: String(raw.stem || ''),
    studentAnswer: String(
      raw.studentAnswer || raw.answerText || '请先独立回忆解题关键步骤，再核对原题与归因笔记。'
    ),
    correctSolution: extractReadableExplanation(raw),
    errorType: String(raw.errorType || '错题巩固'),
    state: (String(raw.state || 'NEW') as ReviewItem['state']),
    stability: Number(raw.stability ?? 1.0),
    difficulty: Number(raw.difficulty ?? 5.0),
    dueAt: raw.dueAt ? String(raw.dueAt).replace('T', ' ').slice(0, 19) : '',
    reps: Number(raw.reps ?? 0),
    lapses: Number(raw.lapses ?? 0),
    citations
  }
}

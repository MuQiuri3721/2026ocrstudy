export interface SubjectPack {
  code: string
  name: string
  stage: '小学' | '初中' | '高中' | '大学 / 考研' | string
  category: string
  kpCount: number
  chunkCount: number
  edgeCount: number
  hasMathFormula: boolean
  description: string
  sourceLicense: string
  enabled?: boolean
}

export interface ApiResponse<T> {
  code: number
  message: string
  data: T
  traceId?: string
}

export interface AuthResponse {
  token: string
  userId: number
  username: string
  nickname: string
}

export interface UserProfile {
  userId: number
  username: string
  email: string
  nickname: string
}

export interface CaptchaResponse {
  captchaId: string
  /** data URI：data:image/png;base64,... */
  image: string
}

export type TaskStatus =
  | 'CREATED'
  | 'QUEUED'
  | 'PARSING'
  | 'RETRIEVING'
  | 'GENERATING'
  | 'SUCCEEDED'
  | 'FAILED'
  | 'PARTIAL'

export type MarkType = 'correct' | 'wrong' | 'half' | 'none'

export interface DocPageItem {
  id: number
  pageNo: number
  rawImageUrl: string
  processedImageUrl: string
  layoutType: 'single_column' | 'double_column'
  width: number
  height: number
  avgConfidence: number
  /** 仅用于实时后端受控鉴权拉取真实上传卷图片，demo 种子路径留空以走内置高精矢量卷面 */
  serverRawPath?: string
  serverProcessedPath?: string
  piiMasks?: Array<{ x: number; y: number; w: number; h: number; label: string }>
}

export interface ParseTaskItem {
  id: number
  taskNo: string
  traceId: string
  fileId: number
  fileName: string
  subject: string
  subjectName?: string
  pageRange: string
  status: TaskStatus
  stage: string
  progress: number
  retryCount: number
  errorMsg?: string | null
  createdAt: string
  finishedAt?: string | null
  questionCount?: number
  wrongCount?: number
  avgMastery?: number
  pages?: DocPageItem[]
}

export interface QuestionBbox {
  /** Normalized 0..1 coordinates on page image */
  x: number
  y: number
  w: number
  h: number
}

export interface QuestionKpRef {
  kpCode: string
  kpName: string
  chapter?: string
  confidence: number
}

export interface QuestionItem {
  id: number
  taskId: number
  pageId: number
  pageNo: number
  qid: string
  bbox: QuestionBbox
  stem: string
  originalStem: string
  options?: string[]
  answerText: string
  originalAnswer: string
  markType: MarkType
  score: number | null
  fullScore: number
  difficulty: number
  ocrConfidence: number
  needsReview: boolean
  isReviewed: boolean
  reviewedAt?: string | null
  vlmCandidateStem?: string | null
  vlmCandidateAnswer?: string | null
  reviewReason?: string | null
  vlmEditRatio?: number | null
  source: 'ocr_paper_api' | 'ocr_general' | 'vlm_fallback' | 'umi_ocr' | 'manual'
  knowledgePoints: QuestionKpRef[]
}

export interface AnalysisClaim {
  claimId: string
  text: string
  chunkCodes: string[]
  supportSim: number
}

export interface PrerequisiteNode {
  code: string
  name: string
  chapter: string
  depth: number
  mastery: number
  examWeight: number
  isRootCause?: boolean
  isTarget?: boolean
  untested?: boolean
}

export interface PrerequisiteEdge {
  from: string
  to: string
  edgeType: 'hard' | 'soft'
}

export interface PrerequisiteGraph {
  targetCode: string
  nodes: PrerequisiteNode[]
  edges: PrerequisiteEdge[]
}

export interface QuestionAnalysisItem {
  questionId: number
  qid: string
  errorType: '计算失误' | '概念混淆' | '方法缺失' | '审题偏差' | '待确认' | '无错'
  claims: AnalysisClaim[]
  rootCauseChain: PrerequisiteNode[]
  rootCauseEdges: PrerequisiteEdge[]
  minSupportSim: number
  isRefused: boolean
  diagnosticAdvice: string
}

export interface VariantQuestionItem {
  id: number
  questionId: number
  qid: string
  kpCode: string
  kpName: string
  difficulty: number
  stem: string
  options?: string[]
  answer: string
  explanation: string
}

export interface TaskAnalysisBundle {
  taskId: number
  summary: string
  weakPoints: Array<{
    kpCode: string
    kpName: string
    chapter: string
    mastery: number
    examWeight: number
    priorityScore: number
    wrongCount: number
    rootCauseName?: string
  }>
  vlmTriggerRate: number
  citationViolationRate: number
  refusalRate: number
  model: string
  promptVer: string
  questionAnalyses: QuestionAnalysisItem[]
}

export interface KnowledgeChunkDetail {
  chunkCode: string
  kpCode: string
  kpName: string
  chapter: string
  chunkType: 'definition' | 'method' | 'pitfall' | 'example'
  content: string
  source: string
  curriculumRef: string
}

export interface MasteryOverview {
  overallMastery: number
  analyzedTasks: number
  totalQuestions: number
  reviewedRate: number
  dueReviewCount: number
  chapterDistribution: Array<{
    chapter: string
    mastery: number
    questionCount: number
  }>
  errorTypeDistribution: Array<{
    type: string
    count: number
  }>
  weakTopList: Array<{
    kpCode: string
    kpName: string
    chapter: string
    mastery: number
    examWeight: number
    evidenceStatus: 'sufficient' | 'insufficient'
    rootCauseName?: string
  }>
}

export interface MasteryTrendPoint {
  date: string
  taskNo: string
  label: string
  overall: number
  series: Record<string, number>
}

export interface ReviewItem {
  id: number
  questionId: number
  taskId: number
  taskTitle: string
  subject?: string
  subjectName?: string
  qid: string
  kpCode: string
  kpName: string
  stem: string
  studentAnswer: string
  correctSolution: string
  errorType: string
  state: 'NEW' | 'LEARNING' | 'REVIEW' | 'RELEARNING'
  stability: number
  difficulty: number
  dueAt: string
  reps: number
  lapses: number
  citations: string[]
}

/** 个人认知画像与 7 日提分攻坚处方（Wave 6） */
export interface ProfileDimension {
  name: string
  score: number
  basis: string
}

export interface ProfileArchetype {
  code: string
  title: string
  tagline: string
  advice: string
  readinessIndex: number
}

export interface ErrorDnaItem {
  type: string
  count: number
  ratio: number
}

export interface LeverageTarget {
  kpCode: string
  kpName: string
  chapter: string
  subject: string
  mastery: number
  downstreamCount: number
  leverageScore: number
  prereqCodes: string[]
}

export interface StudyPlanDay {
  day: string
  focus: string
  targetKp: string
  action: string
  estMinutes: number
}

export interface ProfileInsightItem {
  title: string
  detail: string
  evidence: string
}

export interface ProfileInsightBundle {
  insights: ProfileInsightItem[]
  motto: string
  reviewRhythm: string
  model?: string
}

export interface SubjectAbilityRow {
  subject: string
  subjectName: string
  taskCount: number
  questionCount: number
  wrongCount: number
  avgMastery: number
  dueReviewCount: number
  topWeakKp: string | null
}

export interface LearnerProfileOverview {
  archetype: ProfileArchetype
  dimensions: ProfileDimension[]
  errorDna: ErrorDnaItem[]
  leverageTargets: LeverageTarget[]
  studyPlan: StudyPlanDay[]
  stats: {
    subject: string
    totalTasks: number
    totalQuestions: number
    wrongOrHalfCount: number
    reviewedCount: number
    avgMastery: number
    dueReviewCount: number
    avgFsrsStability: number
  }
  insight?: ProfileInsightBundle
  planCheckins?: Record<string, boolean>
  completedDays?: number
  streakDays?: number
  subjectMatrix?: SubjectAbilityRow[]
  aiInsights?: string[]
  aiMotto?: string
}

/** Obsidian 双链知识库 Vault 预览、星图与双向同步结构 */
export interface ObsidianVaultFile {
  path: string
  folder: string
  title: string
  tags: string[]
  wikilinks: string[]
  content: string
}

export interface ObsidianVaultPreview {
  vaultName: string
  generatedAt: string
  totalFiles: number
  totalWikilinks: number
  files: ObsidianVaultFile[]
}

export interface ObsidianGraphNode {
  id: string
  label: string
  type: 'moc' | 'exam' | 'mistake' | 'kp' | 'knowledge' | 'profile' | 'note' | 'file'
  folder: string
  path: string
  mastery?: number | null
}

export interface ObsidianGraphEdge {
  source: string
  target: string
  relation: 'contains' | 'prerequisite' | 'tests' | 'links' | 'wikilink'
}

export interface ObsidianGraphResponse {
  nodes: ObsidianGraphNode[]
  edges: ObsidianGraphEdge[]
  stats: {
    nodeCount: number
    edgeCount: number
  }
}

export interface ObsidianLocalSyncResponse {
  vaultPath: string
  created: number
  updated: number
  preservedUserNotes: number
  unchanged: number
  totalFiles: number
}

export interface UserStudyNoteItem {
  id: number
  noteKey: string
  kpCode?: string | null
  questionId?: number | null
  title: string
  content: string
  source: string
  updatedAt: string
}

/** 学科 AI 对话 */
export type ChatMode = 'socratic' | 'direct'

/** 提示词分层结果：T0 事实查询 / T1 概念理解 / T2 方法应用 / T3 综合推导 / T4 开放探究 */
export interface TierInfo {
  code: string
  label: string
  depth?: number
  steps?: number
}

export interface ChatTurn {
  role: 'user' | 'assistant'
  content: string
  mode?: ChatMode
  citations?: string[]
  model?: string
  grounded?: boolean
  tier?: TierInfo
  /** 知识库检索环节的工程故障描述；非空表示本条回复没有知识卡片依据 */
  retrievalError?: string
  /** 是否召回了候选知识卡片；用于区分「没写引用编号」与「确实未命中知识卡」 */
  retrieved?: boolean
  createdAt?: number
}

export interface ChatReply {
  reply: string
  mode: ChatMode
  citations: string[]
  model?: string
  grounded?: boolean
  tier?: TierInfo
  /** 知识库检索环节的工程故障描述；非空表示本条回复没有知识卡片依据 */
  retrievalError?: string
  /** 是否召回了候选知识卡片；用于区分「没写引用编号」与「确实未命中知识卡」 */
  retrieved?: boolean
  threadId?: number
}

/** 服务端持久化的学科对话会话与消息 */
export interface ServerChatThread {
  id: number
  title: string
  mode: ChatMode
  messageCount: number
  updatedAt: string
}

export interface ServerChatMessage {
  id: number
  role: 'user' | 'assistant'
  content: string
  mode?: ChatMode
  model?: string
  citations?: string[]
  grounded?: boolean
  createdAt: string
}

/** 苏格拉底式多轮持久化启发消息 */
export interface SocraticHintResponse {
  id?: number
  role?: 'user' | 'assistant'
  step: 1 | 2 | 3
  stepTitle: string
  guide: string
  question: string
  focusPoint: string
  citations: string[]
  spoilerFree: boolean
  model: string
  createdAt?: string
  userThought?: string
}

/** 变式题 AI 真批改 + 掌握度回流响应 */
export interface VariantPracticeResponse {
  variantId: number
  kpCode: string
  result: 'correct' | 'wrong' | 'partial'
  score?: number
  verdict?: 'correct' | 'partial' | 'wrong'
  isCorrect?: boolean
  errorStep?: string
  feedback?: string
  improvementTip?: string
  autoEnqueuedReview?: boolean
  masteryBefore: number | null
  masteryAfter: number
  message: string
}

/** 个性化自适应微测验特训卷 */
export interface AdaptiveQuizItem {
  itemType: 'variant' | 'question'
  variantId?: number | null
  questionId: number
  kpCode: string
  kpName: string
  difficulty: number
  stem: string
  referenceAnswer: string | null
  referenceAnswerAvailable?: boolean
  studentAnswer?: string | null
  explanation: string
  leverageScore: number
  leverageReason: string
}

export interface AdaptiveQuizResponse {
  quizId: string
  subject: string
  focusKps: string[]
  estimatedMinutes: number
  totalCount: number
  items: AdaptiveQuizItem[]
}

/** Wave 7：纸质错题复习卷（含二维码回链）与 Anki .apkg 导出 */
export interface PracticeSheetItem {
  index: number
  itemType: 'question' | 'variant'
  questionId: number
  variantId?: number | null
  kpCode: string
  kpName: string
  errorType: string
  difficulty: number
  stem: string
  answerSpaceLines: number
  referenceAnswer: string
  explanation: string
  qrUrl: string
}

export interface PracticeSheetSection {
  sectionTitle: string
  kpCode: string
  kpName: string
  items: PracticeSheetItem[]
}

export interface PracticeSheetPreview {
  sheetId: string
  title: string
  subject: string
  subjectName: string
  generatedAt: string
  qrTargetUrl: string
  totalQuestions: number
  estimatedMinutes: number
  sections: PracticeSheetSection[]
}

/** Wave 7：多份试卷横向成长对比 + AI 考前冲刺教练 */
export interface ExamComparisonRow {
  taskId: number
  taskNo: string
  title: string
  subject: string
  subjectName: string
  createdAt: string
  questionCount: number
  wrongCount: number
  gradedCount?: number
  ungradedCount?: number
  accuracyRate: number
  avgMastery: number
  masteryDeltaFromPrev: number
  errorTypeCounts: Record<string, number>
  weakKps: Array<{ kpCode: string; kpName: string; mastery: number }>
}

export interface ConqueredKpItem {
  kpCode: string
  kpName: string
  firstMastery: number
  latestMastery: number
  gain: number
}

export interface RecurringWeakKpItem {
  kpCode: string
  kpName: string
  appearances: number
  latestMastery: number
}

export interface GrowthCoachReport {
  headline: string
  conqueredHighlights: string[]
  persistentRisks: string[]
  examDayChecklist: string[]
  predictedGainRange: string
  model?: string
}

export interface ExamComparisonResponse {
  subject: string
  examCount: number
  exams: ExamComparisonRow[]
  conqueredKps: ConqueredKpItem[]
  recurringWeakKps: RecurringWeakKpItem[]
  summary: {
    accuracyDelta: number
    avgMasteryDelta: number
    conqueredCount: number
    recurringWeakCount: number
    growthVelocity: string | number
    bestExamTitle: string
    focusRecommendation: string
  }
  coachReport?: GrowthCoachReport
  coachPending?: boolean
}

/** Wave 7：90 天学习贡献热力图 */
export interface StudyHeatmapCell {
  date: string
  count: number
  level: 0 | 1 | 2 | 3 | 4
  breakdown: {
    tasks: number
    reviews: number
    snapshots: number
    checkins: number
    socratic: number
  }
}

export interface StudyHeatmapResponse {
  days: number
  totalEvents: number
  activeDays: number
  currentStreak: number
  longestStreak: number
  cells: StudyHeatmapCell[]
}

/** P1-5：可校准预测——每个知识点给「概率 + 区间 + 把握度」 */
export interface KpPredictionItem {
  kpCode: string
  name: string
  mastery: number
  confidence: number
  lower: number
  upper: number
  evidence: number
  chapter?: string | null
  examWeight: number
  level: string
}

export interface KpPrediction {
  items: KpPredictionItem[]
  calibration: {
    samples: number
    ece: number
    bins: { range: string; count: number; predicted: number; actual: number; gap: number }[]
    note: string
  }
  model: string
}

/** P2-6：What-if 复盘沙盘 */
export interface WhatIfStep {
  kpCode: string
  name: string
  mastery: number
  gap: number
  contribution: number
  chapter?: string | null
}

export interface WhatIfResult {
  kpCode: string
  name: string
  current: number
  projected: number
  gain: number
  targetLevel: number
  transfer: number
  steps: WhatIfStep[]
  assumption: string
}

export interface NoteOcrStats {
  segments?: number
  retries?: number
  fallbacks?: number
  degraded?: number
  elapsedMs?: number
  chars?: number
  model?: string
  error?: string
}

export interface NoteOcrResult {
  fileId: number
  fileName: string
  markdown: string
  stats: NoteOcrStats
  warnings: string[]
}

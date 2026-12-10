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
  question: string
  imageBase64?: string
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

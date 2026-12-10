import axios from 'axios'
import type {
  ApiResponse,
  AuthResponse,
  CaptchaResponse,
  KnowledgeChunkDetail,
  MasteryOverview,
  MasteryTrendPoint,
  MarkType,
  ParseTaskItem,
  PrerequisiteGraph,
  QuestionItem,
  ReviewItem,
  SubjectPack,
  TaskAnalysisBundle,
  TaskStatus,
  UserProfile,
  VariantQuestionItem
} from '@/types/domain'
import { SUBJECT_DEMO_OVERVIEWS } from '@/data/multiSubjectDemo'
import { DEFAULT_SUBJECT_PACKS } from '@/stores/subject'
import {
  DEMO_ANALYSIS,
  DEMO_CHUNKS,
  DEMO_MASTERY_OVERVIEW,
  DEMO_MASTERY_TREND,
  DEMO_PREREQ_GRAPHS,
  DEMO_QUESTIONS,
  DEMO_REVIEWS,
  DEMO_TASKS,
  DEMO_VARIANTS
} from '@/data/demoData'
import { DEMO_PAPER_PROCESSED_SVG, DEMO_PAPER_RAW_SVG } from '@/data/demoPaperSvg'
import { buildTaskMarkdown } from '@/utils/markdownExport'
import { useAuthStore } from '@/stores/auth'
import {
  adaptLiveAnalysis,
  adaptLiveChunk,
  adaptLiveGraph,
  adaptLiveMasteryOverview,
  adaptLiveQuestion,
  adaptLiveReviewItem,
  adaptLiveTask,
  adaptLiveTrend,
  adaptLiveVariant
} from './liveAdapters'

export const http = axios.create({
  baseURL: '/api',
  timeout: 15000
})

http.interceptors.request.use((config) => {
  const token = localStorage.getItem('zhiyue_token')
  if (token && token !== 'demo-jwt-zhiyue-2026') {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// 演示模式可变内存态，保证上传、校对、重跑、FSRS 复习、删除全部真实闭环
const demoTasks = structuredClone(DEMO_TASKS)
const demoQuestions: Record<number, QuestionItem[]> = structuredClone(DEMO_QUESTIONS)
const demoAnalysis: Record<number, TaskAnalysisBundle> = structuredClone(DEMO_ANALYSIS)
const demoVariants: Record<number, VariantQuestionItem[]> = structuredClone(DEMO_VARIANTS)
const demoReviews: ReviewItem[] = structuredClone(DEMO_REVIEWS)

const PIPELINE_STEPS: Array<{ status: TaskStatus; stage: string; progress: number }> = [
  { status: 'CREATED', stage: '任务初始化', progress: 8 },
  { status: 'QUEUED', stage: '已投递 queue:vision', progress: 18 },
  { status: 'PARSING', stage: 'OpenCV 透视矫正 / 页眉 PII 脱敏 / OCR', progress: 46 },
  { status: 'RETRIEVING', stage: 'FAISS IndexFlatIP 知识卡片召回', progress: 72 },
  { status: 'GENERATING', stage: 'DeepSeek 归因生成与引用双校验', progress: 91 },
  { status: 'SUCCEEDED', stage: 'COMPLETED', progress: 100 }
]

const demoSimTimers = new Map<number, number>()

function isDemo(): boolean {
  const store = useAuthStore()
  return store.demoMode
}

function unwrap<T>(resp: { data: ApiResponse<T> }): T {
  const body = resp.data
  if (body && typeof body.code === 'number') {
    if (body.code !== 0) {
      throw new Error(body.message || '请求失败')
    }
    return body.data
  }
  return body as unknown as T
}

export const api = {
  // ---------------- 多学科配置注册表 ----------------
  async listSubjects(stage?: string): Promise<SubjectPack[]> {
    if (isDemo()) {
      const list = stage ? DEFAULT_SUBJECT_PACKS.filter((p) => p.stage === stage) : DEFAULT_SUBJECT_PACKS
      return structuredClone(list)
    }
    try {
      const raw = unwrap(
        await http.get<ApiResponse<SubjectPack[]>>('/subjects', {
          params: stage ? { stage } : undefined
        })
      )
      return Array.isArray(raw) && raw.length ? raw : structuredClone(DEFAULT_SUBJECT_PACKS)
    } catch {
      return structuredClone(DEFAULT_SUBJECT_PACKS)
    }
  },

  // ---------------- F1 认证鉴权 ----------------
  async getCaptcha(): Promise<CaptchaResponse> {
    if (isDemo()) {
      return { captchaId: 'demo-cap-001', question: '7 + 5 = ?' }
    }
    return unwrap(await http.post<ApiResponse<CaptchaResponse>>('/auth/captcha'))
  },

  async sendEmailCode(email: string): Promise<void> {
    if (isDemo()) return
    unwrap(await http.post<ApiResponse<void>>('/auth/code/email', { email }))
  },

  async register(payload: {
    username: string
    password: string
    email: string
    captchaId: string
    captchaCode: string
    emailCode: string
  }): Promise<AuthResponse> {
    if (isDemo()) {
      return { token: 'demo-jwt-zhiyue-2026', userId: 1001, username: payload.username, nickname: payload.username }
    }
    return unwrap(await http.post<ApiResponse<AuthResponse>>('/auth/register', payload))
  },

  async login(username: string, password: string): Promise<AuthResponse> {
    if (isDemo()) {
      return { token: 'demo-jwt-zhiyue-2026', userId: 1001, username, nickname: '陈明远 · 高三(7)班' }
    }
    return unwrap(await http.post<ApiResponse<AuthResponse>>('/auth/login', { username, password }))
  },

  async me(): Promise<UserProfile> {
    if (isDemo()) {
      return {
        userId: 1001,
        username: 'demo_student',
        email: 'chenmingyuan@njtech.edu.cn',
        nickname: '陈明远 · 高三(7)班'
      }
    }
    return unwrap(await http.get<ApiResponse<UserProfile>>('/auth/me'))
  },

  // ---------------- F2 文件上传 & F3 任务 ----------------
  async uploadFile(file: File): Promise<{ fileId: number; pageCount: number; fileName: string }> {
    if (isDemo()) {
      return {
        fileId: Date.now() % 100000,
        pageCount: file.name.toLowerCase().endsWith('.pdf') ? 4 : 1,
        fileName: file.name
      }
    }
    const fd = new FormData()
    fd.append('file', file)
    const raw = unwrap(
      await http.post<ApiResponse<{ fileId: number; pageCount: number; originalName?: string; fileName?: string }>>(
        '/files',
        fd,
        { headers: { 'Content-Type': 'multipart/form-data' } }
      )
    )
    return {
      fileId: raw.fileId,
      pageCount: raw.pageCount ?? 1,
      fileName: raw.originalName || raw.fileName || file.name
    }
  },

  async createTask(payload: {
    fileId: number
    fileName?: string
    subject?: string
    pageRange: string
  }): Promise<ParseTaskItem> {
    if (isDemo()) {
      const nextId = Math.max(...demoTasks.map((t) => t.id), 100) + 1
      const nowStr = new Date().toISOString().slice(0, 19).replace('T', ' ')
      const subCode = payload.subject || 'math_high'
      const subPack = DEFAULT_SUBJECT_PACKS.find((p) => p.code === subCode)
      const tplTaskId = subCode === 'physics_high' ? 104 : subCode === 'cs_408' ? 105 : 101
      const tplQs = DEMO_QUESTIONS[tplTaskId] || DEMO_QUESTIONS[101]
      const wrongCnt = tplQs.filter((q) => q.markType === 'wrong' || q.markType === 'half').length
      const newTask: ParseTaskItem = {
        id: nextId,
        taskNo: `TSK-${nowStr.slice(0, 10).replace(/-/g, '')}-0${nextId}`,
        traceId: `tr-${Date.now().toString(16)}`,
        fileId: payload.fileId,
        fileName: payload.fileName || `${subPack?.name || '多学科'}模拟诊断测试卷.png`,
        subject: subCode,
        subjectName: subPack?.name || subCode,
        pageRange: payload.pageRange || '1-2',
        status: 'CREATED',
        stage: '任务初始化',
        progress: 8,
        retryCount: 0,
        createdAt: nowStr,
        questionCount: tplQs.length,
        wrongCount: wrongCnt,
        avgMastery: 0.61,
        pages: [
          {
            id: nextId * 10 + 1,
            pageNo: 1,
            rawImageUrl: DEMO_PAPER_RAW_SVG,
            processedImageUrl: DEMO_PAPER_PROCESSED_SVG,
            layoutType: 'double_column',
            width: 960,
            height: 1280,
            avgConfidence: 0.918
          }
        ]
      }
      demoTasks.unshift(newTask)
      demoQuestions[nextId] = structuredClone(tplQs).map((q) => ({ ...q, taskId: nextId }))
      demoAnalysis[nextId] = { ...structuredClone(DEMO_ANALYSIS[tplTaskId] || DEMO_ANALYSIS[101]), taskId: nextId }
      demoVariants[nextId] = structuredClone(DEMO_VARIANTS[tplTaskId] || DEMO_VARIANTS[101]).map((v) => ({ ...v }))

      // 模拟真实 8 态异步推进（每 1.3s 推进一步，前端 2s 轮询自然可见）
      let stepIdx = 0
      const timer = window.setInterval(() => {
        stepIdx += 1
        const step = PIPELINE_STEPS[stepIdx]
        if (!step) {
          window.clearInterval(timer)
          demoSimTimers.delete(nextId)
          return
        }
        newTask.status = step.status
        newTask.stage = step.stage
        newTask.progress = step.progress
        if (step.status === 'SUCCEEDED') {
          newTask.finishedAt = new Date().toISOString().slice(0, 19).replace('T', ' ')
          window.clearInterval(timer)
          demoSimTimers.delete(nextId)
        }
      }, 1300)
      demoSimTimers.set(nextId, timer)
      return structuredClone(newTask)
    }
    const normalizedRange = /^\d{1,2}$/.test(payload.pageRange.trim())
      ? `${payload.pageRange.trim()}-${payload.pageRange.trim()}`
      : payload.pageRange.trim()
    const raw = unwrap(
      await http.post<ApiResponse<Record<string, unknown>>>('/tasks', {
        fileId: payload.fileId,
        subject: payload.subject || 'math_high',
        pageRange: normalizedRange || '1-10'
      })
    )
    return adaptLiveTask(raw, payload.fileName)
  },

  async listTasks(status?: string, subject?: string): Promise<ParseTaskItem[]> {
    const cleanSubject = subject && subject !== 'all' ? subject : undefined
    if (isDemo()) {
      let list = status && status !== 'ALL' ? demoTasks.filter((t) => t.status === status) : demoTasks
      if (cleanSubject) {
        list = list.filter((t) => t.subject === cleanSubject)
      }
      return structuredClone(list)
    }
    const params: Record<string, string> = {}
    if (status && status !== 'ALL') params.status = status
    if (cleanSubject) params.subject = cleanSubject
    const data = unwrap(
      await http.get<ApiResponse<Record<string, unknown>[] | { records: Record<string, unknown>[] }>>('/tasks', {
        params: Object.keys(params).length ? params : undefined
      })
    )
    const list = Array.isArray(data) ? data : data.records || []
    return list.map((item) => adaptLiveTask(item))
  },

  async getTask(taskId: number): Promise<ParseTaskItem> {
    if (isDemo()) {
      const found = demoTasks.find((t) => t.id === taskId) || demoTasks[0]
      return structuredClone(found)
    }
    const raw = unwrap(await http.get<ApiResponse<Record<string, unknown>>>(`/tasks/${taskId}`))
    return adaptLiveTask(raw)
  },

  async fetchPageImageBlobUrl(taskId: number, pageNo: number, type: 'raw' | 'processed'): Promise<string | null> {
    if (isDemo()) return null
    try {
      const resp = await http.get<Blob>(`/tasks/${taskId}/pages/${pageNo}/image`, {
        params: { type },
        responseType: 'blob'
      })
      if (resp.data && resp.data.size > 0) {
        return URL.createObjectURL(resp.data)
      }
      return null
    } catch {
      return null
    }
  },

  async retryTask(taskId: number): Promise<ParseTaskItem> {
    if (isDemo()) {
      const found = demoTasks.find((t) => t.id === taskId)
      if (!found) throw new Error('任务不存在')
      found.retryCount += 1
      found.status = 'GENERATING'
      found.stage = '跳过 OCR · 仅重试归因生成'
      found.progress = 84
      found.errorMsg = null
      window.setTimeout(() => {
        found.status = 'SUCCEEDED'
        found.stage = 'COMPLETED'
        found.progress = 100
        found.finishedAt = new Date().toISOString().slice(0, 19).replace('T', ' ')
      }, 1800)
      return structuredClone(found)
    }
    return unwrap(await http.post<ApiResponse<ParseTaskItem>>(`/tasks/${taskId}/retry`))
  },

  async reanalyzeTask(taskId: number): Promise<ParseTaskItem> {
    if (isDemo()) {
      const found = demoTasks.find((t) => t.id === taskId)
      if (!found) throw new Error('任务不存在')
      found.status = 'GENERATING'
      found.stage = '已按人工校对文本直投 queue:agent（零 OCR 费用）'
      found.progress = 86
      window.setTimeout(() => {
        found.status = 'SUCCEEDED'
        found.stage = 'COMPLETED'
        found.progress = 100
      }, 1600)
      return structuredClone(found)
    }
    return unwrap(await http.post<ApiResponse<ParseTaskItem>>(`/tasks/${taskId}/reanalyze`))
  },

  async deleteTask(taskId: number): Promise<void> {
    if (isDemo()) {
      const idx = demoTasks.findIndex((t) => t.id === taskId)
      if (idx >= 0) demoTasks.splice(idx, 1)
      return
    }
    unwrap(await http.delete<ApiResponse<void>>(`/tasks/${taskId}`))
  },

  // ---------------- F5/F8/F10/F11 题目、校对、归因与变式题 ----------------
  async getTaskQuestions(taskId: number): Promise<QuestionItem[]> {
    if (isDemo()) {
      return structuredClone(demoQuestions[taskId] || demoQuestions[101])
    }
    const list = unwrap(await http.get<ApiResponse<Record<string, unknown>[]>>(`/tasks/${taskId}/questions`))
    return (list || []).map((item, idx) => adaptLiveQuestion(item, taskId, idx))
  },

  async patchQuestion(
    questionId: number,
    payload: { stem?: string; answerText?: string; markType?: MarkType; score?: number | null }
  ): Promise<QuestionItem> {
    if (isDemo()) {
      for (const list of Object.values(demoQuestions)) {
        const q = list.find((item) => item.id === questionId)
        if (q) {
          if (payload.stem !== undefined) q.stem = payload.stem
          if (payload.answerText !== undefined) q.answerText = payload.answerText
          if (payload.markType !== undefined) q.markType = payload.markType
          if (payload.score !== undefined) q.score = payload.score
          q.needsReview = false
          q.isReviewed = true
          q.reviewedAt = new Date().toISOString().slice(0, 19).replace('T', ' ')
          return structuredClone(q)
        }
      }
      throw new Error('题目不存在')
    }
    const raw = unwrap(await http.patch<ApiResponse<Record<string, unknown>>>(`/questions/${questionId}`, payload))
    return adaptLiveQuestion(raw, 0, 0)
  },

  async getTaskAnalysis(taskId: number): Promise<TaskAnalysisBundle> {
    if (isDemo()) {
      return structuredClone(demoAnalysis[taskId] || demoAnalysis[101])
    }
    const raw = unwrap(await http.get<ApiResponse<Record<string, unknown>>>(`/tasks/${taskId}/analysis`))
    return adaptLiveAnalysis(raw || {}, taskId)
  },

  async getTaskVariants(taskId: number): Promise<VariantQuestionItem[]> {
    if (isDemo()) {
      return structuredClone(demoVariants[taskId] || demoVariants[101])
    }
    const list = unwrap(await http.get<ApiResponse<Record<string, unknown>[]>>(`/tasks/${taskId}/variants`))
    return (list || []).map((v, idx) => adaptLiveVariant(v, idx))
  },

  async getChunkDetail(chunkCode: string): Promise<KnowledgeChunkDetail> {
    if (isDemo()) {
      return (
        DEMO_CHUNKS[chunkCode] || {
          chunkCode,
          kpCode: 'KP-GENERAL',
          kpName: '高中数学核心知识卡片',
          chapter: '综合专题',
          chunkType: 'definition',
          content: '该知识卡片已通过向量检索与 ID 闭合校验。',
          source: '普通高中数学课程标准（2017年版2020年修订）',
          curriculumRef: '课标核心素养要求'
        }
      )
    }
    const raw = unwrap(await http.get<ApiResponse<Record<string, unknown>>>(`/chunks/${chunkCode}`))
    return adaptLiveChunk(raw || {})
  },

  async exportTaskMarkdown(taskId: number): Promise<string> {
    if (isDemo()) {
      const task = await this.getTask(taskId)
      const qs = await this.getTaskQuestions(taskId)
      const analysis = await this.getTaskAnalysis(taskId)
      const variants = await this.getTaskVariants(taskId)
      return buildTaskMarkdown(task, qs, analysis, variants, DEMO_CHUNKS)
    }
    const resp = await http.get<string>(`/tasks/${taskId}/export/markdown`, { responseType: 'text' })
    return resp.data
  },

  async getKpPrerequisites(kpCode: string): Promise<PrerequisiteGraph> {
    if (isDemo()) {
      return structuredClone(DEMO_PREREQ_GRAPHS[kpCode] || DEMO_PREREQ_GRAPHS['KP-DRV-07'])
    }
    const raw = unwrap(await http.get<ApiResponse<Record<string, unknown>>>(`/kp/${kpCode}/prerequisites`))
    return adaptLiveGraph(raw || {}, kpCode)
  },

  async enqueueReviewFromQuestion(
    q: QuestionItem,
    taskTitle: string,
    errorType: string,
    diagnosticAdvice: string,
    citations: string[]
  ): Promise<{ added: boolean; totalDue: number }> {
    if (!isDemo()) {
      const res = unwrap(
        await http.post<ApiResponse<{ added?: boolean; totalDue?: number }>>('/review/enqueue', {
          questionId: q.id
        })
      )
      return {
        added: Boolean(res?.added ?? true),
        totalDue: Number(res?.totalDue ?? 1)
      }
    }
    const exists = demoReviews.some((r) => r.questionId === q.id)
    if (!exists) {
      const nextId = Math.max(...demoReviews.map((r) => r.id), 400) + 1
      demoReviews.unshift({
        id: nextId,
        questionId: q.id,
        taskId: q.taskId,
        taskTitle,
        qid: `第 ${q.qid} 题`,
        kpCode: q.knowledgePoints[0]?.kpCode || 'KP-GENERAL',
        kpName: q.knowledgePoints[0]?.kpName || '重点复习题目',
        stem: q.stem,
        studentAnswer: `原卷作答：${q.answerText}`,
        correctSolution: diagnosticAdvice || '请结合双校验归因与课标知识卡片复盘本题关键步骤。',
        errorType: errorType || '待确认',
        state: 'NEW',
        stability: 1.0,
        difficulty: 6.0,
        dueAt: new Date().toISOString().slice(0, 19).replace('T', ' '),
        reps: 0,
        lapses: 0,
        citations
      })
    }
    return { added: !exists, totalDue: demoReviews.length }
  },

  // ---------------- F12 学情看板 & F14 FSRS 复习 ----------------
  async getMasteryOverview(subject?: string): Promise<MasteryOverview> {
    const cleanSubject = subject && subject !== 'all' ? subject : undefined
    if (isDemo()) {
      if (cleanSubject && SUBJECT_DEMO_OVERVIEWS[cleanSubject]) {
        const subOv = structuredClone(SUBJECT_DEMO_OVERVIEWS[cleanSubject])
        subOv.dueReviewCount = demoReviews.filter((r) => r.subject === cleanSubject).length
        return subOv
      }
      const ov = structuredClone(DEMO_MASTERY_OVERVIEW)
      ov.analyzedTasks = demoTasks.length
      ov.dueReviewCount = cleanSubject
        ? demoReviews.filter((r) => r.subject === cleanSubject).length
        : demoReviews.length
      return ov
    }
    const raw = unwrap(
      await http.get<ApiResponse<Record<string, unknown>>>('/mastery/overview', {
        params: cleanSubject ? { subject: cleanSubject } : undefined
      })
    )
    return adaptLiveMasteryOverview(raw || {})
  },

  async getMasteryTrend(subject?: string): Promise<MasteryTrendPoint[]> {
    const cleanSubject = subject && subject !== 'all' ? subject : undefined
    if (isDemo()) {
      return structuredClone(DEMO_MASTERY_TREND)
    }
    const raw = unwrap(
      await http.get<ApiResponse<Record<string, unknown>[]>>('/mastery/trend', {
        params: cleanSubject ? { subject: cleanSubject } : undefined
      })
    )
    return adaptLiveTrend(raw || [])
  },

  async getTodayReviews(subject?: string): Promise<ReviewItem[]> {
    const cleanSubject = subject && subject !== 'all' ? subject : undefined
    if (isDemo()) {
      const list = cleanSubject ? demoReviews.filter((r) => r.subject === cleanSubject) : demoReviews
      return structuredClone(list)
    }
    const raw = unwrap(
      await http.get<ApiResponse<Record<string, unknown>[]>>('/review/today', {
        params: cleanSubject ? { subject: cleanSubject } : undefined
      })
    )
    return (raw || []).map(adaptLiveReviewItem)
  },

  async rateReview(
    reviewId: number,
    rating: 1 | 2 | 3 | 4
  ): Promise<{ nextIntervalDays: number; nextDueAt: string; newStability: number; newDifficulty: number }> {
    if (isDemo()) {
      const idx = demoReviews.findIndex((r) => r.id === reviewId)
      const item = demoReviews[idx]
      const baseS = item ? Math.max(item.stability, 0.8) : 1.0
      const baseD = item ? item.difficulty : 5.5
      // 遵循 FSRS 直观单调间隔逻辑
      const factor = rating === 1 ? 0.35 : rating === 2 ? 1.25 : rating === 3 ? 2.4 : 3.6
      const newStability = Number(Math.max(0.4, baseS * factor).toFixed(2))
      const deltaD = rating === 1 ? 0.8 : rating === 2 ? 0.3 : rating === 3 ? -0.15 : -0.5
      const newDifficulty = Number(Math.min(10, Math.max(1, baseD + deltaD)).toFixed(2))
      const nextIntervalDays = rating === 1 ? 0 : Math.max(1, Math.round(newStability))
      const dueDate = new Date(Date.now() + (nextIntervalDays === 0 ? 10 * 60 * 1000 : nextIntervalDays * 86400000))
      const nextDueAt = dueDate.toISOString().slice(0, 16).replace('T', ' ')
      if (idx >= 0) {
        if (rating === 1) {
          item.lapses += 1
          item.state = 'RELEARNING'
          item.stability = newStability
          item.difficulty = newDifficulty
          // 忘记的题移至队尾再练
          demoReviews.splice(idx, 1)
          demoReviews.push(item)
        } else {
          demoReviews.splice(idx, 1)
        }
      }
      return { nextIntervalDays, nextDueAt, newStability, newDifficulty }
    }
    const updated = unwrap(await http.post<ApiResponse<Record<string, unknown>>>(`/review/${reviewId}/rate`, { rating }))
    const newStability = Number(updated?.stability ?? 1)
    const newDifficulty = Number(updated?.difficulty ?? 5)
    const nextDueAt = updated?.dueAt ? String(updated.dueAt).replace('T', ' ').slice(0, 16) : ''
    return {
      nextIntervalDays: Math.max(1, Math.round(newStability)),
      nextDueAt,
      newStability,
      newDifficulty
    }
  }
}

import axios from 'axios'
import { toast } from 'vue-sonner'
import type {
  AdaptiveQuizResponse,
  ApiResponse,
  AuthResponse,
  CaptchaResponse,
  ChatMode,
  ChatReply,
  ExamComparisonResponse,
  KnowledgeChunkDetail,
  KpPrediction,
  LearnerProfileOverview,
  MasteryOverview,
  MasteryTrendPoint,
  MarkType,
  NoteOcrResult,
  ObsidianGraphResponse,
  ObsidianLocalSyncResponse,
  ObsidianVaultPreview,
  ParseTaskItem,
  PracticeSheetPreview,
  PrerequisiteGraph,
  QuestionItem,
  ReviewItem,
  ServerChatMessage,
  ServerChatThread,
  SocraticHintResponse,
  StudyHeatmapResponse,
  SubjectPack,
  TaskAnalysisBundle,
  TaskStatus,
  UserProfile,
  WhatIfResult,
  UserStudyNoteItem,
  VariantPracticeResponse,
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
import { getDemoPaperSvgs } from '@/data/demoPaperSvg'
import { buildTaskMarkdown } from '@/utils/markdownExport'
import {
  buildDemoAdaptiveQuiz,
  buildDemoLearnerProfile,
  buildDemoObsidianGraph,
  buildDemoObsidianPreview,
  buildZipBlob,
  extractObsidianUserNotes
} from '@/utils/obsidianVault'
import {
  buildDemoExamComparison,
  buildDemoPracticeSheet,
  buildDemoStudyHeatmap
} from '@/utils/wave7Demo'
import { useAuthStore } from '@/stores/auth'
import { API_BASE_URL } from '@/utils/apiBase'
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
  baseURL: API_BASE_URL,
  timeout: 15000
})

// The Java AI client waits up to 65s; leave room for dispatch and persistence.
export const AI_REQUEST_TIMEOUT_MS = 90000
export const NOTE_OCR_TIMEOUT_MS = 150000

http.interceptors.request.use((config) => {
  const token = localStorage.getItem('zhiyue_token')
  if (token && token !== 'demo-jwt-zhiyue-2026') {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// 令牌失效（例如后端重建库后旧 JWT 指向不存在的用户）时统一处理：
// 清掉本地会话并回到登录页，避免每个并发请求各弹一条 401 提示。
let redirectingToLogin = false
http.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = Number(error?.response?.status ?? 0)
    const url = String(error?.config?.url ?? '')
    const isAuthEntry =
      url.includes('/auth/login') ||
      url.includes('/auth/register') ||
      url.includes('/auth/captcha') ||
      url.includes('/auth/code/')
    // 把后端统一响应体里的中文提示搬到 error.message，
    // 否则调用方只会弹 axios 的「Request failed with status code 401」。
    const serverMessage = error?.response?.data?.message
    if (typeof serverMessage === 'string' && serverMessage.trim()) {
      error.message = serverMessage.trim()
    }
    if (status === 401 && !isAuthEntry && !redirectingToLogin) {
      redirectingToLogin = true
      localStorage.removeItem('zhiyue_token')
      localStorage.removeItem('zhiyue_profile')
      localStorage.setItem('zhiyue_demo_mode_v2', 'false')
      localStorage.removeItem('zhiyue_demo_mode')
      sessionStorage.setItem('zhiyue_auth_expired', '1')
      window.setTimeout(() => {
        if (window.location.pathname !== '/login') {
          window.location.replace('/login')
        } else {
          redirectingToLogin = false
        }
      }, 120)
    }
    return Promise.reject(error)
  }
)

// 演示模式可变内存态，保证上传、校对、重跑、FSRS 复习、删除全部真实闭环
const demoTasks = structuredClone(DEMO_TASKS)
const demoQuestions: Record<number, QuestionItem[]> = structuredClone(DEMO_QUESTIONS)
const demoAnalysis: Record<number, TaskAnalysisBundle> = structuredClone(DEMO_ANALYSIS)
const demoVariants: Record<number, VariantQuestionItem[]> = structuredClone(DEMO_VARIANTS)
const demoReviews: ReviewItem[] = structuredClone(DEMO_REVIEWS)
const demoUploadedUrls = new Map<number, string>()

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
    } catch (err) {
      console.warn('[listSubjects] 实时学科列表获取失败，回退内置配置', err)
      return structuredClone(DEFAULT_SUBJECT_PACKS)
    }
  },

  // ---------------- F1 认证鉴权 ----------------
  async getCaptcha(): Promise<CaptchaResponse> {
    // 认证与注册入口始终直连后端，避免离线演示模式切换注册时拿到假图形码
    return unwrap(await http.post<ApiResponse<CaptchaResponse>>('/auth/captcha'))
  },

  async sendEmailCode(email: string): Promise<void> {
    unwrap(await http.post<ApiResponse<void>>('/auth/code/email', { email }))
  },

  async sendSmsCode(phone: string, captchaId: string, captchaCode: string): Promise<void> {
    unwrap(await http.post<ApiResponse<void>>('/auth/code/sms', { phone, captchaId, captchaCode }))
  },

  async register(payload: {
    username: string
    password: string
    email?: string
    phone: string
    smsCode: string
  }): Promise<AuthResponse> {
    return unwrap(await http.post<ApiResponse<AuthResponse>>('/auth/register', payload))
  },

  async login(username: string, password: string): Promise<AuthResponse> {
    return unwrap(await http.post<ApiResponse<AuthResponse>>('/auth/login', { username, password }))
  },

  async me(): Promise<UserProfile> {
    if (isDemo()) {
      return {
        userId: 1001,
        username: 'demo_student',
        email: 'demo@zhiyue.local',
        nickname: '示例同学 · 课程复盘'
      }
    }
    return unwrap(await http.get<ApiResponse<UserProfile>>('/auth/me'))
  },

  // ---------------- F2 文件上传 & F3 任务 ----------------
  async uploadFile(file: File): Promise<{ fileId: number; pageCount: number; fileName: string }> {
    if (isDemo()) {
      const fileId = Date.now() % 100000
      if (/^image\//.test(file.type) && typeof URL !== 'undefined' && typeof URL.createObjectURL === 'function') {
        demoUploadedUrls.set(fileId, URL.createObjectURL(file))
      }
      return {
        fileId,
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

  /** 手写笔记识别：整页分块送视觉模型，返回结构化 Markdown（公式为 LaTeX）。 */
  async recognizeNote(file: File, segments = 2): Promise<NoteOcrResult> {
    if (isDemo()) {
      return {
        fileId: 0,
        fileName: file.name,
        markdown: '## 演示模式\n\n手写笔记识别需要真实后端与 AI 服务（`POST /api/notes/ocr`）。',
        stats: { segments: 0, elapsedMs: 0, model: 'demo' },
        warnings: ['当前为离线演示模式，未调用视觉模型']
      }
    }
    const fd = new FormData()
    fd.append('file', file)
    fd.append('segments', String(segments))
    return unwrap(
      await http.post<ApiResponse<NoteOcrResult>>('/notes/ocr', fd, {
        headers: { 'Content-Type': 'multipart/form-data' },
        // 分块 + 重试可能超过默认 15s
        timeout: NOTE_OCR_TIMEOUT_MS
      })
    )
  },

  /** 把识别结果存入知识库（我的复盘批注 / Obsidian 导出都能看到）。 */
  async saveNote(payload: { fileId?: number; title: string; markdown: string }): Promise<{ id: number; title: string }> {
    if (isDemo()) {
      const content = payload.markdown.trim()
      if (!content) throw new Error('笔记内容不能为空')
      const notes = readDemoUserNotes()
      const id = Math.max(Date.now(), ...notes.map((note) => note.id + 1))
      const title = payload.title.trim() || '手写笔记'
      const safeTitle = title.replace(/[\\/:*?"<>|\r\n]/g, '-').slice(0, 80)
      notes.unshift({
        id, title, content, noteKey: `05-手写笔记/${id}-${safeTitle}.md`,
        source: 'handwritten_ocr', updatedAt: new Date().toISOString()
      })
      writeDemoUserNotes(notes)
      return { id, title }
    }
    return unwrap(await http.post<ApiResponse<{ id: number; title: string }>>('/notes', payload))
  },

  /** 删除单条已保存的手写/复盘笔记。 */
  async deleteNote(id: number): Promise<void> {
    if (isDemo()) {
      const notes = readDemoUserNotes().filter((note) => note.id !== id)
      writeDemoUserNotes(notes)
      return
    }
    unwrap(await http.delete<ApiResponse<unknown>>(`/notes/${id}`))
  },

  async createTask(payload: {
    fileId: number
    fileName?: string
    subject?: string
    pageRange: string
    parseMode?: 'fast' | 'precise'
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
            rawImageUrl: demoUploadedUrls.get(payload.fileId) || getDemoPaperSvgs(subCode).raw,
            processedImageUrl: demoUploadedUrls.get(payload.fileId) || getDemoPaperSvgs(subCode).processed,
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
    const cleanedRange = payload.pageRange
      .trim()
      .replace(/\s+/g, '')
      .replace(/[—–－]/g, '-')
      .replace(/，/g, ',')
    const normalizedRange = /^\d{1,2}$/.test(cleanedRange)
      ? `${cleanedRange}-${cleanedRange}`
      : cleanedRange
    const raw = unwrap(
      await http.post<ApiResponse<Record<string, unknown>>>('/tasks', {
        fileId: payload.fileId,
        subject: payload.subject || 'math_high',
        pageRange: normalizedRange || '1-10',
        parseMode: payload.parseMode === 'precise' ? 'precise' : 'fast'
      }, { timeout: AI_REQUEST_TIMEOUT_MS })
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
    const params: Record<string, string | number> = { page: 1, size: 50 }
    if (status && status !== 'ALL') params.status = status
    if (cleanSubject) params.subject = cleanSubject
    // 后端默认只返回 10 条；台账的搜索与统计需要完整记录，逐页取完再呈现。
    const list: Record<string, unknown>[] = []
    for (;;) {
      const data = unwrap(
        await http.get<ApiResponse<Record<string, unknown>[] | { records: Record<string, unknown>[]; total?: number }>>(
          '/tasks', { params: { ...params } }
        )
      )
      if (Array.isArray(data)) {
        list.push(...data)
        break
      }
      const records = data.records || []
      list.push(...records)
      if (data.total == null || list.length >= Number(data.total)) break
      if (!records.length) throw new Error('历史试卷列表已变化，请重新加载')
      params.page = Number(params.page) + 1
    }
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
    const raw = unwrap(
      await http.post<ApiResponse<Record<string, unknown>>>(
        `/tasks/${taskId}/retry`,
        undefined,
        { timeout: AI_REQUEST_TIMEOUT_MS }
      )
    )
    return adaptLiveTask(raw)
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
    const raw = unwrap(
      await http.post<ApiResponse<Record<string, unknown>>>(
        `/tasks/${taskId}/reanalyze`,
        undefined,
        { timeout: AI_REQUEST_TIMEOUT_MS }
      )
    )
    return adaptLiveTask(raw)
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
    return adaptLiveQuestion(raw, Number(raw?.taskId ?? 0), 0)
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

  async enqueueReviewByQuestionId(questionId: number): Promise<{ added: boolean; totalDue: number }> {
    if (!isDemo()) {
      const res = unwrap(
        await http.post<ApiResponse<{ added?: boolean; totalDue?: number }>>('/review/enqueue', { questionId })
      )
      return {
        added: Boolean(res?.added ?? true),
        totalDue: Number(res?.totalDue ?? 1)
      }
    }
    const exists = demoReviews.some((r) => r.questionId === questionId)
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

  /** P1-5 可校准预测：离线演示模式不编造区间，直接返回 null，由界面隐藏该卡片。 */
  async getPrediction(subject?: string): Promise<KpPrediction | null> {
    if (isDemo()) return null
    const cleanSubject = subject && subject !== 'all' ? subject : undefined
    return unwrap(
      await http.get<ApiResponse<KpPrediction>>('/mastery/prediction', {
        params: cleanSubject ? { subject: cleanSubject } : undefined
      })
    )
  },

  /** P2-6 What-if 沙盘：把先修补到目标水平后，目标知识点掌握度会到多少。 */
  async getWhatIf(kpCode: string): Promise<WhatIfResult | null> {
    if (isDemo()) return null
    return unwrap(await http.get<ApiResponse<WhatIfResult>>(`/mastery/what-if/${encodeURIComponent(kpCode)}`))
  },

  async getTodayReviews(subject?: string): Promise<ReviewItem[]> {    const cleanSubject = subject && subject !== 'all' ? subject : undefined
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
      nextIntervalDays: rating === 1 ? 0 : Math.max(1, Math.round(newStability)),
      nextDueAt,
      newStability,
      newDifficulty
    }
  },

  async getLearnerProfile(subject?: string): Promise<LearnerProfileOverview> {
    const cleanSubject = subject && subject !== 'all' ? subject : undefined
    if (isDemo()) {
      const base = buildDemoLearnerProfile(cleanSubject, demoTasks, demoQuestions, demoAnalysis, demoReviews)
      const planKey = `zhiyue_demo_plan_${cleanSubject || 'all'}`
      let checkins: Record<string, boolean> = {}
      try {
        checkins = JSON.parse(localStorage.getItem(planKey) || '{}')
      } catch {
        checkins = {}
      }
      const completed = Object.values(checkins).filter(Boolean).length
      return { ...base, planCheckins: checkins, completedDays: completed, streakDays: completed }
    }
    return unwrap(
      await http.get<ApiResponse<LearnerProfileOverview>>('/profile/overview', {
        params: cleanSubject ? { subject: cleanSubject } : undefined,
        timeout: AI_REQUEST_TIMEOUT_MS
      })
    )
  },

  async checkinStudyPlan(
    subject: string,
    planDay: string,
    checked: boolean,
    note?: string
  ): Promise<{ planCheckins: Record<string, boolean>; completedDays: number; streakDays: number }> {
    const cleanSub = subject && subject !== 'all' ? subject : 'all'
    if (isDemo()) {
      const planKey = `zhiyue_demo_plan_${cleanSub}`
      let cur: Record<string, boolean> = {}
      try {
        cur = JSON.parse(localStorage.getItem(planKey) || '{}')
      } catch {
        cur = {}
      }
      cur[planDay] = checked
      try {
        localStorage.setItem(planKey, JSON.stringify(cur))
      } catch {
        // ignore quota
      }
      const completed = Object.values(cur).filter(Boolean).length
      return { planCheckins: cur, completedDays: completed, streakDays: completed }
    }
    const dayNum = Number(String(planDay).replace(/[^0-9]/g, '')) || 1
    return unwrap(
      await http.post<ApiResponse<{ planCheckins: Record<string, boolean>; completedDays: number; streakDays: number }>>(
        '/profile/plan/checkin',
        { subject: cleanSub, planDay: dayNum, checked, note: note || '' }
      )
    )
  },

  async getObsidianPreview(subject?: string, taskId?: number): Promise<ObsidianVaultPreview> {
    const cleanSubject = subject && subject !== 'all' ? subject : undefined
    if (isDemo()) {
      const preview = buildDemoObsidianPreview(cleanSubject, taskId, demoTasks, demoQuestions, demoAnalysis, demoVariants)
      // 演示模式下把已导入的用户手写批注回填到保留区
      const savedNotes = readDemoUserNotes()
      if (savedNotes.length) {
        const byKey = new Map(savedNotes.map((n) => [n.noteKey, n.content]))
        for (const f of preview.files) {
          const hit = byKey.get(f.path) || byKey.get(f.title)
          if (hit && f.content.includes('<!-- zhiyue:user-notes-start -->')) {
            f.content = f.content.replace(
              /<!-- zhiyue:user-notes-start -->[\s\S]*?<!-- zhiyue:user-notes-end -->/,
              `<!-- zhiyue:user-notes-start -->\n${hit}\n<!-- zhiyue:user-notes-end -->`
            )
          }
        }
        for (const note of savedNotes) {
          if (!note.noteKey.startsWith('05-手写笔记/') || preview.files.some((file) => file.path === note.noteKey)) continue
          const wikilinks = Array.from(note.content.matchAll(/\[\[([^\]|]+)(?:\|[^\]]+)?\]\]/g), (match) => match[1])
          preview.files.push({
            path: note.noteKey, folder: '05-手写笔记', title: note.title,
            tags: ['zhiyue/note'], wikilinks, content: note.content
          })
        }
        preview.totalFiles = preview.files.length
        preview.totalWikilinks = preview.files.reduce((total, file) => total + file.wikilinks.length, 0)
      }
      return preview
    }
    const params: Record<string, unknown> = {}
    if (cleanSubject) params.subject = cleanSubject
    if (taskId) params.taskId = taskId
    return unwrap(
      await http.get<ApiResponse<ObsidianVaultPreview>>('/export/obsidian/preview', {
        params,
        timeout: AI_REQUEST_TIMEOUT_MS
      })
    )
  },

  async getObsidianGraph(subject?: string): Promise<ObsidianGraphResponse> {
    const cleanSubject = subject && subject !== 'all' ? subject : undefined
    if (isDemo()) {
      const preview = await api.getObsidianPreview(cleanSubject)
      return buildDemoObsidianGraph(preview)
    }
    return unwrap(
      await http.get<ApiResponse<ObsidianGraphResponse>>('/export/obsidian/graph', {
        params: cleanSubject ? { subject: cleanSubject } : undefined,
        timeout: AI_REQUEST_TIMEOUT_MS
      })
    )
  },

  async syncObsidianLocal(
    vaultDirName: string,
    subject?: string,
    taskId?: number
  ): Promise<ObsidianLocalSyncResponse> {
    const cleanSubject = subject && subject !== 'all' ? subject : undefined
    if (isDemo()) {
      const preview = await api.getObsidianPreview(cleanSubject, taskId)
      const savedCount = readDemoUserNotes().length
      return {
        vaultPath: `data/obsidian-vaults/demo/${vaultDirName.replace(/[^a-zA-Z0-9_-]/g, '-') || 'ZhiYue-Vault'}`,
        created: Math.max(1, preview.totalFiles - savedCount),
        updated: savedCount,
        preservedUserNotes: savedCount,
        unchanged: 0,
        totalFiles: preview.totalFiles
      }
    }
    return unwrap(
      await http.post<ApiResponse<ObsidianLocalSyncResponse>>(
        '/export/obsidian/sync-local',
        { vaultDirName, subject: cleanSubject, taskId },
        { timeout: AI_REQUEST_TIMEOUT_MS }
      )
    )
  },

  async importObsidianNotes(
    files: Array<{ path: string; content: string }>
  ): Promise<{ imported: number; skipped?: number; noteKeys?: string[]; notes?: UserStudyNoteItem[] }> {
    if (isDemo()) {
      const list = readDemoUserNotes()
      let imported = 0
      const now = new Date().toISOString().slice(0, 19).replace('T', ' ')
      for (const f of files) {
        const extracted = extractObsidianUserNotes(f.content) || f.content.trim()
        if (!extracted) continue
        imported += 1
        const title = f.path.split('/').pop()?.replace(/\.md$/i, '') || f.path
        const existingIdx = list.findIndex((n) => n.noteKey === f.path || n.title === title)
        const item: UserStudyNoteItem = {
          id: existingIdx >= 0 ? list[existingIdx].id : Date.now() + imported,
          noteKey: f.path,
          title,
          content: extracted,
          source: 'obsidian_import',
          updatedAt: now
        }
        if (existingIdx >= 0) list[existingIdx] = item
        else list.unshift(item)
      }
      writeDemoUserNotes(list)
      return { imported, notes: list }
    }
    return unwrap(
      await http.post<ApiResponse<{ imported: number; notes: UserStudyNoteItem[] }>>('/export/obsidian/import-notes', {
        files
      })
    )
  },

  async listUserNotes(kpCode?: string, questionId?: number): Promise<UserStudyNoteItem[]> {
    if (isDemo()) {
      return readDemoUserNotes()
    }
    const params: Record<string, unknown> = {}
    if (kpCode) params.kpCode = kpCode
    if (questionId) params.questionId = questionId
    return unwrap(await http.get<ApiResponse<UserStudyNoteItem[]>>('/notes', { params }))
  },

  async downloadObsidianVault(subject?: string, taskId?: number): Promise<Blob> {
    const cleanSubject = subject && subject !== 'all' ? subject : undefined
    if (isDemo()) {
      const preview = await api.getObsidianPreview(cleanSubject, taskId)
      return buildZipBlob(preview.files.map((f) => ({ path: f.path, content: f.content })))
    }
    const params: Record<string, unknown> = {}
    if (cleanSubject) params.subject = cleanSubject
    if (taskId) params.taskId = taskId
    const res = await http.get<Blob>('/export/obsidian/vault', {
      params,
      responseType: 'blob',
      timeout: AI_REQUEST_TIMEOUT_MS
    })
    return res.data
  },

  async getSocraticHistory(questionId: number): Promise<SocraticHintResponse[]> {
    if (isDemo()) {
      return readDemoSocraticHistory(questionId)
    }
    try {
      const raw = unwrap(
        await http.get<ApiResponse<Record<string, unknown> | Record<string, unknown>[]>>(
          `/questions/${questionId}/socratic/history`
        )
      )
      const rows = Array.isArray(raw)
        ? raw
        : Array.isArray((raw as Record<string, unknown>)?.messages)
          ? ((raw as Record<string, unknown>).messages as Record<string, unknown>[])
          : []
      return rows.map((row) => {
        let citations: string[] = []
        if (Array.isArray(row.citations)) {
          citations = row.citations.map((c) => String(c))
        } else if (typeof row.citationsJson === 'string' && row.citationsJson.trim()) {
          try {
            const parsed = JSON.parse(row.citationsJson)
            if (Array.isArray(parsed)) citations = parsed.map((c) => String(c))
          } catch {
            citations = []
          }
        }
        return {
          id: Number(row.id ?? 0),
          role: (row.role === 'user' ? 'user' : 'assistant') as 'user' | 'assistant',
          step: (Number(row.step ?? 1) as 1 | 2 | 3),
          stepTitle: String(
            row.stepTitle ||
              (Number(row.step) === 2 ? '方法破冰脚手架' : Number(row.step) === 3 ? '核对溯源拆解' : '审题与前置定位')
          ),
          guide: String(row.guide || row.content || ''),
          question: String(row.question || row.questionPrompt || ''),
          focusPoint: String(row.focusPoint || ''),
          citations,
          spoilerFree: row.spoilerFree !== false && Number(row.step ?? 1) < 3,
          model: String(row.model || 'socratic'),
          createdAt: row.createdAt ? String(row.createdAt) : undefined
        }
      })
    } catch (err) {
      console.warn('[getSocraticHistory] 获取苏格拉底对话历史失败', err)
      return []
    }
  },

  async clearSocraticHistory(questionId: number): Promise<void> {
    if (isDemo()) {
      writeDemoSocraticHistory(questionId, [])
      return
    }
    unwrap(await http.delete<ApiResponse<unknown>>(`/questions/${questionId}/socratic/history`))
  },

  async requestSocraticHint(
    questionId: number,
    step: 1 | 2 | 3,
    userThought?: string
  ): Promise<SocraticHintResponse> {
    if (isDemo()) {
      let q: QuestionItem | undefined
      let bundle: TaskAnalysisBundle | undefined
      for (const [tid, list] of Object.entries(demoQuestions)) {
        const hit = list.find((item) => item.id === questionId)
        if (hit) {
          q = hit
          bundle = demoAnalysis[Number(tid)]
          break
        }
      }
      const qa = bundle?.questionAnalyses.find((a) => a.questionId === questionId)
      const kpName = q?.knowledgePoints[0]?.kpName || '核心考点'
      const cites = qa?.claims.flatMap((c) => c.chunkCodes).slice(0, 2) || []
      const prereqs = (qa?.rootCauseChain || []).filter((n) => n.isRootCause).map((n) => n.name)
      const hist = readDemoSocraticHistory(questionId)
      const round = Math.floor(hist.filter((m) => m.role === 'assistant').length) + 1
      const ack = userThought?.trim()
        ? `（第 ${round} 轮）你提出的思路「${userThought.trim().slice(0, 48)}」切中了思考要点。`
        : ''

      const reply: SocraticHintResponse =
        step === 1
          ? {
              role: 'assistant',
              step: 1,
              stepTitle: '审题与前置定位',
              guide: `${ack}先不急着算最终答案。本题易触发「${qa?.errorType || '概念混淆'}」${prereqs.length ? `（关联先修：${prereqs.join(' → ')}）` : ''}，请先圈出题干里最容易漏掉的隐含定义域或前提边界。`,
              question: `结合「${kpName}」的定义，你觉得原卷第一步作答忽略了哪一个前提条件？`,
              focusPoint: kpName,
              citations: cites,
              spoilerFree: true,
              model: 'socratic-guard-demo'
            }
          : step === 2
            ? {
                role: 'assistant',
                step: 2,
                stepTitle: '方法破冰脚手架',
                guide: `${ack}切入方向正确！接下来请对照引用知识卡的核心关系骨架，先写出第一步判别条件或等量关系式，暂不急于化简最终结果。`,
                question: '把题目已知条件代入核心关系式后，哪一个临界条件决定了下一步的分支方向？',
                focusPoint: `${kpName} · 核心关系`,
                citations: cites,
                spoilerFree: true,
                model: 'socratic-guard-demo'
              }
            : {
                role: 'assistant',
                step: 3,
                stepTitle: '核对溯源拆解',
                guide: `${ack}${qa?.diagnosticAdvice || `规范思路应先验证「${kpName}」前提边界，再代入核心关系完成推导并回代检验。`}`,
                question: '合上解析后，你能用一句话复述下次遇到同类题的「第一检查项」吗？',
                focusPoint: `${kpName} · 通法总结`,
                citations: cites,
                spoilerFree: false,
                model: 'socratic-guard-demo'
              }

      const nextHist = [...hist]
      if (userThought?.trim()) {
        nextHist.push({
          role: 'user',
          step,
          stepTitle: '我的思考',
          guide: userThought.trim(),
          question: '',
          focusPoint: kpName,
          citations: [],
          spoilerFree: true,
          model: 'user'
        })
      }
      nextHist.push(reply)
      writeDemoSocraticHistory(questionId, nextHist)
      return reply
    }
    return unwrap(
      await http.post<ApiResponse<SocraticHintResponse>>(`/questions/${questionId}/socratic`, {
        step,
        userThought: userThought || ''
      }, { timeout: AI_REQUEST_TIMEOUT_MS })
    )
  },

  async practiceVariant(
    variantId: number,
    payload: 'correct' | 'wrong' | { result?: 'correct' | 'wrong'; userAnswer?: string }
  ): Promise<VariantPracticeResponse> {
    const reqBody = typeof payload === 'string' ? { result: payload } : payload
    if (isDemo()) {
      let found: VariantQuestionItem | undefined
      for (const list of Object.values(demoVariants)) {
        const hit = list.find((v) => v.id === variantId)
        if (hit) {
          found = hit
          break
        }
      }
      const kpCode = found?.kpCode || 'GENERAL'
      const before = 0.58
      if (reqBody.userAnswer && reqBody.userAnswer.trim()) {
        const ans = reqBody.userAnswer.trim().toLowerCase()
        const ref = `${found?.answer || ''} ${found?.explanation || ''}`.toLowerCase()
        const tokens = ref.match(/[a-z0-9\u4e00-\u9fa5]{2,}/g) || []
        const unique = Array.from(new Set(tokens)).slice(0, 12)
        const hits = unique.filter((tk) => ans.includes(tk)).length
        const ratio = unique.length ? Math.min(1, hits / Math.max(2, Math.min(4, unique.length))) : 0.65
        const score = Math.round(Math.max(25, Math.min(98, ans.length < 4 ? 32 : 42 + ratio * 56)))
        const verdict: 'correct' | 'partial' | 'wrong' = score >= 80 ? 'correct' : score >= 55 ? 'partial' : 'wrong'
        const after = Number((before * 0.75 + (score / 100) * 0.25).toFixed(3))
        return {
          variantId,
          kpCode,
          result: verdict,
          score,
          verdict,
          isCorrect: verdict === 'correct',
          errorStep:
            verdict === 'correct'
              ? '关键推导与结论均准确无误'
              : verdict === 'partial'
                ? '思路方向正确，但边界条件校验或关键结论表述不完整'
                : '未命中核心关系式或前提条件判断有误',
          feedback:
            verdict === 'correct'
              ? `作答切中「${found?.kpName || kpCode}」核心考点，推理链条完整，得分 ${score}/100。`
              : `当前得分 ${score}/100，对照参考解析补齐关键步骤：${(found?.explanation || '').slice(0, 68)}`,
          improvementTip: '建议落笔前先写下适用条件，完成后回代边界值复验。',
          autoEnqueuedReview: verdict !== 'correct',
          masteryBefore: before,
          masteryAfter: after,
          message:
            verdict === 'correct'
              ? `AI 批改 ${score} 分（掌握巩固），知识点掌握度已实时提升`
              : `AI 批改 ${score} 分，已自动将该考点错题压入 FSRS 复习队列`
        }
      }
      const res = reqBody.result === 'wrong' ? 'wrong' : 'correct'
      const after = res === 'correct' ? Number((before * 0.75 + 0.25).toFixed(3)) : Number((before * 0.75 + 0.0625).toFixed(3))
      return {
        variantId,
        kpCode,
        result: res,
        score: res === 'correct' ? 95 : 30,
        verdict: res,
        isCorrect: res === 'correct',
        autoEnqueuedReview: res === 'wrong',
        masteryBefore: before,
        masteryAfter: after,
        message: res === 'correct' ? '变式巩固成功，知识点掌握度已实时提升' : '已记录卡壳信号并自动加入 FSRS 队列'
      }
    }
    return unwrap(
      await http.post<ApiResponse<VariantPracticeResponse>>(`/variants/${variantId}/practice`, reqBody, { timeout: AI_REQUEST_TIMEOUT_MS })
    )
  },

  async generateAdaptiveQuiz(subject?: string, count = 5): Promise<AdaptiveQuizResponse> {
    const cleanSubject = subject && subject !== 'all' ? subject : undefined
    if (isDemo()) {
      return buildDemoAdaptiveQuiz(cleanSubject, count, demoTasks, demoQuestions, demoVariants)
    }
    return unwrap(
      await http.post<ApiResponse<AdaptiveQuizResponse>>(
        '/quiz/adaptive/generate',
        { subject: cleanSubject, count },
        { timeout: AI_REQUEST_TIMEOUT_MS }
      )
    )
  },

  // ---------------- Wave 7：纸质错题复习卷 / Anki .apkg / 跨卷成长 / 热力图 ----------------
  async getPracticeSheetPreview(subject?: string, taskId?: number): Promise<PracticeSheetPreview> {
    const cleanSubject = subject && subject !== 'all' ? subject : undefined
    if (isDemo()) {
      return buildDemoPracticeSheet(cleanSubject, taskId, demoTasks, demoQuestions, demoAnalysis, demoVariants)
    }
    const params: Record<string, unknown> = {}
    if (cleanSubject) params.subject = cleanSubject
    if (taskId) params.taskId = taskId
    return unwrap(await http.get<ApiResponse<PracticeSheetPreview>>('/export/practice-sheet/preview', { params }))
  },

  async downloadPracticeSheetPdf(subject?: string, taskId?: number, includeAnswers = true): Promise<Blob> {
    const cleanSubject = subject && subject !== 'all' ? subject : undefined
    if (isDemo()) {
      const preview = buildDemoPracticeSheet(cleanSubject, taskId, demoTasks, demoQuestions, demoAnalysis, demoVariants)
      const lines = [
        `# ${preview.title}`,
        `生成日期：${preview.generatedAt} | 题量：${preview.totalQuestions} | 预计耗时：${preview.estimatedMinutes} 分钟`,
        `回链地址：${preview.qrTargetUrl}`,
        ''
      ]
      for (const sec of preview.sections) {
        lines.push(`## ${sec.sectionTitle} (${sec.kpCode})`)
        for (const it of sec.items) {
          lines.push(`${it.index}. [${it.itemType === 'variant' ? '变式' : '原卷错题'}] ${it.stem}`)
          if (includeAnswers) {
            lines.push(`   参考答案：${it.referenceAnswer}`)
            lines.push(`   解析要点：${it.explanation}`)
          }
        }
        lines.push('')
      }
      return new Blob([lines.join('\n')], { type: 'text/markdown;charset=utf-8' })
    }
    const params: Record<string, unknown> = { includeAnswers }
    if (cleanSubject) params.subject = cleanSubject
    if (taskId) params.taskId = taskId
    const res = await http.get<Blob>('/export/practice-sheet/pdf', {
      params,
      responseType: 'blob'
    })
    return res.data
  },

  async downloadAnkiApkg(subject?: string, taskId?: number): Promise<Blob> {
    const cleanSubject = subject && subject !== 'all' ? subject : undefined
    if (isDemo()) {
      const preview = buildDemoPracticeSheet(cleanSubject, taskId, demoTasks, demoQuestions, demoAnalysis, demoVariants)
      const tsv = preview.sections
        .flatMap((s) =>
          s.items.map(
            (it) =>
              `${it.stem.replace(/\s+/g, ' ')}\t${it.referenceAnswer.replace(/\s+/g, ' ')}<br/>${it.explanation.replace(/\s+/g, ' ')}\tzhiyue::${preview.subject} kp::${it.kpCode}`
          )
        )
        .join('\n')
      return buildZipBlob([
        { path: 'zhiyue-anki-cards.tsv', content: tsv },
        { path: 'README.txt', content: '离线演示模式导出 TSV 卡包；连接实时 SpringBoot 后端可导出完整 Anki 2.1 SQLite .apkg。' }
      ])
    }
    const params: Record<string, unknown> = {}
    if (cleanSubject) params.subject = cleanSubject
    if (taskId) params.taskId = taskId
    const res = await http.get<Blob>('/export/anki/apkg', {
      params,
      responseType: 'blob'
    })
    return res.data
  },

  async getExamComparison(subject?: string): Promise<ExamComparisonResponse> {
    const cleanSubject = subject && subject !== 'all' ? subject : undefined
    if (isDemo()) {
      return buildDemoExamComparison(cleanSubject, demoTasks, demoQuestions, demoAnalysis)
    }
    return unwrap(
      await http.get<ApiResponse<ExamComparisonResponse>>('/analytics/exam-comparison', {
        params: cleanSubject ? { subject: cleanSubject } : undefined
      })
    )
  },

  async getStudyHeatmap(days = 90, subject?: string): Promise<StudyHeatmapResponse> {
    const cleanSubject = subject && subject !== 'all' ? subject : undefined
    if (isDemo()) {
      return buildDemoStudyHeatmap(days)
    }
    const params: Record<string, unknown> = { days }
    if (cleanSubject) params.subject = cleanSubject
    return unwrap(await http.get<ApiResponse<StudyHeatmapResponse>>('/analytics/study-heatmap', { params }))
  },

  /** 学科 AI 对话：苏格拉底引导 / 直接讲解 */
  async chat(payload: {
    mode: ChatMode
    effort?: 'light' | 'socratic' | 'deep'
    subject?: string
    threadId?: number
    messages: Array<{ role: 'user' | 'assistant'; content: string }>
  }): Promise<ChatReply> {
    if (isDemo()) {
      const question = [...payload.messages].reverse().find((m) => m.role === 'user')?.content || ''
      await new Promise((resolve) => setTimeout(resolve, 420))
      return buildDemoChatReply(payload.mode, question)
    }
    return unwrap(await http.post<ApiResponse<ChatReply>>('/chat', payload, { timeout: AI_REQUEST_TIMEOUT_MS }))
  },

  async listChatThreads(): Promise<ServerChatThread[]> {
    if (isDemo()) {
      return []
    }
    return unwrap(await http.get<ApiResponse<ServerChatThread[]>>('/chat/threads'))
  },

  async createChatThread(mode: ChatMode): Promise<ServerChatThread> {
    if (isDemo()) {
      return { id: Date.now(), title: '新对话', mode, messageCount: 0, updatedAt: new Date().toISOString() }
    }
    return unwrap(await http.post<ApiResponse<ServerChatThread>>('/chat/threads', { mode }))
  },

  async updateChatThread(
    id: number,
    payload: { title?: string; mode?: ChatMode }
  ): Promise<ServerChatThread> {
    if (isDemo()) {
      return { id, title: payload.title || '新对话', mode: payload.mode || 'socratic', messageCount: 0, updatedAt: new Date().toISOString() }
    }
    return unwrap(await http.patch<ApiResponse<ServerChatThread>>(`/chat/threads/${id}`, payload))
  },

  async deleteChatThread(id: number): Promise<number> {
    if (isDemo()) {
      return 1
    }
    const data = unwrap(await http.delete<ApiResponse<{ deleted: number }>>(`/chat/threads/${id}`))
    return data?.deleted ?? 1
  },

  async listChatMessages(threadId: number): Promise<ServerChatMessage[]> {
    if (isDemo()) {
      return []
    }
    return unwrap(await http.get<ApiResponse<ServerChatMessage[]>>(`/chat/threads/${threadId}/messages`))
  }
}

/** 离线演示：按字面重合度挑一张演示知识卡，再按模式拼出结构化回复 */
function buildDemoChatReply(mode: ChatMode, question: string): ChatReply {
  const text = (question || '').replace(/\s+/g, '')
  const chars = new Set(text.split(''))
  const ranked = Object.values(DEMO_CHUNKS)
    .map((chunk) => {
      let score = 0
      for (const ch of chars) {
        if (chunk.content.includes(ch)) score += 1
      }
      return { chunk, score }
    })
    .sort((a, b) => b.score - a.score)
  const best = ranked[0]?.score > 2 ? ranked[0].chunk : null
  const basis = best?.content || ''
  const cite = best ? `[${best.chunkCode}]` : ''
  const topic = text.slice(0, 20) || '这个知识点'

  if (mode === 'socratic') {
    const reply = basis
      ? `先别急着套公式。你问的是「${topic}」，可以先看卡片里的这句话：${basis.slice(0, 70)}${basis.length > 70 ? '…' : ''}${cite}\n\n那你能先说出：题目里哪个量在整个过程中保持不变？`
      : `先别急着套公式。针对「${topic}」，你能先用一句话说清题目要你求什么、已知条件里哪个是干扰项吗？`
    return {
      reply,
      mode,
      citations: best ? [best.chunkCode] : [],
      model: 'demo-socratic',
      grounded: Boolean(best)
    }
  }

  const reply = basis
    ? `结论要点：${basis.slice(0, 110)}${basis.length > 110 ? '…' : ''}${cite}\n\n怎么用：\n1) 先确认题目满足该结论的适用条件；\n2) 统一单位、规定正方向后再代入；\n3) 算完回代检验数量级与符号。\n\n自查：把题目条件逐条对照上面的适用条件，有哪一条不满足？`
    : `关于「${topic}」：以下是通用讲解（演示模式未检索到可引用卡片）。\n1) 先写清已知量与目标量；\n2) 选择与目标量直接相关的定义式或定理；\n3) 代入后检验单位与符号。\n\n自查：你能用一句话说出为什么选这个公式吗？`
  return {
    reply,
    mode,
    citations: best ? [best.chunkCode] : [],
    model: 'demo-direct',
    grounded: Boolean(best)
  }
}

function readDemoUserNotes(): UserStudyNoteItem[] {
  try {
    const parsed = JSON.parse(localStorage.getItem('zhiyue_demo_user_notes') || '[]')
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

function writeDemoUserNotes(list: UserStudyNoteItem[]) {
  try {
    localStorage.setItem('zhiyue_demo_user_notes', JSON.stringify(list))
  } catch {
    throw new Error('浏览器无法保存笔记，请检查存储空间或复制 Markdown 后重试')
  }
}

function readDemoSocraticHistory(questionId: number): SocraticHintResponse[] {
  try {
    return JSON.parse(localStorage.getItem(`zhiyue_demo_socratic_${questionId}`) || '[]')
  } catch {
    return []
  }
}

function writeDemoSocraticHistory(questionId: number, list: SocraticHintResponse[]) {
  try {
    localStorage.setItem(`zhiyue_demo_socratic_${questionId}`, JSON.stringify(list))
  } catch {
    // ignore quota
  }
}

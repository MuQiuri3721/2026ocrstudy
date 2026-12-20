/**
 * 将后端或演示数据中的内部枚举、英文分类及代码字段映射为面向学生的中文展示文案。
 */

const TASK_STATUS_MAP: Record<string, string> = {
  CREATED: '已创建',
  QUEUED: '排队中',
  PARSING: '图像解析中',
  RETRIEVING: '知识检索中',
  GENERATING: '归因生成中',
  SUCCEEDED: '已完成',
  PARTIAL: '部分完成',
  FAILED: '解析失败'
}

const REVIEW_STATE_MAP: Record<string, string> = {
  NEW: '新错题',
  LEARNING: '初学中',
  REVIEW: '巩固中',
  RELEARNING: '需重学'
}

const CATEGORY_MAP: Record<string, string> = {
  university: '大学课程',
  college: '大学课程',
  k12: '中学课程',
  graduate: '考研专业课',
  postgraduate: '考研专业课'
}

export function formatTaskStatus(status?: string | null): string {
  const key = (status || '').trim().toUpperCase()
  return TASK_STATUS_MAP[key] || '处理中'
}

export function formatReviewState(state?: string | null): string {
  const key = (state || '').trim().toUpperCase()
  return REVIEW_STATE_MAP[key] || '复习中'
}

export function formatDayLabel(day?: string | null): string {
  const raw = (day || '').trim()
  if (!raw) return '推荐路径'
  const m = raw.match(/^day\s*(\d+)$/i)
  if (m) return `第 ${m[1]} 天`
  return raw
}

export function formatCategoryLabel(category?: string | null): string {
  const raw = (category || '').trim()
  if (!raw) return ''
  return CATEGORY_MAP[raw.toLowerCase()] || raw
}

const VAULT_FOLDER_MAP: Record<string, string> = {
  '00-MOC': '知识总览',
  '01-试卷归档': '试卷归档',
  '02-错题原子卡': '错题原子卡',
  '03-知识点星图': '知识点星图',
  '04-个人画像': '个人画像',
  '05-手写笔记': '手写笔记'
}

export function formatVaultFolder(folder?: string | null): string {
  const raw = (folder || '').trim()
  if (!raw) return ''
  if (VAULT_FOLDER_MAP[raw]) return VAULT_FOLDER_MAP[raw]
  return raw.replace(/^\d{2}-/, '')
}

export function formatKnowledgeTitle(title?: string | null): string {
  const raw = (title || '').trim()
  if (!raw) return ''
  const stripped = raw
    .replace(/^T(?:-DEMO)?-?\d+-Q\d+-/i, '')
    .replace(/^(?:[A-Z]{2,}(?:_[A-Z]+)*-[A-Z0-9-]+?-\d+|cnm_[a-z0-9]+)-/i, '')
    .trim()
  return stripped || raw
}

const TAG_MAP: Record<string, string> = {
  'zhiyue/moc': '总览',
  'obsidian/vault': '双链库',
  'zhiyue/mistake': '错题',
  'zhiyue/paper': '试卷',
  'zhiyue/kp': '知识点',
  'zhiyue/note': '笔记',
  'zhiyue/handwriting': '手写',
  flashcard: '闪卡',
  'status/mastered': '已掌握',
  'status/weak': '待加强',
  'status/review': '待复习',
  metacognition: '认知画像',
  moc: '总览',
  vault: '双链库',
  mistake: '错题'
}

export function formatKnowledgeTag(tag?: string | null): string {
  const raw = (tag || '').trim().replace(/^#/, '')
  if (!raw) return ''
  const lower = raw.toLowerCase()
  if (TAG_MAP[lower]) return TAG_MAP[lower]
  return raw.replace(/^(?:zhiyue|status|obsidian)\//i, '')
}

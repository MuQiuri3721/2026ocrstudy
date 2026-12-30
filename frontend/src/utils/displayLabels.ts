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
  let stripped = raw
    .replace(/^T(?:-DEMO)?-?\d+-Q\d+-/i, '')
    .replace(/^T(?:-DEMO)?-?(\d{4})(\d{2})(\d{2})\d+-/i, '$2-$3 ')
    .replace(/^(?:[A-Z]{2,}(?:_[A-Z]+)*-[A-Z0-9-]+?-\d+|(?:cnm|cnp)_[a-z0-9]+)-/i, '')
    .trim()
  stripped = stripped.replace(/\s*\((?:standard|basic|advanced)\)\s*/gi, ' ').trim()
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
  mistake: '错题',
  exam: '试卷归档',
  paper: '试卷归档',
  note: '笔记',
  kp: '知识点',
  college_math: '高等数学',
  linear_algebra: '线性代数',
  college_physics: '大学物理',
  digital_circuit: '数字电子技术',
  analog_circuit: '模拟电子技术',
  cs_408: '计算机 408',
  programming: '程序设计(C)',
  math_high: '高中数学',
  physics_high: '高中物理',
  chemistry_high: '高中化学',
  biology_high: '高中生物',
  english_high: '高中英语',
  chinese_high: '高中语文',
  geography_high: '高中地理',
  history_high: '高中历史',
  politics_high: '高中思政',
  math_junior: '初中数学',
  physics_junior: '初中物理',
  chemistry_junior: '初中化学',
  biology_junior: '初中生物',
  english_junior: '初中英语',
  chinese_junior: '初中语文',
  geography_junior: '初中地理',
  history_junior: '初中历史',
  morality_junior: '初中道法',
  math_primary: '小学数学',
  chinese_primary: '小学语文',
  english_primary: '小学英语',
  science_primary: '小学科学',
  morality_primary: '小学道法'
}

export function formatKnowledgeTag(tag?: string | null): string {
  const raw = (tag || '').trim().replace(/^#/, '')
  if (!raw) return ''
  const lower = raw.toLowerCase()
  if (TAG_MAP[lower]) return TAG_MAP[lower]
  const stripped = raw.replace(/^(?:zhiyue|status|obsidian|subject)\//i, '')
  return TAG_MAP[stripped.toLowerCase()] || stripped
}

/**
 * 清理 AI 认知画像批注中偶发透出的内部字段名、知识点编码或原始小数，
 * 确保前端只向学生展示自然中文表述。
 */
export function sanitizeProfileNarrative(raw?: string | null): string {
  if (!raw) return ''
  return raw
    // 移除括号包裹的内部知识点编码或难度标签，如 (cnm_h099) / (standard) / （如 cnm_h099）
    .replace(/[（(]\s*(?:如\s*)?(?:(?:cnm|cnp)_[a-z0-9_]+|[A-Z]{2,}(?:_[A-Z0-9]+)*-[A-Z0-9-]+?-\d+)(?:\s*[、,，]\s*(?:(?:cnm|cnp)_[a-z0-9_]+|[A-Z]{2,}(?:_[A-Z0-9]+)*-[A-Z0-9-]+?-\d+))*\s*[）)]/gi, '')
    .replace(/[（(]\s*(?:standard|basic|advanced)\s*[）)]/gi, '')
    // 移除散落的内部知识点编码与数据源代号
    .replace(/\b(?:(?:cnm|cnp)_[a-z0-9_]+|[A-Z]{2,}(?:_[A-Z0-9]+)*-[A-Z0-9-]+?-\d+)\b/g, '')
    .replace(/\bcn-math-taxonomy(?:\s*题库)?\b/gi, '高中数学考纲库')
    // 清理内部 JSON 字段名与英文指标词
    .replace(/\bleverageTargets?\b/gi, '高杠杆薄弱点')
    .replace(/\bleverageScore\b/gi, '提分杠杆值')
    .replace(/\berrorDna\b/gi, '错因分布')
    .replace(/\breviewRhythm\b/gi, '复习节律')
    .replace(/\bconcept\s+confusion\b/gi, '概念混淆')
    .replace(/\bconcept\s+precision\b/gi, '概念准确度')
    .replace(/\boperation\s+stability\b/gi, '运算稳定性')
    .replace(/\bmethod\s+missing\b/gi, '方法缺失')
    .replace(/\bcalculation\s+error\b/gi, '计算失误')
    .replace(/\bmastery\s*(?:为|仅|[:：=])?\s*(0?\.\d+)/gi, (_m, num: string) => `掌握度 ${Math.round(Number(num) * 100)}%`)
    .replace(/\bmastery\b/gi, '掌握度')
    .replace(/\bratio\s*(?:为|[:：=])?\s*(\d+(?:\.\d+)?)%?/gi, '占比 $1%')
    .replace(/\bcount\s*(?:为|[:：=])?\s*(\d+)/gi, '$1 题')
    .replace(/\bscore\s*(?:为|[:：=])?\s*(\d+(?:\.\d+)?)/gi, '评分 $1')
    // 清除编码移除后遗留的空括号，如「（如）」「（如、）」
    .replace(/[（(]\s*(?:如|例如|含)?\s*[、,，：:]*\s*[）)]/g, '')
    .replace(/\s{2,}/g, ' ')
    .replace(/[,，]\s*([，。；])/g, '$1')
    .trim()
}

import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import type { SubjectPack } from '@/types/domain'

export function normalizeStageLabel(raw?: string): string {
  const s = (raw || '').trim().toLowerCase()
  if (s === 'high' || s === 'senior' || s === '高中') return '高中'
  if (s === 'junior' || s === 'middle' || s === '初中') return '初中'
  if (s === 'primary' || s === 'elementary' || s === '小学') return '小学'
  if (s === 'university' || s === 'college' || s === '大学' || s === '大学 / 考研' || s === '考研') return '大学 / 考研'
  return raw || '通用'
}

const UNIVERSITY_PRIORITY = [
  'college_math',
  'linear_algebra',
  'probability_stats',
  'discrete_math',
  'cs_408',
  'database_systems',
  'software_engineering',
  'programming',
  'college_physics',
  'digital_circuit',
  'analog_circuit'
]

const STAGE_ORDER = ['大学 / 考研', '高中', '初中', '小学']

export function sortSubjectPacks(list: SubjectPack[]): SubjectPack[] {
  return [...list].sort((a, b) => {
    const sa = STAGE_ORDER.indexOf(a.stage)
    const sb = STAGE_ORDER.indexOf(b.stage)
    const stageDiff = (sa === -1 ? 99 : sa) - (sb === -1 ? 99 : sb)
    if (stageDiff !== 0) return stageDiff
    if (a.stage === '大学 / 考研') {
      const ia = UNIVERSITY_PRIORITY.indexOf(a.code)
      const ib = UNIVERSITY_PRIORITY.indexOf(b.code)
      const uniDiff = (ia === -1 ? 99 : ia) - (ib === -1 ? 99 : ib)
      if (uniDiff !== 0) return uniDiff
    }
    return a.name.localeCompare(b.name, 'zh-CN')
  })
}

/**
 * 与 data/knowledge/subjects/registry.json 严格对齐的全量 34 学科清单：
 * 合计 4,649 知识点、41,048 张知识卡片、6,634 条先修依赖边。
 */
export const DEFAULT_SUBJECT_PACKS: SubjectPack[] = sortSubjectPacks([
  // 大学 / 考研（11 门，全部自建原创 / Apache-2.0，大学生核心验证场景）
  {
    code: 'college_math',
    name: '高等数学',
    stage: '大学 / 考研',
    category: 'University',
    kpCount: 33,
    chunkCount: 225,
    edgeCount: 36,
    hasMathFormula: true,
    description: '高等数学（大学）共 33 个知识点，覆盖极限、微分、积分、级数、多元与微分方程。',
    sourceLicense: '自建原创（依据公开教学大纲与经典教材章节体系整理，未摘录原文）',
    enabled: true
  },
  {
    code: 'linear_algebra',
    name: '线性代数',
    stage: '大学 / 考研',
    category: 'University',
    kpCount: 23,
    chunkCount: 157,
    edgeCount: 29,
    hasMathFormula: true,
    description: '线性代数（大学）共 23 个知识点，覆盖行列式、矩阵、向量组、方程组、特征值与二次型。',
    sourceLicense: '自建原创（依据公开教学大纲与经典教材章节体系整理，未摘录原文）',
    enabled: true
  },
  {
    code: 'probability_stats',
    name: '概率论与数理统计',
    stage: '大学 / 考研',
    category: 'University',
    kpCount: 32,
    chunkCount: 220,
    edgeCount: 39,
    hasMathFormula: true,
    description: '概率论与数理统计（大学）共 32 个知识点，覆盖随机变量、极限定理、参数估计与假设检验（t/χ²/F 检验）。',
    sourceLicense: '自建原创（依据公开教学大纲整理，未摘录教材原文）',
    enabled: true
  },
  {
    code: 'discrete_math',
    name: '离散数学',
    stage: '大学 / 考研',
    category: 'University',
    kpCount: 27,
    chunkCount: 175,
    edgeCount: 30,
    hasMathFormula: true,
    description: '离散数学（大学）共 27 个知识点，覆盖数理逻辑、集合与二元关系、图论与树、代数系统与组合计数。',
    sourceLicense: '自建原创（依据公开教学大纲整理，未摘录教材原文）',
    enabled: true
  },
  {
    code: 'database_systems',
    name: '数据库系统原理',
    stage: '大学 / 考研',
    category: 'University',
    kpCount: 17,
    chunkCount: 102,
    edgeCount: 17,
    hasMathFormula: true,
    description: '数据库系统原理（大学）共 17 个知识点，覆盖关系代数、SQL 与窗口函数、1NF–BCNF 范式、B+ 树、ACID 与 MVCC。',
    sourceLicense: '自建原创（依据公开教学大纲整理，未摘录教材原文）',
    enabled: true
  },
  {
    code: 'software_engineering',
    name: '软件工程',
    stage: '大学 / 考研',
    category: 'University',
    kpCount: 17,
    chunkCount: 103,
    edgeCount: 17,
    hasMathFormula: false,
    description: '软件工程（大学）共 17 个知识点，覆盖过程模型与敏捷、UML 建模、软件架构与设计模式、白盒/黑盒测试与 DevOps。',
    sourceLicense: '自建原创（依据公开教学大纲整理，未摘录教材原文）',
    enabled: true
  },
  {
    code: 'cs_408',
    name: '计算机专业基础 408',
    stage: '大学 / 考研',
    category: 'University',
    kpCount: 96,
    chunkCount: 576,
    edgeCount: 114,
    hasMathFormula: true,
    description: '数据结构、计算机组成原理、操作系统、计算机网络四科原创核心考点，含跨科先修边。',
    sourceLicense: 'Apache-2.0（自建原创）',
    enabled: true
  },
  {
    code: 'college_physics',
    name: '大学物理',
    stage: '大学 / 考研',
    category: 'University',
    kpCount: 45,
    chunkCount: 310,
    edgeCount: 38,
    hasMathFormula: true,
    description: '大学物理（大学）：力学、热学、电磁学、光学、振动与波、近代物理六大板块。',
    sourceLicense: '自建原创（依据公开教学大纲与经典教材章节体系整理，未摘录原文）',
    enabled: true
  },
  {
    code: 'digital_circuit',
    name: '数字电子技术',
    stage: '大学 / 考研',
    category: 'University',
    kpCount: 45,
    chunkCount: 283,
    edgeCount: 62,
    hasMathFormula: true,
    description: '数字电子技术（大学）共 45 个知识点，覆盖数制编码、逻辑代数、门电路与组合/时序逻辑。',
    sourceLicense: '自建原创（依据公开教学大纲与经典教材章节体系整理，未摘录原文）',
    enabled: true
  },
  {
    code: 'analog_circuit',
    name: '模拟电子技术',
    stage: '大学 / 考研',
    category: 'University',
    kpCount: 45,
    chunkCount: 289,
    edgeCount: 51,
    hasMathFormula: true,
    description: '模拟电子技术（大学）：从半导体器件到放大、反馈、运放、功放与电源的完整模拟链路。',
    sourceLicense: '自建原创（依据公开教学大纲与经典教材章节体系整理，未摘录原文）',
    enabled: true
  },
  {
    code: 'programming',
    name: '程序设计基础（C 语言）',
    stage: '大学 / 考研',
    category: 'University',
    kpCount: 38,
    chunkCount: 230,
    edgeCount: 46,
    hasMathFormula: false,
    description: '程序设计基础（大学）：C 语言语法、控制结构、函数、数组、指针、结构体、文件与调试。',
    sourceLicense: '自建原创（依据公开教学大纲与经典教材章节体系整理，未摘录原文）',
    enabled: true
  },
  // 高中（9 门）
  {
    code: 'math_high',
    name: '高中数学',
    stage: '高中',
    category: 'K12',
    kpCount: 271,
    chunkCount: 2439,
    edgeCount: 389,
    hasMathFormula: true,
    description: '高中数学（高中）共 271 个知识点，支持先修图与分片检索。',
    sourceLicense: 'CC BY-NC 4.0（cn-math-taxonomy，比赛阶段署名使用）',
    enabled: true
  },
  {
    code: 'physics_high',
    name: '高中物理',
    stage: '高中',
    category: 'K12',
    kpCount: 177,
    chunkCount: 1651,
    edgeCount: 409,
    hasMathFormula: true,
    description: '高中物理（高中）共 177 个知识点，支持先修图与分片检索。',
    sourceLicense: 'CC BY-NC 4.0（cn-math-taxonomy，比赛阶段署名使用）',
    enabled: true
  },
  {
    code: 'chemistry_high',
    name: '高中化学',
    stage: '高中',
    category: 'K12',
    kpCount: 102,
    chunkCount: 966,
    edgeCount: 180,
    hasMathFormula: true,
    description: '高中化学（高中）共 102 个知识点，支持先修图与分片检索。',
    sourceLicense: 'CC BY-NC 4.0（cn-math-taxonomy，比赛阶段署名使用）',
    enabled: true
  },
  {
    code: 'biology_high',
    name: '高中生物',
    stage: '高中',
    category: 'K12',
    kpCount: 135,
    chunkCount: 1218,
    edgeCount: 222,
    hasMathFormula: false,
    description: '高中生物（高中）共 135 个知识点，支持先修图与分片检索。',
    sourceLicense: 'CC BY-NC 4.0（cn-math-taxonomy，比赛阶段署名使用）',
    enabled: true
  },
  {
    code: 'english_high',
    name: '高中英语',
    stage: '高中',
    category: 'K12',
    kpCount: 259,
    chunkCount: 2331,
    edgeCount: 277,
    hasMathFormula: false,
    description: '高中英语（高中）共 259 个知识点，支持先修图与分片检索。',
    sourceLicense: 'CC BY-NC 4.0（cn-math-taxonomy，比赛阶段署名使用）',
    enabled: true
  },
  {
    code: 'chinese_high',
    name: '高中语文',
    stage: '高中',
    category: 'K12',
    kpCount: 144,
    chunkCount: 1296,
    edgeCount: 183,
    hasMathFormula: false,
    description: '高中语文（高中）共 144 个知识点，支持先修图与分片检索。',
    sourceLicense: 'CC BY-NC 4.0（cn-math-taxonomy，比赛阶段署名使用）',
    enabled: true
  },
  {
    code: 'geography_high',
    name: '高中地理',
    stage: '高中',
    category: 'K12',
    kpCount: 119,
    chunkCount: 1071,
    edgeCount: 190,
    hasMathFormula: false,
    description: '高中地理（高中）共 119 个知识点，支持先修图与分片检索。',
    sourceLicense: 'CC BY-NC 4.0（cn-math-taxonomy，比赛阶段署名使用）',
    enabled: true
  },
  {
    code: 'history_high',
    name: '高中历史',
    stage: '高中',
    category: 'K12',
    kpCount: 120,
    chunkCount: 1080,
    edgeCount: 204,
    hasMathFormula: false,
    description: '高中历史（高中）共 120 个知识点，支持先修图与分片检索。',
    sourceLicense: 'CC BY-NC 4.0（cn-math-taxonomy，比赛阶段署名使用）',
    enabled: true
  },
  {
    code: 'politics_high',
    name: '高中思想政治',
    stage: '高中',
    category: 'K12',
    kpCount: 153,
    chunkCount: 1377,
    edgeCount: 242,
    hasMathFormula: false,
    description: '高中思想政治（高中）共 153 个知识点，支持先修图与分片检索。',
    sourceLicense: 'CC BY-NC 4.0（cn-math-taxonomy，比赛阶段署名使用）',
    enabled: true
  },
  // 初中（9 门）
  {
    code: 'math_junior',
    name: '初中数学',
    stage: '初中',
    category: 'K12',
    kpCount: 315,
    chunkCount: 2897,
    edgeCount: 563,
    hasMathFormula: true,
    description: '初中数学（初中）共 315 个知识点，支持先修图与分片检索。',
    sourceLicense: 'CC BY-NC 4.0（cn-math-taxonomy，比赛阶段署名使用）',
    enabled: true
  },
  {
    code: 'physics_junior',
    name: '初中物理',
    stage: '初中',
    category: 'K12',
    kpCount: 92,
    chunkCount: 890,
    edgeCount: 123,
    hasMathFormula: true,
    description: '初中物理（初中）共 92 个知识点，支持先修图与分片检索。',
    sourceLicense: 'CC BY-NC 4.0（cn-math-taxonomy，比赛阶段署名使用）',
    enabled: true
  },
  {
    code: 'chemistry_junior',
    name: '初中化学',
    stage: '初中',
    category: 'K12',
    kpCount: 45,
    chunkCount: 408,
    edgeCount: 80,
    hasMathFormula: true,
    description: '初中化学（初中）共 45 个知识点，支持先修图与分片检索。',
    sourceLicense: 'CC BY-NC 4.0（cn-math-taxonomy，比赛阶段署名使用）',
    enabled: true
  },
  {
    code: 'biology_junior',
    name: '初中生物',
    stage: '初中',
    category: 'K12',
    kpCount: 66,
    chunkCount: 595,
    edgeCount: 89,
    hasMathFormula: false,
    description: '初中生物（初中）共 66 个知识点，支持先修图与分片检索。',
    sourceLicense: 'CC BY-NC 4.0（cn-math-taxonomy，比赛阶段署名使用）',
    enabled: true
  },
  {
    code: 'english_junior',
    name: '初中英语',
    stage: '初中',
    category: 'K12',
    kpCount: 257,
    chunkCount: 2313,
    edgeCount: 332,
    hasMathFormula: false,
    description: '初中英语（初中）共 257 个知识点，支持先修图与分片检索。',
    sourceLicense: 'CC BY-NC 4.0（cn-math-taxonomy，比赛阶段署名使用）',
    enabled: true
  },
  {
    code: 'chinese_junior',
    name: '初中语文',
    stage: '初中',
    category: 'K12',
    kpCount: 189,
    chunkCount: 1701,
    edgeCount: 224,
    hasMathFormula: false,
    description: '初中语文（初中）共 189 个知识点，支持先修图与分片检索。',
    sourceLicense: 'CC BY-NC 4.0（cn-math-taxonomy，比赛阶段署名使用）',
    enabled: true
  },
  {
    code: 'geography_junior',
    name: '初中地理',
    stage: '初中',
    category: 'K12',
    kpCount: 59,
    chunkCount: 531,
    edgeCount: 76,
    hasMathFormula: false,
    description: '初中地理（初中）共 59 个知识点，支持先修图与分片检索。',
    sourceLicense: 'CC BY-NC 4.0（cn-math-taxonomy，比赛阶段署名使用）',
    enabled: true
  },
  {
    code: 'history_junior',
    name: '初中历史',
    stage: '初中',
    category: 'K12',
    kpCount: 134,
    chunkCount: 1206,
    edgeCount: 213,
    hasMathFormula: false,
    description: '初中历史（初中）共 134 个知识点，支持先修图与分片检索。',
    sourceLicense: 'CC BY-NC 4.0（cn-math-taxonomy，比赛阶段署名使用）',
    enabled: true
  },
  {
    code: 'morality_junior',
    name: '初中道德与法治',
    stage: '初中',
    category: 'K12',
    kpCount: 110,
    chunkCount: 990,
    edgeCount: 101,
    hasMathFormula: false,
    description: '初中道德与法治（初中）共 110 个知识点，支持先修图与分片检索。',
    sourceLicense: 'CC BY-NC 4.0（cn-math-taxonomy，比赛阶段署名使用）',
    enabled: true
  },
  // 小学（5 门）
  {
    code: 'math_primary',
    name: '小学数学',
    stage: '小学',
    category: 'K12',
    kpCount: 294,
    chunkCount: 2708,
    edgeCount: 478,
    hasMathFormula: true,
    description: '小学数学（小学）共 294 个知识点，支持先修图与分片检索。',
    sourceLicense: 'CC BY-NC 4.0（cn-math-taxonomy，比赛阶段署名使用）',
    enabled: true
  },
  {
    code: 'chinese_primary',
    name: '小学语文',
    stage: '小学',
    category: 'K12',
    kpCount: 494,
    chunkCount: 4446,
    edgeCount: 656,
    hasMathFormula: false,
    description: '小学语文（小学）共 494 个知识点，支持先修图与分片检索。',
    sourceLicense: 'CC BY-NC 4.0（cn-math-taxonomy，比赛阶段署名使用）',
    enabled: true
  },
  {
    code: 'english_primary',
    name: '小学英语',
    stage: '小学',
    category: 'K12',
    kpCount: 275,
    chunkCount: 2475,
    edgeCount: 368,
    hasMathFormula: false,
    description: '小学英语（小学）共 275 个知识点，支持先修图与分片检索。',
    sourceLicense: 'CC BY-NC 4.0（cn-math-taxonomy，比赛阶段署名使用）',
    enabled: true
  },
  {
    code: 'science_primary',
    name: '小学科学',
    stage: '小学',
    category: 'K12',
    kpCount: 262,
    chunkCount: 2358,
    edgeCount: 329,
    hasMathFormula: false,
    description: '小学科学（小学）共 262 个知识点，支持先修图与分片检索。',
    sourceLicense: 'CC BY-NC 4.0（cn-math-taxonomy，比赛阶段署名使用）',
    enabled: true
  },
  {
    code: 'morality_primary',
    name: '小学道德与法治',
    stage: '小学',
    category: 'K12',
    kpCount: 159,
    chunkCount: 1431,
    edgeCount: 227,
    hasMathFormula: false,
    description: '小学道德与法治（小学）共 159 个知识点，支持先修图与分片检索。',
    sourceLicense: 'CC BY-NC 4.0（cn-math-taxonomy，比赛阶段署名使用）',
    enabled: true
  }
])

const STORAGE_KEY = 'zhiyue_active_subject'
const PACK_CACHE_KEY = 'zhiyue_packs_v3'

export const useSubjectStore = defineStore('subject', () => {
  const packs = ref<SubjectPack[]>(structuredClone(DEFAULT_SUBJECT_PACKS))
  const activeSubject = ref<string>(localStorage.getItem(STORAGE_KEY) || 'all')
  const loadedFromServer = ref(false)

  const activePack = computed<SubjectPack | null>(() => {
    if (activeSubject.value === 'all') return null
    return packs.value.find((p) => p.code === activeSubject.value) || null
  })

  const activeLabel = computed(() => {
    if (activeSubject.value === 'all') return '全学段 · 多学科'
    const p = activePack.value
    return p ? `${p.stage} · ${p.name}` : activeSubject.value
  })

  const groupedPacks = computed(() => {
    const groups = new Map<string, SubjectPack[]>()
    for (const p of packs.value) {
      if (p.enabled === false) continue
      const list = groups.get(p.stage) || []
      list.push(p)
      groups.set(p.stage, list)
    }
    return Array.from(groups.entries()).sort((a, b) => {
      const ia = STAGE_ORDER.indexOf(a[0])
      const ib = STAGE_ORDER.indexOf(b[0])
      return (ia === -1 ? 99 : ia) - (ib === -1 ? 99 : ib)
    })
  })

  function setActiveSubject(code: string) {
    activeSubject.value = code || 'all'
    localStorage.setItem(STORAGE_KEY, activeSubject.value)
  }

  function setPacks(next: SubjectPack[]) {
    if (Array.isArray(next) && next.length > 0) {
      packs.value = sortSubjectPacks(
        next.map((p) => ({
          ...p,
          stage: normalizeStageLabel(p.stage)
        }))
      )
      loadedFromServer.value = true
      try {
        localStorage.setItem(PACK_CACHE_KEY, JSON.stringify(packs.value))
      } catch {
        /* 隐私模式下忽略 */
      }
    }
  }

  try {
    const cached = localStorage.getItem(PACK_CACHE_KEY)
    if (cached) {
      const parsed = JSON.parse(cached)
      if (Array.isArray(parsed) && parsed.length > 0) {
        packs.value = sortSubjectPacks(
          parsed.map((p: SubjectPack) => ({ ...p, stage: normalizeStageLabel(p.stage) }))
        )
      }
    }
  } catch {
    /* 缓存损坏时忽略 */
  }

  function getSubjectName(code?: string): string {
    if (!code) return '多学科研学'
    const found = packs.value.find((p) => p.code === code)
    return found ? found.name : code
  }

  function getStageByCode(code?: string): string {
    if (!code) return '多学段'
    const found = packs.value.find((p) => p.code === code)
    return found ? found.stage : '通用'
  }

  return {
    packs,
    activeSubject,
    activePack,
    activeLabel,
    groupedPacks,
    loadedFromServer,
    setActiveSubject,
    setPacks,
    getSubjectName,
    getStageByCode
  }
})

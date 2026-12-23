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

export const DEFAULT_SUBJECT_PACKS: SubjectPack[] = [
  {
    code: 'college_math',
    name: '高等数学',
    stage: '大学 / 考研',
    category: '大学数学',
    kpCount: 33,
    chunkCount: 225,
    edgeCount: 36,
    hasMathFormula: true,
    description: '极限连续、微积分、微分方程与无穷级数分片知识图谱',
    sourceLicense: '自建原创（公开教学大纲体系）',
    enabled: true
  },
  {
    code: 'linear_algebra',
    name: '线性代数',
    stage: '大学 / 考研',
    category: '大学数学',
    kpCount: 23,
    chunkCount: 157,
    edgeCount: 29,
    hasMathFormula: true,
    description: '行列式、矩阵运算、线性方程组、特征值与二次型先修链',
    sourceLicense: '自建原创（公开教学大纲体系）',
    enabled: true
  },
  {
    code: 'probability_stats',
    name: '概率论与数理统计',
    stage: '大学 / 考研',
    category: '大学数学',
    kpCount: 32,
    chunkCount: 220,
    edgeCount: 39,
    hasMathFormula: true,
    description: '随机变量、极限定理、参数估计与假设检验（t/χ²/F 检验）',
    sourceLicense: '自建原创（公开教学大纲与开源课程笔记体系）',
    enabled: true
  },
  {
    code: 'discrete_math',
    name: '离散数学',
    stage: '大学 / 考研',
    category: '计算机专业课',
    kpCount: 27,
    chunkCount: 175,
    edgeCount: 30,
    hasMathFormula: true,
    description: '数理逻辑、集合与二元关系、图论与树、代数系统与组合计数',
    sourceLicense: '自建原创（公开教学大纲与开源课程笔记体系）',
    enabled: true
  },
  {
    code: 'database_systems',
    name: '数据库系统原理',
    stage: '大学 / 考研',
    category: '计算机专业课',
    kpCount: 17,
    chunkCount: 102,
    edgeCount: 17,
    hasMathFormula: true,
    description: '关系代数、SQL 与窗口函数、1NF–BCNF 范式、B+ 树、ACID 与 MVCC',
    sourceLicense: '自建原创（公开教学大纲与开源课程笔记体系）',
    enabled: true
  },
  {
    code: 'software_engineering',
    name: '软件工程',
    stage: '大学 / 考研',
    category: '计算机专业课',
    kpCount: 17,
    chunkCount: 103,
    edgeCount: 17,
    hasMathFormula: false,
    description: '过程模型与敏捷、UML 建模、软件架构与设计模式、白盒/黑盒测试与 DevOps',
    sourceLicense: '自建原创（公开教学大纲与 SWEBOK 体系）',
    enabled: true
  },
  {
    code: 'cs_408',
    name: '计算机专业基础 408',
    stage: '大学 / 考研',
    category: '计算机专业课',
    kpCount: 96,
    chunkCount: 576,
    edgeCount: 114,
    hasMathFormula: true,
    description: '数据结构、计算机组成原理、操作系统、计算机网络四科跨科先修图谱',
    sourceLicense: 'Apache-2.0（自建原创）',
    enabled: true
  },
  {
    code: 'programming',
    name: '程序设计基础（C 语言）',
    stage: '大学 / 考研',
    category: '程序设计基础',
    kpCount: 38,
    chunkCount: 230,
    edgeCount: 46,
    hasMathFormula: false,
    description: '指针内存模型、数组结构体、文件操作与常见编译/运行错误归因',
    sourceLicense: 'Apache-2.0',
    enabled: true
  },
  {
    code: 'college_physics',
    name: '大学物理',
    stage: '大学 / 考研',
    category: '大学理工基础',
    kpCount: 45,
    chunkCount: 310,
    edgeCount: 38,
    hasMathFormula: true,
    description: '质点力学、刚体、电磁学、波动光学与热力学公式溯源',
    sourceLicense: '自建原创（公开教学大纲体系）',
    enabled: true
  },
  {
    code: 'digital_circuit',
    name: '数字电子技术',
    stage: '大学 / 考研',
    category: '电子信息核心',
    kpCount: 45,
    chunkCount: 283,
    edgeCount: 62,
    hasMathFormula: true,
    description: '逻辑代数、组合/时序逻辑电路、触发器与状态机先修链',
    sourceLicense: '自建原创（公开教学大纲体系）',
    enabled: true
  },
  {
    code: 'analog_circuit',
    name: '模拟电子技术',
    stage: '大学 / 考研',
    category: '电子信息核心',
    kpCount: 45,
    chunkCount: 289,
    edgeCount: 51,
    hasMathFormula: true,
    description: '半导体器件、放大电路、负反馈、集成运放与直流电源',
    sourceLicense: '自建原创（公开教学大纲体系）',
    enabled: true
  },
  {
    code: 'math_high',
    name: '高中数学',
    stage: '高中',
    category: '理科核心',
    kpCount: 271,
    chunkCount: 2439,
    edgeCount: 389,
    hasMathFormula: true,
    description: '必修 + 选必全册 14 大模块，支持跨学段回溯初中数学先修根因',
    sourceLicense: 'CC BY-NC 4.0 (cn-math-taxonomy)',
    enabled: true
  },
  {
    code: 'physics_high',
    name: '高中物理',
    stage: '高中',
    category: '理科核心',
    kpCount: 344,
    chunkCount: 3096,
    edgeCount: 492,
    hasMathFormula: true,
    description: '力学、电磁学、热学、光学与近代物理全模块图谱',
    sourceLicense: 'CC BY-NC 4.0',
    enabled: true
  },
  {
    code: 'math_junior',
    name: '初中数学',
    stage: '初中',
    category: '理科核心',
    kpCount: 235,
    chunkCount: 2115,
    edgeCount: 320,
    hasMathFormula: true,
    description: '数与代数、平面几何、函数与统计基础，供高学段跨段先修回溯',
    sourceLicense: 'CC BY-NC 4.0',
    enabled: true
  }
]

const STORAGE_KEY = 'zhiyue_active_subject'
const PACK_CACHE_KEY = 'zhiyue_packs_v2'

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
    const order = ['大学 / 考研', '高中', '初中', '小学']
    const groups = new Map<string, SubjectPack[]>()
    for (const p of packs.value) {
      if (p.enabled === false) continue
      const list = groups.get(p.stage) || []
      list.push(p)
      groups.set(p.stage, list)
    }
    return Array.from(groups.entries()).sort((a, b) => {
      const ia = order.indexOf(a[0])
      const ib = order.indexOf(b[0])
      return (ia === -1 ? 99 : ia) - (ib === -1 ? 99 : ib)
    })
  })

  function setActiveSubject(code: string) {
    activeSubject.value = code || 'all'
    localStorage.setItem(STORAGE_KEY, activeSubject.value)
  }

  function setPacks(next: SubjectPack[]) {
    if (Array.isArray(next) && next.length > 0) {
      packs.value = next.map((p) => ({
        ...p,
        stage: normalizeStageLabel(p.stage)
      }))
      loadedFromServer.value = true
      try {
        localStorage.setItem(PACK_CACHE_KEY, JSON.stringify(packs.value))
      } catch {
        /* 隐私模式下忽略 */
      }
    }
  }

  // 先吃一次本地缓存：后端不可达 / 未登录时也不会退回只含 7 个包的内置兜底清单
  try {
    const cached = localStorage.getItem(PACK_CACHE_KEY)
    if (cached) {
      const parsed = JSON.parse(cached)
      if (Array.isArray(parsed) && parsed.length > 0) {
        packs.value = parsed.map((p: SubjectPack) => ({ ...p, stage: normalizeStageLabel(p.stage) }))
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

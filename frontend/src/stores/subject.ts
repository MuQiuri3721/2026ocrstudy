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
    code: 'math_junior',
    name: '初中数学',
    stage: '初中',
    category: '理科核心',
    kpCount: 315,
    chunkCount: 2897,
    edgeCount: 563,
    hasMathFormula: true,
    description: '七至九年级代数、平面几何与函数基础体系，衔接高中先修图谱',
    sourceLicense: 'CC BY-NC 4.0 (cn-math-taxonomy)',
    enabled: true
  },
  {
    code: 'physics_high',
    name: '高中物理',
    stage: '高中',
    category: '理科核心',
    kpCount: 177,
    chunkCount: 1651,
    edgeCount: 409,
    hasMathFormula: true,
    description: '力学、能量动量、电磁场与近代物理公式推演及受力分析归因',
    sourceLicense: 'CC BY-NC 4.0 (cn-math-taxonomy)',
    enabled: true
  },
  {
    code: 'chemistry_high',
    name: '高中化学',
    stage: '高中',
    category: '理科核心',
    kpCount: 102,
    chunkCount: 966,
    edgeCount: 180,
    hasMathFormula: true,
    description: '反应原理、电化学、有机合成与物质结构方程式及易错辨析',
    sourceLicense: 'CC BY-NC 4.0 (cn-math-taxonomy)',
    enabled: true
  },
  {
    code: 'english_high',
    name: '高中英语',
    stage: '高中',
    category: '语言与阅读',
    kpCount: 259,
    chunkCount: 2331,
    edgeCount: 277,
    hasMathFormula: false,
    description: '长难句语法、非谓语从句、阅读理解逻辑与 FSRS 高频易错巩固',
    sourceLicense: 'CC BY-NC 4.0 (cn-math-taxonomy)',
    enabled: true
  },
  {
    code: 'chinese_high',
    name: '高中语文',
    stage: '高中',
    category: '人文与阅读',
    kpCount: 144,
    chunkCount: 1296,
    edgeCount: 183,
    hasMathFormula: false,
    description: '文言实虚词、诗歌鉴赏与现代文论证结构卡片溯源诊断',
    sourceLicense: 'CC BY-NC 4.0 (cn-math-taxonomy)',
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
    code: 'college_math',
    name: '高等数学',
    stage: '大学 / 考研',
    category: '大学数学',
    kpCount: 120,
    chunkCount: 1080,
    edgeCount: 165,
    hasMathFormula: true,
    description: '极限连续、微积分、微分方程与无穷级数分片知识图谱',
    sourceLicense: 'CC BY-NC 4.0',
    enabled: true
  },
  {
    code: 'college_physics',
    name: '大学物理',
    stage: '大学 / 考研',
    category: '大学理工基础',
    kpCount: 98,
    chunkCount: 882,
    edgeCount: 132,
    hasMathFormula: true,
    description: '质点力学、刚体、电磁学、波动光学与热力学公式溯源',
    sourceLicense: 'CC BY-NC 4.0',
    enabled: true
  },
  {
    code: 'digital_circuit',
    name: '数字电子技术',
    stage: '大学 / 考研',
    category: '电子信息核心',
    kpCount: 84,
    chunkCount: 756,
    edgeCount: 118,
    hasMathFormula: true,
    description: '逻辑代数、组合/时序逻辑电路、触发器与状态机先修链',
    sourceLicense: 'CC BY-NC 4.0',
    enabled: true
  },
  {
    code: 'programming',
    name: '程序设计(C)',
    stage: '大学 / 考研',
    category: '程序设计基础',
    kpCount: 76,
    chunkCount: 684,
    edgeCount: 96,
    hasMathFormula: false,
    description: '指针内存模型、数组结构体、文件操作与常见编译/运行错误归因',
    sourceLicense: 'Apache-2.0',
    enabled: true
  }
]

const STORAGE_KEY = 'zhiyue_active_subject'
const PACK_CACHE_KEY = 'zhiyue_packs_v1'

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

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { gsap } from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import {
  ArrowRight,
  BookOpen,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  FileText,
  GitBranch,
  Layers,
  LogIn,
  Menu,
  MessageSquare,
  Monitor,
  ScanLine,
  ShieldAlert,
  ShieldCheck,
  SlidersHorizontal,
  Smartphone,
  Sparkles,
  Tablet,
  X
} from 'lucide-vue-next'
import { api } from '@/api/client'
import { useAuthStore } from '@/stores/auth'
import { useSubjectStore, DEFAULT_SUBJECT_PACKS, normalizeStageLabel } from '@/stores/subject'
import { useCountUp } from '@/composables/useMotion'
import MathText from '@/components/MathText.vue'
import FsrsRetentionChart from '@/components/motion/FsrsRetentionChart.vue'

gsap.registerPlugin(ScrollTrigger)

const router = useRouter()
const auth = useAuthStore()
const subjectStore = useSubjectStore()

const homeRootRef = ref<HTMLElement | null>(null)
const isAuthenticated = computed(() => auth.isAuthenticated)
const mobileMenuOpen = ref(false)

let gsapCtx: gsap.Context | null = null
let introCurtainTween: gsap.core.Tween | null = null
let ringSweepTween: gsap.core.Tween | null = null
let folioAutoTimer: number | null = null
let prefersReducedMotion = false

/* ---------- 流动遥测标尺带 ---------- */
const marqueeItems = [
  'OpenCV 透视矫正',
  '页眉隐私脱敏',
  '双栏智能切题',
  '双候选低置信拦截',
  '知识库 ID 闭合校验',
  '三层先修根因链',
  'FSRS 遗忘曲线排期',
  'Obsidian 双链归档'
]

/* ---------- 多学科真卷标本浏览器（懒加载） ---------- */
interface ExamSpecimen {
  code: string
  name: string
  image: string
  subtitle: string
  detail: string
  badge: string
}
const specimenCatalog: ExamSpecimen[] = [
  {
    code: 'college_math',
    name: '高等数学',
    image: '/samples/college-math-real.png',
    subtitle: '期中真题 · 交换积分次序与偏导',
    detail: 'OCR 93.4% · 红笔批注与双栏公式切题',
    badge: '大学实拍'
  },
  {
    code: 'digital_circuit',
    name: '数字电子技术',
    image: '/samples/digital-circuit-graded.png',
    subtitle: '卡诺图化简与时序逻辑电路卷',
    detail: '红笔批改判分 · 逻辑表达式与状态机溯源',
    badge: '批改真卷'
  },
  {
    code: 'programming',
    name: '程序设计基础 (C 语言)',
    image: '/samples/programming-graded.png',
    subtitle: '指针、结构体与递归追踪真题卷',
    detail: '代码手写区识别 · 边界条件错因定位',
    badge: '批改真卷'
  },
  {
    code: 'physics_high',
    name: '高中物理',
    image: '/samples/physics-graded.png',
    subtitle: '电磁场圆周运动与功能定理诊断卷',
    detail: '受力分析与矢量公式双校验归因',
    badge: '诊断样卷'
  },
  {
    code: 'math_high',
    name: '高中数学',
    image: '/samples/math-high-real.png',
    subtitle: '导数极值与圆锥曲线手写实拍卷',
    detail: '手写步骤切分 · 三层先修薄弱链追踪',
    badge: '手写实拍'
  }
]
const activeSpecimenCode = ref('college_math')
const specimenFlashKey = ref(0)
const activeSpecimen = computed(
  () => specimenCatalog.find((s) => s.code === activeSpecimenCode.value) ?? specimenCatalog[0]
)

function selectSpecimen(code: string) {
  if (activeSpecimenCode.value === code) return
  activeSpecimenCode.value = code
  specimenFlashKey.value += 1
}

/* ---------- 03 重点大卡微 3D 光学倾角 ---------- */
function onCardTiltMove(e: PointerEvent) {
  if (prefersReducedMotion || window.innerWidth < 1024) return
  const el = e.currentTarget as HTMLElement | null
  if (!el) return
  const rect = el.getBoundingClientRect()
  const px = (e.clientX - rect.left) / Math.max(1, rect.width) - 0.5
  const py = (e.clientY - rect.top) / Math.max(1, rect.height) - 0.5
  el.style.setProperty('--mx', `${(e.clientX - rect.left).toFixed(1)}px`)
  el.style.setProperty('--my', `${(e.clientY - rect.top).toFixed(1)}px`)
  el.style.setProperty('--ry', `${(px * 4.8).toFixed(2)}deg`)
  el.style.setProperty('--rx', `${(-py * 4.2).toFixed(2)}deg`)
}

function onCardTiltLeave(e: PointerEvent) {
  const el = e.currentTarget as HTMLElement | null
  if (!el) return
  el.style.setProperty('--rx', '0deg')
  el.style.setProperty('--ry', '0deg')
}

const packsList = computed(() =>
  subjectStore.packs.length ? subjectStore.packs : DEFAULT_SUBJECT_PACKS
)
const totalSubjectCount = computed(() => packsList.value.length)
const totalKpCount = computed(() =>
  packsList.value.reduce((sum, p) => sum + (p.kpCount || 0), 0)
)
const totalCardCount = computed(() =>
  packsList.value.reduce((sum, p) => sum + (p.chunkCount || 0), 0)
)

const statsVisible = ref(false)
const countSubjects = useCountUp(() => (statsVisible.value ? totalSubjectCount.value : 0), 700)
const countKps = useCountUp(() => (statsVisible.value ? totalKpCount.value : 0), 820)
const countCards = useCountUp(() => (statsVisible.value ? totalCardCount.value : 0), 820)

/* ---------- 鼠标光场跟随 ---------- */
function onSpotlightMove(e: PointerEvent) {
  if (prefersReducedMotion) return
  const el = e.currentTarget as HTMLElement | null
  if (!el) return
  const rect = el.getBoundingClientRect()
  el.style.setProperty('--mx', `${(e.clientX - rect.left).toFixed(1)}px`)
  el.style.setProperty('--my', `${(e.clientY - rect.top).toFixed(1)}px`)
}

/* ---------- 首屏真实高数实拍卷交互灯箱 ---------- */
type PaperMode = 'fast' | 'precise'
interface PaperQuestionHotspot {
  id: string
  qidParam: string
  qidLabel: string
  shortTitle: string
  status: 'half' | 'review' | 'correct'
  statusLabel: string
  bbox: { x: number; y: number; w: number; h: number }
  ocrConf: string
  stemTex: string
  answerTex: string
  errorTag: string
  supportSim: number
  advice: string
  citationCode: string
  citationSource: string
  citationBody: string
  prereqChain: Array<{ name: string; mastery: number; isWeak?: boolean }>
  fastNote: string
  preciseNote: string
}

const paperHotspots: PaperQuestionHotspot[] = [
  {
    id: 'q6',
    qidParam: '6',
    qidLabel: '第 6 题',
    shortTitle: '交换积分次序',
    status: 'half',
    statusLabel: '扣 2 分 · 遗漏上限',
    bbox: { x: 1, y: 51.2, w: 95, h: 7.8 },
    ocrConf: '93.4%',
    stemTex:
      '交换积分次序：$I = \\int_{-2}^{0}dx\\int_{0}^{\\frac{2+x}{2}}f(x,y)\\,dy + \\int_{0}^{2}dx\\int_{0}^{\\frac{2-x}{2}}f(x,y)\\,dy$',
    answerTex:
      '$\\int_{0}^{\\;\\;}dy\\int_{2(y-1)}^{2(1-y)}f(x,y)\\,dx$（草图已标顶点 $y=1$，外层积分号漏写上限）',
    errorTag: '表达遗漏 · 语义支撑 0.924',
    supportSim: 0.924,
    advice:
      '原两块 X 型域已正确合并为三角形区域并反解出内层边界，但外层积分号漏抄上限 1；完整结果应补全为 $\\int_0^1 dy\\int_{2(y-1)}^{2(1-y)} f(x,y)\\,dx$。',
    citationCode: 'COLLEGE_MATH-0208',
    citationSource: '高等数学自建知识包 · 二重积分易错卡',
    citationBody:
      '交换积分次序高频丢分点：草图已标出顶点 y=1，誊写外层积分时遗漏上限 1，须逐项核验内外层四处边界。',
    prereqChain: [
      { name: '二元边界反函数求解', mastery: 78 },
      { name: '定积分平面区域表示', mastery: 68 },
      { name: '二重积分与交换积分次序', mastery: 52, isWeak: true }
    ],
    fastNote: '快档 CPU 视觉 3.81s · 本地切题与公式定位',
    preciseNote: '精档逐题 VLM 复核 · 捕捉草图顶点与漏抄上限'
  },
  {
    id: 'q1',
    qidParam: '1',
    qidLabel: '第 1 题',
    shortTitle: '空间向量叉积',
    status: 'review',
    statusLabel: '低置信 · 涂改待核',
    bbox: { x: 1, y: 23.2, w: 86, h: 8.4 },
    ocrConf: '86.1%',
    stemTex: '设 $\\vec{a}=(2,1,-1)$，$\\vec{b}=(1,-1,2)$，求向量积 $\\vec{a}\\times\\vec{b}$。',
    answerTex: '$(1, -5, -3)$（红笔第二分量存在手写涂改，已触发双候选人工校对提示）',
    errorTag: '低置信涂改 · VLM 候选复核',
    supportSim: 0.908,
    advice:
      '三阶行列式展开结果正确；由于纸面“-5”处存在修改叠笔，系统主动标黄转入双候选校对抽屉，避免把误识字符带入下游归因。',
    citationCode: 'COLLEGE_MATH-0182',
    citationSource: '高等数学自建知识包 · 空间解析几何',
    citationBody:
      '向量积按三阶行列式展开，第二分量前带负号；手写涂改或连笔符号置信度低于阈值时应保留原图框交由人眼确认。',
    prereqChain: [
      { name: '三阶行列式展开规则', mastery: 85 },
      { name: '空间直角坐标系分量', mastery: 82 },
      { name: '空间向量数量积与向量积', mastery: 79 }
    ],
    fastNote: '快档检出低置信字符 · 自动标记待复核',
    preciseNote: '精档生成双候选 LaTeX · 一键采纳写回档案'
  },
  {
    id: 'q3',
    qidParam: '3',
    qidLabel: '第 3 题',
    shortTitle: '复合二元偏导',
    status: 'correct',
    statusLabel: '4 / 4 分 · 已掌握',
    bbox: { x: 1, y: 36.2, w: 72, h: 5.6 },
    ocrConf: '95.2%',
    stemTex: '设二元函数 $z = \\arctan\\frac{y}{x}$，求偏导数 $\\frac{\\partial z}{\\partial x}$。',
    answerTex: '$\\frac{\\partial z}{\\partial x} = \\frac{-y}{x^2+y^2}$',
    errorTag: '推导准确 · 引用 100% 闭合',
    supportSim: 0.946,
    advice:
      '固定 y 视作常数并正确应用反正切复合求导链式法则，分母化简规范，本考点掌握度更新为 78% 并拉长 FSRS 复习周期。',
    citationCode: 'COLLEGE_MATH-0191',
    citationSource: '高等数学自建知识包 · 多元函数微分法',
    citationBody:
      '对 x 求偏导时视 y 为常数，复合函数 z=arctan(y/x) 求导得 1/(1+(y/x)^2) · (-y/x^2) = -y/(x^2+y^2)。',
    prereqChain: [
      { name: '反三角函数导数公式', mastery: 91 },
      { name: '一元复合函数链式法则', mastery: 84 },
      { name: '偏导数与全微分', mastery: 78 }
    ],
    fastNote: '快档秒级解析 · 高置信直接归档',
    preciseNote: '精档复核分式书写 · 同步写入掌握度曲线'
  }
]

const activeHotspotId = ref<string>('q6')
const activeMode = ref<PaperMode>('precise')
const citationExpanded = ref(true)
const curtainPos = ref(54)
const isDraggingCurtain = ref(false)
const paperCanvasRef = ref<HTMLElement | null>(null)

const currentHotspot = computed(
  () => paperHotspots.find((h) => h.id === activeHotspotId.value) ?? paperHotspots[0]
)

function cancelIntroCurtain() {
  if (introCurtainTween) {
    introCurtainTween.kill()
    introCurtainTween = null
  }
}

function selectHotspot(id: string) {
  if (activeHotspotId.value === id) return
  activeHotspotId.value = id
  citationExpanded.value = true
}

function setCurtainPreset(val: number) {
  cancelIntroCurtain()
  curtainPos.value = val
}

function updateCurtainFromClientX(clientX: number) {
  const el = paperCanvasRef.value
  if (!el) return
  const rect = el.getBoundingClientRect()
  if (rect.width <= 0) return
  const pct = ((clientX - rect.left) / rect.width) * 100
  curtainPos.value = Math.max(4, Math.min(96, Math.round(pct)))
}

function onCurtainPointerDown(e: PointerEvent) {
  cancelIntroCurtain()
  isDraggingCurtain.value = true
  ;(e.currentTarget as HTMLElement | null)?.setPointerCapture?.(e.pointerId)
  updateCurtainFromClientX(e.clientX)
}

function onCurtainPointerMove(e: PointerEvent) {
  if (!isDraggingCurtain.value) return
  updateCurtainFromClientX(e.clientX)
}

function onCurtainPointerUp() {
  isDraggingCurtain.value = false
}

/* ---------- 学科底座交互（精选 + 索引矩阵） ---------- */
type StageTab = 'university' | 'high' | 'middle' | 'primary' | 'all'
const STAGE_LABEL_MAP: Record<Exclude<StageTab, 'all'>, string> = {
  university: '大学 / 考研',
  high: '高中',
  middle: '初中',
  primary: '小学'
}
const activeStage = ref<StageTab>('university')

const stageTabs = computed<Array<{ id: StageTab; label: string; count: number }>>(() => {
  const list = packsList.value
  return [
    { id: 'university', label: '大学自建原创', count: list.filter((p) => normalizeStageLabel(p.stage) === STAGE_LABEL_MAP.university).length },
    { id: 'high', label: '高中分片', count: list.filter((p) => normalizeStageLabel(p.stage) === STAGE_LABEL_MAP.high).length },
    { id: 'middle', label: '初中分片', count: list.filter((p) => normalizeStageLabel(p.stage) === STAGE_LABEL_MAP.middle).length },
    { id: 'primary', label: '小学分片', count: list.filter((p) => normalizeStageLabel(p.stage) === STAGE_LABEL_MAP.primary).length },
    { id: 'all', label: '全部学科', count: list.length }
  ]
})

const filteredSubjects = computed(() => {
  const list = packsList.value
  if (activeStage.value === 'all') return list
  const targetStage = STAGE_LABEL_MAP[activeStage.value]
  return list.filter((p) => normalizeStageLabel(p.stage) === targetStage)
})

const featuredSubjects = computed(() => filteredSubjects.value.slice(0, 2))
const indexSubjects = computed(() => filteredSubjects.value.slice(2))
const maxStageChunks = computed(() =>
  Math.max(1, ...filteredSubjects.value.map((p) => p.chunkCount || 1))
)

const stageSummary = computed(() => {
  const list = filteredSubjects.value
  const kps = list.reduce((s, p) => s + (p.kpCount || 0), 0)
  const chunks = list.reduce((s, p) => s + (p.chunkCount || 0), 0)
  const edges = list.reduce((s, p) => s + (p.edgeCount || 0), 0)
  return { count: list.length, kps, chunks, edges }
})

watch(activeStage, async () => {
  await nextTick()
  if (prefersReducedMotion || !homeRootRef.value) return
  gsap.fromTo(
    homeRootRef.value.querySelectorAll('.subject-featured-card, .subject-index-item'),
    { y: 12, opacity: 0 },
    {
      y: 0,
      opacity: 1,
      duration: 0.34,
      stagger: 0.024,
      ease: 'power2.out',
      clearProps: 'transform,opacity',
      overwrite: true
    }
  )
  ScrollTrigger.refresh()
})

/* ---------- 01 案头工作台实景 ---------- */
type WorkbenchKey = 'proof' | 'prereq' | 'socratic' | 'fsrs'
const workbenchTabs: Array<{
  key: WorkbenchKey
  roman: string
  title: string
  subtitle: string
  icon: typeof ScanLine
}> = [
  {
    key: 'proof',
    roman: 'I',
    title: '双候选人工校对',
    subtitle: '手写涂改标黄拦截，一键采纳并免 OCR 重算',
    icon: ScanLine
  },
  {
    key: 'prereq',
    roman: 'II',
    title: '三层先修根因链',
    subtitle: '沿知识图谱向上追溯薄弱前置节点',
    icon: GitBranch
  },
  {
    key: 'socratic',
    roman: 'III',
    title: '苏格拉底三阶启发',
    subtitle: '轻提示 / 启发反问 / 深度拆解，附课标原文角标',
    icon: MessageSquare
  },
  {
    key: 'fsrs',
    roman: 'IV',
    title: 'FSRS 复习与外部归档',
    subtitle: '间隔记忆曲线 + 纸质变式卷 / Anki / Obsidian',
    icon: Layers
  }
]

const workbenchTab = ref<WorkbenchKey>('proof')
const folioPaused = ref(false)
const folioCycleKey = ref(0)
const WORKBENCH_ORDER: WorkbenchKey[] = ['proof', 'prereq', 'socratic', 'fsrs']

function restartFolioTimer() {
  if (folioAutoTimer) {
    window.clearInterval(folioAutoTimer)
    folioAutoTimer = null
  }
  if (prefersReducedMotion) return
  folioAutoTimer = window.setInterval(() => {
    if (folioPaused.value || document.hidden) return
    const nextIdx = (WORKBENCH_ORDER.indexOf(workbenchTab.value) + 1) % WORKBENCH_ORDER.length
    workbenchTab.value = WORKBENCH_ORDER[nextIdx]
    folioCycleKey.value += 1
  }, 6500)
}

function selectWorkbenchTab(key: WorkbenchKey) {
  workbenchTab.value = key
  folioCycleKey.value += 1
  restartFolioTimer()
}

const dossierCardRef = ref<HTMLElement | null>(null)
const animatedRingDeg = ref(332)

function selectTrustSample(key: TrustSampleKey) {
  if (trustSample.value === key) return
  trustSample.value = key
  const targetDeg = trustSamples[key].ringDeg
  ringSweepTween?.kill()
  if (prefersReducedMotion) {
    animatedRingDeg.value = targetDeg
    return
  }
  const ringProxy = { deg: animatedRingDeg.value }
  ringSweepTween = gsap.to(ringProxy, {
    deg: targetDeg,
    duration: 0.58,
    ease: 'power3.out',
    onUpdate: () => {
      animatedRingDeg.value = Math.round(ringProxy.deg)
    },
    onComplete: () => {
      ringSweepTween = null
    }
  })
  nextTick(() => {
    const card = dossierCardRef.value
    if (!card) return
    const flash = card.querySelector('.dossier-scan-flash')
    if (flash) {
      gsap.fromTo(
        flash,
        { top: '-12%', autoAlpha: 0 },
        {
          top: '104%',
          autoAlpha: 0.85,
          duration: 0.55,
          ease: 'power2.inOut',
          onComplete: () => {
            gsap.set(flash, { autoAlpha: 0 })
          }
        }
      )
    }
    const items = card.querySelectorAll('.dossier-steps li')
    if (items.length) {
      gsap.fromTo(
        items,
        { x: -10, opacity: 0.2 },
        {
          x: 0,
          opacity: 1,
          duration: 0.3,
          stagger: 0.055,
          ease: 'power2.out',
          clearProps: 'transform,opacity',
          overwrite: true
        }
      )
    }
  })
}
const selectedCandidate = ref<'A' | 'B'>('A')
const candidateAdopted = ref(false)

function chooseCandidate(choice: 'A' | 'B') {
  selectedCandidate.value = choice
  candidateAdopted.value = false
}

const prereqNodes = [
  {
    layer: '底层基础',
    name: '定积分几何意义与区间表示',
    mastery: 78,
    weak: false,
    note: '能准确识别 x 轴上下边界与分段区域，基础概念稳固。'
  },
  {
    layer: '中层衔接',
    name: '二元平面区域边界反函数求解',
    mastery: 68,
    weak: false,
    note: 'X 型域转 Y 型域时反解正确，需注意两条斜线交点边界对齐。'
  },
  {
    layer: '当前失分点',
    name: '二重积分交换积分次序',
    mastery: 52,
    weak: true,
    note: '草图已标出顶点 y=1，但外层积分号漏抄上限，建议补练 2 道变式题。'
  }
]
const selectedPrereqIdx = ref(2)

type SocraticTier = 'light' | 'socratic' | 'deep'
const socraticTier = ref<SocraticTier>('socratic')
const socraticCitationOpen = ref(true)
const socraticTierOrder: SocraticTier[] = ['light', 'socratic', 'deep']
const socraticProgressPct = computed(() => {
  const idx = socraticTierOrder.indexOf(socraticTier.value)
  return idx === 0 ? 18 : idx === 1 ? 52 : 100
})
const socraticReplies: Record<SocraticTier, { step: string; label: string; reply: string }> = {
  light: {
    step: '01',
    label: '轻提示',
    reply: '观察你画出的三角形草图：顶点纵坐标已经标出 $y=1$，再检查外层 $\\int_0^{\\;\\;} dy$ 的上限是否补全？'
  },
  socratic: {
    step: '02',
    label: '启发反问',
    reply: '两条内层边界 $x=2(y-1)$ 与 $x=2(1-y)$ 在哪一个 $y$ 值处交汇闭合？把这个交点纵坐标写进外层积分上限再验算一次。'
  },
  deep: {
    step: '03',
    label: '深度拆解',
    reply: '先合并两块 X 型域得三角形区域 $0\\le y\\le 1,\\; 2(y-1)\\le x\\le 2(1-y)$，因此交换次序后完整表达式为 $\\int_0^1 dy\\int_{2(y-1)}^{2(1-y)} f(x,y)\\,dx$。'
  }
}

const fsrsQueuePreview = [
  { subject: '高等数学', topic: '二重积分交换积分次序', interval: '今日待复习 · 1 天后巩固', stability: '42%' },
  { subject: '计算机 408', topic: 'B+ 树分裂与页面置换算法', interval: '2 天后复习 · 稳定度提升', stability: '76%' },
  { subject: '线性代数', topic: '实对称矩阵正交对角化', interval: '5 天后复习 · 已掌握', stability: '88%' }
]

/* ---------- 02 可信归因防线与光学切角核验单 ---------- */
const trustPrinciples = [
  {
    code: 'A',
    title: '页眉与 EXIF 隐私脱敏',
    desc: '上传即剥离设备元数据，自动遮罩试卷页眉姓名、学号与密封线区域。'
  },
  {
    code: 'B',
    title: '低置信手写拦截',
    desc: '涂改、连笔或模糊公式不直接强行作答，自动标黄转入双候选人工校对。'
  },
  {
    code: 'C',
    title: '知识库 ID 闭合校验',
    desc: '每条归因必须命中当前学科分片的真实知识卡片编号，杜绝凭空编造引用。'
  },
  {
    code: 'D',
    title: '语义下界拒答门控',
    desc: '当检索支撑度低于阈值时主动提示补充题目信息，不顺着错误或残缺题干臆造推导。'
  }
]

type TrustSampleKey = 'verified' | 'rejected'
const trustSample = ref<TrustSampleKey>('verified')
const trustSamples: Record<
  TrustSampleKey,
  {
    badge: string
    statusClass: 'is-pass' | 'is-reject'
    ringValue: string
    ringLabel: string
    ringDeg: number
    title: string
    meta: string
    conclusion: string
    steps: Array<{ name: string; detail: string; state: 'ok' | 'guard' }>
  }
> = {
  verified: {
    badge: '引用 100% 闭合 · 准予落盘',
    statusClass: 'is-pass',
    ringValue: '92.4%',
    ringLabel: '语义支撑',
    ringDeg: 332,
    title: '《高等数学 a-2》第 6 题 · 交换积分次序',
    meta: '学科分片：college_math · 命中卡片 [COLLEGE_MATH-0208] · sim 0.924',
    conclusion: '判定为「表达遗漏（外层积分上限漏抄 1）」，已写入错题档案并沿 3 层先修链更新掌握度。',
    steps: [
      { name: '01 图像脱敏', detail: 'EXIF 已清洗，页眉 8% 密封线已遮罩', state: 'ok' },
      { name: '02 视觉切题', detail: 'OCR 93.4%，公式结构完整无需人工改字', state: 'ok' },
      { name: '03 分片检索', detail: '仅检索高等数学分片，召回二重积分易错卡', state: 'ok' },
      { name: '04 双校验门控', detail: 'ID 闭合通过，语义支撑 0.924 高于下界', state: 'ok' },
      { name: '05 档案与复习', detail: '生成先修根因与 2 道同类变式题，加入 FSRS 队列', state: 'ok' }
    ]
  },
  rejected: {
    badge: '低支撑拦截 · 触发主动拒答',
    statusClass: 'is-reject',
    ringValue: '拦截',
    ringLabel: '拒答保护',
    ringDeg: 118,
    title: '手写模糊残卷 · 递推数列求通项',
    meta: '学科分片：math_high · 局部涂改遮挡系数 · 语义支撑不足',
    conclusion: '系统拒绝凭空猜测通项公式，已标黄保留原图切片并提示“请框选或补全系数后重算”。',
    steps: [
      { name: '01 图像脱敏', detail: 'EXIF 已清洗，保留局部手写题区切片', state: 'ok' },
      { name: '02 视觉切题', detail: '检出重涂改低置信符号，生成双候选提示', state: 'guard' },
      { name: '03 分片检索', detail: '当前学科卡片未见足够覆盖度的高置信匹配', state: 'guard' },
      { name: '04 双校验门控', detail: '触发拒答保护：阻断无依据的公式编造输出', state: 'guard' },
      { name: '05 人工闭环', detail: '等待用户选定候选或补拍后免 OCR 直接重算', state: 'ok' }
    ]
  }
}

/* ---------- 04 研学节奏与高频场景 ---------- */
const rhythmSteps = [
  {
    no: '01',
    title: '随手拍卷，自动去隐私',
    desc: '手机拍下纸质试卷或上传扫描 PDF，自动清洗 EXIF、矫正透视并遮罩页眉敏感区。'
  },
  {
    no: '02',
    title: '逐题精读，低置信人工把关',
    desc: '按双栏或单栏切出每道小题；遇到涂改字迹先给双候选校对，不让误识带偏后续分析。'
  },
  {
    no: '03',
    title: '追本溯源，锁定先修断层',
    desc: '结合学科知识卡片点明错因，并沿三层先修链找到真正卡壳的前置概念。'
  },
  {
    no: '04',
    title: '变式巩固，融入长期复习',
    desc: '生成同源变式题与苏格拉底引导对话，自动进入 FSRS 间隔复习并可同步至 Obsidian。'
  }
]

const scenarioCards = [
  {
    tag: '考前冲刺',
    tone: 'cyan',
    title: '期中 / 期末 / 考研真题整卷复盘',
    desc: '一次上传整套试卷，自动聚合整卷高频失分板块与先修断层，考前直接导出可打印的错题变式 PDF。'
  },
  {
    tag: '理工硬核课程',
    tone: 'jade',
    title: '高数、概率论、408 公式推导溯源',
    desc: '告别只看标准答案却不知哪步卡壳的痛点，点开每条结论后的引用角标即可核对课标定义与易错卡。'
  },
  {
    tag: '长期沉淀',
    tone: 'crimson',
    title: 'FSRS 间隔复习 + 双链笔记归档',
    desc: '不用手动抄录错题本，每道错题按遗忘曲线自动排期，也可导出 .apkg 或双向同步至个人 Obsidian 库。'
  }
]

interface FaqItem {
  q: string
  a: string
}

const faqItems: FaqItem[] = [
  {
    q: '支持哪些学科和拍照形式？',
    a: '内置 34 个学科分片（覆盖高数、线代、概率论、离散数学、数据库、软件工程、408、C 语言、大物、数电、模电等 11 门大学核心课及初高中基础先修课），支持手机随拍、双栏长卷扫描与 PDF 上传。'
  },
  {
    q: '手写涂改或公式识别不准怎么办？',
    a: '系统会自动标出低置信字符并生成双候选 LaTeX 供一键核对，确认后免重复识别直接重算归因，不让识别误差传递到下游。'
  },
  {
    q: '如何防止 AI 错因分析胡编或脱离课本？',
    a: '每条诊断结论均经知识卡片检索、编号闭合与语义支撑双重校验，点击引用角标即可展开对应知识点原文核对，支撑不足时主动拒答。'
  },
  {
    q: '错题和笔记可以导出或同步到外部工具吗？',
    a: '支持自动加入 FSRS 每日间隔复习队列，也可一键生成可打印的错题变式 PDF、导出 .apkg 复习包，或增量同步到个人 Obsidian 双链知识库。'
  },
  {
    q: '需要先注册账号才能体验吗？',
    a: '不需要。点击首页「一键离线体验工作台」即可免登录体验完整研学流程；注册个人账号后可解锁云端多模态精读与独立隔离档案。'
  }
]

const openFaqIndex = ref<number | null>(0)

function toggleFaq(idx: number) {
  openFaqIndex.value = openFaqIndex.value === idx ? null : idx
}

function scrollToSection(id: string) {
  mobileMenuOpen.value = false
  document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

function enterDemoMode(targetPath = '/dashboard') {
  mobileMenuOpen.value = false
  auth.enterDemoMode()
  if (targetPath.startsWith('/task/106')) {
    subjectStore.setActiveSubject('college_math')
  }
  router.push(targetPath)
}

function openSubjectDemo(code: string) {
  mobileMenuOpen.value = false
  auth.enterDemoMode()
  subjectStore.setActiveSubject(code)
  router.push('/knowledge')
}

function goAuth(mode: 'login' | 'register' = 'login') {
  mobileMenuOpen.value = false
  if (isAuthenticated.value && !auth.demoMode) {
    router.push('/dashboard')
    return
  }
  router.push(mode === 'register' ? '/login?mode=register' : '/login')
}

function onWindowPointerUp() {
  isDraggingCurtain.value = false
}

function initMotion() {
  const root = homeRootRef.value
  if (!root) return
  prefersReducedMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false
  if (prefersReducedMotion) return

  gsapCtx = gsap.context(() => {
    // 顶部滚动细丝进度条
    gsap.to('.nav-scroll-progress', {
      scaleX: 1,
      ease: 'none',
      scrollTrigger: {
        trigger: root,
        start: 'top top',
        end: 'bottom bottom',
        scrub: 0.15
      }
    })

    // 首屏开场编舞（~1.05s 利落完成，包含光学扫描线 + 卷帘自动演示）
    const heroTl = gsap.timeline({ defaults: { ease: 'power3.out' } })
    heroTl
      .from('.hero-eyebrow', { y: 12, autoAlpha: 0, duration: 0.42, clearProps: 'transform' })
      .from(
        '.hero-line-inner',
        {
          yPercent: 108,
          rotateZ: 0.7,
          duration: 0.74,
          stagger: 0.1,
          ease: 'power4.out',
          clearProps: 'transform'
        },
        0.06
      )
      .from(
        '.hero-desc, .hero-cta-row, .hero-metrics .metric-item',
        {
          y: 16,
          autoAlpha: 0,
          duration: 0.56,
          stagger: 0.07,
          clearProps: 'transform'
        },
        0.24
      )
      .from(
        '.lightbox-card',
        {
          y: 22,
          scale: 0.985,
          autoAlpha: 0,
          duration: 0.72,
          clearProps: 'transform'
        },
        0.16
      )
      .fromTo(
        '.hero-scan-beam',
        { top: '-2%', autoAlpha: 0 },
        {
          top: '100%',
          autoAlpha: 0.92,
          duration: 1.05,
          ease: 'power2.inOut',
          onComplete: () => {
            gsap.to('.hero-scan-beam', { autoAlpha: 0, duration: 0.25 })
          }
        },
        0.38
      )
      .from(
        '.bbox-overlay',
        {
          scale: 0.93,
          autoAlpha: 0,
          duration: 0.38,
          stagger: 0.08,
          clearProps: 'transform'
        },
        0.62
      )

    // 实时卷帘开场轻扫：80 → 54（用户一拖动或点击预设立即中断）
    const curtainProxy = { pos: 80 }
    curtainPos.value = 80
    introCurtainTween = gsap.to(curtainProxy, {
      pos: 54,
      duration: 1.05,
      delay: 0.38,
      ease: 'power2.inOut',
      onUpdate: () => {
        curtainPos.value = Math.round(curtainProxy.pos)
      },
      onComplete: () => {
        introCurtainTween = null
      }
    })

    // 桌面端首屏滚离视差（Scroll Scrub，顶部 scrollY=0 时保持完全清晰 1.0）
    const mm = gsap.matchMedia()
    mm.add('(min-width: 1024px) and (prefers-reduced-motion: no-preference)', () => {
      gsap.fromTo(
        '.hero-copy',
        { y: 0, opacity: 1 },
        {
          y: -34,
          opacity: 0.52,
          ease: 'none',
          scrollTrigger: {
            trigger: '.hero-section',
            start: 'top top',
            end: 'bottom top',
            scrub: 0.45
          }
        }
      )
      gsap.fromTo(
        '.lightbox-card',
        { y: 0 },
        {
          y: 26,
          ease: 'none',
          scrollTrigger: {
            trigger: '.hero-section',
            start: 'top top',
            end: 'bottom top',
            scrub: 0.45
          }
        }
      )
    })

    // 分节滚动显现（once: true，绝不反向隐藏内容）
    root.querySelectorAll('.js-reveal-section').forEach((section) => {
      const targets = section.querySelectorAll('.js-reveal-item')
      if (!targets.length) return
      gsap.from(targets, {
        y: 22,
        autoAlpha: 0,
        duration: 0.62,
        stagger: 0.08,
        ease: 'power3.out',
        clearProps: 'transform',
        scrollTrigger: {
          trigger: section,
          start: 'top 86%',
          once: true
        }
      })
    })

    // 04 节纵轨光学发光进度线（跟随滚动）
    gsap.fromTo(
      '.rhythm-progress-line',
      { scaleY: 0 },
      {
        scaleY: 1,
        ease: 'none',
        scrollTrigger: {
          trigger: '.rhythm-rail',
          start: 'top 74%',
          end: 'bottom 66%',
          scrub: 0.3
        }
      }
    )

    // 收尾聚光舞台微扩展
    gsap.from('.closing-spotlight', {
      scale: 0.9,
      autoAlpha: 0.35,
      duration: 0.85,
      ease: 'power2.out',
      scrollTrigger: {
        trigger: '.closing-band',
        start: 'top 88%',
        once: true
      }
    })
  }, root)
}

let isUnmounted = false

onMounted(async () => {
  statsVisible.value = true
  window.addEventListener('pointerup', onWindowPointerUp)
  await nextTick()
  if (isUnmounted) return
  initMotion()
  restartFolioTimer()
  try {
    const list = await api.listSubjects()
    if (isUnmounted) return
    if (list.length) {
      subjectStore.setPacks(list)
      await nextTick()
      if (!isUnmounted) ScrollTrigger.refresh()
    }
  } catch {
    // fallback to DEFAULT_SUBJECT_PACKS
  }
})

onBeforeUnmount(() => {
  isUnmounted = true
  cancelIntroCurtain()
  ringSweepTween?.kill()
  ringSweepTween = null
  if (folioAutoTimer) {
    window.clearInterval(folioAutoTimer)
    folioAutoTimer = null
  }
  gsapCtx?.revert()
  gsapCtx = null
  window.removeEventListener('pointerup', onWindowPointerUp)
})
</script>

<template>
  <div ref="homeRootRef" class="archival-home archival-surface">
    <!-- 全页光学大气层：聚光锥 + 径向蒙版刻度点阵 + SVG 胶片微粒 -->
    <div class="home-atmo" aria-hidden="true">
      <div class="home-atmo__glow" />
      <div class="home-atmo__grid" />
      <div class="home-atmo__grain" />
    </div>

    <!-- 顶栏：玻璃细线 + 底部滚动进度丝 -->
    <header class="site-nav">
      <div class="nav-shell">
        <router-link to="/" class="nav-brand">
          <span class="nav-seal">知</span>
          <div class="nav-brand-copy">
            <strong>知阅启思</strong>
            <span>多模态课程文档研学平台</span>
          </div>
        </router-link>

        <nav class="nav-links" aria-label="主导航">
          <button type="button" @click="scrollToSection('workbench')">工作台实景</button>
          <button type="button" @click="scrollToSection('trust')">防幻觉核验</button>
          <button type="button" @click="scrollToSection('subjects')">{{ totalSubjectCount }} 学科库</button>
          <button type="button" @click="scrollToSection('faq')">常见问题</button>
        </nav>

        <div class="nav-actions">
          <button type="button" class="nav-btn-ghost" @click="goAuth('login')">
            <LogIn :size="14" />
            <span>{{ isAuthenticated && !auth.demoMode ? '进入工作台' : '登录 / 注册' }}</span>
          </button>
          <button type="button" class="nav-btn-outline" @click="enterDemoMode('/task/106?q=6')">
            <span>离线体验</span>
            <ArrowRight :size="14" />
          </button>
        </div>

        <button
          type="button"
          class="mobile-toggle"
          :aria-expanded="mobileMenuOpen"
          aria-label="切换导航菜单"
          @click="mobileMenuOpen = !mobileMenuOpen"
        >
          <X v-if="mobileMenuOpen" :size="20" />
          <Menu v-else :size="20" />
        </button>
      </div>

      <div v-if="mobileMenuOpen" class="mobile-drawer">
        <button type="button" @click="scrollToSection('workbench')">工作台实景</button>
        <button type="button" @click="scrollToSection('trust')">防幻觉核验</button>
        <button type="button" @click="scrollToSection('subjects')">{{ totalSubjectCount }} 学科库</button>
        <button type="button" @click="scrollToSection('faq')">常见问题</button>
        <div class="mobile-drawer-actions">
          <button type="button" class="nav-btn-ghost" @click="goAuth('login')">登录 / 注册</button>
          <button type="button" class="btn-prussian-sm" @click="enterDemoMode('/task/106?q=6')">
            一键离线体验
          </button>
        </div>
      </div>

      <div class="nav-scroll-progress" aria-hidden="true" />
    </header>

    <!-- 首屏：衬线大标题遮罩开场 + 真实高数卷光学扫描灯箱 -->
    <section class="hero-section spotlight-surface" @pointermove="onSpotlightMove">
      <div class="hero-grid">
        <div class="hero-copy">
          <div class="hero-eyebrow">
            <span class="eyebrow-dot" aria-hidden="true" />
            <span>端云多模态研学工作台 · 实时光学矫正与双校验归因</span>
          </div>

          <h1 class="hero-title">
            <span class="hero-line-mask">
              <span class="hero-line-inner hero-line-lead">把拍下的试卷，</span>
            </span>
            <span class="hero-line-mask">
              <span class="hero-line-inner hero-line-main">
                变成<span class="hero-accent-ink">可溯源的认知档案</span>
              </span>
            </span>
          </h1>

          <p class="hero-desc">
            面向大学生课程试卷与手写笔记的端云研学工作台：拍下纸质试卷后自动完成光学矫正、页眉脱敏与双栏切题，经学科知识卡片双校验定位错因并沿三层先修链溯源，人工校对后直连 FSRS 间隔复习。
          </p>

          <div class="hero-cta-row">
            <button
              type="button"
              class="btn-prussian-lg"
              @click="enterDemoMode('/task/106?q=6')"
            >
              <span class="btn-sheen" aria-hidden="true" />
              <span>一键离线体验工作台</span>
              <ArrowRight :size="16" class="btn-arrow" />
            </button>
            <button type="button" class="btn-paper-lg" @click="goAuth('login')">
              <span>账号登录 / 注册</span>
            </button>
          </div>

          <div class="hero-metrics num-tabular">
            <div class="metric-item">
              <strong>{{ countSubjects }}<em>科</em><i class="metric-slash">/</i>{{ countKps.toLocaleString() }}</strong>
              <span>学科分片与知识点</span>
            </div>
            <div class="metric-item">
              <strong>{{ countCards.toLocaleString() }}</strong>
              <span>可溯源知识卡片</span>
            </div>
            <div class="metric-item">
              <strong>3<em>层</em><i class="metric-slash">/</i>FSRS</strong>
              <span>先修根因与间隔复习</span>
            </div>
          </div>
        </div>

        <!-- 右侧：真实高数实拍卷切角暗房灯箱 -->
        <div class="lightbox-card">
          <span class="optical-crosshair is-tl" aria-hidden="true">+</span>
          <span class="optical-crosshair is-bl" aria-hidden="true">+</span>
          <div class="lightbox-topbar">
            <div class="hotspot-tabs" role="tablist" aria-label="高数实拍样卷题号切换">
              <button
                v-for="item in paperHotspots"
                :key="item.id"
                type="button"
                role="tab"
                :aria-selected="activeHotspotId === item.id"
                class="hotspot-tab"
                :class="{ active: activeHotspotId === item.id }"
                @click="selectHotspot(item.id)"
              >
                <span class="status-dot" :class="`is-${item.status}`" />
                <span>{{ item.qidLabel }}</span>
                <small class="tab-sub">{{ item.shortTitle }}</small>
              </button>
            </div>

            <div class="mode-switch" role="group" aria-label="解析档位切换">
              <button
                type="button"
                :class="{ active: activeMode === 'fast' }"
                @click="activeMode = 'fast'"
              >
                快档
              </button>
              <button
                type="button"
                :class="{ active: activeMode === 'precise' }"
                @click="activeMode = 'precise'"
              >
                精档
              </button>
            </div>
          </div>

          <div class="lightbox-body">
            <!-- 左：实拍扫描卷帘对比画框 + 开场激光扫描线 -->
            <div class="paper-stage">
              <div class="paper-stage-head">
                <span class="paper-label">《高等数学 a-2》实拍扫描</span>
                <div class="curtain-presets">
                  <button type="button" :class="{ active: curtainPos >= 92 }" @click="setCurtainPreset(96)">
                    原图
                  </button>
                  <button
                    type="button"
                    :class="{ active: curtainPos > 10 && curtainPos < 92 }"
                    @click="setCurtainPreset(54)"
                  >
                    对比
                  </button>
                  <button type="button" :class="{ active: curtainPos <= 10 }" @click="setCurtainPreset(4)">
                    扫描
                  </button>
                </div>
              </div>

              <div
                ref="paperCanvasRef"
                class="paper-canvas"
                @pointerdown="onCurtainPointerDown"
                @pointermove="onCurtainPointerMove"
                @pointerup="onCurtainPointerUp"
              >
                <img
                  src="/samples/college-math-real-processed.png"
                  alt="OpenCV 矫正后的高等数学实拍扫描图"
                  class="paper-img"
                  draggable="false"
                />
                <div class="paper-raw-clip" :style="{ clipPath: `inset(0 ${100 - curtainPos}% 0 0)` }">
                  <img
                    src="/samples/college-math-real.png"
                    alt="手机实拍高等数学原图"
                    class="paper-img"
                    draggable="false"
                  />
                </div>

                <div class="hero-scan-beam" aria-hidden="true" />

                <button
                  v-for="spot in paperHotspots"
                  :key="spot.id"
                  type="button"
                  class="bbox-overlay"
                  :class="[`is-${spot.status}`, { active: activeHotspotId === spot.id }]"
                  :style="{
                    left: `${spot.bbox.x}%`,
                    top: `${spot.bbox.y}%`,
                    width: `${spot.bbox.w}%`,
                    height: `${spot.bbox.h}%`
                  }"
                  :aria-label="`定位到${spot.qidLabel}：${spot.shortTitle}`"
                  @pointerdown.stop
                  @click.stop="selectHotspot(spot.id)"
                >
                  <span class="bbox-tag">{{ spot.qidLabel }}</span>
                </button>

                <div class="curtain-handle" :style="{ left: `${curtainPos}%` }">
                  <span class="curtain-knob">
                    <SlidersHorizontal :size="12" />
                  </span>
                </div>

                <span class="corner-badge is-left">实拍原图</span>
                <span class="corner-badge is-right">OpenCV 矫正</span>
              </div>

              <div class="paper-stage-foot num-tabular">
                <span>OCR {{ currentHotspot.ocrConf }} · 拖动卷帘对比原图与矫正图</span>
              </div>
            </div>

            <!-- 右：去外盒的朱批暗房诊断区 -->
            <div class="diagnosis-pane">
              <div class="diag-head">
                <span class="diag-status" :class="`is-${currentHotspot.status}`">
                  {{ currentHotspot.qidLabel }} · {{ currentHotspot.statusLabel }}
                </span>
                <span class="diag-sim num-tabular">
                  <ShieldCheck :size="13" />
                  <span>sim {{ currentHotspot.supportSim.toFixed(3) }} 闭合</span>
                </span>
              </div>

              <div class="diag-stem">
                <MathText :content="currentHotspot.stemTex" />
              </div>

              <div class="diag-answer">
                <span class="diag-answer-label">识别作答</span>
                <MathText :content="currentHotspot.answerTex" />
              </div>

              <div class="diag-advice">
                <MathText :content="currentHotspot.advice" />
              </div>

              <div class="citation-block">
                <button
                  type="button"
                  class="citation-toggle"
                  @click="citationExpanded = !citationExpanded"
                >
                  <span>
                    <strong class="num-tabular">[{{ currentHotspot.citationCode }}]</strong>
                    {{ currentHotspot.citationSource }}
                  </span>
                  <ChevronUp v-if="citationExpanded" :size="14" />
                  <ChevronDown v-else :size="14" />
                </button>
                <p v-if="citationExpanded" class="citation-body">
                  {{ currentHotspot.citationBody }}
                </p>
              </div>

              <div class="prereq-box">
                <div class="prereq-title">
                  <GitBranch :size="13" />
                  <span>三层先修根因回溯</span>
                </div>
                <div
                  v-for="node in currentHotspot.prereqChain"
                  :key="node.name"
                  class="prereq-row"
                >
                  <span class="prereq-name" :class="{ weak: node.isWeak }">{{ node.name }}</span>
                  <div class="prereq-bar">
                    <div
                      class="prereq-fill"
                      :class="{ weak: node.isWeak }"
                      :style="{ width: `${node.mastery}%` }"
                    />
                  </div>
                  <span class="prereq-pct num-tabular">{{ node.mastery }}%</span>
                </div>
              </div>

              <div class="diag-foot">
                <span class="mode-note">
                  {{ activeMode === 'fast' ? currentHotspot.fastNote : currentHotspot.preciseNote }}
                </span>
                <button
                  type="button"
                  class="open-task-link"
                  @click="enterDemoMode(`/task/106?q=${currentHotspot.qidParam}`)"
                >
                  <span>在归因台打开此卷</span>
                  <ExternalLink :size="13" />
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- 首屏衔接：光学能力流动标尺带 -->
    <div class="telemetry-marquee" aria-label="核心处理链路">
      <div class="marquee-track">
        <div v-for="copy in 2" :key="copy" class="marquee-group" :aria-hidden="copy === 2">
          <span v-for="label in marqueeItems" :key="`${copy}-${label}`" class="marquee-item">
            <i class="marquee-cross" aria-hidden="true">+</i>
            <span>{{ label }}</span>
          </span>
        </div>
      </div>
    </div>

    <!-- 节 1：案头工作台实景（细线目录轨 + 可交互图形件舞台） -->
    <section id="workbench" class="editorial-section js-reveal-section">
      <div class="section-shell">
        <div class="section-head js-reveal-item">
          <div class="chapter-heading">
            <span class="chapter-no num-tabular">01</span>
            <h2 class="editorial-h2">案头工作台实景</h2>
          </div>
          <p>点击左侧目录切片，体验真实手写裁剪校对、先修拓扑回溯、阶梯苏格拉底启发与实时 FSRS 留存曲线。</p>
        </div>

        <div
          class="folio-stage js-reveal-item"
          @pointerenter="folioPaused = true"
          @pointerleave="folioPaused = false"
          @focusin="folioPaused = true"
          @focusout="folioPaused = false"
        >
          <div class="folio-rail" role="tablist" aria-label="工作台能力切片">
            <button
              v-for="tab in workbenchTabs"
              :key="tab.key"
              type="button"
              role="tab"
              :aria-selected="workbenchTab === tab.key"
              class="folio-tab"
              :class="{ active: workbenchTab === tab.key }"
              @click="selectWorkbenchTab(tab.key)"
            >
              <span class="folio-roman num-tabular">{{ tab.roman }}</span>
              <div class="folio-tab-copy">
                <strong>{{ tab.title }}</strong>
                <span>{{ tab.subtitle }}</span>
              </div>
              <component :is="tab.icon" :size="16" class="folio-tab-icon" />
              <span
                v-if="workbenchTab === tab.key"
                :key="folioCycleKey"
                class="folio-auto-bar"
                :class="{ paused: folioPaused }"
                aria-hidden="true"
              />
            </button>
          </div>

          <div class="folio-panel spotlight-surface" @pointermove="onSpotlightMove">
            <span class="optical-crosshair is-tl" aria-hidden="true">+</span>
            <Transition name="folio-fade" mode="out-in">
              <!-- I. 双候选人工校对（附真实高数卷第 1 题手写裁剪图） -->
              <div v-if="workbenchTab === 'proof'" key="proof" class="folio-view">
                <div class="folio-view-head">
                  <div>
                    <span class="folio-badge is-warn">低置信手写涂改 · 已拦截</span>
                    <h3>第 1 题空间向量积：双候选公式核对</h3>
                  </div>
                  <button type="button" class="open-task-link" @click="enterDemoMode('/task/106?q=1')">
                    <span>打开试卷归因台</span>
                    <ExternalLink :size="13" />
                  </button>
                </div>

                <!-- 真实原卷手写红笔第 1 题裁剪样本（独立深色底栏，零文字打架） -->
                <div class="proof-crop-frame">
                  <div class="proof-crop-stage">
                    <img
                      src="/samples/college-math-real.png"
                      alt="高等数学实拍卷第 1 题手写涂改区域局部裁剪"
                      class="proof-crop-img"
                      draggable="false"
                    />
                    <div class="proof-reticle" aria-hidden="true">
                      <span class="proof-reticle__tag num-tabular">涂改低置信区 · 86.1%</span>
                    </div>
                  </div>
                  <div class="proof-crop-bar">
                    <span class="proof-crop-dot" aria-hidden="true" />
                    <span>实拍切片 · 红笔第二分量叠笔触发双候选拦截</span>
                  </div>
                </div>

                <div class="cand-grid">
                  <button
                    type="button"
                    class="cand-card"
                    :class="{ selected: selectedCandidate === 'A' }"
                    @click="chooseCandidate('A')"
                  >
                    <div class="cand-top">
                      <strong>候选 A · 视觉精档推荐</strong>
                      <span>置信 86.1%</span>
                    </div>
                    <div class="cand-math">
                      <MathText content="$\vec{a}\times\vec{b} = (1, -5, -3)$" />
                    </div>
                  </button>
                  <button
                    type="button"
                    class="cand-card"
                    :class="{ selected: selectedCandidate === 'B' }"
                    @click="chooseCandidate('B')"
                  >
                    <div class="cand-top">
                      <strong>候选 B · 原始连笔识别</strong>
                      <span>置信 61.4%</span>
                    </div>
                    <div class="cand-math">
                      <MathText content="$\vec{a}\times\vec{b} = (1, -3, -3)$" />
                    </div>
                  </button>
                </div>

                <div class="folio-action-row">
                  <button type="button" class="btn-prussian-sm" @click="candidateAdopted = true">
                    <span>{{ candidateAdopted ? `已采纳候选 ${selectedCandidate} 并触发免 OCR 重算` : `采纳候选 ${selectedCandidate} 并重算归因` }}</span>
                  </button>
                  <span class="folio-hint">人工校对记录会同步写回档案，不覆盖原始扫描图。</span>
                </div>
              </div>

              <!-- II. 三层先修根因链（SVG 动态流向拓扑图） -->
              <div v-else-if="workbenchTab === 'prereq'" key="prereq" class="folio-view">
                <div class="folio-view-head">
                  <div>
                    <span class="folio-badge">3 层先修图谱回溯</span>
                    <h3>不只指出这题错了，还沿先修链找到卡壳的前置概念</h3>
                  </div>
                  <button type="button" class="open-task-link" @click="enterDemoMode('/knowledge')">
                    <span>浏览双链知识库</span>
                    <ExternalLink :size="13" />
                  </button>
                </div>

                <div class="topo-stage">
                  <div class="topo-track" aria-hidden="true">
                    <svg class="topo-links" viewBox="0 0 600 44" preserveAspectRatio="none">
                      <defs>
                        <linearGradient id="topoGrad1" gradientUnits="userSpaceOnUse" x1="100" y1="22" x2="300" y2="22">
                          <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.35" />
                          <stop offset="100%" stop-color="#38bdf8" stop-opacity="0.95" />
                        </linearGradient>
                        <linearGradient id="topoGrad2" gradientUnits="userSpaceOnUse" x1="300" y1="22" x2="500" y2="22">
                          <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.85" />
                          <stop offset="100%" stop-color="#f43f5e" stop-opacity="0.95" />
                        </linearGradient>
                      </defs>
                      <path d="M 100 22 Q 200 7, 300 22" stroke="url(#topoGrad1)" stroke-width="2" fill="none" vector-effect="non-scaling-stroke" class="topo-flow-path" />
                      <path d="M 300 22 Q 400 37, 500 22" stroke="url(#topoGrad2)" stroke-width="2" fill="none" vector-effect="non-scaling-stroke" class="topo-flow-path" />
                    </svg>
                    <span class="topo-node-dot is-cyan" style="left: 16.666%" />
                    <span class="topo-node-dot is-cyan" style="left: 50%" />
                    <span class="topo-node-dot is-crimson" style="left: 83.333%" />
                  </div>

                  <div class="prereq-chain-interactive">
                    <button
                      v-for="(node, idx) in prereqNodes"
                      :key="node.name"
                      type="button"
                      class="chain-node"
                      :class="{ active: selectedPrereqIdx === idx, weak: node.weak }"
                      @click="selectedPrereqIdx = idx"
                    >
                      <span class="chain-layer">{{ node.layer }}</span>
                      <strong>{{ node.name }}</strong>
                      <div class="chain-bar">
                        <div class="chain-fill" :class="{ weak: node.weak }" :style="{ width: `${node.mastery}%` }" />
                      </div>
                      <span class="chain-pct num-tabular">掌握度 {{ node.mastery }}%</span>
                    </button>
                  </div>
                </div>

                <div class="chain-note-box">
                  <strong>{{ prereqNodes[selectedPrereqIdx].name }}：</strong>
                  <span>{{ prereqNodes[selectedPrereqIdx].note }}</span>
                </div>
              </div>

              <!-- III. 苏格拉底三阶启发（阶梯轨道 + 对话气泡） -->
              <div v-else-if="workbenchTab === 'socratic'" key="socratic" class="folio-view">
                <div class="folio-view-head">
                  <div>
                    <span class="folio-badge">苏格拉底 3 阶对话</span>
                    <h3>按需要选择提示深度，不直接扔出冰冷答案</h3>
                  </div>
                  <button type="button" class="open-task-link" @click="enterDemoMode('/chat')">
                    <span>体验 AI 学科对话</span>
                    <ExternalLink :size="13" />
                  </button>
                </div>

                <div class="socratic-stepper" role="group" aria-label="辅导深度切换">
                  <div class="stepper-rail" aria-hidden="true">
                    <span class="stepper-fill" :style="{ width: `${socraticProgressPct}%` }" />
                  </div>
                  <button
                    v-for="tier in socraticTierOrder"
                    :key="tier"
                    type="button"
                    class="stepper-node"
                    :class="{ active: socraticTier === tier }"
                    @click="socraticTier = tier"
                  >
                    <span class="stepper-idx num-tabular">{{ socraticReplies[tier].step }}</span>
                    <span>{{ socraticReplies[tier].label }}</span>
                  </button>
                </div>

                <div class="socratic-bubble">
                  <div class="socratic-role">知阅启思导师 · 第 {{ socraticReplies[socraticTier].step }} 阶「{{ socraticReplies[socraticTier].label }}」</div>
                  <div class="socratic-body">
                    <MathText :content="socraticReplies[socraticTier].reply" />
                  </div>
                </div>

                <div class="citation-block">
                  <button
                    type="button"
                    class="citation-toggle"
                    @click="socraticCitationOpen = !socraticCitationOpen"
                  >
                    <span><strong class="num-tabular">[COLLEGE_MATH-0208]</strong> 高等数学自建知识包 · 二重积分易错卡</span>
                    <ChevronUp v-if="socraticCitationOpen" :size="14" />
                    <ChevronDown v-else :size="14" />
                  </button>
                  <p v-if="socraticCitationOpen" class="citation-body">
                    交换积分次序高频丢分点：草图已标出顶点 y=1，誊写外层积分时遗漏上限 1，须逐项核验内外层四处边界。
                  </p>
                </div>
              </div>

              <!-- IV. FSRS 复习（真实可交互 14 日记忆留存曲线） -->
              <div v-else key="fsrs" class="folio-view">
                <div class="folio-view-head">
                  <div>
                    <span class="folio-badge">FSRS 间隔记忆 + 多格式归档</span>
                    <h3>错题自动排期复习，一键生成纸质错题卷与笔记包</h3>
                  </div>
                  <button type="button" class="open-task-link" @click="enterDemoMode('/review')">
                    <span>进入今日复习</span>
                    <ExternalLink :size="13" />
                  </button>
                </div>

                <div class="home-fsrs-chart">
                  <FsrsRetentionChart
                    :stability="1.6"
                    :boosted-stability="4.2"
                    card-key="home-fsrs-preview"
                  />
                </div>

                <div class="fsrs-list">
                  <div v-for="item in fsrsQueuePreview" :key="item.topic" class="fsrs-row">
                    <div>
                      <span class="fsrs-sub">{{ item.subject }}</span>
                      <strong>{{ item.topic }}</strong>
                    </div>
                    <div class="fsrs-right num-tabular">
                      <span>{{ item.interval }}</span>
                      <strong>稳定度 {{ item.stability }}</strong>
                    </div>
                  </div>
                </div>

                <div class="export-pills">
                  <span><FileText :size="13" /> 纸质变式错题卷 PDF</span>
                  <span><Layers :size="13" /> Anki .apkg 牌组导出</span>
                  <span><BookOpen :size="13" /> Obsidian 双链增量同步</span>
                </div>
              </div>
            </Transition>
          </div>
        </div>
      </div>
    </section>

    <!-- 节 2：可信归因防线（开放 2×2 大字原则 + 切角光学环核验单） -->
    <section id="trust" class="editorial-section is-alt js-reveal-section">
      <div class="section-shell">
        <div class="trust-layout">
          <div class="trust-left js-reveal-item">
            <div class="section-head">
              <div class="chapter-heading">
                <span class="chapter-no num-tabular">02</span>
                <h2 class="editorial-h2">可信归因的四道确定性防线</h2>
              </div>
              <p>面对试卷涂改与数学公式，不把模糊字符直接丢给大模型自由发挥，每一步均有前置检查与引用校验。</p>
            </div>

            <div class="principle-grid">
              <article v-for="item in trustPrinciples" :key="item.code" class="principle-item">
                <span class="principle-code num-tabular">{{ item.code }}</span>
                <h3>{{ item.title }}</h3>
                <p>{{ item.desc }}</p>
              </article>
            </div>
          </div>

          <div class="trust-right js-reveal-item">
            <div
              ref="dossierCardRef"
              class="dossier-card spotlight-surface"
              :class="trustSamples[trustSample].statusClass"
              @pointermove="onSpotlightMove"
            >
              <div class="dossier-scan-flash" aria-hidden="true" />
              <div class="dossier-head">
                <div class="dossier-ring-wrap">
                  <div
                    class="optical-ring"
                    :class="trustSamples[trustSample].statusClass"
                    :style="{ '--ring-deg': `${animatedRingDeg}deg` }"
                  >
                    <div class="optical-ring__inner num-tabular">
                      <strong>{{ trustSamples[trustSample].ringValue }}</strong>
                      <span>{{ trustSamples[trustSample].ringLabel }}</span>
                    </div>
                  </div>
                  <div>
                    <span class="dossier-kicker">归因核验单</span>
                    <div class="dossier-status-text" :class="trustSamples[trustSample].statusClass">
                      <ShieldCheck v-if="trustSample === 'verified'" :size="14" />
                      <ShieldAlert v-else :size="14" />
                      <span>{{ trustSamples[trustSample].badge }}</span>
                    </div>
                  </div>
                </div>

                <div class="dossier-switch" role="group" aria-label="核验样本切换">
                  <button
                    type="button"
                    :class="{ active: trustSample === 'verified' }"
                    @click="selectTrustSample('verified')"
                  >
                    高置信闭合
                  </button>
                  <button
                    type="button"
                    :class="{ active: trustSample === 'rejected', 'is-reject': trustSample === 'rejected' }"
                    @click="selectTrustSample('rejected')"
                  >
                    低支撑拒答
                  </button>
                </div>
              </div>

              <div class="dossier-subject">
                <strong>{{ trustSamples[trustSample].title }}</strong>
                <span class="num-tabular">{{ trustSamples[trustSample].meta }}</span>
              </div>

              <ol class="dossier-steps">
                <li v-for="st in trustSamples[trustSample].steps" :key="st.name">
                  <span class="step-dot" :class="st.state" />
                  <div class="step-copy">
                    <strong>{{ st.name }}</strong>
                    <span>{{ st.detail }}</span>
                  </div>
                </li>
              </ol>

              <p class="dossier-conclusion">
                {{ trustSamples[trustSample].conclusion }}
              </p>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- 节 3：34 学科可插拔知识底座（2 重点大卡 + 细线索引矩阵） -->
    <section id="subjects" class="editorial-section js-reveal-section">
      <div class="section-shell">
        <div class="section-head-split js-reveal-item">
          <div>
            <div class="chapter-heading">
              <span class="chapter-no num-tabular">03</span>
              <h2 class="editorial-h2">{{ totalSubjectCount }} 学科可插拔知识底座</h2>
            </div>
            <p>
              内置 {{ totalKpCount.toLocaleString() }} 个知识点与 {{ totalCardCount.toLocaleString() }} 张四类知识卡片，按学科独立分片检索；点击任意学科可直接进入知识库视图。
            </p>
          </div>
          <div class="stage-summary num-tabular">
            <span><strong>{{ stageSummary.count }}</strong> 科</span>
            <i />
            <span><strong>{{ stageSummary.kps.toLocaleString() }}</strong> 知识点</span>
            <i />
            <span><strong>{{ stageSummary.chunks.toLocaleString() }}</strong> 卡片</span>
          </div>
        </div>

        <!-- 多学科真实批改样卷预览条（懒加载，点击才下载其余学科原图） -->
        <div class="specimen-showcase js-reveal-item">
          <div class="specimen-picker" role="tablist" aria-label="多学科真实样卷切换">
            <span class="specimen-picker__label">真实批改样卷</span>
            <button
              v-for="sp in specimenCatalog"
              :key="sp.code"
              type="button"
              role="tab"
              :aria-selected="activeSpecimenCode === sp.code"
              class="specimen-tab"
              :class="{ active: activeSpecimenCode === sp.code }"
              @click="selectSpecimen(sp.code)"
            >
              {{ sp.name }}
            </button>
          </div>
          <div class="specimen-viewport">
            <img
              :key="activeSpecimen.code"
              :src="activeSpecimen.image"
              :alt="`${activeSpecimen.name}真实批改试卷样张`"
              loading="lazy"
              class="specimen-img"
              draggable="false"
            />
            <div :key="specimenFlashKey" class="specimen-scan-line" aria-hidden="true" />
          </div>
          <div class="specimen-meta">
            <span class="specimen-badge">{{ activeSpecimen.badge }}</span>
            <strong>{{ activeSpecimen.name }}</strong>
            <p class="specimen-sub">{{ activeSpecimen.subtitle }}</p>
            <span class="specimen-detail">{{ activeSpecimen.detail }}</span>
            <button type="button" class="open-task-link specimen-link" @click="openSubjectDemo(activeSpecimen.code)">
              <span>打开该学科知识库</span>
              <ArrowRight :size="13" />
            </button>
          </div>
        </div>

        <div class="stage-tabs js-reveal-item" role="tablist" aria-label="学段筛选">
          <button
            v-for="tab in stageTabs"
            :key="tab.id"
            type="button"
            role="tab"
            :aria-selected="activeStage === tab.id"
            :class="{ active: activeStage === tab.id }"
            @click="activeStage = tab.id"
          >
            <span>{{ tab.label }}</span>
            <small class="num-tabular">{{ tab.count }}</small>
          </button>
        </div>

        <!-- 重点双列切角展板（微 3D 光学倾角） -->
        <div v-if="featuredSubjects.length" class="subject-featured-grid">
          <button
            v-for="pack in featuredSubjects"
            :key="pack.code"
            type="button"
            class="subject-featured-card spotlight-surface"
            @pointermove="onCardTiltMove"
            @pointerleave="onCardTiltLeave"
            @click="openSubjectDemo(pack.code)"
          >
            <div class="sub-head">
              <strong>{{ pack.name }}</strong>
              <span class="sub-badge">
                {{ normalizeStageLabel(pack.stage) === '大学 / 考研' ? '大学 · 重点分片' : '核心分片' }}
              </span>
            </div>
            <p class="sub-featured-desc">{{ pack.description }}</p>
            <div class="sub-density-bar" aria-hidden="true">
              <span :style="{ width: `${Math.max(18, Math.round(((pack.chunkCount || 0) / maxStageChunks) * 100))}%` }" />
            </div>
            <div class="sub-foot">
              <div class="sub-stats num-tabular">
                <span>{{ pack.kpCount }} 知识点</span>
                <span>{{ pack.chunkCount }} 卡片</span>
                <span>{{ pack.edgeCount }} 先修边</span>
              </div>
              <span class="sub-enter">进入知识库 <ArrowRight :size="13" class="sub-arrow" /></span>
            </div>
          </button>
        </div>

        <!-- 其余学科：去盒子细线索引矩阵 -->
        <div v-if="indexSubjects.length" class="subject-grid">
          <button
            v-for="pack in indexSubjects"
            :key="pack.code"
            type="button"
            class="subject-index-item"
            @click="openSubjectDemo(pack.code)"
          >
            <div class="sub-head">
              <strong>{{ pack.name }}</strong>
              <ArrowRight :size="13" class="sub-arrow" />
            </div>
            <p class="sub-desc">{{ pack.description }}</p>
            <div class="sub-stats num-tabular">
              <span>{{ pack.kpCount }} 知识点</span>
              <span>{{ pack.chunkCount }} 卡片</span>
            </div>
          </button>
        </div>
      </div>
    </section>

    <!-- 节 4：研学节奏与高频场景（滚动发光纵轨 + 切角场景板） -->
    <section id="rhythm" class="editorial-section is-alt js-reveal-section">
      <div class="section-shell">
        <div class="section-head js-reveal-item">
          <div class="chapter-heading">
            <span class="chapter-no num-tabular">04</span>
            <h2 class="editorial-h2">从随手拍卷到考前复盘的研学节奏</h2>
          </div>
          <p>把原本散落在手机相册、聊天记录和草稿纸里的错题，整理成一条连续可追溯的学习档案。</p>
        </div>

        <div class="rhythm-grid js-reveal-item">
          <ol class="rhythm-rail">
            <div class="rhythm-progress-track" aria-hidden="true">
              <span class="rhythm-progress-line" />
            </div>
            <li v-for="step in rhythmSteps" :key="step.no" class="rhythm-item">
              <span class="rhythm-no num-tabular">{{ step.no }}</span>
              <div class="rhythm-copy">
                <h3>{{ step.title }}</h3>
                <p>{{ step.desc }}</p>
              </div>
            </li>
          </ol>

          <div class="scenario-stack">
            <article
              v-for="card in scenarioCards"
              :key="card.title"
              class="scenario-card"
              :class="`is-${card.tone}`"
            >
              <span class="scenario-tag">{{ card.tag }}</span>
              <h3>{{ card.title }}</h3>
              <p>{{ card.desc }}</p>
            </article>

            <div class="device-strip">
              <div class="device-icons">
                <Monitor :size="18" />
                <Tablet :size="18" />
                <Smartphone :size="18" />
              </div>
              <p>支持桌面端深度校对、平板草稿复盘与手机随拍上传，账号数据多租户隔离。</p>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- 节 5：常见问题（极简细线手风琴） -->
    <section id="faq" class="editorial-section js-reveal-section">
      <div class="section-shell">
        <div class="faq-layout js-reveal-item">
          <aside class="faq-aside">
            <div class="chapter-heading">
              <span class="chapter-no num-tabular">05</span>
              <h2 class="editorial-h2">常见问题</h2>
            </div>
            <p>围绕学科覆盖、手写公式校对、防幻觉引用与免登录体验的常见疑问。</p>
            <div class="faq-quick-box">
              <div class="faq-quick-title">
                <Sparkles :size="14" />
                <span>想直接看看真实界面？</span>
              </div>
              <p>内置高等数学、计算机 408 与高中物理完整样卷数据，无需注册即可打开。</p>
              <button type="button" class="btn-prussian-sm" @click="enterDemoMode('/task/106?q=6')">
                <span>打开真实高数样卷</span>
                <ArrowRight :size="14" />
              </button>
            </div>
          </aside>

          <div class="faq-list">
            <article
              v-for="(item, idx) in faqItems"
              :key="item.q"
              class="faq-item"
              :class="{ open: openFaqIndex === idx }"
            >
              <button
                type="button"
                class="faq-question"
                :aria-expanded="openFaqIndex === idx"
                @click="toggleFaq(idx)"
              >
                <span>{{ item.q }}</span>
                <ChevronDown :size="16" class="faq-chevron" />
              </button>
              <div v-if="openFaqIndex === idx" class="faq-answer">
                <p>{{ item.a }}</p>
              </div>
            </article>
          </div>
        </div>
      </div>
    </section>

    <!-- 收尾舞台：全宽聚光地平线 + 居中衬线大标题 -->
    <section class="closing-band spotlight-surface" @pointermove="onSpotlightMove">
      <div class="closing-spotlight" aria-hidden="true" />
      <div class="closing-stage">
        <span class="closing-eyebrow">开启研学档案</span>
        <h2>把下一张做错的试卷，<br />整理成可溯源的认知档案</h2>
        <p>立即免配置开启离线工作台，或注册个人账号启用云端逐题精读与间隔复习档案。</p>
        <div class="closing-actions">
          <button type="button" class="btn-prussian-lg" @click="enterDemoMode('/task/106?q=6')">
            <span class="btn-sheen" aria-hidden="true" />
            <span>一键离线体验工作台</span>
            <ArrowRight :size="16" class="btn-arrow" />
          </button>
          <button type="button" class="btn-paper-lg" @click="goAuth('register')">
            <span>免费注册个人账号</span>
          </button>
        </div>
      </div>
    </section>

    <footer class="site-footer">
      <div class="footer-shell">
        <div class="footer-col">
          <div class="footer-brand">
            <span class="nav-seal">知</span>
            <span>知阅启思</span>
          </div>
          <p class="footer-about">面向大学生课程试卷与手写笔记的多模态认知诊断与双链间隔复习工作台。</p>
        </div>

        <div class="footer-col">
          <strong>快捷体验入口</strong>
          <div class="footer-links">
            <button type="button" @click="enterDemoMode('/task/106?q=6')">试卷归因工作台</button>
            <button type="button" @click="enterDemoMode('/knowledge')">双链知识库</button>
            <button type="button" @click="enterDemoMode('/chat')">苏格拉底 AI 对话</button>
            <button type="button" @click="enterDemoMode('/review')">FSRS 今日复习</button>
          </div>
        </div>

        <div class="footer-col">
          <strong>核心能力</strong>
          <div class="footer-tags num-tabular">
            <span>{{ totalSubjectCount }} 学科分片</span>
            <span>引用 ID 闭合校验</span>
            <span>三层先修根因</span>
            <span>FSRS + Obsidian</span>
          </div>
        </div>
      </div>
    </footer>
  </div>
</template>

<style scoped>
.archival-home {
  --home-display: "Noto Serif SC", "Source Han Serif SC", "STZhongsong", "Songti SC", "STSong", Georgia, serif;
  position: relative;
  isolation: isolate;
  min-height: 100vh;
  overflow-x: clip;
  background: #0d1522;
  color: var(--ed-ink);
  font-family: var(--font-sans);
}

.archival-home > :not(.home-atmo) {
  position: relative;
  z-index: 1;
}

.archival-home button:focus-visible,
.archival-home a:focus-visible {
  outline: 2px solid var(--ed-prussian);
  outline-offset: 2px;
}

/* ---------- 全页光学大气层：聚光锥 + 蒙版点阵 + 胶片微粒 ---------- */
.home-atmo {
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 0;
  overflow: hidden;
}

.home-atmo__glow {
  position: absolute;
  inset: 0;
  height: 1180px;
  background:
    radial-gradient(62% 52% at 24% 8%, rgba(56, 189, 248, 0.16) 0%, rgba(14, 165, 233, 0.06) 40%, transparent 74%),
    radial-gradient(46% 42% at 78% 12%, rgba(45, 212, 191, 0.1) 0%, transparent 68%),
    radial-gradient(38% 36% at 50% 42%, rgba(244, 63, 94, 0.05) 0%, transparent 70%);
  -webkit-mask-image: linear-gradient(to bottom, #000 0%, #000 58%, transparent 100%);
  mask-image: linear-gradient(to bottom, #000 0%, #000 58%, transparent 100%);
}

.home-atmo__grid {
  position: absolute;
  inset: 0;
  height: 920px;
  background-image: radial-gradient(rgba(148, 163, 184, 0.24) 1px, transparent 1px);
  background-size: 28px 28px;
  -webkit-mask-image: radial-gradient(72% 62% at 30% 18%, #000 0%, rgba(0, 0, 0, 0.35) 58%, transparent 100%);
  mask-image: radial-gradient(72% 62% at 30% 18%, #000 0%, rgba(0, 0, 0, 0.35) 58%, transparent 100%);
}

.home-atmo__grain {
  position: absolute;
  inset: 0;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='180' height='180'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.88' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
  mix-blend-mode: overlay;
  opacity: 0.036;
}

.spotlight-surface {
  position: relative;
}

.spotlight-surface::before {
  content: '';
  position: absolute;
  inset: 0;
  pointer-events: none;
  border-radius: inherit;
  background: radial-gradient(460px circle at var(--mx, 50%) var(--my, 20%), rgba(56, 189, 248, 0.085), transparent 68%);
  opacity: 0;
  transition: opacity 0.28s ease;
}

.spotlight-surface:hover::before {
  opacity: 1;
}

/* ---------- 顶栏 ---------- */
.site-nav {
  position: sticky;
  top: 0;
  z-index: 40;
  background: rgba(11, 18, 30, 0.78);
  backdrop-filter: blur(16px) saturate(140%);
  border-bottom: 1px solid rgba(148, 163, 184, 0.14);
}

.nav-scroll-progress {
  position: absolute;
  left: 0;
  right: 0;
  bottom: -1px;
  height: 2px;
  transform-origin: left center;
  transform: scaleX(0);
  background: linear-gradient(90deg, #38bdf8 0%, #2dd4bf 100%);
  box-shadow: 0 0 12px rgba(56, 189, 248, 0.65);
  pointer-events: none;
}

.nav-shell {
  max-width: 1280px;
  margin: 0 auto;
  padding: 12px 24px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
}

.nav-brand {
  display: inline-flex;
  align-items: center;
  gap: 12px;
  text-decoration: none;
  color: var(--ed-ink);
}

.nav-seal {
  width: 32px;
  height: 32px;
  border-radius: 7px;
  background: linear-gradient(135deg, #2f94ea, #0ea5e9);
  color: #f8fbff;
  font-family: var(--home-display);
  font-weight: 700;
  font-size: 16px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  box-shadow: 0 4px 14px rgba(14, 165, 233, 0.35);
}

.nav-brand-copy {
  display: flex;
  flex-direction: column;
  line-height: 1.2;
}

.nav-brand-copy strong {
  font-size: 15.5px;
  font-weight: 700;
  letter-spacing: 0.02em;
  color: #f1f5f9;
}

.nav-brand-copy span {
  font-size: 11px;
  color: var(--ed-ink-4);
}

.nav-links {
  display: flex;
  align-items: center;
  gap: 26px;
}

.nav-links button {
  border: none;
  background: transparent;
  padding: 4px 0;
  font-size: 13.5px;
  font-weight: 500;
  color: var(--ed-ink-2);
  cursor: pointer;
  white-space: nowrap;
  transition: color 0.16s ease;
}

.nav-links button:hover {
  color: #7dd3fc;
}

.nav-actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

.nav-btn-ghost {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 7px 12px;
  border-radius: 6px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--ed-ink-2);
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
  transition: background-color 0.15s ease, color 0.15s ease;
}

.nav-btn-ghost:hover {
  background: rgba(148, 163, 184, 0.1);
  color: #f1f5f9;
}

.nav-btn-outline {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 7px 15px;
  border-radius: 6px;
  border: 1px solid rgba(56, 189, 248, 0.36);
  background: rgba(14, 165, 233, 0.08);
  color: #bae6fd;
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

.nav-btn-outline:hover {
  border-color: rgba(56, 189, 248, 0.7);
  background: rgba(14, 165, 233, 0.18);
}

.mobile-toggle {
  display: none;
  padding: 8px;
  border-radius: 6px;
  border: 1px solid var(--ed-line-strong);
  background: rgba(15, 24, 38, 0.8);
  color: var(--ed-ink);
  cursor: pointer;
}

.mobile-drawer {
  display: none;
}

/* ---------- 首屏 ---------- */
.hero-section {
  max-width: 1280px;
  margin: 0 auto;
  padding: 46px 24px 68px;
}

.hero-grid {
  display: grid;
  grid-template-columns: minmax(0, 0.88fr) minmax(0, 1.12fr);
  gap: 40px;
  align-items: center;
}

.hero-eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 5px 12px 5px 9px;
  margin-bottom: 20px;
  border-radius: 999px;
  background: rgba(56, 189, 248, 0.08);
  border: 1px solid rgba(56, 189, 248, 0.24);
  font-size: 12px;
  font-weight: 500;
  color: #bae6fd;
  letter-spacing: 0.02em;
}

.eyebrow-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #38bdf8;
  box-shadow: 0 0 0 0 rgba(56, 189, 248, 0.65);
  animation: pulseDot 2.2s ease-out infinite;
}

@keyframes pulseDot {
  0% { box-shadow: 0 0 0 0 rgba(56, 189, 248, 0.65); }
  70% { box-shadow: 0 0 0 8px rgba(56, 189, 248, 0); }
  100% { box-shadow: 0 0 0 0 rgba(56, 189, 248, 0); }
}

.hero-title {
  margin: 0 0 22px;
  font-family: var(--home-display);
  font-size: clamp(36px, 4vw, 54px);
  font-weight: 700;
  line-height: 1.22;
  letter-spacing: -0.025em;
  color: #f8fbff;
}

.hero-line-mask {
  display: block;
  overflow: hidden;
  padding-bottom: 4px;
}

.hero-line-inner {
  display: inline-block;
  will-change: transform;
}

.hero-line-lead {
  font-weight: 400;
  font-size: 0.86em;
  color: rgba(226, 232, 240, 0.72);
  letter-spacing: 0.01em;
}

.hero-line-main {
  font-weight: 700;
  color: #f8fbff;
}

.optical-crosshair {
  position: absolute;
  font-family: var(--font-mono);
  font-size: 13px;
  font-weight: 400;
  line-height: 1;
  color: rgba(125, 211, 252, 0.42);
  pointer-events: none;
  z-index: 3;
  user-select: none;
}

.optical-crosshair.is-tl {
  top: 7px;
  left: 9px;
}

.optical-crosshair.is-bl {
  bottom: 7px;
  left: 9px;
}

/* ---------- 首屏衔接流动遥测标尺带 ---------- */
.telemetry-marquee {
  position: relative;
  overflow: hidden;
  border-top: 1px solid rgba(148, 163, 184, 0.14);
  border-bottom: 1px solid rgba(148, 163, 184, 0.14);
  background: rgba(9, 15, 26, 0.62);
  -webkit-mask-image: linear-gradient(90deg, transparent 0%, #000 8%, #000 92%, transparent 100%);
  mask-image: linear-gradient(90deg, transparent 0%, #000 8%, #000 92%, transparent 100%);
}

.marquee-track {
  display: flex;
  width: max-content;
  animation: marqueeScroll 38s linear infinite;
}

.telemetry-marquee:hover .marquee-track {
  animation-play-state: paused;
}

.marquee-group {
  display: flex;
  align-items: center;
  flex-shrink: 0;
}

.marquee-item {
  display: inline-flex;
  align-items: center;
  gap: 14px;
  padding: 13px 26px;
  font-family: var(--font-mono);
  font-size: 12px;
  letter-spacing: 0.06em;
  color: #8fb0cc;
  white-space: nowrap;
}

.marquee-cross {
  font-style: normal;
  color: rgba(56, 189, 248, 0.55);
  font-size: 11px;
}

@keyframes marqueeScroll {
  from { transform: translateX(0); }
  to { transform: translateX(-50%); }
}

.hero-accent-ink {
  position: relative;
  display: inline-block;
  background: linear-gradient(108deg, #e0f2fe 0%, #7dd3fc 38%, #5eead4 72%, #bae6fd 100%);
  background-size: 220% auto;
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
  animation: inkSheen 7s ease-in-out infinite;
}

.hero-accent-ink::after {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  bottom: 2px;
  height: 2px;
  background: linear-gradient(90deg, rgba(56, 189, 248, 0.8), rgba(45, 212, 191, 0.7), transparent);
  opacity: 0.75;
}

@keyframes inkSheen {
  0%, 100% { background-position: 0% center; }
  50% { background-position: 100% center; }
}

.hero-desc {
  margin: 0 0 28px;
  font-size: 14.5px;
  line-height: 1.78;
  color: #a8bdd4;
  max-width: 492px;
}

.hero-cta-row {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-bottom: 34px;
}

.btn-prussian-lg {
  position: relative;
  overflow: hidden;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  height: 46px;
  padding: 0 22px;
  border: 1px solid rgba(125, 211, 252, 0.35);
  border-radius: 6px;
  background: linear-gradient(135deg, #2589e6 0%, #0ea5e9 100%);
  color: #f8fbff;
  font-size: 14px;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.25),
    0 10px 28px rgba(14, 165, 233, 0.3);
  transition: transform 0.18s ease, box-shadow 0.18s ease, filter 0.18s ease;
}

.btn-prussian-lg:hover {
  transform: translateY(-1px);
  filter: brightness(1.06);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.34),
    0 14px 34px rgba(14, 165, 233, 0.42);
}

.btn-prussian-lg:hover .btn-arrow {
  transform: translateX(3px);
}

.btn-arrow {
  transition: transform 0.18s ease;
}

.btn-sheen {
  position: absolute;
  inset: 0;
  background: linear-gradient(110deg, transparent 20%, rgba(255, 255, 255, 0.26) 50%, transparent 80%);
  transform: translateX(-110%);
  transition: transform 0.65s ease;
  pointer-events: none;
}

.btn-prussian-lg:hover .btn-sheen {
  transform: translateX(110%);
}

.btn-paper-lg {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  height: 46px;
  padding: 0 22px;
  border-radius: 6px;
  border: 1px solid rgba(148, 163, 184, 0.28);
  background: rgba(15, 23, 38, 0.55);
  color: #e2e8f0;
  font-size: 14px;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
  transition: border-color 0.16s ease, background-color 0.16s ease;
}

.btn-paper-lg:hover {
  border-color: rgba(56, 189, 248, 0.55);
  background: rgba(56, 189, 248, 0.08);
}

.btn-prussian-sm {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  height: 36px;
  padding: 0 16px;
  border: 1px solid rgba(125, 211, 252, 0.28);
  border-radius: 5px;
  background: linear-gradient(135deg, #2589e6, #0ea5e9);
  color: #f8fbff;
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
}

.hero-metrics {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  padding-top: 22px;
  border-top: 1px solid rgba(148, 163, 184, 0.18);
}

.metric-item {
  padding-right: 16px;
  border-right: 1px solid rgba(148, 163, 184, 0.12);
}

.metric-item + .metric-item {
  padding-left: 16px;
}

.metric-item:last-child {
  border-right: none;
  padding-right: 0;
}

.metric-item strong {
  display: block;
  font-family: var(--font-mono);
  font-size: clamp(20px, 2.05vw, 27px);
  font-weight: 700;
  letter-spacing: -0.02em;
  color: #f8fbff;
  line-height: 1.1;
}

.metric-item em {
  font-style: normal;
  font-family: var(--font-sans);
  font-size: 13px;
  font-weight: 500;
  color: #93acc6;
  margin-left: 2px;
}

.metric-slash {
  font-style: normal;
  color: rgba(148, 163, 184, 0.4);
  margin: 0 5px;
  font-weight: 400;
}

.metric-item span {
  display: block;
  margin-top: 6px;
  font-size: 12px;
  color: #7d96b0;
}

/* ---------- 光学切角灯箱 ---------- */
.lightbox-card {
  position: relative;
  background:
    radial-gradient(90% 55% at 50% 0%, rgba(56, 189, 248, 0.085) 0%, transparent 65%),
    linear-gradient(180deg, rgba(20, 31, 49, 0.94) 0%, rgba(12, 20, 34, 0.97) 100%);
  border: 1px solid rgba(148, 163, 184, 0.16);
  box-shadow:
    inset 0 1px 0 rgba(226, 232, 240, 0.12),
    0 28px 70px rgba(2, 8, 23, 0.6);
  clip-path: polygon(0 0, calc(100% - 18px) 0, 100% 18px, 100% 100%, 0 100%);
  overflow: hidden;
}

.lightbox-topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 18px;
  background: rgba(9, 15, 26, 0.56);
  border-bottom: 1px solid rgba(148, 163, 184, 0.12);
}

.hotspot-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.hotspot-tab {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 5px 11px;
  border-radius: 4px;
  border: 1px solid rgba(148, 163, 184, 0.16);
  background: rgba(15, 23, 38, 0.5);
  color: var(--ed-ink-2);
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

.hotspot-tab.active {
  background: rgba(56, 189, 248, 0.14);
  border-color: rgba(56, 189, 248, 0.6);
  color: #e0f2fe;
}

.hotspot-tab .tab-sub {
  font-weight: 400;
  color: var(--ed-ink-4);
}

.status-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
}

.status-dot.is-half { background: var(--ed-vermilion); }
.status-dot.is-review { background: var(--ed-amber); }
.status-dot.is-correct { background: var(--ed-celadon); }

.mode-switch {
  display: inline-flex;
  border: 1px solid rgba(148, 163, 184, 0.22);
  border-radius: 4px;
  background: rgba(9, 15, 26, 0.6);
  overflow: hidden;
  flex-shrink: 0;
}

.mode-switch button {
  border: none;
  background: transparent;
  padding: 4px 11px;
  font-size: 12px;
  font-weight: 600;
  color: var(--ed-ink-4);
  cursor: pointer;
}

.mode-switch button.active {
  background: #0ea5e9;
  color: #f8fbff;
}

.lightbox-body {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 18px;
  padding: 16px 18px 18px;
}

.paper-stage-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 8px;
}

.paper-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--ed-ink-2);
}

.curtain-presets {
  display: inline-flex;
  gap: 4px;
}

.curtain-presets button {
  padding: 3px 8px;
  border-radius: 4px;
  border: 1px solid rgba(148, 163, 184, 0.16);
  background: rgba(15, 23, 38, 0.55);
  color: var(--ed-ink-3);
  font-size: 11px;
  cursor: pointer;
}

.curtain-presets button.active {
  border-color: rgba(56, 189, 248, 0.55);
  color: #7dd3fc;
  background: rgba(56, 189, 248, 0.1);
  font-weight: 600;
}

.paper-canvas {
  position: relative;
  border-radius: 6px;
  border: 1px solid rgba(148, 163, 184, 0.24);
  overflow: hidden;
  background: var(--ed-white);
  box-shadow: 0 14px 36px rgba(2, 8, 23, 0.45);
  cursor: ew-resize;
  user-select: none;
  touch-action: none;
}

.paper-img {
  display: block;
  width: 100%;
  height: auto;
}

.paper-raw-clip {
  position: absolute;
  inset: 0;
  pointer-events: none;
}

.hero-scan-beam {
  position: absolute;
  left: 0;
  right: 0;
  top: -2%;
  height: 36px;
  background: linear-gradient(
    to bottom,
    transparent 0%,
    rgba(56, 189, 248, 0.12) 45%,
    rgba(56, 189, 248, 0.88) 92%,
    rgba(224, 242, 254, 0.95) 100%
  );
  box-shadow: 0 2px 16px rgba(56, 189, 248, 0.72);
  pointer-events: none;
  opacity: 0;
  z-index: 4;
}

.bbox-overlay {
  position: absolute;
  border-radius: 3px;
  border: 1.5px solid var(--ed-prussian-border);
  background: var(--ed-prussian-wash);
  cursor: pointer;
  padding: 0;
  z-index: 2;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

.bbox-overlay.is-half {
  border-color: var(--ed-vermilion);
  background: var(--ed-vermilion-wash);
}

.bbox-overlay.is-review {
  border-color: var(--ed-amber);
  background: var(--ed-amber-wash);
}

.bbox-overlay.is-correct {
  border-color: var(--ed-celadon);
  background: var(--ed-celadon-wash);
}

.bbox-overlay.active {
  border-width: 2px;
  box-shadow: 0 0 0 2px rgba(12, 20, 34, 0.88);
}

.bbox-tag {
  position: absolute;
  top: -18px;
  left: 0;
  padding: 0 7px;
  border-radius: 3px;
  background: var(--ed-ink);
  color: var(--ed-on-accent);
  font-size: 10px;
  font-weight: 600;
  line-height: 1.5;
  white-space: nowrap;
}

.bbox-overlay.is-half .bbox-tag { background: var(--ed-vermilion); color: #fff; }
.bbox-overlay.is-review .bbox-tag { background: var(--ed-amber); color: #0e1722; font-weight: 700; }
.bbox-overlay.is-correct .bbox-tag { background: var(--ed-celadon); color: #0e1722; font-weight: 700; }

.curtain-handle {
  position: absolute;
  top: 0;
  bottom: 0;
  width: 2px;
  background: #38bdf8;
  box-shadow: 0 0 12px rgba(56, 189, 248, 0.7);
  transform: translateX(-50%);
  pointer-events: none;
  z-index: 3;
}

.curtain-knob {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: #0f1b2d;
  border: 1.5px solid #38bdf8;
  color: #bae6fd;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 0 12px rgba(56, 189, 248, 0.45);
}

.corner-badge {
  position: absolute;
  bottom: 8px;
  padding: 2px 8px;
  border-radius: 4px;
  background: rgba(10, 16, 28, 0.82);
  color: #f1f5f9;
  font-size: 10.5px;
  pointer-events: none;
  z-index: 3;
}

.corner-badge.is-left { left: 8px; }
.corner-badge.is-right { right: 8px; }

.paper-stage-foot {
  margin-top: 8px;
  font-size: 11px;
  color: var(--ed-ink-4);
}

/* ---------- 右侧去外盒诊断区 ---------- */
.diagnosis-pane {
  display: flex;
  flex-direction: column;
  gap: 11px;
}

.diag-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}

.diag-status {
  padding: 3px 9px;
  border-radius: 3px;
  font-size: 11.5px;
  font-weight: 600;
}

.diag-status.is-half {
  background: var(--ed-vermilion-wash);
  color: var(--ed-vermilion-dark);
  border: 1px solid var(--ed-vermilion-border);
}

.diag-status.is-review {
  background: var(--ed-amber-wash);
  color: var(--ed-amber);
  border: 1px solid var(--ed-amber-border);
}

.diag-status.is-correct {
  background: var(--ed-celadon-wash);
  color: var(--ed-celadon);
  border: 1px solid var(--ed-celadon-border);
}

.diag-sim {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 600;
  color: var(--ed-celadon);
}

.diag-stem {
  padding: 9px 12px;
  background: rgba(6, 11, 20, 0.56);
  border-left: 2px solid rgba(148, 163, 184, 0.34);
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--ed-ink);
}

.diag-answer {
  padding: 8px 12px;
  border-left: 2px solid #38bdf8;
  background: rgba(56, 189, 248, 0.08);
  font-size: 12px;
  line-height: 1.55;
  color: var(--ed-ink-2);
}

.diag-answer-label {
  display: inline-block;
  margin-right: 8px;
  font-weight: 700;
  color: #7dd3fc;
}

.diag-advice {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.65;
  color: var(--ed-ink-2);
}

.citation-block {
  border-left: 2px solid rgba(45, 212, 191, 0.65);
  background: rgba(45, 212, 191, 0.06);
  padding: 8px 12px;
}

.citation-toggle {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  border: none;
  background: transparent;
  padding: 0;
  font-size: 11.5px;
  color: #5eead4;
  text-align: left;
  cursor: pointer;
}

.citation-body {
  margin: 7px 0 0;
  font-size: 12px;
  line-height: 1.55;
  color: var(--ed-ink-2);
}

.prereq-box {
  padding-top: 8px;
  border-top: 1px solid rgba(148, 163, 184, 0.14);
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.prereq-title {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ed-ink-3);
}

.prereq-row {
  display: grid;
  grid-template-columns: 1fr 78px 34px;
  align-items: center;
  gap: 8px;
  font-size: 11.5px;
}

.prereq-name {
  color: var(--ed-ink-2);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.prereq-name.weak {
  color: #fb7185;
  font-weight: 600;
}

.prereq-bar {
  height: 4px;
  border-radius: 99px;
  background: rgba(148, 163, 184, 0.18);
  overflow: hidden;
}

.prereq-fill {
  height: 100%;
  border-radius: 99px;
  background: #38bdf8;
}

.prereq-fill.weak {
  background: #f43f5e;
}

.prereq-pct {
  text-align: right;
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ed-ink-4);
}

.diag-foot {
  margin-top: auto;
  padding-top: 8px;
  border-top: 1px solid rgba(148, 163, 184, 0.14);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}

.mode-note {
  font-size: 11px;
  color: var(--ed-ink-4);
}

.open-task-link {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  border: none;
  background: transparent;
  padding: 0;
  font-size: 12px;
  font-weight: 600;
  color: #7dd3fc;
  white-space: nowrap;
  cursor: pointer;
  transition: color 0.15s ease;
}

.open-task-link:hover {
  color: #f0f9ff;
}

/* ---------- 通用编辑式分节 + 章节编号排版 ---------- */
.editorial-section {
  padding: 84px 24px;
  border-top: 1px solid rgba(148, 163, 184, 0.12);
}

.editorial-section.is-alt {
  background: linear-gradient(180deg, rgba(16, 25, 40, 0.7) 0%, rgba(12, 19, 31, 0.45) 100%);
}

.section-shell {
  max-width: 1280px;
  margin: 0 auto;
}

.chapter-heading {
  display: flex;
  align-items: baseline;
  gap: 14px;
  margin-bottom: 10px;
}

.chapter-no {
  font-family: var(--font-mono);
  font-size: clamp(24px, 2.4vw, 32px);
  font-weight: 700;
  line-height: 1;
  color: rgba(56, 189, 248, 0.55);
  letter-spacing: -0.03em;
  padding-right: 12px;
  border-right: 1px solid rgba(148, 163, 184, 0.24);
}

.editorial-h2 {
  margin: 0;
  font-family: var(--home-display);
  font-size: clamp(24px, 2.6vw, 34px);
  font-weight: 700;
  letter-spacing: -0.02em;
  line-height: 1.24;
  color: #f1f5f9;
}

.section-head p,
.section-head-split p {
  margin: 0 0 32px;
  font-size: 14.5px;
  line-height: 1.7;
  color: #93acc6;
  max-width: 680px;
}

.section-head-split {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 20px;
  flex-wrap: wrap;
}

.stage-summary {
  display: inline-flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 32px;
  padding-bottom: 6px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.2);
  font-size: 12.5px;
  color: #93acc6;
}

.stage-summary strong {
  font-family: var(--font-mono);
  font-size: 16px;
  color: #f1f5f9;
  margin-right: 3px;
}

.stage-summary i {
  width: 1px;
  height: 12px;
  background: rgba(148, 163, 184, 0.25);
}

/* ---------- 01 案头工作台实景 ---------- */
.folio-stage {
  display: grid;
  grid-template-columns: minmax(0, 0.34fr) minmax(0, 0.66fr);
  gap: 32px;
  align-items: stretch;
}

.folio-rail {
  display: flex;
  flex-direction: column;
}

.folio-tab {
  position: relative;
  display: grid;
  grid-template-columns: 28px minmax(0, 1fr) auto;
  align-items: center;
  gap: 12px;
  padding: 18px 14px 18px 16px;
  border: none;
  border-bottom: 1px solid rgba(148, 163, 184, 0.12);
  border-left: 2px solid transparent;
  background: transparent;
  text-align: left;
  cursor: pointer;
  transition: background-color 0.2s ease, border-color 0.2s ease;
}

.folio-tab:first-child {
  border-top: 1px solid rgba(148, 163, 184, 0.12);
}

.folio-tab:hover {
  background: rgba(56, 189, 248, 0.045);
}

.folio-tab.active {
  border-left-color: #38bdf8;
  background: linear-gradient(90deg, rgba(56, 189, 248, 0.12) 0%, transparent 100%);
}

.folio-roman {
  font-family: var(--font-mono);
  font-size: 13.5px;
  font-weight: 700;
  color: rgba(148, 163, 184, 0.65);
}

.folio-tab.active .folio-roman {
  color: #38bdf8;
}

.folio-tab-copy {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.folio-tab-copy strong {
  font-size: 14.5px;
  color: #e2e8f0;
}

.folio-tab-copy span {
  font-size: 12px;
  color: #87a0ba;
  line-height: 1.48;
}

.folio-tab-icon {
  color: rgba(148, 163, 184, 0.5);
}

.folio-tab.active .folio-tab-icon {
  color: #7dd3fc;
}

.folio-auto-bar {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  height: 2px;
  transform-origin: left center;
  background: linear-gradient(90deg, #38bdf8, #2dd4bf);
  animation: folioProgress 6.5s linear forwards;
  pointer-events: none;
}

.folio-auto-bar.paused {
  animation-play-state: paused;
}

@keyframes folioProgress {
  from { transform: scaleX(0); }
  to { transform: scaleX(1); }
}

.folio-panel {
  position: relative;
  padding: 28px 30px;
  background:
    radial-gradient(80% 50% at 50% 0%, rgba(56, 189, 248, 0.07) 0%, transparent 65%),
    linear-gradient(180deg, rgba(18, 28, 45, 0.92) 0%, rgba(11, 18, 30, 0.95) 100%);
  border-top: 1px solid rgba(226, 232, 240, 0.14);
  clip-path: polygon(0 0, calc(100% - 18px) 0, 100% 18px, 100% 100%, 0 100%);
  box-shadow: 0 24px 60px rgba(2, 8, 23, 0.5);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.folio-fade-enter-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
}

.folio-fade-leave-active {
  transition: opacity 0.1s ease, transform 0.1s ease;
}

.folio-fade-enter-from {
  opacity: 0;
  transform: translateY(6px);
}

.folio-fade-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}

.folio-view {
  display: flex;
  flex-direction: column;
  gap: 18px;
  height: 100%;
}

.folio-view-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.folio-view-head h3 {
  margin: 6px 0 0;
  font-family: var(--home-display);
  font-size: 20px;
  font-weight: 700;
  color: #f1f5f9;
}

.folio-badge {
  display: inline-block;
  padding: 2px 9px;
  border-radius: 3px;
  font-size: 11px;
  font-weight: 700;
  background: rgba(56, 189, 248, 0.14);
  color: #7dd3fc;
}

.folio-badge.is-warn {
  background: var(--ed-vermilion-wash);
  color: var(--ed-vermilion-dark);
}

/* Tab I 真实手写第 1 题局部裁剪图 + 独立底栏 */
.proof-crop-frame {
  border-radius: 4px;
  overflow: hidden;
  border: 1px solid rgba(148, 163, 184, 0.2);
  background: rgba(8, 14, 24, 0.92);
}

.proof-crop-stage {
  position: relative;
  overflow: hidden;
  background: #f8fafc;
  height: 112px;
}

.proof-crop-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: 50% 27%;
  filter: contrast(1.04) brightness(0.96);
}

.proof-reticle {
  position: absolute;
  left: 46%;
  top: 22%;
  width: 24%;
  height: 54%;
  border: 1.5px solid #f59e0b;
  background: rgba(245, 158, 11, 0.14);
  box-shadow: 0 0 0 3px rgba(245, 158, 11, 0.16);
  animation: reticlePulse 2.4s ease-in-out infinite;
}

@keyframes reticlePulse {
  0%, 100% { box-shadow: 0 0 0 0 rgba(245, 158, 11, 0.45); }
  50% { box-shadow: 0 0 0 6px rgba(245, 158, 11, 0); }
}

.proof-reticle__tag {
  position: absolute;
  top: -21px;
  left: -1px;
  padding: 2px 7px;
  border-radius: 2px;
  background: #f59e0b;
  color: #0e1722;
  font-size: 10.5px;
  font-weight: 700;
  white-space: nowrap;
}

.proof-crop-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 7px 12px;
  border-top: 1px solid rgba(148, 163, 184, 0.14);
  background: rgba(8, 14, 24, 0.94);
  font-size: 11.5px;
  color: #b7c9dc;
}

.proof-crop-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #f59e0b;
  flex-shrink: 0;
}

.cand-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.cand-card {
  padding: 14px 16px;
  background: rgba(7, 13, 23, 0.56);
  border: none;
  border-left: 2px solid rgba(148, 163, 184, 0.25);
  clip-path: polygon(0 0, calc(100% - 10px) 0, 100% 10px, 100% 100%, 0 100%);
  text-align: left;
  cursor: pointer;
  transition: border-color 0.16s ease, background-color 0.16s ease;
}

.cand-card.selected {
  border-left-color: #38bdf8;
  background: rgba(56, 189, 248, 0.11);
}

.cand-top {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  font-size: 12px;
  margin-bottom: 8px;
}

.cand-top strong { color: #f1f5f9; }
.cand-top span { font-family: var(--font-mono); color: var(--ed-ink-4); }
.cand-math { font-size: 14px; color: #e2e8f0; }

.folio-action-row {
  margin-top: auto;
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}

.folio-hint {
  font-size: 12px;
  color: var(--ed-ink-4);
}

/* Tab II 动态 SVG 拓扑图 */
.topo-stage {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.topo-track {
  position: relative;
  width: 100%;
  height: 44px;
}

.topo-links {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  display: block;
}

.topo-node-dot {
  position: absolute;
  top: 50%;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  transform: translate(-50%, -50%);
}

.topo-node-dot.is-cyan {
  background: #38bdf8;
  box-shadow: 0 0 0 4px rgba(56, 189, 248, 0.18), 0 0 12px rgba(56, 189, 248, 0.7);
}

.topo-node-dot.is-crimson {
  width: 12px;
  height: 12px;
  background: #f43f5e;
  box-shadow: 0 0 0 4px rgba(244, 63, 94, 0.2), 0 0 14px rgba(244, 63, 94, 0.75);
  animation: dotPulseRing 1.9s ease-out infinite;
}

@keyframes dotPulseRing {
  0% { box-shadow: 0 0 0 0 rgba(244, 63, 94, 0.65), 0 0 14px rgba(244, 63, 94, 0.75); }
  75% { box-shadow: 0 0 0 10px rgba(244, 63, 94, 0), 0 0 14px rgba(244, 63, 94, 0.55); }
  100% { box-shadow: 0 0 0 0 rgba(244, 63, 94, 0), 0 0 14px rgba(244, 63, 94, 0.75); }
}

.topo-flow-path {
  stroke-dasharray: 6 6;
  animation: dashFlow 1.4s linear infinite;
}

@keyframes dashFlow {
  to { stroke-dashoffset: -24; }
}

.prereq-chain-interactive {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.chain-node {
  padding: 14px 15px;
  border: none;
  border-top: 2px solid rgba(148, 163, 184, 0.22);
  background: rgba(7, 13, 23, 0.55);
  clip-path: polygon(0 0, calc(100% - 10px) 0, 100% 10px, 100% 100%, 0 100%);
  text-align: left;
  display: flex;
  flex-direction: column;
  gap: 7px;
  cursor: pointer;
  transition: background-color 0.16s ease, border-color 0.16s ease;
}

.chain-node.active {
  border-top-color: #38bdf8;
  background: rgba(56, 189, 248, 0.1);
}

.chain-node.weak {
  border-top-color: rgba(244, 63, 94, 0.6);
}

.chain-node.weak.active {
  border-top-color: #f43f5e;
  background: rgba(244, 63, 94, 0.11);
}

.chain-layer {
  font-size: 11px;
  font-weight: 700;
  color: var(--ed-ink-4);
}

.chain-node strong {
  font-size: 13.5px;
  color: #f1f5f9;
  line-height: 1.4;
}

.chain-bar {
  height: 4px;
  border-radius: 99px;
  background: rgba(148, 163, 184, 0.18);
  overflow: hidden;
}

.chain-fill {
  height: 100%;
  background: #38bdf8;
}

.chain-fill.weak {
  background: #f43f5e;
}

.chain-pct {
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: #93acc6;
}

.chain-note-box {
  padding: 12px 15px;
  background: rgba(7, 13, 23, 0.56);
  border-left: 2px solid #38bdf8;
  font-size: 13px;
  line-height: 1.65;
  color: var(--ed-ink-2);
}

/* Tab III 苏格拉底阶梯轨道 */
.socratic-stepper {
  position: relative;
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
  padding-top: 14px;
}

.stepper-rail {
  position: absolute;
  top: 4px;
  left: 0;
  right: 0;
  height: 2px;
  background: rgba(148, 163, 184, 0.18);
}

.stepper-fill {
  display: block;
  height: 100%;
  background: linear-gradient(90deg, #38bdf8, #2dd4bf);
  box-shadow: 0 0 10px rgba(56, 189, 248, 0.5);
  transition: width 0.3s cubic-bezier(0.22, 1, 0.36, 1);
}

.stepper-node {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 8px 10px;
  border: none;
  background: rgba(7, 13, 23, 0.42);
  color: var(--ed-ink-3);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  transition: background-color 0.16s ease, color 0.16s ease;
}

.stepper-node.active {
  background: rgba(56, 189, 248, 0.14);
  color: #e0f2fe;
}

.stepper-idx {
  font-size: 11px;
  color: #7dd3fc;
}

.socratic-bubble {
  padding: 16px 18px;
  background: rgba(7, 13, 23, 0.58);
  border-left: 2px solid #38bdf8;
}

.socratic-role {
  font-size: 11.5px;
  font-weight: 700;
  color: #7dd3fc;
  margin-bottom: 6px;
}

.socratic-body {
  font-size: 13.5px;
  line-height: 1.72;
  color: #e2e8f0;
}

/* Tab IV FSRS 图表 */
.home-fsrs-chart {
  padding: 8px 10px 4px;
  background: rgba(6, 11, 20, 0.56);
  border-left: 2px solid rgba(45, 212, 191, 0.65);
}

.fsrs-list {
  display: flex;
  flex-direction: column;
}

.fsrs-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 4px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.12);
}

.fsrs-row:last-child {
  border-bottom: none;
}

.fsrs-sub {
  display: inline-block;
  margin-right: 8px;
  font-size: 11px;
  font-weight: 700;
  color: #7dd3fc;
}

.fsrs-row strong {
  font-size: 13px;
  color: #f1f5f9;
}

.fsrs-right {
  display: flex;
  align-items: center;
  gap: 12px;
  font-size: 11.5px;
  color: var(--ed-ink-4);
}

.fsrs-right strong {
  font-size: 12px;
  color: #5eead4;
}

.export-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: auto;
}

.export-pills span {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 10px;
  background: rgba(148, 163, 184, 0.08);
  font-size: 12px;
  color: #cbd5e1;
}

/* ---------- 02 可信归因防线与光学环核验单 ---------- */
.trust-layout {
  display: grid;
  grid-template-columns: minmax(0, 0.96fr) minmax(0, 1.04fr);
  gap: 40px;
  align-items: start;
}

.principle-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 24px 28px;
}

.principle-item {
  padding-top: 16px;
  border-top: 1px solid rgba(148, 163, 184, 0.18);
}

.principle-code {
  display: block;
  font-family: var(--font-mono);
  font-size: 26px;
  font-weight: 700;
  line-height: 1;
  color: rgba(244, 63, 94, 0.6);
  margin-bottom: 10px;
}

.principle-item h3 {
  margin: 0 0 6px;
  font-size: 15px;
  font-weight: 700;
  color: #f1f5f9;
}

.principle-item p {
  margin: 0;
  font-size: 13px;
  line-height: 1.65;
  color: #93acc6;
}

.dossier-card {
  position: relative;
  overflow: hidden;
  padding: 24px 26px;
  background:
    radial-gradient(85% 50% at 10% 0%, rgba(45, 212, 191, 0.09) 0%, transparent 65%),
    linear-gradient(180deg, rgba(16, 26, 42, 0.95) 0%, rgba(10, 17, 29, 0.97) 100%);
  border-top: 2px solid #2dd4bf;
  clip-path: polygon(0 0, calc(100% - 20px) 0, 100% 20px, 100% 100%, 0 100%);
  box-shadow: 0 26px 64px rgba(2, 8, 23, 0.55);
  display: flex;
  flex-direction: column;
  gap: 18px;
  transition: border-color 0.25s ease;
}

.dossier-scan-flash {
  position: absolute;
  left: 0;
  right: 0;
  top: -12%;
  height: 28px;
  background: linear-gradient(to bottom, transparent, rgba(45, 212, 191, 0.5), transparent);
  pointer-events: none;
  opacity: 0;
  z-index: 3;
}

.dossier-card.is-reject .dossier-scan-flash {
  background: linear-gradient(to bottom, transparent, rgba(244, 63, 94, 0.55), transparent);
}

.dossier-card.is-reject {
  background:
    radial-gradient(85% 50% at 10% 0%, rgba(244, 63, 94, 0.11) 0%, transparent 65%),
    linear-gradient(180deg, rgba(22, 20, 34, 0.95) 0%, rgba(12, 14, 26, 0.97) 100%);
  border-top-color: #f43f5e;
}

.dossier-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.dossier-ring-wrap {
  display: flex;
  align-items: center;
  gap: 14px;
}

.optical-ring {
  position: relative;
  width: 68px;
  height: 68px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.optical-ring::before {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: 50%;
  padding: 3px;
  background: conic-gradient(from -90deg, #2dd4bf var(--ring-deg), rgba(148, 163, 184, 0.16) 0);
  -webkit-mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
  -webkit-mask-composite: xor;
  mask-composite: exclude;
  transition: background 0.35s ease;
}

.optical-ring.is-reject::before {
  background: conic-gradient(from -90deg, #f43f5e var(--ring-deg), rgba(148, 163, 184, 0.16) 0);
}

.optical-ring__inner {
  display: flex;
  flex-direction: column;
  align-items: center;
  line-height: 1.1;
}

.optical-ring__inner strong {
  font-size: 13.5px;
  font-weight: 700;
  color: #f1f5f9;
}

.optical-ring__inner span {
  font-size: 9.5px;
  color: var(--ed-ink-4);
  margin-top: 2px;
}

.dossier-kicker {
  display: block;
  font-size: 11px;
  letter-spacing: 0.08em;
  color: var(--ed-ink-4);
  margin-bottom: 4px;
}

.dossier-status-text {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 13px;
  font-weight: 700;
  color: #5eead4;
}

.dossier-status-text.is-reject {
  color: #fb7185;
}

.dossier-switch {
  display: inline-flex;
  border: 1px solid rgba(148, 163, 184, 0.22);
  border-radius: 4px;
  overflow: hidden;
}

.dossier-switch button {
  padding: 5px 10px;
  border: none;
  background: rgba(9, 15, 26, 0.6);
  color: var(--ed-ink-3);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}

.dossier-switch button.active {
  background: #0d9488;
  color: #f0fdfa;
}

.dossier-switch button.active.is-reject {
  background: #e11d48;
  color: #fff1f2;
}

.dossier-subject {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding-bottom: 12px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.14);
}

.dossier-subject strong {
  font-size: 15px;
  color: #f1f5f9;
}

.dossier-subject span {
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ed-ink-4);
}

.dossier-steps {
  position: relative;
  list-style: none;
  margin: 0;
  padding: 0 0 0 18px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.dossier-steps::before {
  content: '';
  position: absolute;
  left: 3px;
  top: 7px;
  bottom: 7px;
  width: 1px;
  background: rgba(148, 163, 184, 0.22);
}

.dossier-steps li {
  position: relative;
  display: flex;
  align-items: flex-start;
  gap: 10px;
}

.step-dot {
  position: absolute;
  left: -18px;
  top: 5px;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #2dd4bf;
  box-shadow: 0 0 8px rgba(45, 212, 191, 0.6);
}

.step-dot.guard {
  background: #f43f5e;
  box-shadow: 0 0 8px rgba(244, 63, 94, 0.65);
}

.step-copy {
  display: flex;
  flex-direction: column;
  gap: 2px;
  font-size: 12.5px;
}

.step-copy strong { color: #e2e8f0; }
.step-copy span { color: #8da5bf; }

.dossier-conclusion {
  margin: 0;
  padding-top: 12px;
  border-top: 1px dashed rgba(148, 163, 184, 0.22);
  font-size: 13px;
  line-height: 1.65;
  color: var(--ed-ink-2);
}

/* ---------- 03 学科底座（2 重点大卡 + 细线索引矩阵） ---------- */
.stage-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 20px;
  margin-bottom: 28px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.14);
}

.stage-tabs button {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 10px 2px;
  border: none;
  border-bottom: 2px solid transparent;
  margin-bottom: -1px;
  background: transparent;
  color: var(--ed-ink-3);
  font-size: 13.5px;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
  transition: color 0.16s ease, border-color 0.16s ease;
}

.stage-tabs button:hover {
  color: #e2e8f0;
}

.stage-tabs button.active {
  color: #7dd3fc;
  border-bottom-color: #38bdf8;
}

.stage-tabs button small {
  font-size: 11.5px;
  opacity: 0.72;
}

.subject-featured-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
  margin-bottom: 24px;
}

/* 多学科真实批改样卷浏览器 */
.specimen-showcase {
  display: grid;
  grid-template-columns: 190px minmax(0, 1.35fr) minmax(0, 0.95fr);
  gap: 20px;
  align-items: stretch;
  margin-bottom: 30px;
  padding: 18px 20px;
  background:
    radial-gradient(70% 80% at 50% 0%, rgba(56, 189, 248, 0.07) 0%, transparent 70%),
    rgba(13, 21, 35, 0.85);
  border-top: 1px solid rgba(56, 189, 248, 0.28);
  border-bottom: 1px solid rgba(148, 163, 184, 0.14);
  clip-path: polygon(0 0, calc(100% - 16px) 0, 100% 16px, 100% 100%, 0 100%);
}

.specimen-picker {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.specimen-picker__label {
  font-size: 11px;
  letter-spacing: 0.08em;
  color: var(--ed-ink-4);
  margin-bottom: 4px;
}

.specimen-tab {
  padding: 7px 10px;
  border: none;
  border-left: 2px solid transparent;
  background: transparent;
  text-align: left;
  font-size: 12.5px;
  font-weight: 500;
  color: #93acc6;
  cursor: pointer;
  transition: color 0.15s ease, background-color 0.15s ease, border-color 0.15s ease;
}

.specimen-tab:hover {
  color: #e2e8f0;
  background: rgba(56, 189, 248, 0.05);
}

.specimen-tab.active {
  border-left-color: #38bdf8;
  background: rgba(56, 189, 248, 0.11);
  color: #e0f2fe;
  font-weight: 600;
}

.specimen-viewport {
  position: relative;
  height: 178px;
  border-radius: 4px;
  overflow: hidden;
  border: 1px solid rgba(148, 163, 184, 0.2);
  background: #f8fafc;
}

.specimen-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: top center;
  display: block;
  transition: opacity 0.22s ease;
}

.specimen-scan-line {
  position: absolute;
  left: 0;
  right: 0;
  top: -16%;
  height: 28px;
  background: linear-gradient(to bottom, transparent, rgba(56, 189, 248, 0.72), transparent);
  animation: specimenSweep 0.68s ease-in-out forwards;
  pointer-events: none;
}

@keyframes specimenSweep {
  0% { top: -16%; opacity: 0; }
  25% { opacity: 0.9; }
  100% { top: 108%; opacity: 0; }
}

.specimen-meta {
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 8px;
  min-width: 0;
}

.specimen-badge {
  align-self: flex-start;
  padding: 2px 8px;
  border-radius: 3px;
  background: rgba(45, 212, 191, 0.14);
  color: #5eead4;
  font-size: 11px;
  font-weight: 700;
}

.specimen-meta strong {
  font-family: var(--home-display);
  font-size: 19px;
  color: #f1f5f9;
}

.specimen-sub {
  margin: 0;
  font-size: 13px;
  color: #cbd5e1;
}

.specimen-detail {
  font-size: 12px;
  color: #87a0ba;
}

.specimen-link {
  margin-top: 4px;
}

.subject-featured-card {
  position: relative;
  overflow: hidden;
  padding: 22px 24px;
  background:
    radial-gradient(80% 70% at 0% 0%, rgba(56, 189, 248, 0.09) 0%, transparent 65%),
    rgba(16, 26, 42, 0.85);
  border: none;
  border-top: 1px solid rgba(56, 189, 248, 0.36);
  clip-path: polygon(0 0, calc(100% - 14px) 0, 100% 14px, 100% 100%, 0 100%);
  text-align: left;
  display: flex;
  flex-direction: column;
  gap: 12px;
  cursor: pointer;
  transform: perspective(900px) rotateX(var(--rx, 0deg)) rotateY(var(--ry, 0deg));
  transform-style: preserve-3d;
  transition: transform 0.18s ease-out, background-color 0.18s ease;
}

.subject-featured-card:hover {
  background:
    radial-gradient(80% 70% at 0% 0%, rgba(56, 189, 248, 0.15) 0%, transparent 65%),
    rgba(20, 32, 52, 0.92);
}

.sub-featured-desc {
  margin: 0;
  font-size: 13px;
  line-height: 1.6;
  color: #9bb3cb;
}

.sub-density-bar {
  height: 3px;
  background: rgba(148, 163, 184, 0.16);
  overflow: hidden;
}

.sub-density-bar span {
  display: block;
  height: 100%;
  background: linear-gradient(90deg, #38bdf8, #2dd4bf);
}

.sub-enter {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  font-weight: 600;
  color: #7dd3fc;
}

.subject-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0 22px;
}

.subject-index-item {
  padding: 16px 0;
  border: none;
  border-top: 1px solid rgba(148, 163, 184, 0.14);
  background: transparent;
  text-align: left;
  display: flex;
  flex-direction: column;
  gap: 7px;
  cursor: pointer;
  transition: border-color 0.16s ease;
}

.subject-index-item:hover {
  border-top-color: #38bdf8;
}

.subject-index-item:hover .sub-arrow {
  transform: translateX(3px);
  color: #7dd3fc;
}

.sub-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.sub-head strong {
  font-size: 14.5px;
  color: #f1f5f9;
}

.sub-badge {
  padding: 2px 8px;
  border-radius: 3px;
  background: var(--ed-vermilion-wash);
  color: var(--ed-vermilion-dark);
  font-size: 10.5px;
  font-weight: 600;
  flex-shrink: 0;
}

.sub-desc {
  margin: 0;
  font-size: 12px;
  line-height: 1.55;
  color: #88a1bb;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.sub-foot {
  margin-top: auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.sub-stats {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  font-family: var(--font-mono);
  font-size: 11px;
  color: #718aa4;
}

.sub-arrow {
  color: rgba(148, 163, 184, 0.55);
  flex-shrink: 0;
  transition: transform 0.16s ease, color 0.16s ease;
}

/* ---------- 04 研学节奏（滚动发光纵轨 + 切角场景板） ---------- */
.rhythm-grid {
  display: grid;
  grid-template-columns: minmax(0, 0.95fr) minmax(0, 1.05fr);
  gap: 40px;
  align-items: start;
}

.rhythm-rail {
  position: relative;
  list-style: none;
  margin: 0;
  padding: 0 0 0 36px;
  display: flex;
  flex-direction: column;
  gap: 28px;
}

.rhythm-progress-track {
  position: absolute;
  left: 11px;
  top: 8px;
  bottom: 8px;
  width: 2px;
  background: rgba(148, 163, 184, 0.16);
}

.rhythm-progress-line {
  display: block;
  width: 100%;
  height: 100%;
  transform-origin: top center;
  transform: scaleY(1);
  background: linear-gradient(180deg, #38bdf8 0%, #2dd4bf 100%);
  box-shadow: 0 0 12px rgba(56, 189, 248, 0.55);
}

.rhythm-item {
  position: relative;
}

.rhythm-no {
  position: absolute;
  left: -36px;
  top: 2px;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: #0d1626;
  border: 1.5px solid #38bdf8;
  color: #bae6fd;
  font-family: var(--font-mono);
  font-size: 10.5px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 0 12px rgba(56, 189, 248, 0.28);
}

.rhythm-copy h3 {
  margin: 0 0 5px;
  font-size: 16px;
  font-weight: 700;
  color: #f1f5f9;
}

.rhythm-copy p {
  margin: 0;
  font-size: 13.5px;
  line-height: 1.7;
  color: #93acc6;
}

.scenario-stack {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.scenario-card {
  padding: 20px 22px;
  background: rgba(16, 26, 42, 0.72);
  border: none;
  border-left: 2px solid #38bdf8;
  clip-path: polygon(0 0, calc(100% - 14px) 0, 100% 14px, 100% 100%, 0 100%);
}

.scenario-card.is-jade { border-left-color: #2dd4bf; }
.scenario-card.is-crimson { border-left-color: #f43f5e; }

.scenario-tag {
  display: inline-block;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.04em;
  color: #7dd3fc;
  margin-bottom: 6px;
}

.scenario-card.is-jade .scenario-tag { color: #5eead4; }
.scenario-card.is-crimson .scenario-tag { color: #fb7185; }

.scenario-card h3 {
  margin: 0 0 6px;
  font-size: 16px;
  color: #f1f5f9;
}

.scenario-card p {
  margin: 0;
  font-size: 13px;
  line-height: 1.65;
  color: #93acc6;
}

.device-strip {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 14px 18px;
  border-top: 1px solid rgba(56, 189, 248, 0.25);
  background: rgba(56, 189, 248, 0.06);
}

.device-icons {
  display: inline-flex;
  gap: 10px;
  color: #7dd3fc;
  flex-shrink: 0;
}

.device-strip p {
  margin: 0;
  font-size: 12.5px;
  color: #cbd5e1;
}

/* ---------- 05 FAQ（极简细线手风琴） ---------- */
.faq-layout {
  display: grid;
  grid-template-columns: minmax(0, 0.36fr) minmax(0, 0.64fr);
  gap: 40px;
  align-items: start;
}

.faq-aside > p {
  margin: 0 0 20px;
  font-size: 14px;
  line-height: 1.7;
  color: #93acc6;
}

.faq-quick-box {
  padding: 20px;
  background: rgba(16, 26, 42, 0.72);
  border-top: 1px solid rgba(56, 189, 248, 0.34);
  clip-path: polygon(0 0, calc(100% - 14px) 0, 100% 14px, 100% 100%, 0 100%);
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.faq-quick-title {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 13.5px;
  font-weight: 700;
  color: #7dd3fc;
}

.faq-quick-box p {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.65;
  color: #93acc6;
}

.faq-list {
  display: flex;
  flex-direction: column;
  border-top: 1px solid rgba(148, 163, 184, 0.16);
}

.faq-item {
  border-bottom: 1px solid rgba(148, 163, 184, 0.14);
  border-left: 2px solid transparent;
  transition: border-color 0.18s ease, background-color 0.18s ease;
}

.faq-item.open {
  border-left-color: #38bdf8;
  background: rgba(56, 189, 248, 0.04);
}

.faq-question {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 18px 18px 18px 16px;
  border: none;
  background: transparent;
  text-align: left;
  font-size: 15px;
  font-weight: 600;
  color: #f1f5f9;
  cursor: pointer;
}

.faq-chevron {
  flex-shrink: 0;
  color: var(--ed-ink-3);
  transition: transform 0.2s ease, color 0.2s ease;
}

.faq-item.open .faq-chevron {
  transform: rotate(180deg);
  color: #38bdf8;
}

.faq-answer {
  padding: 0 20px 18px 16px;
}

.faq-answer p {
  margin: 0;
  font-size: 13.5px;
  line-height: 1.75;
  color: #a8bdd4;
}

/* ---------- 收尾聚光地平线舞台 ---------- */
.closing-band {
  position: relative;
  overflow: hidden;
  padding: 92px 24px 96px;
  border-top: 1px solid rgba(148, 163, 184, 0.14);
}

.closing-spotlight {
  position: absolute;
  inset: 0;
  pointer-events: none;
  background:
    radial-gradient(62% 75% at 50% 100%, rgba(56, 189, 248, 0.2) 0%, rgba(45, 212, 191, 0.08) 42%, transparent 74%);
  -webkit-mask-image: linear-gradient(to top, #000 0%, #000 60%, transparent 100%);
  mask-image: linear-gradient(to top, #000 0%, #000 60%, transparent 100%);
}

.closing-stage {
  position: relative;
  z-index: 1;
  max-width: 780px;
  margin: 0 auto;
  text-align: center;
}

.closing-eyebrow {
  display: inline-block;
  font-family: var(--font-mono);
  font-size: 11px;
  letter-spacing: 0.2em;
  color: #7dd3fc;
  margin-bottom: 14px;
}

.closing-stage h2 {
  margin: 0 0 16px;
  font-family: var(--home-display);
  font-size: clamp(28px, 3.3vw, 42px);
  font-weight: 700;
  line-height: 1.24;
  letter-spacing: -0.02em;
  color: #f8fbff;
}

.closing-stage p {
  margin: 0 auto 28px;
  font-size: 14.5px;
  line-height: 1.7;
  color: #a8bdd4;
  max-width: 560px;
}

.closing-actions {
  display: flex;
  justify-content: center;
  flex-wrap: wrap;
  gap: 12px;
}

/* ---------- 页脚 ---------- */
.site-footer {
  border-top: 1px solid rgba(148, 163, 184, 0.12);
  background: #09101b;
  padding: 34px 24px;
}

.footer-shell {
  max-width: 1280px;
  margin: 0 auto;
  display: grid;
  grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr) minmax(0, 1fr);
  gap: 24px;
  font-size: 12.5px;
  color: var(--ed-ink-3);
}

.footer-col {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.footer-col strong {
  color: #e2e8f0;
  font-size: 13px;
}

.footer-brand {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: #f1f5f9;
  font-weight: 700;
  font-size: 14px;
}

.footer-about {
  margin: 0;
  line-height: 1.6;
  color: var(--ed-ink-4);
  max-width: 340px;
}

.footer-links {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 16px;
}

.footer-links button {
  border: none;
  background: transparent;
  padding: 0;
  font-size: 12.5px;
  color: var(--ed-ink-3);
  cursor: pointer;
}

.footer-links button:hover {
  color: #7dd3fc;
}

.footer-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.footer-tags span {
  padding: 3px 8px;
  border-radius: 3px;
  background: rgba(148, 163, 184, 0.08);
  font-size: 11.5px;
  color: #93acc6;
}

/* ---------- 响应式 ---------- */
@media (max-width: 1080px) {
  .hero-grid,
  .folio-stage,
  .trust-layout,
  .rhythm-grid,
  .faq-layout {
    grid-template-columns: minmax(0, 1fr);
  }
  .subject-featured-grid,
  .subject-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .footer-shell {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 820px) {
  .nav-links,
  .nav-actions {
    display: none;
  }
  .mobile-toggle {
    display: inline-flex;
  }
  .mobile-drawer {
    display: flex;
    flex-direction: column;
    gap: 8px;
    padding: 12px 20px 16px;
    border-top: 1px solid rgba(148, 163, 184, 0.14);
    background: #0d1522;
  }
  .mobile-drawer > button {
    text-align: left;
    padding: 8px 4px;
    border: none;
    background: transparent;
    font-size: 14px;
    font-weight: 600;
    color: #f1f5f9;
  }
  .mobile-drawer-actions {
    display: flex;
    gap: 12px;
    margin-top: 8px;
  }
  .lightbox-body {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 640px) {
  .hero-section {
    padding: 28px 16px 44px;
  }
  .editorial-section {
    padding: 52px 16px;
  }
  .hero-title {
    font-size: 32px;
  }
  .hero-metrics {
    gap: 0;
    padding-top: 16px;
  }
  .metric-item {
    padding-right: 10px;
  }
  .metric-item + .metric-item {
    padding-left: 10px;
  }
  .metric-item strong {
    font-size: 17px;
  }
  .metric-item span {
    font-size: 10.5px;
  }
  .hotspot-tab .tab-sub {
    display: none;
  }
  .folio-panel {
    padding: 20px 16px;
  }
  .cand-grid,
  .prereq-chain-interactive,
  .principle-grid,
  .subject-featured-grid,
  .subject-grid,
  .footer-shell {
    grid-template-columns: minmax(0, 1fr);
  }
  .specimen-showcase {
    grid-template-columns: minmax(0, 1fr);
    gap: 14px;
  }
  .specimen-picker {
    flex-direction: row;
    flex-wrap: wrap;
    gap: 6px;
  }
  .specimen-picker__label {
    width: 100%;
  }
  .specimen-tab {
    border-left: none;
    border-bottom: 2px solid transparent;
    padding: 5px 8px;
  }
  .specimen-tab.active {
    border-bottom-color: #38bdf8;
  }
  .specimen-viewport {
    height: 150px;
  }
  .socratic-stepper {
    grid-template-columns: 1fr;
    gap: 4px;
  }
  .closing-band {
    padding: 64px 16px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .eyebrow-dot,
  .hero-accent-ink,
  .proof-reticle,
  .topo-flow-path,
  .topo-node-dot.is-crimson,
  .marquee-track,
  .folio-auto-bar,
  .specimen-scan-line {
    animation: none;
  }
  .folio-auto-bar {
    transform: scaleX(1);
  }
  .subject-featured-card {
    transform: none;
  }
  .folio-tab,
  .btn-prussian-lg,
  .btn-sheen,
  .btn-arrow {
    transition: none;
  }
}
</style>

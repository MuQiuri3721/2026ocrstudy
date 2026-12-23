<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  ArrowRight,
  BookOpen,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Compass,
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

const router = useRouter()
const auth = useAuthStore()
const subjectStore = useSubjectStore()

const isAuthenticated = computed(() => auth.isAuthenticated)
const mobileMenuOpen = ref(false)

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

function selectHotspot(id: string) {
  if (activeHotspotId.value === id) return
  activeHotspotId.value = id
  citationExpanded.value = true
}

function setCurtainPreset(val: number) {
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

/* ---------- 学科底座交互 ---------- */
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

const stageSummary = computed(() => {
  const list = filteredSubjects.value
  const kps = list.reduce((s, p) => s + (p.kpCount || 0), 0)
  const chunks = list.reduce((s, p) => s + (p.chunkCount || 0), 0)
  const edges = list.reduce((s, p) => s + (p.edgeCount || 0), 0)
  return { count: list.length, kps, chunks, edges }
})

/* ---------- 01 案头工作台实景（左目录轨 + 右实景卡） ---------- */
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
    subtitle: '间隔记忆队列 + 纸质变式卷 / Anki / Obsidian',
    icon: Layers
  }
]

const workbenchTab = ref<WorkbenchKey>('proof')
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
const socraticReplies: Record<SocraticTier, { label: string; reply: string }> = {
  light: {
    label: '轻提示',
    reply: '观察你画出的三角形草图：顶点纵坐标已经标出 $y=1$，再检查外层 $\\int_0^{\\;\\;} dy$ 的上限是否补全？'
  },
  socratic: {
    label: '启发反问',
    reply: '两条内层边界 $x=2(y-1)$ 与 $x=2(1-y)$ 在哪一个 $y$ 值处交汇闭合？把这个交点纵坐标写进外层积分上限再验算一次。'
  },
  deep: {
    label: '深度拆解',
    reply: '先合并两块 X 型域得三角形区域 $0\\le y\\le 1,\\; 2(y-1)\\le x\\le 2(1-y)$，因此交换次序后完整表达式为 $\\int_0^1 dy\\int_{2(y-1)}^{2(1-y)} f(x,y)\\,dx$。'
  }
}

const fsrsQueuePreview = [
  { subject: '高等数学', topic: '二重积分交换积分次序', interval: '今日待复习 · 1 天后巩固', stability: '42%' },
  { subject: '计算机 408', topic: 'B+ 树分裂与页面置换算法', interval: '2 天后复习 · 稳定度提升', stability: '76%' },
  { subject: '线性代数', topic: '实对称矩阵正交对角化', interval: '5 天后复习 · 已掌握', stability: '88%' }
]

/* ---------- 02 可信归因防线与朱批核验单 ---------- */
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
    title: string
    meta: string
    conclusion: string
    steps: Array<{ name: string; detail: string; state: 'ok' | 'guard' }>
  }
> = {
  verified: {
    badge: '引用 100% 闭合 · 准予落盘',
    statusClass: 'is-pass',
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
    title: '期中 / 期末 / 考研真题整卷复盘',
    desc: '一次上传整套试卷，自动聚合整卷高频失分板块与先修断层，考前直接导出可打印的错题变式 PDF。'
  },
  {
    tag: '理工硬核课程',
    title: '高数、概率论、408 公式推导溯源',
    desc: '告别只看标准答案却不知哪步卡壳的痛点，点开每条结论后的引用角标即可核对课标定义与易错卡。'
  },
  {
    tag: '长期沉淀',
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

onMounted(async () => {
  statsVisible.value = true
  window.addEventListener('pointerup', onWindowPointerUp)
  try {
    const list = await api.listSubjects()
    if (list.length) subjectStore.setPacks(list)
  } catch {
    // fallback to DEFAULT_SUBJECT_PACKS
  }
})

onBeforeUnmount(() => {
  window.removeEventListener('pointerup', onWindowPointerUp)
})
</script>

<template>
  <div class="archival-home archival-surface">
    <!-- 顶栏：宣纸半透明磨砂 + 朱砂方印 + 单主 CTA -->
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
    </header>

    <!-- 首屏：非对称编辑式布局 + 真实高数卷光学灯箱 -->
    <section class="hero-section">
      <div class="hero-grid">
        <div class="hero-copy">
          <h1 class="hero-title">
            把拍下的试卷，<br />变成可溯源的认知档案
          </h1>

          <p class="hero-desc">
            面向大学生课程试卷与手写笔记的端云研学工作台：拍下纸质试卷后自动完成光学矫正、页眉脱敏与双栏切题，经学科知识卡片双校验定位错因并沿三层先修链溯源，人工校对后直连 FSRS 间隔复习。
          </p>

          <!-- 唯一实心主 CTA + 纸面描边次按钮 -->
          <div class="hero-cta-row">
            <button
              type="button"
              class="btn-prussian-lg"
              @click="enterDemoMode('/task/106?q=6')"
            >
              <span>一键离线体验工作台</span>
              <ArrowRight :size="16" />
            </button>
            <button type="button" class="btn-paper-lg" @click="goAuth('login')">
              <span>账号登录 / 注册</span>
            </button>
          </div>

          <!-- 3 列数字指标栏 -->
          <div class="hero-metrics num-tabular">
            <div class="metric-item">
              <strong>{{ countSubjects }} 科 / {{ countKps.toLocaleString() }}</strong>
              <span>学科分片与知识点</span>
            </div>
            <div class="metric-item">
              <strong>{{ countCards.toLocaleString() }}</strong>
              <span>可溯源知识卡片</span>
            </div>
            <div class="metric-item">
              <strong>3 层 / FSRS</strong>
              <span>先修根因与间隔复习</span>
            </div>
          </div>
        </div>

        <!-- 右侧：真实高数实拍卷交互灯箱 -->
        <div class="lightbox-card">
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
            <!-- 左：实拍扫描卷帘对比画框 -->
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

                <!-- 题号定位框 -->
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

                <!-- 卷帘分隔线 -->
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

            <!-- 右：朱批归因诊断卡 -->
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

              <!-- 可折叠课标原文 -->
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

              <!-- 三层先修根因条 -->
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

    <!-- 节 1：案头工作台实景（左卷宗目录轨 + 右交互实景） -->
    <section id="workbench" class="editorial-section">
      <div class="section-shell">
        <div class="section-head">
          <h2>01 案头工作台实景</h2>
          <p>点击左侧卷宗目录，直接查看校对、溯源、启发对话与间隔复习在工作台里的真实交互。</p>
        </div>

        <div class="folio-stage">
          <div class="folio-rail" role="tablist" aria-label="工作台能力切片">
            <button
              v-for="tab in workbenchTabs"
              :key="tab.key"
              type="button"
              role="tab"
              :aria-selected="workbenchTab === tab.key"
              class="folio-tab"
              :class="{ active: workbenchTab === tab.key }"
              @click="workbenchTab = tab.key"
            >
              <span class="folio-roman num-tabular">{{ tab.roman }}</span>
              <div class="folio-tab-copy">
                <strong>{{ tab.title }}</strong>
                <span>{{ tab.subtitle }}</span>
              </div>
              <component :is="tab.icon" :size="16" class="folio-tab-icon" />
            </button>
          </div>

          <div class="folio-panel">
            <!-- I. 双候选人工校对 -->
            <div v-if="workbenchTab === 'proof'" class="folio-view">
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
              <p class="folio-lead">
                第二分量存在红笔涂改叠笔，系统主动冻结下游归因并给出两个高概率候选公式，确认后免重复 OCR 直接重算。
              </p>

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

            <!-- II. 三层先修根因链 -->
            <div v-else-if="workbenchTab === 'prereq'" class="folio-view">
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

              <div class="chain-note-box">
                <strong>{{ prereqNodes[selectedPrereqIdx].name }}：</strong>
                <span>{{ prereqNodes[selectedPrereqIdx].note }}</span>
              </div>
            </div>

            <!-- III. 苏格拉底三阶启发 -->
            <div v-else-if="workbenchTab === 'socratic'" class="folio-view">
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

              <div class="tier-switch" role="group" aria-label="辅导深度切换">
                <button
                  v-for="tier in (['light', 'socratic', 'deep'] as const)"
                  :key="tier"
                  type="button"
                  :class="{ active: socraticTier === tier }"
                  @click="socraticTier = tier"
                >
                  {{ socraticReplies[tier].label }}
                </button>
              </div>

              <div class="socratic-bubble">
                <div class="socratic-role">知阅启思导师 · {{ socraticReplies[socraticTier].label }}</div>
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

            <!-- IV. FSRS 复习与外部归档 -->
            <div v-else class="folio-view">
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
          </div>
        </div>
      </div>
    </section>

    <!-- 节 2：可信归因防线（左四原则 + 右可切换朱批核验单） -->
    <section id="trust" class="editorial-section is-alt">
      <div class="section-shell">
        <div class="trust-layout">
          <div class="trust-left">
            <div class="section-head">
              <h2>02 可信归因的四道确定性防线</h2>
              <p>面对试卷涂改与数学公式，不把模糊字符直接丢给大模型自由发挥，每一步均有前置检查与引用校验。</p>
            </div>

            <div class="principle-list">
              <article v-for="item in trustPrinciples" :key="item.code" class="principle-card">
                <span class="principle-code num-tabular">{{ item.code }}</span>
                <div>
                  <h3>{{ item.title }}</h3>
                  <p>{{ item.desc }}</p>
                </div>
              </article>
            </div>
          </div>

          <div class="trust-right">
            <div class="dossier-card">
              <div class="dossier-head">
                <span class="dossier-kicker">归因核验单 · 切换查看两种处理路径</span>
                <div class="dossier-switch" role="group" aria-label="核验样本切换">
                  <button
                    type="button"
                    :class="{ active: trustSample === 'verified' }"
                    @click="trustSample = 'verified'"
                  >
                    高置信闭合样本
                  </button>
                  <button
                    type="button"
                    :class="{ active: trustSample === 'rejected' }"
                    @click="trustSample = 'rejected'"
                  >
                    低支撑拒答样本
                  </button>
                </div>
              </div>

              <div class="dossier-status-bar" :class="trustSamples[trustSample].statusClass">
                <ShieldCheck v-if="trustSample === 'verified'" :size="15" />
                <ShieldAlert v-else :size="15" />
                <span>{{ trustSamples[trustSample].badge }}</span>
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

    <!-- 节 3：34 学科可插拔知识底座（卡片支持直达对应学科知识库） -->
    <section id="subjects" class="editorial-section">
      <div class="section-shell">
        <div class="section-head-split">
          <div>
            <h2>03 {{ totalSubjectCount }} 学科可插拔知识底座</h2>
            <p>
              内置 {{ totalKpCount.toLocaleString() }} 个知识点与 {{ totalCardCount.toLocaleString() }} 张四类知识卡片，按学科独立分片检索；点击任意学科卡片可直接进入对应知识库视图。
            </p>
          </div>
          <div class="stage-summary num-tabular">
            <span>{{ stageSummary.count }} 科</span>
            <span>{{ stageSummary.kps.toLocaleString() }} 知识点</span>
            <span>{{ stageSummary.chunks.toLocaleString() }} 卡片</span>
          </div>
        </div>

        <div class="stage-tabs" role="tablist" aria-label="学段筛选">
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

        <div class="subject-grid">
          <button
            v-for="pack in filteredSubjects"
            :key="pack.code"
            type="button"
            class="subject-card is-clickable"
            @click="openSubjectDemo(pack.code)"
          >
            <div class="sub-head">
              <strong>{{ pack.name }}</strong>
              <span v-if="pack.code === 'cs_408' || normalizeStageLabel(pack.stage) === '大学 / 考研'" class="sub-badge">
                {{ normalizeStageLabel(pack.stage) === '大学 / 考研' ? '大学 / 自建' : '核心分片' }}
              </span>
            </div>
            <p class="sub-desc">{{ pack.description }}</p>
            <div class="sub-foot">
              <div class="sub-stats num-tabular">
                <span>{{ pack.kpCount }} 知识点</span>
                <span>{{ pack.chunkCount }} 卡片</span>
                <span>{{ pack.edgeCount }} 先修边</span>
              </div>
              <ArrowRight :size="13" class="sub-arrow" />
            </div>
          </button>
        </div>
      </div>
    </section>

    <!-- 节 4：研学节奏与高频场景（左竖向细线时间轴 + 右三大场景卡） -->
    <section id="rhythm" class="editorial-section is-alt">
      <div class="section-shell">
        <div class="section-head">
          <h2>04 从随手拍卷到考前复盘的研学节奏</h2>
          <p>把原本散落在手机相册、聊天记录和草稿纸里的错题，整理成一条连续可追溯的学习档案。</p>
        </div>

        <div class="rhythm-grid">
          <ol class="rhythm-rail">
            <li v-for="step in rhythmSteps" :key="step.no" class="rhythm-item">
              <span class="rhythm-no num-tabular">{{ step.no }}</span>
              <div class="rhythm-copy">
                <h3>{{ step.title }}</h3>
                <p>{{ step.desc }}</p>
              </div>
            </li>
          </ol>

          <div class="scenario-stack">
            <article v-for="card in scenarioCards" :key="card.title" class="scenario-card">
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

    <!-- 节 5：常见问题（非对称 2 列布局） -->
    <section id="faq" class="editorial-section">
      <div class="section-shell">
        <div class="faq-layout">
          <aside class="faq-aside">
            <h2>05 常见问题解答</h2>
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

    <!-- 收尾邀约带 -->
    <section class="closing-band">
      <div class="section-shell">
        <div class="closing-card">
          <div>
            <h2>把下一张做错的试卷，整理成可溯源的认知档案</h2>
            <p>立即免配置开启离线工作台，或注册个人账号启用云端逐题精读与间隔复习档案。</p>
          </div>
          <div class="closing-actions">
            <button type="button" class="btn-prussian-lg" @click="enterDemoMode('/task/106?q=6')">
              <span>一键离线体验工作台</span>
              <ArrowRight :size="16" />
            </button>
            <button type="button" class="btn-paper-lg" @click="goAuth('register')">
              <span>免费注册个人账号</span>
            </button>
          </div>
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
  min-height: 100vh;
  background: var(--ed-bg);
  color: var(--ed-ink);
  font-family: var(--font-sans);
}

.archival-home button:focus-visible,
.archival-home a:focus-visible {
  outline: 2px solid var(--ed-prussian);
  outline-offset: 2px;
}

/* ---------- 顶栏 ---------- */
.site-nav {
  position: sticky;
  top: 0;
  z-index: 40;
  background: var(--ed-bg-blur);
  backdrop-filter: blur(12px);
  border-bottom: 1px solid var(--ed-line);
}

.nav-shell {
  max-width: 1260px;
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
  background: var(--ed-prussian);
  color: var(--ed-on-accent);
  font-family: var(--font-sans);
  font-weight: 700;
  font-size: 16px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.nav-brand-copy {
  display: flex;
  flex-direction: column;
  line-height: 1.2;
}

.nav-brand-copy strong {
  font-family: var(--font-sans);
  font-size: 16px;
  font-weight: 700;
  color: var(--ed-ink);
}

.nav-brand-copy span {
  font-size: 11px;
  color: var(--ed-ink-4);
}

.nav-links {
  display: flex;
  align-items: center;
  gap: 24px;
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
  transition: color 0.15s ease;
}

.nav-links button:hover {
  color: var(--ed-prussian-text);
}

.nav-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

.nav-btn-ghost {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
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
  background: var(--ed-alt);
  color: var(--ed-ink);
}

.nav-btn-outline {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 8px 16px;
  border-radius: 6px;
  border: 1px solid var(--ed-prussian-border);
  background: var(--ed-paper);
  color: var(--ed-prussian-text);
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

.nav-btn-outline:hover {
  border-color: var(--ed-prussian);
  background: var(--ed-alt);
}

.mobile-toggle {
  display: none;
  padding: 8px;
  border-radius: 6px;
  border: 1px solid var(--ed-line-strong);
  background: var(--ed-paper);
  color: var(--ed-ink);
  cursor: pointer;
}

.mobile-drawer {
  display: none;
}

/* ---------- 首屏 ---------- */
.hero-section {
  max-width: 1260px;
  margin: 0 auto;
  padding: 36px 24px 56px;
}

.hero-grid {
  display: grid;
  grid-template-columns: minmax(0, 0.88fr) minmax(0, 1.12fr);
  gap: 32px;
  align-items: start;
}

.hero-title {
  margin: 0 0 16px;
  font-family: var(--font-sans);
  font-size: clamp(30px, 3.2vw, 42px);
  font-weight: 700;
  line-height: 1.24;
  letter-spacing: -0.02em;
  text-wrap: balance;
  color: var(--ed-ink);
}

.hero-desc {
  margin: 0 0 24px;
  font-size: 14.5px;
  line-height: 1.75;
  color: var(--ed-ink-2);
  max-width: 480px;
}

.hero-cta-row {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-bottom: 28px;
}

.btn-prussian-lg {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  height: 44px;
  padding: 0 20px;
  border: none;
  border-radius: 6px;
  background: var(--ed-prussian);
  color: var(--ed-on-accent);
  font-size: 14px;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
  transition: background-color 0.16s ease, transform 0.12s ease;
}

.btn-prussian-lg:hover {
  background: var(--ed-prussian-hover);
}

.btn-prussian-lg:active {
  transform: scale(0.985);
}

.btn-paper-lg {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  height: 44px;
  padding: 0 20px;
  border-radius: 6px;
  border: 1px solid var(--ed-line-strong);
  background: var(--ed-paper);
  color: var(--ed-ink);
  font-size: 14px;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

.btn-paper-lg:hover {
  border-color: var(--ed-prussian);
  background: var(--ed-alt);
}

.btn-prussian-sm {
  height: 36px;
  padding: 0 16px;
  border: none;
  border-radius: 6px;
  background: var(--ed-prussian);
  color: var(--ed-on-accent);
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
}

.hero-metrics {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
  padding-top: 20px;
  border-top: 1px solid var(--ed-line);
}

.metric-item strong {
  display: block;
  font-family: var(--font-mono);
  font-size: 16px;
  font-weight: 700;
  color: var(--ed-ink);
}

.metric-item span {
  display: block;
  margin-top: 4px;
  font-size: 12px;
  color: var(--ed-ink-4);
}

/* ---------- 光学纸墨灯箱 ---------- */
.lightbox-card {
  background: var(--ed-paper);
  border: 1px solid var(--ed-line-strong);
  border-radius: 10px;
  box-shadow: var(--ed-shadow-card);
  overflow: hidden;
}

.lightbox-topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 16px;
  background: var(--ed-alt-soft);
  border-bottom: 1px solid var(--ed-line);
}

.hotspot-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.hotspot-tab {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 4px 12px;
  border-radius: 6px;
  border: 1px solid var(--ed-line);
  background: var(--ed-paper-soft);
  color: var(--ed-ink-2);
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

.hotspot-tab.active {
  background: var(--ed-paper);
  border-color: var(--ed-prussian);
  color: var(--ed-prussian-text);
  box-shadow: var(--ed-shadow-sm);
}

.hotspot-tab .tab-sub {
  font-weight: 400;
  color: var(--ed-ink-4);
}

.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.status-dot.is-half { background: var(--ed-vermilion); }
.status-dot.is-review { background: var(--ed-amber); }
.status-dot.is-correct { background: var(--ed-celadon); }

.mode-switch {
  display: inline-flex;
  border: 1px solid var(--ed-line-strong);
  border-radius: 6px;
  background: var(--ed-input-bg);
  overflow: hidden;
  flex-shrink: 0;
}

.mode-switch button {
  border: none;
  background: transparent;
  padding: 4px 12px;
  font-size: 12px;
  font-weight: 600;
  color: var(--ed-ink-4);
  cursor: pointer;
}

.mode-switch button.active {
  background: var(--ed-prussian);
  color: var(--ed-on-accent);
}

.lightbox-body {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 16px;
  padding: 16px;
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
  padding: 4px 8px;
  border-radius: 4px;
  border: 1px solid var(--ed-line);
  background: var(--ed-input-bg);
  color: var(--ed-ink-3);
  font-size: 11px;
  cursor: pointer;
}

.curtain-presets button.active {
  border-color: var(--ed-prussian);
  color: var(--ed-prussian-text);
  background: var(--ed-alt);
  font-weight: 600;
}

.paper-canvas {
  position: relative;
  border-radius: 6px;
  border: 1px solid var(--ed-line-strong);
  overflow: hidden;
  background: var(--ed-white);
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

.bbox-overlay {
  position: absolute;
  border-radius: 4px;
  border: 1.5px solid var(--ed-prussian-border);
  background: var(--ed-prussian-wash);
  cursor: pointer;
  padding: 0;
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
  box-shadow: 0 0 0 2px var(--ed-paper-glass);
}

.bbox-tag {
  position: absolute;
  top: -18px;
  left: 0;
  padding: 0 8px;
  border-radius: 3px;
  background: var(--ed-ink);
  color: var(--ed-on-accent);
  font-size: 10px;
  font-weight: 600;
  line-height: 1.5;
}

.bbox-overlay.is-half .bbox-tag { background: var(--ed-vermilion); color: var(--ed-on-accent); }
.bbox-overlay.is-review .bbox-tag { background: var(--ed-amber); color: var(--ed-bg); font-weight: 700; }
.bbox-overlay.is-correct .bbox-tag { background: var(--ed-celadon); color: var(--ed-bg); font-weight: 700; }

.curtain-handle {
  position: absolute;
  top: 0;
  bottom: 0;
  width: 2px;
  background: var(--ed-prussian);
  transform: translateX(-50%);
  pointer-events: none;
}

.curtain-knob {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: var(--ed-paper);
  border: 1.5px solid var(--ed-prussian);
  color: var(--ed-prussian-text);
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: var(--ed-shadow-sm);
}

.corner-badge {
  position: absolute;
  bottom: 8px;
  padding: 2px 8px;
  border-radius: 4px;
  background: var(--ed-dark-badge);
  color: var(--ed-on-accent);
  font-size: 10.5px;
  pointer-events: none;
}

.corner-badge.is-left { left: 8px; }
.corner-badge.is-right { right: 8px; }

.paper-stage-foot {
  margin-top: 8px;
  font-size: 11px;
  color: var(--ed-ink-4);
}

/* ---------- 右侧朱批归因卡 ---------- */
.diagnosis-pane {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.diag-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}

.diag-status {
  padding: 4px 8px;
  border-radius: 4px;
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
  padding: 8px 12px;
  border-radius: 6px;
  background: var(--ed-input-bg);
  border: 1px solid var(--ed-line);
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--ed-ink);
}

.diag-answer {
  padding: 8px 12px;
  border-radius: 6px;
  border-left: 3px solid var(--ed-prussian);
  background: var(--ed-prussian-wash);
  font-size: 12px;
  line-height: 1.55;
  color: var(--ed-ink-2);
}

.diag-answer-label {
  display: inline-block;
  margin-right: 8px;
  font-weight: 700;
  color: var(--ed-prussian-text);
}

.diag-advice {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.65;
  color: var(--ed-ink-2);
}

.citation-block {
  border-top: 1px solid var(--ed-celadon-border);
  border-bottom: 1px solid var(--ed-celadon-border);
  background: var(--ed-celadon-wash);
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
  color: var(--ed-celadon);
  text-align: left;
  cursor: pointer;
}

.citation-body {
  margin: 8px 0 0;
  font-size: 12px;
  line-height: 1.55;
  color: var(--ed-ink-2);
}

.prereq-box {
  padding-top: 8px;
  border-top: 1px solid var(--ed-line);
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.prereq-title {
  display: inline-flex;
  align-items: center;
  gap: 4px;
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
  color: var(--ed-vermilion-dark);
  font-weight: 600;
}

.prereq-bar {
  height: 5px;
  border-radius: 99px;
  background: var(--ed-line);
  overflow: hidden;
}

.prereq-fill {
  height: 100%;
  border-radius: 99px;
  background: var(--ed-prussian);
}

.prereq-fill.weak {
  background: var(--ed-vermilion);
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
  border-top: 1px solid var(--ed-line);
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
  gap: 4px;
  border: none;
  background: transparent;
  padding: 0;
  font-size: 12px;
  font-weight: 700;
  color: var(--ed-prussian-text);
  white-space: nowrap;
  cursor: pointer;
}

.open-task-link:hover {
  color: var(--ed-vermilion-dark);
}

/* ---------- 通用编辑式分节 ---------- */
.editorial-section {
  padding: 60px 24px;
  border-top: 1px solid var(--ed-line);
}

.editorial-section.is-alt {
  background: var(--ed-alt);
}

.section-shell {
  max-width: 1260px;
  margin: 0 auto;
}

.section-kicker {
  display: block;
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 600;
  color: var(--ed-vermilion-dark);
  margin-bottom: 8px;
}

.section-head h2,
.section-head-split h2,
.boundary-card h2 {
  margin: 0 0 8px;
  min-width: 0;
  overflow-wrap: break-word;
  font-family: var(--font-sans);
  font-size: 26px;
  font-weight: 700;
  letter-spacing: -0.015em;
  text-wrap: balance;
  color: var(--ed-ink);
}

.section-head p,
.section-head-split p {
  margin: 0 0 24px;
  font-size: 14px;
  color: var(--ed-ink-3);
  max-width: 660px;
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
  gap: 8px;
  margin-bottom: 24px;
  padding: 8px 12px;
  border-radius: 6px;
  background: var(--ed-paper);
  border: 1px solid var(--ed-line);
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--ed-ink-2);
}

/* ---------- 01 案头工作台实景（左目录轨 + 右实景） ---------- */
.folio-stage {
  display: grid;
  grid-template-columns: minmax(0, 0.38fr) minmax(0, 0.62fr);
  gap: 20px;
  align-items: stretch;
}

.folio-rail {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.folio-tab {
  display: grid;
  grid-template-columns: 28px minmax(0, 1fr) auto;
  align-items: center;
  gap: 12px;
  padding: 14px 16px;
  border-radius: 8px;
  border: 1px solid var(--ed-line);
  background: var(--ed-paper);
  text-align: left;
  cursor: pointer;
  transition: border-color 0.16s ease, background 0.16s ease;
}

.folio-tab:hover {
  border-color: var(--ed-prussian-border);
}

.folio-tab.active {
  border-color: var(--ed-prussian);
  background: var(--ed-prussian-wash);
}

.folio-roman {
  font-family: var(--font-mono);
  font-size: 14px;
  font-weight: 700;
  color: var(--ed-vermilion-dark);
}

.folio-tab-copy {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.folio-tab-copy strong {
  font-size: 14px;
  color: var(--ed-ink);
}

.folio-tab-copy span {
  font-size: 12px;
  color: var(--ed-ink-3);
  line-height: 1.45;
}

.folio-tab-icon {
  color: var(--ed-ink-4);
}

.folio-tab.active .folio-tab-icon {
  color: var(--ed-prussian-text);
}

.folio-panel {
  padding: 24px;
  border-radius: 10px;
  background: var(--ed-paper);
  border: 1px solid var(--ed-line-strong);
  display: flex;
  flex-direction: column;
}

.folio-view {
  display: flex;
  flex-direction: column;
  gap: 16px;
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
  font-family: var(--font-sans);
  font-size: 19px;
  font-weight: 700;
  color: var(--ed-ink);
}

.folio-badge {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 11px;
  font-weight: 700;
  background: var(--ed-prussian-wash);
  color: var(--ed-prussian-text);
}

.folio-badge.is-warn {
  background: var(--ed-vermilion-wash);
  color: var(--ed-vermilion-dark);
}

.folio-lead {
  margin: 0;
  font-size: 13.5px;
  line-height: 1.65;
  color: var(--ed-ink-3);
}

.cand-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.cand-card {
  padding: 14px 16px;
  border-radius: 8px;
  border: 1px solid var(--ed-line-strong);
  background: var(--ed-alt-soft);
  text-align: left;
  cursor: pointer;
}

.cand-card.selected {
  border-color: var(--ed-prussian);
  background: var(--ed-prussian-wash);
}

.cand-top {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  font-size: 12px;
  margin-bottom: 8px;
}

.cand-top strong {
  color: var(--ed-ink);
}

.cand-top span {
  font-family: var(--font-mono);
  color: var(--ed-ink-4);
}

.cand-math {
  font-size: 14px;
  color: var(--ed-ink);
}

.folio-action-row {
  margin-top: auto;
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.folio-hint {
  font-size: 12px;
  color: var(--ed-ink-4);
}

.prereq-chain-interactive {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.chain-node {
  padding: 12px 14px;
  border-radius: 8px;
  border: 1px solid var(--ed-line);
  background: var(--ed-alt-soft);
  text-align: left;
  display: flex;
  flex-direction: column;
  gap: 6px;
  cursor: pointer;
}

.chain-node.active {
  border-color: var(--ed-prussian);
  background: var(--ed-prussian-wash);
}

.chain-node.weak.active {
  border-color: var(--ed-vermilion);
  background: var(--ed-vermilion-wash);
}

.chain-layer {
  font-size: 11px;
  font-weight: 700;
  color: var(--ed-ink-4);
}

.chain-node strong {
  font-size: 13px;
  color: var(--ed-ink);
  line-height: 1.4;
}

.chain-bar {
  height: 5px;
  border-radius: 99px;
  background: var(--ed-line);
  overflow: hidden;
}

.chain-fill {
  height: 100%;
  background: var(--ed-prussian);
}

.chain-fill.weak {
  background: var(--ed-vermilion);
}

.chain-pct {
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ed-ink-3);
}

.chain-note-box {
  padding: 12px 14px;
  border-radius: 6px;
  background: var(--ed-alt);
  border-left: 3px solid var(--ed-prussian);
  font-size: 13px;
  line-height: 1.6;
  color: var(--ed-ink-2);
}

.tier-switch {
  display: inline-flex;
  gap: 6px;
  flex-wrap: wrap;
}

.tier-switch button {
  padding: 6px 12px;
  border-radius: 6px;
  border: 1px solid var(--ed-line-strong);
  background: var(--ed-alt-soft);
  color: var(--ed-ink-2);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
}

.tier-switch button.active {
  background: var(--ed-prussian);
  border-color: var(--ed-prussian);
  color: var(--ed-on-accent);
}

.socratic-bubble {
  padding: 14px 16px;
  border-radius: 8px;
  border: 1px solid var(--ed-line);
  background: var(--ed-alt-soft);
}

.socratic-role {
  font-size: 11.5px;
  font-weight: 700;
  color: var(--ed-prussian-text);
  margin-bottom: 6px;
}

.socratic-body {
  font-size: 13.5px;
  line-height: 1.7;
  color: var(--ed-ink);
}

.fsrs-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.fsrs-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 14px;
  border-radius: 8px;
  border: 1px solid var(--ed-line);
  background: var(--ed-alt-soft);
}

.fsrs-sub {
  display: inline-block;
  margin-right: 8px;
  padding: 2px 6px;
  border-radius: 4px;
  background: var(--ed-prussian-wash);
  color: var(--ed-prussian-text);
  font-size: 11px;
  font-weight: 700;
}

.fsrs-row strong {
  font-size: 13.5px;
  color: var(--ed-ink);
}

.fsrs-right {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 2px;
  font-size: 11.5px;
  color: var(--ed-ink-4);
}

.fsrs-right strong {
  font-size: 12px;
  color: var(--ed-ink-2);
}

.export-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: auto;
}

.export-pills span {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 10px;
  border-radius: 6px;
  background: var(--ed-alt);
  border: 1px solid var(--ed-line);
  font-size: 12px;
  color: var(--ed-ink-2);
}

/* ---------- 02 可信归因防线与朱批核验单 ---------- */
.trust-layout {
  display: grid;
  grid-template-columns: minmax(0, 0.9fr) minmax(0, 1.1fr);
  gap: 24px;
  align-items: start;
}

.principle-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.principle-card {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 14px 16px;
  border-radius: 8px;
  background: var(--ed-paper);
  border: 1px solid var(--ed-line);
}

.principle-code {
  width: 24px;
  height: 24px;
  border-radius: 5px;
  background: var(--ed-vermilion-wash);
  color: var(--ed-vermilion-dark);
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  margin-top: 2px;
}

.principle-card h3 {
  margin: 0 0 4px;
  font-size: 14.5px;
  font-weight: 700;
  color: var(--ed-ink);
}

.principle-card p {
  margin: 0;
  font-size: 13px;
  line-height: 1.6;
  color: var(--ed-ink-3);
}

.dossier-card {
  padding: 20px 22px;
  border-radius: 10px;
  background: var(--ed-paper);
  border: 1px solid var(--ed-line-strong);
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.dossier-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.dossier-kicker {
  font-size: 12px;
  font-weight: 700;
  color: var(--ed-ink-3);
}

.dossier-switch {
  display: inline-flex;
  border: 1px solid var(--ed-line-strong);
  border-radius: 6px;
  overflow: hidden;
}

.dossier-switch button {
  padding: 5px 10px;
  border: none;
  background: var(--ed-alt-soft);
  color: var(--ed-ink-3);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}

.dossier-switch button.active {
  background: var(--ed-prussian);
  color: var(--ed-on-accent);
}

.dossier-status-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  border-radius: 6px;
  font-size: 12.5px;
  font-weight: 700;
}

.dossier-status-bar.is-pass {
  background: var(--ed-prussian-wash);
  color: var(--ed-prussian-text);
}

.dossier-status-bar.is-reject {
  background: var(--ed-vermilion-wash);
  color: var(--ed-vermilion-dark);
}

.dossier-subject {
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.dossier-subject strong {
  font-size: 14.5px;
  color: var(--ed-ink);
}

.dossier-subject span {
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ed-ink-4);
}

.dossier-steps {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.dossier-steps li {
  display: flex;
  align-items: flex-start;
  gap: 10px;
}

.step-dot {
  width: 8px;
  height: 8px;
  border-radius: 99px;
  margin-top: 6px;
  flex-shrink: 0;
  background: var(--ed-celadon);
}

.step-dot.guard {
  background: var(--ed-vermilion);
}

.step-copy {
  display: flex;
  flex-direction: column;
  gap: 2px;
  font-size: 12.5px;
}

.step-copy strong {
  color: var(--ed-ink);
}

.step-copy span {
  color: var(--ed-ink-3);
}

.dossier-conclusion {
  margin: 0;
  padding-top: 12px;
  border-top: 1px dashed var(--ed-line-strong);
  font-size: 13px;
  line-height: 1.65;
  color: var(--ed-ink-2);
}

/* ---------- 03 学科卡片 ---------- */
.stage-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 20px;
}

.stage-tabs button {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  border-radius: 6px;
  border: 1px solid var(--ed-line-strong);
  background: var(--ed-paper);
  color: var(--ed-ink-2);
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
}

.stage-tabs button.active {
  background: var(--ed-prussian);
  border-color: var(--ed-prussian);
  color: var(--ed-on-accent);
}

.stage-tabs button small {
  opacity: 0.8;
}

.subject-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}

.subject-card {
  padding: 16px;
  border-radius: 8px;
  background: var(--ed-paper);
  border: 1px solid var(--ed-line);
  text-align: left;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.subject-card.is-clickable {
  cursor: pointer;
  transition: transform 0.16s ease, border-color 0.16s ease;
}

.subject-card.is-clickable:hover {
  transform: translateY(-2px);
  border-color: var(--ed-prussian);
}

.sub-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.sub-head strong {
  font-size: 14px;
  color: var(--ed-ink);
}

.sub-badge {
  padding: 2px 8px;
  border-radius: 4px;
  background: var(--ed-vermilion-wash);
  color: var(--ed-vermilion-dark);
  font-size: 10.5px;
  font-weight: 600;
  flex-shrink: 0;
}

.sub-desc {
  margin: 0;
  font-size: 12px;
  line-height: 1.5;
  color: var(--ed-ink-3);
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
  color: var(--ed-ink-4);
}

.sub-arrow {
  color: var(--ed-prussian-text);
  flex-shrink: 0;
  opacity: 0.85;
}

/* ---------- 04 研学节奏与高频场景 ---------- */
.rhythm-grid {
  display: grid;
  grid-template-columns: minmax(0, 0.95fr) minmax(0, 1.05fr);
  gap: 28px;
  align-items: start;
}

.rhythm-rail {
  list-style: none;
  margin: 0;
  padding: 0 0 0 18px;
  border-left: 2px solid var(--ed-line-strong);
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.rhythm-item {
  position: relative;
  padding-left: 16px;
}

.rhythm-no {
  position: absolute;
  left: -31px;
  top: 2px;
  width: 24px;
  height: 24px;
  border-radius: 6px;
  background: var(--ed-paper);
  border: 1px solid var(--ed-prussian-border);
  color: var(--ed-prussian-text);
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.rhythm-copy h3 {
  margin: 0 0 4px;
  font-size: 15px;
  font-weight: 700;
  color: var(--ed-ink);
}

.rhythm-copy p {
  margin: 0;
  font-size: 13px;
  line-height: 1.65;
  color: var(--ed-ink-3);
}

.scenario-stack {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.scenario-card {
  padding: 18px 20px;
  border-radius: 8px;
  background: var(--ed-paper);
  border: 1px solid var(--ed-line);
}

.scenario-tag {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 4px;
  background: var(--ed-vermilion-wash);
  color: var(--ed-vermilion-dark);
  font-size: 11px;
  font-weight: 700;
  margin-bottom: 6px;
}

.scenario-card h3 {
  margin: 0 0 6px;
  font-size: 15.5px;
  color: var(--ed-ink);
}

.scenario-card p {
  margin: 0;
  font-size: 13px;
  line-height: 1.6;
  color: var(--ed-ink-3);
}

.device-strip {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 14px 18px;
  border-radius: 8px;
  background: var(--ed-prussian-wash);
  border: 1px solid var(--ed-prussian-border);
}

.device-icons {
  display: inline-flex;
  gap: 10px;
  color: var(--ed-prussian-text);
  flex-shrink: 0;
}

.device-strip p {
  margin: 0;
  font-size: 12.5px;
  color: var(--ed-ink-2);
}

/* ---------- 05 常见问题（非对称 2 列布局） ---------- */
.faq-layout {
  display: grid;
  grid-template-columns: minmax(0, 0.36fr) minmax(0, 0.64fr);
  gap: 28px;
  align-items: start;
}

.faq-aside h2 {
  margin: 0 0 8px;
  font-family: var(--font-sans);
  font-size: 26px;
  font-weight: 700;
  letter-spacing: -0.015em;
  color: var(--ed-ink);
}

.faq-aside > p {
  margin: 0 0 18px;
  font-size: 14px;
  line-height: 1.65;
  color: var(--ed-ink-3);
}

.faq-quick-box {
  padding: 18px;
  border-radius: 8px;
  background: var(--ed-alt);
  border: 1px solid var(--ed-line-strong);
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
  color: var(--ed-prussian-text);
}

.faq-quick-box p {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--ed-ink-3);
}

.faq-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.faq-item {
  border-radius: 10px;
  background: var(--ed-paper);
  border: 1px solid var(--ed-line);
  transition: border-color 160ms ease;
}

.faq-item.open {
  border-color: var(--ed-prussian);
}

.faq-question {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 16px 20px;
  border: none;
  background: transparent;
  text-align: left;
  font-size: 15px;
  font-weight: 600;
  color: var(--ed-ink);
  cursor: pointer;
}

.faq-chevron {
  flex-shrink: 0;
  color: var(--ed-ink-3);
  transition: transform 180ms ease;
}

.faq-item.open .faq-chevron {
  transform: rotate(180deg);
  color: var(--ed-prussian-text);
}

.faq-answer {
  padding: 0 20px 16px;
}

.faq-answer p {
  margin: 0;
  font-size: 13.5px;
  line-height: 1.7;
  color: var(--ed-ink-2);
}

/* ---------- 收尾邀约带与 3 列页脚 ---------- */
.closing-band {
  padding: 40px 24px 56px;
  border-top: 1px solid var(--ed-line);
  background: var(--ed-alt);
}

.closing-card {
  padding: 28px 32px;
  border-radius: 10px;
  background: var(--ed-paper);
  border: 1px solid var(--ed-prussian-border);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  flex-wrap: wrap;
}

.closing-card h2 {
  margin: 0 0 6px;
  font-family: var(--font-sans);
  font-size: 22px;
  font-weight: 700;
  letter-spacing: -0.01em;
  color: var(--ed-ink);
}

.closing-card p {
  margin: 0;
  font-size: 13.5px;
  color: var(--ed-ink-3);
}

.closing-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}

.site-footer {
  border-top: 1px solid var(--ed-line);
  background: var(--ed-bg);
  padding: 28px 24px;
}

.footer-shell {
  max-width: 1260px;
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
  color: var(--ed-ink);
  font-size: 13px;
}

.footer-brand {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: var(--ed-ink);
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
  color: var(--ed-prussian-text);
}

.footer-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.footer-tags span {
  padding: 3px 8px;
  border-radius: 4px;
  background: var(--ed-alt);
  border: 1px solid var(--ed-line);
  font-size: 11.5px;
  color: var(--ed-ink-3);
}

@media (max-width: 1080px) {
  .hero-grid,
  .folio-stage,
  .trust-layout,
  .rhythm-grid,
  .faq-layout {
    grid-template-columns: minmax(0, 1fr);
  }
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
    border-top: 1px solid var(--ed-line);
    background: var(--ed-paper);
  }
  .mobile-drawer > button {
    text-align: left;
    padding: 8px 4px;
    border: none;
    background: transparent;
    font-size: 14px;
    font-weight: 600;
    color: var(--ed-ink);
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

@media (max-width: 520px) {
  .hero-section {
    padding: 24px 16px 40px;
  }
  .editorial-section {
    padding: 40px 16px;
  }
  .hero-metrics {
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 8px;
    padding-top: 16px;
  }
  .metric-item strong {
    font-size: 13.5px;
  }
  .metric-item span {
    font-size: 11px;
  }
  .hotspot-tab .tab-sub {
    display: none;
  }
  .cand-grid,
  .prereq-chain-interactive,
  .subject-grid,
  .footer-shell {
    grid-template-columns: minmax(0, 1fr);
  }
  .closing-card {
    padding: 20px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .folio-tab,
  .subject-card,
  .btn-prussian-lg {
    transition: none;
  }
}
</style>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Compass,
  Cpu,
  ExternalLink,
  GitBranch,
  Layers,
  LogIn,
  Menu,
  Monitor,
  ScanLine,
  ShieldCheck,
  SlidersHorizontal,
  Smartphone,
  Tablet,
  X
} from 'lucide-vue-next'
import { useAuthStore } from '@/stores/auth'
import { useSubjectStore, DEFAULT_SUBJECT_PACKS } from '@/stores/subject'
import { reduceMotion, useCountUp, useMagnetic, useTilt } from '@/composables/useMotion'
import FlutedGlassBg from '@/components/motion/FlutedGlassBg.vue'
import BorderBeam from '@/components/motion/BorderBeam.vue'
import OpticalClickSpark from '@/components/motion/OpticalClickSpark.vue'
import MathText from '@/components/MathText.vue'

const router = useRouter()
const auth = useAuthStore()
const subjectStore = useSubjectStore()

const isAuthenticated = computed(() => auth.isAuthenticated)
const mobileMenuOpen = ref(false)

/* ---------- 动效引用：磁吸主 CTA + 光学灯箱微倾 + 数字滚入 ---------- */
const primaryCtaRef = ref<HTMLElement | null>(null)
const lightboxStageRef = ref<HTMLElement | null>(null)
useMagnetic(() => primaryCtaRef.value, 0.16)
useTilt(() => lightboxStageRef.value, 1.8)

const statsVisible = ref(false)
const countSubjects = useCountUp(() => (statsVisible.value ? 34 : 0), 760)
const countKps = useCountUp(() => (statsVisible.value ? 4649 : 0), 880)
const countCards = useCountUp(() => (statsVisible.value ? 41048 : 0), 960)
const countTests = useCountUp(() => (statsVisible.value ? 482 : 0), 820)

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
const curtainPos = ref(54) // % split: left=raw photo, right=OpenCV processed scan
const scanPulseKey = ref(0)
const isDraggingCurtain = ref(false)
const paperCanvasRef = ref<HTMLElement | null>(null)

const currentHotspot = computed(
  () => paperHotspots.find((h) => h.id === activeHotspotId.value) ?? paperHotspots[0]
)

function selectHotspot(id: string) {
  if (activeHotspotId.value === id) return
  activeHotspotId.value = id
  citationExpanded.value = true
  scanPulseKey.value += 1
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

/* ---------- 四阶段交互式工作流 ---------- */
interface WorkflowStage {
  index: string
  title: string
  subtitle: string
  metricLabel: string
  metricValue: string
  summary: string
  bullets: string[]
  codeBadge: string
}

const workflowStages: WorkflowStage[] = [
  {
    index: '01',
    title: '拍卷接入与光学脱敏',
    subtitle: '手机实拍 / 多页 PDF 入库前先去隐私、再拉正匀光',
    metricLabel: '预处理实测均值',
    metricValue: '195.33 ms / 页',
    summary:
      '业务侧重编码剥离 EXIF 定位信息，OpenCV 自动四点透视矫正、自适应光照归一化，并对页眉姓名学号区与左侧装订密封线遮罩。',
    bullets: [
      '12 页含透视样本实测：单双栏版面判定 100%，脱敏覆盖 72,140 暗色像素',
      '工作台提供原图 / 矫正脱敏弹性卷帘，外发云端模型前人眼二次复核',
      '16 张用户业务表全局挂载 user_id 拦截器，跨用户越权请求一律返回 404'
    ],
    codeBadge: 'EXIF Strip · OpenCV Warp · Tenant 404'
  },
  {
    index: '02',
    title: '快/精双档结构化还原',
    subtitle: '左侧窄条补检防漏题号，红笔批改与手写区独立分离',
    metricLabel: '快档题号切分 F1',
    metricValue: '1.000 · P50 3.81 s',
    summary:
      '快档走本地 CPU 轻量 OCR 实现秒级切分；精档对涂改、复杂手写与多行公式叠加逐题 VLM 复核（支持挂载 MinerU），两档共享下游结构化契约。',
    bullets: [
      '10 页 44 题基准实测：题号切分 F1 = 1.000，题干字符召回 99.19%',
      '置信度偏低区域自动标黄，推送双候选 LaTeX 校对抽屉由学习者定夺',
      'Redis + Celery 双队列解耦，八态任务机实时遥测且支持免 OCR 重跑归因'
    ],
    codeBadge: 'Fast CPU OCR · Precise VLM · 8-State FSM'
  },
  {
    index: '03',
    title: '三层防幻觉引用双校验',
    subtitle: '每条错因论断必须绑定本学科卡片并通过语义支撑下限',
    metricLabel: '44 条可控校验违规率',
    metricValue: '4.55% → 0.00%',
    summary:
      '先以 BM25 + 512 维 bge-small-zh FAISS 双通道召回分片知识卡，生成后强制校验引用 ID 100% 闭合且余弦相似度达标；仍不足则显式拒答。',
    bullets: [
      '34 个独立学科分片按需 LRU 常驻 ≤3 份，2 核 4 GB 单机无 GPU 可流畅检索',
      '44 条可控校验实验中引用 ID 违规率清零，证据不足时主动拒答（9.09%）',
      '工作台支持一键展开被引用知识卡片原文，所有诊断结论均可查证核对'
    ],
    codeBadge: 'BM25 + FAISS 512d · ID Closure · cos ≥ τ'
  },
  {
    index: '04',
    title: '先修溯源、FSRS 复习与导出',
    subtitle: '把单次错题变成可推演、可排程、可带走的个人资产',
    metricLabel: '全库知识图谱底座',
    metricValue: '4,649 考点 · 6,634 先修边',
    summary:
      '采用贝叶斯平滑 + 指数滑动估计掌握度并输出 ECE 校准误差；沿 3 层有向先修图定位上游欠账，接入 FSRS v4 间隔复习并支持多格式无锁定导出。',
    bullets: [
      '反事实先修沙盘：模拟补齐前置考点后对目标考点的预期增益排序',
      '三档递进变式（0.80 / 1.00 / 1.20）服务端批改，无标答原卷留人工复核',
      '一键导出可打印 A4 PDF 错题卷、带 [[Wikilink]] 的 Obsidian ZIP 与 Anki 卡包'
    ],
    codeBadge: 'Bayesian + ECE · 3-Hop DAG · FSRS v4'
  }
]

const activeStageIdx = ref(0)
const currentStage = computed(() => workflowStages[activeStageIdx.value])

/* ---------- 34 学科可插拔矩阵 ---------- */
type StageFilter = 'all' | 'university' | 'high' | 'middle' | 'primary'
const stageFilter = ref<StageFilter>('university')

const stageTabs: Array<{ id: StageFilter; label: string; count: number }> = [
  { id: 'university', label: '大学自建原创', count: 11 },
  { id: 'high', label: '高中分片', count: 9 },
  { id: 'middle', label: '初中分片', count: 9 },
  { id: 'primary', label: '小学分片', count: 5 },
  { id: 'all', label: '全部 34 科', count: 34 }
]

const latencyMap: Record<string, string> = {
  college_math: '1.36 ms',
  linear_algebra: '1.28 ms',
  probability_stats: '0.76 ms',
  discrete_math: '0.75 ms',
  database_systems: '0.82 ms',
  software_engineering: '0.84 ms',
  cs_408: '5.80 ms',
  college_physics: '13.41 ms',
  digital_circuit: '13.59 ms',
  analog_circuit: '15.24 ms',
  programming: '13.44 ms'
}

const stageMatchMap: Record<StageFilter, string> = {
  all: '',
  university: '大学 / 考研',
  high: '高中',
  middle: '初中',
  primary: '小学'
}

function isUniversityPack(stage: string): boolean {
  return stage === '大学 / 考研' || stage === 'university'
}

const filteredSubjects = computed(() => {
  const list = DEFAULT_SUBJECT_PACKS
  if (stageFilter.value === 'all') return list
  const target = stageMatchMap[stageFilter.value]
  return list.filter((p) => p.stage === target)
})

/* ---------- 竞品三线对比 ---------- */
const comparisonRows = [
  {
    dim: '原卷定位与结构化',
    ocr: '整页纯文本/PDF，题干与手写作答混排',
    llm: '单次对话解释，不保留题框坐标',
    book: '手工框选裁剪，整理多页卷耗时高',
    ours: '自动双栏切分 + 像素 bbox 坐标锚定，点错因高亮原卷'
  },
  {
    dim: '解析依据与防幻觉',
    ocr: '无学科知识映射与错因诊断能力',
    llm: '自由生成，冷门专业课易跨纲编造',
    book: '手工填考点标签，缺少标准卡片对照',
    ours: '34 学科分片检索 + ID 闭合与语义支撑双校验，弱证据拒答'
  },
  {
    dim: '识别误差控制权',
    ocr: '公式乱码需通篇肉眼通读手改',
    llm: '顺着误识题干一本正经推导',
    book: '纯静态图片存底，无法公式编辑',
    ours: '低置信区域标黄 + 双候选 LaTeX 校对并写回档案重算'
  },
  {
    dim: '根因追踪与数据归属',
    ocr: '导出即结束，无学情状态追踪',
    llm: '对话流彼此孤立，难积累长期趋势',
    book: '按时间/手工标签回顾，缺先修排序',
    ours: '3 层先修链 + FSRS 排程 + PDF / Obsidian / Anki 无锁定导出'
  }
]

/* ---------- 滚动入场观察 ---------- */
const revealedSections = ref<Record<string, boolean>>({})
const motionReady = ref(false)
let observer: IntersectionObserver | null = null

onMounted(() => {
  statsVisible.value = true
  if (typeof window === 'undefined' || reduceMotion() || !('IntersectionObserver' in window)) {
    revealedSections.value = { flow: true, subjects: true, compare: true, devices: true, truth: true }
    return
  }
  motionReady.value = true
  observer = new IntersectionObserver(
    (entries) => {
      for (const entry of entries) {
        if (entry.isIntersecting) {
          const id = (entry.target as HTMLElement).dataset.reveal
          if (id) revealedSections.value = { ...revealedSections.value, [id]: true }
          observer?.unobserve(entry.target)
        }
      }
    },
    { threshold: 0.1, rootMargin: '0px 0px -24px 0px' }
  )
  document.querySelectorAll<HTMLElement>('[data-reveal]').forEach((el) => observer?.observe(el))
})

onBeforeUnmount(() => {
  observer?.disconnect()
})

/* ---------- 导航与快速入口 ---------- */
function enterWorkspace() {
  if (auth.isAuthenticated) {
    router.push('/dashboard')
    return
  }
  router.push('/login')
}

function enterDemoMode(targetPath = '/dashboard') {
  auth.enterDemoMode()
  if (targetPath.startsWith('/task/106')) {
    subjectStore.setActiveSubject('college_math')
  }
  router.push(targetPath)
}

function jumpSection(id: string) {
  mobileMenuOpen.value = false
  const el = document.getElementById(id)
  if (el) el.scrollIntoView({ behavior: reduceMotion() ? 'auto' : 'smooth' })
}
</script>

<template>
  <div class="lp-root" :class="{ 'js-motion': motionReady }">
    <OpticalClickSpark />

    <!-- 顶部单行导航（与工作台深海蓝灰无缝衔接） -->
    <header class="lp-nav">
      <div class="lp-container lp-nav__inner">
        <a class="lp-brand" href="#top" @click.prevent="jumpSection('top')">
          <span class="lp-brand__seal" aria-hidden="true">知</span>
          <span class="lp-brand__text">
            <strong>知阅启思</strong>
            <small>多模态课程文档研学平台</small>
          </span>
        </a>

        <nav class="lp-nav__links" aria-label="主导航">
          <a href="#workflow" @click.prevent="jumpSection('workflow')">工作闭环</a>
          <a href="#subjects" @click.prevent="jumpSection('subjects')">34 学科底座</a>
          <a href="#comparison" @click.prevent="jumpSection('comparison')">方案差异</a>
          <a href="#benchmarks" @click.prevent="jumpSection('benchmarks')">实测与边界</a>
        </nav>

        <div class="lp-nav__actions">
          <button
            v-if="isAuthenticated"
            type="button"
            class="lp-btn lp-btn--primary"
            @click="enterWorkspace"
          >
            <span>返回工作台</span>
            <ArrowRight :size="15" />
          </button>
          <template v-else>
            <button type="button" class="lp-btn lp-btn--ghost" @click="router.push('/login')">
              <LogIn :size="15" />
              <span>登录 / 注册</span>
            </button>
            <button type="button" class="lp-btn lp-btn--primary" @click="enterDemoMode('/task/106')">
              <span>离线体验</span>
              <ArrowRight :size="15" />
            </button>
          </template>
          <button
            type="button"
            class="lp-nav__burger"
            :aria-label="mobileMenuOpen ? '关闭菜单' : '打开菜单'"
            @click="mobileMenuOpen = !mobileMenuOpen"
          >
            <X v-if="mobileMenuOpen" :size="20" />
            <Menu v-else :size="20" />
          </button>
        </div>
      </div>

      <div v-if="mobileMenuOpen" class="lp-mobile-drawer">
        <a href="#workflow" @click.prevent="jumpSection('workflow')">工作闭环</a>
        <a href="#subjects" @click.prevent="jumpSection('subjects')">34 学科底座</a>
        <a href="#comparison" @click.prevent="jumpSection('comparison')">方案差异</a>
        <a href="#benchmarks" @click.prevent="jumpSection('benchmarks')">实测与边界</a>
        <div class="lp-mobile-drawer__btns">
          <button type="button" class="lp-btn lp-btn--ghost" @click="router.push('/login')">账号登录 / 注册</button>
          <button type="button" class="lp-btn lp-btn--primary" @click="enterDemoMode('/task/106')">离线体验实拍卷</button>
        </div>
      </div>
    </header>

    <!-- 首屏：深海蓝晒光学看片台（1280x800 首屏完整呈现） -->
    <section id="top" class="lp-hero">
      <div class="lp-hero__bg" aria-hidden="true">
        <FlutedGlassBg />
        <div class="lp-hero__grid" />
        <div class="lp-hero__fade" />
      </div>

      <div class="lp-container lp-hero__layout">
        <!-- 左栏：叙事、主行动与光学遥测数字 -->
        <div class="lp-hero__copy">
          <p class="lp-hero__context">
            <span class="lp-telemetry-dot" aria-hidden="true" />
            <span>面向大学生课程试卷与手写笔记的端云研学工作台</span>
          </p>

          <h1 class="lp-hero__title">
            把拍下的试卷，<br />
            变成可溯源的认知档案
          </h1>

          <p class="lp-hero__lead">
            拍下纸质试卷后自动完成光学矫正、页眉脱敏与双栏切题，经学科知识卡片双校验定位错因并沿三层先修链溯源，人工校对后直连间隔复习。
          </p>

          <div class="lp-hero__cta">
            <button
              ref="primaryCtaRef"
              type="button"
              class="lp-btn lp-btn--primary lp-btn--lg magnetic sheen"
              @click="enterDemoMode('/task/106')"
            >
              <span>一键离线体验工作台</span>
              <ArrowRight :size="16" />
            </button>
            <a
              href="/login"
              class="lp-hero__sublink"
              @click.prevent="enterWorkspace"
            >
              <span>{{ isAuthenticated ? '进入我的工作台' : '账号登录 / 注册' }}</span>
              <ArrowRight :size="15" />
            </a>
          </div>

          <div class="lp-hero__metrics" aria-label="核心实测基线">
            <div class="lp-metric-cell">
              <strong class="lp-mono">{{ Math.round(countSubjects) }} 科 / {{ Math.round(countKps).toLocaleString() }}</strong>
              <span>学科分片与知识点</span>
            </div>
            <div class="lp-metric-cell">
              <strong class="lp-mono lp-accent-jade">0.00%</strong>
              <span>可控校验违规引用</span>
            </div>
            <div class="lp-metric-cell">
              <strong class="lp-mono">{{ Math.round(countTests) }} 项</strong>
              <span>全栈自动化回归通过</span>
            </div>
          </div>
        </div>

        <!-- 右栏：真实高数期中实拍卷互动看片灯箱 -->
        <div ref="lightboxStageRef" class="lp-lightbox tilt">
          <BorderBeam :duration="10" color-from="#38BDF8" color-to="#2DD4BF" :border-width="1.2" />

          <!-- 灯箱顶栏：题号热区切换 + 卷帘预设 + 档位 -->
          <div class="lp-lightbox__bar">
            <div class="lp-hotspot-tabs" role="tablist" aria-label="真实试卷题号切换">
              <button
                v-for="item in paperHotspots"
                :key="item.id"
                type="button"
                role="tab"
                :aria-selected="activeHotspotId === item.id"
                class="lp-hotspot-tab"
                :class="{
                  'is-active': activeHotspotId === item.id,
                  'is-half': item.status === 'half',
                  'is-review': item.status === 'review'
                }"
                @click="selectHotspot(item.id)"
              >
                <span class="lp-hotspot-tab__dot" />
                <span>{{ item.qidLabel }} · {{ item.shortTitle }}</span>
              </button>
            </div>

            <div class="lp-mode-switch" role="group" aria-label="解析档位切换">
              <button
                type="button"
                class="lp-mode-btn"
                :class="{ 'is-active': activeMode === 'fast' }"
                @click="activeMode = 'fast'"
              >
                快档
              </button>
              <button
                type="button"
                class="lp-mode-btn"
                :class="{ 'is-active': activeMode === 'precise' }"
                @click="activeMode = 'precise'"
              >
                精档
              </button>
            </div>
          </div>

          <!-- 灯箱主画布：左真实实拍卷弹性卷帘 + 右实时归因与先修链 -->
          <div class="lp-lightbox__grid">
            <!-- 左：真实拍摄《高等数学 a-2》原图 vs OpenCV 矫正扫描卷帘 -->
            <div class="lp-paper-pane">
              <div class="lp-paper-pane__head">
                <span class="lp-mono">《高等数学 a-2》实拍扫描</span>
                <div class="lp-curtain-presets" role="group" aria-label="卷帘对比位置">
                  <button type="button" :class="{ 'is-active': curtainPos >= 90 }" @click="setCurtainPreset(95)">原图</button>
                  <button type="button" :class="{ 'is-active': curtainPos > 15 && curtainPos < 90 }" @click="setCurtainPreset(52)">对比</button>
                  <button type="button" :class="{ 'is-active': curtainPos <= 15 }" @click="setCurtainPreset(5)">扫描</button>
                </div>
              </div>

              <div
                ref="paperCanvasRef"
                class="lp-paper-frame"
                @pointerdown="onCurtainPointerDown"
                @pointermove="onCurtainPointerMove"
                @pointerup="onCurtainPointerUp"
                @pointercancel="onCurtainPointerUp"
              >
                <!-- 底层：OpenCV 光学矫正白平衡扫描版 -->
                <img
                  src="/samples/college-math-real-processed.png"
                  alt="高等数学期中考试 A 卷光学矫正扫描版"
                  class="lp-paper-img"
                  draggable="false"
                />
                <!-- 上层：手机实拍原图（按卷帘位置裁剪） -->
                <img
                  src="/samples/college-math-real.png"
                  alt="高等数学期中考试 A 卷实拍原图"
                  class="lp-paper-img lp-paper-img--raw"
                  :style="{ clipPath: `inset(0 ${100 - curtainPos}% 0 0)` }"
                  draggable="false"
                />

                <!-- 单次光学扫描光束（切题时触发） -->
                <div :key="scanPulseKey" class="lp-scan-beam" aria-hidden="true" />

                <!-- 全部真实题号热区框 -->
                <button
                  v-for="spot in paperHotspots"
                  :key="spot.id"
                  type="button"
                  class="lp-bbox"
                  :class="{
                    'is-active': spot.id === activeHotspotId,
                    'is-half': spot.status === 'half',
                    'is-review': spot.status === 'review'
                  }"
                  :style="{
                    left: `${spot.bbox.x}%`,
                    top: `${spot.bbox.y}%`,
                    width: `${spot.bbox.w}%`,
                    height: `${spot.bbox.h}%`
                  }"
                  :aria-label="`定位到${spot.qidLabel} ${spot.shortTitle}`"
                  @pointerdown.stop
                  @click.stop="selectHotspot(spot.id)"
                >
                  <span class="lp-bbox__tag">{{ spot.qidLabel }}</span>
                </button>

                <!-- 弹性卷帘分割线与拖拽手柄 -->
                <div class="lp-curtain-line" :style="{ left: `${curtainPos}%` }" aria-hidden="true">
                  <span class="lp-curtain-handle">
                    <SlidersHorizontal :size="12" />
                  </span>
                </div>

                <span class="lp-paper-badge lp-paper-badge--left">实拍原图</span>
                <span class="lp-paper-badge lp-paper-badge--right">OpenCV 矫正</span>
              </div>

              <div class="lp-paper-pane__foot lp-mono">
                <span>OCR {{ currentHotspot.ocrConf }} · 拖动卷帘对比原图与矫正图</span>
              </div>
            </div>

            <!-- 右：同步双校验归因与 3 层先修链 -->
            <div class="lp-diag-pane">
              <div class="lp-diag-pane__head">
                <span
                  class="lp-status-pill"
                  :class="{
                    'is-half': currentHotspot.status === 'half',
                    'is-review': currentHotspot.status === 'review',
                    'is-correct': currentHotspot.status === 'correct'
                  }"
                >
                  {{ currentHotspot.qidLabel }}，{{ currentHotspot.statusLabel.replace(' · ', '，') }}
                </span>
                <span class="lp-sim-pill lp-mono">
                  <ShieldCheck :size="13" />
                  sim {{ currentHotspot.supportSim.toFixed(3) }} 闭合
                </span>
              </div>

              <div class="lp-diag-stem">
                <MathText :content="currentHotspot.stemTex" />
              </div>

              <div class="lp-diag-answer">
                <span class="lp-diag-answer__lbl">识别作答</span>
                <MathText :content="currentHotspot.answerTex" />
              </div>

              <p class="lp-diag-advice">
                <MathText :content="currentHotspot.advice" />
              </p>

              <!-- 可展开引用知识卡 -->
              <div class="lp-citation-box">
                <button
                  type="button"
                  class="lp-citation-toggle"
                  @click="citationExpanded = !citationExpanded"
                >
                  <span class="lp-mono">[{{ currentHotspot.citationCode }}]</span>
                  <span class="lp-citation-src">{{ currentHotspot.citationSource }}</span>
                  <ChevronUp v-if="citationExpanded" :size="14" />
                  <ChevronDown v-else :size="14" />
                </button>
                <p v-if="citationExpanded" class="lp-citation-body">
                  {{ currentHotspot.citationBody }}
                </p>
              </div>

              <!-- 3 层先修根因链 -->
              <div class="lp-prereq-block">
                <div class="lp-prereq-block__title">
                  <GitBranch :size="13" />
                  <span>三层先修根因回溯</span>
                </div>
                <div
                  v-for="node in currentHotspot.prereqChain"
                  :key="node.name"
                  class="lp-prereq-row"
                >
                  <span class="lp-prereq-row__name" :class="{ 'is-weak': node.isWeak }">{{ node.name }}</span>
                  <span class="lp-prereq-bar">
                    <span
                      class="lp-prereq-bar__fill"
                      :class="{ 'is-weak': node.isWeak }"
                      :style="{ transform: `scaleX(${node.mastery / 100})` }"
                    />
                  </span>
                  <span class="lp-prereq-row__val lp-mono">{{ node.mastery }}%</span>
                </div>
              </div>

              <div class="lp-diag-pane__foot">
                <span class="lp-mode-note">{{ activeMode === 'fast' ? currentHotspot.fastNote : currentHotspot.preciseNote }}</span>
                <button
                  type="button"
                  class="lp-link-btn"
                  data-spark="vermilion"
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

    <!-- 第 2 节：交互式四阶段闭环 -->
    <section
      id="workflow"
      class="lp-section lp-reveal"
      :class="{ 'is-visible': revealedSections.flow }"
      data-reveal="flow"
    >
      <div class="lp-container">
        <div class="lp-section__head">
          <div>
            <h2>一条把纸质资料从头理到尾的工程闭环</h2>
            <p>不把试卷拆成一次性聊天记录，每个环节产出可核对坐标、可校验依据与可延续的学情状态。</p>
          </div>
        </div>

        <div class="lp-stepper">
          <div class="lp-stepper__track" role="tablist" aria-label="研学闭环四阶段">
            <button
              v-for="(st, idx) in workflowStages"
              :key="st.index"
              type="button"
              role="tab"
              :aria-selected="activeStageIdx === idx"
              class="lp-step-btn"
              :class="{ 'is-active': activeStageIdx === idx }"
              @click="activeStageIdx = idx"
            >
              <span class="lp-step-btn__num lp-mono">{{ st.index }}</span>
              <span class="lp-step-btn__title">{{ st.title }}</span>
            </button>
          </div>

          <div class="lp-stage-panel" data-spotlight>
            <div class="lp-stage-panel__main">
              <h3>{{ currentStage.title }}</h3>
              <p class="lp-stage-panel__sub">{{ currentStage.subtitle }}</p>
              <p class="lp-stage-panel__desc">{{ currentStage.summary }}</p>
              <ul class="lp-stage-list">
                <li v-for="b in currentStage.bullets" :key="b">
                  <CheckCircle2 :size="15" class="lp-check-ico" />
                  <span>{{ b }}</span>
                </li>
              </ul>
            </div>

            <div class="lp-stage-panel__gauge">
              <span class="lp-gauge__lbl">{{ currentStage.metricLabel }}</span>
              <strong class="lp-gauge__val lp-mono">{{ currentStage.metricValue }}</strong>
              <div class="lp-gauge__progress" aria-hidden="true">
                <span :style="{ transform: `scaleX(${(activeStageIdx + 1) / workflowStages.length})` }" />
              </div>
              <span class="lp-gauge__hint">阶段 {{ activeStageIdx + 1 }} / {{ workflowStages.length }} · 可点选任意节点切换</span>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- 第 3 节：34 学科可插拔分片知识底座 -->
    <section
      id="subjects"
      class="lp-section lp-section--tinted lp-reveal"
      :class="{ 'is-visible': revealedSections.subjects }"
      data-reveal="subjects"
    >
      <div class="lp-container">
        <div class="lp-section__head">
          <div>
            <h2>34 个独立学科分片，代码与知识完全解耦</h2>
            <p>
              11 门大学理工科核心课程全部自建原创，搭配 23 门 K-12 扩展分片，合计
              <strong class="lp-mono">{{ Math.round(countCards).toLocaleString() }}</strong>
              张原子知识卡片；单机按需 LRU 常驻 ≤3 个分片。
            </p>
          </div>

          <div class="lp-filter-tabs" role="tablist" aria-label="按学段筛选学科分片">
            <button
              v-for="tab in stageTabs"
              :key="tab.id"
              type="button"
              role="tab"
              :aria-selected="stageFilter === tab.id"
              class="lp-filter-tab"
              :class="{ 'is-active': stageFilter === tab.id }"
              @click="stageFilter = tab.id"
            >
              <span>{{ tab.label }}</span>
              <small class="lp-mono">{{ tab.count }}</small>
            </button>
          </div>
        </div>

        <div class="lp-subject-grid">
          <article
            v-for="pack in filteredSubjects"
            :key="pack.code"
            class="lp-subject-card"
            :class="{ 'is-univ': isUniversityPack(pack.stage) }"
            data-spotlight
          >
            <div class="lp-subject-card__top">
              <strong>{{ pack.name }}</strong>
              <span class="lp-subject-badge" :class="{ 'is-univ': isUniversityPack(pack.stage) }">
                {{ isUniversityPack(pack.stage) ? '自建原创' : pack.stage }}
              </span>
            </div>
            <div class="lp-subject-card__code lp-mono">{{ pack.code }}</div>
            <div class="lp-subject-card__stats lp-mono">
              <span>{{ pack.kpCount }} 考点</span>
              <span>{{ pack.chunkCount.toLocaleString() }} 卡片</span>
              <span v-if="latencyMap[pack.code]" class="lp-accent-jade">{{ latencyMap[pack.code] }}</span>
              <span v-else>{{ pack.edgeCount }} 先修边</span>
            </div>
          </article>
        </div>
      </div>
    </section>

    <!-- 第 4 节：方案差异对比（学术三线表）与三端形态 -->
    <section
      id="comparison"
      class="lp-section lp-reveal"
      :class="{ 'is-visible': revealedSections.compare }"
      data-reveal="compare"
    >
      <div class="lp-container">
        <div class="lp-section__head">
          <div>
            <h2>相比扫描工具、对话大模型与常规错题本</h2>
            <p>不替代你思考，而是把重复的切题、核对、归档与排程交给系统，把知情权与仲裁权留在你手里。</p>
          </div>
        </div>

        <div class="lp-table-wrap">
          <table class="lp-table">
            <thead>
              <tr>
                <th>能力维度</th>
                <th>普通 OCR / 扫描软件</th>
                <th>通用多模态对话模型</th>
                <th>常规错题本 / 卡片工具</th>
                <th class="lp-table__ours">知阅启思（本项目）</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in comparisonRows" :key="row.dim">
                <td class="lp-table__dim">{{ row.dim }}</td>
                <td>{{ row.ocr }}</td>
                <td>{{ row.llm }}</td>
                <td>{{ row.book }}</td>
                <td class="lp-table__ours-cell">{{ row.ours }}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <!-- 三端差异化形态（非对称 4fr / 8fr 规格条，拒绝均分三卡片） -->
        <div class="lp-devices">
          <div class="lp-devices__intro">
            <h3>同一套 PWA，三端不同交互分工</h3>
            <p>不是把桌面端机械缩进手机，而是按真实自习动线拆开拍卷、演算与精校三种姿势。</p>
          </div>
          <div class="lp-devices__list">
            <div class="lp-device-row">
              <div class="lp-device-row__icon"><Smartphone :size="18" /></div>
              <div class="lp-device-row__body">
                <strong>手机端（≤640 px）· 随拍与碎片复习</strong>
                <p>底部 5 槽导航 + 中央拍卷快门 + 触控手势 FSRS 闪卡，考完即拍即存。</p>
              </div>
            </div>
            <div class="lp-device-row">
              <div class="lp-device-row__icon"><Tablet :size="18" /></div>
              <div class="lp-device-row__body">
                <strong>平板端（≤1024 px）· 手写演算复盘</strong>
                <p>自动收起窄图标侧栏，归因台内置手写草稿板，边看原卷边重新推导。</p>
              </div>
            </div>
            <div class="lp-device-row">
              <div class="lp-device-row__icon"><Monitor :size="18" /></div>
              <div class="lp-device-row__body">
                <strong>桌面端（&gt;1024 px）· 精密双栏看片与星图</strong>
                <p>可拖拽双栏看片台、原图/脱敏弹性卷帘、双候选 LaTeX 校对与 3D 知识星图。</p>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- 第 5 节：实测基线与诚实边界 -->
    <section
      id="benchmarks"
      class="lp-section lp-section--tinted lp-reveal"
      :class="{ 'is-visible': revealedSections.truth }"
      data-reveal="truth"
    >
      <div class="lp-container">
        <div class="lp-truth-grid">
          <div class="lp-truth-panel">
            <div class="lp-truth-panel__head">
              <Cpu :size="17" />
              <h3>已实测运行数据（标明硬件口径）</h3>
            </div>
            <p class="lp-truth-panel__note">
              本地普通无独显笔记本与 2 核 4 GB 单机公网加密服务器分层实测，所有数字均可对照源码与回归记录复核：
            </p>
            <div class="lp-bench-rows">
              <div class="lp-bench-row">
                <span>10 页 44 题快档题号切分 F1</span>
                <strong class="lp-mono lp-accent-jade">1.000</strong>
              </div>
              <div class="lp-bench-row">
                <span>快档单页视觉耗时（本地处理器）</span>
                <strong class="lp-mono">P50 3.81 s / P95 6.13 s</strong>
              </div>
              <div class="lp-bench-row">
                <span>44 条可控校验引用违规率</span>
                <strong class="lp-mono lp-accent-jade">4.55% → 0.00%</strong>
              </div>
              <div class="lp-bench-row">
                <span>高频读接口 20 并发压测</span>
                <strong class="lp-mono">0 失败，P95 18 至 41 ms</strong>
              </div>
              <div class="lp-bench-row">
                <span>全栈自动化回归用例（前端/后端/AI）</span>
                <strong class="lp-mono">61 + 161 + 259 项通过</strong>
              </div>
            </div>
          </div>

          <div class="lp-truth-panel lp-truth-panel--boundary">
            <div class="lp-truth-panel__head">
              <Compass :size="17" />
              <h3>坦诚说明当前边界与后续演进</h3>
            </div>
            <p class="lp-truth-panel__note">
              不拿演示效果冒充全量承诺，以下边界在工作台与计划书中均如实提示：
            </p>
            <ul class="lp-boundary-list">
              <li>
                <strong>手写识别与长解答切片：</strong>历史手写标注样本召回为 83.8% 至 84.9%，复杂连笔需借助精档视觉复核与双候选人工校对把关。
              </li>
              <li>
                <strong>非标准草稿隐私遮蔽：</strong>固定页眉与密封线遮罩适配规范试卷，自由草稿建议外发云端模型前通过卷帘复核。
              </li>
              <li>
                <strong>语料与扩展边界：</strong>11 门大学理工科为团队自建原创，23 门基础学段分片遵循署名非商用协议，仅作非商用底座演示。
              </li>
              <li>
                <strong>待补外部真机与试用数据：</strong>真实手机号短信收码、安卓真机开放能力及小范围大学生对照试用排期于复赛阶段推进。
              </li>
            </ul>
          </div>
        </div>
      </div>
    </section>

    <!-- 底部收口行动区 -->
    <footer class="lp-footer">
      <div class="lp-container lp-footer__inner">
        <div class="lp-footer__cta">
          <h2>先用一份真实的高等数学实拍卷试一试</h2>
          <p>无需注册即可进入离线完整工作台，亲自拖动卷帘、展开引用卡片、推演先修链并导出学习资产。</p>
        </div>
        <div class="lp-footer__btns">
          <button type="button" class="lp-btn lp-btn--primary lp-btn--lg sheen" @click="enterDemoMode('/task/106')">
            <ScanLine :size="16" />
            <span>打开高数实拍卷归因台</span>
          </button>
          <button type="button" class="lp-btn lp-btn--outline lp-btn--lg" @click="enterWorkspace">
            <Layers :size="16" />
            <span>{{ isAuthenticated ? '进入工作台看板' : '登录我的学习档案' }}</span>
          </button>
        </div>
      </div>
      <div class="lp-container lp-footer__bar">
        <span>知阅启思，多模态课程文档智能研学平台</span>
        <span>第二十届全国大学生软件创新大赛，赛题一：AI 赋能学习生产力</span>
      </div>
    </footer>
  </div>
</template>

<style>
/* 使用全局 tokens.css 深海蓝灰命令中心体系，首页专属微调变量全部收敛到 :root */
:root {
  --lp-max-w: 1240px;
  --lp-nav-h: 64px;
  --lp-ease: cubic-bezier(0.2, 0, 0, 1);
  --lp-ink-bright: #f2f7fd;
  --lp-nav-bg: rgba(20, 30, 43, 0.86);
  --lp-seal-highlight: rgba(237, 245, 254, 0.22);
  --lp-primary-border: rgba(56, 189, 248, 0.42);
  --lp-hero-fade-top: rgba(20, 30, 43, 0.16);
  --lp-hero-fade-mid: rgba(20, 30, 43, 0.86);
  --lp-jade-glow: rgba(45, 212, 191, 0.7);
  --lp-paper-stage-bg: #0f1724;
  --lp-paper-sheet-bg: #f6f8fb;
  --lp-scan-head: rgba(56, 189, 248, 0.34);
  --lp-scan-zero: rgba(56, 189, 248, 0);
  --lp-bbox-ok-border: rgba(45, 212, 191, 0.72);
  --lp-bbox-ok-bg: rgba(45, 212, 191, 0.07);
  --lp-bbox-ok-tag: #0f766e;
  --lp-bbox-half-border: rgba(244, 63, 94, 0.85);
  --lp-bbox-half-bg: rgba(244, 63, 94, 0.1);
  --lp-bbox-review-border: rgba(245, 183, 49, 0.85);
  --lp-bbox-review-bg: rgba(245, 183, 49, 0.1);
  --lp-bbox-review-tag: #b45309;
  --lp-bbox-active-ring: rgba(56, 189, 248, 0.32);
  --lp-bbox-half-ring: rgba(244, 63, 94, 0.34);
  --lp-curtain-glow: rgba(56, 189, 248, 0.65);
  --lp-badge-bg: rgba(15, 23, 36, 0.8);
  --lp-rose-text: #fda4af;
  --lp-amber-text: #fcd34d;
  --lp-answer-bg: rgba(47, 148, 234, 0.1);
  --lp-table-ours-head: rgba(47, 148, 234, 0.12);
  --lp-table-ours-cell: rgba(47, 148, 234, 0.06);
}
</style>

<style scoped>
.lp-root {
  min-height: 100vh;
  background-color: var(--bg-canvas);
  color: var(--ink-primary);
  font-family: var(--font-sans);
  overflow-x: clip;
}

.lp-container {
  width: 100%;
  max-width: var(--lp-max-w);
  margin: 0 auto;
  padding: 0 24px;
}

.lp-mono {
  font-family: var(--font-mono);
  font-variant-numeric: tabular-nums;
}

.lp-accent-jade {
  color: var(--jade);
}

/* ==================== 导航栏 ==================== */
.lp-nav {
  position: sticky;
  top: 0;
  z-index: 40;
  height: var(--lp-nav-h);
  background: var(--lp-nav-bg);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border-bottom: 1px solid var(--border-hairline);
}

.lp-nav__inner {
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
}

.lp-brand {
  display: inline-flex;
  align-items: center;
  gap: 12px;
  text-decoration: none;
  color: var(--ink-primary);
}

.lp-brand__seal {
  width: 32px;
  height: 32px;
  border-radius: var(--radius-md);
  background: var(--brand-indigo);
  color: var(--lp-ink-bright);
  font-family: var(--font-display-serif);
  font-size: 16px;
  font-weight: 700;
  display: grid;
  place-items: center;
  box-shadow: inset 0 1px 0 var(--lp-seal-highlight);
}

.lp-brand__text {
  display: flex;
  flex-direction: column;
  line-height: 1.2;
}

.lp-brand__text strong {
  font-size: 15px;
  font-weight: 600;
  letter-spacing: 0.02em;
}

.lp-brand__text small {
  font-size: 11px;
  color: var(--ink-muted);
}

.lp-nav__links {
  display: flex;
  align-items: center;
  gap: 28px;
}

.lp-nav__links a {
  color: var(--ink-secondary);
  text-decoration: none;
  font-size: 14px;
  white-space: nowrap;
  transition: color 150ms ease-out;
}

.lp-nav__links a:hover,
.lp-nav__links a:focus-visible {
  color: var(--accent-indigo);
  outline: none;
}

.lp-nav__actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

.lp-nav__burger {
  display: none;
  width: 40px;
  height: 40px;
  border: 1px solid var(--border-hairline);
  border-radius: var(--radius-md);
  background: var(--bg-surface);
  color: var(--ink-primary);
  cursor: pointer;
  align-items: center;
  justify-content: center;
}

.lp-mobile-drawer {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 16px 24px 20px;
  background: var(--bg-surface);
  border-bottom: 1px solid var(--border-strong);
}

.lp-mobile-drawer a {
  color: var(--ink-secondary);
  text-decoration: none;
  font-size: 15px;
  padding: 8px 0;
}

.lp-mobile-drawer__btns {
  display: flex;
  gap: 12px;
  margin-top: 4px;
}

/* ==================== 统一按钮体系（含 0.96 按压回弹） ==================== */
.lp-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  height: 36px;
  padding: 0 16px;
  border-radius: var(--radius-md);
  font-size: 14px;
  font-weight: 500;
  white-space: nowrap;
  cursor: pointer;
  border: 1px solid transparent;
  transition:
    transform 150ms ease-out,
    background-color 150ms ease-out,
    border-color 150ms ease-out,
    color 150ms ease-out;
}

.lp-btn:not(:disabled):active {
  transform: scale(0.96);
}

.lp-btn:focus-visible {
  outline: 2px solid var(--accent-indigo);
  outline-offset: 2px;
}

.lp-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.lp-btn--lg {
  height: 44px;
  padding: 0 20px;
  font-size: 15px;
}

.lp-btn--primary {
  background-color: var(--brand-indigo);
  color: var(--lp-ink-bright);
  border-color: var(--lp-primary-border);
}

.lp-btn--primary:hover {
  background-color: var(--brand-indigo-hover);
}

.lp-btn--ghost {
  background-color: transparent;
  color: var(--ink-secondary);
  border-color: var(--border-hairline);
}

.lp-btn--ghost:hover {
  color: var(--ink-primary);
  border-color: var(--border-strong);
  background-color: var(--bg-surface);
}

.lp-btn--outline {
  background-color: transparent;
  color: var(--ink-primary);
  border-color: var(--border-strong);
}

.lp-btn--outline:hover {
  border-color: var(--accent-indigo);
  background-color: var(--bg-surface);
}

/* ==================== 首屏：光学暗室看片台 ==================== */
.lp-hero {
  position: relative;
  padding: 40px 0 56px;
  border-bottom: 1px solid var(--border-hairline);
  overflow: hidden;
}

.lp-hero__bg {
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 0;
}

.lp-hero__bg :deep(.fluted-glass) {
  opacity: 0.48;
}

.lp-hero__grid {
  position: absolute;
  inset: 0;
  background-image:
    linear-gradient(to right, var(--blueprint-grid) 1px, transparent 1px),
    linear-gradient(to bottom, var(--blueprint-grid) 1px, transparent 1px);
  background-size: 32px 32px;
}

.lp-hero__fade {
  position: absolute;
  inset: 0;
  background: linear-gradient(180deg, var(--lp-hero-fade-top) 0%, var(--lp-hero-fade-mid) 82%, var(--bg-canvas) 100%);
}

.lp-hero__layout {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: minmax(0, 4.4fr) minmax(0, 7.6fr);
  gap: 32px;
  align-items: center;
}

.lp-hero__context {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: var(--accent-indigo);
  margin: 0 0 16px;
}

.lp-telemetry-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background-color: var(--jade);
  box-shadow: 0 0 8px var(--lp-jade-glow);
}

.lp-hero__title {
  font-family: var(--font-display-serif);
  font-size: clamp(2rem, 3.2vw, 3rem);
  line-height: 1.2;
  font-weight: 700;
  color: var(--ink-primary);
  text-wrap: balance;
  margin: 0 0 16px;
}

.lp-hero__lead {
  font-size: 15px;
  line-height: 1.72;
  color: var(--ink-secondary);
  margin: 0 0 24px;
  max-width: 44ch;
}

.lp-hero__cta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 20px;
  margin-bottom: 28px;
}

.lp-hero__sublink {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: var(--ink-secondary);
  text-decoration: none;
  font-size: 14.5px;
  font-weight: 500;
  white-space: nowrap;
  padding: 8px 4px;
  border-bottom: 1px solid var(--border-strong);
  transition: color 150ms ease-out, border-color 150ms ease-out, transform 150ms ease-out;
}

.lp-hero__sublink:hover {
  color: var(--accent-indigo);
  border-bottom-color: var(--accent-indigo);
}

.lp-hero__sublink:active {
  transform: scale(0.96);
}

.lp-hero__metrics {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
  padding-top: 20px;
  border-top: 1px solid var(--border-hairline);
}

.lp-metric-cell {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.lp-metric-cell strong {
  font-size: 16px;
  font-weight: 600;
  color: var(--ink-primary);
}

.lp-metric-cell span {
  font-size: 12px;
  color: var(--ink-muted);
}

/* ==================== 交互式真实高数试卷灯箱 ==================== */
.lp-lightbox {
  position: relative;
  border-radius: var(--radius-xl);
  background: var(--bg-surface);
  border: 1px solid var(--border-strong);
  box-shadow: var(--shadow-float);
  overflow: hidden;
}

.lp-lightbox__bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 16px;
  background: var(--bg-surface-inset);
  border-bottom: 1px solid var(--border-hairline);
}

.lp-hotspot-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.lp-hotspot-tab {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  height: 28px;
  padding: 0 12px;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface-muted);
  color: var(--ink-secondary);
  font-size: 12px;
  white-space: nowrap;
  cursor: pointer;
  transition:
    background-color 150ms ease-out,
    border-color 150ms ease-out,
    color 150ms ease-out,
    transform 150ms ease-out;
}

.lp-hotspot-tab:not(:disabled):active {
  transform: scale(0.96);
}

.lp-hotspot-tab__dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--jade);
}

.lp-hotspot-tab.is-half .lp-hotspot-tab__dot {
  background: var(--vermilion);
}

.lp-hotspot-tab.is-review .lp-hotspot-tab__dot {
  background: var(--amber);
}

.lp-hotspot-tab.is-active {
  background: var(--brand-indigo-soft);
  border-color: var(--accent-indigo);
  color: var(--ink-primary);
}

.lp-mode-switch {
  display: inline-flex;
  padding: 2px;
  border-radius: var(--radius-sm);
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
}

.lp-mode-btn {
  height: 24px;
  padding: 0 12px;
  border: 0;
  border-radius: 3px;
  background: transparent;
  color: var(--ink-muted);
  font-size: 12px;
  white-space: nowrap;
  cursor: pointer;
  transition: background-color 150ms ease-out, color 150ms ease-out;
}

.lp-mode-btn.is-active {
  background: var(--brand-indigo);
  color: var(--lp-ink-bright);
}

.lp-lightbox__grid {
  display: grid;
  grid-template-columns: minmax(0, 1.04fr) minmax(0, 0.96fr);
  min-height: 468px;
}

.lp-paper-pane {
  display: flex;
  flex-direction: column;
  padding: 12px;
  background: var(--lp-paper-stage-bg);
  border-right: 1px solid var(--border-hairline);
}

.lp-paper-pane__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 8px;
  font-size: 12px;
  color: var(--ink-muted);
}

.lp-curtain-presets {
  display: inline-flex;
  gap: 4px;
}

.lp-curtain-presets button {
  height: 24px;
  padding: 0 8px;
  border-radius: 3px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-secondary);
  font-size: 11px;
  white-space: nowrap;
  cursor: pointer;
  transition: border-color 150ms ease-out, background-color 150ms ease-out, color 150ms ease-out;
}

.lp-curtain-presets button.is-active {
  border-color: var(--accent-indigo);
  background: var(--brand-indigo-soft);
  color: var(--ink-primary);
}

.lp-paper-frame {
  position: relative;
  width: 100%;
  aspect-ratio: 500 / 691;
  max-height: 428px;
  margin: 0 auto;
  border-radius: var(--radius-sm);
  overflow: hidden;
  border: 1px solid var(--border-strong);
  background: var(--lp-paper-sheet-bg);
  cursor: ew-resize;
  user-select: none;
  touch-action: none;
}

.lp-paper-img {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

.lp-paper-img--raw {
  transition: clip-path 80ms linear;
}

.lp-scan-beam {
  position: absolute;
  left: 0;
  right: 0;
  top: 0;
  height: 28px;
  background: linear-gradient(180deg, var(--lp-scan-zero) 0%, var(--lp-scan-head) 85%, var(--accent-indigo) 100%);
  pointer-events: none;
  z-index: 4;
  animation: lpScanSweep 620ms var(--lp-ease) forwards;
}

@keyframes lpScanSweep {
  from {
    opacity: 0.92;
    transform: translateY(-28px);
  }
  80% {
    opacity: 0.72;
  }
  to {
    opacity: 0;
    transform: translateY(428px);
  }
}

.lp-bbox {
  position: absolute;
  border: 1.5px solid var(--lp-bbox-ok-border);
  background: var(--lp-bbox-ok-bg);
  border-radius: 3px;
  cursor: pointer;
  z-index: 5;
  padding: 0;
  transition:
    border-color 180ms ease-out,
    background-color 180ms ease-out,
    box-shadow 180ms ease-out;
}

.lp-bbox.is-half {
  border-color: var(--lp-bbox-half-border);
  background: var(--lp-bbox-half-bg);
}

.lp-bbox.is-review {
  border-color: var(--lp-bbox-review-border);
  background: var(--lp-bbox-review-bg);
}

.lp-bbox.is-active {
  border-width: 2px;
  box-shadow: 0 0 0 2px var(--lp-bbox-active-ring);
}

.lp-bbox.is-half.is-active {
  box-shadow: 0 0 0 2px var(--lp-bbox-half-ring);
}

.lp-bbox__tag {
  position: absolute;
  left: -1px;
  top: -16px;
  height: 16px;
  line-height: 16px;
  padding: 0 4px;
  border-radius: 2px 2px 0 0;
  font-size: 10px;
  font-weight: 600;
  color: var(--lp-ink-bright);
  background: var(--lp-bbox-ok-tag);
}

.lp-bbox.is-half .lp-bbox__tag {
  background: var(--vermilion);
}

.lp-bbox.is-review .lp-bbox__tag {
  background: var(--lp-bbox-review-tag);
}

.lp-curtain-line {
  position: absolute;
  top: 0;
  bottom: 0;
  width: 2px;
  background: var(--accent-indigo);
  z-index: 6;
  pointer-events: none;
  box-shadow: 0 0 10px var(--lp-curtain-glow);
}

.lp-curtain-handle {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: var(--bg-canvas);
  border: 1.5px solid var(--accent-indigo);
  color: var(--accent-indigo);
  display: grid;
  place-items: center;
}

.lp-paper-badge {
  position: absolute;
  bottom: 8px;
  padding: 4px 8px;
  border-radius: 3px;
  font-size: 10px;
  background: var(--lp-badge-bg);
  color: var(--ink-primary);
  pointer-events: none;
  z-index: 7;
}

.lp-paper-badge--left {
  left: 8px;
}

.lp-paper-badge--right {
  right: 8px;
}

.lp-paper-pane__foot {
  margin-top: 8px;
  font-size: 11px;
  color: var(--ink-subtle);
  text-align: center;
}

/* 右侧同步归因与引用卡 */
.lp-diag-pane {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 16px;
  background: var(--bg-surface);
}

.lp-diag-pane__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}

.lp-status-pill {
  display: inline-flex;
  align-items: center;
  height: 24px;
  padding: 0 8px;
  border-radius: var(--radius-sm);
  font-size: 12px;
  font-weight: 600;
}

.lp-status-pill.is-half {
  background: var(--vermilion-soft);
  color: var(--lp-rose-text);
  border: 1px solid var(--vermilion-border);
}

.lp-status-pill.is-review {
  background: var(--amber-soft);
  color: var(--lp-amber-text);
  border: 1px solid var(--amber-border);
}

.lp-status-pill.is-correct {
  background: var(--jade-soft);
  color: var(--jade);
  border: 1px solid var(--jade-border);
}

.lp-sim-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11px;
  color: var(--jade);
}

.lp-diag-stem {
  padding: 12px;
  border-radius: var(--radius-md);
  background: var(--bg-surface-inset);
  border: 1px solid var(--border-hairline);
  font-size: 13px;
  line-height: 1.6;
  color: var(--ink-primary);
}

.lp-diag-answer {
  padding: 8px 12px;
  border-radius: var(--radius-md);
  background: var(--lp-answer-bg);
  border-left: 2px solid var(--accent-indigo);
  font-size: 12.5px;
  line-height: 1.55;
  color: var(--ink-secondary);
}

.lp-diag-answer__lbl {
  display: inline-block;
  margin-right: 8px;
  font-size: 11px;
  font-weight: 600;
  color: var(--accent-indigo);
}

.lp-diag-advice {
  margin: 0;
  font-size: 13px;
  line-height: 1.62;
  color: var(--ink-secondary);
}

.lp-citation-box {
  border-radius: var(--radius-md);
  background: var(--bg-surface-muted);
  border: 1px solid var(--border-hairline);
  overflow: hidden;
}

.lp-citation-toggle {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  border: 0;
  background: transparent;
  color: var(--accent-indigo);
  font-size: 12px;
  white-space: nowrap;
  cursor: pointer;
  text-align: left;
}

.lp-citation-src {
  flex: 1;
  color: var(--ink-secondary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.lp-citation-body {
  margin: 0;
  padding: 0 12px 12px;
  font-size: 12px;
  line-height: 1.55;
  color: var(--ink-muted);
}

.lp-prereq-block {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding-top: 4px;
}

.lp-prereq-block__title {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-secondary);
}

.lp-prereq-row {
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(0, 1fr) 40px;
  align-items: center;
  gap: 12px;
  font-size: 12px;
}

.lp-prereq-row__name {
  color: var(--ink-secondary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.lp-prereq-row__name.is-weak {
  color: var(--lp-rose-text);
}

.lp-prereq-bar {
  height: 4px;
  border-radius: 2px;
  background: var(--bg-surface-inset);
  overflow: hidden;
}

.lp-prereq-bar__fill {
  display: block;
  width: 100%;
  height: 100%;
  transform-origin: left center;
  background: var(--accent-indigo);
  transition: transform 320ms var(--lp-ease);
}

.lp-prereq-bar__fill.is-weak {
  background: var(--vermilion);
}

.lp-prereq-row__val {
  text-align: right;
  font-size: 11px;
  color: var(--ink-muted);
}

.lp-diag-pane__foot {
  margin-top: auto;
  padding-top: 12px;
  border-top: 1px solid var(--border-hairline);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}

.lp-mode-note {
  font-size: 11.5px;
  color: var(--ink-muted);
}

.lp-link-btn {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  border: 0;
  background: transparent;
  color: var(--accent-indigo);
  font-size: 12.5px;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
  padding: 4px 0;
  transition: color 150ms ease-out, transform 150ms ease-out;
}

.lp-link-btn:hover {
  color: var(--jade);
}

.lp-link-btn:not(:disabled):active {
  transform: scale(0.96);
}

/* ==================== 通用区块与安全滚动入场 ==================== */
.lp-section {
  padding: 64px 0;
  border-bottom: 1px solid var(--border-hairline);
}

.lp-section--tinted {
  background: var(--bg-surface-inset);
}

.lp-reveal {
  transition: opacity 320ms var(--lp-ease), transform 320ms var(--lp-ease);
}

.lp-root.js-motion .lp-reveal:not(.is-visible) {
  opacity: 0.01;
  transform: translate3d(0, 12px, 0);
}

.lp-root.js-motion .lp-reveal.is-visible {
  opacity: 1;
  transform: translate3d(0, 0, 0);
}

.lp-section__head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 24px;
  flex-wrap: wrap;
  margin-bottom: 32px;
}

.lp-section__head h2 {
  font-family: var(--font-display-serif);
  font-size: clamp(1.5rem, 2.3vw, 2rem);
  font-weight: 700;
  margin: 0 0 8px;
  color: var(--ink-primary);
  text-wrap: balance;
}

.lp-section__head p {
  margin: 0;
  font-size: 14.5px;
  line-height: 1.65;
  color: var(--ink-muted);
  max-width: 60ch;
}

/* ==================== 四阶段闭环步进器 ==================== */
.lp-stepper__track {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 20px;
}

.lp-step-btn {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px;
  border-radius: var(--radius-md);
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-secondary);
  text-align: left;
  white-space: nowrap;
  cursor: pointer;
  transition:
    border-color 180ms ease-out,
    background-color 180ms ease-out,
    color 180ms ease-out,
    transform 150ms ease-out;
}

.lp-step-btn:not(:disabled):active {
  transform: scale(0.96);
}

.lp-step-btn.is-active {
  border-color: var(--accent-indigo);
  background: var(--bg-surface-elevated);
  color: var(--ink-primary);
}

.lp-step-btn__num {
  font-size: 13px;
  font-weight: 700;
  color: var(--accent-indigo);
}

.lp-step-btn__title {
  font-size: 14px;
  font-weight: 600;
}

.lp-stage-panel {
  display: grid;
  grid-template-columns: minmax(0, 8fr) minmax(0, 4fr);
  gap: 32px;
  padding: 28px;
  border-radius: var(--radius-lg);
  background: var(--bg-surface);
  border: 1px solid var(--border-strong);
}

.lp-stage-panel__main h3 {
  margin: 0 0 8px;
  font-size: 20px;
  font-weight: 600;
  color: var(--ink-primary);
}

.lp-stage-panel__sub {
  margin: 0 0 12px;
  font-size: 14px;
  color: var(--jade);
}

.lp-stage-panel__desc {
  margin: 0 0 16px;
  font-size: 14px;
  line-height: 1.7;
  color: var(--ink-secondary);
}

.lp-stage-list {
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.lp-stage-list li {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  font-size: 13.5px;
  line-height: 1.55;
  color: var(--ink-secondary);
}

.lp-check-ico {
  flex-shrink: 0;
  margin-top: 4px;
  color: var(--jade);
}

.lp-stage-panel__gauge {
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 12px;
  padding: 24px;
  border-radius: var(--radius-md);
  background: var(--bg-surface-inset);
  border: 1px solid var(--border-hairline);
}

.lp-gauge__lbl {
  font-size: 12px;
  color: var(--ink-muted);
}

.lp-gauge__val {
  font-size: 22px;
  font-weight: 700;
  color: var(--ink-primary);
}

.lp-gauge__progress {
  height: 4px;
  border-radius: 2px;
  background: var(--border-hairline);
  overflow: hidden;
}

.lp-gauge__progress span {
  display: block;
  width: 100%;
  height: 100%;
  transform-origin: left center;
  background: linear-gradient(90deg, var(--brand-indigo), var(--jade));
  transition: transform 280ms var(--lp-ease);
}

.lp-gauge__hint {
  font-size: 12px;
  color: var(--ink-subtle);
}

/* ==================== 30 学科可筛选矩阵 ==================== */
.lp-filter-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.lp-filter-tab {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  height: 32px;
  padding: 0 12px;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-secondary);
  font-size: 13px;
  white-space: nowrap;
  cursor: pointer;
  transition: border-color 150ms ease-out, background-color 150ms ease-out, color 150ms ease-out;
}

.lp-filter-tab.is-active {
  border-color: var(--accent-indigo);
  background: var(--brand-indigo-soft);
  color: var(--ink-primary);
}

.lp-filter-tab small {
  font-size: 11px;
  color: var(--ink-muted);
}

.lp-subject-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(236px, 1fr));
  gap: 16px;
}

.lp-subject-card {
  padding: 16px;
  border-radius: var(--radius-md);
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  display: flex;
  flex-direction: column;
  gap: 8px;
  transition: border-color 180ms ease-out, transform 180ms var(--lp-ease);
}

.lp-subject-card:hover {
  border-color: var(--border-strong);
  transform: translateY(-2px);
}

.lp-subject-card.is-univ {
  border-top: 2px solid var(--brand-indigo);
}

.lp-subject-card__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.lp-subject-card__top strong {
  font-size: 14.5px;
  font-weight: 600;
  color: var(--ink-primary);
}

.lp-subject-badge {
  font-size: 11px;
  padding: 4px 8px;
  border-radius: 3px;
  background: var(--bg-surface-inset);
  color: var(--ink-muted);
  border: 1px solid var(--border-hairline);
}

.lp-subject-badge.is-univ {
  background: var(--brand-indigo-soft);
  color: var(--accent-indigo);
  border-color: var(--accent-indigo-border);
}

.lp-subject-card__code {
  font-size: 11.5px;
  color: var(--ink-subtle);
}

.lp-subject-card__stats {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  padding-top: 8px;
  border-top: 1px solid var(--border-hairline);
  font-size: 12px;
  color: var(--ink-secondary);
}

/* ==================== 学术三线表与三端形态 ==================== */
.lp-table-wrap {
  width: 100%;
  overflow-x: auto;
  border-top: 2px solid var(--border-strong);
  border-bottom: 2px solid var(--border-strong);
  margin-bottom: 48px;
}

.lp-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13.5px;
  min-width: 760px;
}

.lp-table th {
  text-align: left;
  padding: 16px;
  font-weight: 600;
  color: var(--ink-primary);
  border-bottom: 1px solid var(--border-strong);
  background: var(--bg-surface-muted);
}

.lp-table td {
  padding: 16px;
  line-height: 1.6;
  color: var(--ink-secondary);
  border-bottom: 1px solid var(--border-hairline);
  vertical-align: top;
}

.lp-table tr:last-child td {
  border-bottom: 0;
}

.lp-table__dim {
  font-weight: 600;
  color: var(--ink-primary);
  white-space: nowrap;
}

.lp-table__ours {
  color: var(--accent-indigo);
  background: var(--lp-table-ours-head);
}

.lp-table__ours-cell {
  color: var(--ink-primary);
  background: var(--lp-table-ours-cell);
}

.lp-devices {
  display: grid;
  grid-template-columns: minmax(0, 4fr) minmax(0, 8fr);
  gap: 32px;
  align-items: start;
}

.lp-devices__intro h3 {
  font-family: var(--font-display-serif);
  font-size: 20px;
  margin: 0 0 12px;
  color: var(--ink-primary);
}

.lp-devices__intro p {
  margin: 0;
  font-size: 14px;
  line-height: 1.7;
  color: var(--ink-muted);
}

.lp-devices__list {
  display: flex;
  flex-direction: column;
  border-top: 1px solid var(--border-hairline);
}

.lp-device-row {
  display: flex;
  align-items: flex-start;
  gap: 16px;
  padding: 20px 0;
  border-bottom: 1px solid var(--border-hairline);
}

.lp-device-row__icon {
  width: 36px;
  height: 36px;
  flex-shrink: 0;
  border-radius: var(--radius-md);
  background: var(--bg-surface);
  border: 1px solid var(--border-strong);
  color: var(--accent-indigo);
  display: grid;
  place-items: center;
}

.lp-device-row__body strong {
  display: block;
  font-size: 15px;
  margin-bottom: 4px;
  color: var(--ink-primary);
}

.lp-device-row__body p {
  margin: 0;
  font-size: 13.5px;
  line-height: 1.6;
  color: var(--ink-muted);
}

/* ==================== 实测与边界双栏 ==================== */
.lp-truth-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 32px;
}

.lp-truth-panel {
  padding: 24px;
  border-radius: var(--radius-lg);
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
}

.lp-truth-panel--boundary {
  border-color: var(--border-strong);
}

.lp-truth-panel__head {
  display: flex;
  align-items: center;
  gap: 12px;
  color: var(--accent-indigo);
  margin-bottom: 12px;
}

.lp-truth-panel--boundary .lp-truth-panel__head {
  color: var(--amber);
}

.lp-truth-panel__head h3 {
  margin: 0;
  font-size: 17px;
  color: var(--ink-primary);
}

.lp-truth-panel__note {
  margin: 0 0 20px;
  font-size: 13.5px;
  line-height: 1.6;
  color: var(--ink-muted);
}

.lp-bench-rows {
  display: flex;
  flex-direction: column;
}

.lp-bench-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 0;
  border-top: 1px solid var(--border-hairline);
  font-size: 13.5px;
  color: var(--ink-secondary);
}

.lp-bench-row strong {
  color: var(--ink-primary);
  font-size: 13.5px;
  white-space: nowrap;
}

.lp-boundary-list {
  margin: 0;
  padding: 0;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.lp-boundary-list li {
  font-size: 13.5px;
  line-height: 1.65;
  color: var(--ink-secondary);
  padding-left: 12px;
  border-left: 2px solid var(--border-strong);
}

.lp-boundary-list strong {
  color: var(--ink-primary);
}

/* ==================== 底部行动与页脚 ==================== */
.lp-footer {
  padding: 56px 0 32px;
  background: var(--bg-canvas);
}

.lp-footer__inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  flex-wrap: wrap;
  padding-bottom: 36px;
  border-bottom: 1px solid var(--border-hairline);
}

.lp-footer__cta h2 {
  font-family: var(--font-display-serif);
  font-size: 22px;
  margin: 0 0 8px;
  color: var(--ink-primary);
}

.lp-footer__cta p {
  margin: 0;
  font-size: 14px;
  color: var(--ink-muted);
}

.lp-footer__btns {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}

.lp-footer__bar {
  padding-top: 20px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  font-size: 12px;
  color: var(--ink-subtle);
}

/* ==================== 响应式断点 ==================== */
@media (max-width: 1080px) {
  .lp-hero__layout {
    grid-template-columns: minmax(0, 1fr);
  }

  .lp-hero__lead {
    max-width: none;
  }

  .lp-stage-panel,
  .lp-devices,
  .lp-truth-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 820px) {
  .lp-nav__links,
  .lp-nav__actions .lp-btn {
    display: none;
  }

  .lp-nav__burger {
    display: inline-flex;
  }

  .lp-lightbox__grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .lp-paper-pane {
    border-right: 0;
    border-bottom: 1px solid var(--border-hairline);
  }

  .lp-stepper__track {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 520px) {
  .lp-container {
    padding: 0 16px;
  }

  .lp-hero {
    padding: 28px 0 40px;
  }

  .lp-hero__metrics {
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 8px;
    padding-top: 16px;
  }
  .lp-metric-cell strong {
    font-size: 13.5px;
  }
  .lp-metric-cell span {
    font-size: 11px;
  }

  .lp-stepper__track {
    grid-template-columns: minmax(0, 1fr);
  }

  .lp-bench-row {
    flex-direction: column;
    align-items: flex-start;
    gap: 4px;
  }
}

/* ==================== 无障碍降级 ==================== */
@media (prefers-reduced-motion: reduce) {
  .lp-reveal,
  .lp-root.js-motion .lp-reveal:not(.is-visible) {
    opacity: 1;
    transform: none;
    transition: none;
  }

  .lp-scan-beam {
    display: none;
  }
}
</style>

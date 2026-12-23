<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Compass,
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

/* ---------- 4 步工程闭环 ---------- */
const pipelineSteps = [
  {
    no: '01',
    title: '上传脱敏与双栏切题',
    summary: 'EXIF 隐私清洗 + 页眉 8% 密封线自动遮罩，支持双栏长卷与单栏讲义切题；快/精双档按需切换。',
    metrics: ['OpenCV 透视矫正', '4.8%–8% 窄带隐私复核', '快档 / 精档双引擎'],
    icon: ScanLine
  },
  {
    no: '02',
    title: '分片检索与引用双校验',
    summary: '按学科懒加载 FAISS + BM25 混合索引；ID 闭合校验与余弦下界门控强约束每条结论，低支撑自动拒答。',
    metrics: ['FAISS + BM25 混合检索', '引用越界 0.00%', '低支撑拒答保护'],
    icon: ShieldCheck
  },
  {
    no: '03',
    title: '三层先修根因与人工校对',
    summary: '沿先修有向图向上 BFS 定位根因缺口；低置信涂改题触发 VLM 双候选，校对后免 OCR 直接重算。',
    metrics: ['三层先修溯源', '双候选一键采纳', '免 OCR 重算归因'],
    icon: GitBranch
  },
  {
    no: '04',
    title: 'FSRS 复习与 Obsidian 双链归档',
    summary: '错题与变式微测一键入队间隔记忆，支持苏格拉底 3 阶对话、纸质错题卷 PDF 与 Obsidian 双向增量同步。',
    metrics: ['FSRS 稳定度追踪', '纸质印刷卷 + .apkg', '双链笔记增量回写'],
    icon: Layers
  }
]

const comparisonRows = [
  {
    dim: '试卷页眉与隐私隔离',
    generalLlm: '原图整页上传云端，姓名学号与 EXIF 暴露',
    searchApp: '无脱敏处理，按整页图像上传',
    zhiyue: '上传即清 EXIF + 页眉自动遮罩 + 多租户 16 表隔离'
  },
  {
    dim: '归因幻觉与课标溯源',
    generalLlm: '可能编造定理编号或顺着错误步骤附和',
    searchApp: '匹配题库原题，缺少个性化错因诊断',
    zhiyue: 'ID 闭合 + 语义支撑双校验，低支撑自动拒答，角标回跳原文卡'
  },
  {
    dim: '手写涂改与公式容错',
    generalLlm: '直接按误识字符往下推理，错误逐级放大',
    searchApp: '涂改或连笔经常整题拒识或错配',
    zhiyue: '低置信标黄转入双候选校对，人工采纳后免 OCR 重算'
  },
  {
    dim: '长期知识沉淀与复盘',
    generalLlm: '对话散落在聊天流，无掌握度追踪',
    searchApp: '仅保留静态错题截图列表',
    zhiyue: '贝叶斯掌握度 + FSRS 间隔复习 + Obsidian 双链 / 纸质印刷卷'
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
          <button type="button" @click="scrollToSection('workflow')">工作闭环</button>
          <button type="button" @click="scrollToSection('subjects')">{{ totalSubjectCount }} 学科底座</button>
          <button type="button" @click="scrollToSection('comparison')">方案对比</button>
          <button type="button" @click="scrollToSection('scenarios')">研学场景</button>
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
        <button type="button" @click="scrollToSection('workflow')">工作闭环</button>
        <button type="button" @click="scrollToSection('subjects')">{{ totalSubjectCount }} 学科底座</button>
        <button type="button" @click="scrollToSection('comparison')">方案对比</button>
        <button type="button" @click="scrollToSection('boundaries')">实测边界</button>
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

    <!-- 节 2：四步工程闭环 -->
    <section id="workflow" class="editorial-section">
      <div class="section-shell">
        <div class="section-head">
          <h2>01 从拍照上传到间隔复习的四步闭环</h2>
          <p>每一步均具备确定性校验与人工复核兜底，不把 OCR 错字直接交给大模型盲猜。</p>
        </div>

        <div class="workflow-grid">
          <article v-for="step in pipelineSteps" :key="step.no" class="workflow-card">
            <div class="wf-top">
              <span class="wf-no num-tabular">{{ step.no }}</span>
              <component :is="step.icon" :size="18" class="wf-icon" />
            </div>
            <h3>{{ step.title }}</h3>
            <p>{{ step.summary }}</p>
            <ul class="wf-tags">
              <li v-for="m in step.metrics" :key="m">{{ m }}</li>
            </ul>
          </article>
        </div>
      </div>
    </section>

    <!-- 节 3：多学科分片底座 -->
    <section id="subjects" class="editorial-section is-alt">
      <div class="section-shell">
        <div class="section-head-split">
          <div>
            <h2>02 {{ totalSubjectCount }} 学科可插拔知识分片底座</h2>
            <p>
              内置 {{ totalKpCount.toLocaleString() }} 个知识点与 {{ totalCardCount.toLocaleString() }} 张四类知识卡片，按学科独立构建 FAISS + BM25 索引，避免跨学科串扰。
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
          <article v-for="pack in filteredSubjects" :key="pack.code" class="subject-card">
            <div class="sub-head">
              <strong>{{ pack.name }}</strong>
              <span v-if="pack.code === 'cs_408' || normalizeStageLabel(pack.stage) === '大学 / 考研'" class="sub-badge">
                {{ normalizeStageLabel(pack.stage) === '大学 / 考研' ? '大学 / 自建' : '核心分片' }}
              </span>
            </div>
            <div class="sub-stats num-tabular">
              <span>{{ pack.kpCount }} 知识点</span>
              <span>{{ pack.chunkCount }} 卡片</span>
              <span>{{ pack.edgeCount }} 先修边</span>
            </div>
          </article>
        </div>
      </div>
    </section>

    <!-- 节 4：方案对比 -->
    <section id="comparison" class="editorial-section">
      <div class="section-shell">
        <div class="section-head">
          <h2>03 为什么选择知阅启思</h2>
          <p>从隐私脱敏、公式溯源到间隔复习，专注真实学习场景的四个核心差异。</p>
        </div>

        <div class="table-wrap">
          <table class="comparison-table">
            <thead>
              <tr>
                <th>评估维度</th>
                <th>通用聊天大模型</th>
                <th>传统拍题搜题软件</th>
                <th class="col-ours">知阅启思工作台</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in comparisonRows" :key="row.dim">
                <td class="col-dim">{{ row.dim }}</td>
                <td>{{ row.generalLlm }}</td>
                <td>{{ row.searchApp }}</td>
                <td class="col-ours">{{ row.zhiyue }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- 节 5：典型研学场景与多端适配 -->
    <section id="scenarios" class="editorial-section is-alt">
      <div class="section-shell">
        <div class="boundary-grid">
          <div class="boundary-card">
            <h2>04 适配大学生日常研学的典型场景</h2>
            <ul class="boundary-list">
              <li>
                <CheckCircle2 :size="16" />
                <span><strong>考前真题整卷复盘：</strong>拍下期中、期末或考研真题卷，快速聚合整卷失分点与先修断层，一键生成可打印的错题变式卷。</span>
              </li>
              <li>
                <CheckCircle2 :size="16" />
                <span><strong>理工科公式推导溯源：</strong>面向高数、线代、概率论、408 等重公式课程，点开角标直达定义与易错知识卡，告别只看答案不理解推导。</span>
              </li>
              <li>
                <Compass :size="16" />
                <span><strong>长期知识沉淀与间隔复习：</strong>错题自动进入 FSRS 每日复习队列，并支持按双链结构同步至 Obsidian 或导出 Anki 复习包。</span>
              </li>
            </ul>
          </div>

          <div class="device-card">
            <div class="device-icons">
              <Monitor :size="20" />
              <Tablet :size="20" />
              <Smartphone :size="20" />
            </div>
            <h3>桌面工作台、平板手写草稿与手机随拍</h3>
            <p>
              登录真实账号后支持阿里云百炼视觉模型逐题精读、云端异步批改队列与个人隔离档案；也可直接免配置开启离线演示。
            </p>
            <div class="device-actions">
              <button type="button" class="btn-prussian-lg" @click="enterDemoMode('/task/106?q=6')">
                <span>打开真实高数样卷</span>
                <ArrowRight :size="15" />
              </button>
              <button type="button" class="btn-paper-lg" @click="goAuth('register')">
                <span>注册个人账号</span>
              </button>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- 节 6：常见问题 FAQ -->
    <section id="faq" class="editorial-section">
      <div class="section-shell">
        <div class="section-head">
          <h2>05 常见问题解答</h2>
          <p>围绕学科覆盖、公式校对、防幻觉校验与多端体验的常见疑问。</p>
        </div>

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
    </section>

    <footer class="site-footer">
      <div class="footer-shell">
        <div class="footer-brand">
          <span class="nav-seal">知</span>
          <span>知阅启思（纸本试卷认知诊断与双链复习工作台）</span>
        </div>
        <div class="footer-meta num-tabular">
          <span>多学科知识库</span>
          <span>三层先修溯源</span>
          <span>FSRS 间隔复习</span>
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
  border-radius: 6px;
  background: var(--ed-vermilion);
  color: var(--ed-paper);
  font-family: var(--font-display-serif);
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
  font-family: var(--font-display-serif);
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
  color: var(--ed-prussian);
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
  color: var(--ed-prussian);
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
  font-family: var(--font-display-serif);
  font-size: clamp(30px, 3.2vw, 42px);
  font-weight: 700;
  line-height: 1.24;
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
  color: var(--ed-paper);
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
  color: var(--ed-paper);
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
  color: var(--ed-prussian);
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
  color: var(--ed-paper);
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
  color: var(--ed-prussian);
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
  color: var(--ed-paper);
  font-size: 10px;
  font-weight: 600;
  line-height: 1.5;
}

.bbox-overlay.is-half .bbox-tag { background: var(--ed-vermilion); }
.bbox-overlay.is-review .bbox-tag { background: var(--ed-amber); }
.bbox-overlay.is-correct .bbox-tag { background: var(--ed-celadon); }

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
  color: var(--ed-prussian);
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
  color: var(--ed-paper);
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
  color: var(--ed-prussian);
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
  color: var(--ed-vermilion);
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
  color: var(--ed-prussian);
  white-space: nowrap;
  cursor: pointer;
}

.open-task-link:hover {
  color: var(--ed-vermilion);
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
  color: var(--ed-vermilion);
  margin-bottom: 8px;
}

.section-head h2,
.section-head-split h2,
.boundary-card h2 {
  margin: 0 0 8px;
  min-width: 0;
  overflow-wrap: break-word;
  font-family: var(--font-display-serif);
  font-size: 26px;
  font-weight: 700;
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

.workflow-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
}

.workflow-card {
  padding: 20px;
  border-radius: 8px;
  background: var(--ed-paper);
  border: 1px solid var(--ed-line);
  transition: transform 0.18s ease, border-color 0.18s ease;
}

.workflow-card:hover {
  transform: translateY(-2px);
  border-color: var(--ed-prussian-border);
}

.wf-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.wf-no {
  font-family: var(--font-mono);
  font-size: 13px;
  font-weight: 700;
  color: var(--ed-vermilion);
}

.wf-icon {
  color: var(--ed-prussian);
}

.workflow-card h3 {
  margin: 0 0 8px;
  font-size: 15.5px;
  font-weight: 700;
  color: var(--ed-ink);
}

.workflow-card p {
  margin: 0 0 16px;
  font-size: 13px;
  line-height: 1.65;
  color: var(--ed-ink-3);
}

.wf-tags {
  list-style: none;
  margin: 0;
  padding: 12px 0 0;
  border-top: 1px solid var(--ed-line);
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 12px;
  color: var(--ed-ink-2);
}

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
  color: var(--ed-paper);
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
}

.sub-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 8px;
}

.sub-head strong {
  font-size: 14px;
  color: var(--ed-ink);
}

.sub-badge {
  padding: 2px 8px;
  border-radius: 4px;
  background: var(--ed-vermilion-wash);
  color: var(--ed-vermilion);
  font-size: 10.5px;
  font-weight: 600;
}

.sub-stats {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ed-ink-4);
}

.table-wrap {
  overflow-x: auto;
  border-radius: 8px;
  border: 1px solid var(--ed-line-strong);
  background: var(--ed-paper);
}

.comparison-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13.5px;
  text-align: left;
}

.comparison-table th,
.comparison-table td {
  padding: 16px 16px;
  border-bottom: 1px solid var(--ed-line);
  vertical-align: top;
  line-height: 1.6;
}

.comparison-table thead th {
  background: var(--ed-alt-soft);
  font-weight: 700;
  color: var(--ed-ink);
}

.comparison-table .col-dim {
  font-weight: 600;
  color: var(--ed-ink);
  white-space: nowrap;
}

.comparison-table .col-ours {
  background: var(--ed-prussian-wash);
  color: var(--ed-prussian);
  font-weight: 600;
}

.boundary-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.1fr) minmax(0, 0.9fr);
  gap: 24px;
  align-items: stretch;
}

.boundary-card,
.device-card {
  padding: 24px;
  border-radius: 8px;
  background: var(--ed-paper);
  border: 1px solid var(--ed-line-strong);
}

.boundary-list {
  list-style: none;
  margin: 16px 0 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.boundary-list li {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  font-size: 13.5px;
  line-height: 1.65;
  color: var(--ed-ink-2);
}

.boundary-list svg {
  color: var(--ed-celadon);
  flex-shrink: 0;
  margin-top: 4px;
}

.device-icons {
  display: inline-flex;
  gap: 12px;
  color: var(--ed-prussian);
  margin-bottom: 12px;
}

.device-card h3 {
  margin: 0 0 8px;
  font-family: var(--font-display-serif);
  font-size: 19px;
  text-wrap: balance;
  color: var(--ed-ink);
}

.device-card p {
  margin: 0 0 20px;
  font-size: 13.5px;
  line-height: 1.65;
  color: var(--ed-ink-3);
}

.device-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}

/* ---------- 常见问题 FAQ ---------- */
.faq-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-width: 880px;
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
  color: var(--ed-prussian);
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

.site-footer {
  border-top: 1px solid var(--ed-line);
  background: var(--ed-bg);
  padding: 20px 24px;
}

.footer-shell {
  max-width: 1260px;
  margin: 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  font-size: 12.5px;
  color: var(--ed-ink-4);
}

.footer-brand {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: var(--ed-ink-2);
  font-weight: 600;
}

.footer-meta {
  display: inline-flex;
  gap: 8px;
}

@media (max-width: 1080px) {
  .hero-grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .workflow-grid,
  .subject-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .boundary-grid {
    grid-template-columns: minmax(0, 1fr);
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
  .workflow-grid,
  .subject-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (prefers-reduced-motion: reduce) {
  .workflow-card,
  .btn-prussian-lg {
    transition: none;
  }
}
</style>

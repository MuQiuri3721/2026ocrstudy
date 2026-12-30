<script setup lang="ts">
import { computed, nextTick, onActivated, onBeforeUnmount, onDeactivated, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { toast } from 'vue-sonner'
import { ArrowUp, History, MessageSquarePlus, PanelLeftClose, Trash2, Waves } from 'lucide-vue-next'
import { api } from '@/api/client'
import { releaseViewport, useViewport } from '@/composables/useViewport'
import { useAuthStore } from '@/stores/auth'
import { useSubjectStore } from '@/stores/subject'
import MathText from '@/components/MathText.vue'
import AsciiSharks from '@/components/ascii-sharks/AsciiSharks.vue'
import type { AsciiSharksOptions } from '@/components/ascii-sharks/AsciiSharksEngine'
import BorderBeam from '@/components/motion/BorderBeam.vue'
import ThinkingOrb from '@/components/motion/ThinkingOrb.vue'
import ReasoningEffortSlider, { type EffortLevel } from '@/components/motion/ReasoningEffortSlider.vue'
import ThinkingStepParticles from '@/components/motion/ThinkingStepParticles.vue'
import VoiceGlowBar from '@/components/motion/VoiceGlowBar.vue'
import CitationDrawer from '@/components/CitationDrawer.vue'
import type { ChatMode, ChatTurn, ServerChatMessage, ServerChatThread } from '@/types/domain'

interface ChatThread {
  id: string
  serverId?: number
  title: string
  mode: ChatMode
  messages: ChatTurn[]
  updatedAt: number
}

const STORAGE_KEY = 'zhiyue_chat_threads_v1'
const MAX_THREADS = 20

const auth = useAuthStore()
const route = useRoute()
const subjectStore = useSubjectStore()
const { isMobile } = useViewport()

const threads = ref<ChatThread[]>([])
const activeId = ref('')
const mode = ref<ChatMode>('socratic')
const effort = ref<EffortLevel>('socratic')
watch(mode, (value) => {
  if (value === 'direct') effort.value = 'deep'
  else if (effort.value === 'deep') effort.value = 'socratic'
})
const draft = ref('')
const thinkingThreadId = ref<string | null>(null)
const isActiveThinking = computed(() => Boolean(activeThread.value && thinkingThreadId.value === activeThread.value.id))

const scrollRef = ref<HTMLElement | null>(null)
const inputRef = ref<HTMLTextAreaElement | null>(null)

const citationOpen = ref(false)
const activeChunk = ref<string | null>(null)

const activeThread = computed(() => threads.value.find((t) => t.id === activeId.value) || null)
const activeLabel = computed(() => subjectStore.activeLabel)
const hasMessages = computed(() => Boolean(activeThread.value && activeThread.value.messages.length))
const railOpen = ref(false)
const sharksPaused = ref(false)
/* KeepAlive 缓存下切到其他页面时，主动暂停深海粒子画布，避免后台常驻 rAF */
const sharksUserPaused = ref(false)
function toggleSharks() {
  sharksUserPaused.value = !sharksUserPaused.value
  sharksPaused.value = sharksUserPaused.value
}
onDeactivated(() => {
  sharksPaused.value = true
})

let chatActivatedOnce = false

function applyRouteQuery() {
  const qSub = typeof route.query.subject === 'string' ? route.query.subject.trim() : ''
  if (qSub && qSub !== subjectStore.activeSubject) {
    subjectStore.setActiveSubject(qSub)
  }
  const qText = typeof route.query.q === 'string' ? route.query.q.trim() : ''
  if (qText) {
    draft.value = qText
    nextTick(() => inputRef.value?.focus())
  }
}

watch(
  () => route.query.q,
  () => {
    if (route.name === 'chat') applyRouteQuery()
  }
)

onActivated(() => {
  sharksPaused.value = sharksUserPaused.value
  applyRouteQuery()
  if (!chatActivatedOnce) {
    chatActivatedOnce = true
    return
  }
  void refreshServerThreads()
})
const sharksOptions = computed<AsciiSharksOptions>(() => ({
  theme: 'dark',
  showComposer: false,
  paused: sharksPaused.value,
  speed: isActiveThinking.value ? 1.45 : 0.9,
  fishCount: 28
}))

const SUBJECT_STARTERS: Record<string, string[]> = {
  college_math: [
    '帮我拆解「闭区间连续函数最值与驻点、端点核验」的常见漏步',
    '用苏格拉底方式问我：洛必达法则与泰勒展开求极限怎么选？',
    '我今晚只有 20 分钟，高数期中复习怎么安排效率最高？'
  ],
  linear_algebra: [
    '帮我梳理「矩阵秩、线性相关性与齐次方程组解空间维数」之间的等价关系',
    '用苏格拉底方式问我：如何判断一个实矩阵能否正交对角化？',
    '矩阵求逆和初等行变换总算错符号，怎么建立验算习惯？'
  ],
  cs_408: [
    '帮我拆解「二级页表 + TLB 缺失时的主存访问次数」计算路径',
    '用苏格拉底方式问我：TCP 拥塞控制里慢开始与快恢复的切换条件',
    '408 四科联动，先补操作系统还是计算机组成原理？'
  ],
  college_physics: [
    '帮我拆解「刚体定轴转动动能定理与角动量守恒」的列式边界',
    '用苏格拉底方式问我：法拉第电磁感应定律中动生与感生电动势的区别',
    '大学物理公式多，怎样按先修关系建立错题复盘清单？'
  ],
  analog_circuit: [
    '帮我区分理想运放「同相比例」与「反相比例」放大电路的闭环增益推导',
    '用苏格拉底方式问我：如何判断放大电路中的电压/电流、串联/并联负反馈？',
    '画小信号等效电路时容易漏画哪些支路？'
  ],
  digital_circuit: [
    '帮我拆解「卡诺图化简含无关项逻辑函数」的画圈避坑点',
    '用苏格拉底方式问我：同步时序电路状态转换表和驱动方程怎么写？',
    'JK 触发器与 D 触发器的特性方程怎么快速互推？'
  ],
  programming: [
    '帮我拆解 C 语言里「数组指针 int (*p)[4] 与指针数组 int *p[4]」的内存差异',
    '用苏格拉底方式问我：为什么函数返回局部数组地址会触发未定义行为？',
    '递归和链表题总出现段错误，怎么系统定位边界条件？'
  ]
}

const starters = computed(() => {
  const active = subjectStore.activeSubject
  if (active && SUBJECT_STARTERS[active]) {
    return SUBJECT_STARTERS[active]
  }
  return [
    '帮我拆解「闭区间最值与导数极值点」为什么容易漏掉端点比较',
    '用苏格拉底方式问我：二级页表在 TLB 缺失时为什么需要访问 3 次主存？',
    '我今晚只有 20 分钟，按 FSRS 到期队列和先修薄弱点该怎么复习？'
  ]
})

function mapServerThread(item: ServerChatThread): ChatThread {
  return {
    id: `s-${item.id}`,
    serverId: item.id,
    title: item.title || '新对话',
    mode: item.mode,
    messages: [],
    updatedAt: Date.parse(item.updatedAt) || Date.now()
  }
}

function mapServerMessage(item: ServerChatMessage): ChatTurn {
  return {
    role: item.role,
    content: item.content,
    mode: item.mode,
    citations: item.citations || [],
    model: item.model,
    grounded: item.grounded,
    createdAt: Date.parse(item.createdAt) || Date.now()
  }
}

let msgLoadSeq = 0

async function loadServerMessages(thread: ChatThread) {
  if (!thread.serverId) return
  const seq = ++msgLoadSeq
  const targetId = thread.id
  const list = await api.listChatMessages(thread.serverId).catch(() => [])
  if (seq !== msgLoadSeq && activeId.value !== targetId) return
  const target = threads.value.find((t) => t.id === targetId)
  if (target) target.messages = list.map(mapServerMessage)
}

async function loadThreads() {
  if (!auth.demoMode) {
    const list = await api.listChatThreads().catch(() => [])
    threads.value = list.map(mapServerThread).slice(0, MAX_THREADS)
    if (threads.value.length) {
      activeId.value = threads.value[0].id
      mode.value = threads.value[0].mode
      await loadServerMessages(threads.value[0])
    }
    return
  }
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    const list = raw ? (JSON.parse(raw) as ChatThread[]) : []
    threads.value = Array.isArray(list) ? list.slice(0, MAX_THREADS) : []
    if (threads.value.length) {
      activeId.value = threads.value[0].id
      mode.value = threads.value[0].mode
    }
  } catch {
    threads.value = []
  }
}

/** 回到对话页时同步服务端会话列表，保留当前打开的会话与已加载消息 */
async function refreshServerThreads() {
  if (auth.demoMode) return
  try {
    const list = await api.listChatThreads()
    if (!list.length) {
      threads.value = []
      activeId.value = ''
      return
    }
    const prevActive = activeId.value
    const mapped = list.map(mapServerThread).slice(0, MAX_THREADS)
    for (const t of mapped) {
      const cached = threads.value.find((x) => x.id === t.id)
      if (cached) {
        t.messages = cached.messages
        t.updatedAt = cached.updatedAt || t.updatedAt
      }
    }
    threads.value = mapped
    const keep = mapped.find((t) => t.id === prevActive)
    if (keep) {
      activeId.value = keep.id
    } else {
      activeId.value = mapped[0].id
      mode.value = mapped[0].mode
    }
    const active = threads.value.find((t) => t.id === activeId.value)
    if (active && active.messages.length === 0) await loadServerMessages(active)
  } catch {
    // 网络抖动时保留当前已加载会话
  }
}

function persist() {
  if (!auth.demoMode) return
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(threads.value.slice(0, MAX_THREADS)))
  } catch {
    // 配额不足时静默放弃本地持久化，不影响当前会话
  }
}

async function newThread() {
  if (!auth.demoMode) {
    if (activeThread.value && activeThread.value.messages.length === 0) {
      nextTick(() => inputRef.value?.focus())
      return
    }
    try {
      const created = await api.createChatThread(mode.value)
      const thread = mapServerThread(created)
      threads.value = [thread, ...threads.value]
      activeId.value = thread.id
      nextTick(() => inputRef.value?.focus())
    } catch (err) {
      toast.error(err instanceof Error ? err.message : '创建对话失败')
    }
    return
  }
  if (activeThread.value && activeThread.value.messages.length === 0) {
    nextTick(() => inputRef.value?.focus())
    return
  }
  const thread: ChatThread = {
    id: `chat-${Date.now().toString(36)}`,
    title: '新对话',
    mode: mode.value,
    messages: [],
    updatedAt: Date.now()
  }
  threads.value = [thread, ...threads.value]
  activeId.value = thread.id
  persist()
  nextTick(() => inputRef.value?.focus())
}

async function selectThread(id: string) {
  activeId.value = id
  if (isMobile.value) railOpen.value = false
  const thread = threads.value.find((t) => t.id === id)
  if (thread) {
    mode.value = thread.mode
    if (!auth.demoMode && thread.serverId && thread.messages.length === 0) {
      await loadServerMessages(thread)
    }
  }
  nextTick(scrollToBottom)
}

async function removeThread(id: string) {
  const thread = threads.value.find((t) => t.id === id)
  if (!auth.demoMode && thread?.serverId) {
    try {
      await api.deleteChatThread(thread.serverId)
    } catch (err) {
      toast.error(err instanceof Error ? err.message : '删除对话失败')
      return
    }
  }
  threads.value = threads.value.filter((t) => t.id !== id)
  if (activeId.value === id) {
    activeId.value = threads.value[0]?.id || ''
    mode.value = threads.value[0]?.mode || 'socratic'
    if (!auth.demoMode && threads.value[0]?.serverId) {
      await loadServerMessages(threads.value[0])
    }
  }
  persist()
}

function setMode(next: ChatMode) {
  mode.value = next
  if (next === 'direct') effort.value = 'deep'
  else if (effort.value === 'deep') effort.value = 'socratic'
  const thread = activeThread.value
  if (thread) {
    thread.mode = next
    if (!auth.demoMode && thread.serverId) {
      void api.updateChatThread(thread.serverId, { mode: next }).catch(() => {})
    }
  }
  persist()
}

function onEffortChange(next: EffortLevel) {
  effort.value = next
  setMode(next === 'deep' ? 'direct' : 'socratic')
}

function onVoiceTranscript(text: string) {
  draft.value = draft.value ? `${draft.value} ${text}` : text
  nextTick(() => inputRef.value?.focus())
}

function scrollToBottom() {
  const el = scrollRef.value
  if (el) el.scrollTop = el.scrollHeight
}

function onKeyDown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
    e.preventDefault()
    void send()
  }
}

function useStarter(text: string) {
  draft.value = text
  nextTick(() => {
    inputRef.value?.focus()
    void send()
  })
}

function openCitation(code: string) {
  activeChunk.value = code
  citationOpen.value = true
}

async function send() {
  const text = draft.value.trim()
  if (!text) return
  if (activeThread.value && thinkingThreadId.value === activeThread.value.id) return

  if (!activeThread.value) {
    await newThread()
  }
  const thread = activeThread.value
  if (!thread || thinkingThreadId.value === thread.id) return

  if (!auth.demoMode && !thread.serverId) {
    try {
      const created = await api.createChatThread(thread.mode)
      thread.serverId = created.id
      thread.id = `s-${created.id}`
      activeId.value = thread.id
    } catch (err) {
      toast.error(err instanceof Error ? err.message : '创建对话失败')
      return
    }
  }

  draft.value = ''
  thinkingThreadId.value = thread.id
  thread.mode = mode.value
  thread.messages.push({ role: 'user', content: text, createdAt: Date.now() })
  if (thread.title === '新对话') {
    thread.title = text.length > 18 ? `${text.slice(0, 18)}…` : text
  }
  thread.updatedAt = Date.now()
  persist()
  await nextTick()
  scrollToBottom()

  try {
    const cleanMessages = thread.messages
      .filter((m) => !(m as { isError?: boolean }).isError)
      .map((m) => ({ role: m.role, content: m.content }))
    const reply = await api.chat({
      mode: thread.mode,
      effort: effort.value,
      subject: subjectStore.activeSubject,
      threadId: thread.serverId,
      messages: cleanMessages
    })
    thread.messages.push({
      role: 'assistant',
      content: reply.reply,
      mode: reply.mode,
      citations: reply.citations,
      model: reply.model,
      grounded: reply.grounded,
      tier: reply.tier,
      retrievalError: reply.retrievalError,
      retrieved: reply.retrieved,
      createdAt: Date.now()
    })
    if (!auth.demoMode && thread.serverId) {
      const list = await api.listChatThreads().catch(() => [])
      const latest = list.find((item) => item.id === thread.serverId)
      if (latest) {
        thread.title = latest.title
        thread.mode = latest.mode
        if (activeId.value === thread.id) {
          mode.value = latest.mode
        }
        thread.updatedAt = Date.parse(latest.updatedAt) || Date.now()
      }
    }
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '对话失败，请稍后重试')
    thread.messages.push({
      role: 'assistant',
      content: '这次请求没有成功（可能是 AI 服务或网络抖动），你可以再发一次，或先切到「深度拆解」试试。',
      mode: thread.mode,
      isError: true,
      createdAt: Date.now()
    } as typeof thread.messages[number])
  } finally {
    if (thinkingThreadId.value === thread.id) {
      thinkingThreadId.value = null
    }
    thread.updatedAt = Date.now()
    persist()
    if (activeId.value === thread.id) {
      await nextTick()
      scrollToBottom()
      inputRef.value?.focus()
    }
  }
}

watch(
  () => subjectStore.activeSubject,
  () => {
    // 换学科不打断当前对话，只在新消息里带上新学科
  }
)

onMounted(async () => {
  applyRouteQuery()
  await loadThreads()
  nextTick(scrollToBottom)
})

onBeforeUnmount(() => {
  releaseViewport()
})
const MODEL_LABELS: Record<string, string> = {
  'degraded-no-retrieval': '检索降级',
  'offline-direct': '知识库直答',
  'offline-socratic': '苏格拉底引导',
  deterministic_rule: '规则引擎'
}

function formatModelBadge(model?: string): string {
  const raw = (model || '').trim()
  if (!raw) return ''
  if (MODEL_LABELS[raw]) return MODEL_LABELS[raw]
  const lower = raw.toLowerCase()
  if (lower.includes('degraded')) return '检索降级'
  if (lower.includes('socratic')) return '苏格拉底引导'
  if (lower.includes('offline')) return '知识库直答'
  if (lower.includes('rule')) return '规则引擎'
  if (!/[\u4e00-\u9fa5]/.test(raw)) return '智能推理引擎'
  return raw
}
</script>

<template>
  <div class="chat-page">
    <div v-if="!isMobile" class="sharks-backdrop" :class="{ 'sharks-backdrop--ambient': hasMessages }" aria-hidden="true">
      <AsciiSharks :options="sharksOptions" class="sharks-canvas" />
      <div class="sharks-vignette" />
    </div>

    <header v-if="!isMobile" class="chat-head">
      <div>
        <div class="page-header__eyebrow">学科对话 · {{ activeLabel }}</div>
        <h1 class="page-header__title">AI 学科导师</h1>
      </div>
      <div class="chat-head__right">
        <span class="mode-tip">苏格拉底模式只推进下一步，不直接给答案</span>
        <el-button size="small" @click="railOpen = !railOpen">
          <History :size="13" style="margin-right: 5px" />历史对话 ({{ threads.length }})
        </el-button>
        <el-button size="small" @click="toggleSharks">
          <Waves :size="13" style="margin-right: 5px" />{{ sharksPaused ? '恢复深海动效' : '深海动效：开' }}
        </el-button>
        <el-button size="small" @click="newThread">
          <MessageSquarePlus :size="13" style="margin-right: 5px" />新对话
        </el-button>
      </div>
    </header>

    <div v-else class="m-chat-bar">
      <el-button size="small" @click="railOpen = !railOpen">
        <History :size="13" style="margin-right: 4px" />历史 ({{ threads.length }})
      </el-button>
      <span class="m-chat-mode">{{ effort === 'deep' ? '深度拆解' : effort === 'light' ? '轻提示' : '苏格拉底' }}</span>
      <el-button size="small" type="primary" @click="newThread">
        <MessageSquarePlus :size="13" style="margin-right: 4px" />新对话
      </el-button>
    </div>

    <div class="chat-shell" :class="{ 'chat-shell--rail-open': railOpen }">
      <aside v-show="railOpen" class="thread-rail">
        <div class="rail-head">
          <span class="rail-label">最近对话</span>
          <button type="button" class="rail-close-btn" title="收起历史对话" @click="railOpen = false">
            <PanelLeftClose :size="14" />
          </button>
        </div>
        <div class="rail-list">
          <div
            v-for="t in threads"
            :key="t.id"
            class="thread-row"
            :class="{ active: t.id === activeId }"
          >
            <button
              type="button"
              class="thread-item"
              :class="{ active: t.id === activeId }"
              @click="selectThread(t.id)"
            >
              <span class="thread-title">{{ t.title }}</span>
              <span class="thread-mode">{{ t.mode === 'socratic' ? '苏格拉底' : '深度拆解' }}</span>
            </button>
            <button
              type="button"
              class="thread-del"
              title="删除对话"
              aria-label="删除对话"
              @click.stop="removeThread(t.id)"
            >
              <Trash2 :size="12" />
            </button>
          </div>
          <div v-if="!threads.length" class="rail-empty">还没有对话，直接在右侧问一句就行。</div>
        </div>
        <div class="rail-foot">
          {{ auth.demoMode ? '对话只保存在本机浏览器，换设备不会同步' : '对话已同步到个人账号，可在其他设备继续' }}
        </div>
      </aside>

      <section class="chat-main">
        <div ref="scrollRef" class="chat-scroll">
          <div v-if="!hasMessages" class="chat-empty">
            <div class="empty-card">
              <div class="empty-card-head">
                <ThinkingOrb :size="52" :speed="0.95" />
                <div>
                  <div class="empty-badge"><i class="live-pulse" />深海思维伴学引擎就绪</div>
                  <h2 class="empty-title">把不会的题直接丢进来</h2>
                </div>
              </div>
              <p class="empty-sub">
                默认「苏格拉底引导」：先问你一个关键问题，引导自己迈出第一步；想要完整思路可切到「深度拆解」。
              </p>
              <div class="starter-list">
                <button v-for="s in starters" :key="s" type="button" class="starter" @click="useStarter(s)">
                  {{ s }}
                </button>
              </div>
            </div>
          </div>

          <template v-else>
            <div v-for="(m, i) in activeThread?.messages || []" :key="i" class="msg" :class="`msg--${m.role}`">
              <div class="msg-head">
                <span class="msg-role">{{ m.role === 'user' ? '我' : 'AI 导师' }}</span>
                <span v-if="m.role === 'assistant' && m.mode" class="msg-mode">
                  {{ m.mode === 'socratic' ? '苏格拉底引导' : '深度拆解' }}
                </span>
                <span
                  v-if="m.role === 'assistant' && m.tier"
                  class="msg-tier"
                  :title="`本题判定为 ${m.tier.label}，按该层级控制讲解深度`"
                >{{ m.tier.label }}</span>
                <span v-if="m.role === 'assistant' && m.model" class="msg-model">{{ formatModelBadge(m.model) }}</span>
              </div>
              <div class="msg-body">
                <MathText :content="m.content" block />
              </div>
              <div v-if="m.citations?.length" class="msg-cites">
                <button
                  v-for="c in m.citations"
                  :key="c"
                  type="button"
                  class="cite-btn"
                  @click="openCitation(c)"
                >
                  [{{ c }}] 查看知识卡
                </button>
              </div>
              <div
                v-else-if="m.role === 'assistant' && m.retrievalError"
                class="msg-nocite msg-nocite--warn"
                :title="m.retrievalError"
              >
                知识库检索异常 · 本条未作讲解（{{ m.retrievalError }}）
              </div>
              <div v-else-if="m.role === 'assistant' && m.retrieved" class="msg-nocite">
                已检索到知识卡 · 本条未标注引用编号，请对照卡片核对
              </div>
              <div v-else-if="m.role === 'assistant'" class="msg-nocite">
                未命中知识卡 · 本条为通用引导
              </div>
            </div>

            <div v-if="isActiveThinking" class="msg msg--assistant thinking">
              <div class="msg-head">
                <span class="msg-role">AI 导师</span>
                <span class="msg-mode">正在检索学科卡片</span>
              </div>
              <div class="thinking-orb-row">
                <ThinkingOrb :size="48" :speed="1.8" />
                <span class="thinking-orb-tip">180 粒子思维星环推理中 · 检索课标原文与先修链…</span>
              </div>
            </div>
          </template>
        </div>

        <div v-if="isActiveThinking" class="thought">
          <ThinkingStepParticles
            :working="isActiveThinking"
            :steps="['检索课标原文', '匹配先修链', '校验引用闭合', '组织苏格拉底引导', '生成完毕']"
          />
        </div>

        <div class="composer">
          <BorderBeam v-if="isActiveThinking" :duration="2.8" color-from="#38BDF8" color-to="#2DD4BF" :border-width="1.3" />
          <div class="composer-top">
            <ReasoningEffortSlider :model-value="effort" @update:model-value="onEffortChange" />
            <span v-if="!isMobile" class="composer-subject">{{ activeLabel }}</span>
          </div>
          <textarea
            ref="inputRef"
            v-model="draft"
            rows="2"
            class="composer-input"
            placeholder="描述你的卡点，或直接粘贴题目…"
            @keydown="onKeyDown"
          ></textarea>
          <div class="composer-foot">
            <div class="composer-foot-left">
              <VoiceGlowBar @transcript="onVoiceTranscript" />
              <span class="kbd-hint"><kbd>Enter</kbd> 发送 · <kbd>Shift</kbd>+<kbd>Enter</kbd> 换行</span>
            </div>
            <el-button type="primary" :loading="isActiveThinking" :disabled="!draft.trim()" @click="send">
              发送<ArrowUp :size="14" style="margin-left: 4px" />
            </el-button>
          </div>
        </div>
      </section>
    </div>

    <CitationDrawer v-model="citationOpen" :chunk-code="activeChunk" />
  </div>
</template>

<style scoped>
.chat-page {
  position: relative;
  display: flex;
  flex-direction: column;
  width: 100%;
  height: 100%;
  max-height: 100%;
  min-height: 0;
  padding: 10px 16px 12px;
  overflow: hidden;
  box-sizing: border-box;
}

.chat-head {
  position: relative;
  z-index: 2;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
  padding: 10px 14px;
  border-radius: 10px;
  border: 1px solid rgba(56, 189, 248, 0.18);
  background: rgba(14, 23, 34, 0.94);
}

.chat-head__right {
  display: flex;
  align-items: center;
  gap: 10px;
}

.mode-tip {
  font-size: 11.5px;
  color: var(--ink-muted);
}

.chat-shell {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 14px;
  flex: 1;
  min-height: 0;
  overflow: hidden;
  margin-top: 12px;
}

.chat-shell--rail-open {
  grid-template-columns: 224px minmax(0, 1fr);
}

/* 左侧会话栏：默认收起，展开时以半透明磨砂玻璃浮在深海鲨鱼之上 */
.thread-rail {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px;
  border-radius: 10px;
  border: 1px solid rgba(56, 189, 248, 0.15);
  background: rgba(14, 23, 34, 0.94);
  min-height: 0;
}

.rail-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}

.rail-close-btn {
  width: 24px;
  height: 24px;
  border-radius: 6px;
  border: none;
  background: transparent;
  color: var(--ink-muted);
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}

.rail-close-btn:hover {
  background: rgba(56, 189, 248, 0.12);
  color: var(--ink-primary);
}

.rail-label {
  font-size: 10.5px;
  color: var(--ink-subtle);
}

.rail-list {
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.thread-row {
  display: flex;
  align-items: center;
  gap: 2px;
  width: 100%;
  border: 1px solid transparent;
  border-radius: 7px;
  color: var(--ink-secondary);
  transition: background-color 0.14s ease, color 0.14s ease, border-color 0.14s ease;
}

.thread-row:hover {
  background: rgba(56, 189, 248, 0.1);
  color: var(--ink-primary);
}

.thread-row.active {
  background: rgba(47, 148, 234, 0.24);
  border-color: rgba(56, 189, 248, 0.44);
  color: #ffffff;
}

.thread-item {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: center;
  gap: 6px;
  flex: 1;
  min-width: 0;
  padding: 8px 6px 8px 10px;
  border: none;
  border-radius: 7px;
  background: transparent;
  color: inherit;
  font-family: var(--font-sans);
  text-align: left;
  cursor: pointer;
}

.thread-title {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12.5px;
}

.thread-mode {
  font-size: 10px;
  opacity: 0.6;
  white-space: nowrap;
}

.thread-del {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  width: 24px;
  height: 24px;
  margin-right: 4px;
  border: none;
  border-radius: 5px;
  background: transparent;
  opacity: 0;
  color: inherit;
  cursor: pointer;
}

.thread-row:hover .thread-del,
.thread-row:focus-within .thread-del,
.thread-del:focus-visible {
  opacity: 0.72;
}

.thread-del:hover {
  opacity: 1;
  background: rgba(255, 255, 255, 0.16);
}

.rail-empty {
  padding: 10px 2px;
  font-size: 12px;
  line-height: 1.7;
  color: var(--ink-subtle);
}

.rail-foot {
  padding-top: 10px;
  border-top: 1px solid var(--border-hairline);
  font-size: 10.5px;
  line-height: 1.6;
  color: var(--ink-subtle);
}

/* 主对话区：无缝透出整屏深海鲨鱼 */
.chat-main {
  position: relative;
  display: flex;
  flex-direction: column;
  min-height: 0;
  min-width: 0;
  padding: 0;
  background: transparent;
  overflow: hidden;
}

.sharks-backdrop {
  position: absolute;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  opacity: 0.85;
  transition: opacity 0.55s ease;
  overflow: hidden;
}

.sharks-backdrop--ambient {
  opacity: 0.24;
}

.sharks-canvas {
  width: 100%;
  height: 100%;
}

.sharks-canvas :deep(> *) {
  width: 100%;
  height: 100%;
}

.sharks-vignette {
  position: absolute;
  inset: 0;
  background: radial-gradient(ellipse 85% 75% at 50% 42%, transparent 32%, rgba(14, 23, 34, 0.82) 100%);
  pointer-events: none;
}

.chat-scroll,
.thought,
.composer {
  position: relative;
  z-index: 1;
}

.chat-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding-right: 6px;
  scroll-behavior: smooth;
}

.chat-empty {
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  min-height: 100%;
  padding: 20px 0 12px;
}

.empty-card {
  position: relative;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-width: 540px;
  padding: 18px 20px;
  border-radius: 10px;
  border: 1px solid rgba(56, 189, 248, 0.26);
  background: rgba(17, 27, 40, 0.96);
  box-shadow: 0 12px 32px rgba(4, 10, 20, 0.42);
}

.empty-card-head {
  display: flex;
  align-items: center;
  gap: 12px;
}

.thinking-orb-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 6px 0;
}

.thinking-orb-tip {
  font-size: 12.5px;
  color: #7cd4fd;
}

.empty-badge {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  align-self: flex-start;
  padding: 2px 9px;
  border-radius: 4px;
  background: rgba(56, 189, 248, 0.14);
  border: 1px solid rgba(56, 189, 248, 0.34);
  font-size: 11px;
  font-weight: 600;
  color: #7cd4fd;
}

.live-pulse {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #38bdf8;
  box-shadow: 0 0 8px rgba(56, 189, 248, 0.85);
}

.empty-title {
  margin: 2px 0 0;
  font-family: var(--font-sans);
  font-size: 18px;
  font-weight: 700;
  color: var(--ink-primary);
}

.empty-sub {
  margin: 0;
  font-size: 13px;
  line-height: 1.8;
  color: var(--ink-muted);
}

.starter-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 6px;
}

.starter {
  padding: 9px 14px;
  border: 1px solid var(--border-hairline);
  border-radius: 999px;
  background: var(--bg-surface);
  color: var(--ink-secondary);
  font-family: var(--font-sans);
  font-size: 12.5px;
  text-align: left;
  cursor: pointer;
  transition: background-color 0.15s ease, border-color 0.15s ease, color 0.15s ease;
}

.starter:hover {
  border-color: var(--border-strong);
  background: var(--bg-surface-muted);
  color: var(--ink-primary);
}

/* 消息 */
.msg {
  padding: 14px 0;
  border-bottom: 1px solid var(--border-hairline);
}

.msg:last-child {
  border-bottom: none;
}

.msg-head {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 6px 8px;
  margin-bottom: 6px;
}

.msg-role {
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-muted);
}

.msg-mode {
  font-size: 11.5px;
  padding: 1px 8px;
  border-radius: 999px;
  border: 1px solid rgba(148, 163, 184, 0.32);
  color: var(--ink-secondary);
}

.msg-model {
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: rgba(203, 213, 225, 0.85);
}
.msg-tier {
  font-size: 11.5px;
  padding: 1px 8px;
  border-radius: 999px;
  background: rgba(47, 148, 234, 0.16);
  color: #7cd4fd;
  border: 1px solid rgba(56, 189, 248, 0.34);
  letter-spacing: 0.02em;
}

.msg-body {
  max-width: 780px;
  font-size: 13.5px;
  line-height: 1.85;
  color: var(--ink-primary);
  white-space: pre-line;
}

.msg--user .msg-body {
  max-width: 720px;
  padding: 10px 14px;
  border-left: 2.5px solid var(--ink-primary);
  background: var(--bg-surface-muted);
  border-radius: 0 10px 10px 0;
  color: var(--ink-primary);
}

.msg-cites {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;
}

.msg-nocite {
  margin-top: 7px;
  font-size: 11.5px;
  color: var(--ink-subtle);
}

.msg-nocite--warn {
  color: var(--vermilion);
  word-break: break-all;
}

.cite-btn {
  padding: 3px 10px;
  border: 1px solid var(--jade-border);
  border-radius: 999px;
  background: var(--jade-soft);
  color: var(--jade);
  font-family: var(--font-mono);
  font-size: 11.5px;
  cursor: pointer;
}

.cite-btn:hover {
  border-color: var(--jade);
  background: var(--jade);
  color: #ffffff;
}

.thinking .msg-body {
  display: none;
}

/* 输入区 */
.composer {
  position: relative;
  overflow: hidden;
  flex-shrink: 0;
  margin-top: 12px;
  padding: 12px 14px;
  border-radius: 10px;
  border: 1px solid var(--border-hairline);
  background: rgba(18, 29, 43, 0.97);
}

.composer-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 8px;
}

.mode-toggle {
  display: inline-flex;
  gap: 4px;
  padding: 3px;
  border-radius: 999px;
  background: var(--bg-surface-muted);
}

.mode-toggle button {
  padding: 4px 12px;
  border: none;
  border-radius: 999px;
  background: transparent;
  color: var(--ink-muted);
  font-family: var(--font-sans);
  font-size: 11.5px;
  cursor: pointer;
  transition: background-color 0.15s ease, color 0.15s ease;
}

.mode-toggle button.active {
  background: rgba(47, 148, 234, 0.28);
  color: #ffffff;
  box-shadow: inset 0 0 0 1px rgba(56, 189, 248, 0.45);
}

.composer-subject {
  font-size: 11px;
  color: var(--ink-subtle);
}

.composer-input {
  width: 100%;
  padding: 10px 14px;
  border: 1px solid var(--border-hairline);
  border-radius: 14px;
  background: var(--bg-surface);
  font-family: var(--font-sans);
  font-size: 13.5px;
  line-height: 1.8;
  color: var(--ink-primary);
  outline: none;
  resize: vertical;
  min-height: 64px;
}

.composer-input:focus {
  border-color: var(--ink-primary);
}

.composer-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 8px;
}

.composer-foot-left {
  display: inline-flex;
  align-items: center;
  gap: 10px;
}

.kbd-hint {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11px;
  color: var(--ink-subtle);
}

.kbd-hint kbd {
  font-family: var(--font-mono);
  font-size: 11px;
  padding: 1px 5px;
  border: 1px solid var(--border-hairline);
  border-radius: 4px;
  background: var(--bg-surface-muted);
  color: var(--ink-muted);
}

@media (max-width: 960px) {
  /* 窄屏同样竖向铺满：输入区贴底，消息区自己滚动，不再留一截空白 */
  .chat-page {
    height: 100%;
    padding: 12px 14px;
  }
  .chat-shell {
    grid-template-columns: 1fr;
  }
  .thread-rail {
    border-right: none;
    border-bottom: 1px solid var(--border-hairline);
    padding: 0 0 10px;
    max-height: 150px;
  }
  .chat-main {
    padding-left: 0;
  }
}

.thought {
  padding: 0 2px 10px;
  color: var(--ink-secondary);
}

.m-chat-bar {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 6px 10px;
  border-radius: 10px;
  border: 1px solid rgba(56, 189, 248, 0.18);
  background: rgba(14, 23, 34, 0.94);
  flex-shrink: 0;
}

.m-chat-mode {
  font-size: 11.5px;
  color: #7dd3fc;
  white-space: nowrap;
}

@media (max-width: 640px) {
  .chat-page {
    padding: 8px 12px 18px;
  }
  .chat-shell {
    position: relative;
    margin-top: 8px;
    gap: 8px;
  }
  .thread-rail {
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    z-index: 25;
    max-height: min(320px, 56dvh);
    overflow-y: auto;
    padding: 10px 12px;
    border-radius: 12px;
    border: 1px solid rgba(56, 189, 248, 0.28);
    background: rgba(12, 21, 33, 0.98);
    box-shadow: 0 14px 36px rgba(0, 0, 0, 0.58);
  }
  .chat-scroll {
    padding-right: 0;
  }
  .chat-empty {
    justify-content: flex-start;
    padding: 6px 0 10px;
  }
  .empty-card {
    padding: 14px;
  }
  .empty-title {
    font-size: 16px;
  }
  .composer {
    margin-top: 8px;
    padding: 10px;
  }
  .composer-top {
    flex-wrap: wrap;
    gap: 6px;
  }
  .composer-input {
    min-height: 52px;
    padding: 8px 12px;
  }
  .composer-foot {
    gap: 8px;
    flex-wrap: nowrap;
  }
  .composer-foot-left {
    flex-shrink: 0;
  }
  .composer-foot :deep(.el-button) {
    flex-shrink: 0;
    white-space: nowrap;
  }
}

@media (max-width: 900px) and (max-height: 460px) {
  .chat-page {
    padding: 6px 10px 8px;
  }
  .chat-shell {
    margin-top: 6px;
    gap: 6px;
  }
  .composer {
    margin-top: 6px;
    padding: 6px 10px;
  }
  .composer-top {
    margin-bottom: 5px;
  }
  .composer-input {
    min-height: 36px;
    padding: 6px 10px;
    line-height: 1.5;
  }
  .composer-foot {
    margin-top: 5px;
  }
}
</style>

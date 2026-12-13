<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { toast } from 'vue-sonner'
import { ArrowUp, MessageSquarePlus, Trash2 } from 'lucide-vue-next'
import { api } from '@/api/client'
import { useAuthStore } from '@/stores/auth'
import { useSubjectStore } from '@/stores/subject'
import MathText from '@/components/MathText.vue'
import AsciiWave from '@/components/AsciiWave.vue'
import CitationDrawer from '@/components/CitationDrawer.vue'
import ThoughtLine from '@/components/design/ThoughtLine.vue'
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
const subjectStore = useSubjectStore()

const threads = ref<ChatThread[]>([])
const activeId = ref('')
const mode = ref<ChatMode>('socratic')
const draft = ref('')
const thinking = ref(false)

const scrollRef = ref<HTMLElement | null>(null)
const inputRef = ref<HTMLTextAreaElement | null>(null)

const citationOpen = ref(false)
const activeChunk = ref<string | null>(null)

const activeThread = computed(() => threads.value.find((t) => t.id === activeId.value) || null)
const activeLabel = computed(() => subjectStore.activeLabel)

const starters = [
  '帮我拆解「带电粒子在匀强磁场中的圆周运动」这类题',
  '用苏格拉底方式问我：动量守恒的适用条件',
  '我今晚只有 20 分钟，怎么复习效率最高？'
]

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

async function loadServerMessages(thread: ChatThread) {
  if (!thread.serverId) return
  const list = await api.listChatMessages(thread.serverId).catch(() => [])
  thread.messages = list.map(mapServerMessage)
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
  const thread = activeThread.value
  if (thread) {
    thread.mode = next
    if (!auth.demoMode && thread.serverId) {
      void api.updateChatThread(thread.serverId, { mode: next }).catch(() => {})
    }
  }
  persist()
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
  if (!text || thinking.value) return

  if (!activeThread.value) {
    await newThread()
  }
  const thread = activeThread.value
  if (!thread) return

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
  thinking.value = true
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
    const reply = await api.chat({
      mode: thread.mode,
      subject: subjectStore.activeSubject,
      threadId: thread.serverId,
      messages: thread.messages.map((m) => ({ role: m.role, content: m.content }))
    })
    thread.messages.push({
      role: 'assistant',
      content: reply.reply,
      mode: reply.mode,
      citations: reply.citations,
      model: reply.model,
      grounded: reply.grounded,
      tier: reply.tier,
      createdAt: Date.now()
    })
    if (!auth.demoMode && thread.serverId) {
      const list = await api.listChatThreads().catch(() => [])
      const latest = list.find((item) => item.id === thread.serverId)
      if (latest) {
        thread.title = latest.title
        thread.mode = latest.mode
        mode.value = latest.mode
        thread.updatedAt = Date.parse(latest.updatedAt) || Date.now()
      }
    }
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '对话失败，请稍后重试')
    thread.messages.push({
      role: 'assistant',
      content: '这次请求没有成功（可能是 AI 服务或网络抖动），你可以再发一次，或先切到「直接讲解」试试。',
      mode: thread.mode,
      createdAt: Date.now()
    })
  } finally {
    thinking.value = false
    thread.updatedAt = Date.now()
    persist()
    await nextTick()
    scrollToBottom()
    inputRef.value?.focus()
  }
}

watch(
  () => subjectStore.activeSubject,
  () => {
    // 换学科不打断当前对话，只在新消息里带上新学科
  }
)

onMounted(async () => {
  await loadThreads()
  nextTick(scrollToBottom)
})
</script>

<template>
  <div class="chat-page">
    <header class="chat-head">
      <div>
        <div class="page-header__eyebrow">学科对话 · {{ activeLabel }}</div>
        <h1 class="page-header__title">AI 学科导师</h1>
      </div>
      <div class="chat-head__right">
        <span class="mode-tip">苏格拉底模式只推进下一步，不直接给答案</span>
        <el-button @click="newThread">
          <MessageSquarePlus :size="14" style="margin-right: 5px" />新对话
        </el-button>
      </div>
    </header>

    <div class="chat-shell">
      <aside class="thread-rail">
        <div class="rail-label">最近对话</div>
        <div class="rail-list">
          <button
            v-for="t in threads"
            :key="t.id"
            type="button"
            class="thread-item"
            :class="{ active: t.id === activeId }"
            @click="selectThread(t.id)"
          >
            <span class="thread-title">{{ t.title }}</span>
            <span class="thread-mode">{{ t.mode === 'socratic' ? '苏格拉底' : '直接讲解' }}</span>
            <span class="thread-del" title="删除对话" @click.stop="removeThread(t.id)">
              <Trash2 :size="12" />
            </span>
          </button>
          <div v-if="!threads.length" class="rail-empty">还没有对话，直接在右侧问一句就行。</div>
        </div>
        <div class="rail-foot">
          {{ auth.demoMode ? '对话只保存在本机浏览器，换设备不会同步' : '对话已同步到个人账号，可在其他设备继续' }}
        </div>
      </aside>

      <section class="chat-main">
        <div ref="scrollRef" class="chat-scroll">
          <div v-if="!activeThread || !activeThread.messages.length" class="chat-empty">
            <AsciiWave />
            <h2 class="empty-title">把不会的题直接丢进来</h2>
            <p class="empty-sub">
              默认「苏格拉底引导」：先问你一个关键问题，逼你自己迈出第一步；想要完整思路就切「直接讲解」。
            </p>
            <div class="starter-list">
              <button v-for="s in starters" :key="s" type="button" class="starter" @click="useStarter(s)">
                {{ s }}
              </button>
            </div>
          </div>

          <template v-else>
            <div v-for="(m, i) in activeThread.messages" :key="i" class="msg" :class="`msg--${m.role}`">
              <div class="msg-head">
                <span class="msg-role">{{ m.role === 'user' ? '我' : 'AI 导师' }}</span>
                <span v-if="m.role === 'assistant' && m.mode" class="msg-mode">
                  {{ m.mode === 'socratic' ? '苏格拉底引导' : '直接讲解' }}
                </span>
                <span
                  v-if="m.role === 'assistant' && m.tier"
                  class="msg-tier"
                  :title="`本题判定为 ${m.tier.label}，按该层级控制讲解深度`"
                >{{ m.tier.code }} · {{ m.tier.label }}</span>
                <span v-if="m.role === 'assistant' && m.model" class="msg-model">{{ m.model }}</span>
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
              <div v-else-if="m.role === 'assistant'" class="msg-nocite">
                未命中知识卡 · 本条为通用引导
              </div>
            </div>

            <div v-if="thinking" class="msg msg--assistant thinking">
              <div class="msg-head">
                <span class="msg-role">AI 导师</span>
                <span class="msg-mode">正在检索学科卡片</span>
              </div>
              <AsciiWave compact />
            </div>
          </template>
        </div>

        <div v-if="thinking" class="thought">
          <ThoughtLine
            label="正在检索知识包并组织回答…"
            done-label="想好了"
            :steps="['检索相关考点与原文', '比对你的错题记录', '组织讲解路径']"
            :working="thinking"
            :font-size="12.5"
            collapsible
          />
        </div>

        <div class="composer">
          <div class="composer-top">
            <div class="mode-toggle">
              <button type="button" :class="{ active: mode === 'socratic' }" @click="setMode('socratic')">
                苏格拉底引导
              </button>
              <button type="button" :class="{ active: mode === 'direct' }" @click="setMode('direct')">
                直接讲解
              </button>
            </div>
            <span class="composer-subject">{{ activeLabel }}</span>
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
            <span class="kbd-hint"><kbd>Enter</kbd> 发送 · <kbd>Shift</kbd>+<kbd>Enter</kbd> 换行</span>
            <el-button type="primary" :loading="thinking" :disabled="!draft.trim()" @click="send">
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
  display: flex;
  flex-direction: column;
  height: 100vh;
  max-width: 1280px;
  margin: 0 auto;
  padding: 30px 34px 22px;
}

.chat-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  padding-bottom: 18px;
  border-bottom: 1px solid var(--border-hairline);
}

.chat-head__right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.mode-tip {
  font-size: 11.5px;
  color: var(--ink-subtle);
}

.chat-shell {
  display: grid;
  grid-template-columns: 218px minmax(0, 1fr);
  gap: 0;
  flex: 1;
  min-height: 0;
  margin-top: 16px;
}

/* 左侧会话栏 */
.thread-rail {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding-right: 16px;
  border-right: 1px solid var(--border-hairline);
  min-height: 0;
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

.thread-item {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto auto;
  align-items: center;
  gap: 6px;
  width: 100%;
  padding: 8px 10px;
  border: none;
  border-radius: 10px;
  background: transparent;
  color: var(--ink-secondary);
  font-family: var(--font-sans);
  text-align: left;
  cursor: pointer;
  transition: background-color 0.14s ease, color 0.14s ease;
}

.thread-item:hover {
  background: var(--bg-surface-muted);
  color: var(--ink-primary);
}

.thread-item.active {
  background: var(--ink-primary);
  color: var(--ink-inverse);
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
  width: 18px;
  height: 18px;
  border-radius: 5px;
  opacity: 0;
  color: inherit;
}

.thread-item:hover .thread-del {
  opacity: 0.6;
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

/* 主对话区 */
.chat-main {
  display: flex;
  flex-direction: column;
  min-height: 0;
  padding-left: 22px;
}

.chat-scroll {
  flex: 1;
  overflow-y: auto;
  padding-right: 6px;
  scroll-behavior: smooth;
}

.chat-empty {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 34px 0 10px;
  max-width: 560px;
}

.empty-title {
  margin: 6px 0 0;
  font-family: var(--font-serif);
  font-size: 20px;
  font-weight: 600;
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
  gap: 8px;
  margin-bottom: 6px;
}

.msg-role {
  font-size: 11px;
  font-weight: 600;
  color: var(--ink-muted);
}

.msg-mode {
  font-size: 10px;
  padding: 1px 7px;
  border-radius: 999px;
  border: 1px solid var(--border-hairline);
  color: var(--ink-subtle);
}

.msg-model {
  font-family: var(--font-mono);
  font-size: 10px;
  color: var(--ink-subtle);
}
.msg-tier {
  font-size: 10px;
  padding: 1px 7px;
  border-radius: 999px;
  background: var(--accent-wash, #eef3f9);
  color: var(--ink-muted, #4b5b70);
  border: 1px solid rgba(29, 59, 99, 0.18);
  letter-spacing: 0.02em;
}

.msg-body {
  max-width: 780px;
  font-size: 14px;
  line-height: 1.9;
  color: #33322f;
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
  font-size: 10.5px;
  color: var(--ink-subtle);
}

.cite-btn {
  padding: 2px 9px;
  border: 1px solid var(--jade-border);
  border-radius: 999px;
  background: var(--jade-soft);
  color: var(--jade);
  font-family: var(--font-mono);
  font-size: 10.5px;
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
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1.5px solid var(--ink-primary);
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
  background: var(--ink-primary);
  color: var(--ink-inverse);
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

.kbd-hint {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11px;
  color: var(--ink-subtle);
}

.kbd-hint kbd {
  font-family: var(--font-mono);
  font-size: 10px;
  padding: 1px 5px;
  border: 1px solid var(--border-hairline);
  border-radius: 4px;
  background: var(--bg-surface-muted);
  color: var(--ink-muted);
}

@media (max-width: 960px) {
  .chat-page {
    height: auto;
    padding: 16px 18px;
  }
  .chat-shell {
    grid-template-columns: 1fr;
  }
  .thread-rail {
    border-right: none;
    border-bottom: 1px solid var(--border-hairline);
    padding: 0 0 10px;
    max-height: 180px;
  }
  .chat-main {
    padding-left: 0;
    min-height: 60vh;
  }
}

.thought {
  padding: 0 2px 10px;
  color: var(--ink-secondary);
}
</style>

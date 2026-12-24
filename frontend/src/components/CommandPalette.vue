<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  BarChart3,
  BookMarked,
  Brain,
  Clock3,
  FileText,
  FileUp,
  Layers,
  MessageSquare,
  Network,
  Search,
  ShieldCheck,
  Sparkles
} from 'lucide-vue-next'
import { api } from '@/api/client'
import { useSubjectStore } from '@/stores/subject'

const props = defineProps<{ modelValue: boolean }>()
const emit = defineEmits<{
  (e: 'update:modelValue', v: boolean): void
  (e: 'open-audit'): void
  (e: 'open-catalog'): void
}>()

const router = useRouter()
const subjectStore = useSubjectStore()
const query = ref('')
const inputRef = ref<HTMLInputElement | null>(null)

interface PaletteAction {
  id: string
  group: string
  label: string
  hint: string
  run: () => void
  icon: unknown
}

// 笔记与试卷是懒加载的搜索结果，第一次打开面板时才建索引
const dynamicItems = ref<PaletteAction[]>([])
let indexedSubject = ''
let indexing = false

async function ensureSearchIndex() {
  if (indexing) return
  if (indexedSubject === subjectStore.activeSubject) return
  indexing = true
  try {
    const [vault, tasks] = await Promise.all([
      api.getObsidianPreview(subjectStore.activeSubject).catch(() => null),
      api.listTasks().catch(() => [])
    ])
    const notes = (vault?.files || []).map<PaletteAction>((f) => ({
      id: `note-${f.path}`,
      group: '知识库笔记',
      label: f.title,
      hint: `${f.folder} · ${f.wikilinks.length} 条双链`,
      icon: FileText,
      run: () => router.push({ path: '/knowledge', query: { file: f.path } })
    }))
    const taskItems = tasks.map<PaletteAction>((t) => ({
      id: `task-${t.id}`,
      group: '试卷',
      label: t.fileName,
      hint: `${t.taskNo} · ${t.status}`,
      icon: FileText,
      run: () => router.push(`/task/${t.id}`)
    }))
    dynamicItems.value = [...notes, ...taskItems]
    indexedSubject = subjectStore.activeSubject
  } finally {
    indexing = false
  }
}

const actions = computed<PaletteAction[]>(() => {
  const nav: PaletteAction[] = [
    { id: 'nav-dashboard', group: '页面跳转', label: '学情诊断看板', hint: '/dashboard', icon: BarChart3, run: () => router.push('/dashboard') },
    { id: 'nav-chat', group: '页面跳转', label: 'AI 学科对话（苏格拉底 / 直接讲解）', hint: '/chat', icon: MessageSquare, run: () => router.push('/chat') },
    { id: 'nav-upload', group: '页面跳转', label: '上传试卷与 8 态解析', hint: '/upload', icon: FileUp, run: () => router.push('/upload') },
    { id: 'nav-task', group: '页面跳转', label: '试卷归因工作台', hint: '/task/latest', icon: Sparkles, run: () => router.push('/task/latest') },
    { id: 'nav-review', group: '页面跳转', label: 'FSRS 今日错题复习', hint: '/review', icon: Clock3, run: () => router.push('/review') },
    { id: 'nav-history', group: '页面跳转', label: '历史试卷台账与导出', hint: '/history', icon: BookMarked, run: () => router.push('/history') },
    { id: 'nav-profile', group: '页面跳转', label: '个人认知画像与诊断', hint: '/profile · 五维雷达', icon: Brain, run: () => router.push('/profile') },
    { id: 'nav-knowledge', group: '页面跳转', label: '双链知识库与知识星图', hint: '/knowledge · Obsidian Vault', icon: Network, run: () => router.push('/knowledge') },
    { id: 'tool-catalog', group: '系统工具', label: '查看多学科知识包注册表', hint: `${subjectStore.packs.length} 个学科包`, icon: Layers, run: () => emit('open-catalog') },
    { id: 'tool-audit', group: '系统工具', label: '打开工程评测与防幻觉审计', hint: '60 题基准 · 双校验消融', icon: ShieldCheck, run: () => emit('open-audit') }
  ]
  const subjects: PaletteAction[] = [
    {
      id: 'sub-all',
      group: '切换学科视角',
      label: '全学段 · 多学科聚合',
      hint: '全部学科',
      icon: Layers,
      run: () => subjectStore.setActiveSubject('all')
    },
    ...subjectStore.packs.map((p) => ({
      id: `sub-${p.code}`,
      group: '切换学科视角',
      label: `${p.name}（${p.stage}）`,
      hint: `${p.kpCount} 考点`,
      icon: Layers,
      run: () => subjectStore.setActiveSubject(p.code)
    }))
  ]
  return [...nav, ...dynamicItems.value, ...subjects]
})

// 空搜索时不罗列几十条笔记，输入关键词后才把笔记与试卷混进来
const DYNAMIC_GROUPS = new Set(['知识库笔记', '试卷'])

const filtered = computed(() => {
  const q = query.value.trim().toLowerCase()
  const pool = q ? actions.value : actions.value.filter((a) => !DYNAMIC_GROUPS.has(a.group))
  if (!q) return pool
  return pool
    .filter((a) => a.label.toLowerCase().includes(q) || a.hint.toLowerCase().includes(q) || a.group.includes(q))
    .slice(0, 40)
})

const grouped = computed(() => {
  const map = new Map<string, PaletteAction[]>()
  for (const item of filtered.value) {
    const list = map.get(item.group) || []
    list.push(item)
    map.set(item.group, list)
  }
  return Array.from(map.entries())
})

function close() {
  emit('update:modelValue', false)
}

function execute(item: PaletteAction) {
  item.run()
  close()
}

/* 键盘导航：↑↓ 选择、Enter 执行、Home/End 跳首尾。
   之前面板只支持鼠标点击，等于把「快捷搜索」的键盘路径整个断了：
   Ctrl+K 打开 → 输入关键词 → 结果出来了，按回车却没有任何反应。 */
const activeIndex = ref(-1)
const listRef = ref<HTMLElement | null>(null)

const flatItems = computed(() => filtered.value)
const activeId = computed(() => (activeIndex.value >= 0 ? flatItems.value[activeIndex.value]?.id ?? '' : ''))

function scrollActiveIntoView() {
  nextTick(() => {
    const el = listRef.value?.querySelector('.cmd-item.is-active') as HTMLElement | null
    el?.scrollIntoView({ block: 'nearest' })
  })
}

function moveActive(delta: number) {
  const n = flatItems.value.length
  if (!n) {
    activeIndex.value = -1
    return
  }
  const cur = activeIndex.value
  activeIndex.value = cur < 0 ? (delta > 0 ? 0 : n - 1) : (cur + delta + n) % n
  scrollActiveIntoView()
}

function handleInputKey(e: KeyboardEvent) {
  if (e.key === 'ArrowDown') {
    e.preventDefault()
    moveActive(1)
    return
  }
  if (e.key === 'ArrowUp') {
    e.preventDefault()
    moveActive(-1)
    return
  }
  if (e.key === 'Home') {
    e.preventDefault()
    activeIndex.value = flatItems.value.length ? 0 : -1
    scrollActiveIntoView()
    return
  }
  if (e.key === 'End') {
    e.preventDefault()
    activeIndex.value = flatItems.value.length - 1
    scrollActiveIntoView()
    return
  }
  if (e.key === 'Enter') {
    if (e.isComposing) return
    e.preventDefault()
    const item = flatItems.value[activeIndex.value]
    if (item) execute(item)
  }
}

function handleGlobalKey(e: KeyboardEvent) {
  if (e.key === 'Escape' && props.modelValue) {
    close()
  }
}

watch(
  () => props.modelValue,
  async (open) => {
    if (open) {
      query.value = ''
      activeIndex.value = 0
      await nextTick()
      inputRef.value?.focus()
      void ensureSearchIndex()
    }
  },
  { immediate: true }
)

// 查询词一变就回到第一条（与常见命令面板一致），并把索引夹回有效范围
watch(filtered, (list) => {
  if (!props.modelValue) return
  activeIndex.value = list.length ? 0 : -1
})

onMounted(() => window.addEventListener('keydown', handleGlobalKey))
onBeforeUnmount(() => window.removeEventListener('keydown', handleGlobalKey))
</script>

<template>
  <Teleport to="body">
    <Transition name="cmd-fade">
      <div v-if="modelValue" class="cmd-backdrop" @click.self="close">
        <div class="cmd-panel" role="dialog" aria-label="快捷命令面板">
          <div class="cmd-input-row">
            <Search :size="16" class="cmd-search-icon" />
            <input
              ref="inputRef"
              v-model="query"
              type="text"
              class="cmd-input"
              placeholder="搜索页面、笔记、试卷或学科包..."
              @keydown="handleInputKey"
            />
            <kbd class="cmd-kbd">ESC</kbd>
          </div>
          <div class="cmd-body" ref="listRef">
            <div v-for="[group, items] in grouped" :key="group" class="cmd-group">
              <div class="cmd-group-title">{{ group }}</div>
              <button
                v-for="item in items"
                :key="item.id"
                type="button"
                class="cmd-item"
                :class="{ 'is-active': item.id === activeId }"
                :aria-selected="item.id === activeId"
                @click="execute(item)"
                @mousemove="activeIndex = flatItems.indexOf(item)"
              >
                <component :is="item.icon" :size="15" class="cmd-item-icon" />
                <span class="cmd-item-label">{{ item.label }}</span>
                <span class="cmd-item-hint num-tabular">{{ item.hint }}</span>
              </button>
            </div>
            <div v-if="!grouped.length" class="cmd-empty">未找到匹配项</div>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.cmd-backdrop {
  position: fixed;
  inset: 0;
  z-index: 3000;
  background: rgba(7, 13, 22, 0.68);
  backdrop-filter: blur(6px);
  display: flex;
  justify-content: center;
  align-items: flex-start;
  padding-top: 13vh;
}

.cmd-panel {
  width: 100%;
  max-width: 540px;
  background: #1b2838;
  border: 1px solid #314863;
  border-radius: 10px;
  box-shadow: 0 24px 60px rgba(4, 10, 20, 0.55), 0 0 0 1px rgba(56, 189, 248, 0.14);
  overflow: hidden;
}

.cmd-input-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 13px 16px;
  border-bottom: 1px solid var(--border-hairline);
}

.cmd-search-icon {
  color: var(--ink-muted);
  flex-shrink: 0;
}

.cmd-input {
  flex: 1;
  border: none;
  outline: none;
  font-size: 14px;
  font-family: var(--font-sans);
  color: var(--ink-primary);
  background: transparent;
}

.cmd-kbd {
  font-family: var(--font-mono);
  font-size: 10.5px;
  padding: 2px 6px;
  border-radius: 5px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface-muted);
  color: var(--ink-muted);
}

.cmd-body {
  max-height: 360px;
  overflow-y: auto;
  padding: 8px;
}

.cmd-group + .cmd-group {
  margin-top: 8px;
}

.cmd-group-title {
  font-size: 11px;
  font-weight: 600;
  color: var(--ink-muted);
  padding: 6px 10px 4px;
}

.cmd-item {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border: none;
  border-radius: 8px;
  background: transparent;
  color: var(--ink-primary);
  font-size: 13px;
  font-family: var(--font-sans);
  cursor: pointer;
  text-align: left;
  transition: background-color 0.12s ease;
}

.cmd-item:hover,
.cmd-item.is-active {
  background: var(--bg-surface-muted);
}

.cmd-item-icon {
  color: var(--ink-muted);
  flex-shrink: 0;
}

.cmd-item-label {
  flex: 1;
  font-weight: 500;
}

.cmd-item-hint {
  font-size: 11.5px;
  color: var(--ink-subtle);
}

.cmd-empty {
  text-align: center;
  padding: 28px 16px;
  font-size: 13px;
  color: var(--ink-muted);
}

.cmd-fade-enter-active,
.cmd-fade-leave-active {
  transition: opacity 0.14s ease;
}
.cmd-fade-enter-from,
.cmd-fade-leave-to {
  opacity: 0;
}
</style>

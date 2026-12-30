<script setup lang="ts">
import { computed, nextTick, onActivated, onBeforeUnmount, onDeactivated, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { toast } from 'vue-sonner'
import {
  ChevronRight,
  Clock3,
  Copy,
  Crosshair,
  Download,
  FileText,
  FolderSync,
  FolderTree,
  GitBranch,
  Globe,
  MessageSquare,
  Network,
  NotebookPen,
  PlayCircle,
  Search,
  Share2,
  Sparkles,
  Trash2,
  Upload
} from 'lucide-vue-next'
import { ElMessageBox } from 'element-plus'
import type { EChartsType } from '@/utils/echarts'
import { initChart } from '@/utils/chart'
import { api } from '@/api/client'
import { createScopedRequest } from '@/utils/scopedRequest'
import { useSubjectStore } from '@/stores/subject'
import { triggerBlobDownload } from '@/utils/obsidianVault'
import { formatCategoryLabel, formatKnowledgeTag, formatKnowledgeTitle, formatVaultFolder } from '@/utils/displayLabels'
import { escapeHtml } from '@/utils/mathRender'
import SailingToc from '@/components/motion/SailingToc.vue'
import GlassFolderCard, { type FolderCardItem } from '@/components/motion/GlassFolderCard.vue'
import CollectionLayoutMorph, { type MorphCardItem } from '@/components/motion/CollectionLayoutMorph.vue'
import StackedMetadataTags, { type MetadataTagItem } from '@/components/motion/StackedMetadataTags.vue'
import NotesHighlighter from '@/components/motion/NotesHighlighter.vue'
import GlassTabs from '@/components/motion/GlassTabs.vue'
import NoteImportDrawer from '@/components/NoteImportDrawer.vue'
import NoteMarkdownPreview from '@/components/NoteMarkdownPreview.vue'
import InfiniteKnowledgeSphere from '@/components/knowledge/InfiniteKnowledgeSphere.vue'
import OpticalClickSpark from '@/components/motion/OpticalClickSpark.vue'
import { inlineToText, parseMarkdown, pickFrontmatter, type InlineSeg } from '@/utils/markdownBlocks'
import { renderLatex } from '@/utils/mathRender'
import MarkdownInline from '@/components/MarkdownInline.vue'
import PrerequisiteGraph from '@/components/PrerequisiteGraph.vue'
import { defineAsyncComponent } from 'vue'
import MobileBottomSheet from '@/components/mobile/MobileBottomSheet.vue'
import { releaseViewport, useViewport } from '@/composables/useViewport'
import type { PrerequisiteGraph as PrereqGraphData } from '@/types/domain'

const AdaptiveQuizDrawer = defineAsyncComponent(() => import('@/components/AdaptiveQuizDrawer.vue'))

const route = useRoute()
const router = useRouter()
import type {
  ObsidianGraphNode,
  ObsidianGraphResponse,
  ObsidianLocalSyncResponse,
  ObsidianVaultFile,
  ObsidianVaultPreview,
  UserStudyNoteItem
} from '@/types/domain'

const subjectStore = useSubjectStore()
const { isMobile } = useViewport()
const mobileTab = ref<'cards' | 'graph'>('cards')
const mobileFolder = ref('all')
const mobileSheetOpen = ref(false)
const mobileActiveFile = ref<ObsidianVaultFile | null>(null)

const mobileGraphDegree = computed(() => {
  const map = new Map<string, number>()
  for (const e of vaultGraph.value?.edges || []) {
    map.set(e.source, (map.get(e.source) || 0) + 1)
    map.set(e.target, (map.get(e.target) || 0) + 1)
  }
  return map
})

const mobileGraphNodes = computed(() => {
  const q = fileQuery.value.trim().toLowerCase()
  return (vaultGraph.value?.nodes || [])
    .filter((n) => !q || `${n.label}${n.folder}${n.type}`.toLowerCase().includes(q))
    .slice(0, 60)
})

function switchMobileTab(tab: 'cards' | 'graph') {
  mobileTab.value = tab
  if (tab === 'graph' && !vaultGraph.value && !graphLoading.value) {
    void loadGraph()
  }
}

function openMobileGraphNode(node: ObsidianGraphNode) {
  const matched = (vault.value?.files || []).find((f) => f.path === node.path)
  if (matched) {
    openMobileFileSheet(matched)
  } else {
    toast.info(`${node.label}（${node.folder || node.type}）`)
  }
}

const mobileFlatFiles = computed(() => {
  const q = fileQuery.value.trim().toLowerCase()
  return (vault.value?.files || []).filter((f) => {
    if (mobileFolder.value !== 'all' && f.folder !== mobileFolder.value) return false
    if (q && !`${f.title}${f.path}${f.tags.join(' ')}${f.content}`.toLowerCase().includes(q)) return false
    return true
  })
})

function openMobileFileSheet(file: ObsidianVaultFile) {
  selectedPath.value = file.path
  mobileActiveFile.value = file
  mobileSheetOpen.value = true
}

const loading = ref(true)
const downloading = ref(false)
const syncingLocal = ref(false)
const importingNotes = ref(false)

const vault = ref<ObsidianVaultPreview | null>(null)
const vaultGraph = ref<ObsidianGraphResponse | null>(null)
const vaultError = ref('')
const graphLoading = ref(false)
const graphError = ref('')
const userNotes = ref<UserStudyNoteItem[]>([])
const syncResult = ref<ObsidianLocalSyncResponse | null>(null)

const studioTab = ref<'tree' | 'graph' | 'sync'>('tree')
const graphViewMode = ref<'sphere' | 'force'>('sphere')
const viewActive = ref(true)
const selectedPath = ref('')
const fileQuery = ref('')
const vaultDirName = ref('ZhiYue-Vault')
const noteDraftKey = ref('')
const noteDraftText = ref('')

const graphEl = ref<HTMLDivElement | null>(null)
let graphChart: EChartsType | null = null
let resizeObserver: ResizeObserver | null = null

const GRAPH_CATEGORIES = [
  { key: 'moc', name: '00-MOC 总图', color: '#38BDF8' },
  { key: 'exam', name: '01-试卷归档', color: '#B25BF5' },
  { key: 'mistake', name: '02-错题原子卡', color: '#F43F5E' },
  { key: 'kp', name: '03-知识点星图', color: '#2DD4BF' },
  { key: 'profile', name: '04-个人画像', color: '#F5B731' },
  { key: 'note', name: '05-手写笔记', color: '#F472B6' }
]

const activeAnchor = ref('')

function onTocSelect(anchor: string) {
  activeAnchor.value = anchor
  scrollToAnchor(anchor)
}

const activeFile = computed<ObsidianVaultFile | null>(() => {
  if (!vault.value?.files.length) return null
  return vault.value.files.find((f) => f.path === selectedPath.value) || vault.value.files[0]
})

const treeFilter = ref<'all' | 'weak' | 'noted'>('all')
const notedPathSet = computed(() => new Set(userNotes.value.map((n) => n.noteKey)))

function fileMasteryTone(f: ObsidianVaultFile): 'weak' | 'ok' | '' {
  if (f.tags.some((t) => t.startsWith('status/weak'))) return 'weak'
  if (f.tags.some((t) => t.startsWith('status/mastered'))) return 'ok'
  return ''
}

const groupedFiles = computed(() => {
  const q = fileQuery.value.trim().toLowerCase()
  const map = new Map<string, ObsidianVaultFile[]>()
  for (const f of vault.value?.files || []) {
    if (treeFilter.value === 'weak' && !f.tags.some((t) => t.startsWith('status/weak')) && f.folder !== '02-错题原子卡') {
      continue
    }
    if (treeFilter.value === 'noted' && f.folder !== '05-手写笔记' && !notedPathSet.value.has(f.path)) {
      continue
    }
    if (q && !`${f.title}${f.path}${f.tags.join(' ')}${f.content}`.toLowerCase().includes(q)) continue
    const list = map.get(f.folder) || []
    list.push(f)
    map.set(f.folder, list)
  }
  return Array.from(map.entries())
})

const filteredCount = computed(() => groupedFiles.value.reduce((s, [, list]) => s + list.length, 0))

const FOLDER_ACCENTS = ['#4BA3E3', '#3DA599', '#D96B76', '#D4A24C', '#818CF8']

const folderCards = computed<FolderCardItem[]>(() =>
  groupedFiles.value.slice(0, 4).map(([folder, list], idx) => ({
    folder,
    label: formatVaultFolder(folder),
    count: list.length,
    previews: list.slice(0, 3).map((f) => displayTitle(f.title)),
    accent: FOLDER_ACCENTS[idx % FOLDER_ACCENTS.length]
  }))
)

const morphPackItems = computed<MorphCardItem[]>(() =>
  subjectStore.packs.map((p) => ({
    id: p.code,
    title: p.name,
    subtitle: `${p.stage} · ${formatCategoryLabel(p.category)} · ${p.description}`,
    badge: `${p.kpCount} 考点`,
    meta: `${p.chunkCount} 卡片 · ${p.edgeCount} 先修边`,
    active: subjectStore.activeSubject === p.code
  }))
)

const studioTabOptions = computed(() => [
  { value: 'tree', label: '笔记与双链' },
  { value: 'graph', label: '知识星图' },
  { value: 'sync', label: '同步与回流', badge: userNotes.value.length }
])

const activeStackedTags = computed<MetadataTagItem[]>(() =>
  frontmatter.value.tags.map((t) => {
    const tone = tagTone(t)
    return {
      label: `#${shortTag(t)}`,
      tone:
        tone === 'danger'
          ? 'coral'
          : tone === 'warn'
            ? 'ochre'
            : tone === 'ok'
              ? 'teal'
              : tone === 'ink'
                ? 'blue'
                : 'muted'
    }
  })
)

function selectFolderCard(folder: string) {
  studioTab.value = 'tree'
  folderState.value = { ...folderState.value, [folder]: true }
  const hit = groupedFiles.value.find(([f]) => f === folder)?.[1]?.[0]
  if (hit) selectedPath.value = hit.path
}

function selectSubjectPack(code: string) {
  subjectStore.setActiveSubject(code)
  toast.info(code === 'all' ? '已切换至「全学段聚合」视角' : `已切换至「${subjectStore.getSubjectName(code)}」学科视角`)
}

const examArchiveCount = computed(() => (vault.value?.files || []).filter((f) => f.folder === '01-试卷归档').length)
const kpCardCount = computed(() => (vault.value?.files || []).filter((f) => f.folder === '03-知识点星图').length)

/** 目录默认只展开当前阅读文件所在分组，搜索时全部展开，避免一屏 35 条把人看晕 */
const folderState = ref<Record<string, boolean>>({})

function isFolderOpen(folder: string): boolean {
  if (fileQuery.value.trim()) return true
  const explicit = folderState.value[folder]
  if (explicit !== undefined) return explicit
  return folder === activeFile.value?.folder
}

function toggleFolder(folder: string) {
  folderState.value = { ...folderState.value, [folder]: !isFolderOpen(folder) }
}

/** 去掉 TSK-20261210-0104- / T20261218...- / T-DEMO-001- 这类内部任务前缀，只留学生看得懂的考点名 */
function displayTitle(title: string): string {
  const sep = title.lastIndexOf(' · ')
  const tail = sep >= 0 ? title.slice(sep + 3) : title
  return formatKnowledgeTitle(tail)
}

const linkDensity = computed(() => {
  const files = vault.value?.totalFiles || 0
  if (!files) return '0.0'
  return ((vault.value?.totalWikilinks || 0) / files).toFixed(1)
})

const parsed = computed(() => parseMarkdown(activeFile.value?.content || ''))
const blocks = computed(() => parsed.value.blocks)
const outline = computed(() => parsed.value.outline)

/**
 * 原文里的「我的复盘批注（增量同步保留区）」由下方的就地批注编辑器接管，
 * 这里把这段占位标题与空内容从正文里剔掉，避免出现两个同名小节。
 */
const displayBlocks = computed(() => {
  const list = blocks.value
  const idx = list.findIndex((b) => b.type === 'heading' && inlineToText(b.inlines).includes('复盘批注'))
  if (idx < 0) return list
  const head = list[idx]
  if (head.type !== 'heading') return list
  let end = list.length
  for (let i = idx + 1; i < list.length; i += 1) {
    const b = list[i]
    if (b.type === 'heading' && b.level <= head.level) {
      end = i
      break
    }
  }
  return [...list.slice(0, idx), ...list.slice(end)]
})

const displayOutline = computed(() => outline.value.filter((o) => !o.text.includes('复盘批注')))
const rawFrontmatter = computed(() => pickFrontmatter(blocks.value))
const frontmatter = computed(() => ({
  tags: rawFrontmatter.value.tags,
  meta: rawFrontmatter.value.meta.map((m) =>
    m.key === 'subject'
      ? { ...m, value: m.value === 'all' ? '全学科' : subjectStore.getSubjectName(m.value) }
      : m
  )
}))

function rawMeta(key: string): string {
  return rawFrontmatter.value.entries.find((e) => e.key === key)?.value || ''
}

const docKind = computed(() => rawMeta('type'))
const isMistakeCard = computed(() => docKind.value === 'mistake-card')

/** 元信息与标签按语义上色：批改结果、掌握度、错因一眼可辨 */
function metaTone(m: { key: string; value: string }): string {
  if (m.key === 'mark') {
    if (m.value.includes('错误')) return 'danger'
    if (m.value.includes('半对')) return 'warn'
    if (m.value.includes('正确')) return 'ok'
  }
  if (m.key === 'error_type') return 'warn'
  if (m.key === 'mastery') return 'ok'
  if (m.key === 'type') return 'ink'
  return 'muted'
}

function tagTone(tag: string): string {
  if (tag.startsWith('status/weak')) return 'warn'
  if (tag.startsWith('status/mastered')) return 'ok'
  if (tag.startsWith('error/')) return 'danger'
  if (tag === 'zhiyue/mistake') return 'danger'
  if (tag === 'zhiyue/kp') return 'ok'
  if (tag === 'zhiyue/exam') return 'ink'
  if (tag.startsWith('zhiyue/profile')) return 'warn'
  return 'muted'
}

/** 标签只展示最后一段，避免满屏 zhiyue/ 前缀 */
function shortTag(tag: string): string {
  return formatKnowledgeTag(tag)
}

/** 任务号太长，正文里只留 4 位流水号 */
function shortMeta(m: { key: string; value: string }): string {
  if (m.key === 'task_no') {
    const hit = /^TSK-\d{8}-(\d{4})/.exec(m.value)
    if (hit) return hit[1]
  }
  return m.value
}

/** 优先读 frontmatter 的 kp_code，再兼容 30 学科多种考点编码格式 */
const kpCode = computed(() => {
  const fmCode = rawMeta('kp_code').trim()
  if (fmCode) return fmCode
  for (const b of blocks.value) {
    const groups: InlineSeg[][] = []
    if ('inlines' in b) groups.push(b.inlines)
    if (b.type === 'list') groups.push(...b.items)
    if (b.type === 'callout') {
      groups.push(b.title, ...b.lines)
    }
    for (const g of groups) {
      for (const s of g) {
        if (s.type !== 'wikilink') continue
        const hit = /^(cnm_[a-z0-9]+|[A-Z]{2,}(?:_[A-Z]+)*-[A-Z0-9-]+?-\d{2,4}|[A-Z]{2,4}-\d{2,3})(?:-|$)/i.exec(s.value)
        if (hit) return hit[1]
      }
    }
  }
  return ''
})

function handleAskAiFromCard() {
  const title = activeFile.value ? displayTitle(activeFile.value.title) : (mobileActiveFile.value ? displayTitle(mobileActiveFile.value.title) : '这个知识点')
  const sub = rawMeta('subject') || subjectStore.activeSubject
  void router.push({
    path: '/chat',
    query: {
      q: `请帮我深入讲解「${title}」的核心要点与常见易错点。`,
      subject: sub && sub !== 'all' ? sub : undefined
    }
  })
}

const previewBodyRef = ref<HTMLElement | null>(null)

function scrollToAnchor(anchor: string) {
  const host = previewBodyRef.value
  if (!host) return
  const el = host.querySelector<HTMLElement>(`#${anchor}`)
  el?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

// —— 笔记动作条：把“读完”接到“练起来” ——
const reviewBusy = ref(false)
const quizOpen = ref(false)
/* 手写笔记导入抽屉：整页图片 → 结构化 Markdown */
const noteOpen = ref(false)
/* 我的笔记抽屉：没有解析试卷时，也能查看手写识别/批注保存的笔记 */
const notesOpen = ref(false)
const notePreview = ref<UserStudyNoteItem | null>(null)
const kpGraphOpen = ref(false)
const kpGraphLoading = ref(false)
const kpGraph = ref<PrereqGraphData | null>(null)
const kpGraphTitle = ref('')

function extractAdvice(): string {
  const text = activeFile.value?.content || ''
  const hit = /诊断建议[：:]\s*(.+)/.exec(text)
  return hit ? hit[1].trim() : '结合双校验归因与课标知识卡片复盘本题关键步骤。'
}

async function handleEnqueueReview() {
  reviewBusy.value = true
  try {
    const rawQuestionId = Number(rawMeta('question_id') || '0')
    if (Number.isFinite(rawQuestionId) && rawQuestionId > 0) {
      const res = await api.enqueueReviewByQuestionId(rawQuestionId)
      toast.success(
        res.added
          ? `已加入 FSRS 今日复习（当前待复习 ${res.totalDue} 道）`
          : '这道题已经在你的 FSRS 复习队列里了'
      )
      return
    }
    const taskNo = rawMeta('task_no')
    const qid = rawMeta('qid').replace(/^[Qq]\s*/, '')
    if (!taskNo || !qid) {
      toast.warning('这张卡片没有关联到具体题目，暂时无法加入复习')
      return
    }
    const tasks = await api.listTasks()
    const task = tasks.find((t) => t.taskNo === taskNo)
    if (!task) {
      toast.warning('没有找到这张卡片对应的试卷')
      return
    }
    const questions = await api.getTaskQuestions(task.id)
    const question = questions.find((q) => String(q.qid).replace(/^[Qq]\s*/, '') === String(qid))
    if (!question) {
      toast.warning('这张卡片对应的题目已被重新解析')
      return
    }
    const res = await api.enqueueReviewFromQuestion(
      question,
      task.fileName,
      rawMeta('error_type'),
      extractAdvice(),
      []
    )
    toast.success(
      res.added ? `已加入今日复习队列（当前待复习 ${res.totalDue} 题）` : '这道题已经在今日复习队列里了'
    )
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '加入复习失败')
  } finally {
    reviewBusy.value = false
  }
}

async function handleLocateTask() {
  const taskNo = rawMeta('task_no')
  if (!taskNo) {
    router.push('/task/latest')
    return
  }
  try {
    const tasks = await api.listTasks()
    const task = tasks.find((t) => t.taskNo === taskNo)
    router.push(task ? `/task/${task.id}` : '/task/latest')
  } catch {
    router.push('/task/latest')
  }
}

async function handleOpenKpGraph() {
  const code = kpCode.value
  if (!code) {
    toast.info('这张卡片里没有可识别的考点编码')
    return
  }
  kpGraphTitle.value = `${code} 先修根因链`
  kpGraphOpen.value = true
  kpGraphLoading.value = true
  try {
    kpGraph.value = await api.getKpPrerequisites(code)
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '先修链加载失败')
  } finally {
    kpGraphLoading.value = false
  }
}

function applyRouteFile() {
  const target = typeof route.query.file === 'string' ? route.query.file : ''
  if (target && vault.value?.files.some((f) => f.path === target)) {
    selectedPath.value = target
    studioTab.value = 'tree'
    return
  }
  const kpParam = typeof route.query.kp === 'string' ? route.query.kp.trim() : ''
  if (kpParam && vault.value?.files?.length) {
    const hit = vault.value.files.find(
      (f) => f.content.includes(`kp_code: ${kpParam}`) || f.title.startsWith(kpParam)
    )
    if (hit) {
      selectedPath.value = hit.path
      folderState.value = { ...folderState.value, [hit.folder]: true }
      studioTab.value = 'tree'
    }
  }
}

// —— 就地写复盘批注并回流，不用再切到同步页 ——
/** 历史批注里可能带着模板标题，展示前先剥掉 */
function stripNoteHeading(raw: string): string {
  return raw.replace(/^\s*##\s*我的复盘批注[^\n]*\n?/, '').trim()
}

const currentNotes = computed(() =>
  userNotes.value
    .filter((n) => n.noteKey === activeFile.value?.path)
    .map((n) => ({ ...n, content: stripNoteHeading(n.content) }))
)
const noteDraft = ref('')
const editingNote = ref(false)
const noteSaving = ref(false)

function startEditNote() {
  noteDraft.value = currentNotes.value[0]?.content || ''
  editingNote.value = true
}

async function handleSaveInlineNote() {
  if (!activeFile.value) return
  const text = noteDraft.value.trim()
  if (!text) {
    toast.warning('先写一句复盘再保存')
    return
  }
  noteSaving.value = true
  try {
    const wrapped = `<!-- zhiyue:user-notes-start -->\n${text}\n<!-- zhiyue:user-notes-end -->`
    const res = await api.importObsidianNotes([{ path: activeFile.value.path, content: wrapped }])
    userNotes.value = res.notes || (await api.listUserNotes())
    editingNote.value = false
    noteDraft.value = ''
    toast.success('批注已回流落库，下次导出 Vault 会自动带上')
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '保存批注失败')
  } finally {
    noteSaving.value = false
  }
}

watch(
  () => activeFile.value?.path,
  () => {
    editingNote.value = false
    noteDraft.value = ''
  }
)

function jumpToWikilink(targetTitle: string) {
  const hit = vault.value?.files.find(
    (f) => f.title === targetTitle || displayTitle(f.title) === targetTitle || f.path.endsWith(`/${targetTitle}.md`)
  )
  if (hit) {
    selectedPath.value = hit.path
    studioTab.value = 'tree'
    toast.success(`已沿双链跳转至 ${displayTitle(hit.title)}`)
  } else if (targetTitle.includes('认知画像') || targetTitle.includes('攻坚处方')) {
    void router.push('/profile')
  } else {
    toast.info(`「${targetTitle}」将在导出 Obsidian Vault 后自动建立关联节点`)
  }
}

const graphDescriptions = computed<Record<string, string>>(() => {
  const out: Record<string, string> = {}
  for (const f of vault.value?.files || []) {
    const stripped = f.content
      .replace(/^---\r?\n[\s\S]*?\r?\n---\s*/, '')
      .replace(/\[\[([^\]|]+)(?:\|([^\]]+))?\]\]/g, (_, target, alias) => alias || target)
    out[f.path] = noteSnippet(stripped)
  }
  return out
})

function onSphereOpenNode(node: ObsidianGraphNode) {
  if (!node.path) return
  selectedPath.value = node.path
  studioTab.value = 'tree'
  toast.info(`已打开星图节点：${displayTitle(node.label)}`)
}

function renderGraph() {
  if (graphViewMode.value !== 'force' || !graphEl.value || !vaultGraph.value) return
  if (graphChart && graphChart.getDom() !== graphEl.value) {
    resizeObserver?.disconnect()
    resizeObserver = null
    graphChart.dispose()
    graphChart = null
  }
  if (!graphChart) {
    graphChart = initChart(graphEl.value, graphChart)
    graphChart.on('click', (params: { dataType?: string; data?: unknown }) => {
      const node = (params?.data ?? null) as { path?: string; name?: string } | null
      if (node?.path) {
        selectedPath.value = node.path
        studioTab.value = 'tree'
        toast.info(`已打开星图节点：${node.name || ''}`)
      }
    })
    resizeObserver?.disconnect()
    resizeObserver = new ResizeObserver(() => graphChart?.resize())
    resizeObserver.observe(graphEl.value)
  }
  const catOrder = GRAPH_CATEGORIES
  const catIndex = new Map(catOrder.map((c, i) => [c.key, i]))
  /* 节点很少时力导向会随机散落成几个几乎看不见的小点，改用固定环形坐标 + 常显标签 */
  const sparse = vaultGraph.value.nodes.length <= 4
  const degree = new Map<string, number>()
  for (const e of vaultGraph.value.edges) {
    degree.set(e.source, (degree.get(e.source) || 0) + 1)
    degree.set(e.target, (degree.get(e.target) || 0) + 1)
  }
  const nodes = vaultGraph.value.nodes.map((n) => {
    const normType = n.type === 'knowledge' ? 'kp' : n.type
    const idx = catIndex.get(normType) ?? 3
    const cfg = catOrder[idx]
    const deg = degree.get(n.id) || 0
    return {
      id: n.id,
      name: n.label,
      path: n.path,
      category: idx,
      value: deg,
      symbolSize: sparse ? 26 : Math.min(30, 9 + deg * 2.2),
      // 只在枢纽节点常显标签，其余靠悬停，避免标签糊成一团；节点稀少时必须常显，否则画布看着是空的
      label: { show: sparse || deg >= 3, color: '#D4E4F4' },
      itemStyle: { color: cfg.color, borderColor: '#141E2B', borderWidth: 1.5 }
    }
  })
  const links = vaultGraph.value.edges.map((e) => ({
    source: e.source,
    target: e.target,
    lineStyle: {
      color: e.relation === 'prerequisite' ? '#38BDF8' : '#4E6B8A',
      width: e.relation === 'prerequisite' ? 1.8 : 1,
      curveness: 0.12
    }
  }))

  /* layout: 'none' 时 ECharts 用节点自带 x/y，环形摊开后两个点不再叠在角落 */
  const placed = sparse
    ? nodes.map((n, i) => {
        const angle = (2 * Math.PI * i) / Math.max(1, nodes.length) - Math.PI / 2
        const r = nodes.length > 1 ? 130 : 0
        return { ...n, x: Math.cos(angle) * r, y: Math.sin(angle) * r }
      })
    : nodes

  graphChart.setOption(
    {
      animationDuration: 420,
      tooltip: {
        backgroundColor: 'rgba(18, 29, 43, 0.96)',
        borderColor: '#314863',
        borderWidth: 1,
        textStyle: { color: '#EAF3FC', fontSize: 12 },
        formatter: (p: { dataType: string; name?: string; data?: { path?: string } }) =>
          p.dataType === 'node'
            ? `<strong>${escapeHtml(p.name || '')}</strong><br/>${escapeHtml(p.data?.path || '')}（点击打开）`
            : ''
      },
      // 图例移到页头（见 graph-hint），画布内不再占位，避免节点压住图例
      series: [
        {
          type: 'graph',
          layout: sparse ? 'none' : 'force',
          roam: true,
          draggable: true,
          zoom: sparse ? 1.6 : 1.02,
          center: ['50%', '50%'],
          categories: catOrder.map((c) => ({ name: c.name, itemStyle: { color: c.color } })),
          label: { position: 'bottom', fontSize: 11, color: '#C8DAEC', distance: 4 },
          labelLayout: { hideOverlap: true },
          emphasis: {
            focus: 'adjacency',
            label: { show: true, fontWeight: 600 },
            lineStyle: { width: 2.4, opacity: 1 }
          },
          blur: { itemStyle: { opacity: 0.2 }, label: { opacity: 0.25 } },
          edgeSymbol: ['none', 'arrow'],
          edgeSymbolSize: [0, 4],
          force: { repulsion: 620, edgeLength: [70, 160], gravity: 0.05 },
          data: placed,
          links
        }
      ]
    },
    true
  )
}

function switchTab(tab: 'tree' | 'graph' | 'sync') {
  studioTab.value = tab
  if (tab === 'graph') void ensureGraph()
}

/** 星图数据偶发拉取失败时不能静默留空，切到该 tab 自动补拉一次 */
const graphRequest = createScopedRequest(() => subjectStore.activeSubject)

function loadGraph() {
  return graphRequest.run(async (subject, isCurrent) => {
    graphLoading.value = true
    try {
      const next = await api.getObsidianGraph(subject)
      if (!isCurrent()) return
      vaultGraph.value = next
      graphError.value = ''
    } catch (err) {
      if (!isCurrent()) return
      vaultGraph.value = null
      graphError.value = err instanceof Error ? err.message : '知识星图加载失败'
    } finally {
      if (isCurrent()) graphLoading.value = false
    }
  })
}

async function ensureGraph() {
  if (!vaultGraph.value && !graphLoading.value) await loadGraph()
  await nextTick()
  if (graphViewMode.value === 'force') renderGraph()
}

async function retryGraph() {
  await loadGraph()
  await nextTick()
  if (graphViewMode.value === 'force') renderGraph()
}

function onGraphFlipped() {
  if (graphViewMode.value === 'force' && studioTab.value === 'graph') {
    void nextTick(() => {
      renderGraph()
      graphChart?.resize()
    })
  }
}

watch(graphViewMode, async (mode) => {
  if (mode === 'force' && studioTab.value === 'graph') {
    await nextTick()
    renderGraph()
  }
})

const vaultRequest = createScopedRequest(() => subjectStore.activeSubject)

function loadAll() {
  return vaultRequest.run(async (sub, isCurrent) => {
    loading.value = true
    try {
    const [v, notes] = await Promise.all([
      api.getObsidianPreview(sub),
      api.listUserNotes().catch(() => [])
    ])
    if (!isCurrent()) return
    vault.value = v
    userNotes.value = notes
    vaultError.value = ''
    if (v.files.length && !selectedPath.value) selectedPath.value = v.files[0].path
    if (v.files.length) noteDraftKey.value = v.files[0].path
    applyRouteFile()
    await loadGraph()
    await nextTick()
    if (isCurrent() && studioTab.value === 'graph' && graphViewMode.value === 'force') renderGraph()
  } catch (err) {
    if (!isCurrent()) return
    /* 拿不到 vault 时整页只剩知识包，看起来就像「知识库不显示」，这里留一个可重试的失败态 */
    vaultError.value = err instanceof Error ? err.message : '加载双链知识库失败'
    toast.error(vaultError.value)
  } finally {
    if (isCurrent()) loading.value = false
  }
  })
}

/** 手写笔记抽屉关闭后重新拉一次，保证刚存入的笔记立刻出现在列表里 */
async function refreshNotes() {
  try {
    userNotes.value = await api.listUserNotes()
  } catch {
    /* 拉取失败保留旧列表，不打断阅读 */
  }
}

const deletingNoteId = ref<number | null>(null)

async function handleDeleteNote(note: UserStudyNoteItem) {
  if (deletingNoteId.value === note.id) return
  try {
    await ElMessageBox.confirm(`确认删除笔记「${note.title}」吗？删除后不可恢复。`, '删除笔记', {
      type: 'warning',
      confirmButtonText: '确认删除',
      cancelButtonText: '取消'
    })
  } catch {
    return
  }
  deletingNoteId.value = note.id
  try {
    await api.deleteNote(note.id)
    userNotes.value = userNotes.value.filter((item) => item.id !== note.id)
    if (notePreview.value?.id === note.id) {
      notePreview.value = null
    }
    toast.success(`已删除笔记「${note.title}」`)
    void loadAll()
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '删除笔记失败')
  } finally {
    deletingNoteId.value = null
  }
}

function onNoteImportToggle(open: boolean) {
  noteOpen.value = open
  if (!open) void loadAll()
}

/** 列表只给一眼可辨的摘要，完整内容在预览里看 */
function noteSnippet(markdown: string): string {
  return markdown
    .replace(/^#{1,6}\s+/gm, '')
    .replace(/[`*_>$]/g, '')
    .replace(/\s+/g, ' ')
    .trim()
    .slice(0, 68)
}

function noteTime(raw: string): string {
  return raw ? raw.replace('T', ' ').slice(0, 16) : ''
}

async function handleDownloadVault() {
  downloading.value = true
  try {
    const blob = await api.downloadObsidianVault(subjectStore.activeSubject)
    const name = `${vault.value?.vaultName || 'ZhiYue-Obsidian-Vault'}.zip`
    triggerBlobDownload(name, blob)
    toast.success(`已导出双链知识库包（${vault.value?.totalFiles ?? 0} 篇 · ${vault.value?.totalWikilinks ?? 0} 条双链）`)
  } catch (err) {
    toast.error(err instanceof Error ? err.message : 'Vault 打包下载失败')
  } finally {
    downloading.value = false
  }
}

async function handleLocalSync() {
  const dir = vaultDirName.value.trim()
  if (!dir) {
    toast.warning('请输入本地 Vault 目录名')
    return
  }
  syncingLocal.value = true
  try {
    const res = await api.syncObsidianLocal(dir, subjectStore.activeSubject)
    syncResult.value = res
    toast.success(`增量同步完成：新建 ${res.created} · 更新 ${res.updated} · 保留批注 ${res.preservedUserNotes}`)
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '本地增量同步失败')
  } finally {
    syncingLocal.value = false
  }
}

async function handleSaveBackNote() {
  if (!noteDraftKey.value || !noteDraftText.value.trim()) {
    toast.warning('请选择关联笔记并填写你的复盘批注')
    return
  }
  importingNotes.value = true
  try {
    const wrapped = `<!-- zhiyue:user-notes-start -->\n## 我的复盘批注\n${noteDraftText.value.trim()}\n<!-- zhiyue:user-notes-end -->`
    const res = await api.importObsidianNotes([{ path: noteDraftKey.value, content: wrapped }])
    userNotes.value = res.notes || (await api.listUserNotes())
    noteDraftText.value = ''
    toast.success(`已回流 ${res.imported} 条批注，下次导出自动保留`)
    vault.value = await api.getObsidianPreview(subjectStore.activeSubject)
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '反向回流批注失败')
  } finally {
    importingNotes.value = false
  }
}

async function handleUploadMdFile(ev: Event) {
  const input = ev.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  try {
    const text = await file.text()
    const res = await api.importObsidianNotes([{ path: `02-错题原子卡/${file.name}`, content: text }])
    userNotes.value = res.notes || (await api.listUserNotes())
    if (res.imported > 0) {
      toast.success(`已从 ${file.name} 提取并回流 ${res.imported} 条批注`)
    } else {
      toast.warning(`未在 ${file.name} 中检测到 <!-- zhiyue:user-notes-start --> 批注保留区，已跳过 0 条`)
    }
    vault.value = await api.getObsidianPreview(subjectStore.activeSubject)
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '读取 Markdown 文件失败')
  } finally {
    input.value = ''
  }
}

async function copyDataviewSnippet(customText?: string) {
  const snippet =
    customText ||
    [
      '```dataview',
      'TABLE subject AS "学科", error_type AS "错因", mark AS "批改"',
      'FROM #zhiyue/mistake',
      'SORT file.mtime DESC',
      '```'
    ].join('\n')
  try {
    await navigator.clipboard.writeText(snippet)
    toast.success('Obsidian Dataview 动态错题查询块已复制')
  } catch {
    toast.info('请在 00-MOC/知阅学习地图.md 预览区直接复制')
  }
}

watch(
  () => subjectStore.activeSubject,
  () => {
    if (route.name !== 'knowledge') return
    selectedPath.value = ''
    vault.value = null
    vaultGraph.value = null
    mobileActiveFile.value = null
    mobileSheetOpen.value = false
    loadAll()
  }
)

watch(
  () => [route.query.file, route.query.kp],
  () => {
    if (route.name === 'knowledge') applyRouteFile()
  }
)

let knowledgeActivatedOnce = false
let lastLoadedSubject = subjectStore.activeSubject

onMounted(async () => {
  viewActive.value = true
  const qSub = typeof route.query.subject === 'string' ? route.query.subject.trim() : ''
  if (qSub && qSub !== subjectStore.activeSubject) {
    subjectStore.setActiveSubject(qSub)
  }
  if (route.query.import === '1') noteOpen.value = true
  lastLoadedSubject = subjectStore.activeSubject
  await loadAll()
  applyRouteFile()
})

onActivated(() => {
  viewActive.value = true
  const qSub = typeof route.query.subject === 'string' ? route.query.subject.trim() : ''
  if (qSub && qSub !== subjectStore.activeSubject) {
    subjectStore.setActiveSubject(qSub)
  }
  if (route.query.import === '1') noteOpen.value = true
  if (!knowledgeActivatedOnce) {
    knowledgeActivatedOnce = true
    return
  }
  if (lastLoadedSubject !== subjectStore.activeSubject) {
    selectedPath.value = ''
    vault.value = null
    vaultGraph.value = null
    mobileActiveFile.value = null
    mobileSheetOpen.value = false
    lastLoadedSubject = subjectStore.activeSubject
  }
  void loadAll().then(() => applyRouteFile())
})

onDeactivated(() => {
  viewActive.value = false
})

onBeforeUnmount(() => {
  vaultRequest.invalidate()
  graphRequest.invalidate()
  releaseViewport()
  viewActive.value = false
  resizeObserver?.disconnect()
  resizeObserver = null
  graphChart?.dispose()
  graphChart = null
})
</script>

<template>
  <div class="page-container" v-loading="loading">
    <template v-if="!isMobile">
    <header class="page-header">
      <div>
        <div class="page-header__eyebrow">知识库 · {{ subjectStore.activeLabel }}</div>
        <h1 class="page-header__title">双链知识库与学科知识包</h1>
        <p class="page-header__subtitle">
          错题原子卡、考点星图与先修关系统一沉淀为 Obsidian 双链笔记，可整包导出、本地增量同步，并把个人批注反向回流落库。
        </p>
      </div>
      <div class="header-actions">
        <el-button @click="noteOpen = true">
          <NotebookPen :size="13" style="margin-right: 5px" />导入手写笔记
        </el-button>
        <el-button @click="notesOpen = true">
          <FileText :size="13" style="margin-right: 5px" />我的笔记 ({{ userNotes.length }})
        </el-button>
        <el-button @click="copyDataviewSnippet">
          <Copy :size="13" style="margin-right: 5px" />Dataview 查询
        </el-button>
        <el-button type="primary" :loading="downloading" @click="handleDownloadVault">
          <Download :size="13" style="margin-right: 5px" />导出 Vault (.zip)
        </el-button>
      </div>
    </header>

    <section v-if="vault" class="vault-strip num-tabular">
      <div class="vault-cell">
        <div class="vault-label">笔记文件</div>
        <div class="vault-val">{{ vault.totalFiles }}<span class="vault-unit">篇</span></div>
        <div class="vault-foot">{{ groupedFiles.length }} 个目录分组</div>
      </div>
      <div class="vault-cell">
        <div class="vault-label">双向链接</div>
        <div class="vault-val">{{ vault.totalWikilinks }}<span class="vault-unit">条</span></div>
        <div class="vault-foot">平均每篇 {{ linkDensity }} 条出链</div>
      </div>
      <div class="vault-cell">
        <div class="vault-label">批注回流</div>
        <div class="vault-val">{{ userNotes.length }}<span class="vault-unit">条</span></div>
        <div class="vault-foot">个人复盘批注已入库</div>
      </div>
      <div class="vault-cell">
        <div class="vault-label">知识包</div>
        <div class="vault-val">{{ subjectStore.packs.length }}<span class="vault-unit">个</span></div>
        <div class="vault-foot">当前视角 {{ subjectStore.activeLabel }}</div>
      </div>
    </section>

    <!-- D1: Glass Folder Cards 目录扇形入口 -->
    <section v-if="folderCards.length" class="folder-deck">
      <GlassFolderCard
        v-for="fc in folderCards"
        :key="fc.folder"
        :item="fc"
        :active="activeFile?.folder === fc.folder"
        @select="selectFolderCard"
      />
    </section>

    <div
      v-if="subjectStore.activeSubject !== 'all' && !loading && vault && examArchiveCount === 0"
      class="subject-empty-banner"
      role="status"
    >
      <div class="subject-empty-banner__copy">
        <strong>当前为「{{ subjectStore.activeLabel }}」学科视角：</strong>
        已自动载入 {{ kpCardCount }} 个本学科核心知识点与权威卡片，暂无个人试卷归档。
      </div>
      <div class="subject-empty-banner__ops">
        <el-button size="small" type="primary" @click="router.push('/upload')">上传本学科试卷</el-button>
        <el-button size="small" @click="selectSubjectPack('all')">切回全学段聚合</el-button>
      </div>
    </div>

    <section class="studio">
      <div class="studio-head">
        <GlassTabs
          :model-value="studioTab"
          :options="studioTabOptions"
          size="sm"
          @update:model-value="(v) => switchTab(v as 'tree' | 'graph' | 'sync')"
        />
        <div v-if="studioTab === 'tree'" class="file-search">
          <Search :size="13" />
          <input v-model="fileQuery" type="text" placeholder="搜索笔记标题、路径或标签" />
          <span class="file-search__count num-tabular">{{ filteredCount }}</span>
        </div>
        <div v-else-if="studioTab === 'graph'" class="graph-hint">
          <div class="graph-mode-seg" role="group" aria-label="知识星图视图模式">
            <button
              type="button"
              :class="{ active: graphViewMode === 'sphere' }"
              @click="graphViewMode = 'sphere'"
            >
              <Globe :size="12" />3D 无限球面
            </button>
            <button
              type="button"
              :class="{ active: graphViewMode === 'force' }"
              @click="graphViewMode = 'force'"
            >
              <Share2 :size="12" />力导向星图
            </button>
          </div>
          <span class="num-tabular">{{ graphLoading ? '星图加载中…' : graphError ? '星图加载失败' : `${vaultGraph?.stats.nodeCount ?? 0} 节点 · ${vaultGraph?.stats.edgeCount ?? 0} 条边` }}</span>
          <span class="hint-sep">·</span>
          <span v-for="c in GRAPH_CATEGORIES" :key="c.key" class="cat-chip">
            <i class="cat-dot" :style="{ background: c.color }" />{{ c.name }}
          </span>
          <span v-if="!graphError && (vaultGraph?.stats.nodeCount ?? 0) <= 4" class="cat-chip cat-chip--hint">
            <i class="cat-dot" style="background: var(--amber)" />解析试卷后自动长出考点与错题节点
          </span>
        </div>
      </div>

      <!-- 笔记与双链预览 -->
      <div v-if="studioTab === 'tree'" class="studio-split">
        <aside class="vault-tree">
          <div class="tree-filter-bar" role="group" aria-label="知识库筛选">
            <button
              v-for="opt in [
                { key: 'all', label: '全部' },
                { key: 'weak', label: '待加强' },
                { key: 'noted', label: '手写/批注' }
              ]"
              :key="opt.key"
              type="button"
              class="tree-filter-pill"
              :class="{ active: treeFilter === opt.key }"
              @click="treeFilter = opt.key as 'all' | 'weak' | 'noted'"
            >
              {{ opt.label }}
            </button>
          </div>
          <div v-for="[folder, list] in groupedFiles" :key="folder" class="tree-group">
            <button type="button" class="tree-folder" @click="toggleFolder(folder)">
              <ChevronRight :size="12" class="tree-caret" :class="{ open: isFolderOpen(folder) }" />
              <span class="tree-folder__name">{{ formatVaultFolder(folder) }}</span>
              <span class="tree-folder__count num-tabular">{{ list.length }}</span>
            </button>
            <div v-show="isFolderOpen(folder)" class="tree-files">
              <button
                v-for="f in list"
                :key="f.path"
                type="button"
                class="tree-file"
                :class="{ active: activeFile?.path === f.path }"
                :title="f.title"
                @click="selectedPath = f.path"
              >
                <span v-if="fileMasteryTone(f)" class="tree-dot" :class="`tree-dot--${fileMasteryTone(f)}`" />
                <FileText v-else :size="12" />
                <span class="tree-file__name">{{ displayTitle(f.title) }}</span>
              </button>
            </div>
          </div>
          <div v-if="!filteredCount" class="tree-empty">{{ vaultError ? '知识库加载失败' : '没有匹配的笔记' }}</div>
        </aside>

        <div v-if="activeFile" class="vault-preview">
          <div class="preview-bar">
            <div class="preview-crumb">
              <span class="crumb-folder">{{ formatVaultFolder(activeFile.folder) }}</span>
              <span class="crumb-sep">/</span>
              <span class="crumb-title">{{ displayTitle(activeFile.title) }}</span>
            </div>
            <div class="preview-meta num-tabular">
              <span v-for="m in frontmatter.meta" :key="m.key" class="meta-item" :class="`meta-item--${metaTone(m)}`">
                <span class="meta-label">{{ m.label }}</span>{{ shortMeta(m) }}
              </span>
            </div>
          </div>

          <div v-if="activeStackedTags.length" class="preview-tags preview-tags--stacked">
            <StackedMetadataTags :tags="activeStackedTags" />
          </div>

          <div class="note-actions">
            <button
              v-if="isMistakeCard"
              type="button"
              class="note-action note-action--primary"
              :disabled="reviewBusy"
              @click="handleEnqueueReview"
            >
              <Clock3 :size="13" />{{ reviewBusy ? '加入中…' : '加入今日复习' }}
            </button>
            <button v-if="kpCode" type="button" class="note-action" @click="handleOpenKpGraph">
              <GitBranch :size="13" />先修根因链
            </button>
            <button v-if="rawMeta('task_no')" type="button" class="note-action" @click="handleLocateTask">
              <Crosshair :size="13" />去归因台定位原题
            </button>
            <button v-if="isMistakeCard" type="button" class="note-action" @click="quizOpen = true">
              <PlayCircle :size="13" />同考点变式特训
            </button>
            <button type="button" class="note-action" @click="handleAskAiFromCard">
              <MessageSquare :size="13" />问 AI 导师
            </button>
          </div>

          <div class="preview-split">
            <NotesHighlighter :key="activeFile.path">
            <article ref="previewBodyRef" class="preview-body">
              <template v-for="(b, bi) in displayBlocks" :key="bi">
                <h1 v-if="b.type === 'heading' && b.level === 1" :id="b.anchor" class="md-h1">
                  <MarkdownInline :segs="b.inlines" @wikilink="jumpToWikilink" />
                </h1>
                <h2 v-else-if="b.type === 'heading' && b.level === 2" :id="b.anchor" class="md-h2">
                  <MarkdownInline :segs="b.inlines" @wikilink="jumpToWikilink" />
                </h2>
                <h3 v-else-if="b.type === 'heading'" :id="b.anchor" class="md-h3">
                  <MarkdownInline :segs="b.inlines" @wikilink="jumpToWikilink" />
                </h3>

                <p v-else-if="b.type === 'para'" class="md-p">
                  <MarkdownInline :segs="b.inlines" @wikilink="jumpToWikilink" />
                </p>

                <ul v-else-if="b.type === 'list'" class="md-list">
                  <li v-for="(item, idx) in b.items" :key="idx">
                    <MarkdownInline :segs="item" @wikilink="jumpToWikilink" />
                  </li>
                </ul>

                <div v-else-if="b.type === 'callout'" class="md-callout" :class="`md-callout--${b.kind}`">
                  <div class="md-callout__title">
                    <MarkdownInline :segs="b.title" @wikilink="jumpToWikilink" />
                    <span v-if="b.collapsed" class="md-callout__hint">原文折叠块</span>
                  </div>
                  <p v-for="(l, li) in b.lines" :key="li" class="md-callout__line">
                    <MarkdownInline :segs="l" @wikilink="jumpToWikilink" />
                  </p>
                </div>

                <blockquote v-else-if="b.type === 'quote'" class="md-quote">
                  <MarkdownInline :segs="b.inlines" @wikilink="jumpToWikilink" />
                </blockquote>

                <div v-else-if="b.type === 'code' && b.lang?.toLowerCase() === 'dataview'" class="md-dataview-card">
                  <div class="md-dataview-card__head">
                    <strong>Obsidian 动态汇总视图（Dataview）</strong>
                    <button type="button" class="md-dataview-card__btn" @click="copyDataviewSnippet(b.text)">
                      复制查询语句
                    </button>
                  </div>
                  <p class="md-dataview-card__desc">
                    导出本知识库至 Obsidian 并启用 Dataview 插件后，此处将自动按学科、错因与批改状态生成实时错题透视表。
                  </p>
                </div>

                <pre v-else-if="b.type === 'code'" class="md-pre"><code>{{ b.text }}</code></pre>

                <div v-else-if="b.type === 'math'" class="md-math-block" v-html="renderLatex(b.text, true)" />

                <hr v-else-if="b.type === 'hr'" class="md-hr" />
              </template>
            </article>
            </NotesHighlighter>

            <aside v-if="displayOutline.length" class="preview-toc">
              <SailingToc
                :items="displayOutline.map((o) => ({ id: o.anchor, text: o.text, level: o.level }))"
                :active-id="activeAnchor || displayOutline[0]?.anchor || ''"
                @select="onTocSelect"
              />
            </aside>
          </div>

          <div class="note-journal">
            <div class="note-journal__head">
              <span class="note-journal__title">我的复盘批注</span>
              <span class="note-journal__count num-tabular">{{ currentNotes.length }} 条</span>
            </div>

            <div v-if="currentNotes.length" class="note-journal__list">
              <p v-for="n in currentNotes" :key="n.id" class="note-journal__item">{{ n.content }}</p>
            </div>
            <p v-else class="note-journal__empty">写下这道题的避坑口诀，导出 Obsidian 时会自动带进保留区。</p>

            <div v-if="editingNote" class="note-journal__editor">
              <textarea
                v-model="noteDraft"
                rows="3"
                placeholder="例如：看到「匀强磁场」先写洛伦兹力方向，再判圆心，别急着代公式…"
              ></textarea>
              <div class="note-journal__actions">
                <el-button size="small" @click="editingNote = false">取消</el-button>
                <el-button size="small" type="primary" :loading="noteSaving" @click="handleSaveInlineNote">
                  保存批注并回流
                </el-button>
              </div>
            </div>
            <el-button v-else size="small" @click="startEditNote">
              {{ currentNotes.length ? '追加 / 修改批注' : '写一条复盘批注' }}
            </el-button>
          </div>
        </div>

        <!-- 空态：没有解析成功的试卷时，右栏原本整块不渲染，看起来像页面坏了 -->
        <div v-else-if="vault" class="vault-empty">
          <div class="ve-icon"><FolderTree :size="26" /></div>
          <p class="ve-title">当前学科还没有可展示的双链笔记</p>
          <p class="ve-desc">
            双链笔记由解析成功的试卷自动生成（错题原子卡 / 考点星图 / 先修图）。传一份试卷并跑完解析，这里会自动出现知识总览图与各科分册。
          </p>
          <div class="ve-notes">
            <span class="ve-notes__label">已存入手写笔记 <b class="num-tabular">{{ userNotes.length }}</b> 篇</span>
            <el-button size="small" @click="notesOpen = true">打开我的笔记</el-button>
          </div>
          <div class="ve-actions">
            <el-button type="primary" size="small" @click="router.push('/upload')">
              <Upload :size="12" style="margin-right: 4px" />去上传试卷解析
            </el-button>
            <el-button size="small" @click="noteOpen = true">
              <NotebookPen :size="12" style="margin-right: 4px" />导入手写笔记
            </el-button>
          </div>
        </div>

        <!-- 失败态：接口异常时右栏原本也是空白，给个明确的报错与重试入口 -->
        <div v-else class="vault-empty">
          <div class="ve-icon"><FolderSync :size="26" /></div>
          <p class="ve-title">双链知识库没能加载出来</p>
          <p class="ve-desc">{{ vaultError || '接口暂时不可用，请确认后端服务已启动后重试。' }}</p>
          <div class="ve-actions">
            <el-button type="primary" size="small" :loading="loading" @click="loadAll()">重新加载</el-button>
            <el-button size="small" @click="notesOpen = true">打开我的笔记</el-button>
          </div>
        </div>
      </div>

      <!-- 知识星图：3D InfiniteSphere 默认 + ECharts 力导向双模切换 -->
      <div v-else-if="studioTab === 'graph'" class="graph-pane" v-loading="graphLoading">
        <OpticalClickSpark v-if="vaultGraph">
          <Transition name="graph-flip" mode="out-in" @after-enter="onGraphFlipped">
            <div v-if="graphViewMode === 'sphere'" key="sphere" class="sphere-stage optical-frame">
              <InfiniteKnowledgeSphere
                :nodes="vaultGraph.nodes"
                :edges="vaultGraph.edges"
                :descriptions="graphDescriptions"
                :active="viewActive && studioTab === 'graph' && graphViewMode === 'sphere'"
                @open="onSphereOpenNode"
              />
            </div>
            <div v-else key="force" ref="graphEl" class="graph-canvas"></div>
          </Transition>
        </OpticalClickSpark>
        <div v-else class="vault-empty">
          <div class="ve-icon"><Network :size="26" /></div>
          <p class="ve-title">知识星图没能加载出来</p>
          <p class="ve-desc">{{ graphError || '图谱接口暂时没有返回数据，点下面重试。' }}</p>
          <div class="ve-actions">
            <el-button type="primary" size="small" :loading="graphLoading" @click="retryGraph">重新加载星图</el-button>
          </div>
        </div>
      </div>

      <!-- 同步与回流 -->
      <div v-else class="sync-grid">
        <div class="sync-col">
          <h3 class="sync-title">本地 Vault 增量同步</h3>
          <p class="sync-desc">
            写入服务端隔离目录，已存在笔记自动提取并 100% 保留
            <code>&lt;!-- zhiyue:user-notes-start --&gt;</code> 区间内的个人手写思考。
          </p>
          <div class="sync-input-row">
            <input v-model="vaultDirName" type="text" class="sync-input" placeholder="Vault 目录名（如 ZhiYue-Vault）" />
            <el-button type="primary" :loading="syncingLocal" @click="handleLocalSync">
              <FolderSync :size="13" style="margin-right: 4px" />增量同步
            </el-button>
          </div>
          <div v-if="syncResult" class="sync-result num-tabular">
            <div class="sync-path">{{ syncResult.vaultPath }}</div>
            <div class="sync-badges">
              <span class="s-badge">新建 {{ syncResult.created }}</span>
              <span class="s-badge">更新 {{ syncResult.updated }}</span>
              <span class="s-badge s-badge--jade">保留批注 {{ syncResult.preservedUserNotes }}</span>
              <span class="s-badge">共 {{ syncResult.totalFiles }} 篇</span>
            </div>
          </div>

          <h3 class="sync-title sync-title--gap">反向回流个人批注</h3>
          <p class="sync-desc">上传你在 Obsidian 编辑过的 .md，或直接补写复盘感悟，系统自动提取批注落库。</p>
          <div class="backflow-form">
            <div class="backflow-row">
              <select v-model="noteDraftKey" class="sync-select">
                <option v-for="f in vault?.files || []" :key="f.path" :value="f.path">{{ f.path }}</option>
              </select>
              <label class="upload-md-btn">
                <Upload :size="12" />导入 .md
                <input type="file" accept=".md,.markdown,text/markdown" style="display: none" @change="handleUploadMdFile" />
              </label>
            </div>
            <textarea
              v-model="noteDraftText"
              rows="3"
              class="sync-textarea"
              placeholder="写下避坑口诀或复盘总结（写入 zhiyue:user-notes-start 保留区并反向同步至数据库）..."
            ></textarea>
            <el-button type="primary" :loading="importingNotes" @click="handleSaveBackNote">保存批注并同步</el-button>
          </div>
        </div>

        <div class="sync-col">
          <h3 class="sync-title">已回流归档的复盘笔记（{{ userNotes.length }}）</h3>
          <p class="sync-desc">所有笔记受租户隔离保护，导出 ZIP 或增量同步时自动合入对应卡片。</p>
          <div v-if="userNotes.length" class="notes-feed">
            <div v-for="n in userNotes" :key="n.id" class="note-item">
              <div class="note-item__head">
                <strong>{{ n.title }}</strong>
                <span class="note-src">{{ n.source }}</span>
              </div>
              <div class="note-item__path">{{ n.noteKey }}</div>
              <pre class="note-item__body">{{ n.content }}</pre>
            </div>
          </div>
          <div v-else class="empty-note">暂未导入批注。写一句复盘总结或上传一个编辑过的 .md 即可体验双向回流。</div>
        </div>
      </div>
    </section>

    <section class="packs">
      <CollectionLayoutMorph
        title="学科分片知识包（支持列表 / 卡片 / 卡组变形切换）"
        :items="morphPackItems"
        @select="selectSubjectPack"
      />
    </section>
    </template>

    <!-- ======================== 移动端原子卡片流视图（≤560px，零 WebGL） ======================== -->
    <div v-if="isMobile" class="m-know">
      <div
        v-if="subjectStore.activeSubject !== 'all' && !loading && vault && examArchiveCount === 0"
        class="subject-empty-banner subject-empty-banner--mobile"
        role="status"
      >
        <div class="subject-empty-banner__copy">
          当前「{{ subjectStore.activeLabel }}」已载入 {{ kpCardCount }} 张学科知识卡，暂无个人试卷归档。
        </div>
        <div class="subject-empty-banner__ops">
          <button type="button" class="m-sheet-action" @click="router.push('/upload')">上传本学科试卷</button>
          <button type="button" class="m-sheet-action" @click="selectSubjectPack('all')">切回全学段</button>
        </div>
      </div>

      <div class="m-know-actions">
        <button type="button" class="m-kbtn m-kbtn--primary" @click="noteOpen = true">
          <NotebookPen :size="16" />拍手写笔记入库
        </button>
        <button type="button" class="m-kbtn" @click="notesOpen = true">
          <FileText :size="16" />我的笔记 ({{ userNotes.length }})
        </button>
      </div>

      <div class="m-know-tabs" role="tablist" aria-label="知识库移动端视图">
        <button
          type="button"
          class="m-know-tab"
          :class="{ active: mobileTab === 'cards' }"
          @click="switchMobileTab('cards')"
        >
          原子知识卡 ({{ vault?.totalFiles ?? 0 }})
        </button>
        <button
          type="button"
          class="m-know-tab"
          :class="{ active: mobileTab === 'graph' }"
          @click="switchMobileTab('graph')"
        >
          <Sparkles :size="14" />知识星图 ({{ vaultGraph?.stats?.nodeCount ?? 0 }})
        </button>
      </div>

      <div class="m-search-box">
        <Search :size="15" />
        <input v-model="fileQuery" type="text" placeholder="搜索错题卡、知识点或标签…" />
      </div>

      <template v-if="mobileTab === 'cards'">
      <div class="m-folder-strip">
        <button type="button" class="m-folder-pill" :class="{ active: mobileFolder === 'all' }" @click="mobileFolder = 'all'">
          全部 ({{ vault?.totalFiles ?? 0 }})
        </button>
        <button
          v-for="[folder, list] in groupedFiles"
          :key="folder"
          type="button"
          class="m-folder-pill"
          :class="{ active: mobileFolder === folder }"
          @click="mobileFolder = folder"
        >
          {{ formatVaultFolder(folder) }} ({{ list.length }})
        </button>
      </div>

      <div v-if="mobileFlatFiles.length" class="m-card-stream">
        <button
          v-for="f in mobileFlatFiles"
          :key="f.path"
          type="button"
          class="m-note-card"
          @click="openMobileFileSheet(f)"
        >
          <div class="m-note-card__top">
            <span class="m-note-folder">{{ formatVaultFolder(f.folder) }}</span>
            <ChevronRight :size="15" class="m-note-arrow" />
          </div>
          <strong class="m-note-title">{{ displayTitle(f.title) }}</strong>
          <div v-if="f.tags?.length" class="m-note-tags">
            <span v-for="t in f.tags.slice(0, 3)" :key="t" class="m-note-tag">#{{ shortTag(t) }}</span>
          </div>
        </button>
      </div>
      <div v-else-if="!loading" class="m-know-empty">
        {{ vaultError ? '知识库加载失败，请稍后重试' : '没有匹配的知识点卡片，点上方直接拍手写笔记入库' }}
      </div>
      </template>

      <template v-else>
        <div v-if="graphLoading" class="m-know-empty">正在加载知识星图节点…</div>
        <div v-else-if="graphError" class="m-know-empty">
          <p style="margin: 0 0 8px">{{ graphError }}</p>
          <button type="button" class="m-sheet-action" @click="loadGraph()">重试加载</button>
        </div>
        <div v-else-if="vaultGraph?.nodes?.length" class="m-graph-wrap">
          <div class="m-graph-summary num-tabular">
            <span>3D 知识星图 · {{ vaultGraph.stats?.nodeCount ?? vaultGraph.nodes.length }} 节点</span>
            <span>{{ vaultGraph.stats?.edgeCount ?? vaultGraph.edges.length }} 条双链</span>
          </div>
          <div class="m-sphere-box">
            <InfiniteKnowledgeSphere
              :nodes="mobileGraphNodes.length ? mobileGraphNodes : vaultGraph.nodes"
              :edges="vaultGraph.edges"
              :descriptions="graphDescriptions"
              :count="26"
              :tile-size="0.7"
              :zoom="1.48"
              :autoplay="1.8"
              :active="viewActive && isMobile && mobileTab === 'graph'"
              @open="openMobileGraphNode"
            />
          </div>
          <div class="m-graph-hint">单指滑动旋转星球 · 点击节点卡打开双链详情</div>
          <div v-if="mobileGraphNodes.length" class="m-card-stream">
            <button
              v-for="node in mobileGraphNodes.slice(0, 20)"
              :key="node.id"
              type="button"
              class="m-note-card"
              @click="openMobileGraphNode(node)"
            >
              <div class="m-note-card__top">
                <span class="m-note-folder">{{ formatVaultFolder(node.folder || node.type) }}</span>
                <span class="m-graph-deg num-tabular">
                  {{ mobileGraphDegree.get(node.id) || 0 }} 关联
                  <template v-if="node.mastery != null"> · {{ Math.round(node.mastery * 100) }}%</template>
                </span>
              </div>
              <strong class="m-note-title">{{ displayTitle(node.label) }}</strong>
            </button>
          </div>
        </div>
        <div v-else class="m-know-empty">暂无匹配的知识星图节点</div>
      </template>
    </div>

    <MobileBottomSheet
      v-if="isMobile"
      :open="mobileSheetOpen"
      :title="mobileActiveFile ? displayTitle(mobileActiveFile.title) : '知识卡片详情'"
      @update:open="mobileSheetOpen = $event"
    >
      <template v-if="mobileActiveFile">
        <div class="m-sheet-meta">
          <span class="m-note-folder">{{ formatVaultFolder(mobileActiveFile.folder) }}</span>
          <button v-if="isMistakeCard" type="button" class="m-sheet-action" :disabled="reviewBusy" @click="handleEnqueueReview">
            <Clock3 :size="13" />加入复习
          </button>
          <button v-if="kpCode" type="button" class="m-sheet-action" @click="mobileSheetOpen = false; handleOpenKpGraph()">
            <GitBranch :size="13" />先修图谱
          </button>
          <button type="button" class="m-sheet-action" @click="mobileSheetOpen = false; handleAskAiFromCard()">
            <MessageSquare :size="13" />问 AI 导师
          </button>
        </div>
        <div class="m-sheet-body">
          <NoteMarkdownPreview :markdown="mobileActiveFile.content" />
        </div>
      </template>
    </MobileBottomSheet>

    <el-dialog v-model="kpGraphOpen" append-to-body :title="kpGraphTitle" width="880px">
      <div v-loading="kpGraphLoading">
        <PrerequisiteGraph v-if="kpGraph" :nodes="kpGraph.nodes" :edges="kpGraph.edges" />
        <p class="graph-tip">
          沿先修图向上溯源（≤3 层）：先补标红的根因节点，再回攻当前考点，提分效率最高。
        </p>
      </div>
      <template #footer>
        <el-button @click="kpGraphOpen = false">关闭</el-button>
        <el-button type="primary" @click="handleLocateTask">去归因台看原题</el-button>
      </template>
    </el-dialog>

    <AdaptiveQuizDrawer v-model="quizOpen" :subject="rawMeta('subject') || subjectStore.activeSubject" />
    <NoteImportDrawer :model-value="noteOpen" @update:model-value="onNoteImportToggle" />

    <!-- 我的笔记：手写识别结果与复盘批注的统一入口，不依赖是否有解析成功的试卷 -->
    <el-drawer
      v-model="notesOpen"
      append-to-body
      direction="rtl"
      size="min(580px, 100vw)"
      :with-header="false"
      class="note-lib"
      @closed="notePreview = null"
    >
      <div class="mn-head">
        <div>
          <div class="mn-eyebrow">手写笔记 · 知识库归档</div>
          <h2 class="mn-title">我的笔记</h2>
        </div>
        <div class="mn-head__actions">
          <el-button
            v-if="notePreview"
            size="small"
            type="danger"
            plain
            :loading="deletingNoteId === notePreview.id"
            @click="handleDeleteNote(notePreview)"
          >
            <Trash2 :size="12" style="margin-right: 4px" />删除
          </el-button>
          <el-button v-if="notePreview" size="small" @click="notePreview = null">返回列表</el-button>
          <el-button size="small" type="primary" @click="noteOpen = true">
            <NotebookPen :size="12" style="margin-right: 4px" />导入
          </el-button>
          <el-button size="small" @click="notesOpen = false">关闭</el-button>
        </div>
      </div>

      <div v-if="!userNotes.length" class="mn-empty">
        <NotebookPen :size="26" class="mn-empty__icon" />
        <p class="mn-empty__title">还没有存入的手写笔记</p>
        <p class="mn-empty__desc">点右上角「导入」，拍照上传笔记，识别校对后一键存入知识库，这里就会出现。</p>
      </div>

      <div v-else-if="notePreview" class="mn-detail">
        <div class="mn-detail__meta">
          <strong>{{ notePreview.title }}</strong>
          <span class="num-tabular">{{ notePreview.source }} · {{ noteTime(notePreview.updatedAt) }}</span>
        </div>
        <NoteMarkdownPreview :markdown="notePreview?.content || ''" />
      </div>

      <div v-else class="mn-list">
        <div v-for="n in userNotes" :key="n.id" class="mn-item-row">
          <button
            type="button"
            class="mn-item"
            @click="notePreview = n"
          >
            <FileText :size="14" class="mn-item__icon" />
            <div class="mn-item__text">
              <div class="mn-item__title">{{ n.title }}</div>
              <div class="mn-item__meta num-tabular">{{ n.source }} · {{ noteTime(n.updatedAt) }}</div>
              <div class="mn-item__snippet">{{ noteSnippet(n.content) }}</div>
            </div>
            <ChevronRight :size="14" class="mn-item__arrow" />
          </button>
          <button
            type="button"
            class="mn-item__del"
            title="删除笔记"
            aria-label="删除笔记"
            :disabled="deletingNoteId === n.id"
            @click.stop="handleDeleteNote(n)"
          >
            <Trash2 :size="13" />
          </button>
        </div>
      </div>
    </el-drawer>
  </div>
</template>

<style scoped>
.header-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.folder-deck {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 20px;
}

.preview-tags--stacked {
  display: flex;
  justify-content: flex-start;
  padding: 6px 0 4px;
}

@media (max-width: 960px) {
  .folder-deck {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .studio-split {
    grid-template-columns: 1fr;
  }
  .preview-body {
    min-width: 0;
    max-width: 100%;
    overflow-x: auto;
    overflow-wrap: anywhere;
  }
}

/* 账本式统计条，与学情看板保持同一视觉语法 */
.vault-strip {
  display: grid;
  grid-template-columns: 1.05fr 1fr 1fr 0.9fr;
  border-top: 1.5px solid var(--ink-primary);
  border-bottom: 1px solid var(--border-hairline);
  margin-bottom: 30px;
}

.vault-cell {
  padding: 18px 22px 16px;
  border-left: 1px solid var(--border-hairline);
}

.vault-cell:first-child {
  padding-left: 0;
  border-left: none;
}

.vault-label {
  display: flex;
  align-items: baseline;
  gap: 7px;
  font-size: 12px;
  font-weight: 500;
  color: var(--ink-muted);
}

.vault-val {
  display: flex;
  align-items: baseline;
  gap: 2px;
  font-family: var(--font-serif);
  font-size: 32px;
  font-weight: 600;
  line-height: 1.15;
  margin: 7px 0 3px;
}

.vault-unit {
  font-family: var(--font-sans);
  font-size: 13px;
  font-weight: 500;
  color: var(--ink-muted);
  margin-left: 2px;
}

.vault-foot {
  font-size: 11.5px;
  color: var(--ink-subtle);
}

/* 工作室：一条墨线起头，内部用细线分区 */
.studio {
  border-top: 1.5px solid var(--ink-primary);
  margin-bottom: 36px;
}

.studio-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  padding: 12px 0;
  border-bottom: 1px solid var(--border-hairline);
}

.studio-tabs {
  display: flex;
  gap: 18px;
}

.studio-tabs button {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 0 0 6px;
  border: none;
  border-radius: 0;
  background: transparent;
  color: var(--ink-muted);
  font-family: var(--font-sans);
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  box-shadow: inset 0 -2px 0 transparent;
  transition: color 0.14s ease, box-shadow 0.14s ease;
}

.studio-tabs button:hover {
  color: var(--ink-primary);
}

.studio-tabs button.active {
  color: var(--ink-primary);
  box-shadow: inset 0 -2px 0 var(--ink-primary);
}

.file-search {
  display: flex;
  align-items: center;
  gap: 7px;
  min-width: 260px;
  padding: 0 12px;
  min-height: 36px;
  border-radius: 999px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-muted);
}

.file-search input {
  flex: 1;
  border: none;
  outline: none;
  background: transparent;
  font-family: var(--font-sans);
  font-size: 12.5px;
  color: var(--ink-primary);
  min-width: 0;
}

.file-search__count {
  font-size: 11px;
  color: var(--ink-subtle);
}

.graph-hint {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  flex-wrap: wrap;
  font-size: 11.5px;
  color: var(--ink-muted);
}

.hint-sep {
  color: var(--ink-subtle);
}

.cat-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11.5px;
  color: var(--ink-secondary);
  padding: 2px 8px 2px 6px;
  border: 1px solid var(--border-hairline);
  border-radius: 999px;
}

.cat-chip--hint {
  color: var(--amber);
  border-color: color-mix(in srgb, var(--amber) 42%, transparent);
}

.cat-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  display: inline-block;
}

.studio-split {
  display: grid;
  grid-template-columns: 216px minmax(0, 1fr);
  gap: 0;
  align-items: start;
}

.vault-tree {
  position: sticky;
  top: 12px;
  border-right: 1px solid var(--border-hairline);
  padding: 12px 14px 12px 0;
  max-height: calc(100vh - 150px);
  overflow-y: auto;
}

.tree-group + .tree-group {
  margin-top: 6px;
}

/* 目录分组可折叠：默认只展开当前阅读的那一组 */
.tree-folder {
  display: flex;
  align-items: center;
  gap: 5px;
  width: 100%;
  min-height: 32px;
  padding: 5px 2px;
  border: none;
  background: transparent;
  font-family: var(--font-sans);
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-muted);
  cursor: pointer;
  text-align: left;
}

.tree-folder:hover {
  color: var(--ink-primary);
}

.tree-caret {
  flex-shrink: 0;
  color: var(--ink-subtle);
  transition: transform 0.15s ease;
}

.tree-caret.open {
  transform: rotate(90deg);
}

.tree-folder__name {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tree-folder__count {
  font-size: 11px;
  font-weight: 500;
  color: var(--ink-subtle);
}

.tree-files {
  padding-bottom: 2px;
}

.tree-file {
  display: flex;
  align-items: center;
  gap: 6px;
  width: 100%;
  min-height: 34px;
  padding: 6px 9px;
  border: none;
  border-radius: 8px;
  background: transparent;
  color: var(--ink-secondary);
  font-family: var(--font-sans);
  font-size: 12.5px;
  text-align: left;
  cursor: pointer;
}

.tree-file:hover {
  background: var(--bg-surface-muted);
  color: var(--ink-primary);
}

.tree-file.active {
  background: rgba(75, 163, 227, 0.2);
  color: #eef6ff;
  box-shadow: inset 0 0 0 1px rgba(75, 163, 227, 0.45);
}

.tree-file__name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tree-filter-bar {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 4px;
  margin-bottom: 10px;
}

.tree-filter-pill {
  border: 1px solid var(--border-hairline);
  background: rgba(15, 25, 38, 0.72);
  color: var(--ink-muted);
  font-size: 11px;
  font-weight: 600;
  padding: 4px 2px;
  border-radius: 6px;
  cursor: pointer;
}

.tree-filter-pill.active {
  border-color: rgba(56, 189, 248, 0.55);
  background: rgba(56, 189, 248, 0.16);
  color: #e0f2fe;
}

.tree-dot {
  width: 7px;
  height: 7px;
  border-radius: 999px;
  flex-shrink: 0;
}

.tree-dot--weak {
  background: #fb7185;
  box-shadow: 0 0 6px rgba(251, 113, 133, 0.65);
}

.tree-dot--ok {
  background: #2dd4bf;
  box-shadow: 0 0 6px rgba(45, 212, 191, 0.55);
}

.tree-empty {
  font-size: 12.5px;
  color: var(--ink-subtle);
  padding: 16px 0;
}

.vault-preview {
  padding: 14px 0 14px 22px;
  min-width: 0;
}

.preview-bar {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--border-hairline);
}

.preview-crumb {
  display: inline-flex;
  align-items: baseline;
  gap: 6px;
  min-width: 0;
}

.crumb-folder {
  font-size: 10.5px;
  color: var(--ink-subtle);
}

.crumb-sep {
  font-size: 11px;
  color: var(--ink-subtle);
}

.crumb-title {
  font-family: var(--font-serif);
  font-size: 15px;
  font-weight: 600;
  color: var(--ink-primary);
}

.preview-meta {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 11px;
  color: var(--ink-secondary);
}

.meta-item {
  display: inline-flex;
  align-items: baseline;
  gap: 4px;
  padding: 1px 8px;
  border: 1px solid var(--border-hairline);
  border-radius: 999px;
  background: var(--bg-surface);
}

.meta-item--ink {
  border-color: var(--border-strong);
  background: var(--bg-surface-inset);
  color: var(--ink-primary);
}

.meta-item--danger {
  border-color: var(--vermilion-border);
  background: var(--vermilion-soft);
  color: var(--vermilion);
}

.meta-item--warn {
  border-color: var(--amber-border);
  background: var(--amber-soft);
  color: var(--amber);
}

.meta-item--ok {
  border-color: var(--jade-border);
  background: var(--jade-soft);
  color: var(--jade);
}

.meta-item--danger .meta-label,
.meta-item--warn .meta-label,
.meta-item--ok .meta-label {
  color: inherit;
  opacity: 0.7;
}

.meta-label {
  font-size: 10px;
  color: var(--ink-subtle);
}

.preview-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  padding-top: 9px;
}

.tag-chip {
  font-size: 10.5px;
  padding: 1px 8px;
  border-radius: 999px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface-muted);
  color: var(--ink-muted);
}

.tag-chip--ink {
  border-color: var(--border-strong);
  background: var(--bg-surface-inset);
  color: var(--ink-secondary);
}

.tag-chip--danger {
  border-color: var(--vermilion-border);
  background: var(--vermilion-soft);
  color: var(--vermilion);
}

.tag-chip--warn {
  border-color: var(--amber-border);
  background: var(--amber-soft);
  color: var(--amber);
}

.tag-chip--ok {
  border-color: var(--jade-border);
  background: var(--jade-soft);
  color: var(--jade);
}

/* 笔记动作条：读完立刻能练 */
.note-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  padding: 12px 0 2px;
}

.note-action {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  min-height: 30px;
  padding: 0 12px;
  border-radius: 999px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-secondary);
  font-family: var(--font-sans);
  font-size: 12px;
  cursor: pointer;
  transition: background-color 0.15s ease, border-color 0.15s ease, color 0.15s ease;
}

.note-action:hover {
  border-color: var(--border-strong);
  background: var(--bg-surface-muted);
  color: var(--ink-primary);
}

.note-action--primary {
  border-color: var(--brand-indigo);
  background: var(--brand-indigo);
  color: #ffffff;
}

.note-action--primary:hover {
  border-color: var(--brand-indigo-hover);
  background: var(--brand-indigo-hover);
  color: #ffffff;
}

.note-action:disabled {
  opacity: 0.6;
  cursor: default;
}

.note-action__code {
  margin-left: auto;
  font-size: 10.5px;
  color: var(--ink-subtle);
}

.graph-tip {
  margin: 12px 0 0;
  font-size: 12.5px;
  color: var(--ink-muted);
}

/* 就地写复盘批注 */
.note-journal {
  margin-top: 20px;
  padding-top: 14px;
  border-top: 1px solid var(--border-hairline);
}

.note-journal__head {
  display: flex;
  align-items: baseline;
  gap: 8px;
  margin-bottom: 8px;
}

.note-journal__title {
  font-family: var(--font-serif);
  font-size: 14px;
  font-weight: 600;
  color: var(--ink-primary);
}

.note-journal__count {
  font-size: 10.5px;
  color: var(--ink-subtle);
}

.note-journal__list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 10px;
}

.note-journal__item {
  margin: 0;
  padding: 8px 12px;
  border-left: 2px solid var(--amber);
  background: var(--amber-soft);
  font-size: 13px;
  line-height: 1.85;
  color: var(--ink-secondary);
  white-space: pre-wrap;
}

.note-journal__empty {
  margin: 0 0 10px;
  font-size: 12.5px;
  color: var(--ink-subtle);
}

.note-journal__editor {
  display: flex;
  flex-direction: column;
  gap: 8px;
  align-items: flex-start;
}

.note-journal__editor textarea {
  width: 100%;
  padding: 10px 12px;
  border-radius: 12px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  font-family: var(--font-sans);
  font-size: 13px;
  line-height: 1.8;
  color: var(--ink-primary);
  outline: none;
  resize: vertical;
}

.note-journal__editor textarea:focus {
  border-color: var(--ink-primary);
}

.note-journal__actions {
  display: flex;
  gap: 8px;
}

.preview-split {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 172px;
  gap: 26px;
  align-items: start;
  margin-top: 10px;
}

/* 网格项默认 min-width:auto 会被正文最小内容宽度撑破，窄屏下需显式归零 */
.preview-split > * {
  min-width: 0;
}

/* 正文跟随页面滚动，不做嵌套滚动，读长文更顺 */
.preview-body {
  min-width: 0;
  padding-right: 4px;
  scroll-behavior: smooth;
}

/* —— 正文阅读排版 —— */
.md-h1,
.md-h2,
.md-h3 {
  scroll-margin-top: 6px;
  word-break: break-word;
  overflow-wrap: anywhere;
}

.md-h1 {
  margin: 4px 0 10px;
  font-family: var(--font-serif);
  font-size: 21px;
  font-weight: 600;
  line-height: 1.42;
  color: var(--ink-primary);
}

.md-h2 {
  margin: 20px 0 9px;
  padding-top: 12px;
  border-top: 1px solid var(--border-hairline);
  font-family: var(--font-serif);
  font-size: 15.5px;
  font-weight: 600;
  color: var(--ink-primary);
}

.md-h2::before {
  content: '';
  display: inline-block;
  width: 3px;
  height: 12px;
  margin-right: 7px;
  vertical-align: -1px;
  background: var(--ink-primary);
}

.md-h3 {
  margin: 15px 0 6px;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ink-primary);
}

.md-p {
  margin: 0 0 11px;
  font-size: 13.5px;
  line-height: 1.9;
  color: var(--ink-secondary);
  white-space: pre-line;
  word-break: break-word;
}

.md-list {
  margin: 0 0 11px;
  padding-left: 20px;
}

.md-list li {
  font-size: 13.5px;
  line-height: 1.85;
  color: var(--ink-secondary);
  margin-bottom: 4px;
}

.md-list li::marker {
  color: var(--ink-subtle);
}

.md-quote {
  margin: 0 0 12px;
  padding: 8px 12px;
  border-left: 2.5px solid var(--ink-primary);
  border-radius: 0 8px 8px 0;
  background: var(--bg-surface-muted);
  font-size: 12.5px;
  line-height: 1.9;
  color: var(--ink-secondary);
  white-space: pre-line;
}

.md-callout {
  margin: 0 0 12px;
  padding: 10px 14px;
  border-left: 2.5px solid var(--ink-primary);
  background: var(--bg-surface-muted);
}

.md-callout--info {
  border-left-color: var(--ink-primary);
  background: var(--bg-surface-muted);
}

.md-callout--tip {
  border-left-color: var(--jade);
  background: var(--jade-soft);
}

.md-callout--warning {
  border-left-color: var(--amber);
  background: var(--amber-soft);
}

.md-callout--note {
  border-left-color: var(--border-strong);
  background: var(--bg-surface-muted);
}

.md-callout__title {
  display: flex;
  align-items: baseline;
  gap: 8px;
  margin-bottom: 4px;
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-primary);
}

.md-callout__hint {
  font-size: 10px;
  font-weight: 400;
  color: var(--ink-subtle);
}

.md-callout__line {
  margin: 0 0 4px;
  font-size: 12.5px;
  line-height: 1.85;
  color: var(--ink-secondary);
}

.md-pre {
  margin: 0 0 12px;
  padding: 10px 12px;
  overflow-x: auto;
  background: var(--bg-surface-muted);
  font-family: var(--font-mono);
  font-size: 11.5px;
  line-height: 1.7;
  color: var(--ink-secondary);
}

.md-math-block {
  margin: 0 0 12px;
  padding: 2px 0;
  overflow-x: auto;
  overflow-y: hidden;
}

.md-hr {
  margin: 16px 0;
  border: none;
  border-top: 1px solid var(--border-hairline);
}

/* —— 右侧目录 —— */
.preview-toc {
  position: sticky;
  top: 14px;
  align-self: start;
  max-height: calc(100vh - 160px);
  overflow-y: auto;
  padding: 4px 0 4px 14px;
  border-left: 1px solid var(--border-hairline);
}

.toc-label {
  margin-bottom: 8px;
  font-size: 10.5px;
  color: var(--ink-subtle);
}

.toc-item {
  display: block;
  width: 100%;
  padding: 4px 0;
  border: none;
  background: transparent;
  font-family: var(--font-sans);
  font-size: 12px;
  line-height: 1.55;
  text-align: left;
  color: var(--ink-muted);
  cursor: pointer;
}

.toc-item:hover {
  color: var(--ink-primary);
}

.toc-item--h2 {
  font-weight: 500;
  color: var(--ink-secondary);
}

.toc-item--h3 {
  padding-left: 10px;
  font-size: 11.5px;
  color: var(--ink-subtle);
}

.graph-mode-seg {
  display: inline-flex;
  padding: 2px;
  border-radius: 6px;
  background: rgba(14, 23, 34, 0.88);
  border: 1px solid var(--border-hairline);
}

.graph-mode-seg button {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 10px;
  border: none;
  border-radius: 4px;
  background: transparent;
  color: var(--ink-muted);
  font-size: 11.5px;
  font-family: var(--font-sans);
  cursor: pointer;
  transition: background-color 0.14s ease, color 0.14s ease;
}

.graph-mode-seg button.active {
  background: rgba(56, 189, 248, 0.2);
  color: #edf5fe;
  font-weight: 600;
}

.graph-pane {
  padding: 14px 0 0;
}

.sphere-stage {
  height: 580px;
  border-radius: 8px;
}

.graph-canvas {
  width: 100%;
  height: 540px;
}

.graph-flip-enter-active,
.graph-flip-leave-active {
  transition: opacity 0.22s ease, transform 0.24s cubic-bezier(0.22, 1, 0.36, 1);
}

.graph-flip-enter-from {
  opacity: 0;
  transform: scale(0.98);
}

.graph-flip-leave-to {
  opacity: 0;
  transform: scale(0.98);
}

.sync-grid {
  display: grid;
  grid-template-columns: 1.05fr 1fr;
  gap: 36px;
  padding: 20px 0 6px;
}

.sync-title {
  margin: 0 0 6px;
  font-family: var(--font-serif);
  font-size: 16px;
  font-weight: 600;
}

.sync-title--gap {
  margin-top: 26px;
  padding-top: 20px;
  border-top: 1px solid var(--border-hairline);
}

.sync-desc {
  margin: 0 0 12px;
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--ink-muted);
}

.sync-desc code {
  font-family: var(--font-mono);
  font-size: 11px;
  padding: 1px 5px;
  border-radius: 4px;
  background: var(--bg-surface-muted);
}

.sync-input-row,
.backflow-row {
  display: flex;
  gap: 8px;
  align-items: center;
  flex-wrap: wrap;
}

.sync-input,
.sync-select {
  flex: 1;
  min-width: 160px;
  min-height: 34px;
  padding: 0 12px;
  border-radius: 999px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  font-family: var(--font-sans);
  font-size: 12.5px;
  color: var(--ink-primary);
  outline: none;
}

.sync-input:focus,
.sync-select:focus {
  border-color: var(--ink-primary);
}

.sync-result {
  margin-top: 12px;
  padding: 10px 0 0;
  border-top: 1px dashed var(--border-hairline);
}

.sync-path {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-muted);
  margin-bottom: 8px;
  word-break: break-all;
}

.sync-badges {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.s-badge {
  font-size: 11px;
  padding: 2px 9px;
  border-radius: 999px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface-muted);
  color: var(--ink-secondary);
}

.s-badge--jade {
  border-color: var(--jade-border);
  background: var(--jade-soft);
  color: var(--jade);
}

.backflow-form {
  display: flex;
  flex-direction: column;
  gap: 10px;
  align-items: flex-start;
}

.upload-md-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  min-height: 34px;
  padding: 0 14px;
  border-radius: 999px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  font-size: 12px;
  color: var(--ink-secondary);
  cursor: pointer;
}

.upload-md-btn:hover {
  border-color: var(--border-strong);
  background: var(--bg-surface-muted);
}

.sync-textarea {
  width: 100%;
  padding: 10px 12px;
  border-radius: 14px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  font-family: var(--font-sans);
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--ink-primary);
  outline: none;
  resize: vertical;
}

.sync-textarea:focus {
  border-color: var(--ink-primary);
}

.notes-feed {
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: 420px;
  overflow-y: auto;
}

.note-item {
  padding: 12px 0;
  border-top: 1px solid var(--border-hairline);
}

.note-item__head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  font-size: 13px;
}

.note-src {
  font-size: 10.5px;
  color: var(--ink-subtle);
}

.note-item__path {
  font-family: var(--font-mono);
  font-size: 10.5px;
  color: var(--ink-subtle);
  margin: 2px 0 6px;
}

.note-item__body {
  margin: 0;
  white-space: pre-wrap;
  font-family: var(--font-sans);
  font-size: 12.2px;
  color: var(--ink-secondary);
  line-height: 1.55;
}

.empty-note {
  font-size: 13px;
  color: var(--ink-muted);
  padding: 12px 0;
}

/* 空态：该学科还没有解析成功的试卷时，右栏不再是一片空白 */
.vault-empty {
  padding: 26px 24px 26px 4px;
  min-width: 0;
}

.ve-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 46px;
  height: 46px;
  border-radius: 14px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-subtle);
  margin-bottom: 12px;
}

.ve-title {
  margin: 0 0 6px;
  font-family: var(--font-serif);
  font-size: 15px;
  font-weight: 600;
  color: var(--ink-primary);
}

.ve-desc {
  margin: 0 0 14px;
  max-width: 520px;
  font-size: 13px;
  line-height: 1.9;
  color: var(--ink-secondary);
}

.ve-notes {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  padding: 10px 12px;
  border-radius: 12px;
  border: 1px dashed var(--border-hairline);
  margin-bottom: 12px;
}

.ve-notes__label {
  font-size: 12.5px;
  color: var(--ink-secondary);
}

.ve-notes__label b {
  color: var(--ink-primary);
}

.ve-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

/* 我的笔记抽屉 */
.mn-item-row {
  display: flex;
  align-items: stretch;
  gap: 6px;
}

.mn-item-row .mn-item {
  flex: 1;
  min-width: 0;
}

.mn-item__del {
  flex-shrink: 0;
  width: 34px;
  border-radius: 10px;
  border: 1px solid var(--border-hairline);
  background: transparent;
  color: var(--ink-subtle);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: color 0.15s ease, border-color 0.15s ease, background 0.15s ease;
}

.mn-item__del:hover {
  color: var(--vermilion, #f43f5e);
  border-color: rgba(244, 63, 94, 0.45);
  background: rgba(244, 63, 94, 0.1);
}

.mn-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 12px;
  border-bottom: 1.5px solid var(--ink-primary);
}

.mn-eyebrow {
  font-size: 11px;
  letter-spacing: 0.08em;
  color: var(--ink-subtle);
}

.mn-title {
  margin: 2px 0 0;
  font-family: var(--font-serif);
  font-size: 19px;
  font-weight: 600;
  color: var(--ink-primary);
}

.mn-head__actions {
  display: flex;
  gap: 8px;
  flex-shrink: 0;
}

.mn-empty {
  padding: 48px 12px;
  text-align: center;
}

.mn-empty__icon {
  color: var(--ink-subtle);
  margin-bottom: 10px;
}

.mn-empty__title {
  margin: 0 0 6px;
  font-size: 14px;
  font-weight: 600;
  color: var(--ink-primary);
}

.mn-empty__desc {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.8;
  color: var(--ink-subtle);
}

.mn-list {
  display: flex;
  flex-direction: column;
  margin-top: 6px;
}

.mn-item {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  width: 100%;
  padding: 12px 4px;
  border: 0;
  border-bottom: 1px solid var(--border-hairline);
  background: transparent;
  text-align: left;
  cursor: pointer;
  transition: background 0.18s ease;
}

.mn-item:hover {
  background: var(--bg-surface);
}

.mn-item__icon {
  color: var(--ink-subtle);
  margin-top: 2px;
  flex-shrink: 0;
}

.mn-item__text {
  min-width: 0;
  flex: 1;
}

.mn-item__title {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ink-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.mn-item__meta {
  margin-top: 2px;
  font-size: 10.5px;
  color: var(--ink-subtle);
}

.mn-item__snippet {
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.7;
  color: var(--ink-secondary);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.mn-item__arrow {
  color: var(--ink-subtle);
  margin-top: 2px;
  flex-shrink: 0;
}

.mn-detail {
  padding-top: 12px;
}

.mn-detail__meta {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 8px;
  font-size: 12px;
  color: var(--ink-subtle);
}

.mn-detail__meta strong {
  font-size: 14px;
  color: var(--ink-primary);
}

@media (max-width: 960px) {
  .vault-empty {
    padding: 18px 0 6px;
  }
}

/* 学科知识包 */
.packs {
  border-top: 1.5px solid var(--ink-primary);
  padding-top: 16px;
}

.packs-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  margin-bottom: 16px;
}

.section-title {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 18px;
  font-weight: 600;
}

.section-sub {
  margin: 4px 0 0;
  font-size: 12px;
  color: var(--ink-muted);
}

.packs-total {
  font-size: 11.5px;
  color: var(--ink-subtle);
}

.pack-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(268px, 1fr));
  gap: 1px;
  background: var(--border-hairline);
  border: 1px solid var(--border-hairline);
}

.pack-card {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 16px 18px;
  border: none;
  background: var(--bg-surface);
  text-align: left;
  cursor: pointer;
  font-family: var(--font-sans);
  transition: background-color 0.15s ease;
}

.pack-card:hover {
  background: var(--bg-surface-muted);
}

.pack-card.active {
  background: var(--bg-surface-muted);
  box-shadow: inset 3px 0 0 var(--ink-primary);
}

.pack-top {
  display: flex;
  align-items: center;
  gap: 6px;
}

.pack-stage {
  font-size: 10.5px;
  color: var(--ink-muted);
  border: 1px solid var(--border-hairline);
  border-radius: 999px;
  padding: 0 7px;
}

.pack-cat {
  font-size: 10.5px;
  color: var(--ink-subtle);
}

.pack-name {
  font-family: var(--font-serif);
  font-size: 16px;
  font-weight: 600;
  color: var(--ink-primary);
}

.pack-metrics {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 11.5px;
  color: var(--ink-muted);
}

.pack-dot {
  color: var(--ink-subtle);
}

.pack-desc {
  margin: 2px 0 0;
  font-size: 11.5px;
  line-height: 1.6;
  color: var(--ink-subtle);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

@media (max-width: 1180px) {
  /* 三栏在中等宽度会把正文挤成窄条，这里优先保证正文可读 */
  .preview-split {
    grid-template-columns: 1fr;
  }
  .preview-toc {
    display: none;
  }
}

@media (max-width: 960px) {
  .vault-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    border-bottom: none;
  }
  .vault-cell {
    border-bottom: 1px solid var(--border-hairline);
  }
  .vault-cell:nth-child(odd) {
    padding-left: 0;
    border-left: none;
  }
  .studio-split,
  .sync-grid {
    grid-template-columns: 1fr;
  }
  .preview-split {
    grid-template-columns: 1fr;
  }
  .preview-toc {
    display: none;
  }
  .vault-tree {
    /* 单列堆叠时文件树在正文上方，取消吸顶：否则滚动时它会浮在正文上，两段文字叠在一起 */
    position: static;
    border-right: none;
    border-bottom: 1px solid var(--border-hairline);
    max-height: 220px;
    padding-right: 0;
  }
  .vault-preview {
    padding-left: 0;
  }
}

.m-know {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.m-know-actions {
  display: grid;
  grid-template-columns: 1.2fr 1fr;
  gap: 8px;
}

.m-kbtn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  min-height: 44px;
  border-radius: 12px;
  border: 1px solid rgba(56, 189, 248, 0.25);
  background: rgba(15, 25, 38, 0.9);
  color: #e2e8f0;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
}

.m-kbtn--primary {
  background: linear-gradient(135deg, #2f94ea 0%, #1d64b8 100%);
  border-color: rgba(56, 189, 248, 0.4);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.18);
  color: #ffffff;
}

.m-search-box {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 12px;
  min-height: 42px;
  border-radius: 12px;
  border: 1px solid var(--border-hairline);
  background: rgba(13, 21, 32, 0.85);
  color: var(--ink-muted);
}

.m-search-box input {
  flex: 1;
  border: none;
  background: transparent;
  color: var(--ink-primary);
  font-size: 13px;
  outline: none;
}

.m-folder-strip {
  display: flex;
  gap: 6px;
  overflow-x: auto;
  scrollbar-width: none;
  padding-right: 18px;
  mask-image: linear-gradient(to right, #000 88%, transparent 100%);
  -webkit-mask-image: linear-gradient(to right, #000 88%, transparent 100%);
}

.m-folder-strip::-webkit-scrollbar {
  display: none;
}

.m-folder-pill {
  flex-shrink: 0;
  padding: 6px 12px;
  border-radius: 999px;
  border: 1px solid var(--border-hairline);
  background: rgba(15, 25, 38, 0.78);
  color: var(--ink-muted);
  font-size: 12px;
  cursor: pointer;
}

.m-folder-pill.active {
  border-color: #38bdf8;
  background: rgba(56, 189, 248, 0.16);
  color: #e0f2fe;
  font-weight: 600;
}

.m-card-stream {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.m-note-card {
  padding: 12px 13px;
  border-radius: 12px;
  border: 1px solid rgba(56, 86, 118, 0.38);
  background: rgba(15, 25, 39, 0.84);
  display: flex;
  flex-direction: column;
  gap: 6px;
  text-align: left;
  cursor: pointer;
}

.m-note-card__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.m-note-folder {
  font-size: 11px;
  color: #38bdf8;
  font-family: var(--font-mono);
}

.m-note-arrow {
  color: var(--ink-subtle);
}

.m-note-title {
  font-size: 14px;
  color: var(--ink-primary);
  line-height: 1.4;
}

.m-note-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}

.m-note-tag {
  font-size: 11px;
  color: #93c5fd;
  padding: 2px 7px;
  border-radius: 5px;
  border: 1px solid rgba(56, 189, 248, 0.16);
  background: rgba(56, 189, 248, 0.08);
}

.m-know-empty {
  padding: 28px 16px;
  text-align: center;
  font-size: 13px;
  color: var(--ink-muted);
  border-radius: 12px;
  border: 1px dashed var(--border-hairline);
}

.m-sheet-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.m-sheet-action {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 10px;
  border-radius: 999px;
  border: 1px solid rgba(56, 189, 248, 0.3);
  background: rgba(56, 189, 248, 0.12);
  color: #7dd3fc;
  font-size: 11.5px;
  cursor: pointer;
}

.m-sheet-body {
  max-height: 58dvh;
  overflow-y: auto;
  padding-right: 4px;
}

.m-know-tabs {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}

.m-know-tab {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  min-height: 38px;
  border-radius: 10px;
  border: 1px solid var(--border-hairline);
  background: rgba(15, 25, 38, 0.8);
  color: var(--ink-muted);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
}

.m-know-tab.active {
  border-color: #38bdf8;
  background: rgba(56, 189, 248, 0.16);
  color: #e0f2fe;
}

.m-graph-summary {
  display: flex;
  justify-content: space-between;
  padding: 6px 10px;
  border-radius: 8px;
  background: rgba(15, 25, 38, 0.72);
  border: 1px solid var(--border-hairline);
  font-size: 11.5px;
  color: #7dd3fc;
}

.m-graph-deg {
  font-size: 11px;
  color: var(--ink-subtle);
}

.md-dataview-card {
  padding: 12px 14px;
  border-radius: 10px;
  border: 1px solid rgba(56, 189, 248, 0.28);
  background: rgba(15, 25, 38, 0.72);
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.md-dataview-card__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 13px;
  color: #7dd3fc;
}

.md-dataview-card__btn {
  padding: 3px 10px;
  border-radius: 6px;
  border: 1px solid rgba(56, 189, 248, 0.35);
  background: rgba(56, 189, 248, 0.14);
  color: #e0f2fe;
  font-size: 11.5px;
  cursor: pointer;
}

.md-dataview-card__desc {
  margin: 0;
  font-size: 12px;
  line-height: 1.5;
  color: var(--ink-muted);
}

.subject-empty-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  padding: 10px 14px;
  margin-bottom: 12px;
  border-radius: 10px;
  border: 1px solid rgba(56, 189, 248, 0.28);
  background: rgba(15, 25, 38, 0.82);
  font-size: 12.5px;
  color: var(--ink-secondary);
}

.subject-empty-banner strong {
  color: #7dd3fc;
}

.subject-empty-banner__ops {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.subject-empty-banner--mobile {
  margin-bottom: 2px;
  padding: 10px 12px;
  font-size: 12px;
}

.m-graph-wrap {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.m-sphere-box {
  width: 100%;
  height: clamp(268px, 43dvh, 360px);
  border-radius: 14px;
  overflow: hidden;
}

.m-graph-hint {
  text-align: center;
  font-size: 11px;
  color: var(--ink-subtle);
  margin-top: -2px;
}
</style>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import * as echarts from 'echarts'
import { toast } from 'vue-sonner'
import {
  ArrowRight,
  Brain,
  CheckCircle2,
  Compass,
  Copy,
  Download,
  FileText,
  FolderSync,
  FolderTree,
  GitBranch,
  Link2,
  Network,
  PlayCircle,
  Sparkles,
  Target,
  Upload
} from 'lucide-vue-next'
import { api } from '@/api/client'
import { useSubjectStore } from '@/stores/subject'
import { triggerBlobDownload } from '@/utils/obsidianVault'
import AdaptiveQuizDrawer from '@/components/AdaptiveQuizDrawer.vue'
import PracticeSheetDrawer from '@/components/PracticeSheetDrawer.vue'
import type {
  LearnerProfileOverview,
  ObsidianGraphResponse,
  ObsidianLocalSyncResponse,
  ObsidianVaultFile,
  ObsidianVaultPreview,
  UserStudyNoteItem
} from '@/types/domain'

const router = useRouter()
const subjectStore = useSubjectStore()

const loading = ref(true)
const downloading = ref(false)
const syncingLocal = ref(false)
const importingNotes = ref(false)
const quizOpen = ref(false)
const sheetOpen = ref(false)

const profile = ref<LearnerProfileOverview | null>(null)
const vault = ref<ObsidianVaultPreview | null>(null)
const vaultGraph = ref<ObsidianGraphResponse | null>(null)
const userNotes = ref<UserStudyNoteItem[]>([])
const syncResult = ref<ObsidianLocalSyncResponse | null>(null)

const studioTab = ref<'tree' | 'graph' | 'sync'>('tree')
const selectedPath = ref<string>('')
const vaultDirName = ref('ZhiYue-Vault')
const noteDraftKey = ref('')
const noteDraftText = ref('')

const checkedDays = ref<Record<string, boolean>>({})
const streakDays = ref(0)

const radarEl = ref<HTMLDivElement | null>(null)
const graphEl = ref<HTMLDivElement | null>(null)
let radarChart: echarts.ECharts | null = null
let graphChart: echarts.ECharts | null = null

const activeFile = computed<ObsidianVaultFile | null>(() => {
  if (!vault.value?.files.length) return null
  return vault.value.files.find((f) => f.path === selectedPath.value) || vault.value.files[0]
})

const groupedFiles = computed(() => {
  const map = new Map<string, ObsidianVaultFile[]>()
  for (const f of vault.value?.files || []) {
    const list = map.get(f.folder) || []
    list.push(f)
    map.set(f.folder, list)
  }
  return Array.from(map.entries())
})

const completedCount = computed(() => Object.values(checkedDays.value).filter(Boolean).length)

interface MdSegment {
  type: 'text' | 'wikilink'
  value: string
}

const renderedLines = computed<MdSegment[][]>(() => {
  const raw = activeFile.value?.content || ''
  return raw.split('\n').map((line) => {
    const segs: MdSegment[] = []
    const re = /\[\[([^\]]+)\]\]/g
    let lastIdx = 0
    let m: RegExpExecArray | null
    while ((m = re.exec(line)) !== null) {
      if (m.index > lastIdx) segs.push({ type: 'text', value: line.slice(lastIdx, m.index) })
      segs.push({ type: 'wikilink', value: m[1] })
      lastIdx = m.index + m[0].length
    }
    if (lastIdx < line.length) segs.push({ type: 'text', value: line.slice(lastIdx) })
    return segs.length ? segs : [{ type: 'text', value: ' ' }]
  })
})

function jumpToWikilink(targetTitle: string) {
  const hit = vault.value?.files.find((f) => f.title === targetTitle || f.path.endsWith(`/${targetTitle}.md`))
  if (hit) {
    selectedPath.value = hit.path
    studioTab.value = 'tree'
    toast.success(`已沿双链跳转至 [[${targetTitle}]]`)
  } else {
    toast.info(`[[${targetTitle}]] 将在导出到 Obsidian Vault 后自动建立关联节点`)
  }
}

async function toggleDay(dayKey: string) {
  const nextVal = !checkedDays.value[dayKey]
  checkedDays.value = { ...checkedDays.value, [dayKey]: nextVal }
  try {
    const res = await api.checkinStudyPlan(subjectStore.activeSubject, dayKey, nextVal)
    checkedDays.value = res.planCheckins || checkedDays.value
    streakDays.value = res.streakDays ?? completedCount.value
    toast.success(nextVal ? `${dayKey} 攻坚任务已打卡入库` : `已取消 ${dayKey} 打卡`)
  } catch {
    // 兼容后端旧版本降级
  }
}

function renderRadar() {
  if (!radarEl.value || !profile.value) return
  if (!radarChart) radarChart = echarts.init(radarEl.value)
  const dims = profile.value.dimensions
  radarChart.setOption({
    tooltip: {
      trigger: 'item',
      backgroundColor: '#18181B',
      borderWidth: 0,
      textStyle: { color: '#FAFAFA', fontSize: 12 }
    },
    radar: {
      radius: '66%',
      splitNumber: 4,
      axisName: { color: '#3F3F46', fontSize: 12, fontWeight: 600 },
      splitLine: { lineStyle: { color: '#E4E4E7' } },
      splitArea: { areaStyle: { color: ['#FFFFFF', '#F8F9FA'] } },
      axisLine: { lineStyle: { color: '#E4E4E7' } },
      indicator: dims.map((d) => ({ name: d.name, max: 100 }))
    },
    series: [
      {
        name: '五维认知评估',
        type: 'radar',
        symbol: 'circle',
        symbolSize: 6,
        lineStyle: { color: '#4F46E5', width: 2 },
        itemStyle: { color: '#4F46E5' },
        areaStyle: { color: 'rgba(79, 70, 229, 0.14)' },
        data: [{ value: dims.map((d) => d.score), name: profile.value.archetype.title }]
      }
    ]
  })
}

function renderObsidianGraph() {
  if (!graphEl.value || !vaultGraph.value) return
  if (!graphChart) {
    graphChart = echarts.init(graphEl.value)
    graphChart.on('click', (params) => {
      const nodeData = (params?.data ?? null) as { path?: string; id?: string; name?: string } | null
      if (nodeData?.path) {
        selectedPath.value = nodeData.path
        studioTab.value = 'tree'
        toast.info(`已打开星图节点：${nodeData.name || nodeData.id || ''}`)
      }
    })
  }
  const catOrder: Array<{ key: string; name: string; color: string; size: number }> = [
    { key: 'moc', name: '00-MOC 总图', color: '#18181B', size: 34 },
    { key: 'exam', name: '01-试卷归档', color: '#4F46E5', size: 26 },
    { key: 'mistake', name: '02-错题原子卡', color: '#E11D48', size: 22 },
    { key: 'kp', name: '03-知识点星图', color: '#059669', size: 24 },
    { key: 'profile', name: '04-个人画像', color: '#D97706', size: 26 }
  ]
  const catIndex = new Map(catOrder.map((c, i) => [c.key, i]))
  const nodes = vaultGraph.value.nodes.map((n) => {
    const normType = n.type === 'knowledge' ? 'kp' : n.type
    const idx = catIndex.get(normType) ?? 3
    const cfg = catOrder[idx]
    return {
      id: n.id,
      name: n.label,
      path: n.path,
      category: idx,
      symbolSize: cfg.size,
      itemStyle: { color: cfg.color, borderColor: '#FFFFFF', borderWidth: 1.5 }
    }
  })
  const links = vaultGraph.value.edges.map((e) => ({
    source: e.source,
    target: e.target,
    lineStyle: {
      color: e.relation === 'prerequisite' ? '#4F46E5' : '#A1A1AA',
      width: e.relation === 'prerequisite' ? 2 : 1.1,
      curveness: 0.12
    }
  }))

  graphChart.setOption({
    tooltip: {
      backgroundColor: '#18181B',
      borderWidth: 0,
      textStyle: { color: '#FAFAFA', fontSize: 12 },
      formatter: (p: { dataType: string; name?: string; data?: { path?: string } }) =>
        p.dataType === 'node' ? `<strong>${p.name}</strong><br/>${p.data?.path || ''}（点击打开）` : ''
    },
    legend: {
      bottom: 6,
      textStyle: { fontSize: 11.5, color: '#52525B' },
      data: catOrder.map((c) => c.name)
    },
    series: [
      {
        type: 'graph',
        layout: 'force',
        roam: true,
        draggable: true,
        categories: catOrder.map((c) => ({ name: c.name, itemStyle: { color: c.color } })),
        label: { show: true, position: 'bottom', fontSize: 11, color: '#27272A' },
        edgeSymbol: ['none', 'arrow'],
        edgeSymbolSize: [0, 6],
        force: { repulsion: 260, edgeLength: [75, 130], gravity: 0.08 },
        data: nodes,
        links
      }
    ]
  })
}

async function loadAll() {
  loading.value = true
  try {
    const sub = subjectStore.activeSubject
    const [p, v] = await Promise.all([api.getLearnerProfile(sub), api.getObsidianPreview(sub)])
    profile.value = p
    vault.value = v
    checkedDays.value = p.planCheckins || {}
    streakDays.value = p.streakDays ?? Object.values(checkedDays.value).filter(Boolean).length
    if (v.files.length) {
      if (!selectedPath.value || !v.files.some((f) => f.path === selectedPath.value)) {
        selectedPath.value = v.files[0].path
      }
      if (!noteDraftKey.value) {
        const firstCard = v.files.find((f) => f.folder === '02-错题原子卡') || v.files[0]
        noteDraftKey.value = firstCard.path
      }
    }
    const [g, notes] = await Promise.all([
      api.getObsidianGraph(sub).catch(() => null),
      api.listUserNotes().catch(() => [])
    ])
    vaultGraph.value = g
    userNotes.value = notes
    await nextTick()
    renderRadar()
    if (studioTab.value === 'graph') renderObsidianGraph()
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '加载个人认知画像失败')
  } finally {
    loading.value = false
  }
}

async function handleDownloadVault() {
  downloading.value = true
  try {
    const sub = subjectStore.activeSubject
    const blob = await api.downloadObsidianVault(sub)
    const name = `${vault.value?.vaultName || 'ZhiYue-Obsidian-Vault'}.zip`
    triggerBlobDownload(name, blob)
    toast.success(`已导出 Obsidian 双链知识库包（${vault.value?.totalFiles ?? 0} 个文件 · ${vault.value?.totalWikilinks ?? 0} 条双链）`)
  } catch (err) {
    toast.error(err instanceof Error ? err.message : 'Obsidian Vault 打包下载失败')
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
    toast.success(`本地 Vault 增量同步完成：新建 ${res.created} · 更新 ${res.updated} · 保留批注 ${res.preservedUserNotes}`)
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
    toast.success(`已反向回流 ${res.imported} 条个人批注至知阅数据库，下次导出 Vault 将自动保留！`)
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
    toast.success(`已从 ${file.name} 提取并回流 ${res.imported} 条 Obsidian 批注`)
    vault.value = await api.getObsidianPreview(subjectStore.activeSubject)
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '读取 Markdown 文件失败')
  } finally {
    input.value = ''
  }
}

async function copyDataviewSnippet() {
  const snippet = [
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

function handleResize() {
  radarChart?.resize()
  graphChart?.resize()
}

watch(() => subjectStore.activeSubject, loadAll)
watch(studioTab, async (tab) => {
  if (tab === 'graph') {
    await nextTick()
    renderObsidianGraph()
  }
})
onMounted(() => {
  loadAll()
  window.addEventListener('resize', handleResize)
})
onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  radarChart?.dispose()
  graphChart?.dispose()
  radarChart = null
  graphChart = null
})
</script>

<template>
  <div class="page-container" v-loading="loading">
    <header class="page-header">
      <div>
        <div class="page-header__eyebrow">
          METACOGNITIVE PROFILE &amp; OBSIDIAN SECOND BRAIN · {{ subjectStore.activeLabel }}
        </div>
        <h1 class="page-header__title">个人认知画像与 Obsidian 第二大脑</h1>
        <p class="page-header__subtitle">
          沉淀五维认知原型、AI 导师证据评语、跨学科能力对比与自适应靶向特训，并实现「知阅 ↔ Obsidian」双链知识星图双向同步。
        </p>
      </div>
      <div class="header-actions">
        <el-button size="small" @click="sheetOpen = true">
          <FileText :size="13" style="margin-right: 5px" />纸质复习卷 / Anki
        </el-button>
        <el-button size="small" @click="quizOpen = true">
          <PlayCircle :size="13" style="margin-right: 5px" />AI 靶向微测验特训
        </el-button>
        <el-button size="small" @click="copyDataviewSnippet">
          <Copy :size="13" style="margin-right: 5px" />Dataview 查询
        </el-button>
        <el-button size="small" type="primary" :loading="downloading" @click="handleDownloadVault">
          <Download :size="13" style="margin-right: 5px" />导出 Obsidian Vault (.zip)
        </el-button>
      </div>
    </header>

    <template v-if="profile">
      <!-- 一、认知原型 + AI 导师证据评语 + 核心指标 -->
      <section class="hero-card paper-card">
        <div class="hero-main">
          <div class="archetype-badge">
            <Brain :size="14" />
            <span>元认知学习原型</span>
            <span v-if="profile.insight?.model" class="model-tag">{{ profile.insight.model }}</span>
          </div>
          <div class="hero-title-row">
            <h2 class="archetype-title">{{ profile.archetype.title }}</h2>
            <span class="readiness-pill num-tabular">学科就绪度 {{ profile.archetype.readinessIndex }} / 100</span>
          </div>
          <p class="archetype-tagline">{{ profile.archetype.tagline }}</p>
          <div class="advice-strip">
            <Compass :size="15" class="advice-strip__icon" />
            <span>{{ profile.insight?.motto || profile.archetype.advice }}</span>
          </div>

          <div v-if="profile.insight?.insights?.length" class="structured-insights">
            <div v-for="(item, idx) in profile.insight.insights" :key="idx" class="s-insight">
              <div class="s-insight__head">
                <Sparkles :size="12" class="insight-icon" />
                <strong>{{ item.title }}</strong>
                <span class="s-evidence num-tabular">{{ item.evidence }}</span>
              </div>
              <p class="s-insight__detail">{{ item.detail }}</p>
            </div>
          </div>
          <div v-else-if="profile.aiInsights?.length" class="insights-list">
            <div v-for="(tip, idx) in profile.aiInsights" :key="idx" class="insight-item">
              <Sparkles :size="12" class="insight-icon" />
              <span>{{ tip }}</span>
            </div>
          </div>
        </div>

        <div class="hero-right">
          <div class="hero-stats num-tabular">
            <div class="stat-box">
              <span class="stat-label">累计研学试卷</span>
              <strong class="stat-value">{{ profile.stats.totalTasks }} 份</strong>
              <span class="stat-sub">已结构化 {{ profile.stats.totalQuestions }} 题</span>
            </div>
            <div class="stat-box">
              <span class="stat-label">平均知识点掌握度</span>
              <strong class="stat-value">{{ Math.round(profile.stats.avgMastery * 100) }}%</strong>
              <span class="stat-sub">错题 / 半对 {{ profile.stats.wrongOrHalfCount }} 题</span>
            </div>
            <div class="stat-box">
              <span class="stat-label">FSRS 平均稳定性</span>
              <strong class="stat-value">{{ profile.stats.avgFsrsStability }} 天</strong>
              <span class="stat-sub">今日待复习 {{ profile.stats.dueReviewCount }} 题</span>
            </div>
            <div class="stat-box">
              <span class="stat-label">Obsidian 双链星图</span>
              <strong class="stat-value">{{ vault?.totalFiles ?? 0 }} 篇</strong>
              <span class="stat-sub">{{ vault?.totalWikilinks ?? 0 }} 条双链 · {{ userNotes.length }} 条批注</span>
            </div>
          </div>
          <div v-if="profile.insight?.reviewRhythm" class="rhythm-card">
            <span class="rhythm-label">推荐复习节律</span>
            <p class="rhythm-text">{{ profile.insight.reviewRhythm }}</p>
          </div>
        </div>
      </section>

      <!-- 二、五维认知雷达 + 高杠杆提分靶点 & 错因基因 -->
      <section class="analytics-grid">
        <div class="paper-card panel-card">
          <div class="panel-head">
            <div>
              <h3 class="panel-title">五维认知能力雷达</h3>
              <p class="panel-desc">由批改得分、先修图拓扑与 FSRS 稳定性确定性公式算出</p>
            </div>
          </div>
          <div ref="radarEl" class="radar-canvas"></div>
          <div class="dim-legend">
            <div v-for="d in profile.dimensions" :key="d.name" class="dim-row">
              <div class="dim-row__top">
                <span class="dim-name">{{ d.name }}</span>
                <span class="dim-score num-tabular">{{ d.score }} 分</span>
              </div>
              <div class="dim-basis">{{ d.basis }}</div>
            </div>
          </div>
        </div>

        <div class="right-stack">
          <div class="paper-card panel-card">
            <div class="panel-head">
              <div>
                <h3 class="panel-title">
                  <Target :size="15" style="vertical-align: -2px; margin-right: 6px" />高杠杆提分靶点排行
                </h3>
                <p class="panel-desc">杠杆指数 = 薄弱度 × (1 + 0.35 × 解锁下游考点数)</p>
              </div>
              <div class="head-links">
                <button type="button" class="link-btn" @click="quizOpen = true">
                  <PlayCircle :size="13" />针对性出题特训
                </button>
                <button type="button" class="link-btn" @click="router.push('/task/latest')">
                  归因台 <ArrowRight :size="13" />
                </button>
              </div>
            </div>

            <div class="target-list">
              <div v-for="(t, i) in profile.leverageTargets" :key="t.kpCode" class="target-row">
                <div class="target-rank num-tabular">0{{ i + 1 }}</div>
                <div class="target-body">
                  <div class="target-head">
                    <span class="target-name">{{ t.kpName }}</span>
                    <span class="target-code num-tabular">{{ t.kpCode }}</span>
                    <span v-if="t.downstreamCount > 0" class="unlock-tag">
                      <GitBranch :size="11" />解锁 {{ t.downstreamCount }} 个下游考点
                    </span>
                  </div>
                  <div class="target-bar-row">
                    <div class="bar-track">
                      <div
                        class="bar-fill"
                        :class="{ 'bar-fill--weak': t.mastery < 0.55, 'bar-fill--mid': t.mastery >= 0.55 && t.mastery < 0.75 }"
                        :style="{ width: `${Math.round(t.mastery * 100)}%` }"
                      ></div>
                    </div>
                    <span class="target-meta num-tabular">
                      掌握 {{ Math.round(t.mastery * 100) }}% · 杠杆 {{ t.leverageScore }}
                    </span>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div class="paper-card panel-card">
            <div class="panel-head">
              <div>
                <h3 class="panel-title">错因基因分布（Error DNA）</h3>
                <p class="panel-desc">识别高频失分模式，避免盲目刷题重复踩坑</p>
              </div>
            </div>
            <div v-if="profile.errorDna.length" class="dna-list">
              <div v-for="e in profile.errorDna" :key="e.type" class="dna-row">
                <div class="dna-meta">
                  <span class="dna-name">{{ e.type }}</span>
                  <span class="dna-val num-tabular">{{ e.count }} 题（{{ e.ratio }}%）</span>
                </div>
                <div class="bar-track">
                  <div class="bar-fill bar-fill--dna" :style="{ width: `${Math.max(6, e.ratio)}%` }"></div>
                </div>
              </div>
            </div>
            <div v-else class="empty-note">当前学科视角暂无错题记录，表现非常稳健。</div>
          </div>
        </div>
      </section>

      <!-- 三、跨学科能力横向对比矩阵 -->
      <section v-if="profile.subjectMatrix?.length" class="paper-card panel-card matrix-section">
        <div class="panel-head">
          <div>
            <h3 class="panel-title">跨学科能力横向对比矩阵</h3>
            <p class="panel-desc">点击任意学科行即可立即切换全局研学视角</p>
          </div>
        </div>
        <div class="matrix-table-wrap">
          <table class="matrix-table num-tabular">
            <thead>
              <tr>
                <th>学科</th>
                <th>已析试卷</th>
                <th>题目 / 错题</th>
                <th>平均掌握度</th>
                <th>待复习</th>
                <th>头号薄弱靶点</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in profile.subjectMatrix"
                :key="row.subject"
                :class="{ active: subjectStore.activeSubject === row.subject }"
                @click="subjectStore.setActiveSubject(row.subject)"
              >
                <td><strong>{{ row.subjectName }}</strong></td>
                <td>{{ row.taskCount }} 份</td>
                <td>{{ row.questionCount }} 题 / <span class="red-txt">{{ row.wrongCount }} 错</span></td>
                <td>
                  <div class="mini-bar-cell">
                    <div class="bar-track" style="max-width: 110px">
                      <div
                        class="bar-fill"
                        :class="{ 'bar-fill--weak': row.avgMastery < 0.55, 'bar-fill--mid': row.avgMastery >= 0.55 && row.avgMastery < 0.75 }"
                        :style="{ width: `${Math.round(row.avgMastery * 100)}%` }"
                      ></div>
                    </div>
                    <span>{{ Math.round(row.avgMastery * 100) }}%</span>
                  </div>
                </td>
                <td>{{ row.dueReviewCount }} 题</td>
                <td><span class="kp-chip">{{ row.topWeakKp }}</span></td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <!-- 四、持久化 7 日个性化提分攻坚处方 -->
      <section class="paper-card panel-card plan-section">
        <div class="panel-head">
          <div>
            <h3 class="panel-title">7 日个性化研学攻坚处方（持久化打卡）</h3>
            <p class="panel-desc">点击卡片实时记录打卡状态至数据库，形成周度闭环</p>
          </div>
          <span class="plan-progress num-tabular">
            已完成 {{ completedCount }} / 7 天 · 连续 {{ streakDays }} 天
          </span>
        </div>

        <div class="plan-grid">
          <button
            v-for="item in profile.studyPlan"
            :key="item.day"
            type="button"
            class="plan-card"
            :class="{ done: checkedDays[item.day] }"
            @click="toggleDay(item.day)"
          >
            <div class="plan-card__head">
              <span class="plan-day num-tabular">{{ item.day }}</span>
              <span class="plan-min num-tabular">{{ item.estMinutes }} min</span>
            </div>
            <div class="plan-focus">{{ item.focus }}</div>
            <p class="plan-action">{{ item.action }}</p>
            <div class="plan-foot">
              <span class="plan-kp">{{ item.targetKp }}</span>
              <CheckCircle2 :size="14" class="plan-check" />
            </div>
          </button>
        </div>
      </section>

      <!-- 五、Obsidian 第二大脑双向知识库工作室（目录树 / 星图预演 / 双向同步与批注回流） -->
      <section v-if="vault" class="paper-card studio-section">
        <div class="studio-head">
          <div>
            <div class="studio-eyebrow">
              <FolderTree :size="13" />OBSIDIAN SECOND BRAIN VAULT STUDIO · 知阅 ↔ OBSIDIAN 真双向闭环
            </div>
            <h3 class="panel-title">Obsidian 双链知识库与星图工作室</h3>
            <p class="panel-desc">
              支持导出标准双链 ZIP、本地受控目录无损增量同步、Graph View 双链星图预演，以及把用户在 Obsidian 写的个人批注反向回流落库。
            </p>
          </div>
          <div class="studio-actions">
            <div class="studio-mode-tabs">
              <button type="button" :class="{ active: studioTab === 'tree' }" @click="studioTab = 'tree'">
                <FileText :size="13" />双链笔记预览
              </button>
              <button type="button" :class="{ active: studioTab === 'graph' }" @click="studioTab = 'graph'">
                <Network :size="13" />双链星图预演
              </button>
              <button type="button" :class="{ active: studioTab === 'sync' }" @click="studioTab = 'sync'">
                <FolderSync :size="13" />双向同步与回流 ({{ userNotes.length }})
              </button>
            </div>
            <el-button size="small" type="primary" :loading="downloading" @click="handleDownloadVault">
              <Download :size="13" style="margin-right: 5px" />下载 .zip
            </el-button>
          </div>
        </div>

        <!-- Studio Tab 1: 双链目录树 & 可跳转预览 -->
        <div v-if="studioTab === 'tree'" class="studio-split">
          <aside class="vault-tree">
            <div v-for="[folder, list] in groupedFiles" :key="folder" class="tree-group">
              <div class="tree-folder">{{ folder }} ({{ list.length }})</div>
              <button
                v-for="f in list"
                :key="f.path"
                type="button"
                class="tree-file"
                :class="{ active: activeFile?.path === f.path }"
                @click="selectedPath = f.path"
              >
                <FileText :size="13" />
                <span class="tree-file__name">{{ f.title }}.md</span>
              </button>
            </div>
          </aside>

          <div v-if="activeFile" class="vault-preview">
            <div class="preview-bar">
              <span class="preview-path">{{ activeFile.path }}</span>
              <div class="preview-tags">
                <span v-for="t in activeFile.tags" :key="t" class="tag-chip">#{{ t }}</span>
              </div>
            </div>
            <div class="preview-body">
              <div v-for="(segs, lIdx) in renderedLines" :key="lIdx" class="md-line">
                <template v-for="(seg, sIdx) in segs" :key="sIdx">
                  <button
                    v-if="seg.type === 'wikilink'"
                    type="button"
                    class="wikilink-pill"
                    @click="jumpToWikilink(seg.value)"
                  >
                    [[{{ seg.value }}]]
                  </button>
                  <span v-else>{{ seg.value }}</span>
                </template>
              </div>
            </div>
          </div>
        </div>

        <!-- Studio Tab 2: Obsidian 双链星图 Graph View 实景预演 -->
        <div v-else-if="studioTab === 'graph'" class="graph-pane">
          <div class="graph-banner num-tabular">
            <span>
              <Link2 :size="13" />当前星图包含 <strong>{{ vaultGraph?.stats.nodeCount ?? 0 }}</strong> 个原子节点、
              <strong>{{ vaultGraph?.stats.edgeCount ?? 0 }}</strong> 条双链与先修关系边（支持拖拽缩放，点击任意节点打开原文）
            </span>
          </div>
          <div ref="graphEl" class="obsidian-graph-canvas"></div>
        </div>

        <!-- Studio Tab 3: 本地受控 Vault 增量同步 + 用户批注反向回流 -->
        <div v-else class="sync-grid">
          <div class="sync-card">
            <h4 class="sync-title">1. 本地受控 Vault 无损增量同步</h4>
            <p class="sync-desc">
              写入服务端隔离目录，已存在笔记自动提取并 100% 无损保留
              <code>&lt;!-- zhiyue:user-notes-start --&gt;</code> 区间内的个人手写思考。
            </p>
            <div class="sync-input-row">
              <input v-model="vaultDirName" type="text" class="sync-input" placeholder="Vault 目录名（如 ZhiYue-Vault）" />
              <el-button type="primary" size="small" :loading="syncingLocal" @click="handleLocalSync">
                <FolderSync :size="13" style="margin-right: 4px" />增量同步
              </el-button>
            </div>
            <div v-if="syncResult" class="sync-stats num-tabular">
              <div><strong>同步路径：</strong><code>{{ syncResult.vaultPath }}</code></div>
              <div class="sync-badges">
                <span class="s-badge">新建 {{ syncResult.created }}</span>
                <span class="s-badge">更新 {{ syncResult.updated }}</span>
                <span class="s-badge s-badge--jade">无损保留批注 {{ syncResult.preservedUserNotes }}</span>
                <span class="s-badge">共 {{ syncResult.totalFiles }} 篇</span>
              </div>
            </div>

            <div class="sync-divider"></div>
            <h4 class="sync-title">2. 从 Obsidian 反向回流个人复盘批注</h4>
            <p class="sync-desc">
              上传你在 Obsidian 里编辑过的 <code>.md</code> 笔记，或直接补写复盘感悟；系统自动提取批注落库，下次导出自动回填！
            </p>
            <div class="backflow-form">
              <div class="backflow-row">
                <select v-model="noteDraftKey" class="sync-select">
                  <option v-for="f in vault.files" :key="f.path" :value="f.path">{{ f.path }}</option>
                </select>
                <label class="upload-md-btn">
                  <Upload :size="12" />导入 .md 文件
                  <input type="file" accept=".md,.markdown,text/markdown" style="display: none" @change="handleUploadMdFile" />
                </label>
              </div>
              <textarea
                v-model="noteDraftText"
                rows="3"
                class="sync-textarea"
                placeholder="写下你的避坑口诀或复盘总结（将写入 zhiyue:user-notes-start 保留区并反向同步至数据库）..."
              ></textarea>
              <el-button size="small" type="primary" :loading="importingNotes" @click="handleSaveBackNote">
                保存批注并双向同步
              </el-button>
            </div>
          </div>

          <div class="sync-card">
            <h4 class="sync-title">已反向回流归档的个人复盘笔记（{{ userNotes.length }}）</h4>
            <p class="sync-desc">所有笔记受租户隔离保护，导出 ZIP 或增量同步时自动合入对应 Obsidian 卡片。</p>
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
            <div v-else class="empty-note">
              暂未导入个人 Obsidian 批注。在左侧写一句复盘总结或上传一个编辑过的 .md 即可体验真双向知识回流。
            </div>
          </div>
        </div>
      </section>
    </template>

    <AdaptiveQuizDrawer
      v-model="quizOpen"
      :subject="subjectStore.activeSubject"
      @completed="loadAll"
    />

    <PracticeSheetDrawer v-model="sheetOpen" :subject="subjectStore.activeSubject" />
  </div>
</template>

<style scoped>
.header-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.hero-card {
  display: grid;
  grid-template-columns: minmax(0, 1.45fr) minmax(300px, 1fr);
  gap: 20px;
  padding: 22px 24px;
  margin-bottom: 18px;
}

.archetype-badge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 10px;
  border-radius: 999px;
  background: var(--brand-indigo-soft);
  color: var(--accent-indigo);
  font-size: 11.5px;
  font-weight: 600;
  margin-bottom: 10px;
}

.model-tag {
  font-family: var(--font-mono);
  font-size: 10.5px;
  padding: 0 6px;
  border-radius: 4px;
  background: rgba(79, 70, 229, 0.12);
}

.hero-title-row {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.archetype-title {
  margin: 0;
  font-size: 22px;
  font-weight: 700;
  color: var(--ink-primary);
  letter-spacing: -0.02em;
}

.readiness-pill {
  padding: 3px 10px;
  border-radius: 6px;
  background: var(--bg-surface-muted);
  border: 1px solid var(--border-hairline);
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-secondary);
}

.archetype-tagline {
  margin: 8px 0 12px;
  font-size: 13.5px;
  color: var(--ink-secondary);
  line-height: 1.6;
}

.advice-strip {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 10px 12px;
  border-radius: var(--radius-md);
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  font-size: 13px;
  color: var(--ink-primary);
  line-height: 1.55;
}

.advice-strip__icon {
  flex-shrink: 0;
  margin-top: 2px;
  color: var(--accent-indigo);
}

.structured-insights {
  margin-top: 12px;
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}

.s-insight {
  padding: 9px 10px;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
}

.s-insight__head {
  display: flex;
  align-items: center;
  gap: 5px;
  flex-wrap: wrap;
  font-size: 12px;
  color: var(--ink-primary);
  margin-bottom: 4px;
}

.s-evidence {
  font-size: 10.5px;
  color: var(--accent-indigo);
  background: var(--brand-indigo-soft);
  padding: 1px 6px;
  border-radius: 4px;
}

.s-insight__detail {
  margin: 0;
  font-size: 11.8px;
  color: var(--ink-muted);
  line-height: 1.5;
}

.insights-list {
  margin-top: 12px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.insight-item {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  font-size: 12.5px;
  color: var(--ink-muted);
}

.insight-icon {
  flex-shrink: 0;
  color: var(--accent-indigo);
}

.hero-right {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.hero-stats {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.stat-box {
  padding: 11px 13px;
  border-radius: var(--radius-md);
  background: var(--bg-canvas);
  border: 1px solid var(--border-hairline);
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.stat-label {
  font-size: 11.5px;
  color: var(--ink-muted);
}

.stat-value {
  font-size: 19px;
  font-weight: 700;
  color: var(--ink-primary);
}

.stat-sub {
  font-size: 11.5px;
  color: var(--ink-subtle);
}

.rhythm-card {
  padding: 10px 12px;
  border-radius: var(--radius-md);
  border: 1px solid var(--jade-border);
  background: var(--jade-soft);
}

.rhythm-label {
  font-size: 11px;
  font-weight: 700;
  color: var(--jade);
}

.rhythm-text {
  margin: 3px 0 0;
  font-size: 12px;
  color: var(--ink-secondary);
  line-height: 1.5;
}

.analytics-grid {
  display: grid;
  grid-template-columns: minmax(320px, 0.95fr) minmax(0, 1.25fr);
  gap: 18px;
  margin-bottom: 18px;
}

.right-stack {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.panel-card {
  padding: 18px 20px;
}

.panel-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
}

.head-links {
  display: flex;
  align-items: center;
  gap: 12px;
}

.panel-title {
  margin: 0;
  font-size: 15px;
  font-weight: 650;
  color: var(--ink-primary);
}

.panel-desc {
  margin: 4px 0 0;
  font-size: 12px;
  color: var(--ink-muted);
}

.radar-canvas {
  width: 100%;
  height: 245px;
}

.dim-legend {
  display: flex;
  flex-direction: column;
  gap: 7px;
  margin-top: 8px;
  padding-top: 10px;
  border-top: 1px solid var(--border-hairline);
}

.dim-row__top {
  display: flex;
  justify-content: space-between;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-primary);
}

.dim-score {
  color: var(--accent-indigo);
}

.dim-basis {
  font-size: 11.5px;
  color: var(--ink-muted);
}

.link-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  border: none;
  background: transparent;
  color: var(--accent-indigo);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
}

.target-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.target-row {
  display: flex;
  align-items: flex-start;
  gap: 10px;
}

.target-rank {
  width: 24px;
  height: 24px;
  border-radius: 6px;
  background: var(--bg-surface-muted);
  color: var(--ink-secondary);
  font-size: 11.5px;
  font-weight: 700;
  display: grid;
  place-items: center;
  flex-shrink: 0;
}

.target-body {
  flex: 1;
  min-width: 0;
}

.target-head {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 5px;
}

.target-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-primary);
}

.target-code {
  font-size: 11px;
  font-family: var(--font-mono);
  color: var(--ink-muted);
}

.unlock-tag {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 1px 7px;
  border-radius: 999px;
  background: var(--brand-indigo-soft);
  color: var(--accent-indigo);
  font-size: 11px;
  font-weight: 600;
}

.target-bar-row {
  display: flex;
  align-items: center;
  gap: 10px;
}

.bar-track {
  flex: 1;
  height: 6px;
  border-radius: 999px;
  background: var(--bg-surface-inset);
  overflow: hidden;
}

.bar-fill {
  height: 100%;
  border-radius: 999px;
  background: var(--jade);
}

.bar-fill--weak {
  background: var(--vermilion);
}

.bar-fill--mid {
  background: var(--amber);
}

.bar-fill--dna {
  background: var(--brand-indigo);
}

.target-meta {
  font-size: 11.5px;
  color: var(--ink-muted);
  white-space: nowrap;
}

.dna-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.dna-meta {
  display: flex;
  justify-content: space-between;
  font-size: 12.5px;
  margin-bottom: 4px;
}

.dna-name {
  font-weight: 600;
  color: var(--ink-primary);
}

.dna-val {
  color: var(--ink-muted);
}

.matrix-section,
.plan-section {
  margin-bottom: 18px;
}

.matrix-table-wrap {
  overflow-x: auto;
}

.matrix-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12.8px;
}

.matrix-table th,
.matrix-table td {
  padding: 10px 12px;
  border-bottom: 1px solid var(--border-hairline);
  text-align: left;
}

.matrix-table th {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-muted);
  background: var(--bg-canvas);
}

.matrix-table tbody tr {
  cursor: pointer;
}

.matrix-table tbody tr:hover {
  background: var(--bg-canvas);
}

.matrix-table tbody tr.active {
  background: var(--brand-indigo-soft);
}

.mini-bar-cell {
  display: flex;
  align-items: center;
  gap: 8px;
}

.red-txt {
  color: var(--vermilion);
  font-weight: 600;
}

.kp-chip {
  font-size: 11.5px;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--bg-surface-muted);
  color: var(--ink-secondary);
}

.plan-progress {
  font-size: 12px;
  font-weight: 600;
  color: var(--jade);
  background: var(--jade-soft);
  border: 1px solid var(--jade-border);
  padding: 3px 10px;
  border-radius: 999px;
}

.plan-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 10px;
}

.plan-card {
  text-align: left;
  padding: 12px 13px;
  border-radius: var(--radius-md);
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.plan-card:hover {
  border-color: var(--border-strong);
  background: var(--bg-surface);
}

.plan-card.done {
  border-color: var(--jade-border);
  background: var(--jade-soft);
}

.plan-card__head {
  display: flex;
  justify-content: space-between;
  font-size: 11px;
  font-weight: 700;
  color: var(--ink-muted);
}

.plan-focus {
  font-size: 12.5px;
  font-weight: 650;
  color: var(--ink-primary);
}

.plan-action {
  margin: 0;
  font-size: 12px;
  color: var(--ink-secondary);
  line-height: 1.5;
  flex: 1;
}

.plan-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-top: 6px;
  border-top: 1px dashed var(--border-hairline);
  font-size: 11px;
  color: var(--ink-muted);
}

.plan-check {
  color: var(--ink-subtle);
}

.plan-card.done .plan-check {
  color: var(--jade);
}

.studio-section {
  padding: 20px 22px;
}

.studio-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  margin-bottom: 16px;
}

.studio-eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: var(--accent-indigo);
  margin-bottom: 4px;
}

.studio-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.studio-mode-tabs {
  display: inline-flex;
  padding: 3px;
  border-radius: 8px;
  background: var(--bg-surface-muted);
  border: 1px solid var(--border-hairline);
}

.studio-mode-tabs button {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  border: none;
  background: transparent;
  padding: 5px 10px;
  border-radius: 6px;
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-muted);
  cursor: pointer;
}

.studio-mode-tabs button.active {
  background: var(--bg-surface);
  color: var(--ink-primary);
  box-shadow: var(--shadow-xs);
}

.studio-split {
  display: grid;
  grid-template-columns: 270px minmax(0, 1fr);
  border: 1px solid var(--border-hairline);
  border-radius: var(--radius-md);
  overflow: hidden;
  min-height: 390px;
}

.vault-tree {
  background: var(--bg-canvas);
  border-right: 1px solid var(--border-hairline);
  padding: 12px 10px;
  overflow-y: auto;
  max-height: 460px;
}

.tree-group {
  margin-bottom: 12px;
}

.tree-folder {
  font-size: 11px;
  font-weight: 700;
  color: var(--ink-muted);
  padding: 2px 8px 6px;
}

.tree-file {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 6px 8px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: var(--ink-secondary);
  font-size: 12px;
  text-align: left;
  cursor: pointer;
}

.tree-file:hover {
  background: var(--bg-sidebar-hover);
}

.tree-file.active {
  background: var(--bg-surface);
  color: var(--ink-primary);
  font-weight: 600;
  box-shadow: var(--shadow-xs);
}

.tree-file__name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.vault-preview {
  display: flex;
  flex-direction: column;
  background: var(--bg-surface);
  min-width: 0;
}

.preview-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 10px 14px;
  border-bottom: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  flex-wrap: wrap;
}

.preview-path {
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-primary);
}

.preview-tags {
  display: flex;
  gap: 5px;
  flex-wrap: wrap;
}

.tag-chip {
  font-size: 11px;
  font-family: var(--font-mono);
  padding: 1px 7px;
  border-radius: 999px;
  background: var(--bg-surface-muted);
  color: var(--ink-secondary);
}

.preview-body {
  padding: 14px 16px;
  font-family: var(--font-mono);
  font-size: 12.2px;
  line-height: 1.65;
  color: var(--ink-secondary);
  overflow: auto;
  max-height: 410px;
}

.md-line {
  white-space: pre-wrap;
  word-break: break-word;
  min-height: 1.4em;
}

.wikilink-pill {
  display: inline;
  padding: 0 5px;
  margin: 0 1px;
  border: 1px solid var(--accent-indigo-border);
  border-radius: 4px;
  background: var(--brand-indigo-soft);
  color: var(--accent-indigo);
  font-family: var(--font-mono);
  font-size: 11.8px;
  font-weight: 600;
  cursor: pointer;
}

.graph-pane {
  border: 1px solid var(--border-hairline);
  border-radius: var(--radius-md);
  overflow: hidden;
  background: var(--bg-surface);
}

.graph-banner {
  padding: 10px 14px;
  border-bottom: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
  font-size: 12.2px;
  color: var(--ink-secondary);
}

.graph-banner span {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.obsidian-graph-canvas {
  width: 100%;
  height: 420px;
}

.sync-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.sync-card {
  padding: 16px 18px;
  border-radius: var(--radius-md);
  border: 1px solid var(--border-hairline);
  background: var(--bg-canvas);
}

.sync-title {
  margin: 0 0 6px;
  font-size: 13.5px;
  font-weight: 650;
  color: var(--ink-primary);
}

.sync-desc {
  margin: 0 0 10px;
  font-size: 12px;
  color: var(--ink-muted);
  line-height: 1.55;
}

.sync-input-row,
.backflow-row {
  display: flex;
  gap: 8px;
  align-items: center;
}

.sync-input,
.sync-select {
  flex: 1;
  min-width: 0;
  height: 32px;
  padding: 0 10px;
  border-radius: 6px;
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  font-size: 12.5px;
  color: var(--ink-primary);
}

.sync-stats {
  margin-top: 10px;
  padding: 10px 12px;
  border-radius: 6px;
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  font-size: 12px;
}

.sync-badges {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
  margin-top: 6px;
}

.s-badge {
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--bg-surface-muted);
  font-size: 11.5px;
  font-weight: 600;
}

.s-badge--jade {
  background: var(--jade-soft);
  color: var(--jade);
}

.sync-divider {
  height: 1px;
  background: var(--border-hairline);
  margin: 14px 0;
}

.backflow-form {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.upload-md-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 0 10px;
  height: 32px;
  border-radius: 6px;
  border: 1px solid var(--border-strong);
  background: var(--bg-surface);
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-secondary);
  cursor: pointer;
  white-space: nowrap;
}

.sync-textarea {
  width: 100%;
  border-radius: 6px;
  border: 1px solid var(--border-strong);
  padding: 8px 10px;
  font-family: var(--font-sans);
  font-size: 12.5px;
  background: var(--bg-surface);
  color: var(--ink-primary);
  resize: vertical;
}

.notes-feed {
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: 360px;
  overflow-y: auto;
}

.note-item {
  padding: 10px 12px;
  border-radius: 6px;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
}

.note-item__head {
  display: flex;
  justify-content: space-between;
  font-size: 12.5px;
  color: var(--ink-primary);
}

.note-src {
  font-size: 11px;
  font-family: var(--font-mono);
  color: var(--accent-indigo);
}

.note-item__path {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-muted);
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

@media (max-width: 1080px) {
  .hero-card,
  .analytics-grid,
  .studio-split,
  .sync-grid,
  .structured-insights {
    grid-template-columns: 1fr;
  }
  .vault-tree {
    border-right: none;
    border-bottom: 1px solid var(--border-hairline);
    max-height: 220px;
  }
}
</style>

<script setup lang="ts">
import { computed, nextTick, onActivated, onBeforeUnmount, onDeactivated, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { toast } from 'vue-sonner'
import {
  AlertTriangle,
  ArrowRight,
  Camera,
  CheckCircle2,
  Cpu,
  Crosshair,
  Eye,
  EyeOff,
  FileCheck2,
  FileUp,
  Images,
  Layers,
  Loader2,
  NotebookPen,
  RefreshCw,
  ScanLine,
  ShieldCheck,
  Sparkles,
  Zap
} from 'lucide-vue-next'
import { api } from '@/api/client'
import type { ParseTaskItem, TaskStatus } from '@/types/domain'
import { buildDemoMathPaperFile } from '@/utils/samplePaperFile'
import { compressImageForUpload } from '@/utils/imageCompress'
import { formatTaskStatus } from '@/utils/displayLabels'
import { useSubjectStore } from '@/stores/subject'
import { useAuthStore } from '@/stores/auth'
import { releaseViewport, useViewport } from '@/composables/useViewport'
import { useMagnetic, useScramble } from '@/composables/useMotion'
import BorderBeam from '@/components/motion/BorderBeam.vue'
import DotGridLoader from '@/components/motion/DotGridLoader.vue'
import DotWorkingIndicator from '@/components/motion/DotWorkingIndicator.vue'
import OpticalClickSpark from '@/components/motion/OpticalClickSpark.vue'
import ThinkingOrb from '@/components/motion/ThinkingOrb.vue'
import TransferGlowOverlay from '@/components/motion/TransferGlowOverlay.vue'

const router = useRouter()
const subjectStore = useSubjectStore()
const { isMobile } = useViewport()

const selectedFile = ref<File | null>(null)
const dropzoneHover = ref(false)
const uploadedInfo = ref<{ fileId: number; pageCount: number; fileName: string } | null>(null)
const pageRange = ref('1-1')
const parseMode = ref<'fast' | 'precise'>('precise')
const subject = ref(subjectStore.activeSubject === 'all' ? 'college_math' : subjectStore.activeSubject)

watch(
  () => subjectStore.activeSubject,
  (next) => {
    if (next && next !== 'all') {
      subject.value = next
    }
  }
)
const uploading = ref(false)
const retrying = ref(false)
const submitGlowOpen = ref(false)
const activeTask = ref<ParseTaskItem | null>(null)
const statusCardRef = ref<HTMLElement | null>(null)
/* 页面被 KeepAlive 缓存时暂停纯装饰动画（画面定格，动效本身不删） */
const pageActive = ref(true)
let pollTimer: number | null = null
let replayTimer: number | null = null
let consecutivePollErrors = 0

/* 移动端拍照 / 相册入口：capture="environment" 直接调起后置摄像头 */
const cameraInput = ref<HTMLInputElement | null>(null)
const galleryInput = ref<HTMLInputElement | null>(null)
const previewUrl = ref<string | null>(null)
const showPrivacyPreview = ref(false)
const lightboxCursor = ref({ x: 0.5, y: 0.5, px: 0, py: 0, inside: false })
const startBtnRef = ref<HTMLElement | null>(null)
useMagnetic(() => startBtnRef.value, 0.14)

const isProcessing = computed(() =>
  Boolean(activeTask.value && !['SUCCEEDED', 'FAILED', 'PARTIAL'].includes(activeTask.value.status))
)
const decodedTitle = useScramble(() => '上传试卷与智能解析', 600)

function onLightboxMove(e: PointerEvent) {
  const el = e.currentTarget as HTMLElement | null
  if (!el) return
  const r = el.getBoundingClientRect()
  if (!r.width || !r.height) return
  const nx = Math.max(0, Math.min(1, (e.clientX - r.left) / r.width))
  const ny = Math.max(0, Math.min(1, (e.clientY - r.top) / r.height))
  lightboxCursor.value = { x: nx, y: ny, px: nx * r.width, py: ny * r.height, inside: true }
}

function onLightboxLeave() {
  lightboxCursor.value = { ...lightboxCursor.value, inside: false }
}

function releasePreview() {
  if (previewUrl.value) {
    URL.revokeObjectURL(previewUrl.value)
    previewUrl.value = null
  }
}

const pipelineStages: Array<{ status: TaskStatus; title: string; desc: string }> = [
  { status: 'CREATED', title: '文件校验', desc: '完成图像格式校验、隐私位置剥离与安全建单' },
  { status: 'QUEUED', title: '任务入队', desc: '解析任务已完成签名入队，等待视觉识别引擎处理' },
  { status: 'PARSING', title: '视觉脱敏与结构化', desc: '自动透视矫正、页眉脱敏遮罩、双栏切题与红笔批改识别' },
  { status: 'RETRIEVING', title: '知识卡片召回', desc: '结合题目考点在分片学科知识库中精准召回课标与定理依据' },
  { status: 'GENERATING', title: '双校验归因', desc: '生成错因分析与 3 道巩固变式，并完成引用闭合与支撑度校验' },
  { status: 'SUCCEEDED', title: '档案就绪', desc: '掌握度快照与错题记忆复习队列已同步更新' }
]

const stageOrder: Record<TaskStatus, number> = {
  CREATED: 0,
  QUEUED: 1,
  PARSING: 2,
  RETRIEVING: 3,
  GENERATING: 4,
  SUCCEEDED: 5,
  PARTIAL: 4,
  FAILED: 2
}

const currentStageIndex = computed(() => (activeTask.value ? stageOrder[activeTask.value.status] ?? 0 : -1))

const auth = useAuthStore()
const ACTIVE_UPLOAD_TASK_PREFIX = 'zhiyue_active_upload_task_id'

function activeUploadTaskKey(): string {
  const mode = auth.demoMode ? 'demo' : 'live'
  const uid = auth.profile?.userId ?? 'anon'
  return `${ACTIVE_UPLOAD_TASK_PREFIX}_${mode}_${uid}`
}

function validatePageRange(raw: string): string | null {
  const normalized = raw
    .trim()
    .replace(/[—–－]/g, '-')
    .replace(/，/g, ',')
  if (!normalized) return null
  if (!/^\d{1,2}(\s*-\s*\d{1,2})?(\s*,\s*\d{1,2}(\s*-\s*\d{1,2})?)*$/.test(normalized)) {
    return '页码范围格式无效，请输入如 1-2 或 1,3（1–50 页）'
  }
  for (const part of normalized.split(',')) {
    const nums = part.split('-').map((s) => Number(s.trim()))
    const start = nums[0]
    const end = nums.length > 1 ? nums[1] : start
    if (!Number.isInteger(start) || !Number.isInteger(end) || start < 1 || end > 50 || start > end) {
      return `页码范围「${part.trim()}」无效，需满足 1 ≤ 起始页 ≤ 结束页 ≤ 50`
    }
  }
  return null
}

const pageRangeError = computed(() => validatePageRange(pageRange.value))

function saveActiveUploadTaskId(id: number | null) {
  if (typeof sessionStorage === 'undefined') return
  const key = activeUploadTaskKey()
  if (id == null) sessionStorage.removeItem(key)
  else sessionStorage.setItem(key, String(id))
}

async function restoreActiveTaskIfAny() {
  if (typeof sessionStorage === 'undefined' || activeTask.value) return
  const saved = Number(sessionStorage.getItem(activeUploadTaskKey()) || '')
  if (!Number.isFinite(saved) || saved <= 0) return
  try {
    const t = await api.getTask(saved)
    activeTask.value = t
    if (['SUCCEEDED', 'FAILED', 'PARTIAL'].includes(t.status)) {
      saveActiveUploadTaskId(null)
    } else {
      startPolling()
    }
  } catch {
    saveActiveUploadTaskId(null)
  }
}

const ALLOWED_EXT_RE = /\.(jpe?g|png|pdf)$/i

async function handleSelectedFile(raw: File) {
  const isImageOrPdf =
    raw.type === 'image/jpeg' ||
    raw.type === 'image/png' ||
    raw.type === 'application/pdf' ||
    ALLOWED_EXT_RE.test(raw.name)
  if (!isImageOrPdf) {
    toast.warning('仅支持 JPG / PNG / PDF 格式文件')
    return
  }
  if (raw.size > 20 * 1024 * 1024) {
    toast.error('文件体积超过 20 MB 限制')
    return
  }
  const compressed = await compressImageForUpload(raw)
  const f = compressed.file
  selectedFile.value = f
  uploadedInfo.value = null
  saveActiveUploadTaskId(null)
  releasePreview()
  if (f.type.startsWith('image/')) {
    previewUrl.value = URL.createObjectURL(f)
    pageRange.value = '1-1'
  } else if (f.type === 'application/pdf' || /\.pdf$/i.test(f.name)) {
    if (pageRange.value === '1-1') pageRange.value = '1-4'
  }
  if (compressed.compressed) {
    toast.info(
      `已压缩至 ${Math.max(1, Math.round(compressed.finalBytes / 1024))} KB（原 ${(compressed.originalBytes / 1024 / 1024).toFixed(1)} MB），识别精度无损`
    )
  }
}

async function onFileChange(e: Event) {
  const input = e.target as HTMLInputElement
  const raw = input.files?.[0]
  if (!raw) return
  try {
    await handleSelectedFile(raw)
  } finally {
    input.value = ''
  }
}

async function onDrop(e: DragEvent) {
  dropzoneHover.value = false
  const raw = e.dataTransfer?.files?.[0]
  if (!raw) return
  await handleSelectedFile(raw)
}

async function loadDemoSample() {
  releasePreview()
  selectedFile.value = await buildDemoMathPaperFile(subject.value)
  previewUrl.value = URL.createObjectURL(selectedFile.value)
  pageRange.value = '1-1'
  const label = subjectStore.getSubjectName(subject.value)
  toast.info(`已载入「${label}」合法 PNG 双栏模拟卷（含页眉姓名区与红笔标记），支持离线与实时后端校验`)
}

function stopPolling() {
  if (pollTimer !== null) {
    window.clearInterval(pollTimer)
    pollTimer = null
  }
  if (replayTimer !== null) {
    window.clearTimeout(replayTimer)
    replayTimer = null
  }
}

/** 命中同图幂等缓存时，按真实六阶段平滑推进约 9.8 秒，避免进度条瞬间跳满。 */
function playCachedCompletion(finalTask: ParseTaskItem) {
  stopPolling()
  const steps: Array<{ delay: number; status: TaskStatus; stage: string; progress: number }> = [
    { delay: 0, status: 'CREATED', stage: '文件校验', progress: 12 },
    { delay: 1600, status: 'QUEUED', stage: '任务入队', progress: 26 },
    { delay: 3400, status: 'PARSING', stage: '视觉脱敏与结构化', progress: 52 },
    { delay: 5400, status: 'RETRIEVING', stage: '知识卡片召回', progress: 74 },
    { delay: 7600, status: 'GENERATING', stage: '双校验归因', progress: 91 }
  ]
  const runStep = (idx: number) => {
    if (idx < steps.length) {
      const s = steps[idx]
      activeTask.value = { ...finalTask, status: s.status, stage: s.stage, progress: s.progress }
      const nextDelay = idx + 1 < steps.length ? steps[idx + 1].delay - s.delay : 9800 - s.delay
      replayTimer = window.setTimeout(() => runStep(idx + 1), nextDelay)
    } else {
      replayTimer = null
      activeTask.value = finalTask
      saveActiveUploadTaskId(null)
      toast.success(`任务 ${finalTask.taskNo} 解析完成，可进入归因工作台`)
    }
  }
  runStep(0)
}

function startPolling() {
  stopPolling()
  if (!activeTask.value) return
  if (['SUCCEEDED', 'FAILED', 'PARTIAL'].includes(activeTask.value.status)) return
  consecutivePollErrors = 0
  pollTimer = window.setInterval(async () => {
    if (!activeTask.value) return
    try {
      const latest = await api.getTask(activeTask.value.id)
      consecutivePollErrors = 0
      /* 只有状态/阶段/进度真的变了才替换整个任务对象：
         每秒整体替换会触发整页响应式更新（含原卷预览与大 canvas），
         而解析期间这些字段多数时候并没有变化。 */
      const current = activeTask.value
      const unchanged =
        latest.status === current.status &&
        latest.stage === current.stage &&
        latest.progress === current.progress &&
        latest.finishedAt === current.finishedAt &&
        latest.errorMsg === current.errorMsg
      if (!unchanged) activeTask.value = latest
      if (latest.status === 'SUCCEEDED' || latest.status === 'FAILED' || latest.status === 'PARTIAL') {
        stopPolling()
        saveActiveUploadTaskId(null)
        if (latest.status === 'SUCCEEDED') {
          toast.success(`任务 ${latest.taskNo} 解析完成，可进入归因工作台`)
        } else if (latest.status === 'PARTIAL') {
          toast.warning(`任务 ${latest.taskNo} 部分完成，可进入工作台查看或重试`)
        } else {
          toast.error(latest.errorMsg || `任务 ${latest.taskNo} 解析失败，请稍后重试`)
        }
      }
    } catch {
      consecutivePollErrors += 1
      if (consecutivePollErrors >= 5) {
        stopPolling()
        toast.error('解析进度查询连续失败，请前往历史台账查看状态')
      }
    }
  }, 1500)
}

async function retryActiveTask() {
  if (!activeTask.value) return
  retrying.value = true
  try {
    const retried = await api.retryTask(activeTask.value.id)
    activeTask.value = {
      ...activeTask.value,
      status: retried?.status || 'QUEUED',
      stage: retried?.stage || 'QUEUED',
      progress: retried?.progress ?? 5,
      errorMsg: null
    }
    toast.success(`已重新投递任务 ${activeTask.value.taskNo}`)
    saveActiveUploadTaskId(activeTask.value.id)
    startPolling()
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '重试失败')
  } finally {
    retrying.value = false
  }
}

async function startPipeline() {
  if (!selectedFile.value) {
    toast.warning('请先选择 JPG / PNG / PDF 试卷文件，或载入演示样本')
    return
  }
  const rangeErr = validatePageRange(pageRange.value)
  if (rangeErr) {
    toast.warning(rangeErr)
    return
  }
  uploading.value = true
  stopPolling()
  try {
    const up = await api.uploadFile(selectedFile.value)
    uploadedInfo.value = up
    const cleanRange = pageRange.value
      .trim()
      .replace(/\s+/g, '')
      .replace(/[—–－]/g, '-')
      .replace(/，/g, ',')
    const task = await api.createTask({
      fileId: up.fileId,
      fileName: up.fileName,
      subject: subject.value,
      pageRange: cleanRange || '1-10',
      parseMode: parseMode.value
    })
    if (!isMobile.value) submitGlowOpen.value = true
    toast.success(`任务 ${task.taskNo} 已入队，正在追踪解析流程（共 8 步）`)
    if (!auth.demoMode && task.status === 'SUCCEEDED') {
      playCachedCompletion(task)
    } else {
      activeTask.value = task
      saveActiveUploadTaskId(task.id)
      startPolling()
    }
    if (isMobile.value) {
      await nextTick()
      statusCardRef.value?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
    }
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '任务提交失败')
  } finally {
    uploading.value = false
  }
}

async function handlePasteScreenshot(e: ClipboardEvent) {
  const items = e.clipboardData?.items
  if (!items) return
  for (const item of items) {
    if (!item.type.startsWith('image/')) continue
    const blob = item.getAsFile()
    if (!blob) continue
    e.preventDefault()
    const raw = new File([blob], `clipboard-${Date.now()}.png`, { type: blob.type || 'image/png' })
    await handleSelectedFile(raw)
    if (selectedFile.value) {
      toast.success('已从剪贴板粘贴截图，可直接点击开始解析')
    }
    return
  }
}

onMounted(() => {
  window.addEventListener('paste', handlePasteScreenshot)
  void restoreActiveTaskIfAny()
})

onActivated(() => {
  pageActive.value = true
  window.addEventListener('paste', handlePasteScreenshot)
  startPolling()
})

onDeactivated(() => {
  pageActive.value = false
  window.removeEventListener('paste', handlePasteScreenshot)
  stopPolling()
})

onBeforeUnmount(() => {
  releaseViewport()
  window.removeEventListener('paste', handlePasteScreenshot)
  stopPolling()
  releasePreview()
})
</script>

<template>
  <OpticalClickSpark>
    <div class="page-container is-fill">
      <header v-if="!isMobile" class="page-header optical-frame">
        <div>
          <div class="telemetry-tag">试卷入库 · 异步解析</div>
          <h1 class="page-header__title">{{ decodedTitle }}</h1>
          <p class="page-header__subtitle">
            支持 JPG / PNG / PDF（≤ 20 MB，PDF ≤ 50 页），自动剥离 EXIF 并对页眉姓名与密封线执行 OpenCV 脱敏。
          </p>
        </div>
        <el-button @click="loadDemoSample">
          <Sparkles :size="15" style="margin-right: 6px" />一键载入当前学科演示卷
        </el-button>
      </header>

      <div v-if="auth.demoMode" class="demo-upload-banner" role="status">
        <span>当前处于<strong>离线演示模式</strong>：仅本地模拟解析流程，不会调用云端 AI 识别您拍摄的真实题目。</span>
        <button type="button" class="demo-upload-banner__btn" @click="router.push('/login?force=1')">
          切换真实账号登录
        </button>
      </div>

      <div class="upload-grid">
        <!-- 左侧上传配置与光学看片台 -->
        <section class="paper-card optical-frame config-card">
          <!-- 移动端：蓝晒光学取景框 + 简洁双辅助入口 -->
          <div class="mobile-capture">
            <input
              ref="cameraInput"
              type="file"
              accept="image/*"
              capture="environment"
              class="file-input"
              @change="onFileChange"
            />
            <input
              ref="galleryInput"
              type="file"
              accept="image/*,.pdf,application/pdf"
              class="file-input"
              @change="onFileChange"
            />
            <button
              type="button"
              class="m-viewfinder"
              :class="{ 'has-file': Boolean(selectedFile) }"
              @click="cameraInput?.click()"
            >
              <span class="m-vf-corner m-vf-corner--tl" aria-hidden="true" />
              <span class="m-vf-corner m-vf-corner--tr" aria-hidden="true" />
              <span class="m-vf-corner m-vf-corner--bl" aria-hidden="true" />
              <span class="m-vf-corner m-vf-corner--br" aria-hidden="true" />

              <div class="m-vf-top num-tabular">
                <span>拍卷取景</span>
                <span v-if="selectedFile" class="m-vf-retake">点击重拍</span>
              </div>

              <div v-if="selectedFile" class="m-vf-preview">
                <img v-if="previewUrl" :src="previewUrl" alt="试卷预览" class="m-vf-img" />
                <div v-else class="m-vf-doc">
                  <FileCheck2 :size="28" />
                </div>
                <div class="m-vf-meta">
                  <strong>{{ selectedFile.name }}</strong>
                  <span class="num-tabular">{{ Math.max(1, Math.round(selectedFile.size / 1024)) }} KB · 已就绪</span>
                </div>
              </div>

              <div v-else class="m-vf-empty">
                <span class="m-vf-shutter">
                  <Camera :size="24" />
                </span>
                <strong>拍摄试卷 / 作业</strong>
                <span>后置相机 · 自动矫正与脱敏</span>
              </div>
            </button>

            <div class="m-capture-subrow">
              <button type="button" class="m-sub-capture-btn" @click="galleryInput?.click()">
                <Images :size="16" />
                <span>相册 / PDF</span>
              </button>
              <button
                v-if="isMobile"
                type="button"
                class="m-sub-capture-btn"
                @click="router.push('/knowledge?import=1')"
              >
                <NotebookPen :size="16" />
                <span>拍手写笔记</span>
              </button>
            </div>
          </div>

          <label
            v-if="!isMobile"
            class="dropzone optical-lightbox desktop-only"
            :class="{ filled: Boolean(selectedFile), 'has-preview': Boolean(previewUrl), 'is-scanning': isProcessing }"
            @mouseenter="dropzoneHover = true"
            @mouseleave="dropzoneHover = false; onLightboxLeave()"
            @dragenter.prevent="dropzoneHover = true"
            @dragover.prevent="dropzoneHover = true"
            @dragleave="dropzoneHover = false"
            @drop.prevent="onDrop"
            @pointermove="onLightboxMove"
          >
            <input type="file" accept=".jpg,.jpeg,.png,.pdf" class="file-input" @change="onFileChange" />

            <!-- 暗房取景器顶部遥测条 -->
            <div class="lightbox-top num-tabular">
              <span class="telemetry-tag">
                <Crosshair :size="10" style="display: inline; vertical-align: -1px; margin-right: 4px" />
                {{ previewUrl ? '试卷预览已就绪' : '试卷取景框' }}
              </span>
              <div class="lightbox-top-ops">
                <span v-if="previewUrl && lightboxCursor.inside" class="coord-pill">
                  X {{ lightboxCursor.x.toFixed(2) }} · Y {{ lightboxCursor.y.toFixed(2) }}
                </span>
                <button
                  v-if="previewUrl"
                  type="button"
                  class="privacy-toggle-btn"
                  :class="{ active: showPrivacyPreview }"
                  @click.prevent.stop="showPrivacyPreview = !showPrivacyPreview"
                >
                  <Eye v-if="showPrivacyPreview" :size="11" />
                  <EyeOff v-else :size="11" />
                  <span>{{ showPrivacyPreview ? '脱敏预览已开' : '预览脱敏区' }}</span>
                </button>
              </div>
            </div>

            <!-- 已有图像预览时：光学暗房看片台 -->
            <div v-if="previewUrl && selectedFile" class="lightbox-stage">
              <div class="specimen-frame">
                <img :src="previewUrl" alt="待解析试卷预览" class="specimen-img" draggable="false" />

                <!-- OpenCV 隐私脱敏预览区 -->
                <div v-if="showPrivacyPreview" class="mask-overlay" aria-hidden="true">
                  <div class="mask-zone mask-zone--header">
                    <span>页眉姓名区 · OpenCV 遮蔽</span>
                  </div>
                  <div class="mask-zone mask-zone--binding">
                    <span>密封线学号区</span>
                  </div>
                </div>

                <!-- 解析中青蓝激光扫描线 -->
                <div v-if="isProcessing" class="scan-beam" aria-hidden="true">
                  <span class="scan-badge num-tabular">
                    <ScanLine :size="11" />{{ formatTaskStatus(activeTask?.status) }} · {{ activeTask?.progress }}%
                  </span>
                </div>

                <!-- 光学悬停十字准星 -->
                <div
                  v-if="lightboxCursor.inside"
                  class="lightbox-crosshair"
                  :style="{
                    '--cxpx': `${lightboxCursor.px.toFixed(1)}px`,
                    '--cypx': `${lightboxCursor.py.toFixed(1)}px`
                  }"
                  aria-hidden="true"
                />

                <!-- 解析完成印章 -->
                <span v-if="activeTask?.status === 'SUCCEEDED'" class="archive-seal num-tabular">
                  解析已归档
                </span>
              </div>

              <div class="lightbox-foot num-tabular">
                <span class="lf-name">{{ selectedFile.name }}</span>
                <span class="lf-meta">{{ Math.max(1, Math.round(selectedFile.size / 1024)) }} KB · 点击更换</span>
              </div>
            </div>

            <!-- 空态或 PDF 时 -->
            <template v-else>
              <div class="dropzone-icon">
                <FileCheck2 v-if="selectedFile" :size="30" />
                <FileUp v-else :size="30" />
              </div>
              <div v-if="selectedFile" class="dropzone-title">{{ selectedFile.name }}</div>
              <div v-else class="dropzone-title">点击选择或拖拽试卷 / 课程文档至此</div>
              <div class="dropzone-sub">
                <template v-if="selectedFile">
                  大小 {{ Math.max(1, Math.round(selectedFile.size / 1024)) }} KB · 点击可重新选择
                </template>
                <template v-else>
                  支持多学科单双栏试卷、红笔批改件与 PDF 讲义，桌面端可直接 <code>Ctrl+V</code> 粘贴截图
                </template>
              </div>
            </template>
          </label>

          <div class="form-row">
            <div class="form-group">
              <label>所属学科知识包</label>
              <el-select v-model="subject" filterable style="width: 100%">
                <el-option-group v-for="[stage, items] in subjectStore.groupedPacks" :key="stage" :label="stage">
                  <el-option
                    v-for="pack in items"
                    :key="pack.code"
                    :label="`${pack.name}（${pack.kpCount} 知识点 · ${pack.chunkCount} 卡片）`"
                    :value="pack.code"
                  />
                </el-option-group>
              </el-select>
            </div>
            <div v-if="!isMobile" class="form-group form-group--fixed">
              <label>解析页码范围（PDF）</label>
              <el-input v-model="pageRange" placeholder="如 1-4 或 1,3" />
              <p v-if="pageRangeError" class="field-error" role="alert">{{ pageRangeError }}</p>
            </div>
          </div>

          <!-- 双档物理拨片选择器 -->
          <div class="mode-block">
            <div class="mode-block__label">
              <span>双档解析引擎</span>
              <span class="telemetry-tag">{{ parseMode === 'fast' ? 'OCR 快读' : '视觉模型精读' }}</span>
            </div>
            <div v-if="isMobile" class="mobile-mode-pills">
              <button
                type="button"
                class="m-mode-pill m-mode-pill--precise"
                :class="{ active: parseMode === 'precise' }"
                @click="parseMode = 'precise'"
              >
                精档 · 手写首选
              </button>
              <button
                type="button"
                class="m-mode-pill"
                :class="{ active: parseMode === 'fast' }"
                @click="parseMode = 'fast'"
              >
                快档 · 极速印刷
              </button>
            </div>
            <div v-else class="mode-cards">
              <button
                type="button"
                class="mode-card"
                :class="{ active: parseMode === 'fast' }"
                @click="parseMode = 'fast'"
              >
                <div class="mc-head">
                  <span class="mc-title"><Zap :size="13" />快档 · 光学快读</span>
                  <span class="mc-tag num-tabular">≈ 3s / 页</span>
                </div>
                <p class="mc-desc">OCR + 启发式切题，适合印刷体空白卷；手写作答识别较弱</p>
              </button>

              <button
                type="button"
                class="mode-card mode-card--precise"
                :class="{ active: parseMode === 'precise' }"
                data-spark="vermilion"
                @click="parseMode = 'precise'"
              >
                <div class="mc-head">
                  <span class="mc-title"><ScanLine :size="13" />精档 · 视觉模型精读</span>
                  <span class="mc-tag mc-tag--formula num-tabular">手写增强</span>
                </div>
                <p class="mc-desc">逐题视觉模型精读，题干与手写作答分开还原，手写卷首选</p>
              </button>
            </div>
            <p v-if="!isMobile" class="mode-hint">
              拍摄的是手写笔记而非试卷？请用「知识库 → 导入笔记」，那里按整页笔记识别（含公式），比试卷解析更准。
            </p>
          </div>

          <div v-if="!isMobile" class="privacy-notice">
            <ShieldCheck :size="16" class="privacy-icon" />
            <span>
              <strong>隐私边界保障：</strong>上传后立即剥离定位与设备隐私信息；识别前自动遮盖页眉姓名与左侧密封线学号。
            </span>
          </div>

          <div class="action-bar">
            <span ref="startBtnRef" class="magnet-wrap">
              <el-button type="primary" size="large" :loading="uploading" :disabled="uploading || Boolean(pageRangeError)" @click="startPipeline">
                <Cpu :size="16" style="margin-right: 6px" />开始脱敏解析与归因
              </el-button>
            </span>
            <el-button
              v-if="activeTask?.status === 'SUCCEEDED' || activeTask?.status === 'PARTIAL'"
              type="success"
              size="large"
              @click="router.push(`/task/${activeTask.id}`)"
            >
              进入试卷归因工作台
              <ArrowRight :size="16" style="margin-left: 6px" />
            </el-button>
            <el-button
              v-else-if="activeTask && isProcessing"
              size="large"
              plain
              @click="router.push(`/task/${activeTask.id}`)"
            >
              查看实时任务页
              <ArrowRight :size="16" style="margin-left: 6px" />
            </el-button>
            <el-button
              v-else-if="activeTask?.status === 'FAILED'"
              type="warning"
              size="large"
              :loading="retrying"
              @click="retryActiveTask"
            >
              <RefreshCw :size="15" style="margin-right: 6px" />重新解析
            </el-button>
          </div>

          <!-- 移动端首屏内联进度条：避免状态卡在首屏之下看不到变化 -->
          <div v-if="activeTask && isMobile" class="m-inline-status" role="status">
            <div class="m-inline-status__head num-tabular">
              <span>{{ activeTask.taskNo }}</span>
              <strong>
                {{
                  activeTask.status === 'SUCCEEDED'
                    ? '已完成 · 100%'
                    : activeTask.status === 'PARTIAL'
                      ? '部分完成 · 可查看/重试'
                      : activeTask.status === 'FAILED'
                        ? '解析失败'
                        : `${formatTaskStatus(activeTask.status)} · ${activeTask.progress}%`
                }}
              </strong>
            </div>
            <el-progress
              :percentage="activeTask.progress"
              :stroke-width="6"
              :show-text="false"
              :status="activeTask.status === 'SUCCEEDED' ? 'success' : activeTask.status === 'FAILED' ? 'exception' : activeTask.status === 'PARTIAL' ? 'warning' : undefined"
            />
            <div v-if="activeTask.status === 'FAILED'" class="m-inline-status__err">
              {{ activeTask.errorMsg || '解析服务暂时不可用，请点击重试' }}
            </div>
            <div v-else-if="isProcessing" class="m-inline-status__hint">
              正在实时执行图像脱敏、OCR 切题与双校验归因，请稍候…
            </div>
          </div>
        </section>

        <!-- 右侧 8 态流水线实时进度 -->
        <section ref="statusCardRef" class="paper-card optical-frame status-card">
          <div class="status-head">
            <div>
              <div class="telemetry-tag">异步解析进度</div>
              <h2 class="editorial-title status-title">全链路可观测状态机</h2>
            </div>
            <DotWorkingIndicator
              :state="!activeTask ? 'idle' : activeTask.status === 'SUCCEEDED' || activeTask.status === 'PARTIAL' ? 'done' : activeTask.status === 'FAILED' ? 'error' : 'working'"
              :label="activeTask ? `${formatTaskStatus(activeTask.status)} · ${activeTask.progress}%` : '等待提交'"
            />
          </div>

          <div v-if="!isMobile" class="pipeline-motion-bar">
            <BorderBeam
              v-if="isProcessing"
              :duration="3"
              color-from="#38BDF8"
              color-to="#2DD4BF"
              :border-width="1.2"
            />
            <div class="pipeline-motion-visuals">
              <ThinkingOrb :size="40" :speed="isProcessing ? 1.8 : 0.75" />
              <DotGridLoader :size="32" :grid="8" />
            </div>
            <div class="pipeline-motion-copy">
              <strong>
                {{
                  activeTask
                    ? activeTask.status === 'SUCCEEDED'
                      ? '全链路归因已完成'
                      : activeTask.status === 'PARTIAL'
                        ? '解析部分完成（请进入工作台核对或重试）'
                        : activeTask.status === 'FAILED'
                          ? '解析任务异常中断'
                          : '多模态引擎实时解析中…'
                    : '多模态归因引擎待命'
                }}
              </strong>
              <span>自动脱敏矫正 · 双栏结构化识别 · 引用闭合校验</span>
            </div>
          </div>

          <div v-if="activeTask" class="trace-strip num-tabular">
            <span>任务号：{{ activeTask.taskNo }}</span>
            <span>状态：{{ formatTaskStatus(activeTask.status) }}</span>
          </div>

          <div
            v-if="activeTask && (activeTask.status === 'SUCCEEDED' || activeTask.status === 'PARTIAL')"
            style="margin-top: 10px"
          >
            <el-button
              type="success"
              size="default"
              style="width: 100%"
              @click="router.push(`/task/${activeTask.id}`)"
            >
              进入归因工作台 <ArrowRight :size="15" style="margin-left: 6px" />
            </el-button>
          </div>

          <div v-if="activeTask?.status === 'FAILED'" class="status-error-box">
            <AlertTriangle :size="15" />
            <div class="status-error-box__body">
              <strong>解析失败：{{ activeTask.errorMsg || '解析服务暂时不可用，请稍后重试' }}</strong>
              <button type="button" class="status-retry-btn" :disabled="retrying" @click="retryActiveTask">
                <RefreshCw :size="12" />{{ retrying ? '正在重投...' : '立即重试解析' }}
              </button>
            </div>
          </div>

          <el-progress
            v-if="activeTask"
            :percentage="activeTask.progress"
            :stroke-width="8"
            :status="activeTask.status === 'SUCCEEDED' ? 'success' : activeTask.status === 'FAILED' ? 'exception' : activeTask.status === 'PARTIAL' ? 'warning' : undefined"
            style="margin: 14px 0 18px"
          />

          <div class="timeline">
            <div
              v-for="(st, idx) in pipelineStages"
              :key="st.status"
              class="timeline-step"
              :class="{
                done: currentStageIndex > idx || ((activeTask?.status === 'SUCCEEDED' || activeTask?.status === 'PARTIAL') && idx === 5),
                active: currentStageIndex === idx && !['SUCCEEDED', 'PARTIAL', 'FAILED'].includes(activeTask?.status || ''),
                error: currentStageIndex === idx && activeTask?.status === 'FAILED'
              }"
            >
              <div class="step-dot">
                <CheckCircle2 v-if="currentStageIndex > idx || ((activeTask?.status === 'SUCCEEDED' || activeTask?.status === 'PARTIAL') && idx === 5)" :size="16" />
                <AlertTriangle v-else-if="currentStageIndex === idx && activeTask?.status === 'FAILED'" :size="15" />
                <Loader2 v-else-if="currentStageIndex === idx" :size="15" class="spin" />
                <Layers v-else :size="14" />
              </div>
              <div class="step-body">
                <div class="step-title">
                  <span class="step-code num-tabular">0{{ idx + 1 }}</span>
                  {{ st.title }}
                </div>
                <div class="step-desc">{{ st.desc }}</div>
              </div>
            </div>
          </div>
        </section>
      </div>

      <TransferGlowOverlay
        :visible="submitGlowOpen"
        step-one-text="正在处理并投递解析队列…"
        step-two-text="任务已入队 · 正在解析"
        :detail="isMobile ? '下方可实时查看解析与归因进度' : '右侧可实时查看解析与归因进度'"
        @done="submitGlowOpen = false"
      />
    </div>
  </OpticalClickSpark>
</template>

<style scoped>
.upload-grid {
  display: grid;
  grid-template-columns: 1.15fr 1fr;
  gap: 24px;
  align-items: start;
}

.config-card,
.status-card {
  padding: 20px;
}

.pipeline-motion-bar {
  position: relative;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px 14px;
  margin-bottom: 14px;
  border-radius: 8px;
  border: 1px solid var(--border-hairline);
  background: rgba(16, 26, 38, 0.85);
}

.pipeline-motion-visuals {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.pipeline-motion-copy {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.pipeline-motion-copy strong {
  font-size: 13px;
  color: var(--ink-primary);
}

.pipeline-motion-copy span {
  font-size: 11px;
  color: var(--ink-muted);
}

.dropzone {
  position: relative;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 44px 24px;
  border: 1.5px dashed var(--border-strong);
  border-radius: var(--radius-md);
  background: var(--bg-surface-muted);
  cursor: pointer;
  /* 只过渡真正会变的两个属性：原来的 transition: all 会把悬停时每一次样式变更
     都纳入过渡（包括大背景与阴影），在投放区这么大的元素上代价很高 */
  transition: border-color 0.18s ease, background-color 0.18s ease;
}

.dropzone > * {
  position: relative;
  z-index: 1;
}

.dropzone:hover,
.dropzone.filled {
  border-color: var(--brand-indigo);
  background: var(--brand-indigo-soft);
}

.file-input {
  display: none;
}

/* 移动端拍照入口 */
.mobile-capture {
  display: none;
}

.capture-btn {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  padding: 14px 16px;
  border-radius: var(--radius-md);
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-primary);
  text-align: left;
  font-family: var(--font-sans);
  cursor: pointer;
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

.capture-btn:active {
  background: var(--bg-surface-muted);
}

.capture-btn--primary {
  background: var(--ink-primary);
  border-color: var(--ink-primary);
  color: var(--ink-inverse);
}

.capture-btn--primary:active {
  background: var(--brand-indigo-hover);
}

.capture-btn__icon {
  flex-shrink: 0;
}

.capture-btn__text {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.capture-btn__title {
  font-size: 15px;
  font-weight: 600;
  line-height: 1.3;
}

.capture-btn__sub {
  font-size: 11.5px;
  opacity: 0.72;
  line-height: 1.4;
}

.capture-preview {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 12px;
  border-radius: var(--radius-md);
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface-muted);
}

.capture-preview__img {
  width: 52px;
  height: 52px;
  object-fit: cover;
  border-radius: 10px;
  border: 1px solid var(--border-hairline);
  flex-shrink: 0;
}

.capture-preview__doc {
  width: 52px;
  height: 52px;
  border-radius: 10px;
  background: var(--bg-surface);
  color: var(--brand-indigo);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.capture-preview__meta {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.capture-preview__meta strong {
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.capture-preview__meta span {
  font-size: 11.5px;
  color: var(--ink-muted);
}

.dropzone-icon {
  width: 58px;
  height: 58px;
  border-radius: 14px;
  background: var(--bg-surface);
  color: var(--brand-indigo);
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: var(--shadow-card);
  margin-bottom: 14px;
}

.dropzone-title {
  font-size: 15.5px;
  font-weight: 700;
  color: var(--ink-primary);
}

.dropzone-sub {
  font-size: 12.5px;
  color: var(--ink-muted);
  margin-top: 6px;
}

.form-row {
  display: flex;
  gap: 14px;
  margin-top: 20px;
}

.form-group {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.form-group label {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-secondary);
}

.field-error {
  margin: 2px 0 0;
  font-size: 11.5px;
  line-height: 1.4;
  color: #fb7185;
}

.privacy-notice {
  margin-top: 18px;
  display: flex;
  gap: 10px;
  align-items: flex-start;
  padding: 12px 14px;
  background: var(--jade-soft);
  border: 1px solid var(--jade-border);
  border-radius: var(--radius-md);
  font-size: 12.5px;
  color: var(--ink-secondary);
}

.privacy-icon {
  color: var(--jade);
  margin-top: 2px;
  flex-shrink: 0;
}

.action-bar {
  display: flex;
  gap: 12px;
  margin-top: 22px;
  flex-wrap: wrap;
}

.status-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
}

.status-kicker {
  font-family: var(--font-mono);
  font-size: 10.5px;
  letter-spacing: 0.04em;
  color: var(--ink-subtle);
}

.status-title {
  margin: 2px 0 0;
  font-size: 19px;
}

.trace-strip {
  margin-top: 12px;
  display: flex;
  justify-content: space-between;
  gap: 10px;
  padding: 8px 12px;
  border-radius: 8px;
  background: var(--bg-surface-muted);
  border: 1px solid var(--border-hairline);
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-secondary);
}

.timeline {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-top: 14px;
}

.timeline-step {
  display: flex;
  gap: 12px;
  padding: 10px 12px;
  border-radius: 10px;
  border: 1px solid transparent;
  background: var(--bg-surface-muted);
  opacity: 0.62;
  transition: all 0.2s ease;
}

.timeline-step.done {
  opacity: 1;
  background: var(--jade-soft);
  border-color: var(--jade-border);
}

.timeline-step.active {
  opacity: 1;
  background: var(--brand-indigo-soft);
  border-color: #B7CAE0;
}

.step-dot {
  width: 26px;
  height: 26px;
  border-radius: 50%;
  background: var(--bg-surface);
  color: var(--ink-muted);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.timeline-step.done .step-dot {
  color: var(--jade);
}

.timeline-step.active .step-dot {
  color: var(--brand-indigo);
}

.step-title {
  font-size: 13px;
  font-weight: 700;
  color: var(--ink-primary);
}

.step-desc {
  font-size: 12px;
  color: var(--ink-muted);
  margin-top: 2px;
}

.spin {
  animation: spin 1.1s linear infinite;
}

@keyframes spin {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}

@media (max-width: 1024px) {
  .upload-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 768px) {
  .config-card,
  .status-card {
    padding: 16px;
  }
  .mobile-capture {
    display: flex;
    flex-direction: column;
    gap: 10px;
    margin-bottom: 4px;
  }
  .desktop-only {
    display: none !important;
  }
  .form-row {
    flex-direction: column;
    gap: 12px;
    margin-top: 16px;
  }
  .form-group,
  .form-group--fixed {
    width: 100% !important;
    /* 单列布局下 flex-basis 作用于高度，必须退回内容自然高度，
       否则固定值会变成撑空的硬高度 */
    flex: 0 0 auto !important;
  }
  .privacy-notice {
    font-size: 12px;
  }
  .action-bar {
    flex-direction: column;
  }
  .action-bar .el-button {
    width: 100%;
    margin-left: 0 !important;
  }
  .timeline-step {
    padding: 9px 10px;
  }
  .step-desc {
    font-size: 11.5px;
  }
}

/* ===== 深蓝工作台双栏卡片对齐 ===== */
.upload-grid {
  grid-template-columns: 1.2fr 0.95fr;
  gap: 16px;
  align-items: stretch;
  /* 内容不足一屏时吃掉剩余高度铺到画布底部；内容超高时不收缩，交给主画布滚动 */
  flex: 1 0 auto;
  min-height: 0;
}

.config-card,
.status-card {
  padding: 18px 20px;
  display: flex;
  flex-direction: column;
}

.dropzone {
  flex: 1;
  min-height: 210px;
  padding: 32px 24px;
  border: 1px dashed rgba(75, 163, 227, 0.36);
  border-radius: 8px;
  background: linear-gradient(180deg, rgba(47, 148, 234, 0.08), rgba(47, 148, 234, 0.01));
}

.dropzone:hover,
.dropzone.filled {
  border-color: #4ba3e3;
  background: rgba(47, 148, 234, 0.14);
}

.dropzone-icon {
  color: #5faee3;
}

.dropzone-title {
  font-family: var(--font-sans);
  font-size: 15px;
  font-weight: 600;
}

.dropzone-sub {
  font-size: 11.5px;
  color: var(--ink-muted);
}

.config-card .form-row {
  margin-top: 16px;
}

.config-card .form-group label {
  font-size: 11px;
  color: var(--ink-muted);
  margin-bottom: 6px;
}

.status-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding-bottom: 10px;
  margin-bottom: 12px;
  border-bottom: 1px solid var(--border-hairline);
}

.status-kicker {
  font-size: 10px;
  letter-spacing: 0.08em;
  color: #5faee3;
}

.status-title {
  font-size: 14.5px;
  font-weight: 600;
  margin: 2px 0 0;
  color: var(--ink-primary);
}

.timeline {
  margin-top: 2px;
  display: flex;
  flex-direction: column;
  gap: 0;
}

.timeline-step {
  display: grid;
  grid-template-columns: 22px minmax(0, 1fr);
  gap: 10px;
  align-items: start;
  padding: 10px 0;
  border: 0;
  border-bottom: 1px solid rgba(41, 61, 84, 0.55);
  border-radius: 0;
  background: transparent;
}

.timeline-step:last-child {
  border-bottom: none;
  padding-bottom: 2px;
}

.timeline-step.done,
.timeline-step.active {
  background: transparent;
  border-color: rgba(41, 61, 84, 0.55);
}

.step-dot {
  width: 22px;
  height: 22px;
  border: 0;
  background: transparent;
  color: var(--ink-subtle);
}

.timeline-step.done .step-dot {
  color: var(--jade);
}

.timeline-step.active .step-dot {
  color: #4ba3e3;
}

.step-title {
  font-size: 12.5px;
  font-weight: 600;
}

.step-desc {
  font-size: 11px;
  color: var(--ink-muted);
}

.trace-strip {
  font-size: 10.5px;
  color: var(--ink-subtle);
  margin-bottom: 6px;
}

.privacy-notice {
  margin-top: 14px;
  padding: 10px 12px;
  background: rgba(61, 165, 153, 0.08);
  border: 1px solid rgba(61, 165, 153, 0.24);
  border-radius: 7px;
  font-size: 11.5px;
  line-height: 1.55;
  color: var(--ink-secondary);
}

.privacy-icon {
  color: #3da599;
}

.privacy-notice strong {
  color: var(--ink-primary);
  font-weight: 600;
}

.action-bar {
  margin-top: 14px;
}

.config-card .form-row .form-group:first-child {
  min-width: 190px;
}

/* 「解析页码范围」在桌面 row 布局里固定 190px 宽，与左侧下拉框对齐。
   固定值必须放在类里而不是内联 style：窄屏下 .form-row 变成 column 布局，
   flex-basis 会从「宽度」变成「高度」，把表单项撑出一块空洞。 */
.form-group--fixed {
  width: 190px;
  flex: 0 0 190px;
}

/* ============ 光学暗房看片台 & 双档物理拨片 ============ */
.optical-lightbox {
  position: relative;
  justify-content: flex-start !important;
  padding: 12px 14px !important;
  min-height: 290px !important;
  background:
    radial-gradient(circle at 50% 45%, rgba(28, 48, 72, 0.45), rgba(14, 23, 34, 0.92)),
    linear-gradient(to right, rgba(56, 189, 248, 0.04) 1px, transparent 1px),
    linear-gradient(to bottom, rgba(56, 189, 248, 0.04) 1px, transparent 1px) !important;
  background-size: 100% 100%, 22px 22px, 22px 22px !important;
}

.optical-lightbox.has-preview {
  border-style: solid !important;
  border-color: rgba(56, 189, 248, 0.35) !important;
}

.optical-lightbox.is-scanning {
  border-color: rgba(56, 189, 248, 0.72) !important;
  box-shadow: inset 0 0 24px rgba(56, 189, 248, 0.14);
}

.lightbox-top {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 10px;
}

.lightbox-top-ops {
  display: flex;
  align-items: center;
  gap: 6px;
}

.coord-pill {
  font-family: var(--font-mono);
  font-size: 10px;
  padding: 2px 7px;
  border-radius: 4px;
  background: rgba(14, 23, 34, 0.88);
  border: 1px solid rgba(56, 189, 248, 0.3);
  color: #7dd3fc;
}

.privacy-toggle-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 8px;
  border-radius: 4px;
  border: 1px solid var(--border-hairline);
  background: rgba(16, 26, 38, 0.9);
  color: var(--ink-secondary);
  font-size: 10.5px;
  font-family: var(--font-sans);
  cursor: pointer;
  transition: border-color 0.14s ease, color 0.14s ease, background-color 0.14s ease;
}

.privacy-toggle-btn:hover,
.privacy-toggle-btn.active {
  border-color: rgba(45, 212, 191, 0.65);
  background: rgba(45, 212, 191, 0.14);
  color: #5eead4;
}

.lightbox-stage {
  width: 100%;
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}

.specimen-frame {
  position: relative;
  max-width: 100%;
  max-height: 240px;
  border-radius: 6px;
  overflow: hidden;
  border: 1px solid rgba(56, 189, 248, 0.28);
  background: #0d1520;
  box-shadow: 0 10px 26px rgba(4, 10, 18, 0.55);
}

.specimen-img {
  display: block;
  max-width: 100%;
  max-height: 238px;
  object-fit: contain;
}

.mask-overlay {
  position: absolute;
  inset: 0;
  pointer-events: none;
}

.mask-zone {
  position: absolute;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-mono);
  font-size: 10px;
  font-weight: 600;
  color: #5eead4;
  background: repeating-linear-gradient(
    -45deg,
    rgba(45, 212, 191, 0.22),
    rgba(45, 212, 191, 0.22) 6px,
    rgba(14, 23, 34, 0.72) 6px,
    rgba(14, 23, 34, 0.72) 12px
  );
  border: 1px dashed rgba(45, 212, 191, 0.75);
}

.mask-zone--header {
  top: 0;
  left: 0;
  right: 0;
  height: 12%;
}

.mask-zone--binding {
  top: 12%;
  bottom: 0;
  left: 0;
  width: 8%;
  writing-mode: vertical-rl;
  letter-spacing: 0.08em;
}

.scan-beam {
  position: absolute;
  left: 0;
  right: 0;
  top: 0;
  height: 2.5px;
  background: linear-gradient(90deg, transparent, #38bdf8 20%, #a5f3fc 50%, #38bdf8 80%, transparent);
  box-shadow: 0 0 14px rgba(56, 189, 248, 0.9), 0 0 32px rgba(56, 189, 248, 0.45);
  animation: opticalScan 2.1s ease-in-out infinite alternate;
  pointer-events: none;
}

.scan-badge {
  position: absolute;
  right: 8px;
  top: 6px;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 7px;
  border-radius: 4px;
  background: rgba(14, 23, 34, 0.92);
  border: 1px solid rgba(56, 189, 248, 0.55);
  color: #7dd3fc;
  font-size: 9.5px;
}

@keyframes opticalScan {
  0% {
    transform: translateY(8px);
  }
  100% {
    transform: translateY(220px);
  }
}

.lightbox-crosshair {
  position: absolute;
  inset: 0;
  pointer-events: none;
}

.lightbox-crosshair::before,
.lightbox-crosshair::after {
  content: '';
  position: absolute;
  background: rgba(56, 189, 248, 0.34);
}

/* 准星用 transform 位移而不是改 top/left：后者每帧都会触发重排，
   前者只走合成，鼠标在投放区里移动时不再抖动主线程 */
.lightbox-crosshair::before {
  left: 0;
  right: 0;
  top: 0;
  height: 1px;
  transform: translate3d(0, var(--cypx, 0), 0);
}

.lightbox-crosshair::after {
  top: 0;
  bottom: 0;
  left: 0;
  width: 1px;
  transform: translate3d(var(--cxpx, 0), 0, 0);
}

.archive-seal {
  position: absolute;
  right: 8px;
  bottom: 8px;
  padding: 2px 8px;
  border-radius: 3px;
  font-family: var(--font-mono);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.08em;
  color: #5eead4;
  background: rgba(14, 23, 34, 0.9);
  border: 1px solid rgba(45, 212, 191, 0.65);
  box-shadow: inset 0 0 0 2px rgba(45, 212, 191, 0.22);
}

.lightbox-foot {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  font-size: 11px;
  color: var(--ink-muted);
}

.lf-name {
  color: var(--ink-primary);
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.lf-meta {
  flex-shrink: 0;
  color: #7dd3fc;
}

.mode-block {
  margin-top: 14px;
}

.mode-block__label {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 11px;
  font-weight: 600;
  color: var(--ink-muted);
  margin-bottom: 6px;
}

.mode-cards {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.mode-hint {
  margin: 8px 0 0;
  font-size: 11px;
  line-height: 1.6;
  color: var(--ink-muted);
}

.mode-card {
  padding: 10px 12px;
  border-radius: 7px;
  border: 1px solid var(--border-hairline);
  background: rgba(16, 26, 38, 0.72);
  text-align: left;
  cursor: pointer;
  font-family: var(--font-sans);
  transition: border-color 0.16s ease, background-color 0.16s ease, box-shadow 0.16s ease;
}

.mode-card:hover {
  border-color: rgba(56, 189, 248, 0.45);
}

.mode-card.active {
  border-color: rgba(56, 189, 248, 0.72);
  background: rgba(47, 148, 234, 0.14);
  box-shadow: 0 0 14px rgba(56, 189, 248, 0.15);
}

.mode-card--precise.active {
  border-color: rgba(244, 63, 94, 0.62);
  background: rgba(244, 63, 94, 0.11);
  box-shadow: 0 0 14px rgba(244, 63, 94, 0.14);
}

.mc-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  margin-bottom: 4px;
}

.mc-title {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-primary);
}

.mc-tag {
  font-family: var(--font-mono);
  font-size: 11px;
  padding: 1px 6px;
  border-radius: 4px;
  background: rgba(56, 189, 248, 0.14);
  color: #7dd3fc;
}

.mc-tag--formula {
  background: rgba(244, 63, 94, 0.16);
  color: #fda4af;
}

.mc-desc {
  margin: 0;
  font-size: 12px;
  line-height: 1.45;
  color: var(--ink-muted);
}

.magnet-wrap {
  display: inline-flex;
  transition: transform 0.2s cubic-bezier(0.22, 1, 0.36, 1);
}

.step-code {
  display: inline-block;
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: #38bdf8;
  margin-right: 5px;
}

@media (max-width: 960px) {
  .mode-cards {
    grid-template-columns: 1fr;
  }
  .upload-grid {
    grid-template-columns: 1fr;
    /* 单栏堆叠时按内容自然高度，不强撑一屏 */
    min-height: auto;
  }
  .capture-btn {
    background: var(--bg-surface);
    border-color: var(--border-hairline);
    color: var(--ink-primary);
  }
  .capture-btn--primary {
    background: rgba(75, 163, 227, 0.16);
    border-color: rgba(75, 163, 227, 0.5);
    color: #eef6ff;
  }
}

.m-viewfinder {
  position: relative;
  width: 100%;
  min-height: 168px;
  padding: 12px 14px 16px;
  border-radius: 14px;
  border: 1px solid rgba(56, 189, 248, 0.24);
  background-color: rgba(13, 22, 35, 0.94);
  background-image:
    linear-gradient(to right, rgba(56, 189, 248, 0.04) 1px, transparent 1px),
    linear-gradient(to bottom, rgba(56, 189, 248, 0.04) 1px, transparent 1px);
  background-size: 22px 22px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 10px;
  cursor: pointer;
  text-align: center;
}

.m-viewfinder:active {
  border-color: rgba(56, 189, 248, 0.55);
}

.m-vf-corner {
  position: absolute;
  width: 12px;
  height: 12px;
  pointer-events: none;
  border-color: rgba(56, 189, 248, 0.72);
  border-style: solid;
  border-width: 0;
}

.m-vf-corner--tl {
  top: 7px;
  left: 7px;
  border-top-width: 2px;
  border-left-width: 2px;
  border-top-left-radius: 3px;
}

.m-vf-corner--tr {
  top: 7px;
  right: 7px;
  border-top-width: 2px;
  border-right-width: 2px;
  border-top-right-radius: 3px;
}

.m-vf-corner--bl {
  bottom: 7px;
  left: 7px;
  border-bottom-width: 2px;
  border-left-width: 2px;
  border-bottom-left-radius: 3px;
}

.m-vf-corner--br {
  bottom: 7px;
  right: 7px;
  border-bottom-width: 2px;
  border-right-width: 2px;
  border-bottom-right-radius: 3px;
}

.m-vf-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-family: var(--font-mono);
  font-size: 10px;
  color: rgba(125, 211, 252, 0.8);
  padding: 0 4px;
}

.m-vf-retake {
  padding: 2px 8px;
  border-radius: 999px;
  border: 1px solid rgba(56, 189, 248, 0.35);
  background: rgba(56, 189, 248, 0.14);
  color: #e0f2fe;
}

.m-vf-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 5px;
  padding: 6px 0 4px;
}

.m-vf-shutter {
  width: 54px;
  height: 54px;
  border-radius: 999px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: #ffffff;
  background: linear-gradient(160deg, #38bdf8 0%, #1d64b8 100%);
  border: 2px solid rgba(224, 242, 254, 0.6);
  box-shadow: 0 0 0 4px rgba(13, 22, 35, 0.95), 0 0 0 5.5px rgba(56, 189, 248, 0.38);
  margin-bottom: 4px;
}

.m-vf-empty strong {
  font-size: 14.5px;
  font-weight: 650;
  color: var(--ink-primary);
}

.m-vf-empty span:last-child {
  font-size: 11.5px;
  color: var(--ink-muted);
}

.m-vf-preview {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 4px 6px;
  text-align: left;
}

.m-vf-img {
  width: 72px;
  height: 88px;
  object-fit: cover;
  border-radius: 8px;
  border: 1px solid rgba(56, 189, 248, 0.35);
  flex-shrink: 0;
}

.m-vf-doc {
  width: 64px;
  height: 76px;
  border-radius: 8px;
  border: 1px solid rgba(56, 189, 248, 0.3);
  background: rgba(56, 189, 248, 0.1);
  color: #38bdf8;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.m-vf-meta {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.m-vf-meta strong {
  font-size: 13px;
  color: var(--ink-primary);
  word-break: break-all;
}

.m-vf-meta span {
  font-size: 11.5px;
  color: #7dd3fc;
}

.m-capture-subrow {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}

.demo-upload-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 12px;
  padding: 10px 14px;
  border-radius: 10px;
  border: 1px solid rgba(245, 183, 49, 0.45);
  background: rgba(245, 183, 49, 0.12);
  color: #fde68a;
  font-size: 12.5px;
  line-height: 1.5;
}

.demo-upload-banner__btn {
  flex-shrink: 0;
  padding: 5px 12px;
  border-radius: 999px;
  border: 1px solid rgba(245, 183, 49, 0.65);
  background: rgba(245, 183, 49, 0.2);
  color: #fffbeb;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}

.m-sub-capture-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  min-height: 42px;
  border-radius: 10px;
  border: 1px solid rgba(56, 86, 118, 0.45);
  background: rgba(15, 25, 39, 0.88);
  color: var(--ink-secondary);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
}

.mobile-mode-pills {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}

.m-mode-pill {
  min-height: 40px;
  border-radius: 10px;
  border: 1px solid var(--border-hairline);
  background: rgba(15, 25, 38, 0.75);
  color: var(--ink-muted);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
}

.m-mode-pill.active {
  border-color: #38bdf8;
  background: rgba(56, 189, 248, 0.16);
  color: #e0f2fe;
}

.m-mode-pill--precise.active {
  border-color: rgba(244, 63, 94, 0.55);
  background: rgba(244, 63, 94, 0.14);
  color: #ffe4e6;
}

.m-inline-status {
  margin-top: 12px;
  padding: 12px;
  border-radius: 10px;
  border: 1px solid rgba(56, 189, 248, 0.28);
  background: rgba(15, 25, 38, 0.86);
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.m-inline-status__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 12px;
  color: var(--ink-secondary);
}

.m-inline-status__head strong {
  color: #7dd3fc;
}

.m-inline-status__hint {
  font-size: 11.5px;
  color: var(--ink-muted);
}

.m-inline-status__err {
  font-size: 12px;
  color: #fca5a5;
}

.status-error-box {
  margin-top: 12px;
  padding: 10px 12px;
  border-radius: 8px;
  border: 1px solid rgba(244, 63, 94, 0.42);
  background: rgba(244, 63, 94, 0.1);
  color: #fda4af;
  display: flex;
  align-items: flex-start;
  gap: 8px;
  font-size: 12.5px;
}

.status-error-box__body {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
}

.status-retry-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 10px;
  border-radius: 6px;
  border: 1px solid rgba(244, 63, 94, 0.55);
  background: rgba(244, 63, 94, 0.16);
  color: #ffe4e6;
  font-size: 12px;
  cursor: pointer;
}

.timeline-step.error {
  opacity: 1;
  background: rgba(244, 63, 94, 0.1);
  border-color: rgba(244, 63, 94, 0.45);
}

.timeline-step.error .step-dot {
  color: #fb7185;
}
</style>

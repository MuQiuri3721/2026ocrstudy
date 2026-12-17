<script setup lang="ts">
import { computed, onActivated, onBeforeUnmount, onDeactivated, ref } from 'vue'
import { useRouter } from 'vue-router'
import { toast } from 'vue-sonner'
import {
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
  ScanLine,
  ShieldCheck,
  Sparkles,
  Zap
} from 'lucide-vue-next'
import { api } from '@/api/client'
import type { ParseTaskItem, TaskStatus } from '@/types/domain'
import { buildDemoMathPaperFile } from '@/utils/samplePaperFile'
import { useSubjectStore } from '@/stores/subject'
import { useMagnetic, useScramble } from '@/composables/useMotion'
import BorderBeam from '@/components/motion/BorderBeam.vue'
import DotGridLoader from '@/components/motion/DotGridLoader.vue'
import DotWorkingIndicator from '@/components/motion/DotWorkingIndicator.vue'
import OpticalClickSpark from '@/components/motion/OpticalClickSpark.vue'
import ThinkingOrb from '@/components/motion/ThinkingOrb.vue'
import TransferGlowOverlay from '@/components/motion/TransferGlowOverlay.vue'

const router = useRouter()
const subjectStore = useSubjectStore()

const selectedFile = ref<File | null>(null)
const dropzoneHover = ref(false)
const uploadedInfo = ref<{ fileId: number; pageCount: number; fileName: string } | null>(null)
const pageRange = ref('1-2')
const parseMode = ref<'fast' | 'precise'>('precise')
const subject = ref(subjectStore.activeSubject === 'all' ? 'math_high' : subjectStore.activeSubject)
const uploading = ref(false)
const submitGlowOpen = ref(false)
const activeTask = ref<ParseTaskItem | null>(null)
/* 页面被 KeepAlive 缓存时暂停纯装饰动画（画面定格，动效本身不删） */
const pageActive = ref(true)
let pollTimer: number | null = null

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
const decodedTitle = useScramble(() => '上传试卷与 8 态光学解析', 600)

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
  { status: 'CREATED', title: 'CREATED · 文件校验', desc: 'Magic Number 校验、EXIF 剥离重编码与 SHA256 幂等建单' },
  { status: 'QUEUED', title: 'QUEUED · 双队列投递', desc: 'HMAC-SHA256 签名投递至 Celery queue:vision' },
  { status: 'PARSING', title: 'PARSING · 视觉脱敏与结构化', desc: 'OpenCV 矫正 + 页眉脱敏 + 双栏切分 + HSV 红笔判错 + VLM 复核' },
  { status: 'RETRIEVING', title: 'RETRIEVING · 知识卡片召回', desc: 'bge-small-zh ONNX 编码 + FAISS IndexFlatIP 精确检索' },
  { status: 'GENERATING', title: 'GENERATING · 双校验归因', desc: 'DeepSeek JSON 归因 + 3 变式题 + ID 闭合与语义支撑校验' },
  { status: 'SUCCEEDED', title: 'SUCCEEDED · 档案就绪', desc: '掌握度快照与 FSRS 错题队列写入完成' }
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

function onFileChange(e: Event) {
  const input = e.target as HTMLInputElement
  const f = input.files?.[0]
  if (!f) return
  if (f.size > 20 * 1024 * 1024) {
    toast.error('文件体积超过 20 MB 限制')
    return
  }
  selectedFile.value = f
  uploadedInfo.value = null
  releasePreview()
  if (f.type.startsWith('image/')) {
    previewUrl.value = URL.createObjectURL(f)
  }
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
}

function startPolling() {
  stopPolling()
  if (!activeTask.value) return
  if (['SUCCEEDED', 'FAILED', 'PARTIAL'].includes(activeTask.value.status)) return
  pollTimer = window.setInterval(async () => {
    if (!activeTask.value) return
    try {
      const latest = await api.getTask(activeTask.value.id)
      /* 只有状态/阶段/进度真的变了才替换整个任务对象：
         每秒整体替换会触发整页响应式更新（含原卷预览与大 canvas），
         而解析期间这些字段多数时候并没有变化。 */
      const current = activeTask.value
      const unchanged =
        latest.status === current.status &&
        latest.stage === current.stage &&
        latest.progress === current.progress &&
        latest.finishedAt === current.finishedAt
      if (!unchanged) activeTask.value = latest
      if (latest.status === 'SUCCEEDED' || latest.status === 'FAILED' || latest.status === 'PARTIAL') {
        stopPolling()
      }
    } catch {
      stopPolling()
    }
  }, 1000)
}

async function startPipeline() {
  if (!selectedFile.value) {
    toast.warning('请先选择 JPG / PNG / PDF 试卷文件，或载入演示样本')
    return
  }
  uploading.value = true
  stopPolling()
  try {
    const up = await api.uploadFile(selectedFile.value)
    uploadedInfo.value = up
    const task = await api.createTask({
      fileId: up.fileId,
      fileName: up.fileName,
      subject: subject.value,
      pageRange: pageRange.value.trim() || '1-10',
      parseMode: parseMode.value
    })
    activeTask.value = task
    submitGlowOpen.value = true
    toast.success(`任务 ${task.taskNo} 已入队，实时轮询 8 态管线进度`)
    startPolling()
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '任务提交失败')
  } finally {
    uploading.value = false
  }
}

onActivated(() => {
  pageActive.value = true
  startPolling()
})

onDeactivated(() => {
  pageActive.value = false
  stopPolling()
})

onBeforeUnmount(() => {
  stopPolling()
  releasePreview()
})
</script>

<template>
  <OpticalClickSpark>
    <div class="page-container is-fill">
      <header class="page-header optical-frame">
        <div>
          <div class="telemetry-tag">OPTICAL DARKROOM // 试卷入库 · 异步解析</div>
          <h1 class="page-header__title">{{ decodedTitle }}</h1>
          <p class="page-header__subtitle">
            支持 JPG / PNG / PDF（≤ 20 MB，PDF ≤ 50 页），自动剥离 EXIF 并对页眉姓名与密封线执行 OpenCV 脱敏。
          </p>
        </div>
        <el-button @click="loadDemoSample">
          <Sparkles :size="15" style="margin-right: 6px" />一键载入当前学科演示卷
        </el-button>
      </header>

      <div class="upload-grid">
        <!-- 左侧上传配置与光学看片台 -->
        <section class="paper-card optical-frame config-card">
          <!-- 移动端：拍照 / 相册 双入口 -->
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
            <button type="button" class="capture-btn capture-btn--primary" @click="cameraInput?.click()">
              <Camera :size="22" class="capture-btn__icon" />
              <span class="capture-btn__text">
                <span class="capture-btn__title">拍照上传试卷</span>
                <span class="capture-btn__sub">调起后置摄像头，拍完直接解析</span>
              </span>
            </button>
            <button type="button" class="capture-btn" @click="galleryInput?.click()">
              <Images :size="22" class="capture-btn__icon" />
              <span class="capture-btn__text">
                <span class="capture-btn__title">从相册 / 文件选择</span>
                <span class="capture-btn__sub">JPG / PNG / PDF，单文件 ≤ 20 MB</span>
              </span>
            </button>
            <div v-if="selectedFile" class="capture-preview">
              <img v-if="previewUrl" :src="previewUrl" alt="试卷预览" class="capture-preview__img" />
              <div v-else class="capture-preview__doc"><FileCheck2 :size="22" /></div>
              <div class="capture-preview__meta">
                <strong>{{ selectedFile.name }}</strong>
                <span>{{ Math.max(1, Math.round(selectedFile.size / 1024)) }} KB · 点击上方按钮可重拍</span>
              </div>
            </div>
          </div>

          <label
            class="dropzone optical-lightbox desktop-only"
            :class="{ filled: Boolean(selectedFile), 'has-preview': Boolean(previewUrl), 'is-scanning': isProcessing }"
            @mouseenter="dropzoneHover = true"
            @mouseleave="dropzoneHover = false; onLightboxLeave()"
            @dragenter="dropzoneHover = true"
            @dragleave="dropzoneHover = false"
            @drop="dropzoneHover = false"
            @pointermove="onLightboxMove"
          >
            <input type="file" accept=".jpg,.jpeg,.png,.pdf" class="file-input" @change="onFileChange" />

            <!-- 暗房取景器顶部遥测条 -->
            <div class="lightbox-top num-tabular">
              <span class="telemetry-tag">
                <Crosshair :size="10" style="display: inline; vertical-align: -1px; margin-right: 4px" />
                LIGHTBOX // {{ previewUrl ? 'SPECIMEN LOADED' : 'VIEWFINDER' }}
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
                    <ScanLine :size="11" />{{ activeTask?.status }} · {{ activeTask?.progress }}%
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
                  ARCHIVE READY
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
                  支持多学科单双栏试卷、红笔批改件与 PDF 讲义，单页端到端 P95 ≤ 30 秒
                </template>
              </div>
            </template>
          </label>

          <div class="form-row">
            <div class="form-group">
              <label>学科知识包 · 分片 FAISS</label>
              <el-select v-model="subject" style="width: 100%">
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
            <div class="form-group form-group--fixed">
              <label>解析页码范围（PDF）</label>
              <el-input v-model="pageRange" placeholder="如 1-4 或 1,3" />
            </div>
          </div>

          <!-- 双档物理拨片选择器 -->
          <div class="mode-block">
            <div class="mode-block__label">
              <span>双档解析引擎</span>
              <span class="telemetry-tag">{{ parseMode === 'fast' ? 'OCR FAST' : 'VLM 逐题精读' }}</span>
            </div>
            <div class="mode-cards">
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
                  <span class="mc-tag mc-tag--formula num-tabular">HANDWRITING++</span>
                </div>
                <p class="mc-desc">逐题视觉模型精读，题干与手写作答分开还原，手写卷首选</p>
              </button>
            </div>
            <p class="mode-hint">
              拍摄的是手写笔记而非试卷？请用「知识库 → 导入笔记」，那里按整页笔记识别（含公式），比试卷解析更准。
            </p>
          </div>

          <div class="privacy-notice">
            <ShieldCheck :size="16" class="privacy-icon" />
            <span>
              <strong>隐私边界保障：</strong>上传后立即在服务端重编码剥离 GPS/设备 EXIF；外呼 OCR/VLM 前由 OpenCV 自动遮盖页眉姓名与左侧密封线学号。
            </span>
          </div>

          <div class="action-bar">
            <span ref="startBtnRef" class="magnet-wrap">
              <el-button type="primary" size="large" :loading="uploading" @click="startPipeline">
                <Cpu :size="16" style="margin-right: 6px" />开始脱敏解析与归因
              </el-button>
            </span>
            <el-button v-if="activeTask?.status === 'SUCCEEDED'" type="success" size="large" @click="router.push(`/task/${activeTask.id}`)">
              进入试卷归因工作台
              <ArrowRight :size="16" style="margin-left: 6px" />
            </el-button>
          </div>
        </section>

        <!-- 右侧 8 态流水线实时进度 -->
        <section class="paper-card optical-frame status-card">
          <div class="status-head">
            <div>
              <div class="telemetry-tag">PIPELINE TELEMETRY // 异步状态机</div>
              <h2 class="editorial-title status-title">全链路可观测状态机</h2>
            </div>
            <DotWorkingIndicator
              :state="!activeTask ? 'idle' : activeTask.status === 'SUCCEEDED' ? 'done' : activeTask.status === 'FAILED' ? 'error' : 'working'"
              :label="activeTask ? `${activeTask.status} · ${activeTask.progress}%` : '等待提交'"
            />
          </div>

          <div class="pipeline-motion-bar">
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
              <strong>{{ activeTask ? (activeTask.status === 'SUCCEEDED' ? '全链路归因已完成' : '多模态引擎实时解析中…') : 'OCR + RAG 归因引擎待命' }}</strong>
              <span>OpenCV 脱敏矫正 · 双栏结构化识别 · 引用闭合校验</span>
            </div>
          </div>

          <div v-if="activeTask" class="trace-strip num-tabular">
            <span>任务号：{{ activeTask.taskNo }}</span>
            <span>traceId：{{ activeTask.traceId }}</span>
          </div>

          <el-progress
            v-if="activeTask"
            :percentage="activeTask.progress"
            :stroke-width="8"
            :status="activeTask.status === 'SUCCEEDED' ? 'success' : activeTask.status === 'FAILED' ? 'exception' : undefined"
            style="margin: 14px 0 18px"
          />

          <div class="timeline">
            <div
              v-for="(st, idx) in pipelineStages"
              :key="st.status"
              class="timeline-step"
              :class="{
                done: currentStageIndex > idx || (activeTask?.status === 'SUCCEEDED' && idx === 5),
                active: currentStageIndex === idx && activeTask?.status !== 'SUCCEEDED'
              }"
            >
              <div class="step-dot">
                <CheckCircle2 v-if="currentStageIndex > idx || (activeTask?.status === 'SUCCEEDED' && idx === 5)" :size="16" />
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
        step-one-text="正在剥离 EXIF 并投递脱敏队列…"
        step-two-text="试卷解析任务已入队"
        detail="右侧 8 态可观测状态机已自动开启实时追踪"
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
  font-size: 9.5px;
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
  font-size: 11px;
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
  font-size: 10px;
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
</style>

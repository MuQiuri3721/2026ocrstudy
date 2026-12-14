<script setup lang="ts">
import { computed, onActivated, onBeforeUnmount, onDeactivated, ref } from 'vue'
import { useRouter } from 'vue-router'
import { toast } from 'vue-sonner'
import {
  ArrowRight,
  Camera,
  CheckCircle2,
  Cpu,
  FileCheck2,
  FileUp,
  Images,
  Layers,
  Loader2,
  ShieldCheck,
  Sparkles
} from 'lucide-vue-next'
import { api } from '@/api/client'
import type { ParseTaskItem, TaskStatus } from '@/types/domain'
import { buildDemoMathPaperFile } from '@/utils/samplePaperFile'
import { useSubjectStore } from '@/stores/subject'
import BorderBeam from '@/components/motion/BorderBeam.vue'
import DissolveUploadAura from '@/components/motion/DissolveUploadAura.vue'
import DotGridLoader from '@/components/motion/DotGridLoader.vue'
import DotWorkingIndicator from '@/components/motion/DotWorkingIndicator.vue'
import ThinkingOrb from '@/components/motion/ThinkingOrb.vue'
import TransferGlowOverlay from '@/components/motion/TransferGlowOverlay.vue'

const router = useRouter()
const subjectStore = useSubjectStore()

const selectedFile = ref<File | null>(null)
const dropzoneHover = ref(false)
const uploadedInfo = ref<{ fileId: number; pageCount: number; fileName: string } | null>(null)
const pageRange = ref('1-2')
const parseMode = ref<'fast' | 'precise'>('fast')
const subject = ref(subjectStore.activeSubject === 'all' ? 'math_high' : subjectStore.activeSubject)
const uploading = ref(false)
const submitGlowOpen = ref(false)
const activeTask = ref<ParseTaskItem | null>(null)
let pollTimer: number | null = null

/* 移动端拍照 / 相册入口：capture="environment" 直接调起后置摄像头 */
const cameraInput = ref<HTMLInputElement | null>(null)
const galleryInput = ref<HTMLInputElement | null>(null)
const previewUrl = ref<string | null>(null)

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
      activeTask.value = latest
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
  startPolling()
})

onDeactivated(() => {
  stopPolling()
})

onBeforeUnmount(() => {
  stopPolling()
  releasePreview()
})
</script>

<template>
  <div class="page-container">
    <header class="page-header">
      <div>
        <div class="page-header__eyebrow">试卷入库 · 异步解析</div>
        <h1 class="page-header__title">上传试卷与 8 态智能解析</h1>
        <p class="page-header__subtitle">
          支持 JPG / PNG / PDF（≤ 20 MB，PDF ≤ 50 页），自动剥离 EXIF 并对页眉姓名与密封线执行 OpenCV 脱敏。
        </p>
      </div>
      <el-button @click="loadDemoSample">
        <Sparkles :size="15" style="margin-right: 6px" />一键载入当前学科演示卷
      </el-button>
    </header>

    <div class="upload-grid">
      <!-- 左侧上传配置卡 -->
      <section class="paper-card config-card">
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
          class="dropzone desktop-only"
          :class="{ filled: Boolean(selectedFile) }"
          @mouseenter="dropzoneHover = true"
          @mouseleave="dropzoneHover = false"
          @dragenter="dropzoneHover = true"
          @dragleave="dropzoneHover = false"
          @drop="dropzoneHover = false"
        >
          <DissolveUploadAura
            v-if="dropzoneHover || Boolean(selectedFile) || Boolean(activeTask)"
            :converge="dropzoneHover || Boolean(selectedFile)"
            :processing="Boolean(activeTask && activeTask.status !== 'SUCCEEDED')"
          />
          <input type="file" accept=".jpg,.jpeg,.png,.pdf" class="file-input" @change="onFileChange" />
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
          <div class="form-group" style="width: 190px">
            <label>解析页码范围（PDF）</label>
            <el-input v-model="pageRange" placeholder="如 1-4 或 1,3" />
          </div>
          <div class="form-group" style="width: 240px">
            <label>解析档位</label>
            <el-select v-model="parseMode">
              <el-option label="快档 · 本地 OCR" value="fast" />
              <el-option label="精档 · 视觉模型逐题精读" value="precise" />
            </el-select>
          </div>
        </div>

        <div class="privacy-notice">
          <ShieldCheck :size="16" class="privacy-icon" />
          <span>
            <strong>隐私边界保障：</strong>上传后立即在服务端重编码剥离 GPS/设备 EXIF；外呼 OCR/VLM 前由 OpenCV 自动遮盖页眉姓名与左侧密封线学号。
          </span>
        </div>

        <div class="action-bar">
          <el-button type="primary" size="large" :loading="uploading" @click="startPipeline">
            <Cpu :size="16" style="margin-right: 6px" />开始脱敏解析与归因
          </el-button>
          <el-button v-if="activeTask?.status === 'SUCCEEDED'" type="success" size="large" @click="router.push(`/task/${activeTask.id}`)">
            进入试卷归因工作台
            <ArrowRight :size="16" style="margin-left: 6px" />
          </el-button>
        </div>
      </section>

      <!-- 右侧 8 态流水线实时进度 -->
      <section class="paper-card status-card">
        <div class="status-head">
          <div>
            <div class="status-kicker">异步解析状态</div>
            <h2 class="editorial-title status-title">全链路可观测状态机</h2>
          </div>
          <DotWorkingIndicator
            :state="!activeTask ? 'idle' : activeTask.status === 'SUCCEEDED' ? 'done' : activeTask.status === 'FAILED' ? 'error' : 'working'"
            :label="activeTask ? `${activeTask.status} · ${activeTask.progress}%` : '等待提交'"
          />
        </div>

        <div class="pipeline-motion-bar">
          <BorderBeam
            v-if="activeTask && activeTask.status !== 'SUCCEEDED'"
            :duration="3"
            color-from="#38BDF8"
            color-to="#2DD4BF"
            :border-width="1.2"
          />
          <div class="pipeline-motion-visuals">
            <template v-if="activeTask && activeTask.status !== 'SUCCEEDED'">
              <ThinkingOrb :size="40" :speed="1.8" />
              <DotGridLoader :size="32" :grid="8" />
            </template>
            <FileCheck2 v-else-if="activeTask" :size="34" style="color: var(--jade)" />
            <FileUp v-else :size="34" style="color: var(--ink-subtle)" />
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
              <div class="step-title">{{ st.title }}</div>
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
  transition: all 0.18s ease;
}

.dropzone > *:not(.dissolve-aura) {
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
  .form-group[style] {
    width: 100% !important;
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
@media (max-width: 960px) {
  .upload-grid {
    grid-template-columns: 1fr;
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

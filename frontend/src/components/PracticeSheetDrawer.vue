<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import { toast } from 'vue-sonner'
import { Download, FileText, Layers, Printer, QrCode } from 'lucide-vue-next'
import { api } from '@/api/client'
import { useAuthStore } from '@/stores/auth'
import MathText from '@/components/MathText.vue'
import { triggerBlobDownload } from '@/utils/obsidianVault'
import { createScopedRequest } from '@/utils/scopedRequest'
import type { PracticeSheetPreview } from '@/types/domain'

const props = defineProps<{
  modelValue: boolean
  subject: string
  taskId?: number
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', v: boolean): void
}>()

const auth = useAuthStore()
const loading = ref(false)
const downloadingPdf = ref(false)
const downloadingAnki = ref(false)
const includeAnswers = ref(true)
const sheet = ref<PracticeSheetPreview | null>(null)

const previewRequest = createScopedRequest(() => `${props.modelValue}:${props.subject}:${props.taskId || ''}`)

function loadPreview() {
  return previewRequest.run(async (_scope, isCurrent) => {
    loading.value = true
    sheet.value = null
    try {
      const next = await api.getPracticeSheetPreview(props.subject, props.taskId)
      if (isCurrent()) sheet.value = next
    } catch (err) {
      if (isCurrent()) toast.error(err instanceof Error ? err.message : '加载纸质复习卷预览失败')
    } finally {
      if (isCurrent()) loading.value = false
    }
  })
}

async function handleDownloadPdf() {
  downloadingPdf.value = true
  try {
    const blob = await api.downloadPracticeSheetPdf(props.subject, props.taskId, includeAnswers.value)
    const ext = auth.demoMode ? 'md' : 'pdf'
    const suffix = includeAnswers.value ? '含答案' : '空白卷'
    const subName = sheet.value?.subjectName || '全学科'
    const name = `知阅启思-${subName}错题复习卷-${suffix}.${ext}`
    triggerBlobDownload(name, blob)
    toast.success(
      auth.demoMode
        ? '离线演示模式已导出复习卷稿件（连接实时后端可直接下载 A4 二维码 PDF）'
        : `已生成 A4 黑白错题纸质复习卷（${suffix}）`
    )
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '导出 PDF 复习卷失败')
  } finally {
    downloadingPdf.value = false
  }
}

async function handleDownloadAnki() {
  downloadingAnki.value = true
  try {
    const blob = await api.downloadAnkiApkg(props.subject, props.taskId)
    const ext = auth.demoMode ? 'zip' : 'apkg'
    const subTag = props.subject && props.subject !== 'all' ? `-${props.subject}` : ''
    triggerBlobDownload(`zhiyue-anki-deck${subTag}.${ext}`, blob)
    toast.success(
      auth.demoMode
        ? '离线模式已导出 Anki TSV 卡包 ZIP（实时后端支持标准 SQLite .apkg）'
        : '已导出标准 Anki 2.1 记忆卡包（.apkg，双击即可导入 Anki 桌面/移动端）'
    )
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '导出 Anki 卡包失败')
  } finally {
    downloadingAnki.value = false
  }
}

function handleBrowserPrint() {
  window.print()
}

watch(
  [() => props.modelValue, () => props.subject, () => props.taskId],
  ([open]) => {
    if (open) void loadPreview()
    else previewRequest.invalidate()
  },
  { immediate: true }
)

onBeforeUnmount(() => {
  previewRequest.invalidate()
})
</script>

<template>
  <el-drawer
    :model-value="modelValue"
    size="min(780px, 100vw)"
    :with-header="false"
    append-to-body
    @update:model-value="(v: boolean) => emit('update:modelValue', v)"
  >
    <div class="sheet-drawer" v-loading="loading">
      <header class="drawer-head">
        <div>
          <div class="eyebrow"><FileText :size="13" />纸质 A4 专卷 · Anki 记忆卡包</div>
          <h2 class="title">纸质错题复习卷与 Anki 记忆卡包导出</h2>
          <p class="sub">
            朴素黑白 A4 排版，含扫码回链锚点；同时支持一键导出标准 Anki 2.1 SQLite <code>.apkg</code> 卡组。
          </p>
        </div>
        <button type="button" class="close-btn" @click="emit('update:modelValue', false)">关闭</button>
      </header>

      <div class="toolbar">
        <label class="toggle-opt">
          <input v-model="includeAnswers" type="checkbox" />
          <span>末页附「参考答案与错因自查表」</span>
        </label>
        <div class="toolbar-btns">
          <el-button size="small" @click="handleBrowserPrint">
            <Printer :size="13" style="margin-right: 5px" />打印当前 A4 预览
          </el-button>
          <el-button size="small" :loading="downloadingAnki" @click="handleDownloadAnki">
            <Layers :size="13" style="margin-right: 5px" />导出 Anki (.apkg)
          </el-button>
          <el-button type="primary" size="small" :loading="downloadingPdf" @click="handleDownloadPdf">
            <Download :size="13" style="margin-right: 5px" />下载 A4 复习卷 PDF
          </el-button>
        </div>
      </div>

      <!-- 朴素黑白 A4 纸面实时预览 -->
      <article v-if="sheet && sheet.sections.length" class="a4-paper">
        <div class="a4-header">
          <div class="a4-header-left">
            <div class="a4-kicker">知阅启思 · 个性化错题巩固专卷 · {{ sheet.sheetId }}</div>
            <h3 class="a4-title">{{ sheet.title }}</h3>
            <div class="a4-meta num-tabular">
              <span>学科：{{ sheet.subjectName }}</span>
              <span>日期：{{ sheet.generatedAt }}</span>
              <span>总题量：{{ sheet.totalQuestions }} 题</span>
              <span>建议耗时：{{ sheet.estimatedMinutes }} 分钟</span>
            </div>
            <div class="a4-student-line">
              姓名：________________ &nbsp;&nbsp; 复做用时：________ 分钟 &nbsp;&nbsp; 自评得分：________
            </div>
          </div>
          <div class="a4-qr-box">
            <div class="qr-icon-wrap">
              <QrCode :size="44" />
            </div>
            <div class="qr-caption">扫码回链至原题归因</div>
            <div class="qr-url">{{ sheet.qrTargetUrl }}</div>
          </div>
        </div>

        <section v-for="sec in sheet.sections" :key="sec.kpCode" class="a4-section">
          <h4 class="a4-sec-title">
            {{ sec.sectionTitle }}
          </h4>
          <div v-for="item in sec.items" :key="`${item.kpCode}-${item.index}`" class="a4-item">
            <div class="a4-item-head">
              <span class="a4-item-num num-tabular">{{ item.index }}.</span>
              <span class="a4-item-type">{{ item.itemType === 'variant' ? '同考点变式' : '原卷错题' }}</span>
              <span class="a4-item-err">{{ item.errorType }}</span>
            </div>
            <div class="a4-stem">
              <MathText :content="item.stem" block />
            </div>
            <div class="a4-lines" aria-hidden="true">
              <div v-for="n in Math.min(4, item.answerSpaceLines || 3)" :key="n" class="write-line" />
            </div>
          </div>
        </section>

        <section v-if="includeAnswers" class="a4-answers">
          <h4 class="a4-sec-title">参考答案与错因自查表（折叠或裁剪后作答）</h4>
          <table class="ans-table">
            <thead>
              <tr>
                <th style="width: 48px">题号</th>
                <th style="width: 140px">考点</th>
                <th>参考答案与核心避坑解析</th>
              </tr>
            </thead>
            <tbody>
              <template v-for="sec in sheet.sections" :key="`ans-${sec.kpCode}`">
                <tr v-for="item in sec.items" :key="`ans-row-${item.index}`">
                  <td class="num-tabular">{{ item.index }}</td>
                  <td>{{ item.kpName }}</td>
                  <td>
                    <div><strong>答案：</strong><MathText :content="item.referenceAnswer" /></div>
                    <div class="ans-exp"><strong>解析：</strong><MathText :content="item.explanation" /></div>
                  </td>
                </tr>
              </template>
            </tbody>
          </table>
        </section>
      </article>

      <div v-else-if="!loading" class="empty-box">
        当前学科视角暂无错题可组卷，请先上传试卷完成解析或切换到全部学科视角。
      </div>
    </div>
  </el-drawer>
</template>

<style scoped>
.sheet-drawer {
  padding: 20px 24px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  height: 100%;
  overflow-y: auto;
  background: var(--bg-canvas);
}

.drawer-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
}

.eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.05em;
  color: var(--ink-secondary);
}

.title {
  margin: 4px 0;
  font-size: 18px;
  font-weight: 700;
  color: var(--ink-primary);
}

.sub {
  margin: 0;
  font-size: 12.5px;
  color: var(--ink-muted);
}

.close-btn {
  flex-shrink: 0;
  white-space: nowrap;
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface);
  color: var(--ink-secondary);
  border-radius: 6px;
  padding: 5px 12px;
  font-size: 12px;
  cursor: pointer;
}

.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  padding: 10px 14px;
  background: var(--bg-surface);
  border: 1px solid var(--border-hairline);
  border-radius: var(--radius-md);
}

.toggle-opt {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  color: var(--ink-primary);
  cursor: pointer;
}

.toolbar-btns {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

/* 朴素黑白 A4 纸质预览 */
.a4-paper {
  background: var(--bg-surface);
  color: var(--ink-primary);
  border: 1px solid var(--border-hairline);
  border-radius: 4px;
  padding: 28px 32px;
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.04);
}

.a4-header {
  display: flex;
  justify-content: space-between;
  gap: 18px;
  padding-bottom: 16px;
  border-bottom: 2px solid var(--ink-primary);
}

.a4-kicker {
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.06em;
  color: var(--ink-muted);
}

.a4-title {
  margin: 5px 0 8px;
  font-size: 17px;
  font-weight: 700;
  color: var(--ink-primary);
}

.a4-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  font-size: 11.5px;
  color: var(--ink-secondary);
}

.a4-student-line {
  margin-top: 10px;
  font-size: 12px;
  color: var(--ink-secondary);
}

.a4-qr-box {
  width: 128px;
  flex-shrink: 0;
  border: 1px solid var(--ink-secondary);
  padding: 8px;
  text-align: center;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
}

.qr-icon-wrap {
  color: var(--ink-primary);
}

.qr-caption {
  font-size: 10.5px;
  font-weight: 600;
  color: var(--ink-primary);
}

.qr-url {
  font-size: 9px;
  color: var(--ink-muted);
  word-break: break-all;
  line-height: 1.3;
}

.a4-section {
  margin-top: 18px;
}

.a4-sec-title {
  margin: 0 0 10px;
  font-size: 13.5px;
  font-weight: 700;
  color: var(--ink-primary);
  padding-bottom: 4px;
  border-bottom: 1px solid var(--border-hairline);
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.a4-kp-code {
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 500;
  color: var(--ink-muted);
}

.a4-item {
  margin-bottom: 16px;
}

.a4-item-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 5px;
  font-size: 11.5px;
}

.a4-item-num {
  font-weight: 700;
  font-size: 13px;
}

.a4-item-type {
  border: 1px solid var(--ink-primary);
  padding: 0 6px;
  font-size: 10.5px;
}

.a4-item-err {
  color: var(--ink-muted);
}

.a4-stem {
  font-size: 13px;
  line-height: 1.65;
  color: var(--ink-primary);
}

.a4-lines {
  margin-top: 8px;
  display: flex;
  flex-direction: column;
  gap: 18px;
  padding-top: 8px;
}

.write-line {
  border-bottom: 1px dashed var(--border-hairline);
}

.a4-answers {
  margin-top: 24px;
  padding-top: 16px;
  border-top: 2px dashed var(--ink-secondary);
}

.ans-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12px;
}

.ans-table th,
.ans-table td {
  border: 1px solid var(--border-hairline);
  padding: 7px 9px;
  text-align: left;
  vertical-align: top;
}

.ans-table th {
  background: var(--bg-surface-muted);
  font-weight: 600;
}

.ans-exp {
  margin-top: 4px;
  color: var(--ink-secondary);
}

.empty-box {
  padding: 40px 20px;
  text-align: center;
  color: var(--ink-muted);
  font-size: 13px;
}

@media (max-width: 640px) {
  .sheet-drawer {
    padding: 14px 14px 24px;
  }
  .toolbar-btns {
    width: 100%;
  }
  .toolbar-btns :deep(.el-button) {
    margin-left: 0 !important;
  }
  .a4-paper {
    padding: 16px 14px;
  }
  .a4-header {
    flex-direction: column;
    gap: 12px;
  }
  .a4-qr-box {
    width: 100%;
    flex-direction: row;
    justify-content: flex-start;
    text-align: left;
    gap: 10px;
  }
}
</style>

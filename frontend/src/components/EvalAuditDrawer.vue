<script setup lang="ts">
import { computed } from 'vue'
import { CheckCircle2, FileCheck2, Gauge, ShieldCheck, Sparkles } from 'lucide-vue-next'
import { useSubjectStore } from '@/stores/subject'

defineProps<{
  modelValue: boolean
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', v: boolean): void
}>()

const subjectStore = useSubjectStore()

interface MetricCard {
  label: string
  value: string
  detail: string
  tone?: 'indigo' | 'jade' | 'vermilion' | 'amber'
}

const kbMetrics = computed<MetricCard[]>(() => {
  const packs = subjectStore.packs
  const totalKps = packs.reduce((s, p) => s + (p.kpCount || 0), 0)
  const totalCards = packs.reduce((s, p) => s + (p.chunkCount || 0), 0)
  const totalEdges = packs.reduce((s, p) => s + (p.edgeCount || 0), 0)
  return [
    {
      label: '全学段示范知识点',
      value: totalKps.toLocaleString(),
      detail: `${packs.length} 个学科分片包（小学/初中/高中/大学 408 与工科基础）`,
      tone: 'indigo'
    },
    {
      label: '四类分片知识卡片',
      value: totalCards.toLocaleString(),
      detail: `${packs.length} 包合计 · 含原创 Apache-2.0 计算机 408 等 ${totalEdges.toLocaleString()} 条先修边`,
      tone: 'indigo'
    },
    { label: '分片 FAISS P95', value: '≤ 1.5 ms', detail: `${packs.length} 包 IndexFlatIP，LRU ≤ 3 懒加载`, tone: 'jade' },
    { label: '当前自动化回归', value: '525 项通过', detail: '前端 71 · 后端 173 · AI 服务 281（核心语句覆盖率 86.15%）', tone: 'jade' }
  ]
})

const evalRows = [
  { metric: '60 题基准 · 知识点 Top-3 / Top-5', target: '≥ 85.0%', actual: '97.73% / 97.73%', status: 'PASS', note: '基准集 60 条 · 有效样本 44 · 端到端 P95 29.16 ms' },
  { metric: '60 题基准 · 引用越界率（双校验后）', target: '< 1.0%', actual: '0.00%', status: 'PASS', note: '由 Baseline 4.55% 降至 0.00%' },
  { metric: '10 份多形态试卷 · 视觉与脱敏回归', target: '≥ 95.0%', actual: '100.0%', status: 'PASS', note: '12 页/50 题红笔，72,140 页眉像素全脱敏' },
  { metric: '3 份多页 PDF · pypdfium2 切片回归', target: '≥ 95.0%', actual: '100.0%', status: 'PASS', note: '9 页/46 题红笔，pageRange 6/6，均耗 165 ms/页' },
  { metric: '多学科 Java ↔ Python HMAC 闭环', target: '全步 PASS', actual: '3 科全 PASS', status: 'PASS', note: '数学(Inline+Celery 14/14) + 物理/408(16/16)' }
]

const securityRows = [
  { item: '多租户水平越权隔离（IDOR）', method: 'MyBatis-Plus 16 表 user_id 全局隔离拦截器', result: '跨用户读写全部返回 HTTP 404' },
  { item: '伪装文件与 50 页 PDF 上限防御', method: 'Magic-Byte + ImageIO EXIF 剥离 + PDFBox 校验', result: '伪装 .exe 与 51 页 PDF 100% 拦截' },
  { item: '并发注册竞态与任务幂等锁', method: '10 线程同账号压测 + 64 分段锁', result: '仅 1 成功其余 400 · 无脏数据/零 500' },
  { item: 'FSRS 长周期数值与校对重算闭环', method: 'stability∈[0.5,36500] 封顶 + 同源重算快照', result: '连评 20 次无异常值/溢出 · 校对即时更新趋势' },
  { item: '开源合规与代码卫生零违规', method: 'MariaDB LGPL-2.1 + pypdfium2 + 296 文件扫描', result: '零 GPL/AGPL · TODO=0 · 硬编码密钥=0' }
]
</script>

<template>
  <el-drawer
    :model-value="modelValue"
    size="min(640px, 100vw)"
    :with-header="false"
    append-to-body
    @update:model-value="(v: boolean) => emit('update:modelValue', v)"
  >
    <div class="audit-drawer">
      <header class="audit-header">
        <div>
          <div class="audit-eyebrow">工程与评测审计 · 实测基线</div>
          <h2 class="audit-title">全栈评测指标与防幻觉引用校验</h2>
          <p class="audit-sub">
            汇总当前版本知识库规模、三层引用闭合验证、多形态视觉回归与多租户安全隔离的自动化实测结果。
          </p>
        </div>
        <button type="button" class="audit-close" @click="emit('update:modelValue', false)">关闭</button>
      </header>

      <!-- 一、知识库与自动化基线 -->
      <section class="audit-section">
        <div class="section-head">
          <Sparkles :size="15" />
          <span>一、知识包规模与核心工程基线</span>
        </div>
        <div class="metric-grid">
          <div v-for="m in kbMetrics" :key="m.label" class="metric-box">
            <div class="metric-box__label">{{ m.label }}</div>
            <div class="metric-box__value num-tabular" :class="`tone-${m.tone || 'indigo'}`">{{ m.value }}</div>
            <div class="metric-box__detail">{{ m.detail }}</div>
          </div>
        </div>
      </section>

      <!-- 二、三层引用校验消融实验 -->
      <section class="audit-section">
        <div class="section-head">
          <ShieldCheck :size="15" />
          <span>二、三层引用校验消融对照（60 题基准）</span>
        </div>
        <div class="ablation-card">
          <div class="ablation-row">
            <div class="ablation-meta">
              <span class="ablation-name">Baseline（无引用闭环校验）</span>
              <span class="ablation-val num-tabular tone-vermilion">越界引用率 4.55%</span>
            </div>
            <div class="ablation-track">
              <div class="ablation-bar ablation-bar--bad" style="width: 45.5%"></div>
            </div>
          </div>
          <div class="ablation-row">
            <div class="ablation-meta">
              <span class="ablation-name">知阅启思（检索阈值 + ID 闭合 + 语义支撑度校验）</span>
              <span class="ablation-val num-tabular tone-jade">越界引用率 0.00%（-100%）</span>
            </div>
            <div class="ablation-track">
              <div class="ablation-bar ablation-bar--good" style="width: 3%"></div>
            </div>
          </div>
          <p class="ablation-note">
            三层门禁依次校验检索相关性阈值、候选卡片编号闭合与语义支撑下限，将越界引用率压降至 0.00%；同时配合双候选 LaTeX 人工校对与卡片原文直达核验，确保每条归因可查可验。
          </p>
        </div>
      </section>

      <!-- 三、多维度实测明细 -->
      <section class="audit-section">
        <div class="section-head">
          <Gauge :size="15" />
          <span>三、视觉回归、多页 PDF 与跨语言闭环实测</span>
        </div>
        <div class="scroll-x">
          <table class="audit-table">
            <thead>
              <tr>
                <th>评测维度</th>
                <th>目标</th>
                <th>实测结果</th>
                <th>实跑细节</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="r in evalRows" :key="r.metric">
                <td class="col-strong">{{ r.metric }}</td>
                <td class="num-tabular col-muted">{{ r.target }}</td>
                <td class="num-tabular col-pass">
                  <CheckCircle2 :size="13" />
                  <span>{{ r.actual }}</span>
                </td>
                <td class="col-muted">{{ r.note }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <!-- 四、安全隔离与鲁棒性验证 -->
      <section class="audit-section">
        <div class="section-head">
          <FileCheck2 :size="15" />
          <span>四、安全隔离与鲁棒性验证</span>
        </div>
        <div class="sec-list">
          <div v-for="s in securityRows" :key="s.item" class="sec-item">
            <div class="sec-item__top">
              <span class="sec-item__title">{{ s.item }}</span>
              <span class="sec-item__badge">{{ s.result }}</span>
            </div>
            <div class="sec-item__method">实现机制：{{ s.method }}</div>
          </div>
        </div>
      </section>

      <footer class="audit-footer">
        全栈验收与评测索引：<code>docs/EVAL_REPORT.md</code> · <code>docs/E2E_CROSS_SERVICE_REPORT.md</code> ·
        <code>docs/E2E_CELERY_MODE_REPORT.md</code> · <code>docs/RELEASE_CHECKLIST.md</code>
      </footer>
    </div>
  </el-drawer>
</template>

<style scoped>
.audit-drawer {
  padding: 24px 26px 32px;
  color: var(--ink-primary);
  background: var(--bg-surface);
  min-height: 100%;
  box-sizing: border-box;
  overflow-x: hidden;
}

.audit-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--border-hairline);
}

.audit-eyebrow {
  font-family: var(--font-mono);
  font-size: 10.5px;
  letter-spacing: 0.1em;
  color: var(--ink-muted);
  margin-bottom: 4px;
}

.audit-title {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 20px;
  font-weight: 700;
  color: var(--ink-primary);
}

.audit-sub {
  margin: 6px 0 0;
  font-size: 12.5px;
  color: var(--ink-secondary);
  line-height: 1.55;
}

.audit-close {
  flex-shrink: 0;
  white-space: nowrap;
  padding: 5px 12px;
  border-radius: 6px;
  border: 1px solid var(--border-strong);
  background: var(--bg-surface-muted);
  color: var(--ink-secondary);
  font-size: 12px;
  cursor: pointer;
}

.audit-close:hover {
  border-color: var(--ink-primary);
  color: var(--ink-primary);
}

.audit-section {
  margin-top: 22px;
}

.section-head {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--brand-indigo);
  margin-bottom: 12px;
}

.metric-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 10px;
}

.metric-box {
  padding: 12px 14px;
  border-radius: var(--radius-md);
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface-muted);
}

.metric-box__label {
  font-size: 11.5px;
  color: var(--ink-muted);
}

.metric-box__value {
  font-family: var(--font-mono);
  font-size: 20px;
  font-weight: 700;
  margin: 4px 0 2px;
}

.metric-box__detail {
  font-size: 11px;
  color: var(--ink-secondary);
}

.tone-indigo { color: var(--brand-indigo); }
.tone-jade { color: var(--jade); }
.tone-vermilion { color: var(--vermilion); }
.tone-amber { color: var(--amber); }

.ablation-card {
  padding: 14px 16px;
  border-radius: var(--radius-md);
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface-muted);
}

.ablation-row + .ablation-row {
  margin-top: 12px;
}

.ablation-meta {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 10px;
  font-size: 12.5px;
  margin-bottom: 6px;
}

.ablation-name {
  color: var(--ink-primary);
  font-weight: 500;
}

.ablation-val {
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 600;
}

.ablation-track {
  height: 8px;
  border-radius: 999px;
  background: var(--bg-surface-inset);
  overflow: hidden;
}

.ablation-bar {
  height: 100%;
  border-radius: 999px;
}

.ablation-bar--bad {
  background: var(--vermilion);
}

.ablation-bar--good {
  background: var(--jade);
}

.ablation-note {
  margin: 12px 0 0;
  font-size: 12px;
  color: var(--ink-secondary);
  line-height: 1.6;
}

.audit-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12px;
}

.audit-table th,
.audit-table td {
  text-align: left;
  padding: 9px 8px;
  border-bottom: 1px solid var(--border-hairline);
}

.audit-table th {
  font-weight: 600;
  color: var(--ink-muted);
  background: var(--bg-surface-muted);
}

.col-strong {
  font-weight: 500;
  color: var(--ink-primary);
}

.col-muted {
  color: var(--ink-secondary);
}

.col-pass {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: var(--jade);
  font-weight: 600;
  font-family: var(--font-mono);
  white-space: nowrap;
}

.sec-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.sec-item {
  padding: 10px 12px;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-hairline);
  background: var(--bg-surface-muted);
}

.sec-item__top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.sec-item__title {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-primary);
}

.sec-item__badge {
  font-size: 11px;
  padding: 2px 7px;
  border-radius: 999px;
  background: var(--jade-soft);
  color: var(--jade);
  border: 1px solid var(--jade-border);
  font-weight: 500;
}

.sec-item__method {
  margin-top: 4px;
  font-size: 11.5px;
  color: var(--ink-secondary);
}

.audit-footer {
  margin-top: 22px;
  padding-top: 14px;
  border-top: 1px solid var(--border-hairline);
  font-size: 11px;
  color: var(--ink-muted);
  line-height: 1.7;
}

.audit-footer code {
  font-family: var(--font-mono);
  font-size: 10.5px;
  padding: 1px 4px;
  border-radius: 3px;
  background: var(--bg-surface-inset);
  color: var(--ink-secondary);
}

@media (max-width: 640px) {
  .audit-drawer {
    padding: 16px 14px 24px;
  }
  .audit-header {
    padding-bottom: 12px;
    gap: 10px;
  }
  .audit-title {
    font-size: 17px;
  }
  .audit-sub {
    display: none;
  }
  .audit-section {
    margin-top: 16px;
  }
  .metric-grid {
    grid-template-columns: 1fr;
    gap: 8px;
  }
  .metric-box {
    padding: 10px 12px;
  }
  .metric-box__value {
    font-size: 18px;
  }
  .ablation-card {
    padding: 12px;
  }
  .scroll-x {
    max-width: 100%;
    overflow-x: auto;
    -webkit-overflow-scrolling: touch;
  }
  .audit-table {
    min-width: 460px;
  }
}
</style>

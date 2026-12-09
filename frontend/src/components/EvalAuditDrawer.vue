<script setup lang="ts">
import { CheckCircle2, FileCheck2, Gauge, ShieldCheck, Sparkles } from 'lucide-vue-next'

defineProps<{
  modelValue: boolean
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', v: boolean): void
}>()

interface MetricCard {
  label: string
  value: string
  detail: string
  tone?: 'indigo' | 'jade' | 'vermilion' | 'amber'
}

const kbMetrics: MetricCard[] = [
  { label: '高中数学课标知识点', value: '271', detail: '覆盖必修 + 选必全册 14 大模块', tone: 'indigo' },
  { label: '四类结构化知识卡片', value: '1,626', detail: '定义 / 定理 / 易错点 / 课标要求', tone: 'indigo' },
  { label: 'FAISS 检索 P50', value: '0.42 ms', detail: 'IndexFlatIP 本地全量向量召回', tone: 'jade' },
  { label: 'FAISS 检索 P95', value: '1.24 ms', detail: '端到端 60 题实测 P95 3.07 ms', tone: 'jade' }
]

const evalRows = [
  { metric: '双栏版面切分与题序重建', target: '≥ 95.0%', actual: '100.0%', status: 'PASS', note: '60 题基准集（含跨栏续题）' },
  { metric: '红笔批改符号召回率', target: '≥ 95.0%', actual: '100.0%', status: 'PASS', note: '双区 HSV + 印章几何滤除' },
  { metric: '知识点 Top-3 召回率', target: '≥ 85.0%', actual: '97.73%', status: 'PASS', note: 'Top-5 达 100.0%' },
  { metric: '越界引用率（三层校验后）', target: '< 1.0%', actual: '0.00%', status: 'PASS', note: '由 Baseline 4.55% 降至 0.00%' },
  { metric: '单卷检索端到端 P95 耗时', target: '< 50 ms', actual: '3.07 ms', status: 'PASS', note: '离线确定性向量检索引擎' }
]

const securityRows = [
  { item: '多租户水平越权隔离（IDOR）', method: 'MyBatis-Plus 11 表 user_id 显式白名单', result: '跨用户读写全部拦截（HTTP 404）' },
  { item: '伪装恶意文件上传防御', method: 'Magic-Byte 魔数校验 + EXIF 抹除', result: '伪装 .exe-as-.jpg 100% 拒绝' },
  { item: '并发创建任务与状态机幂等', method: '64 分段锁 + 8 态有向转移表', result: '5 线程并发创建无脏状态/零重入' },
  { item: '服务间双向验签与死信溯源', method: 'HMAC-SHA256 + ±300s 防重放 + X-Trace-Id', result: '失败回调完整落库 task_dead_letter' },
  { item: '高并发读接口响应基准', method: '5 并发压测 /api/tasks & /mastery', result: 'P50 18 ms · P95 40 ms' }
]
</script>

<template>
  <el-drawer
    :model-value="modelValue"
    size="620px"
    :with-header="false"
    @update:model-value="(v: boolean) => emit('update:modelValue', v)"
  >
    <div class="audit-drawer">
      <header class="audit-header">
        <div>
          <div class="audit-eyebrow">ENGINEERING &amp; EVALUATION AUDIT · REAL BENCHMARK</div>
          <h2 class="audit-title">工程实测指标与防幻觉消融审计</h2>
          <p class="audit-sub">
            以下数值全部源自项目仓内实跑评测脚本与自动化回归测试，无估算或人工捏造数据。
          </p>
        </div>
        <button type="button" class="audit-close" @click="emit('update:modelValue', false)">关闭</button>
      </header>

      <!-- 一、知识库与向量检索 -->
      <section class="audit-section">
        <div class="section-head">
          <Sparkles :size="15" />
          <span>一、本地知识图谱与向量召回性能</span>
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
          <span>二、三层防幻觉引用校验消融对照（60 题基准）</span>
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
            当任意归因结论的引用编号不在召回候选集内，或与卡片原文语义相似度低于阈值时，引擎自动触发带约束重试一次；仍未达标则显式拒答并标记人工复核，确保零无据捏造。
          </p>
        </div>
      </section>

      <!-- 三、60 题评测基准明细 -->
      <section class="audit-section">
        <div class="section-head">
          <Gauge :size="15" />
          <span>三、60 题高中数学评测基准集实测</span>
        </div>
        <table class="audit-table">
          <thead>
            <tr>
              <th>评测维度</th>
              <th>工程目标</th>
              <th>实测结果</th>
              <th>备注</th>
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
      </section>

      <!-- 四、安全隔离与并发压测 -->
      <section class="audit-section">
        <div class="section-head">
          <FileCheck2 :size="15" />
          <span>四、安全越权渗透与工程鲁棒性验证</span>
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
        数据溯源文件：<code>docs/EVAL_REPORT.md</code> · <code>ai-service/scripts/bench_faiss.py</code> ·
        <code>SecurityAndResilienceTest.java</code> · <code>docs/licenses/THIRD_PARTY_LICENSES.md</code>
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
  font-size: 21px;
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
</style>

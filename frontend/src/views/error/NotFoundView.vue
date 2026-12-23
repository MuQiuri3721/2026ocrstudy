<script setup lang="ts">
import { useRouter } from 'vue-router'
import { ArrowLeft, Compass } from 'lucide-vue-next'

const router = useRouter()
</script>

<template>
  <div class="orbit-404">
    <div class="orbit-stage" aria-hidden="true">
      <div class="ring ring-1"><span class="sat sat-1" /></div>
      <div class="ring ring-2"><span class="sat sat-2" /></div>
      <div class="ring ring-3"><span class="sat sat-3" /></div>
      <div class="core-code num-tabular">404</div>
    </div>

    <div class="orbit-copy">
      <div class="orbit-eyebrow">页面未找到 · 未在知识星图中</div>
      <h1 class="orbit-title">未找到该知识坐标</h1>
      <p class="orbit-desc">
        当前访问路径不存在或已归档。你可以返回学情诊断看板，或回到双链知识库重新检索目标节点。
      </p>
      <div class="orbit-actions">
        <el-button type="primary" @click="router.push('/')">
          <Compass :size="15" style="margin-right: 6px" />返回产品首页
        </el-button>
        <el-button @click="router.push('/dashboard')">进入学情看板</el-button>
        <el-button @click="router.back()">
          <ArrowLeft :size="15" style="margin-right: 6px" />返回上一页
        </el-button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.orbit-404 {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 28px;
  padding: 32px;
  background: radial-gradient(circle at 50% 35%, #19293d 0%, #101925 68%);
  color: var(--ink-primary, #e6eff8);
  text-align: center;
}

.orbit-stage {
  position: relative;
  width: 260px;
  height: 260px;
  display: grid;
  place-items: center;
}

.ring {
  position: absolute;
  border-radius: 50%;
  border: 1px dashed rgba(75, 163, 227, 0.28);
}

.ring-1 {
  width: 140px;
  height: 140px;
  animation: orbit-spin 11s linear infinite;
}

.ring-2 {
  width: 200px;
  height: 200px;
  border-style: solid;
  border-color: rgba(61, 165, 153, 0.22);
  animation: orbit-spin 18s linear infinite reverse;
}

.ring-3 {
  width: 256px;
  height: 256px;
  border-color: rgba(147, 172, 198, 0.16);
  animation: orbit-spin 28s linear infinite;
}

.sat {
  position: absolute;
  top: -4px;
  left: 50%;
  width: 8px;
  height: 8px;
  margin-left: -4px;
  border-radius: 50%;
}

.sat-1 {
  background: #4ba3e3;
  box-shadow: 0 0 12px rgba(75, 163, 227, 0.9);
}

.sat-2 {
  background: #3da599;
  box-shadow: 0 0 12px rgba(61, 165, 153, 0.9);
}

.sat-3 {
  background: #d4a24c;
  box-shadow: 0 0 10px rgba(212, 162, 76, 0.8);
}

.core-code {
  font-size: 54px;
  font-weight: 800;
  letter-spacing: 0.06em;
  background: linear-gradient(135deg, #eef6ff 0%, #7bc4f5 60%, #58c9b9 100%);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
  text-shadow: 0 0 36px rgba(75, 163, 227, 0.28);
}

.orbit-copy {
  max-width: 440px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
}

.orbit-eyebrow {
  font-size: 11px;
  letter-spacing: 0.14em;
  color: #6bb9ee;
  font-weight: 600;
}

.orbit-title {
  margin: 0;
  font-size: 24px;
  font-weight: 700;
  color: #edf5ff;
}

.orbit-desc {
  margin: 0;
  font-size: 13.5px;
  line-height: 1.65;
  color: #93acc6;
}

.orbit-actions {
  margin-top: 10px;
  display: flex;
  gap: 10px;
}

@keyframes orbit-spin {
  to { transform: rotate(360deg); }
}
</style>

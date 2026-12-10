<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ArrowRight, BookOpenCheck, RefreshCw, ShieldCheck, Sparkles } from 'lucide-vue-next'
import { api } from '@/api/client'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const auth = useAuthStore()

const mode = ref<'login' | 'register'>('login')
const submitting = ref(false)
const sendingCode = ref(false)
const captchaQuestion = ref('7 + 5 = ?')
const captchaId = ref('')

const loginForm = reactive({ username: '', password: '' })
const regForm = reactive({
  username: '',
  email: '',
  password: '',
  captchaCode: '',
  emailCode: ''
})

async function refreshCaptcha() {
  try {
    const res = await api.getCaptcha()
    captchaId.value = res.captchaId
    captchaQuestion.value = res.question
  } catch {
    captchaId.value = 'offline-cap'
    captchaQuestion.value = '7 + 5 = ?'
  }
}

async function handleSendEmail() {
  if (!regForm.email) {
    ElMessage.warning('请先填写邮箱地址')
    return
  }
  sendingCode.value = true
  try {
    await api.sendEmailCode(regForm.email)
    ElMessage.success('邮箱验证码已发送（开发模式可在后端日志查看）')
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '发送失败，可切换离线演示模式体验')
  } finally {
    sendingCode.value = false
  }
}

async function handleLogin() {
  if (!loginForm.username || !loginForm.password) {
    ElMessage.warning('请输入账号与密码')
    return
  }
  submitting.value = true
  try {
    auth.setDemoMode(false)
    const res = await api.login(loginForm.username, loginForm.password)
    auth.setSession(
      res.token,
      { userId: res.userId, username: res.username, email: '', nickname: res.nickname || res.username },
      false
    )
    ElMessage.success(`欢迎回来，${res.nickname || res.username}`)
    router.push('/dashboard')
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '登录失败；若后端未启动，可点击下方「体验离线演示模式」')
  } finally {
    submitting.value = false
  }
}

async function handleRegister() {
  if (!regForm.username || !regForm.email || !regForm.password || !regForm.captchaCode || !regForm.emailCode) {
    ElMessage.warning('请填写完整注册信息')
    return
  }
  submitting.value = true
  try {
    auth.setDemoMode(false)
    const res = await api.register({
      username: regForm.username,
      email: regForm.email,
      password: regForm.password,
      captchaId: captchaId.value,
      captchaCode: regForm.captchaCode,
      emailCode: regForm.emailCode
    })
    auth.setSession(
      res.token,
      { userId: res.userId, username: res.username, email: regForm.email, nickname: res.nickname || res.username },
      false
    )
    ElMessage.success('注册并登录成功')
    router.push('/dashboard')
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '注册失败')
  } finally {
    submitting.value = false
  }
}

function enterDemo() {
  auth.enterDemoMode()
  ElMessage.success('已进入离线完整演示模式（内置高中数学、高中物理与计算机 408 多学科真题档案）')
  router.push('/dashboard')
}

onMounted(() => {
  refreshCaptcha()
})
</script>

<template>
  <div class="login-page">
    <section class="editorial-panel">
      <div class="editorial-inner">
        <div class="brand-lockup">
          <span class="seal">知阅</span>
          <span class="brand-caption">ZHIYUE · QISI</span>
        </div>

        <h1 class="hero-headline">
          让每一份课程文档与试卷，<br />
          都成为可溯源的认知诊断档案。
        </h1>
        <p class="hero-lead">
          融合 OpenCV 脱敏矫正、双栏结构化识别、可插拔多学科分片知识库与三层引用双校验引擎，
          横跨初中、高中与大学考研，把错题精准转化为先修根因诊断与 FSRS 间隔复习闭环。
        </p>

        <div class="feature-grid">
          <div class="feat-item">
            <ShieldCheck :size="18" class="feat-icon" />
            <div>
              <div class="feat-title">页眉隐私脱敏 · 11 表 SQL 强隔离</div>
              <div class="feat-desc">上传自动剥离 EXIF 并遮盖密封线与姓名学号，轻量无 PyTorch 架构。</div>
            </div>
          </div>
          <div class="feat-item">
            <BookOpenCheck :size="18" class="feat-icon" />
            <div>
              <div class="feat-title">引用 ID 闭合 + 语义支撑双校验</div>
              <div class="feat-desc">每条归因角标均可回跳课标原文知识卡片，低支撑自动重试或拒答。</div>
            </div>
          </div>
          <div class="feat-item">
            <Sparkles :size="18" class="feat-icon" />
            <div>
              <div class="feat-title">确定性掌握度 · 先修图 BFS 溯源</div>
              <div class="feat-desc">贝叶斯平滑与指数滑动精确追踪学情，沿有向先修链直击薄弱根因。</div>
            </div>
          </div>
        </div>

        <div class="math-watermark num-tabular">
          M_k(t) = (1 - λ) · M_k(t-1) + λ · s_k　·　FAISS IndexFlatIP &lt; 1ms
        </div>
      </div>
    </section>

    <section class="auth-panel">
      <div class="auth-card paper-card">
        <div class="auth-tabs">
          <button type="button" :class="{ active: mode === 'login' }" @click="mode = 'login'">账号登录</button>
          <button type="button" :class="{ active: mode === 'register' }" @click="mode = 'register'">邮箱注册</button>
        </div>

        <form v-if="mode === 'login'" class="auth-form" @submit.prevent="handleLogin">
          <div class="form-item">
            <label>用户名 / 邮箱</label>
            <el-input v-model="loginForm.username" placeholder="请输入用户名" size="large" />
          </div>
          <div class="form-item">
            <label>密码</label>
            <el-input v-model="loginForm.password" type="password" show-password placeholder="请输入密码" size="large" />
          </div>
          <el-button type="primary" size="large" native-type="submit" :loading="submitting" class="submit-btn">
            登录研学工作台
            <ArrowRight :size="16" style="margin-left: 6px" />
          </el-button>
        </form>

        <form v-else class="auth-form" @submit.prevent="handleRegister">
          <div class="form-item">
            <label>用户名（3–20 字符）</label>
            <el-input v-model="regForm.username" placeholder="例如 mingyuan_2026" />
          </div>
          <div class="form-item">
            <label>邮箱</label>
            <div class="inline-row">
              <el-input v-model="regForm.email" placeholder="name@school.edu.cn" />
              <el-button :loading="sendingCode" @click="handleSendEmail">发送验证码</el-button>
            </div>
          </div>
          <div class="inline-row">
            <div class="form-item" style="flex: 1">
              <label>图形验证码：<strong>{{ captchaQuestion }}</strong></label>
              <div class="inline-row">
                <el-input v-model="regForm.captchaCode" placeholder="计算结果" />
                <el-button title="刷新验证码" @click="refreshCaptcha"><RefreshCw :size="14" /></el-button>
              </div>
            </div>
            <div class="form-item" style="width: 140px">
              <label>邮箱验证码</label>
              <el-input v-model="regForm.emailCode" placeholder="6位数字" />
            </div>
          </div>
          <div class="form-item">
            <label>设置密码（至少 8 位）</label>
            <el-input v-model="regForm.password" type="password" show-password placeholder="至少 8 位字符" />
          </div>
          <el-button type="primary" size="large" native-type="submit" :loading="submitting" class="submit-btn">
            创建隔离账号并登录
          </el-button>
        </form>

        <div class="divider"><span>或免配置立即评审体验</span></div>

        <button type="button" class="demo-entry-btn" @click="enterDemo">
          <div>
            <div class="demo-entry-title">一键进入离线完整演示模式</div>
            <div class="demo-entry-sub">内置高中数学 / 高中物理 / 计算机 408 多学科试卷 · 先修图 · FSRS 复习</div>
          </div>
          <ArrowRight :size="18" />
        </button>
      </div>
    </section>
  </div>
</template>

<style scoped>
.login-page {
  min-height: 100vh;
  display: grid;
  grid-template-columns: 1.15fr 1fr;
  background: var(--bg-canvas);
}

.editorial-panel {
  background: var(--bg-sidebar);
  color: var(--ink-inverse);
  padding: 56px 64px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  position: relative;
  overflow: hidden;
}

.editorial-panel::before {
  content: '';
  position: absolute;
  inset: 0;
  background-image: radial-gradient(rgba(255, 255, 255, 0.06) 1px, transparent 1px);
  background-size: 26px 26px;
  opacity: 0.5;
  pointer-events: none;
}

.editorial-inner {
  position: relative;
  max-width: 560px;
}

.brand-lockup {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 36px;
}

.seal {
  width: 40px;
  height: 40px;
  border-radius: 9px;
  background: var(--vermilion);
  color: #FFFFFF;
  font-family: var(--font-serif);
  font-weight: 700;
  font-size: 15px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.brand-caption {
  font-family: var(--font-mono);
  font-size: 12px;
  letter-spacing: 0.22em;
  color: rgba(248, 247, 244, 0.65);
}

.hero-headline {
  font-family: var(--font-serif);
  font-size: 34px;
  line-height: 1.38;
  font-weight: 700;
  margin: 0 0 18px;
  color: #FFFFFF;
}

.hero-lead {
  font-size: 15px;
  line-height: 1.8;
  color: rgba(248, 247, 244, 0.72);
  margin: 0 0 38px;
}

.feature-grid {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.feat-item {
  display: flex;
  gap: 14px;
  align-items: flex-start;
  padding: 14px 16px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.045);
  border: 1px solid rgba(255, 255, 255, 0.08);
}

.feat-icon {
  color: #E7B366;
  margin-top: 2px;
  flex-shrink: 0;
}

.feat-title {
  font-size: 14px;
  font-weight: 600;
  color: #FFFFFF;
}

.feat-desc {
  font-size: 12.5px;
  color: rgba(248, 247, 244, 0.62);
  margin-top: 2px;
}

.math-watermark {
  margin-top: 40px;
  padding-top: 18px;
  border-top: 1px solid rgba(255, 255, 255, 0.09);
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: rgba(248, 247, 244, 0.42);
}

.auth-panel {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 40px 32px;
}

.auth-card {
  width: 100%;
  max-width: 440px;
  padding: 34px 32px 30px;
}

.auth-tabs {
  display: grid;
  grid-template-columns: 1fr 1fr;
  background: var(--bg-surface-inset);
  border-radius: 10px;
  padding: 4px;
  margin-bottom: 24px;
}

.auth-tabs button {
  border: none;
  background: transparent;
  padding: 9px 12px;
  border-radius: 7px;
  font-size: 14px;
  font-weight: 600;
  color: var(--ink-muted);
  cursor: pointer;
  transition: all 0.16s ease;
}

.auth-tabs button.active {
  background: var(--bg-surface);
  color: var(--brand-indigo);
  box-shadow: 0 1px 4px rgba(24, 34, 48, 0.08);
}

.auth-form {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.form-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.form-item label {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-secondary);
}

.inline-row {
  display: flex;
  gap: 8px;
  align-items: flex-end;
}

.submit-btn {
  width: 100%;
  margin-top: 6px;
  height: 44px;
  font-weight: 600;
}

.divider {
  display: flex;
  align-items: center;
  gap: 12px;
  margin: 22px 0 16px;
  color: var(--ink-subtle);
  font-size: 12px;
}

.divider::before,
.divider::after {
  content: '';
  flex: 1;
  height: 1px;
  background: var(--border-hairline);
}

.demo-entry-btn {
  width: 100%;
  text-align: left;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 14px 16px;
  border-radius: 11px;
  border: 1px solid #C8D6E6;
  background: var(--brand-indigo-soft);
  color: var(--brand-indigo);
  cursor: pointer;
  transition: all 0.18s ease;
}

.demo-entry-btn:hover {
  background: #DCE7F4;
  border-color: var(--brand-indigo);
}

.demo-entry-title {
  font-size: 14px;
  font-weight: 700;
}

.demo-entry-sub {
  font-size: 11.5px;
  color: var(--ink-secondary);
  margin-top: 2px;
}

@media (max-width: 960px) {
  .login-page {
    grid-template-columns: 1fr;
  }
  .editorial-panel {
    padding: 36px 28px;
  }
}
</style>

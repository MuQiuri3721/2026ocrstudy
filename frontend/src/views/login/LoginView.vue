<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { toast } from 'vue-sonner'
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
    toast.warning('请先填写邮箱地址')
    return
  }
  sendingCode.value = true
  try {
    await api.sendEmailCode(regForm.email)
    toast.success('邮箱验证码已发送（开发模式可在后端日志查看）')
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '发送失败，可切换离线演示模式体验')
  } finally {
    sendingCode.value = false
  }
}

async function handleLogin() {
  if (!loginForm.username || !loginForm.password) {
    toast.warning('请输入账号与密码')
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
    toast.success(`欢迎回来，${res.nickname || res.username}`)
    router.push('/dashboard')
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '登录失败；若后端未启动，可点击下方「一键进入离线完整演示模式」')
  } finally {
    submitting.value = false
  }
}

async function handleRegister() {
  if (!regForm.username || !regForm.email || !regForm.password || !regForm.captchaCode || !regForm.emailCode) {
    toast.warning('请填写完整注册信息')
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
    toast.success('注册并登录成功')
    router.push('/dashboard')
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '注册失败')
  } finally {
    submitting.value = false
  }
}

function enterDemo() {
  auth.enterDemoMode()
  toast.success('已进入离线完整演示模式（含数学 / 物理 / 计算机 408 多学科真题档案）')
  router.push('/dashboard')
}

onMounted(() => {
  refreshCaptcha()
})
</script>

<template>
  <div class="login-page">
    <section class="showcase-panel">
      <div class="showcase-inner">
        <div class="brand-lockup">
          <span class="brand-mark">知</span>
          <span class="brand-name">知阅启思</span>
          <span class="brand-tag">AI STUDY STUDIO</span>
        </div>

        <h1 class="hero-headline">
          让每一份课程文档与试卷，<br />
          成为可溯源的认知诊断档案。
        </h1>
        <p class="hero-lead">
          融合 OpenCV 脱敏矫正、双栏结构化识别、可插拔多学科分片知识库与引用双校验引擎，
          横跨初中、高中与大学考研，把错题精准转化为先修根因图谱与 FSRS 间隔复习闭环。
        </p>

        <div class="feature-list">
          <div class="feat-card">
            <div class="feat-icon-box"><ShieldCheck :size="16" /></div>
            <div>
              <div class="feat-title">页眉隐私脱敏 · 11 表 SQL 强隔离</div>
              <div class="feat-desc">上传自动剥离 EXIF 并遮盖密封线与姓名学号，轻量零 PyTorch 容器基线。</div>
            </div>
          </div>
          <div class="feat-card">
            <div class="feat-icon-box"><BookOpenCheck :size="16" /></div>
            <div>
              <div class="feat-title">引用 ID 闭合 + 语义支撑双校验</div>
              <div class="feat-desc">每条归因角标均可回跳课标原文知识卡片，低支撑自动重试或降级拒答。</div>
            </div>
          </div>
          <div class="feat-card">
            <div class="feat-icon-box"><Sparkles :size="16" /></div>
            <div>
              <div class="feat-title">确定性掌握度 · 先修图谱 BFS 溯源</div>
              <div class="feat-desc">贝叶斯平滑与指数滑动精确追踪学情，沿交互式先修链直击薄弱根因。</div>
            </div>
          </div>
        </div>

        <div class="metric-strip num-tabular">
          <span>FAISS IndexFlatIP &lt; 1ms</span>
          <span>·</span>
          <span>引用违规率 0.00%</span>
          <span>·</span>
          <span>7 大学科分片知识包</span>
        </div>
      </div>
    </section>

    <section class="auth-panel">
      <div class="auth-card paper-card">
        <div class="auth-head">
          <h2>{{ mode === 'login' ? '登录研学工作台' : '创建个人隔离账号' }}</h2>
          <p>{{ mode === 'login' ? '输入账号进入个人错题与学情档案' : '使用邮箱验证码完成注册' }}</p>
        </div>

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
            <ArrowRight :size="15" style="margin-left: 6px" />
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
            <div class="form-item" style="width: 132px">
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
            <div class="demo-entry-sub">内置高中数学 / 高中物理 / 计算机 408 多学科试卷与先修图</div>
          </div>
          <ArrowRight :size="16" class="demo-arrow" />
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
  background: #ffffff;
}

.showcase-panel {
  background: #f8f9fa;
  border-right: 1px solid var(--border-hairline);
  padding: 52px 60px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  position: relative;
  overflow: hidden;
}

.showcase-panel::before {
  content: '';
  position: absolute;
  inset: 0;
  background-image: radial-gradient(#d4d4d8 1px, transparent 1px);
  background-size: 24px 24px;
  opacity: 0.55;
  pointer-events: none;
}

.showcase-inner {
  position: relative;
  max-width: 540px;
}

.brand-lockup {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 32px;
}

.brand-mark {
  width: 32px;
  height: 32px;
  border-radius: 8px;
  background: #18181b;
  color: #ffffff;
  font-weight: 700;
  font-size: 15px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.brand-name {
  font-size: 16px;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--ink-primary);
}

.brand-tag {
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.08em;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--brand-indigo-soft);
  color: var(--accent-indigo);
  border: 1px solid var(--accent-indigo-border);
}

.hero-headline {
  margin: 0 0 14px;
  font-size: 32px;
  font-weight: 800;
  letter-spacing: -0.035em;
  line-height: 1.24;
  color: var(--ink-primary);
}

.hero-lead {
  margin: 0 0 28px;
  font-size: 14px;
  line-height: 1.7;
  color: var(--ink-muted);
}

.feature-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.feat-card {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 13px 15px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.88);
  backdrop-filter: blur(8px);
  border: 1px solid var(--border-hairline);
  box-shadow: var(--shadow-xs);
}

.feat-icon-box {
  width: 30px;
  height: 30px;
  border-radius: 8px;
  background: var(--brand-indigo-soft);
  color: var(--accent-indigo);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  margin-top: 1px;
}

.feat-title {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ink-primary);
}

.feat-desc {
  font-size: 12.5px;
  color: var(--ink-muted);
  margin-top: 2px;
}

.metric-strip {
  margin-top: 28px;
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--ink-subtle);
}

.auth-panel {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 40px 32px;
  background: #ffffff;
}

.auth-card {
  width: 100%;
  max-width: 416px;
  padding: 28px 28px 24px;
  box-shadow: var(--shadow-float);
}

.auth-head h2 {
  margin: 0;
  font-size: 20px;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--ink-primary);
}

.auth-head p {
  margin: 4px 0 18px;
  font-size: 13px;
  color: var(--ink-muted);
}

.auth-tabs {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 4px;
  padding: 4px;
  border-radius: 9px;
  background: var(--bg-surface-muted);
  margin-bottom: 18px;
}

.auth-tabs button {
  padding: 7px 12px;
  border: none;
  border-radius: 7px;
  background: transparent;
  color: var(--ink-muted);
  font-size: 13px;
  font-weight: 600;
  font-family: var(--font-sans);
  cursor: pointer;
  transition: all 0.14s ease;
}

.auth-tabs button.active {
  background: #ffffff;
  color: var(--ink-primary);
  box-shadow: var(--shadow-xs);
}

.auth-form {
  display: flex;
  flex-direction: column;
  gap: 13px;
}

.form-item {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.form-item label {
  font-size: 12.5px;
  font-weight: 500;
  color: var(--ink-secondary);
}

.inline-row {
  display: flex;
  gap: 8px;
  align-items: flex-end;
}

.submit-btn {
  width: 100%;
  margin-top: 4px;
  height: 40px;
}

.divider {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 18px 0 14px;
  font-size: 11.5px;
  color: var(--ink-subtle);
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
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 14px;
  border-radius: 10px;
  border: 1px solid var(--accent-indigo-border);
  background: var(--brand-indigo-soft);
  color: var(--ink-primary);
  text-align: left;
  cursor: pointer;
  font-family: var(--font-sans);
  transition: all 0.15s ease;
}

.demo-entry-btn:hover {
  border-color: var(--accent-indigo);
  transform: translateY(-1px);
}

.demo-entry-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--accent-indigo);
}

.demo-entry-sub {
  font-size: 11.5px;
  color: var(--ink-muted);
  margin-top: 2px;
}

.demo-arrow {
  color: var(--accent-indigo);
  flex-shrink: 0;
}

@media (max-width: 960px) {
  .login-page {
    grid-template-columns: 1fr;
  }
  .showcase-panel {
    display: none;
  }
}
</style>

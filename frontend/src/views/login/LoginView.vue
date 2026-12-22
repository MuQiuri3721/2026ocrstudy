<script setup lang="ts">
import { onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { toast } from 'vue-sonner'
import { ArrowLeft, ArrowRight, RefreshCw } from 'lucide-vue-next'
import { api } from '@/api/client'
import { useAuthStore } from '@/stores/auth'
import { useMagnetic, useTilt } from '@/composables/useMotion'
import FlutedGlassBg from '@/components/motion/FlutedGlassBg.vue'
import Sparkles from '@/components/inspira/ui/sparkles/Sparkles.vue'
import OtpVerificationInput from '@/components/motion/OtpVerificationInput.vue'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

function getPostAuthTarget(): string {
  const raw = typeof route.query.redirect === 'string' ? route.query.redirect.trim() : ''
  if (raw.startsWith('/') && !raw.startsWith('//') && !raw.startsWith('/login')) {
    return raw
  }
  return '/dashboard'
}

const mode = ref<'login' | 'register'>('login')
const sessionExpired = ref(false)
const loginError = ref('')
const submitting = ref(false)
const smsCodeError = ref(false)
const sendingCode = ref(false)
const captchaId = ref('')
const captchaImage = ref('')
const countdown = ref(0)
let countdownTimer: ReturnType<typeof setInterval> | undefined

const loginForm = reactive({ username: '', password: '' })
const regForm = reactive({
  username: '',
  phone: '',
  email: '',
  password: '',
  captchaCode: '',
  smsCode: ''
})

const PHONE_RE = /^1[3-9]\d{9}$/

async function refreshCaptcha() {
  try {
    const res = await api.getCaptcha()
    captchaId.value = res.captchaId
    captchaImage.value = res.image
    regForm.captchaCode = ''
  } catch {
    captchaId.value = ''
    captchaImage.value = ''
  }
}

function startCountdown() {
  countdown.value = 60
  countdownTimer = setInterval(() => {
    countdown.value -= 1
    if (countdown.value <= 0 && countdownTimer) {
      clearInterval(countdownTimer)
      countdownTimer = undefined
    }
  }, 1000)
}

async function handleSendSms() {
  if (!PHONE_RE.test(regForm.phone)) {
    toast.warning('请先填写正确的手机号')
    return
  }
  if (!regForm.captchaCode.trim()) {
    toast.warning('请先填写图形验证码')
    return
  }
  sendingCode.value = true
  try {
    await api.sendSmsCode(regForm.phone, captchaId.value, regForm.captchaCode)
    toast.success('验证码已发送，请查看手机短信')
    startCountdown()
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '发送失败')
  } finally {
    sendingCode.value = false
    // 图形码在服务端已被消费（成功或失败都会用掉），必须换一张
    refreshCaptcha()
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
    toast.error(err instanceof Error ? err.message : '发送失败')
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
  loginError.value = ''
  try {
    auth.logout()
    const res = await api.login(loginForm.username, loginForm.password)
    auth.setSession(
      res.token,
      { userId: res.userId, username: res.username, email: '', nickname: res.nickname || res.username },
      false
    )
    toast.success(`欢迎回来，${res.nickname || res.username}`)
    router.push(getPostAuthTarget())
  } catch (err) {
    loginError.value = err instanceof Error ? err.message : '登录失败，请检查账号密码'
    toast.error(loginError.value)
  } finally {
    submitting.value = false
  }
}

async function handleRegister() {
  if (!regForm.username || !regForm.phone || !regForm.password) {
    toast.warning('请填写用户名、手机号与密码')
    return
  }
  if (!PHONE_RE.test(regForm.phone)) {
    toast.warning('手机号格式不正确')
    return
  }
  if (!regForm.smsCode.trim() || regForm.smsCode.trim().length < 6) {
    smsCodeError.value = true
    window.setTimeout(() => { smsCodeError.value = false }, 550)
    toast.warning('请填写完整的 6 位短信验证码')
    return
  }
  submitting.value = true
  try {
    auth.logout()
    const res = await api.register({
      username: regForm.username,
      password: regForm.password,
      email: regForm.email || undefined,
      phone: regForm.phone,
      smsCode: regForm.smsCode
    })
    auth.setSession(
      res.token,
      { userId: res.userId, username: res.username, email: regForm.email, nickname: res.nickname || res.username },
      false
    )
    toast.success('注册并登录成功')
    router.push(getPostAuthTarget())
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '注册失败')
  } finally {
    submitting.value = false
  }
}

function enterDemo() {
  auth.enterDemoMode()
  toast.success('已进入离线完整演示模式（含多学科真题档案与先修图谱）')
  router.push(getPostAuthTarget())
}

const cardRef = ref<HTMLElement | null>(null)
const demoBtnRef = ref<HTMLElement | null>(null)

useTilt(() => cardRef.value, 2.2)
useMagnetic(() => demoBtnRef.value, 0.14)

onMounted(() => {
  refreshCaptcha()
  if (sessionStorage.getItem('zhiyue_auth_expired') === '1') {
    sessionStorage.removeItem('zhiyue_auth_expired')
    sessionExpired.value = true
  }
})

onBeforeUnmount(() => {
  if (countdownTimer) clearInterval(countdownTimer)
})
</script>

<template>
  <div class="login-page">
    <section class="showcase-panel">
      <FlutedGlassBg />
      <!-- Inspira Sparkles：漂浮的冷光粒子 -->
      <Sparkles
        class="hero-sparkles"
        background="transparent"
        particle-color="#7DD3FC"
        :particle-density="95"
        :min-size="0.8"
        :max-size="2"
        :speed="1.3"
      />
      <div class="showcase-inner">
        <div class="brand-row">
          <router-link to="/" class="brand-lockup">
            <span class="brand-mark seal">知<span class="seal-ripple" aria-hidden="true" /></span>
            <span class="brand-name">知阅启思</span>
            <span class="brand-tag">纸本 · 双链 · 可溯源</span>
          </router-link>
          <router-link to="/" class="back-home-link">
            <ArrowLeft :size="14" />
            <span>返回首页</span>
          </router-link>
        </div>

        <h1 class="hero-headline">
          <span class="line-mask"><span class="line" style="--i: 0">让每一份课程文档与试卷，</span></span>
          <span class="line-mask"><span class="line" style="--i: 1">成为可溯源的认知诊断档案。</span></span>
        </h1>
        <p class="hero-lead">
          融合自动脱敏矫正、双栏结构化识别、可插拔多学科分片知识库与引用双校验引擎，
          横跨初中、高中与大学考研，把错题精准转化为先修根因图谱与间隔记忆复习闭环。
        </p>

        <div class="feature-list">
          <div class="feat-item">
            <div>
              <div class="feat-title">页眉隐私脱敏 · 个人数据强隔离</div>
              <div class="feat-desc">上传自动清除定位等隐私元数据并遮盖密封线与姓名学号，轻量化本地即可运行。</div>
            </div>
          </div>
          <div class="feat-item">
            <div>
              <div class="feat-title">引用闭合 + 语义支撑双校验</div>
              <div class="feat-desc">每条归因角标均可回跳课标原文知识卡片，低支撑自动重试或降级拒答。</div>
            </div>
          </div>
          <div class="feat-item">
            <div>
              <div class="feat-title">确定性掌握度 · 先修图谱逐层溯源</div>
              <div class="feat-desc">贝叶斯平滑与指数滑动精确追踪学情，沿交互式先修链直击薄弱根因。</div>
            </div>
          </div>
        </div>

        <div class="metric-strip num-tabular">
          <span>毫秒级知识图谱检索</span>
          <span>·</span>
          <span>引用违规率 0.00%</span>
          <span>·</span>
          <span>多学科分片知识包</span>
        </div>
      </div>
    </section>

    <section class="auth-panel">
      <div ref="cardRef" class="auth-card paper-card tilt" data-spotlight>
        <div class="auth-mobile-back">
          <router-link to="/" class="back-home-link">
            <ArrowLeft :size="14" />
            <span>返回产品首页</span>
          </router-link>
        </div>
        <div class="auth-head">
          <h2>{{ mode === 'login' ? '登录研学工作台' : '创建个人隔离账号' }}</h2>
          <p>{{ mode === 'login' ? '输入账号进入个人错题与学情档案' : '手机号 + 短信验证码完成注册，邮箱可选' }}</p>
        </div>

        <div class="auth-tabs">
          <button type="button" :class="{ active: mode === 'login' }" @click="mode = 'login'">账号登录</button>
          <button type="button" :class="{ active: mode === 'register' }" @click="mode = 'register'">手机号注册</button>
        </div>

        <p v-if="sessionExpired" class="session-expired">登录状态已过期，请重新登录</p>

        <form v-if="mode === 'login'" class="auth-form" @submit.prevent="handleLogin">
          <div class="form-item">
            <label>用户名 / 手机号</label>
            <el-input v-model="loginForm.username" placeholder="请输入用户名或手机号" size="large" />
          </div>
          <div class="form-item">
            <label>密码</label>
            <el-input v-model="loginForm.password" type="password" show-password placeholder="请输入密码" size="large" />
          </div>
          <el-button type="primary" size="large" native-type="submit" :loading="submitting" class="submit-btn sheen">
            登录研学工作台
            <ArrowRight :size="15" style="margin-left: 6px" />
          </el-button>

          <p v-if="loginError" class="login-error">{{ loginError }}</p>
        </form>

        <form v-else class="auth-form" @submit.prevent="handleRegister">
          <div class="form-item">
            <label>用户名（3–20 字符）</label>
            <el-input v-model="regForm.username" placeholder="例如 mingyuan_2026" />
          </div>

          <div class="form-item">
            <label>手机号（接收短信验证码）</label>
            <div class="inline-row">
              <el-input v-model="regForm.phone" maxlength="11" placeholder="11 位手机号" />
              <el-button :loading="sendingCode" :disabled="countdown > 0" @click="handleSendSms">
                {{ countdown > 0 ? `${countdown}s` : '获取验证码' }}
              </el-button>
            </div>
          </div>

          <div class="form-item">
            <label>图形验证码</label>
            <div class="inline-row captcha-row">
              <el-input v-model="regForm.captchaCode" maxlength="6" placeholder="输入右侧字符" />
              <img
                v-if="captchaImage"
                :src="captchaImage"
                class="captcha-img"
                alt="图形验证码"
                title="点击刷新"
                @click="refreshCaptcha"
              />
              <el-button v-else title="刷新验证码" :loading="sendingCode" @click="refreshCaptcha">
                <RefreshCw :size="14" />
              </el-button>
            </div>
            <p class="field-hint">看不清？点图片换一张；发送短信前必须先填对图形码。</p>
          </div>

          <div class="form-item">
            <label>短信验证码</label>
            <OtpVerificationInput v-model="regForm.smsCode" :error="smsCodeError" />
          </div>

          <div class="form-item">
            <label>邮箱（可选，用于通知与找回）</label>
            <div class="inline-row">
              <el-input v-model="regForm.email" placeholder="name@school.edu.cn" />
              <el-button :loading="sendingCode" @click="handleSendEmail">发邮箱码</el-button>
            </div>
          </div>

          <div class="form-item">
            <label>设置密码（至少 8 位）</label>
            <el-input v-model="regForm.password" type="password" show-password placeholder="至少 8 位字符" />
          </div>

          <el-button type="primary" size="large" native-type="submit" :loading="submitting" class="submit-btn sheen">
            创建隔离账号并登录
          </el-button>
        </form>

        <div class="divider"><span>或免配置立即评审体验</span></div>

        <button ref="demoBtnRef" type="button" class="demo-entry-btn magnetic" @click="enterDemo">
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
  grid-template-columns: 1.08fr 1fr;
  background: var(--bg-canvas);
}

.showcase-panel {
  background: #101a27;
  border-right: 1px solid var(--border-hairline);
  padding: 44px 52px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  position: relative;
  overflow: hidden;
}

.showcase-inner {
  position: relative;
  max-width: 500px;
}

.brand-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 24px;
}

.brand-lockup {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  text-decoration: none;
}

.back-home-link {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12.5px;
  color: var(--ink-muted);
  text-decoration: none;
  padding: 5px 10px;
  border-radius: 6px;
  border: 1px solid var(--border-hairline);
  transition: color 0.16s ease, border-color 0.16s ease;
}

.back-home-link:hover {
  color: var(--accent-indigo);
  border-color: var(--accent-indigo-border);
}

.auth-mobile-back {
  display: none;
  margin-bottom: 12px;
}

@media (max-width: 960px) {
  .auth-mobile-back {
    display: flex;
  }
}

.brand-mark {
  width: 30px;
  height: 30px;
  border-radius: 6px;
  background: linear-gradient(135deg, #38A8F8 0%, #1E6FC2 100%);
  color: #ffffff;
  font-family: var(--font-sans);
  font-weight: 700;
  font-size: 15px;
  line-height: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 0 14px rgba(56, 168, 248, 0.4);
}

.brand-name {
  font-family: var(--font-sans);
  font-size: 16px;
  font-weight: 700;
  letter-spacing: 0.02em;
  color: var(--ink-primary);
}

.brand-tag {
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.04em;
  padding: 2px 8px;
  border-radius: 4px;
  background: var(--brand-indigo-soft);
  color: var(--accent-indigo);
  border: 1px solid var(--accent-indigo-border);
}

.hero-headline {
  margin: 0 0 12px;
  font-family: var(--font-sans);
  font-size: 24px;
  font-weight: 700;
  letter-spacing: -0.02em;
  line-height: 1.35;
  color: var(--ink-primary);
}

.hero-lead {
  margin: 0 0 24px;
  max-width: 472px;
  font-size: 13px;
  line-height: 1.7;
  color: var(--ink-muted);
}

.feature-list {
  display: flex;
  flex-direction: column;
  border-top: 1px solid var(--border-strong);
}

.feat-item {
  display: flex;
  align-items: flex-start;
  gap: 14px;
  padding: 15px 0;
  border-bottom: 1px solid var(--border-hairline);
}

.feat-title {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ink-primary);
}

.feat-desc {
  font-size: 12.5px;
  line-height: 1.65;
  color: var(--ink-muted);
  margin-top: 3px;
}

.metric-strip {
  margin-top: 30px;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--ink-subtle);
}

.auth-panel {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 36px 28px;
  background: #162230;
  border-left: 1px solid var(--border-hairline);
}

.auth-card {
  width: 100%;
  max-width: 384px;
  padding: 24px 24px 22px;
  background: #1c2939;
  border: 1px solid #314863;
  border-radius: 10px;
  color: #eaf3fc;
  box-shadow: 0 16px 40px rgba(4, 10, 20, 0.48);
}

.auth-head h2 {
  margin: 0;
  font-family: var(--font-sans);
  font-size: 19px;
  font-weight: 700;
  letter-spacing: 0.02em;
  color: #ffffff;
}

.auth-head p {
  margin: 5px 0 18px;
  font-size: 12px;
  color: #9eb4cc;
}

.auth-tabs {
  display: flex;
  gap: 20px;
  padding: 0;
  border-radius: 0;
  background: transparent;
  border-bottom: 1px solid var(--border-hairline);
  margin-bottom: 18px;
}

.session-expired {
  margin: 0 0 14px;
  padding: 9px 12px;
  border-radius: 6px;
  background: rgba(244, 63, 94, 0.14);
  border: 1px solid rgba(244, 63, 94, 0.35);
  color: #fda4af;
  font-size: 12.5px;
  line-height: 1.5;
}

.login-error {
  margin: 12px 0 0;
  padding: 9px 12px;
  border-radius: 6px;
  background: rgba(244, 63, 94, 0.14);
  border: 1px solid rgba(244, 63, 94, 0.35);
  color: #fda4af;
  font-size: 12.5px;
  line-height: 1.5;
}

.auth-tabs button {
  padding: 0 0 9px;
  border: none;
  border-radius: 0;
  background: transparent;
  color: var(--ink-muted);
  font-size: 13px;
  font-weight: 500;
  font-family: var(--font-sans);
  cursor: pointer;
  box-shadow: none;
  transition: color 0.14s ease, box-shadow 0.14s ease;
}

.auth-tabs button.active {
  color: #64d2ff;
  background: transparent;
  box-shadow: inset 0 -2px 0 #38bdf8;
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

.captcha-row {
  align-items: center;
}

.captcha-img {
  height: 40px;
  width: 108px;
  border-radius: 8px;
  border: 1px solid var(--border-hairline);
  cursor: pointer;
  flex-shrink: 0;
  object-fit: cover;
  background: var(--bg-surface-muted);
}

.field-hint {
  margin: 0;
  font-size: 11.5px;
  line-height: 1.6;
  color: var(--ink-subtle);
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
  padding: 11px 14px;
  border-radius: 8px;
  border: 1px solid rgba(56, 189, 248, 0.34);
  background: rgba(47, 148, 234, 0.12);
  color: var(--ink-primary);
  text-align: left;
  cursor: pointer;
  font-family: var(--font-sans);
  transition: background-color 0.15s ease, border-color 0.15s ease, box-shadow 0.15s ease;
}

.demo-entry-btn:hover {
  background: rgba(47, 148, 234, 0.22);
  border-color: rgba(56, 189, 248, 0.6);
  box-shadow: 0 0 14px rgba(47, 148, 234, 0.22);
}

.demo-entry-title {
  font-size: 12.5px;
  font-weight: 600;
  color: #7cd4fd;
}

.demo-entry-sub {
  font-size: 11px;
  color: var(--ink-muted);
  margin-top: 2px;
}

.demo-arrow {
  color: #64d2ff;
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
/* ============ 扉页动效：纸墨语气 ============ */
.showcase-panel {
  position: relative;
  overflow: hidden;
  isolation: isolate;
}

.hero-bg {
  position: absolute;
  inset: -18% -12%;
  z-index: 0;
  pointer-events: none;
}

.hero-bg::before,
.hero-bg::after {
  content: '';
  position: absolute;
  border-radius: 50%;
  filter: blur(52px);
}

.hero-bg::before {
  width: 48%;
  height: 54%;
  left: 2%;
  top: 6%;
  background: radial-gradient(circle, rgba(47, 148, 234, 0.18), transparent 70%);
  animation: ink-drift 22s ease-in-out infinite alternate;
}

.hero-bg::after {
  width: 42%;
  height: 48%;
  right: 4%;
  bottom: 4%;
  background: radial-gradient(circle, rgba(45, 212, 191, 0.13), transparent 70%);
  animation: ink-drift 29s ease-in-out infinite alternate-reverse;
}

.hero-grid {
  position: absolute;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  opacity: 0.7;
  background-image: repeating-linear-gradient(90deg, var(--border-hairline) 0 1px, transparent 1px 96px);
  -webkit-mask-image: linear-gradient(180deg, transparent, #000 16%, #000 84%, transparent);
  mask-image: linear-gradient(180deg, transparent, #000 16%, #000 84%, transparent);
}

.showcase-inner {
  position: relative;
  z-index: 1;
}

.brand-lockup {
  animation: fade-rise 0.7s cubic-bezier(0.16, 1, 0.3, 1) both;
}

.brand-mark.seal {
  position: relative;
  animation: seal-stamp 0.72s cubic-bezier(0.16, 1, 0.3, 1) both;
}

.seal-ripple {
  position: absolute;
  inset: -2px;
  border: 1px solid var(--vermilion);
  border-radius: inherit;
  animation: seal-ripple 1.6s ease-out 0.4s both;
}

.hero-lead {
  animation: fade-rise 0.8s cubic-bezier(0.16, 1, 0.3, 1) both;
  animation-delay: 0.38s;
}

.feature-list .feat-item {
  animation: fade-rise 0.7s cubic-bezier(0.16, 1, 0.3, 1) both;
}

.feature-list .feat-item:nth-child(1) {
  animation-delay: 0.5s;
}

.feature-list .feat-item:nth-child(2) {
  animation-delay: 0.58s;
}

.feature-list .feat-item:nth-child(3) {
  animation-delay: 0.66s;
}

.metric-strip {
  animation: fade-rise 0.7s cubic-bezier(0.16, 1, 0.3, 1) both;
  animation-delay: 0.8s;
}

.auth-card {
  opacity: 1;
}

.auth-card:focus-within {
  transform: none !important;
}

@keyframes card-fade {
  from {
    opacity: 0;
  }
  to {
    opacity: 1;
  }
}
.hero-cursor {
  position: absolute;
  inset: 0;
  z-index: 0;
  opacity: 0.9;
}

.showcase-inner {
  position: relative;
  z-index: 2;
}

/* Inspira Sparkles 粒子层：在玻璃背景之上、文案之下 */
.hero-sparkles {
  position: absolute;
  inset: 0;
  z-index: 1;
  pointer-events: none;
  opacity: 0.7;
}
</style>

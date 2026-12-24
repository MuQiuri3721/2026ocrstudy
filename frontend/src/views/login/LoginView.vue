<script setup lang="ts">
import { onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { toast } from 'vue-sonner'
import { ArrowLeft, ArrowRight, RefreshCw, ShieldCheck } from 'lucide-vue-next'
import { api } from '@/api/client'
import { useAuthStore } from '@/stores/auth'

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

const mode = ref<'login' | 'register'>(
  route.query.mode === 'register' ? 'register' : 'login'
)
const sessionExpired = ref(false)
const loginError = ref('')
const regError = ref('')
const submitting = ref(false)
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

function switchMode(next: 'login' | 'register') {
  mode.value = next
  loginError.value = ''
  regError.value = ''
}

watch(
  () => route.query.mode,
  (val) => {
    if (val === 'register' || val === 'login') {
      switchMode(val)
    }
  }
)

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
  if (countdownTimer) {
    clearInterval(countdownTimer)
    countdownTimer = undefined
  }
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
  const phone = regForm.phone.trim()
  if (!PHONE_RE.test(phone)) {
    toast.warning('请先填写正确的 11 位手机号')
    return
  }
  if (!captchaId.value) {
    toast.warning('图形验证码尚未加载，正在刷新，请稍后再试')
    void refreshCaptcha()
    return
  }
  if (!regForm.captchaCode.trim()) {
    toast.warning('请先填写右侧图形验证码')
    return
  }
  sendingCode.value = true
  try {
    await api.sendSmsCode(phone, captchaId.value, regForm.captchaCode.trim())
    toast.success('短信验证码已发送，请注意查收')
    startCountdown()
  } catch (err) {
    toast.error(err instanceof Error ? err.message : '短信发送失败')
  } finally {
    sendingCode.value = false
    void refreshCaptcha()
  }
}

async function handleLogin() {
  if (!loginForm.username.trim() || !loginForm.password) {
    toast.warning('请输入账号与密码')
    return
  }
  submitting.value = true
  loginError.value = ''
  try {
    const res = await api.login(loginForm.username.trim(), loginForm.password)
    auth.setSession(
      res.token,
      {
        userId: res.userId,
        username: res.username,
        email: '',
        nickname: res.nickname || res.username
      },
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
  regError.value = ''
  if (!regForm.username.trim() || !regForm.phone.trim() || !regForm.password) {
    toast.warning('请填写用户名、手机号与密码')
    return
  }
  if (!PHONE_RE.test(regForm.phone.trim())) {
    toast.warning('手机号格式不正确')
    return
  }
  if (regForm.password.length < 8) {
    toast.warning('密码长度不能少于 8 位')
    return
  }
  if (regForm.smsCode.trim().length < 6) {
    toast.warning('请填写完整的 6 位短信验证码')
    return
  }
  submitting.value = true
  try {
    const res = await api.register({
      username: regForm.username.trim(),
      password: regForm.password,
      email: regForm.email.trim() || undefined,
      phone: regForm.phone.trim(),
      smsCode: regForm.smsCode.trim()
    })
    auth.setSession(
      res.token,
      {
        userId: res.userId,
        username: res.username,
        email: regForm.email.trim(),
        nickname: res.nickname || res.username
      },
      false
    )
    toast.success('注册并登录成功')
    router.push(getPostAuthTarget())
  } catch (err) {
    regError.value = err instanceof Error ? err.message : '注册失败，请检查填写内容'
    toast.error(regError.value)
  } finally {
    submitting.value = false
  }
}

function enterDemo() {
  auth.enterDemoMode()
  toast.success('已进入离线完整演示模式（含多学科真题档案与先修图谱）')
  router.push(getPostAuthTarget())
}

onMounted(() => {
  void refreshCaptcha()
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
  <div class="archival-login archival-surface">
    <!-- 左栏：研学书案扉页 -->
    <aside class="folio-pane">
      <div class="folio-inner">
        <header class="folio-top">
          <router-link to="/" class="folio-brand">
            <span class="folio-seal">知</span>
            <span class="folio-brand-text">
              <strong>知阅启思</strong>
              <small>纸本双链可溯源工作台</small>
            </span>
          </router-link>
          <router-link to="/" class="folio-back">
            <ArrowLeft :size="14" />
            <span>返回首页</span>
          </router-link>
        </header>

        <div class="folio-copy">
          <h1 class="folio-title">
            让每一份课程文档与试卷，<br />成为可溯源的认知档案。
          </h1>
          <p class="folio-lead">
            上传即自动剥离定位元数据并遮盖页眉密封线；逐题批注经双校验锚定课标知识卡，并沿先修链直击薄弱根因。
          </p>
        </div>

        <!-- 实拍试卷标本卡：强化纸本归因质感 -->
        <figure class="specimen-card">
          <div class="specimen-frame">
            <img
              src="/samples/college-math-real-processed.png"
              alt="高等数学实拍扫描脱敏与朱批框样卷"
              class="specimen-img"
            />
            <span class="specimen-stamp">
              <ShieldCheck :size="12" />
              <span>引用闭合 100% 溯源</span>
            </span>
          </div>
          <figcaption class="specimen-meta">
            <span>《高等数学 a-2》实拍脱敏样本</span>
            <span class="num-tabular">OpenCV 矫正 + 双校验</span>
          </figcaption>
        </figure>

        <ul class="folio-points">
          <li>
            <span class="pt-idx num-tabular">01</span>
            <div>
              <strong>页眉隐私脱敏与个人数据隔离</strong>
              <p>多租户隔离所有试卷、错题归因、FSRS 复习队列与双链笔记。</p>
            </div>
          </li>
          <li>
            <span class="pt-idx num-tabular">02</span>
            <div>
              <strong>ID 闭合与语义支撑双校验</strong>
              <p>每条诊断角标回跳教材原文知识卡片，低支撑自动重试或拒答。</p>
            </div>
          </li>
        </ul>
      </div>
    </aside>

    <!-- 右栏：宣纸表单区 -->
    <main class="form-pane">
      <div class="paper-auth-card">
        <div class="mobile-nav">
          <router-link to="/" class="folio-brand">
            <span class="folio-seal">知</span>
            <span class="folio-brand-text">
              <strong>知阅启思</strong>
            </span>
          </router-link>
          <router-link to="/" class="folio-back">
            <ArrowLeft :size="14" />
            <span>返回首页</span>
          </router-link>
        </div>

        <div class="card-head">
          <h2>{{ mode === 'login' ? '登录研学工作台' : '创建个人隔离账号' }}</h2>
          <p>{{ mode === 'login' ? '输入账号进入个人错题归因与学情档案' : '手机号 + 短信验证码完成注册，邮箱可选' }}</p>
        </div>

        <div class="auth-tabs" role="tablist">
          <button
            type="button"
            role="tab"
            :aria-selected="mode === 'login'"
            :class="{ active: mode === 'login' }"
            @click="switchMode('login')"
          >
            账号登录
          </button>
          <button
            type="button"
            role="tab"
            :aria-selected="mode === 'register'"
            :class="{ active: mode === 'register' }"
            @click="switchMode('register')"
          >
            手机号注册
          </button>
        </div>

        <p v-if="sessionExpired" class="alert-banner">登录状态已过期，请重新登录。</p>

        <form v-if="mode === 'login'" class="auth-form" @submit.prevent="handleLogin">
          <div class="field-group">
            <label for="login-username">用户名 / 手机号</label>
            <el-input
              id="login-username"
              v-model="loginForm.username"
              placeholder="请输入用户名或手机号"
              size="large"
              autocomplete="username"
            />
          </div>
          <div class="field-group">
            <label for="login-password">密码</label>
            <el-input
              id="login-password"
              v-model="loginForm.password"
              type="password"
              show-password
              placeholder="请输入密码"
              size="large"
              autocomplete="current-password"
            />
          </div>

          <p v-if="loginError" class="alert-banner">{{ loginError }}</p>

          <button type="submit" class="btn-primary-prussian" :disabled="submitting">
            <span>{{ submitting ? '正在验证登录…' : '登录研学工作台' }}</span>
            <ArrowRight :size="15" />
          </button>
        </form>

        <form v-else class="auth-form" @submit.prevent="handleRegister">
          <div class="field-group">
            <label for="reg-username">用户名（3 到 20 字符）</label>
            <el-input
              id="reg-username"
              v-model="regForm.username"
              placeholder="例如 study_2026"
              autocomplete="username"
            />
          </div>

          <div class="field-group">
            <label for="reg-phone">手机号（接收短信验证码）</label>
            <div class="inline-row">
              <el-input
                id="reg-phone"
                v-model="regForm.phone"
                maxlength="11"
                placeholder="11 位手机号"
                autocomplete="tel"
              />
              <button
                type="button"
                class="btn-outline-paper"
                :disabled="sendingCode || countdown > 0"
                @click="handleSendSms"
              >
                {{ countdown > 0 ? `${countdown}s` : sendingCode ? '发送中' : '获取验证码' }}
              </button>
            </div>
          </div>

          <div class="field-group">
            <label for="reg-captcha">图形验证码</label>
            <div class="inline-row">
              <el-input
                id="reg-captcha"
                v-model="regForm.captchaCode"
                maxlength="6"
                placeholder="输入右侧字符"
              />
              <img
                v-if="captchaImage"
                :src="captchaImage"
                class="captcha-img"
                alt="图形验证码"
                title="点击刷新图形验证码"
                @click="refreshCaptcha"
              />
              <button
                v-else
                type="button"
                class="btn-outline-paper"
                title="刷新验证码"
                @click="refreshCaptcha"
              >
                <RefreshCw :size="14" />
              </button>
            </div>
            <span class="field-note">点击图片可刷新；获取短信验证码前须先填写图形码。</span>
          </div>

          <div class="field-group">
            <label for="reg-sms">6 位短信验证码</label>
            <el-input
              id="reg-sms"
              v-model="regForm.smsCode"
              maxlength="6"
              placeholder="请输入 6 位数字验证码"
              autocomplete="one-time-code"
            />
          </div>

          <div class="field-group">
            <label for="reg-email">邮箱（可选，用于档案通知与找回）</label>
            <el-input
              id="reg-email"
              v-model="regForm.email"
              placeholder="name@example.com"
              autocomplete="email"
            />
          </div>

          <div class="field-group">
            <label for="reg-password">设置密码（至少 8 位）</label>
            <el-input
              id="reg-password"
              v-model="regForm.password"
              type="password"
              show-password
              placeholder="至少 8 位字符"
              autocomplete="new-password"
            />
          </div>

          <p v-if="regError" class="alert-banner">{{ regError }}</p>

          <button type="submit" class="btn-primary-prussian" :disabled="submitting">
            <span>{{ submitting ? '正在创建账号…' : '创建隔离账号并登录' }}</span>
            <ArrowRight :size="15" />
          </button>
        </form>

        <div class="card-divider"><span>或免配置体验完整工作台</span></div>

        <button type="button" class="btn-demo-archival" @click="enterDemo">
          <div>
            <strong>一键进入离线完整演示模式</strong>
            <small>内置高数实拍卷 / 高中物理 / 计算机 408 与先修溯源图</small>
          </div>
          <ArrowRight :size="15" />
        </button>
      </div>
    </main>
  </div>
</template>

<style scoped>
.archival-login {
  min-height: 100vh;
  display: grid;
  grid-template-columns: minmax(0, 1.04fr) minmax(0, 1fr);
  background: var(--ed-bg);
  color: var(--ed-ink);
  font-family: var(--font-sans);

  /* 覆写 Element Plus 变量为浅纸高对比配色，不受工作台暗色主题影响 */
  --el-color-primary: var(--ed-prussian);
  --el-text-color-primary: var(--ed-ink);
  --el-text-color-regular: var(--ed-ink-2);
  --el-text-color-secondary: var(--ed-ink-4);
  --el-text-color-placeholder: var(--ed-ink-placeholder);
  --el-border-color: var(--ed-line-strong);
  --el-border-color-hover: var(--ed-prussian-border);
  --el-fill-color-blank: var(--ed-input-bg);
  --el-bg-color: var(--ed-paper);
}

.paper-auth-card :deep(.el-input__wrapper) {
  background-color: var(--ed-input-bg) !important;
  box-shadow: 0 0 0 1px var(--ed-line-strong) inset !important;
}

.paper-auth-card :deep(.el-input__wrapper.is-focus) {
  box-shadow: 0 0 0 1px var(--ed-prussian) inset !important;
}

.paper-auth-card :deep(.el-input__inner) {
  color: var(--ed-ink) !important;
}

.paper-auth-card :deep(.el-input__inner::placeholder) {
  color: var(--ed-ink-placeholder);
}

.archival-login button:focus-visible,
.archival-login a:focus-visible {
  outline: 2px solid var(--ed-prussian);
  outline-offset: 2px;
}

.folio-pane {
  background: var(--ed-alt);
  border-right: 1px solid var(--ed-line);
  padding: 36px 48px;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

.folio-inner {
  max-width: 500px;
  margin: 0 auto;
  width: 100%;
}

.folio-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 28px;
}

.folio-brand {
  display: inline-flex;
  align-items: center;
  gap: 12px;
  text-decoration: none;
  color: var(--ed-ink);
}

.folio-seal {
  width: 32px;
  height: 32px;
  border-radius: 7px;
  background: var(--ed-prussian);
  color: var(--ed-on-accent);
  font-family: var(--font-sans);
  font-weight: 700;
  font-size: 16px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.folio-brand-text {
  display: flex;
  flex-direction: column;
  line-height: 1.2;
}

.folio-brand-text strong {
  font-family: var(--font-sans);
  font-size: 16px;
  font-weight: 700;
  color: var(--ed-ink);
}

.folio-brand-text small {
  font-size: 11px;
  color: var(--ed-ink-4);
}

.folio-back {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12.5px;
  color: var(--ed-ink-3);
  text-decoration: none;
  padding: 4px 12px;
  border-radius: 6px;
  border: 1px solid var(--ed-line-strong);
  background: var(--ed-paper-soft);
  transition: border-color 0.15s ease, color 0.15s ease, background-color 0.15s ease;
}

.folio-back:hover {
  color: var(--ed-prussian-text);
  border-color: var(--ed-prussian-border);
  background: var(--ed-paper);
}

.folio-title {
  margin: 0 0 12px;
  font-family: var(--font-sans);
  font-size: 26px;
  font-weight: 700;
  letter-spacing: -0.015em;
  line-height: 1.32;
  text-wrap: balance;
  color: var(--ed-ink);
}

.folio-lead {
  margin: 0 0 24px;
  font-size: 13.5px;
  line-height: 1.72;
  color: var(--ed-ink-3);
}

.specimen-card {
  margin: 0 0 24px;
  padding: 12px;
  background: var(--ed-paper);
  border: 1px solid var(--ed-line-strong);
  border-radius: 8px;
}

.specimen-frame {
  position: relative;
  height: 152px;
  overflow: hidden;
  border-radius: 6px;
  border: 1px solid var(--ed-line);
  background: var(--ed-white);
}

.specimen-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: center 44%;
}

.specimen-stamp {
  position: absolute;
  right: 12px;
  bottom: 12px;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 8px;
  border-radius: 4px;
  background: var(--ed-paper-glass);
  border: 1px solid var(--ed-celadon-border);
  color: var(--ed-celadon);
  font-size: 11px;
  font-weight: 600;
}

.specimen-meta {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 8px;
  padding: 0 4px;
  font-size: 11.5px;
  color: var(--ed-ink-4);
}

.folio-points {
  list-style: none;
  margin: 0;
  padding: 0;
  border-top: 1px solid var(--ed-line-strong);
}

.folio-points li {
  display: flex;
  gap: 12px;
  padding: 12px 0;
  border-bottom: 1px solid var(--ed-line);
}

.pt-idx {
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 600;
  color: var(--ed-vermilion-dark);
  padding-top: 2px;
}

.folio-points strong {
  display: block;
  font-size: 13px;
  font-weight: 600;
  color: var(--ed-ink);
}

.folio-points p {
  margin: 4px 0 0;
  font-size: 12px;
  line-height: 1.6;
  color: var(--ed-ink-4);
}

.form-pane {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 36px 28px;
}

.paper-auth-card {
  width: 100%;
  max-width: 404px;
  padding: 28px 28px 24px;
  background: var(--ed-paper);
  border: 1px solid var(--ed-line-strong);
  border-radius: 10px;
  box-shadow: var(--ed-shadow-card);
}

.mobile-nav {
  display: none;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--ed-line);
}

.card-head h2 {
  margin: 0;
  font-family: var(--font-sans);
  font-size: 21px;
  font-weight: 700;
  text-wrap: balance;
  color: var(--ed-ink);
}

.card-head p {
  margin: 4px 0 16px;
  font-size: 12.5px;
  color: var(--ed-ink-4);
}

.auth-tabs {
  display: flex;
  gap: 24px;
  border-bottom: 1px solid var(--ed-line);
  margin-bottom: 16px;
}

.auth-tabs button {
  padding: 0 0 8px;
  border: none;
  background: transparent;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ed-ink-4);
  cursor: pointer;
  position: relative;
  transition: color 0.15s ease;
}

.auth-tabs button.active {
  color: var(--ed-prussian-text);
}

.auth-tabs button.active::after {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  bottom: -1px;
  height: 2px;
  background: var(--ed-prussian);
}

.alert-banner {
  margin: 0 0 12px;
  padding: 8px 12px;
  border-radius: 6px;
  background: var(--ed-vermilion-wash);
  border: 1px solid var(--ed-vermilion-border);
  color: var(--ed-vermilion-dark);
  font-size: 12.5px;
  line-height: 1.5;
}

.auth-form {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.field-group {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.field-group label {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ed-ink-2);
}

.inline-row {
  display: flex;
  gap: 8px;
  align-items: center;
}

.captcha-img {
  height: 36px;
  width: 104px;
  border-radius: 6px;
  border: 1px solid var(--ed-line-strong);
  cursor: pointer;
  flex-shrink: 0;
  object-fit: cover;
  background: var(--ed-input-bg);
}

.field-note {
  font-size: 11.5px;
  color: var(--ed-ink-4);
}

.btn-outline-paper {
  height: 32px;
  padding: 0 12px;
  border-radius: 6px;
  border: 1px solid var(--ed-line-strong);
  background: var(--ed-input-bg);
  color: var(--ed-prussian-text);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
  flex-shrink: 0;
  transition: background-color 0.15s ease, border-color 0.15s ease;
}

.btn-outline-paper:hover:not(:disabled) {
  background: var(--ed-alt);
  border-color: var(--ed-prussian-border);
}

.btn-outline-paper:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.btn-primary-prussian {
  width: 100%;
  height: 42px;
  margin-top: 4px;
  border: none;
  border-radius: 6px;
  background: var(--ed-prussian);
  color: var(--ed-on-accent);
  font-size: 14px;
  font-weight: 600;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  white-space: nowrap;
  cursor: pointer;
  transition: background-color 0.16s ease, transform 0.12s ease;
}

.btn-primary-prussian:hover:not(:disabled) {
  background: var(--ed-prussian-hover);
}

.btn-primary-prussian:active:not(:disabled) {
  transform: scale(0.985);
}

.btn-primary-prussian:disabled {
  opacity: 0.65;
  cursor: wait;
}

.card-divider {
  display: flex;
  align-items: center;
  gap: 12px;
  margin: 16px 0 12px;
  font-size: 11.5px;
  color: var(--ed-ink-4);
}

.card-divider::before,
.card-divider::after {
  content: '';
  flex: 1;
  height: 1px;
  background: var(--ed-line);
}

.btn-demo-archival {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 16px;
  border-radius: 8px;
  border: 1px solid var(--ed-prussian-border);
  background: var(--ed-alt-soft);
  color: var(--ed-ink);
  text-align: left;
  cursor: pointer;
  transition: background-color 0.15s ease, border-color 0.15s ease, transform 0.12s ease;
}

.btn-demo-archival:hover {
  background: var(--ed-alt-hover);
  border-color: var(--ed-prussian);
}

.btn-demo-archival:active {
  transform: scale(0.988);
}

.btn-demo-archival strong {
  display: block;
  font-size: 13px;
  font-weight: 600;
  color: var(--ed-prussian-text);
}

.btn-demo-archival small {
  display: block;
  margin-top: 4px;
  font-size: 11px;
  color: var(--ed-ink-4);
}

@media (max-width: 960px) {
  .archival-login {
    grid-template-columns: minmax(0, 1fr);
  }
  .folio-pane {
    display: none;
  }
  .mobile-nav {
    display: flex;
  }
  .form-pane {
    padding: 20px 16px;
  }
  .paper-auth-card {
    padding: 20px 20px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .folio-back,
  .auth-tabs button,
  .btn-outline-paper,
  .btn-primary-prussian,
  .btn-demo-archival {
    transition: none;
  }
}
</style>

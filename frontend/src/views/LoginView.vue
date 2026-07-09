<script setup lang="ts">
import { computed, onBeforeUnmount, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useFormStore } from '@/stores/form'
import { ApiError } from '@/services/http'

type Mode = 'code' | 'password' | 'register'

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()
const form = useFormStore()

const mode = ref<Mode>('code')
const email = ref('')
const password = ref('')
const code = ref('')
const nickname = ref('')
const submitting = ref(false)
const sendingCode = ref(false)
const errorMsg = ref('')
const infoMsg = ref('')
const countdown = ref(0)
let timer: number | undefined

const emailValid = computed(() => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.value))
const passwordValid = computed(() => password.value.length >= 6)
const codeValid = computed(() => /^\d{6}$/.test(code.value))

const canSendCode = computed(() => emailValid.value && countdown.value === 0 && !sendingCode.value)
const canSubmit = computed(() => {
  if (submitting.value) return false
  if (!emailValid.value) return false
  if (mode.value === 'code') return codeValid.value
  if (mode.value === 'password') return passwordValid.value
  return codeValid.value && passwordValid.value
})

function switchMode(m: Mode) {
  mode.value = m
  errorMsg.value = ''
  infoMsg.value = ''
}

function startCountdown(sec: number) {
  countdown.value = sec
  timer = window.setInterval(() => {
    countdown.value -= 1
    if (countdown.value <= 0 && timer) {
      window.clearInterval(timer)
      timer = undefined
    }
  }, 1000)
}

onBeforeUnmount(() => {
  if (timer) window.clearInterval(timer)
})

async function handleSendCode() {
  if (!canSendCode.value) return
  errorMsg.value = ''
  infoMsg.value = ''
  sendingCode.value = true
  try {
    const purpose = mode.value === 'register' ? 'register' : 'login'
    await auth.sendCode(email.value.trim(), purpose)
    infoMsg.value = '验证码已发送，请注意查收邮件（也检查垃圾邮件）'
    startCountdown(60)
  } catch (e) {
    errorMsg.value = e instanceof ApiError ? e.message : '发送失败，请稍后重试'
  } finally {
    sendingCode.value = false
  }
}

async function handleSubmit() {
  if (!canSubmit.value) return
  errorMsg.value = ''
  infoMsg.value = ''
  submitting.value = true
  try {
    if (mode.value === 'code') {
      await auth.loginWithCode(email.value.trim(), code.value.trim())
    } else if (mode.value === 'password') {
      await auth.loginWithPassword(email.value.trim(), password.value)
    } else {
      await auth.register(email.value.trim(), code.value.trim(), password.value, nickname.value.trim())
    }

    // 登录成功后，从服务器拉档案并覆盖本地表单
    await form.hydrateFromServer()

    const next = (route.query.redirect as string) || '/home'
    router.replace(next)
  } catch (e) {
    errorMsg.value = e instanceof ApiError ? e.message : '操作失败'
  } finally {
    submitting.value = false
  }
}

function skipLogin() {
  auth.clear()
  router.replace('/home')
}
</script>

<template>
  <div class="page">
    <div class="header">
      <div class="brand-icon">🎓</div>
      <h1 class="brand-title">高考志愿填报助手</h1>
      <p class="brand-sub">登录后自动同步你的历史填报信息</p>
    </div>

    <div class="tabs">
      <button :class="['tab', { active: mode === 'code' }]" @click="switchMode('code')">验证码登录</button>
      <button :class="['tab', { active: mode === 'password' }]" @click="switchMode('password')">密码登录</button>
      <button :class="['tab', { active: mode === 'register' }]" @click="switchMode('register')">注册</button>
    </div>

    <div class="form">
      <label class="field">
        <span class="label">邮箱</span>
        <input
          v-model.trim="email"
          type="email"
          placeholder="your_email@qq.com"
          autocomplete="email"
        />
      </label>

      <label v-if="mode !== 'password'" class="field">
        <span class="label">验证码</span>
        <div class="code-row">
          <input v-model.trim="code" inputmode="numeric" maxlength="6" placeholder="6 位验证码" />
          <button
            class="btn-small"
            :disabled="!canSendCode"
            @click="handleSendCode"
          >
            {{ sendingCode ? '发送中…' : countdown > 0 ? `${countdown}s` : '获取验证码' }}
          </button>
        </div>
      </label>

      <label v-if="mode !== 'code'" class="field">
        <span class="label">密码</span>
        <input v-model="password" type="password" placeholder="至少 6 位" autocomplete="current-password" />
      </label>

      <label v-if="mode === 'register'" class="field">
        <span class="label">昵称（可选）</span>
        <input v-model.trim="nickname" placeholder="留空则用邮箱前缀" maxlength="32" />
      </label>

      <div v-if="errorMsg" class="msg error">⚠️ {{ errorMsg }}</div>
      <div v-else-if="infoMsg" class="msg info">ℹ️ {{ infoMsg }}</div>

      <button
        class="btn primary"
        :disabled="!canSubmit"
        @click="handleSubmit"
      >
        {{ submitting ? '处理中…' : mode === 'register' ? '注册并登录' : '登录' }}
      </button>

      <div class="divider"><span>或</span></div>

      <button class="btn guest" @click="skipLogin">👤 游客访问（不登录）</button>

      <div class="hint">
        <span v-if="mode === 'code'">首次使用验证码登录会自动创建账号</span>
        <span v-else-if="mode === 'password'">忘记密码？切换到"验证码登录"即可</span>
        <span v-else>已有账号可直接登录</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.page {
  min-height: 100%;
  padding: 56px 28px 40px;
  background: linear-gradient(180deg, var(--warm-50), #ffffff);
  display: flex;
  flex-direction: column;
}
.header { text-align: center; margin-bottom: 24px; }
.brand-icon { font-size: 44px; }
.brand-title {
  font-size: 22px;
  font-weight: 800;
  margin-top: 8px;
  background: linear-gradient(135deg, var(--sunrise-600), var(--sky-600));
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}
.brand-sub { font-size: 13px; color: var(--slate-500); margin-top: 6px; }

.tabs {
  display: flex;
  gap: 6px;
  padding: 4px;
  background: var(--slate-100);
  border-radius: var(--radius-full);
  margin-bottom: 22px;
}
.tab {
  flex: 1;
  padding: 9px 4px;
  border-radius: var(--radius-full);
  font-size: 13px;
  font-weight: 600;
  color: var(--slate-500);
  transition: all 0.25s var(--ease-out-expo);
}
.tab.active {
  background: white;
  color: var(--sunrise-600);
  box-shadow: var(--shadow-sm);
}

.form { display: flex; flex-direction: column; gap: 14px; }
.field { display: flex; flex-direction: column; gap: 6px; }
.field .label {
  font-size: 12px;
  color: var(--slate-500);
  font-weight: 600;
  letter-spacing: 0.3px;
}
.field input {
  padding: 12px 14px;
  border-radius: var(--radius-md);
  border: 1px solid var(--slate-200);
  background: white;
  font-size: 15px;
  color: var(--slate-900);
  outline: none;
  transition: all 0.2s;
}
.field input:focus {
  border-color: var(--sunrise-400);
  box-shadow: 0 0 0 3px rgba(249, 115, 22, 0.15);
}

.code-row { display: flex; gap: 8px; }
.code-row input { flex: 1; }
.btn-small {
  padding: 0 14px;
  border-radius: var(--radius-md);
  background: linear-gradient(135deg, var(--sunrise-500), var(--sunrise-600));
  color: white;
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
  min-width: 100px;
}
.btn-small:disabled {
  background: var(--slate-200);
  color: var(--slate-400);
  cursor: not-allowed;
}

.msg {
  font-size: 12px;
  padding: 8px 10px;
  border-radius: var(--radius-sm);
  line-height: 1.5;
}
.msg.error { background: #fef2f2; color: #b91c1c; }
.msg.info { background: #eff6ff; color: #1d4ed8; }

.btn {
  padding: 14px 20px;
  border-radius: var(--radius-full);
  font-size: 15px;
  font-weight: 600;
  transition: all 0.25s var(--ease-out-expo);
  margin-top: 4px;
}
.btn:active:not(:disabled) { transform: scale(0.98); }
.btn.primary {
  background: linear-gradient(135deg, var(--sunrise-500), var(--sunrise-600));
  color: white;
  box-shadow: 0 6px 20px rgba(249, 115, 22, 0.35);
}
.btn.primary:disabled {
  background: var(--slate-200);
  color: var(--slate-400);
  box-shadow: none;
  cursor: not-allowed;
}
.btn.ghost {
  background: transparent;
  color: var(--slate-500);
  font-size: 13px;
  font-weight: 500;
}
.btn.guest {
  background: white;
  color: var(--slate-700);
  border: 1.5px solid var(--slate-200);
  font-size: 15px;
  font-weight: 600;
}
.btn.guest:active { transform: scale(0.98); background: var(--slate-50); }

.divider {
  display: flex;
  align-items: center;
  gap: 12px;
  margin: 6px 0 2px;
  color: var(--slate-300);
  font-size: 11px;
}
.divider::before,
.divider::after {
  content: '';
  flex: 1;
  height: 1px;
  background: var(--slate-100);
}

.hint {
  text-align: center;
  font-size: 11px;
  color: var(--slate-400);
  margin-top: 10px;
}
</style>

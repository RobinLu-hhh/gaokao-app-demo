<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useFormStore } from '@/stores/form'
import { useAuthStore } from '@/stores/auth'
import { copy } from '@/config'

const router = useRouter()
const form = useFormStore()
const auth = useAuthStore()
const splash = copy.splash
const hydrating = ref(false)

const hasDraft = ref(!!form.province || !!form.score)

onMounted(async () => {
  // 已登录：静默从服务器拉一次档案；成功且非空则覆盖本地草稿
  if (auth.isLoggedIn) {
    hydrating.value = true
    try {
      const ok = await form.hydrateFromServer()
      if (ok) hasDraft.value = true
    } finally {
      hydrating.value = false
    }
  }
})

function start() {
  form.setStep(1)
  router.push('/step/1')
}

function resume() {
  form.setStep(form.currentStep || 1)
  router.push(`/step/${form.currentStep || 1}`)
}

function resetAndStart() {
  form.reset()
  form.setStep(1)
  router.push('/step/1')
}

function goLogin() {
  router.push('/')
}

function logout() {
  auth.logout()
  form.reset()
  hasDraft.value = false
  router.push('/')
}
</script>

<template>
  <div class="splash">
    <div class="top-bar">
      <template v-if="auth.isLoggedIn">
        <span class="user-chip">
          <span class="avatar">{{ (auth.user?.nickname || auth.user?.email || '?').charAt(0).toUpperCase() }}</span>
          <span class="name">{{ auth.user?.nickname || auth.user?.email }}</span>
        </span>
        <button class="link" @click="logout">退出</button>
      </template>
      <template v-else>
        <span></span>
        <button class="link" @click="goLogin">登录 / 注册</button>
      </template>
    </div>

    <div
      class="hero"
      v-motion
      :initial="{ opacity: 0, y: 24, scale: 0.96 }"
      :enter="{ opacity: 1, y: 0, scale: 1, transition: { duration: 520, delay: 80 } }"
    >
      <div class="brand-icon">{{ splash.brandIcon }}</div>
      <h1 class="brand-title">{{ splash.brandTitle }}</h1>
      <p class="brand-tag">{{ splash.brandTag }}</p>
      <p v-if="hydrating" class="hint">正在从云端同步你的历史填报…</p>
    </div>

    <div
      class="feature-list"
      v-motion
      :initial="{ opacity: 0, y: 20 }"
      :enter="{ opacity: 1, y: 0, transition: { duration: 460, delay: 260 } }"
    >
      <div v-for="feature in splash.features" :key="feature" class="feature-item">
        <span class="dot"></span>
        <span>{{ feature }}</span>
      </div>
    </div>

    <div
      class="actions"
      v-motion
      :initial="{ opacity: 0, y: 16 }"
      :enter="{ opacity: 1, y: 0, transition: { duration: 420, delay: 440 } }"
    >
      <button v-if="hasDraft" class="btn primary" @click="resume">继续填写（第 {{ form.currentStep || 1 }} 步）</button>
      <button v-if="hasDraft" class="btn ghost" @click="resetAndStart">重新开始</button>
      <button v-else class="btn primary" @click="start">开始探索</button>
      <button v-if="!auth.isLoggedIn" class="btn ghost small" @click="goLogin">已有账号？登录后自动同步 →</button>
    </div>
  </div>
</template>

<style scoped>
.splash {
  flex: 1;
  padding: max(56px, env(safe-area-inset-top, 20px)) 32px 40px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  background: linear-gradient(180deg, var(--warm-50), #ffffff);
}
.top-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-height: 32px;
  margin-bottom: 40px;
}
.user-chip {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  background: white;
  padding: 4px 12px 4px 4px;
  border-radius: var(--radius-full);
  border: 1px solid var(--slate-100);
  max-width: 60%;
}
.avatar {
  width: 26px;
  height: 26px;
  border-radius: 50%;
  background: linear-gradient(135deg, var(--sunrise-400), var(--sunrise-600));
  color: white;
  font-weight: 700;
  font-size: 13px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}
.user-chip .name {
  font-size: 12px;
  color: var(--slate-700);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.link {
  background: transparent;
  color: var(--sunrise-600);
  font-size: 13px;
  font-weight: 600;
  padding: 4px 8px;
}

.hero { text-align: center; }
.brand-icon {
  font-size: 64px;
  animation: float 3s ease-in-out infinite;
}
.brand-title {
  font-size: 32px;
  font-weight: 800;
  color: var(--slate-900);
  margin-top: 16px;
  letter-spacing: -0.5px;
  background: linear-gradient(135deg, var(--sunrise-600), var(--sky-600));
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}
.brand-tag {
  font-size: 15px;
  color: var(--slate-500);
  margin-top: 12px;
}
.hint {
  margin-top: 10px;
  font-size: 12px;
  color: var(--sky-600);
}
.feature-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
  margin: 32px 0;
}
.feature-item {
  display: flex;
  align-items: center;
  gap: 12px;
  font-size: 14px;
  color: var(--slate-700);
}
.dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: linear-gradient(135deg, var(--sunrise-500), var(--gold-500));
}
.actions {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.btn {
  padding: 16px 24px;
  border-radius: var(--radius-full);
  font-size: 16px;
  font-weight: 600;
  transition: all 0.25s var(--ease-out-expo);
}
.btn:active { transform: scale(0.97); }
.btn.primary {
  background: linear-gradient(135deg, var(--sunrise-500), var(--sunrise-600));
  color: white;
  box-shadow: 0 6px 20px rgba(249,115,22,0.35);
}
.btn.ghost {
  background: transparent;
  color: var(--slate-500);
  font-size: 14px;
}
.btn.ghost.small {
  font-size: 12px;
  padding: 8px;
}
</style>

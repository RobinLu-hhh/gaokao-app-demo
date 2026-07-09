<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import confetti from 'canvas-confetti'
import ResultCard from '@/components/ResultCard.vue'
import { useFormStore } from '@/stores/form'
import { fetchRecommendations, groupByTier } from '@/services/recommendation.service'
import { calculateTiers } from '@/utils/tier'
import { copy } from '@/config'
import type { RecommendationItem } from '@/types'

const router = useRouter()
const form = useFormStore()

const activeTab = ref<'all' | 'reach' | 'match' | 'safety' | 'floor'>('all')
const results = ref<RecommendationItem[]>([])
const loading = ref(true)
const errorMsg = ref('')

const LOADING_STEPS = [
  '正在分析你的分数与位次…',
  '正在匹配意向地区和专业方向…',
  '正在检索历年录取数据…',
  '正在按冲/稳/保/垫四档筛选院校…',
  '正在生成个性化推荐理由…',
]
const stepIndex = ref(0)
let stepTimer: number | undefined

onMounted(async () => {
  loading.value = true
  errorMsg.value = ''
  stepIndex.value = 0
  stepTimer = window.setInterval(() => {
    if (stepIndex.value < LOADING_STEPS.length - 1) stepIndex.value += 1
  }, 2200)
  try {
    results.value = await fetchRecommendations(form.$state)
    // 推荐加载完成：撒纸屑庆祝一下
    fireConfetti()
  } catch (e) {
    errorMsg.value = (e as Error).message || '推荐加载失败，请稍后重试'
  } finally {
    loading.value = false
    if (stepTimer) window.clearInterval(stepTimer)
  }
})

function fireConfetti() {
  const colors = ['#f97316', '#facc15', '#0ea5e9', '#10b981', '#a855f7']
  // 两侧同时喷，营造舞台氛围
  confetti({
    particleCount: 70,
    angle: 60,
    spread: 55,
    origin: { x: 0, y: 0.7 },
    colors,
    scalar: 0.9,
    ticks: 200,
  })
  confetti({
    particleCount: 70,
    angle: 120,
    spread: 55,
    origin: { x: 1, y: 0.7 },
    colors,
    scalar: 0.9,
    ticks: 200,
  })
}

onBeforeUnmount(() => {
  if (stepTimer) window.clearInterval(stepTimer)
})

const grouped = computed(() => groupByTier(results.value))

const tabs = computed(() => [
  { key: 'all', label: '全部', count: results.value.length },
  { key: 'reach', label: '冲', count: grouped.value.reach.length },
  { key: 'match', label: '稳', count: grouped.value.match.length },
  { key: 'safety', label: '保', count: grouped.value.safety.length },
  { key: 'floor', label: '垫', count: grouped.value.floor.length },
])

const displayList = computed(() => {
  if (activeTab.value === 'all') return results.value
  return grouped.value[activeTab.value]
})

const tierRanges = computed(() => {
  if (!form.rank || !form.province) return null
  return calculateTiers(form.rank, form.province)
})

function backToHome() {
  router.push('/home')
}
function editForm() {
  router.push('/step/7')
}
</script>

<template>
  <div class="page">
    <div class="results-header">
      <div class="header-top">
        <button class="back-btn" @click="editForm">← 调整</button>
        <div class="title">你的志愿推荐</div>
        <button class="reset-btn" @click="backToHome">首页</button>
      </div>
      <div v-if="form.rank" class="summary-line">
        {{ form.province }} · {{ form.score }} 分 · 位次 ≈ {{ form.rank.toLocaleString() }}
      </div>
      <div v-if="tierRanges" class="tier-strip">
        <div v-for="t in tierRanges" :key="t.key" class="tier-item">
          <div :class="['tier-name', 't-' + t.key]">{{ t.label }}</div>
          <div class="tier-range">{{ t.rankMin.toLocaleString() }}~{{ t.rankMax.toLocaleString() }}</div>
        </div>
      </div>
    </div>

    <div class="tab-bar">
      <button
        v-for="tab in tabs"
        :key="tab.key"
        :class="['tab', { active: activeTab === tab.key }]"
        @click="activeTab = tab.key as typeof activeTab"
      >
        {{ tab.label }}
        <span class="count">{{ tab.count }}</span>
      </button>
    </div>

    <div class="page-body">
      <div v-if="loading" class="ai-loading">
        <div class="orb">
          <div class="orb-core" />
          <div class="orb-ring r1" />
          <div class="orb-ring r2" />
          <div class="orb-ring r3" />
        </div>
        <div class="ai-title">AI 志愿规划师正在思考</div>
        <div class="ai-steps">
          <div
            v-for="(s, i) in LOADING_STEPS"
            :key="s"
            class="ai-step"
            :class="{ active: i === stepIndex, done: i < stepIndex }"
          >
            <span class="dot" />
            <span class="label">{{ s }}</span>
          </div>
        </div>
        <div class="ai-tip">通常需要 10~20 秒，请稍候</div>
      </div>
      <div v-else-if="errorMsg" class="state-hint error">⚠️ {{ errorMsg }}</div>
      <template v-else>
        <div class="card-list" v-auto-animate="{ duration: 260 }">
          <ResultCard
            v-for="(item, i) in displayList"
            :key="item.id"
            :item="item"
            v-motion
            :initial="{ opacity: 0, y: 24 }"
            :enter="{ opacity: 1, y: 0, transition: { delay: i * 45, duration: 380 } }"
          />
        </div>
        <div class="disclaimer">{{ copy.disclaimer }}</div>
      </template>
    </div>
  </div>
</template>

<style scoped>
.page {
  height: 100%;
  display: flex;
  flex-direction: column;
  background: var(--warm-50);
}
.results-header {
  padding: 56px 20px 12px;
  background: linear-gradient(180deg, var(--warm-50), white);
  border-bottom: 1px solid var(--slate-100);
  flex-shrink: 0;
}
.header-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}
.title {
  font-size: 18px;
  font-weight: 700;
  color: var(--slate-900);
}
.back-btn, .reset-btn {
  font-size: 13px;
  color: var(--slate-500);
  padding: 6px 8px;
}
.summary-line {
  text-align: center;
  font-size: 12px;
  color: var(--slate-500);
  margin-bottom: 10px;
}
.tier-strip {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 6px;
  padding: 6px 0;
}
.tier-item {
  text-align: center;
  padding: 6px 4px;
  background: white;
  border-radius: var(--radius-sm);
  border: 1px solid var(--slate-100);
}
.tier-name {
  font-size: 12px;
  font-weight: 700;
}
.t-reach { color: #f97316; }
.t-match { color: #10b981; }
.t-safety { color: #0ea5e9; }
.t-floor { color: #64748b; }
.tier-range {
  font-size: 10px;
  color: var(--slate-400);
  margin-top: 2px;
  font-family: -apple-system, 'SF Mono', monospace;
}
.tab-bar {
  display: flex;
  gap: 6px;
  padding: 12px 20px;
  background: white;
  border-bottom: 1px solid var(--slate-100);
  overflow-x: auto;
  flex-shrink: 0;
}
.tab {
  padding: 8px 14px;
  border-radius: var(--radius-full);
  background: var(--slate-50);
  font-size: 13px;
  font-weight: 600;
  color: var(--slate-600);
  display: inline-flex;
  align-items: center;
  gap: 6px;
  white-space: nowrap;
  transition: all 0.2s;
}
.tab.active {
  background: linear-gradient(135deg, var(--sunrise-500), var(--sunrise-600));
  color: white;
}
.tab .count {
  padding: 1px 6px;
  border-radius: var(--radius-full);
  background: rgba(255,255,255,0.25);
  font-size: 11px;
}
.tab:not(.active) .count {
  background: var(--slate-200);
  color: var(--slate-600);
}
.page-body {
  flex: 1;
  overflow-y: auto;
  padding: 16px 20px 40px;
}
.card-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.disclaimer {
  margin-top: 20px;
  padding: 10px 12px;
  background: #fefce8;
  border-radius: var(--radius-sm);
  color: #a16207;
  font-size: 11px;
  text-align: center;
  border: 1px dashed #fde047;
}
.state-hint {
  padding: 40px 20px;
  text-align: center;
  font-size: 13px;
  color: var(--slate-500);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
}
.state-hint.error { color: #b91c1c; }
.spinner {
  width: 24px;
  height: 24px;
  border: 3px solid var(--slate-200);
  border-top-color: var(--sunrise-500);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }

/* ---------- AI 思考态动画 ---------- */
.ai-loading {
  padding: 32px 20px 40px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 20px;
}
.orb {
  position: relative;
  width: 120px;
  height: 120px;
  display: flex;
  align-items: center;
  justify-content: center;
}
.orb-core {
  width: 46px;
  height: 46px;
  border-radius: 50%;
  background: radial-gradient(circle at 35% 30%, #fed7aa, var(--sunrise-500) 60%, var(--sunrise-600));
  box-shadow: 0 0 24px rgba(249, 115, 22, 0.55), 0 0 60px rgba(249, 115, 22, 0.25);
  animation: pulse 1.8s ease-in-out infinite;
}
.orb-ring {
  position: absolute;
  border-radius: 50%;
  border: 1.5px solid rgba(249, 115, 22, 0.45);
  animation: expand 2.4s cubic-bezier(0.16, 1, 0.3, 1) infinite;
}
.orb-ring.r1 { width: 70px; height: 70px; animation-delay: 0s; }
.orb-ring.r2 { width: 70px; height: 70px; animation-delay: 0.8s; }
.orb-ring.r3 { width: 70px; height: 70px; animation-delay: 1.6s; }
@keyframes pulse {
  0%, 100% { transform: scale(1); }
  50% { transform: scale(1.08); }
}
@keyframes expand {
  0% { transform: scale(0.7); opacity: 0.9; border-width: 2px; }
  100% { transform: scale(1.8); opacity: 0; border-width: 0.5px; }
}
.ai-title {
  font-size: 15px;
  font-weight: 700;
  color: var(--slate-900);
  letter-spacing: 0.3px;
}
.ai-steps {
  width: 100%;
  max-width: 320px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 4px;
}
.ai-step {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 13px;
  color: var(--slate-400);
  transition: all 0.4s ease;
  opacity: 0.5;
}
.ai-step .dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--slate-300);
  flex-shrink: 0;
  transition: all 0.4s ease;
}
.ai-step.active {
  color: var(--slate-900);
  opacity: 1;
  font-weight: 600;
}
.ai-step.active .dot {
  background: var(--sunrise-500);
  box-shadow: 0 0 0 4px rgba(249, 115, 22, 0.18);
  animation: dot-pulse 1.2s ease-in-out infinite;
}
.ai-step.done {
  color: var(--slate-500);
  opacity: 0.85;
}
.ai-step.done .dot {
  background: #10b981;
}
@keyframes dot-pulse {
  0%, 100% { box-shadow: 0 0 0 4px rgba(249, 115, 22, 0.18); }
  50% { box-shadow: 0 0 0 8px rgba(249, 115, 22, 0.05); }
}
.ai-tip {
  margin-top: 6px;
  font-size: 11px;
  color: var(--slate-400);
}
</style>

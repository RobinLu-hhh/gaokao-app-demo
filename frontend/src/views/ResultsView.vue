<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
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

onMounted(async () => {
  loading.value = true
  errorMsg.value = ''
  try {
    results.value = await fetchRecommendations(form.$state)
  } catch (e) {
    errorMsg.value = (e as Error).message || '推荐加载失败，请稍后重试'
  } finally {
    loading.value = false
  }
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
  router.push('/')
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
      <div v-if="loading" class="state-hint">
        <div class="spinner" />
        <div>正在生成你的推荐清单…</div>
      </div>
      <div v-else-if="errorMsg" class="state-hint error">⚠️ {{ errorMsg }}</div>
      <template v-else>
        <div class="card-list">
          <ResultCard v-for="item in displayList" :key="item.id" :item="item" />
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
</style>

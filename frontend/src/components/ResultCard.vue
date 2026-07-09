<script setup lang="ts">
import { computed } from 'vue'
import type { RecommendationItem } from '@/types'
import { copy } from '@/config'

const props = defineProps<{ item: RecommendationItem }>()

const tierLabel = copy.tierBadge
const confLabel = copy.confidenceMeta

const probColor = computed(() => {
  const p = props.item.admissionProbability
  if (p >= 80) return '#10b981'
  if (p >= 60) return '#0ea5e9'
  if (p >= 30) return '#f59e0b'
  return '#ef4444'
})
</script>

<template>
  <div class="result-card">
    <div class="row-top">
      <div class="school-info">
        <div class="school-name">
          <span class="rank-badge">#{{ item.rank }}</span>
          {{ item.schoolName }}
        </div>
        <div class="school-meta">
          <span class="level-tag">{{ item.schoolLevel }}</span>
          <span>·</span>
          <span>{{ item.city }}</span>
        </div>
      </div>
      <div :class="['tier-badge', tierLabel[item.tier].className]">
        {{ tierLabel[item.tier].text }}
      </div>
    </div>

    <div class="major-line">
      🎯 {{ item.majorName }}
      <span v-if="item.subjectMatch" class="match-flag">选科匹配</span>
    </div>

    <div class="prob-row">
      <div class="prob-track">
        <div
          class="prob-fill"
          :style="{ width: `${item.admissionProbability}%`, background: probColor }"
        />
      </div>
      <div class="prob-value" :style="{ color: probColor }">
        {{ item.admissionProbability }}%
      </div>
    </div>

    <div class="meta-row">
      <span>预估位次 {{ item.estimatedRank[0].toLocaleString() }} - {{ item.estimatedRank[1].toLocaleString() }}</span>
      <span :class="['conf-tag', 'conf-' + item.confidence]">
        {{ confLabel[item.confidence].text }}
      </span>
    </div>

    <div class="reason">💡 {{ item.reason }}</div>
  </div>
</template>

<style scoped>
.result-card {
  background: white;
  border-radius: var(--radius-lg);
  padding: 16px;
  border: 1px solid var(--slate-100);
  box-shadow: var(--shadow-sm);
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.row-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
}
.school-info { flex: 1; min-width: 0; }
.school-name {
  font-size: 16px;
  font-weight: 700;
  color: var(--slate-900);
  display: flex;
  align-items: center;
  gap: 8px;
}
.rank-badge {
  font-size: 12px;
  color: var(--slate-400);
  font-weight: 500;
}
.school-meta {
  margin-top: 4px;
  font-size: 12px;
  color: var(--slate-500);
  display: flex;
  gap: 6px;
  align-items: center;
}
.level-tag {
  padding: 2px 8px;
  background: linear-gradient(135deg, var(--sunrise-500), var(--sunrise-600));
  color: white;
  border-radius: var(--radius-full);
  font-size: 11px;
  font-weight: 700;
}
.tier-badge {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 15px;
  font-weight: 800;
  color: white;
  flex-shrink: 0;
}
.tier-reach { background: linear-gradient(135deg, #f97316, #ea580c); }
.tier-match { background: linear-gradient(135deg, #10b981, #059669); }
.tier-safety { background: linear-gradient(135deg, #0ea5e9, #0284c7); }
.tier-floor { background: linear-gradient(135deg, #64748b, #475569); }

.major-line {
  font-size: 13px;
  color: var(--slate-700);
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.match-flag {
  font-size: 11px;
  padding: 2px 8px;
  background: #ecfdf5;
  color: #059669;
  border-radius: var(--radius-full);
  font-weight: 600;
}
.prob-row {
  display: flex;
  align-items: center;
  gap: 10px;
}
.prob-track {
  flex: 1;
  height: 6px;
  background: var(--slate-100);
  border-radius: 3px;
  overflow: hidden;
}
.prob-fill {
  height: 100%;
  border-radius: 3px;
  transition: width 0.5s var(--ease-out-expo);
}
.prob-value {
  font-size: 14px;
  font-weight: 700;
  min-width: 40px;
  text-align: right;
}
.meta-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 11px;
  color: var(--slate-500);
}
.conf-tag {
  padding: 2px 8px;
  border-radius: var(--radius-full);
  font-weight: 600;
}
.conf-green { background: #ecfdf5; color: #059669; }
.conf-yellow { background: #fef9c3; color: #a16207; }
.conf-orange { background: #fff7ed; color: #ea580c; }
.conf-red { background: #fef2f2; color: #dc2626; }
.reason {
  font-size: 12px;
  color: var(--slate-600);
  padding: 8px 10px;
  background: var(--slate-50);
  border-radius: var(--radius-sm);
  line-height: 1.5;
}
</style>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { hotCities, provinceCityMap, provinces, regionGroups } from '@/config'
import type { RegionSelection } from '@/types'

const props = defineProps<{ modelValue: RegionSelection[] }>()
const emit = defineEmits<{ 'update:modelValue': [RegionSelection[]] }>()

const expandedProvince = ref<string | null>(null)

function isSelected(label: string, type: 'province' | 'city') {
  return props.modelValue.some((r) => r.label === label && r.type === type)
}

function toggle(item: RegionSelection) {
  const list = [...props.modelValue]
  const idx = list.findIndex((r) => r.label === item.label && r.type === item.type)
  if (idx >= 0) list.splice(idx, 1)
  else list.push(item)
  emit('update:modelValue', list)
}

function toggleExpand(provinceName: string) {
  expandedProvince.value = expandedProvince.value === provinceName ? null : provinceName
}

function provinceHasCities(name: string) {
  return provinceCityMap[name] && provinceCityMap[name].length > 0
}

const groupedProvinces = computed(() => {
  const known = provinces.map((p) => p.name)
  return regionGroups.map((g) => ({
    ...g,
    provinces: g.names.filter((n) => known.includes(n)),
  }))
})
</script>

<template>
  <div class="region-picker">
    <!-- 热门城市 -->
    <div class="section">
      <div class="section-title">🔥 热门城市</div>
      <div class="chip-row">
        <button
          v-for="city in hotCities"
          :key="city"
          :class="['city-chip', { active: isSelected(city, 'city') }]"
          @click="toggle({ label: city, type: 'city' })"
        >
          {{ city }}
        </button>
      </div>
    </div>

    <!-- 分区省份 -->
    <div v-for="group in groupedProvinces" :key="group.key" class="section">
      <div class="section-title">{{ group.title }}</div>
      <div class="prov-list">
        <div v-for="name in group.provinces" :key="name" class="prov-item">
          <div class="prov-row">
            <button
              :class="['prov-btn', { active: isSelected(name, 'province') }]"
              @click="toggle({ label: name, type: 'province' })"
            >
              {{ name }}
            </button>
            <button
              v-if="provinceHasCities(name)"
              class="expand-btn"
              @click="toggleExpand(name)"
            >
              {{ expandedProvince === name ? '收起' : '展开城市' }}
            </button>
          </div>
          <div v-if="expandedProvince === name" class="city-row">
            <button
              v-for="city in provinceCityMap[name]"
              :key="city"
              :class="['city-mini', { active: isSelected(city, 'city') }]"
              @click="toggle({ label: city, type: 'city' })"
            >
              {{ city }}
            </button>
          </div>
        </div>
      </div>
    </div>

    <div v-if="modelValue.length > 0" class="selected-summary">
      已选 {{ modelValue.length }} 个地区
    </div>
  </div>
</template>

<style scoped>
.region-picker { padding: 0 4px; }
.section { margin-bottom: 20px; }
.section-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--slate-500);
  margin-bottom: 10px;
  letter-spacing: 0.5px;
}
.chip-row { display: flex; gap: 8px; flex-wrap: wrap; }
.city-chip {
  padding: 8px 14px;
  border-radius: var(--radius-full);
  background: white;
  border: 1.5px solid var(--slate-200);
  font-size: 13px;
  font-weight: 600;
  color: var(--slate-700);
  transition: all 0.2s;
}
.city-chip.active {
  border-color: var(--sunrise-500);
  background: var(--sunrise-50);
  color: var(--sunrise-700);
}
.prov-list { display: flex; flex-direction: column; gap: 8px; }
.prov-item {
  background: white;
  border-radius: var(--radius-md);
  padding: 4px 6px;
  border: 1px solid var(--slate-100);
}
.prov-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.prov-btn {
  flex: 1;
  padding: 10px 12px;
  text-align: left;
  border-radius: var(--radius-sm);
  background: transparent;
  font-size: 14px;
  font-weight: 600;
  color: var(--slate-700);
}
.prov-btn.active {
  background: var(--sunrise-50);
  color: var(--sunrise-700);
}
.expand-btn {
  padding: 6px 12px;
  font-size: 12px;
  color: var(--sky-600);
  background: var(--sky-50);
  border-radius: var(--radius-full);
}
.city-row {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
  padding: 8px 6px 4px;
  border-top: 1px dashed var(--slate-200);
}
.city-mini {
  padding: 5px 10px;
  border-radius: var(--radius-full);
  background: var(--slate-50);
  font-size: 12px;
  color: var(--slate-600);
  transition: all 0.15s;
}
.city-mini.active {
  background: var(--sky-500);
  color: white;
}
.selected-summary {
  position: sticky;
  bottom: 0;
  text-align: center;
  padding: 10px;
  font-size: 13px;
  font-weight: 600;
  color: var(--sunrise-600);
  background: linear-gradient(180deg, transparent, rgba(255,247,237,0.85));
  border-radius: var(--radius-md);
}
</style>

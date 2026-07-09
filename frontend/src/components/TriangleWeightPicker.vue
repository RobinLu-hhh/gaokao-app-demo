<script setup lang="ts">
import { onMounted, onUnmounted, ref, watch } from 'vue'
import type { Weights } from '@/types'
import { copy, weightPresets } from '@/config'

const props = defineProps<{ modelValue: Weights }>()
const emit = defineEmits<{ 'update:modelValue': [Weights] }>()

const canvasRef = ref<HTMLCanvasElement | null>(null)
const insight = ref(copy.triangleWeightQuotes.default)

const W = 280
const H = 310
const pad = 44
const tw = W - pad * 2
const th = (tw * Math.sqrt(3)) / 2
const A = { x: pad + tw / 2, y: pad }
const B = { x: pad, y: pad + th }
const C = { x: pad + tw, y: pad + th }

let dot = { x: (A.x + B.x + C.x) / 3, y: (A.y + B.y + C.y) / 3 }
let dragging = false
let ctx: CanvasRenderingContext2D | null = null

function getBarycentric(px: number, py: number) {
  const d0x = C.x - A.x, d0y = C.y - A.y
  const d1x = B.x - A.x, d1y = B.y - A.y
  const d2x = px - A.x, d2y = py - A.y
  const dot00 = d0x * d0x + d0y * d0y
  const dot01 = d0x * d1x + d0y * d1y
  const dot11 = d1x * d1x + d1y * d1y
  const dot02 = d0x * d2x + d0y * d2y
  const dot12 = d1x * d2x + d1y * d2y
  const inv = 1 / (dot00 * dot11 - dot01 * dot01)
  const u = (dot11 * dot02 - dot01 * dot12) * inv
  const v = (dot00 * dot12 - dot01 * dot02) * inv
  const w = 1 - u - v
  return { prestige: Math.max(0, w), location: Math.max(0, v), career: Math.max(0, u) }
}

function clampToTriangle(px: number, py: number) {
  let { prestige: w, location: v, career: u } = getBarycentric(px, py)
  if (w < 0) w = 0
  if (v < 0) v = 0
  if (u < 0) u = 0
  const s = w + v + u
  if (s > 0) { w /= s; v /= s; u /= s }
  return { x: w * A.x + v * B.x + u * C.x, y: w * A.y + v * B.y + u * C.y }
}

function pushWeights() {
  const raw = getBarycentric(dot.x, dot.y)
  const total = raw.prestige + raw.location + raw.career
  const s = total > 0 ? 10 / total : 10 / 3
  let p = Math.round(raw.prestige * s * 10) / 10
  let l = Math.round(raw.location * s * 10) / 10
  let c = Math.round((10 - p - l) * 10) / 10
  if (p < 0.3) p = 0.3
  if (l < 0.3) l = 0.3
  if (c < 0.3) c = 0.3
  const s2 = p + l + c
  p = Math.round(((p * 10) / s2) * 10) / 10
  l = Math.round(((l * 10) / s2) * 10) / 10
  c = Math.round((10 - p - l) * 10) / 10

  emit('update:modelValue', { prestige: p, location: l, career: c })

  const maxKey = p >= l && p >= c ? 'prestige' : l >= c ? 'location' : 'career'
  insight.value = copy.triangleWeightQuotes[maxKey]
}

function draw() {
  if (!ctx) return
  ctx.clearRect(0, 0, W, H)

  // Glow
  const cx = (A.x + B.x + C.x) / 3
  const cy = (A.y + B.y + C.y) / 3
  const glow = ctx.createRadialGradient(cx, cy, 0, cx, cy, 180)
  glow.addColorStop(0, 'rgba(251,191,36,0.15)')
  glow.addColorStop(0.6, 'rgba(251,191,36,0.04)')
  glow.addColorStop(1, 'transparent')
  ctx.fillStyle = glow
  ctx.beginPath()
  ctx.arc(cx, cy, 180, 0, Math.PI * 2)
  ctx.fill()

  // Grid
  ctx.strokeStyle = 'rgba(0,0,0,0.05)'
  ctx.lineWidth = 1
  for (let i = 1; i <= 3; i++) {
    const t = i / 4
    const pa = { x: A.x * (1 - t) + ((B.x + C.x) / 2) * t, y: A.y * (1 - t) + ((B.y + C.y) / 2) * t }
    const pb = { x: B.x + (C.x - B.x) * t, y: B.y + (C.y - B.y) * t }
    ctx.beginPath(); ctx.moveTo(pa.x, pa.y); ctx.lineTo(pb.x, pb.y); ctx.stroke()
    const pc = { x: B.x * (1 - t) + ((A.x + C.x) / 2) * t, y: B.y * (1 - t) + ((A.y + C.y) / 2) * t }
    const pd = { x: A.x + (C.x - A.x) * t, y: A.y + (C.y - A.y) * t }
    ctx.beginPath(); ctx.moveTo(pc.x, pc.y); ctx.lineTo(pd.x, pd.y); ctx.stroke()
    const pe = { x: C.x * (1 - t) + ((A.x + B.x) / 2) * t, y: C.y * (1 - t) + ((A.y + B.y) / 2) * t }
    const pf = { x: A.x + (B.x - A.x) * t, y: A.y + (B.y - A.y) * t }
    ctx.beginPath(); ctx.moveTo(pe.x, pe.y); ctx.lineTo(pf.x, pf.y); ctx.stroke()
  }

  // Triangle fill
  const tg = ctx.createLinearGradient(A.x, A.y, C.x, C.y)
  tg.addColorStop(0, 'rgba(254,243,199,0.7)')
  tg.addColorStop(0.5, 'rgba(224,242,254,0.42)')
  tg.addColorStop(1, 'rgba(252,231,243,0.6)')
  ctx.fillStyle = tg
  ctx.beginPath(); ctx.moveTo(A.x, A.y); ctx.lineTo(B.x, B.y); ctx.lineTo(C.x, C.y); ctx.closePath()
  ctx.fill()

  // Border
  ctx.strokeStyle = 'rgba(0,0,0,0.15)'
  ctx.lineWidth = 2
  ctx.beginPath(); ctx.moveTo(A.x, A.y); ctx.lineTo(B.x, B.y); ctx.lineTo(C.x, C.y); ctx.closePath()
  ctx.stroke()

  // Corner pills
  drawPill(A.x, A.y - 20, '🎓 学校名气', '#D97706', 'center')
  drawPill(B.x - 4, B.y + 24, '📍 地理位置', '#0284C7', 'left')
  drawPill(C.x + 4, C.y + 24, '💰 就业前景', '#DB2777', 'right')

  // Dashed lines
  ctx.setLineDash([3, 6])
  ctx.strokeStyle = 'rgba(0,0,0,0.08)'
  ctx.lineWidth = 1
  ;[A, B, C].forEach((v) => {
    ctx!.beginPath(); ctx!.moveTo(dot.x, dot.y); ctx!.lineTo(v.x, v.y); ctx!.stroke()
  })
  ctx.setLineDash([])

  // Dot ring
  ctx.beginPath(); ctx.arc(dot.x, dot.y, 16, 0, Math.PI * 2)
  ctx.fillStyle = 'rgba(249,115,22,0.14)'
  ctx.fill()

  // Dot body
  const dg = ctx.createRadialGradient(dot.x - 2, dot.y - 2, 2, dot.x, dot.y, 11)
  dg.addColorStop(0, '#FFFFFF')
  dg.addColorStop(0.4, '#FFF7ED')
  dg.addColorStop(1, '#F97316')
  ctx.beginPath(); ctx.arc(dot.x, dot.y, 10, 0, Math.PI * 2)
  ctx.fillStyle = dg
  ctx.fill()
  ctx.strokeStyle = '#EA580C'
  ctx.lineWidth = 2
  ctx.stroke()

  // Highlight
  ctx.beginPath(); ctx.arc(dot.x - 2, dot.y - 3, 2.5, 0, Math.PI * 2)
  ctx.fillStyle = 'rgba(255,255,255,0.85)'
  ctx.fill()
}

function drawPill(lx: number, ly: number, text: string, color: string, align: 'left' | 'center' | 'right') {
  if (!ctx) return
  ctx.font = 'bold 11px -apple-system, system-ui, sans-serif'
  const m = ctx.measureText(text)
  const pw = m.width + 14
  const ph = 22
  let ox: number
  if (align === 'center') ox = lx - pw / 2
  else if (align === 'right') ox = lx - pw
  else ox = lx
  const oy = ly - ph / 2
  ctx.fillStyle = 'white'
  ctx.beginPath()
  // Use rect for older browsers if roundRect unavailable
  if (typeof (ctx as unknown as { roundRect?: (...args: number[]) => void }).roundRect === 'function') {
    ctx.roundRect(ox, oy, pw, ph, 10)
  } else {
    ctx.rect(ox, oy, pw, ph)
  }
  ctx.fill()
  ctx.strokeStyle = color
  ctx.lineWidth = 1.5
  ctx.beginPath()
  if (typeof (ctx as unknown as { roundRect?: (...args: number[]) => void }).roundRect === 'function') {
    ctx.roundRect(ox, oy, pw, ph, 10)
  } else {
    ctx.rect(ox, oy, pw, ph)
  }
  ctx.stroke()
  ctx.fillStyle = color
  ctx.textAlign = 'center'
  ctx.fillText(text, ox + pw / 2, oy + 15)
}

function getCanvasPos(e: MouseEvent | TouchEvent) {
  const canvas = canvasRef.value!
  const rect = canvas.getBoundingClientRect()
  const sx = W / rect.width
  const sy = H / rect.height
  const c = 'touches' in e ? e.touches[0] : e
  return { x: (c.clientX - rect.left) * sx, y: (c.clientY - rect.top) * sy }
}

function onStart(e: MouseEvent | TouchEvent) {
  e.preventDefault()
  const p = getCanvasPos(e)
  if (Math.hypot(p.x - dot.x, p.y - dot.y) < 28) {
    dragging = true
    if (canvasRef.value) canvasRef.value.style.cursor = 'grabbing'
  }
}
function onMove(e: MouseEvent | TouchEvent) {
  if (!dragging) return
  e.preventDefault()
  const p = getCanvasPos(e)
  const c = clampToTriangle(p.x, p.y)
  dot.x = c.x
  dot.y = c.y
  draw()
  pushWeights()
}
function onEnd() {
  dragging = false
  if (canvasRef.value) canvasRef.value.style.cursor = 'grab'
}

function positionFromWeights(w: Weights) {
  const total = w.prestige + w.location + w.career
  if (total <= 0) return
  const wn = w.prestige / total
  const vn = w.location / total
  const un = w.career / total
  dot.x = wn * A.x + vn * B.x + un * C.x
  dot.y = wn * A.y + vn * B.y + un * C.y
}

onMounted(() => {
  const canvas = canvasRef.value
  if (!canvas) return
  const dpr = window.devicePixelRatio || 1
  canvas.width = W * dpr
  canvas.height = H * dpr
  canvas.style.width = W + 'px'
  canvas.style.height = H + 'px'
  ctx = canvas.getContext('2d')
  ctx?.scale(dpr, dpr)

  positionFromWeights(props.modelValue)
  draw()
  pushWeights()

  canvas.addEventListener('mousedown', onStart)
  window.addEventListener('mousemove', onMove)
  window.addEventListener('mouseup', onEnd)
  canvas.addEventListener('touchstart', onStart, { passive: false })
  canvas.addEventListener('touchmove', onMove, { passive: false })
  canvas.addEventListener('touchend', onEnd)
  canvas.style.cursor = 'grab'
})

onUnmounted(() => {
  window.removeEventListener('mousemove', onMove)
  window.removeEventListener('mouseup', onEnd)
})

watch(
  () => props.modelValue,
  (val) => {
    if (!dragging && val) {
      positionFromWeights(val)
      draw()
    }
  },
  { deep: true },
)

function applyPreset(key: string) {
  const preset = weightPresets.find((p) => p.key === key)
  if (!preset) return
  positionFromWeights(preset.weights)
  draw()
  pushWeights()
}

defineExpose({ insight })
</script>

<template>
  <div class="triangle-section">
    <div class="triangle-wrap">
      <canvas ref="canvasRef" />
    </div>
    <div class="triangle-hint">👆 越靠近某个角，该因素权重越高</div>

    <div class="preset-row">
      <button
        v-for="p in weightPresets"
        :key="p.key"
        class="preset-chip"
        @click="applyPreset(p.key)"
      >
        {{ p.label }}
      </button>
    </div>

    <div class="weight-bars">
      <div class="weight-bar-item">
        <div class="weight-bar-icon prestige">🎓</div>
        <div class="weight-bar-body">
          <div class="weight-bar-header">
            <span class="weight-bar-name">学校名气</span>
            <span class="weight-bar-val prestige">{{ modelValue.prestige.toFixed(1) }}</span>
          </div>
          <div class="weight-bar-track">
            <div class="weight-bar-fill prestige" :style="{ width: `${modelValue.prestige * 10}%` }" />
          </div>
        </div>
      </div>
      <div class="weight-bar-item">
        <div class="weight-bar-icon location">📍</div>
        <div class="weight-bar-body">
          <div class="weight-bar-header">
            <span class="weight-bar-name">地理位置</span>
            <span class="weight-bar-val location">{{ modelValue.location.toFixed(1) }}</span>
          </div>
          <div class="weight-bar-track">
            <div class="weight-bar-fill location" :style="{ width: `${modelValue.location * 10}%` }" />
          </div>
        </div>
      </div>
      <div class="weight-bar-item">
        <div class="weight-bar-icon career">💰</div>
        <div class="weight-bar-body">
          <div class="weight-bar-header">
            <span class="weight-bar-name">就业前景</span>
            <span class="weight-bar-val career">{{ modelValue.career.toFixed(1) }}</span>
          </div>
          <div class="weight-bar-track">
            <div class="weight-bar-fill career" :style="{ width: `${modelValue.career * 10}%` }" />
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.triangle-section {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 0 8px;
}
.triangle-wrap {
  position: relative;
  width: 280px;
  height: 310px;
  margin: 0 auto;
}
.triangle-wrap canvas {
  display: block;
  width: 280px;
  height: 310px;
  touch-action: none;
}
.triangle-hint {
  text-align: center;
  font-size: 12px;
  color: var(--slate-400);
  margin-top: 8px;
}
.preset-row {
  display: flex;
  gap: 8px;
  margin-top: 14px;
  flex-wrap: wrap;
  justify-content: center;
}
.preset-chip {
  padding: 7px 14px;
  border-radius: var(--radius-full);
  background: white;
  border: 1.5px solid var(--slate-200);
  font-size: 12px;
  font-weight: 600;
  color: var(--slate-600);
  cursor: pointer;
  transition: all 0.2s;
}
.preset-chip:hover {
  border-color: var(--sunrise-300);
  color: var(--sunrise-600);
}
.weight-bars {
  display: flex;
  flex-direction: column;
  gap: 14px;
  width: 100%;
  max-width: 300px;
  margin-top: 20px;
  margin-bottom: 12px;
}
.weight-bar-item {
  display: flex;
  align-items: center;
  gap: 12px;
}
.weight-bar-icon {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
  flex-shrink: 0;
}
.weight-bar-icon.prestige { background: #fef3c7; }
.weight-bar-icon.location { background: #e0f2fe; }
.weight-bar-icon.career { background: #fce7f3; }
.weight-bar-body { flex: 1; }
.weight-bar-header {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-bottom: 4px;
}
.weight-bar-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--slate-700);
}
.weight-bar-val {
  font-size: 16px;
  font-weight: 700;
}
.weight-bar-val.prestige { color: #d97706; }
.weight-bar-val.location { color: #0284c7; }
.weight-bar-val.career { color: #db2777; }
.weight-bar-track {
  height: 6px;
  border-radius: 3px;
  background: var(--slate-100);
  overflow: hidden;
}
.weight-bar-fill {
  height: 100%;
  border-radius: 3px;
  transition: width 0.25s var(--ease-out-expo);
}
.weight-bar-fill.prestige { background: linear-gradient(90deg, #fcd34d, #f59e0b); }
.weight-bar-fill.location { background: linear-gradient(90deg, #7dd3fc, #0ea5e9); }
.weight-bar-fill.career { background: linear-gradient(90deg, #f9a8d4, #ec4899); }
</style>

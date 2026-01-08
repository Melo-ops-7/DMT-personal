<template>
  <div class="tc">
    <div v-if="!points.length" class="tc__empty">
      <p>暂无掌握度趋势数据</p>
      <span>完成自主练习或章节考试并判分后，将按日期绘制各章节掌握度曲线。</span>
    </div>

    <template v-else>
      <!-- 折叠式课程筛选条（默认收起，支持「显示全部」与按课程多选） -->
      <div class="tc__filter">
        <button
          type="button"
          class="tc__filter-btn"
          :class="{ 'is-open': filterOpen }"
          :aria-expanded="filterOpen ? 'true' : 'false'"
          @click="filterOpen = !filterOpen"
        >
          <span class="tc__filter-label">
            课程筛选：<strong>{{ filterSummary }}</strong>
          </span>
          <span class="tc__filter-caret" aria-hidden="true">{{ filterOpen ? '▴' : '▾' }}</span>
        </button>

        <div v-if="filterOpen" class="tc__dropdown">
          <div class="tc__dd-head">
            <button
              type="button"
              class="tc__act-btn"
              :class="{ 'is-on': isAllSelected }"
              @click="toggleSelectAll"
            >
              全选（{{ series.length }}）
            </button>
            <button type="button" class="tc__close-btn" @click="filterOpen = false">收起</button>
          </div>
          <ul class="tc__dd-list">
            <li v-for="s in series" :key="s.id">
              <label class="tc__opt" :class="{ 'is-on': isSeriesVisible(s.id) }">
                <input
                  type="checkbox"
                  :checked="isSeriesVisible(s.id)"
                  @change="toggleSeries(s.id)"
                />
                <i class="tc__dot" :style="{ background: s.color }"></i>
                <span class="tc__opt-name">{{ s.name }}</span>
              </label>
            </li>
          </ul>
        </div>
      </div>

      <!-- 响应式 SVG 折线图 -->
      <div ref="canvasRef" class="tc__canvas" @mouseleave="clearHover">
        <svg :viewBox="`0 0 ${W} ${H}`" class="tc__svg" role="img" aria-label="分章节掌握度趋势折线图">
          <!-- Y 轴网格与刻度 -->
          <g v-for="tick in yTicks" :key="tick">
            <line
              :x1="PAD.left"
              :x2="W - PAD.right"
              :y1="yOf(tick)"
              :y2="yOf(tick)"
              class="tc__grid"
            />
            <text :x="PAD.left - 8" :y="yOf(tick) + 4" text-anchor="end" class="tc__axis mono">
              {{ tick }}%
            </text>
          </g>

          <!-- 60% 薄弱阈值虚线 -->
          <line
            :x1="PAD.left"
            :x2="W - PAD.right"
            :y1="yOf(60)"
            :y2="yOf(60)"
            class="tc__thresh"
          />
          <text :x="W - PAD.right" :y="yOf(60) - 5" text-anchor="end" class="tc__thresh-label mono">
            薄弱线 60%
          </text>

          <!-- X 轴日期刻度 -->
          <text
            v-for="(d, i) in dates"
            :key="d"
            :x="xOf(i)"
            :y="H - 8"
            text-anchor="middle"
            class="tc__axis mono"
          >
            {{ shortDate(d) }}
          </text>

          <!-- 折线路径 + 宽触控透明命中区（悬停在线上即高亮并显示课程名称） -->
          <g
            v-for="s in visibleSeries"
            :key="`line-${s.id}`"
            :style="{ opacity: activeLineId && activeLineId !== s.id ? 0.25 : 1, transition: 'opacity 0.16s ease' }"
          >
            <path
              v-if="s.coords.length > 1"
              :d="pathOf(s.coords)"
              fill="none"
              :stroke="s.color"
              :stroke-width="activeLineId === s.id ? 3.4 : 2.3"
              stroke-linecap="round"
              stroke-linejoin="round"
              style="transition: stroke-width 0.14s ease"
            />
            <path
              v-if="s.coords.length > 1"
              :d="pathOf(s.coords)"
              fill="none"
              stroke="transparent"
              stroke-width="14"
              stroke-linecap="round"
              stroke-linejoin="round"
              class="tc__hit-line"
              @mouseenter="onLineHover(s, $event)"
              @mousemove="moveTooltip($event)"
              @mouseleave="clearHover"
            />
          </g>

          <!-- 数据点 -->
          <g
            v-for="s in visibleSeries"
            :key="`pts-${s.id}`"
            :style="{ opacity: activeLineId && activeLineId !== s.id ? 0.25 : 1, transition: 'opacity 0.16s ease' }"
          >
            <circle
              v-for="pt in s.coords"
              :key="`${s.id}-${pt.date}`"
              :cx="pt.x"
              :cy="pt.y"
              :r="hovered?.key === pt.key ? 6.2 : 4.4"
              :fill="s.color"
              stroke="#faf8f1"
              stroke-width="2"
              class="tc__pt"
              @mouseenter="onPointHover(s, pt, $event)"
              @mousemove="moveTooltip($event)"
              @mouseleave="clearHover"
            />
          </g>
        </svg>

        <!-- 跟随鼠标 / 悬浮提示（放在线上显示线名称，放在点上同时显示日期与正确率） -->
        <div
          v-if="hovered"
          class="tc__tip mono"
          :style="tipStyle"
        >
          <span class="tc__tip-title">
            <i class="tc__dot" :style="{ background: hovered.color }"></i>
            <strong>{{ hovered.name }}</strong>
          </span>
          <span v-if="hovered.detail" class="tc__tip-sub">{{ hovered.detail }}</span>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'

const props = defineProps({
  trend: { type: Array, default: () => [] }
})

const W = 540
const H = 266
const PAD = { top: 20, right: 20, bottom: 32, left: 48 }
const yTicks = [0, 20, 40, 60, 80, 100]
const PALETTE = ['#354c3a', '#7c6a46', '#3d6b7d', '#9e5340', '#5e567e', '#4d7c59']

const filterOpen = ref(false)
const selectedIds = ref(null) // null 表示「显示全部」，数组表示自定义勾选集合
const canvasRef = ref(null)
const hovered = ref(null) // { id, key?, name, color, detail? }
const tipPos = ref({ x: 0, y: 0 })

const points = computed(() =>
  (props.trend || [])
    .map((p) => {
      const acc = Number(p.accuracy ?? 0)
      const pct = Math.round((acc <= 1 ? acc * 100 : acc) * 10) / 10
      return {
        id: String(p.chapterId ?? p.courseId ?? ''),
        name: String(p.chapterTitle || p.courseTitle || p.chapterId || p.courseId || '未命名章节'),
        date: String(p.date ?? p.period ?? ''),
        pct: Math.max(0, Math.min(100, pct))
      }
    })
    .filter((p) => p.date)
)

const dates = computed(() => Array.from(new Set(points.value.map((p) => p.date))).sort())

function xOf(idx) {
  const innerW = W - PAD.left - PAD.right
  if (dates.value.length <= 1) return PAD.left + innerW / 2
  return PAD.left + (innerW * idx) / (dates.value.length - 1)
}

function yOf(pct) {
  const innerH = H - PAD.top - PAD.bottom
  return PAD.top + innerH * (1 - pct / 100)
}

const series = computed(() => {
  const map = new Map()
  for (const pt of points.value) {
    if (!map.has(pt.id)) map.set(pt.id, { id: pt.id, name: pt.name, byDate: new Map() })
    map.get(pt.id).byDate.set(pt.date, pt.pct)
  }
  return Array.from(map.values()).map((g, idx) => {
    const color = PALETTE[idx % PALETTE.length]
    const coords = []
    dates.value.forEach((d, dIdx) => {
      if (g.byDate.has(d)) {
        const pct = g.byDate.get(d)
        coords.push({
          key: `${g.id}-${d}`,
          name: g.name,
          date: d,
          pct,
          x: xOf(dIdx),
          y: yOf(pct)
        })
      }
    })
    return { id: g.id, name: g.name, color, coords }
  })
})

watch(
  () => series.value.map((s) => s.id).join(','),
  () => {
    selectedIds.value = null
  }
)

const isAllSelected = computed(
  () => selectedIds.value === null || selectedIds.value.length === series.value.length
)

function isSeriesVisible(id) {
  if (selectedIds.value === null) return true
  return selectedIds.value.includes(id)
}

function toggleSelectAll() {
  selectedIds.value = isAllSelected.value ? [] : null
}

function toggleSeries(id) {
  const allIds = series.value.map((s) => s.id)
  if (selectedIds.value === null) {
    selectedIds.value = allIds.filter((x) => x !== id)
    return
  }
  const cur = [...selectedIds.value]
  const pos = cur.indexOf(id)
  if (pos >= 0) {
    cur.splice(pos, 1)
  } else {
    cur.push(id)
  }
  selectedIds.value = cur.length >= allIds.length ? null : cur
}

const visibleSeries = computed(() =>
  series.value.filter((s) => isSeriesVisible(s.id))
)

const filterSummary = computed(() => {
  if (isAllSelected.value) return `全部课程（${series.value.length}）`
  if (visibleSeries.value.length === 0) return `未选课程（0 / ${series.value.length}）`
  if (visibleSeries.value.length === 1) return visibleSeries.value[0].name
  return `已选 ${visibleSeries.value.length} / ${series.value.length} 门`
})

const activeLineId = computed(() => hovered.value?.id || '')

function moveTooltip(evt) {
  const el = canvasRef.value
  if (!el || !evt) return
  const rect = el.getBoundingClientRect()
  const rawX = evt.clientX - rect.left
  const rawY = evt.clientY - rect.top
  tipPos.value = {
    x: Math.max(8, Math.min(rect.width - 210, rawX + 12)),
    y: Math.max(6, Math.min(rect.height - 54, rawY - 38))
  }
}

function onLineHover(s, evt) {
  const last = s.coords[s.coords.length - 1]
  hovered.value = {
    id: s.id,
    key: '',
    name: s.name,
    color: s.color,
    detail: last ? `共 ${s.coords.length} 次记录 · 最新 ${last.pct}%` : ''
  }
  moveTooltip(evt)
}

function onPointHover(s, pt, evt) {
  hovered.value = {
    id: s.id,
    key: pt.key,
    name: s.name,
    color: s.color,
    detail: `${pt.date} · 正确率 ${pt.pct}%`
  }
  moveTooltip(evt)
}

function clearHover() {
  hovered.value = null
}

const tipStyle = computed(() => ({
  left: `${tipPos.value.x}px`,
  top: `${tipPos.value.y}px`
}))

function pathOf(coords) {
  return coords.map((c, i) => `${i === 0 ? 'M' : 'L'} ${c.x.toFixed(1)} ${c.y.toFixed(1)}`).join(' ')
}

function shortDate(d) {
  return d.length >= 10 ? d.slice(5, 10) : d
}
</script>

<style scoped>
.tc {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 8px;
  height: 100%;
}

.tc__empty {
  flex: 1;
  min-height: 220px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  gap: 6px;
  color: var(--muted);
  font-size: 13.5px;
}

.tc__empty span {
  font-size: 12.5px;
  color: var(--faint);
  max-width: 300px;
}

/* 折叠式课程筛选 */
.tc__filter {
  position: relative;
  display: flex;
  align-items: center;
  flex: none;
}

.tc__filter-btn {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  max-width: 100%;
  padding: 6px 14px;
  border-radius: 999px;
  border: 1px solid var(--line);
  background: var(--bg);
  font-size: 13.5px;
  color: var(--soft);
  transition: border-color 0.15s ease, background 0.15s ease;
}

.tc__filter-btn:hover,
.tc__filter-btn.is-open {
  border-color: var(--accent);
  background: var(--chip);
  color: var(--ink-deep);
}

.tc__filter-label {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tc__filter-label strong {
  font-weight: 600;
  color: var(--accent);
}

.tc__filter-caret {
  flex: none;
  font-size: 11px;
  color: var(--accent);
}

.tc__dropdown {
  position: absolute;
  top: calc(100% + 6px);
  left: 0;
  z-index: 20;
  width: min(360px, 100%);
  padding: 10px 12px;
  border-radius: 12px;
  border: 1px solid var(--line);
  background: #fffef9;
  box-shadow: 0 12px 28px rgba(20, 29, 24, 0.12);
}

.tc__dd-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding-bottom: 8px;
  margin-bottom: 8px;
  border-bottom: 1px solid var(--hairline-soft);
}

.tc__dd-actions {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.tc__act-btn {
  padding: 4px 12px;
  border-radius: 999px;
  border: 1px solid var(--line);
  background: var(--stage);
  font-size: 13px;
  color: var(--soft);
  transition: all 0.14s ease;
}

.tc__act-btn:hover {
  border-color: var(--accent);
  color: var(--ink-deep);
}

.tc__act-btn.is-on {
  border-color: var(--accent);
  background: var(--accent);
  color: #f4f6f0;
}

.tc__close-btn {
  font-size: 13px;
  color: var(--muted);
}

.tc__close-btn:hover {
  color: var(--ink);
}

.tc__dd-list {
  list-style: none;
  margin: 0;
  padding: 0;
  max-height: 195px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.tc__opt {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 9px;
  border-radius: 8px;
  font-size: 14px;
  color: var(--soft);
  cursor: pointer;
}

.tc__opt:hover {
  background: var(--stage);
}

.tc__opt.is-on {
  color: var(--ink-deep);
}

.tc__opt input {
  accent-color: var(--accent);
  flex: none;
}

.tc__opt-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tc__dot {
  width: 8px;
  height: 8px;
  border-radius: 999px;
  display: inline-block;
  flex: none;
}

/* 折线图画布 */
.tc__canvas {
  position: relative;
  flex: 1;
  min-height: 220px;
}

.tc__svg {
  width: 100%;
  height: 100%;
  max-height: 292px;
  display: block;
}

.tc__grid {
  stroke: var(--hairline);
  stroke-width: 1;
  stroke-dasharray: 3 3;
}

.tc__axis {
  fill: var(--muted);
  font-size: 12.5px;
}

.tc__thresh {
  stroke: #b97a35;
  stroke-width: 1.4;
  stroke-dasharray: 5 4;
}

.tc__thresh-label {
  fill: #a06623;
  font-size: 12px;
}

.tc__hit-line {
  cursor: pointer;
}

.tc__pt {
  cursor: pointer;
  transition: r 0.14s ease;
}

.tc__tip {
  position: absolute;
  z-index: 15;
  max-width: 260px;
  padding: 9px 13px;
  border-radius: 10px;
  background: rgba(24, 35, 29, 0.94);
  color: #f4f6f0;
  font-size: 13.5px;
  display: flex;
  flex-direction: column;
  gap: 3px;
  pointer-events: none;
  box-shadow: 0 8px 20px rgba(20, 29, 24, 0.22);
}

.tc__tip-title {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.tc__tip-title strong {
  font-weight: 600;
  line-height: 1.35;
}

.tc__tip-sub {
  font-size: 12.5px;
  color: #cfd8c8;
  padding-left: 14px;
}
</style>

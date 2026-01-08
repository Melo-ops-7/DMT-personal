<template>
  <div class="pp">
    <!-- 在线作答 / 历史回顾视图 -->
    <PracticeSheet
      v-if="activeSheet"
      :mode="activeSheet.mode"
      session-type="practice"
      :practice-id="activeSheet.practiceId"
      :course-title="activeSheet.courseTitle"
      :questions="activeSheet.questions"
      :review-summary="activeSheet.summary"
      :submitted-at="activeSheet.submittedAt"
      @back="closeSheet"
      @graded="onGraded"
    />

    <!-- 主视图：发起练习 / 练习记录 -->
    <template v-else>
      <div class="pp__tabs">
        <button
          type="button"
          class="pp__tab"
          :class="{ 'is-on': view === 'setup' }"
          @click="view = 'setup'"
        >
          发起自主练习
        </button>
        <button
          type="button"
          class="pp__tab"
          :class="{ 'is-on': view === 'history' }"
          @click="view = 'history'"
        >
          练习记录
          <span class="pp__badge mono">{{ history.length }}</span>
        </button>
      </div>

      <!-- ===== TAB A: 发起自主练习 ===== -->
      <div v-if="view === 'setup'" class="pp__setup">
        <p v-if="!courses.length" class="hint">
          还没有已购课程，购买课程后即可按知识点发起自主练习。
        </p>

        <template v-else>
          <!-- ① 选择课程 -->
          <section class="card">
            <header class="card__head">
              <span class="card__step mono">01</span>
              <div class="card__title-wrap">
                <h3>选择已购课程</h3>
                <p>从已购课程中选择一门，拉取该课程下已配讲义的知识点列表</p>
              </div>
              <span class="card__meta mono">共 {{ courses.length }} 门</span>
            </header>

            <div class="course-pills">
              <button
                v-for="c in courses"
                :key="c.key"
                type="button"
                class="cpill"
                :class="{ 'is-on': selectedCourse?.key === c.key }"
                :disabled="generating"
                @click="chooseCourse(c)"
              >
                {{ c.title }}
              </button>
            </div>
          </section>

          <!-- ② 选择连续知识点区间 -->
          <section class="card">
            <header class="card__head">
              <span class="card__step mono">02</span>
              <div class="card__title-wrap">
                <h3>勾选连续知识点区间</h3>
                <p>支持点击起止讲自动连选区间；累计时长需在 45–120 分钟之间（FR-010 / FR-011）</p>
              </div>
              <div v-if="selectedVideos.length" class="card__head-right">
                <span class="card__meta mono">
                  已选 {{ selectedVideos.length }} 讲 · 约 {{ selectedMinutes }} 分钟
                </span>
                <button type="button" class="link-btn" :disabled="generating" @click="clearSelection">
                  清空
                </button>
              </div>
            </header>

            <p v-if="loadingVideos" class="hint">正在读取课程课时与讲义内容…</p>
            <p v-else-if="videoError" class="hint hint--err">
              {{ videoError }}
              <button type="button" class="link-btn" @click="loadCourseVideos(selectedCourse)">重试</button>
            </p>
            <p v-else-if="!videos.length" class="hint">该课程暂未同步视频课时目录。</p>

            <template v-else>
              <div class="vlist">
                <label
                  v-for="(v, idx) in videos"
                  :key="v.id"
                  class="vrow"
                  :class="{ 'is-on': isSelected(idx), 'is-nodoc': !v.docText }"
                  @click.prevent="toggleVideo(idx)"
                >
                  <input type="checkbox" :checked="isSelected(idx)" :disabled="generating" @click.stop.prevent="toggleVideo(idx)" />
                  <span class="vrow__idx mono">{{ String(idx + 1).padStart(2, '0') }}</span>
                  <div class="vrow__main">
                    <span class="vrow__title">{{ v.title }}</span>
                    <span class="vrow__meta mono">
                      {{ formatDuration(v.durationSeconds) }}
                      <em v-if="v.docText" class="tag-ok">已配讲义</em>
                      <em v-else class="tag-no">暂无讲义</em>
                    </span>
                  </div>
                </label>
              </div>

              <!-- 校验状态与题量预览 -->
              <div class="summary-bar">
                <p class="summary-bar__hint" :class="{ 'is-warn': selectedVideos.length > 0 && !durationOk, 'is-ok': durationOk && mergedDoc.length > 0 }">
                  {{ validationHint }}
                </p>

                <div v-if="selectedVideos.length > 0 && mergedDoc.length > 0" class="plan-chips mono">
                  <span>预计题量（{{ mergedDoc.length }} 字）：</span>
                  <span>不定项 {{ predictedPlan.indefinite }} 道</span>
                  <span>论述 {{ predictedPlan.essay }} 道</span>
                  <span>场景 1 道</span>
                  <span>代码填空 {{ predictedPlan.hasLongCode ? '1 道' : '跳过' }}</span>
                </div>
              </div>
            </template>
          </section>

          <p v-if="genError" class="err-line">{{ genError }}</p>

          <div class="pp__actions">
            <span class="pp__quota mono">每日限发起 2 次自主练习（FR-040）· 每次重新出题</span>
            <button
              type="button"
              class="pp__submit"
              :disabled="!canGenerate"
              @click="handleGenerate"
            >
              {{ generating ? '出题 Agent 正在组卷（约 15–40 秒）…' : '生成自主练习' }}
            </button>
          </div>
        </template>
      </div>

      <!-- ===== TAB B: 练习记录与回顾 ===== -->
      <div v-else class="pp__history">
        <p v-if="loadingDetail" class="hint">正在加载试卷详情…</p>
        <p v-if="detailError" class="err-line">{{ detailError }}</p>

        <p v-if="!history.length" class="hint">
          还没有练习记录。切换到「发起自主练习」，选择课程与连续知识点即可开始。
        </p>

        <ol v-else class="hlist">
          <li v-for="(r, i) in history" :key="r.practiceId || i" class="hrow">
            <div class="hrow__main">
              <p class="hrow__title">{{ r.courseTitle || '未命名课程' }}</p>
              <p class="hrow__meta mono">
                <span>{{ r.practiceId }}</span>
                <template v-if="r.questionCount"> · {{ r.questionCount }} 题</template>
                <template v-if="r.submittedAt || r.startedAt"> · {{ formatTime(r.submittedAt || r.startedAt) }}</template>
              </p>
            </div>
            <div class="hrow__right">
              <span class="hrow__score" :class="{ 'is-muted': r.status !== 'submitted' }">
                {{ r.status === 'submitted' ? formatScoreLabel(r.totalScore ?? r.score) : '进行中' }}
              </span>
              <button
                v-if="r.status === 'submitted'"
                type="button"
                class="hrow__btn"
                :disabled="loadingDetail"
                @click="openReview(r)"
              >
                查看回顾 →
              </button>
              <button
                v-else
                type="button"
                class="hrow__btn hrow__btn--primary"
                :disabled="loadingDetail"
                @click="resumeSession(r)"
              >
                继续作答 →
              </button>
            </div>
          </li>
        </ol>
      </div>
    </template>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { getCourseFullVideosApi } from '@/api/course'
import {
  generatePracticeApi,
  getPracticeDetailApi,
  resumePracticeApi
} from '@/api/learning'
import PracticeSheet from '@/components/PracticeSheet.vue'

const MIN_MINUTES = 45
const MAX_MINUTES = 120

const props = defineProps({
  studentId: { type: String, default: '' },
  courses: { type: Array, default: () => [] },
  history: { type: Array, default: () => [] }
})

const emit = defineEmits(['refresh'])

const view = ref('setup') // 'setup' | 'history'
const selectedCourse = ref(null)
const videos = ref([])
const loadingVideos = ref(false)
const videoError = ref('')
const selectedIndices = ref([]) // 严格连续下标数组

const generating = ref(false)
const genError = ref('')

const loadingDetail = ref(false)
const detailError = ref('')
const activeSheet = ref(null)

/* 解析各种时长字段为秒 */
function parseDurationSeconds(raw) {
  if (raw === null || raw === undefined || raw === '') return 0
  if (typeof raw === 'number' && Number.isFinite(raw)) {
    return raw > 0 ? Math.round(raw) : 0
  }
  const s = String(raw).trim()
  if (/^\d+(\.\d+)?$/.test(s)) return Math.round(Number(s))
  const parts = s.split(':').map(Number)
  if (parts.every((n) => Number.isFinite(n))) {
    if (parts.length === 3) return parts[0] * 3600 + parts[1] * 60 + parts[2]
    if (parts.length === 2) return parts[0] * 60 + parts[1]
  }
  return 0
}

function normalizeVideo(raw, idx) {
  const id = String(raw.id || raw.videoId || raw.videoSourceId || `v-${idx}`)
  const title = raw.title || raw.name || `第 ${idx + 1} 讲`
  const secs = parseDurationSeconds(
    raw.durationSeconds ?? raw.duration_seconds ?? raw.duration ?? raw.videoDuration ?? 0
  )
  const docText = String(
    raw.courseDocument || raw.contentMd || raw.content_md || raw.summary || ''
  ).trim()
  return {
    id,
    title,
    durationSeconds: secs > 0 ? secs : 600, // 若上游未标注时长，兜底按 10 分钟估
    durationEstimated: secs <= 0,
    docText
  }
}

async function loadCourseVideos(course) {
  if (!course?.sourceId) {
    videos.value = []
    videoError.value = '该课程缺少平台课程编号，暂无法读取课时列表。'
    return
  }
  loadingVideos.value = true
  videoError.value = ''
  selectedIndices.value = []
  genError.value = ''
  try {
    const { videos: list } = await getCourseFullVideosApi(course.sourceId)
    videos.value = (list || []).map(normalizeVideo)
  } catch (e) {
    videos.value = []
    videoError.value = e?.message || '读取课程课时失败'
  } finally {
    loadingVideos.value = false
  }
}

function chooseCourse(course) {
  if (selectedCourse.value?.key === course.key && videos.value.length) return
  selectedCourse.value = course
  loadCourseVideos(course)
}

/* 自动选中第一门已购课程 */
watch(
  () => props.courses,
  (list) => {
    if (list?.length && !selectedCourse.value) {
      chooseCourse(list[0])
    }
  },
  { immediate: true }
)

function isSelected(idx) {
  return selectedIndices.value.includes(idx)
}

/* FR-010 严格连续区间选择：点击区间外自动补齐连续区间；取消仅允许从两端缩减 */
function toggleVideo(idx) {
  if (generating.value) return
  genError.value = ''
  const cur = [...selectedIndices.value].sort((a, b) => a - b)
  if (!cur.length) {
    selectedIndices.value = [idx]
    return
  }
  const min = cur[0]
  const max = cur[cur.length - 1]
  if (idx === min && idx === max) {
    selectedIndices.value = []
    return
  }
  if (idx === min) {
    selectedIndices.value = cur.slice(1)
    return
  }
  if (idx === max) {
    selectedIndices.value = cur.slice(0, -1)
    return
  }
  if (idx > min && idx < max) {
    genError.value = '知识点需保持连续区间，请从已选区间的首尾调整，或点击「清空」重选。'
    return
  }
  const nextMin = Math.min(min, idx)
  const nextMax = Math.max(max, idx)
  const next = []
  for (let i = nextMin; i <= nextMax; i++) next.push(i)
  selectedIndices.value = next
}

function clearSelection() {
  selectedIndices.value = []
  genError.value = ''
}

const selectedVideos = computed(() =>
  selectedIndices.value.map((i) => videos.value[i]).filter(Boolean)
)

const selectedMinutes = computed(() => {
  const secs = selectedVideos.value.reduce((s, v) => s + Number(v.durationSeconds || 0), 0)
  return Math.round(secs / 60)
})

const durationOk = computed(
  () => selectedMinutes.value >= MIN_MINUTES && selectedMinutes.value <= MAX_MINUTES
)

const mergedDoc = computed(() =>
  selectedVideos.value
    .filter((v) => v.docText)
    .map((v) => `## ${v.title}\n\n${v.docText}`)
    .join('\n\n')
)

/* FR-014 / FR-015 题量预估 */
const predictedPlan = computed(() => {
  const len = mergedDoc.value.length
  const indefinite = len < 1500 ? 10 : len <= 4000 ? 12 : 15
  const essay = len < 1500 ? 3 : len <= 4000 ? 4 : 5
  const codeBlocks = mergedDoc.value.match(/```[\s\S]*?```/g) || []
  const hasLongCode = codeBlocks.some((b) => b.split('\n').length - 2 >= 15)
  return { indefinite, essay, hasLongCode }
})

const validationHint = computed(() => {
  if (!selectedVideos.value.length) return '请勾选连续的知识点区间（累计时长需在 45–120 分钟之间）'
  if (selectedMinutes.value < MIN_MINUTES) {
    return `已选 ${selectedVideos.value.length} 讲（约 ${selectedMinutes.value} 分钟），还差 ${MIN_MINUTES - selectedMinutes.value} 分钟达到 45 分钟下限`
  }
  if (selectedMinutes.value > MAX_MINUTES) {
    return `已选 ${selectedVideos.value.length} 讲（约 ${selectedMinutes.value} 分钟），超出 120 分钟上限 ${selectedMinutes.value - MAX_MINUTES} 分钟`
  }
  if (!mergedDoc.value) {
    return `时长已达标（约 ${selectedMinutes.value} 分钟），但所选课时暂未配置讲义内容，请切换其他已配讲义课程（如「第五模块: Transformer热身赛」）`
  }
  return `已选 ${selectedVideos.value.length} 讲（约 ${selectedMinutes.value} 分钟），符合出题要求`
})

const canGenerate = computed(
  () =>
    Boolean(props.studentId) &&
    Boolean(selectedCourse.value) &&
    selectedVideos.value.length > 0 &&
    durationOk.value &&
    mergedDoc.value.length > 0 &&
    !generating.value
)

async function handleGenerate() {
  if (!canGenerate.value) return
  generating.value = true
  genError.value = ''
  try {
    const data = await generatePracticeApi({
      studentId: props.studentId,
      courseDocument: mergedDoc.value,
      videos: selectedVideos.value.map((v) => ({ videoId: v.id })),
      courseId: selectedCourse.value.sourceId || '',
      courseTitle: selectedCourse.value.title || ''
    })
    const qs = data?.questions || []
    if (!qs.length) {
      genError.value = '本次未能生成有效题目，请稍后重试。'
      return
    }
    activeSheet.value = {
      mode: 'answer',
      practiceId: data.practiceId,
      courseTitle: selectedCourse.value.title || '',
      questions: qs,
      summary: null,
      submittedAt: ''
    }
    emit('refresh')
  } catch (e) {
    genError.value = e?.message || '生成自主练习失败，请稍后重试'
  } finally {
    generating.value = false
  }
}

async function openReview(record) {
  if (loadingDetail.value) return
  loadingDetail.value = true
  detailError.value = ''
  try {
    const data = await getPracticeDetailApi(record.practiceId)
    if (!data) throw new Error('未找到该次练习的详细记录')
    activeSheet.value = {
      mode: 'review',
      practiceId: data.practiceId,
      courseTitle: record.courseTitle || '练习回顾',
      questions: data.questions || [],
      summary: data.summary || null,
      submittedAt: data.submittedAt || record.submittedAt || ''
    }
  } catch (e) {
    detailError.value = e?.message || '加载练习回顾失败'
  } finally {
    loadingDetail.value = false
  }
}

async function resumeSession(record) {
  if (loadingDetail.value) return
  loadingDetail.value = true
  detailError.value = ''
  try {
    const data = await resumePracticeApi(record.practiceId)
    if (!data?.questions?.length) throw new Error('该次练习无法继续作答或已提交')
    activeSheet.value = {
      mode: 'answer',
      practiceId: data.practiceId,
      courseTitle: data.courseTitle || record.courseTitle || '',
      questions: data.questions,
      summary: null,
      submittedAt: ''
    }
  } catch (e) {
    detailError.value = e?.message || '恢复练习失败'
  } finally {
    loadingDetail.value = false
  }
}

function closeSheet() {
  activeSheet.value = null
  emit('refresh')
}

function onGraded() {
  emit('refresh')
}

function formatDuration(secs) {
  const m = Math.floor(secs / 60)
  const s = secs % 60
  return s ? `${m} 分 ${s} 秒` : `${m} 分钟`
}

function formatTime(v) {
  if (!v) return ''
  const s = String(v).replace('T', ' ')
  return s.length >= 16 ? s.slice(0, 16) : s
}

function formatScoreLabel(v) {
  if (v === null || v === undefined || v === '') return '已提交'
  const n = Number(v)
  return Number.isFinite(n) ? `${Number.isInteger(n) ? n : n.toFixed(1)} 分` : '已提交'
}
</script>

<style scoped>
.pp {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.pp__tabs {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px;
  border-radius: 999px;
  background: var(--stage);
  border: 1px solid var(--line);
  align-self: flex-start;
}

.pp__tab {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 16px;
  border-radius: 999px;
  font-size: 13.5px;
  color: var(--soft);
  transition: background 0.16s ease, color 0.16s ease;
}

.pp__tab.is-on {
  background: var(--accent);
  color: #f4f6f0;
}

.pp__badge {
  font-size: 11.5px;
  opacity: 0.85;
}

.pp__setup {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.card {
  padding: 18px 20px;
  border-radius: 14px;
  border: 1px solid var(--line);
  background: var(--stage);
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.card__head {
  display: flex;
  align-items: flex-start;
  gap: 12px;
}

.card__step {
  flex: none;
  width: 28px;
  height: 28px;
  border-radius: 999px;
  background: var(--chip);
  color: var(--accent);
  font-size: 12px;
  font-weight: 600;
  display: grid;
  place-items: center;
}

.card__title-wrap {
  flex: 1;
  min-width: 0;
}

.card__title-wrap h3 {
  font-family: var(--sans);
  font-size: 15px;
  font-weight: 600;
  color: var(--ink-deep);
}

.card__title-wrap p {
  margin-top: 3px;
  font-size: 12.5px;
  color: var(--muted);
}

.card__head-right {
  display: flex;
  align-items: center;
  gap: 10px;
  flex: none;
}

.card__meta {
  font-size: 12px;
  color: var(--accent);
  white-space: nowrap;
}

.link-btn {
  font-size: 12.5px;
  color: var(--accent);
  text-decoration: underline;
  text-underline-offset: 3px;
}

.course-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.cpill {
  padding: 7px 14px;
  border-radius: 999px;
  border: 1px solid var(--line);
  background: var(--bg);
  font-size: 13px;
  color: var(--ink);
  transition: all 0.15s ease;
}

.cpill:hover:not(:disabled) {
  border-color: var(--accent);
}

.cpill.is-on {
  background: var(--accent);
  border-color: var(--accent);
  color: #f4f6f0;
}

.vlist {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 320px;
  overflow-y: auto;
  padding-right: 4px;
}

.vrow {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 10px;
  border: 1px solid var(--line);
  background: var(--bg);
  cursor: pointer;
  transition: border-color 0.15s ease, background 0.15s ease;
}

.vrow:hover {
  border-color: var(--accent);
}

.vrow.is-on {
  border-color: var(--accent);
  background: var(--chip);
}

.vrow.is-nodoc {
  opacity: 0.72;
}

.vrow input {
  accent-color: var(--accent);
}

.vrow__idx {
  font-size: 12px;
  color: var(--faint);
  flex: none;
}

.vrow__main {
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.vrow__title {
  font-size: 13.5px;
  color: var(--ink-deep);
}

.vrow__meta {
  font-size: 12px;
  color: var(--muted);
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.tag-ok,
.tag-no {
  font-style: normal;
  padding: 1px 7px;
  border-radius: 999px;
  font-size: 11px;
}

.tag-ok {
  background: #dcecdf;
  color: #265934;
}

.tag-no {
  background: #ecece5;
  color: var(--faint);
}

.summary-bar {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding-top: 10px;
  border-top: 1px dashed var(--line);
}

.summary-bar__hint {
  font-size: 13px;
  color: var(--soft);
}

.summary-bar__hint.is-warn {
  color: #a6462e;
}

.summary-bar__hint.is-ok {
  color: #265934;
  font-weight: 500;
}

.plan-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 12px;
  color: var(--muted);
}

.plan-chips span:not(:first-child) {
  padding: 2px 9px;
  border-radius: 999px;
  background: var(--bg);
  border: 1px solid var(--line);
  color: var(--ink);
}

.err-line {
  padding: 10px 14px;
  border-radius: 10px;
  background: #fdf0ec;
  border: 1px solid #e6bfb4;
  color: #a13a26;
  font-size: 13px;
}

.pp__actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
}

.pp__quota {
  font-size: 12px;
  color: var(--faint);
}

.pp__submit {
  padding: 10px 26px;
  border-radius: 999px;
  background: var(--accent);
  color: #f4f6f0;
  font-size: 14px;
  font-weight: 500;
  transition: opacity 0.16s ease, background 0.16s ease;
}

.pp__submit:hover:not(:disabled) {
  background: var(--accent-2);
}

.pp__submit:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.hint {
  color: var(--muted);
  font-size: 13.5px;
}

.hint--err {
  color: #a13a26;
}

.hlist {
  list-style: none;
  margin: 0;
  padding: 0;
  border-top: 1px solid var(--line);
}

.hrow {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 14px 4px;
  border-bottom: 1px solid var(--hairline-soft);
}

.hrow__main {
  min-width: 0;
}

.hrow__title {
  font-size: 14.5px;
  font-weight: 500;
  color: var(--ink-deep);
}

.hrow__meta {
  margin-top: 3px;
  font-size: 12px;
  color: var(--faint);
}

.hrow__right {
  display: flex;
  align-items: center;
  gap: 12px;
  flex: none;
}

.hrow__score {
  font-family: var(--sans);
  font-size: 18px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  color: var(--accent);
}

.hrow__score.is-muted {
  font-family: var(--sans);
  font-size: 13px;
  color: var(--muted);
}

.hrow__btn {
  padding: 6px 13px;
  border-radius: 999px;
  border: 1px solid var(--line);
  background: var(--stage);
  font-size: 12.5px;
  color: var(--ink);
  transition: border-color 0.15s ease, background 0.15s ease;
}

.hrow__btn:hover:not(:disabled) {
  border-color: var(--accent);
  background: var(--chip);
}

.hrow__btn--primary {
  background: var(--accent);
  border-color: var(--accent);
  color: #f4f6f0;
}

.hrow__btn--primary:hover:not(:disabled) {
  background: var(--accent-2);
}
</style>

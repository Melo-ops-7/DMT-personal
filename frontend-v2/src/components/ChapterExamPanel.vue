<template>
  <div class="ep">
    <!-- 在线考试 / 历史回顾视图 -->
    <PracticeSheet
      v-if="activeSheet"
      :mode="activeSheet.mode"
      session-type="chapter_exam"
      :practice-id="activeSheet.practiceId"
      :course-title="activeSheet.courseTitle"
      :questions="activeSheet.questions"
      :review-summary="activeSheet.summary"
      :submitted-at="activeSheet.submittedAt"
      @back="closeSheet"
      @graded="onGraded"
    />

    <!-- 主视图：发起章节考试 / 考试记录 -->
    <template v-else>
      <div class="ep__tabs">
        <button
          type="button"
          class="ep__tab"
          :class="{ 'is-on': view === 'setup' }"
          @click="view = 'setup'"
        >
          发起章节考试
        </button>
        <button
          type="button"
          class="ep__tab"
          :class="{ 'is-on': view === 'history' }"
          @click="view = 'history'"
        >
          考试记录
          <span class="ep__badge mono">{{ history.length }}</span>
        </button>
      </div>

      <!-- ===== TAB A: 发起章节考试（FR-036 ~ FR-040） ===== -->
      <div v-if="view === 'setup'" class="ep__setup">
        <p v-if="!courses.length" class="hint">
          还没有已购课程，购买课程后即可发起整章综合考试。
        </p>

        <template v-else>
          <!-- ① 选择已购课程 -->
          <section class="card">
            <header class="card__head">
              <span class="card__step mono">01</span>
              <div class="card__title-wrap">
                <h3>选择要参加章节考试的课程</h3>
                <p>系统自动拉取该课程下全部视频的知识点摘要（summary）融合出题，无需手动勾选（FR-036）</p>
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
                :disabled="starting"
                @click="chooseCourse(c)"
              >
                {{ c.title }}
              </button>
            </div>
          </section>

          <!-- ② 摘要聚合状态 + 固定题型规格 -->
          <section class="card">
            <header class="card__head">
              <span class="card__step mono">02</span>
              <div class="card__title-wrap">
                <h3>章节摘要覆盖与考试规格</h3>
                <p>固定题量：20 道不定项选择 + 5 道论述题 + 1 道代码填空（含代码块时）+ 1 道场景分析（FR-037）</p>
              </div>
              <span v-if="videos.length" class="card__meta mono">
                摘要就绪 {{ summaryVideos.length }} / {{ videos.length }} 讲
              </span>
            </header>

            <p v-if="loadingVideos" class="hint">正在读取课程视频知识点摘要…</p>
            <p v-else-if="videoError" class="hint hint--err">
              {{ videoError }}
              <button type="button" class="link-btn" @click="loadCourseVideos(selectedCourse)">重试</button>
            </p>
            <template v-else-if="videos.length">
              <p v-if="!summaryVideos.length" class="warn-banner">
                该章节暂无可考内容（各视频暂未配置知识点摘要 summary）。可切换至已配置摘要的课程（如「第五模块: Transformer热身赛」）。
              </p>

              <div class="spec-grid">
                <div class="spec-item">
                  <span>不定项选择</span>
                  <strong>20 道</strong>
                </div>
                <div class="spec-item">
                  <span>论述题</span>
                  <strong>5 道</strong>
                </div>
                <div class="spec-item">
                  <span>场景分析题</span>
                  <strong>1 道</strong>
                </div>
                <div class="spec-item">
                  <span>代码填空题</span>
                  <strong>1 道（含代码块时）</strong>
                </div>
              </div>

              <div class="vlist">
                <div
                  v-for="(v, idx) in videos"
                  :key="v.id"
                  class="vrow"
                  :class="{ 'is-ready': Boolean(v.summary) }"
                >
                  <span class="vrow__idx mono">{{ String(idx + 1).padStart(2, '0') }}</span>
                  <span class="vrow__title">{{ v.title }}</span>
                  <span v-if="v.summary" class="tag-ok mono">已就绪 · {{ v.summary.length }} 字</span>
                  <span v-else class="tag-no mono">无摘要</span>
                </div>
              </div>
            </template>
          </section>

          <p v-if="examError" class="err-line">{{ examError }}</p>

          <div class="ep__actions">
            <span class="ep__quota mono">章节考试每日限考 1 次（FR-040，与自主练习独立）· 成绩自动并入学情分析</span>
            <button
              type="button"
              class="ep__submit"
              :disabled="!canStart"
              @click="handleStartExam"
            >
              {{ starting ? '出题 Agent 正在生成章节试卷（约 25–50 秒）…' : '开始章节考试' }}
            </button>
          </div>
        </template>
      </div>

      <!-- ===== TAB B: 考试记录与回顾（FR-039） ===== -->
      <div v-else class="ep__history">
        <p v-if="loadingDetail" class="hint">正在加载考试试卷…</p>
        <p v-if="detailError" class="err-line">{{ detailError }}</p>

        <p v-if="!history.length" class="hint">
          还没有章节考试记录。切换到「发起章节考试」即可开始整章测验。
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
                继续考试 →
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
  getPracticeDetailApi,
  resumePracticeApi,
  startChapterExamApi
} from '@/api/learning'
import PracticeSheet from '@/components/PracticeSheet.vue'

const props = defineProps({
  studentId: { type: String, default: '' },
  courses: { type: Array, default: () => [] },
  history: { type: Array, default: () => [] }
})

const emit = defineEmits(['refresh'])

const view = ref('setup')
const selectedCourse = ref(null)
const videos = ref([])
const loadingVideos = ref(false)
const videoError = ref('')

const starting = ref(false)
const examError = ref('')

const loadingDetail = ref(false)
const detailError = ref('')
const activeSheet = ref(null)

async function loadCourseVideos(course) {
  if (!course?.sourceId) {
    videos.value = []
    videoError.value = '该课程缺少平台课程编号，暂无法读取视频摘要。'
    return
  }
  loadingVideos.value = true
  videoError.value = ''
  examError.value = ''
  try {
    const { videos: list } = await getCourseFullVideosApi(course.sourceId)
    videos.value = (list || []).map((raw, idx) => ({
      id: String(raw.id || raw.videoId || raw.videoSourceId || `v-${idx}`),
      title: raw.title || raw.name || `第 ${idx + 1} 讲`,
      summary: String(raw.summary || raw.courseDocument || raw.contentMd || '').trim()
    }))
  } catch (e) {
    videos.value = []
    videoError.value = e?.message || '读取课程视频摘要失败'
  } finally {
    loadingVideos.value = false
  }
}

function chooseCourse(course) {
  if (selectedCourse.value?.key === course.key && videos.value.length) return
  selectedCourse.value = course
  loadCourseVideos(course)
}

watch(
  () => props.courses,
  (list) => {
    if (list?.length && !selectedCourse.value) {
      chooseCourse(list[0])
    }
  },
  { immediate: true }
)

const summaryVideos = computed(() => videos.value.filter((v) => v.summary))

const canStart = computed(
  () =>
    Boolean(props.studentId) &&
    Boolean(selectedCourse.value) &&
    summaryVideos.value.length > 0 &&
    !starting.value
)

async function handleStartExam() {
  if (!canStart.value) return
  starting.value = true
  examError.value = ''
  try {
    const cid = selectedCourse.value.sourceId || ''
    const data = await startChapterExamApi({
      studentId: props.studentId,
      chapterId: cid,
      courseId: cid,
      courseTitle: selectedCourse.value.title || '',
      videos: summaryVideos.value.map((v) => ({
        videoId: v.id,
        title: v.title,
        summary: v.summary
      }))
    })
    const qs = data?.questions || []
    if (!qs.length) {
      examError.value = '本次未能生成章节考试题目，请稍后重试。'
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
    examError.value = e?.message || '发起章节考试失败，请稍后重试'
  } finally {
    starting.value = false
  }
}

async function openReview(record) {
  if (loadingDetail.value) return
  loadingDetail.value = true
  detailError.value = ''
  try {
    const data = await getPracticeDetailApi(record.practiceId)
    if (!data) throw new Error('未找到该次考试的详细记录')
    activeSheet.value = {
      mode: 'review',
      practiceId: data.practiceId,
      courseTitle: record.courseTitle || '考试回顾',
      questions: data.questions || [],
      summary: data.summary || null,
      submittedAt: data.submittedAt || record.submittedAt || ''
    }
  } catch (e) {
    detailError.value = e?.message || '加载考试回顾失败'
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
    if (!data?.questions?.length) throw new Error('该次考试无法继续或已提交')
    activeSheet.value = {
      mode: 'answer',
      practiceId: data.practiceId,
      courseTitle: data.courseTitle || record.courseTitle || '',
      questions: data.questions,
      summary: null,
      submittedAt: ''
    }
  } catch (e) {
    detailError.value = e?.message || '恢复考试失败'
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
.ep {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.ep__tabs {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px;
  border-radius: 999px;
  background: var(--stage);
  border: 1px solid var(--line);
  align-self: flex-start;
}

.ep__tab {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 16px;
  border-radius: 999px;
  font-size: 13.5px;
  color: var(--soft);
  transition: background 0.16s ease, color 0.16s ease;
}

.ep__tab.is-on {
  background: var(--accent);
  color: #f4f6f0;
}

.ep__badge {
  font-size: 11.5px;
  opacity: 0.85;
}

.ep__setup {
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

.spec-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}

.spec-item {
  padding: 10px 12px;
  border-radius: 10px;
  border: 1px solid var(--line);
  background: var(--bg);
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.spec-item span {
  font-size: 12px;
  color: var(--muted);
}

.spec-item strong {
  font-size: 14px;
  color: var(--ink-deep);
}

.warn-banner {
  padding: 10px 14px;
  border-radius: 10px;
  background: #fdf6e8;
  border: 1px solid #e7d5a8;
  color: #8a5a14;
  font-size: 13px;
}

.vlist {
  display: flex;
  flex-direction: column;
  gap: 6px;
  max-height: 240px;
  overflow-y: auto;
  padding-right: 4px;
}

.vrow {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 12px;
  border-radius: 10px;
  border: 1px solid var(--hairline);
  background: var(--bg);
  font-size: 13px;
}

.vrow.is-ready {
  border-color: #cbd8c2;
}

.vrow__idx {
  font-size: 12px;
  color: var(--faint);
}

.vrow__title {
  flex: 1;
  min-width: 0;
  color: var(--ink-deep);
}

.tag-ok,
.tag-no {
  padding: 1px 7px;
  border-radius: 999px;
  font-size: 11px;
  flex: none;
}

.tag-ok {
  background: #dcecdf;
  color: #265934;
}

.tag-no {
  background: #ecece5;
  color: var(--faint);
}

.err-line {
  padding: 10px 14px;
  border-radius: 10px;
  background: #fdf0ec;
  border: 1px solid #e6bfb4;
  color: #a13a26;
  font-size: 13px;
}

.ep__actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
}

.ep__quota {
  font-size: 12px;
  color: var(--faint);
}

.ep__submit {
  padding: 10px 26px;
  border-radius: 999px;
  background: var(--accent);
  color: #f4f6f0;
  font-size: 14px;
  font-weight: 500;
  transition: opacity 0.16s ease, background 0.16s ease;
}

.ep__submit:hover:not(:disabled) {
  background: var(--accent-2);
}

.ep__submit:disabled {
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

@media (max-width: 720px) {
  .spec-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>

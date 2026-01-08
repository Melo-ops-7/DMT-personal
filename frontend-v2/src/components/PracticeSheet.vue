<template>
  <div class="sheet">
    <!-- 顶部栏 -->
    <header class="sheet__head">
      <div>
        <div class="sheet__tags">
          <span class="sheet__pill">{{ sessionLabel }}</span>
          <span class="sheet__pill sheet__pill--soft">
            {{ isReviewOrGraded ? '已完成批改' : '作答进行中' }}
          </span>
          <span v-if="practiceId" class="sheet__id mono">{{ practiceId }}</span>
        </div>
        <h3 class="sheet__title">{{ courseTitle || '在线作答' }}</h3>
      </div>
      <button class="sheet__back" type="button" @click="emit('back')">← 返回</button>
    </header>

    <!-- 成绩总览（交卷后或历史回顾时展示） -->
    <section v-if="isReviewOrGraded" class="score-banner">
      <div class="score-banner__num">
        <span class="score-banner__val">{{ formatScore(summaryInfo.score) }}</span>
        <span class="score-banner__full mono">/ {{ formatScore(summaryInfo.full) }} 分</span>
      </div>
      <div class="score-banner__meta">
        <p>
          共 {{ summaryInfo.total }} 题 · 答对 <strong>{{ summaryInfo.correct }}</strong> 题
        </p>
        <p v-if="summaryInfo.submittedAt" class="mono">提交于 {{ formatTime(summaryInfo.submittedAt) }}</p>
      </div>
    </section>

    <!-- 答题进度条（作答中） -->
    <p v-else class="sheet__progress mono">
      共 {{ questions.length }} 题 · 已作答 {{ answeredCount }} / {{ questions.length }} 题
    </p>

    <!-- 分题型作答 / 批改结果 -->
    <section v-for="sec in sections" :key="sec.type" class="sec">
      <header class="sec__head">
        <h4>{{ sec.title }}</h4>
        <span class="sec__meta mono">共 {{ sec.items.length }} 题 · {{ sec.hint }}</span>
      </header>

      <article
        v-for="row in sec.items"
        :key="row.qid"
        class="qcard"
        :class="cardStateClass(row.qid)"
      >
        <div class="qcard__head">
          <span class="qcard__num mono">第 {{ row.globalIndex }} 题</span>
          <span class="qcard__type">{{ sec.short }}</span>
          <span v-if="resultOf(row.qid)" class="qcard__badge" :class="badgeClass(resultOf(row.qid))">
            {{ badgeText(resultOf(row.qid)) }} · {{ formatScore(resultOf(row.qid).score) }} 分
          </span>
        </div>

        <div v-if="row.q.scenario" class="qcard__scenario">
          <span class="qcard__label mono">场景背景</span>
          <p>{{ row.q.scenario }}</p>
        </div>

        <p class="qcard__stem">{{ row.q.stem }}</p>

        <!-- 1. 不定项选择 -->
        <div v-if="sec.type === 'indefinite'" class="opts">
          <label
            v-for="(opt, oIdx) in row.q.options || []"
            :key="opt.label || oIdx"
            class="opt"
            :class="{
              'is-picked': isChoicePicked(row.qid, oIdx),
              'is-locked': isReviewOrGraded
            }"
          >
            <input
              type="checkbox"
              :checked="isChoicePicked(row.qid, oIdx)"
              :disabled="isReviewOrGraded || submitting"
              @change="toggleChoice(row.qid, oIdx, $event.target.checked)"
            />
            <span class="opt__label mono">{{ opt.label || String.fromCharCode(65 + oIdx) }}</span>
            <span class="opt__text">{{ opt.text }}</span>
          </label>
        </div>

        <!-- 2. 代码填空 -->
        <div v-else-if="sec.type === 'code'" class="code-box">
          <pre v-if="row.q.code" class="code-box__pre mono"><code>{{ row.q.code }}</code></pre>
          <div v-if="!isReviewOrGraded" class="blanks">
            <label v-for="bIdx in blankCountOf(row.q)" :key="bIdx" class="blank">
              <span class="blank__label mono">第 {{ bIdx }} 空</span>
              <input
                type="text"
                class="blank__input mono"
                :value="blankValue(row.qid, bIdx - 1)"
                :disabled="submitting"
                placeholder="输入对应代码片段"
                @input="setBlank(row.qid, bIdx - 1, $event.target.value)"
              />
            </label>
          </div>
        </div>

        <!-- 3. 论述题 / 4. 场景分析题 -->
        <div v-else-if="!isReviewOrGraded" class="essay-box">
          <textarea
            class="essay-box__input"
            :rows="sec.type === 'scenario' ? 5 : 4"
            :value="textValue(row.qid)"
            :disabled="submitting"
            :placeholder="sec.type === 'scenario' ? '请结合场景分点给出你的架构/实现方案…' : '请简明扼要地写出核心要点…'"
            @input="setText(row.qid, $event.target.value)"
          ></textarea>
        </div>

        <!-- 批改 / 回顾详情 -->
        <dl v-if="resultOf(row.qid)" class="fb">
          <div class="fb__row">
            <dt>我的作答</dt>
            <dd>{{ formatMyAnswer(row.q, row.qid) }}</dd>
          </div>
          <div v-if="resultOf(row.qid).correctAnswer" class="fb__row">
            <dt>参考答案</dt>
            <dd>{{ resultOf(row.qid).correctAnswer }}</dd>
          </div>
          <div v-if="resultOf(row.qid).feedback" class="fb__row">
            <dt>AI 批改点评</dt>
            <dd>{{ resultOf(row.qid).feedback }}</dd>
          </div>
          <div v-if="resultOf(row.qid).explanation || resultOf(row.qid).reference" class="fb__row">
            <dt>解析与要点</dt>
            <dd>{{ resultOf(row.qid).explanation || resultOf(row.qid).reference }}</dd>
          </div>
        </dl>
      </article>
    </section>

    <p v-if="submitError" class="sheet__err">{{ submitError }}</p>

    <!-- 底部交卷栏（交卷按钮固定放在最下方） -->
    <footer v-if="!isReviewOrGraded" class="submit-bar">
      <div class="submit-bar__meta">
        <strong>已作答 {{ answeredCount }} / {{ questions.length }} 题</strong>
        <span>确认作答完成后点击提交，批改 Agent 将自动判分并同步至学情分析。</span>
      </div>
      <button
        type="button"
        class="submit-bar__btn"
        :disabled="submitting"
        @click="handleSubmit"
      >
        {{ submitting ? '批改 Agent 评分中…' : '提交交卷并批改' }}
      </button>
    </footer>

    <footer v-else class="done-bar">
      <button type="button" class="done-bar__btn" @click="emit('back')">
        ← 返回{{ sessionType === 'chapter_exam' ? '章节考试' : '课程练习' }}
      </button>
    </footer>
  </div>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { gradePracticeApi } from '@/api/learning'

const props = defineProps({
  mode: { type: String, default: 'answer' }, // 'answer' | 'review'
  sessionType: { type: String, default: 'practice' }, // 'practice' | 'chapter_exam'
  practiceId: { type: String, default: '' },
  courseTitle: { type: String, default: '' },
  questions: { type: Array, default: () => [] },
  reviewSummary: { type: Object, default: null },
  submittedAt: { type: String, default: '' }
})

const emit = defineEmits(['back', 'graded'])

const SECTION_DEFS = [
  { type: 'indefinite', title: '一、不定项选择题', short: '不定项选择', hint: '正确选项 1 个或多个' },
  { type: 'essay', title: '二、论述题', short: '论述题', hint: '简答 / 概念阐释' },
  { type: 'code', title: '三、代码填空题', short: '代码填空', hint: '按空补全代码逻辑' },
  { type: 'scenario', title: '四、场景分析题', short: '场景分析', hint: '结合业务约束给出方案' }
]

const answers = reactive({})
const submitting = ref(false)
const submitError = ref('')
const gradedData = ref(null)

function qidOf(q) {
  return String(q?.id || q?.questionId || '')
}

/* 当切换到新试卷或回顾页时重置本地状态 */
watch(
  () => [props.practiceId, props.mode, props.questions],
  () => {
    for (const k of Object.keys(answers)) delete answers[k]
    submitError.value = ''
    gradedData.value = null
    if (props.mode === 'review') {
      for (const q of props.questions || []) {
        const id = qidOf(q)
        if (id && q.answer !== undefined) answers[id] = q.answer
      }
    }
  },
  { immediate: true }
)

const isReviewOrGraded = computed(() => props.mode === 'review' || Boolean(gradedData.value))

const sessionLabel = computed(() => (props.sessionType === 'chapter_exam' ? '章节考试' : '自主练习'))

/* 按题型分组，并保留全局序号 */
const sections = computed(() => {
  const list = props.questions || []
  let seq = 0
  return SECTION_DEFS.map((def) => {
    const items = list
      .filter((q) => (q.type || q.questionType) === def.type)
      .map((q) => ({ q, qid: qidOf(q), globalIndex: ++seq }))
    return { ...def, items }
  }).filter((s) => s.items.length > 0)
})

const resultMap = computed(() => {
  const map = new Map()
  if (props.mode === 'review') {
    for (const q of props.questions || []) {
      map.set(qidOf(q), {
        isCorrect: q.isCorrect,
        score: q.score ?? 0,
        correctAnswer: q.correctAnswer || '',
        explanation: q.explanation || '',
        feedback: q.feedback || ''
      })
    }
  } else if (gradedData.value?.results) {
    for (const r of gradedData.value.results) {
      map.set(String(r.questionId), r)
    }
  }
  return map
})

function resultOf(qid) {
  return resultMap.value.get(qid) || null
}

const summaryInfo = computed(() => {
  if (gradedData.value) {
    const results = gradedData.value.results || []
    const correct = results.filter((r) => r.isCorrect === true).length
    return {
      score: gradedData.value.totalScore ?? 0,
      full: gradedData.value.fullScore ?? props.questions.length,
      total: props.questions.length,
      correct,
      submittedAt: new Date().toISOString()
    }
  }
  const s = props.reviewSummary || {}
  return {
    score: s.score ?? 0,
    full: s.total ?? props.questions.length,
    total: s.total ?? props.questions.length,
    correct: s.correct ?? 0,
    submittedAt: props.submittedAt
  }
})

const answeredCount = computed(() => {
  let n = 0
  for (const q of props.questions || []) {
    const v = answers[qidOf(q)]
    if (Array.isArray(v)) {
      if (v.some((x) => x !== '' && x !== null && x !== undefined)) n++
    } else if (typeof v === 'string' && v.trim()) {
      n++
    }
  }
  return n
})

function isChoicePicked(qid, idx) {
  const arr = answers[qid]
  return Array.isArray(arr) && arr.includes(idx)
}

function toggleChoice(qid, idx, checked) {
  const cur = Array.isArray(answers[qid]) ? [...answers[qid]] : []
  const pos = cur.indexOf(idx)
  if (checked && pos === -1) cur.push(idx)
  if (!checked && pos !== -1) cur.splice(pos, 1)
  answers[qid] = cur.sort((a, b) => a - b)
}

function blankCountOf(q) {
  const n = Number(q?.blanks || 0)
  if (n > 0) return n
  const matches = String(q?.code || '').match(/___\(\d+\)___/g)
  return matches ? matches.length : 1
}

function blankValue(qid, idx) {
  return Array.isArray(answers[qid]) ? answers[qid][idx] || '' : ''
}

function setBlank(qid, idx, val) {
  const cur = Array.isArray(answers[qid]) ? [...answers[qid]] : []
  cur[idx] = val
  answers[qid] = cur
}

function textValue(qid) {
  return typeof answers[qid] === 'string' ? answers[qid] : ''
}

function setText(qid, val) {
  answers[qid] = val
}

function formatScore(v) {
  const n = Number(v ?? 0)
  if (!Number.isFinite(n)) return '0'
  return Number.isInteger(n) ? String(n) : n.toFixed(1)
}

function formatTime(v) {
  if (!v) return ''
  const s = String(v).replace('T', ' ')
  return s.length >= 16 ? s.slice(0, 16) : s
}

function formatMyAnswer(q, qid) {
  const v = answers[qid]
  if (v === undefined || v === null || v === '') return '未作答'
  if (q.type === 'indefinite' && Array.isArray(v)) {
    if (!v.length) return '未作答'
    return v.map((i) => q.options?.[i]?.label || String.fromCharCode(65 + Number(i))).join('、')
  }
  if (q.type === 'code' && Array.isArray(v)) {
    return v.some((x) => String(x || '').trim()) ? v.map((x, i) => `(${i + 1}) ${x || '空'}`).join('；') : '未作答'
  }
  return String(v).trim() || '未作答'
}

function cardStateClass(qid) {
  const r = resultOf(qid)
  if (!r) return ''
  if (r.isCorrect === true) return 'is-right'
  if (r.isCorrect === false) return 'is-wrong'
  return ''
}

function badgeClass(r) {
  if (r.isCorrect === true) return 'is-ok'
  if (r.isCorrect === false) return 'is-bad'
  return 'is-wait'
}

function badgeText(r) {
  if (r.isCorrect === true) return '回答正确'
  if (r.isCorrect === false) return '待巩固'
  return '待复核'
}

async function handleSubmit() {
  if (submitting.value || isReviewOrGraded.value) return
  submitting.value = true
  submitError.value = ''
  try {
    const payloadAnswers = (props.questions || []).map((q) => {
      const qid = qidOf(q)
      const val = answers[qid]
      if (q.type === 'indefinite') {
        return { questionId: qid, answer: Array.isArray(val) ? val : [] }
      }
      if (q.type === 'code') {
        const cnt = blankCountOf(q)
        const arr = Array.isArray(val) ? val : []
        return {
          questionId: qid,
          answer: Array.from({ length: cnt }, (_, i) => String(arr[i] || ''))
        }
      }
      return { questionId: qid, answer: typeof val === 'string' ? val : '' }
    })

    const data = await gradePracticeApi({
      practiceId: props.practiceId,
      answers: payloadAnswers
    })
    gradedData.value = data
    emit('graded', data)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  } catch (e) {
    submitError.value = e?.message || '交卷评分失败，请稍后重试'
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped>
.sheet {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.sheet__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding-bottom: 14px;
  border-bottom: 1px solid var(--line);
}

.sheet__tags {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 8px;
}

.sheet__pill {
  padding: 2px 10px;
  border-radius: 999px;
  background: var(--accent);
  color: #f4f6f0;
  font-size: 12px;
}

.sheet__pill--soft {
  background: var(--chip);
  color: var(--accent);
}

.sheet__id {
  font-size: 12px;
  color: var(--faint);
}

.sheet__title {
  font-size: clamp(20px, 2vw, 24px);
  color: var(--ink-deep);
}

.sheet__back {
  flex: none;
  padding: 7px 14px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: var(--stage);
  color: var(--ink);
  font-size: 13px;
  transition: background 0.16s ease, border-color 0.16s ease;
}

.sheet__back:hover {
  background: var(--chip);
  border-color: var(--accent);
}

.score-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 14px;
  padding: 18px 22px;
  border-radius: 14px;
  background: var(--chip);
  border: 1px solid #d4dec7;
}

.score-banner__val {
  font-family: var(--sans);
  font-size: clamp(28px, 3.2vw, 36px);
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  color: var(--accent);
  line-height: 1;
}

.score-banner__full {
  margin-left: 6px;
  font-size: 14px;
  color: var(--soft);
}

.score-banner__meta {
  text-align: right;
  font-size: 13.5px;
  color: var(--soft);
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.score-banner__meta strong {
  color: var(--ink-deep);
}

.sheet__progress {
  font-size: 12.5px;
  color: var(--muted);
}

.sec {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.sec__head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 6px;
  border-bottom: 1px dashed var(--line);
}

.sec__head h4 {
  font-family: var(--sans);
  font-size: 15px;
  font-weight: 600;
  color: var(--ink-deep);
}

.sec__meta {
  font-size: 12px;
  color: var(--faint);
}

.qcard {
  padding: 18px 20px;
  border-radius: 14px;
  border: 1px solid var(--line);
  background: var(--stage);
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.qcard.is-right {
  border-color: #b7d2be;
  background: #f4f8f3;
}

.qcard.is-wrong {
  border-color: #e4c1b7;
  background: #fdf6f3;
}

.qcard__head {
  display: flex;
  align-items: center;
  gap: 10px;
}

.qcard__num {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--accent);
}

.qcard__type {
  font-size: 11.5px;
  padding: 1px 8px;
  border-radius: 999px;
  background: #eaece3;
  color: var(--soft);
}

.qcard__badge {
  margin-left: auto;
  font-size: 12px;
  font-weight: 600;
  padding: 2px 10px;
  border-radius: 999px;
}

.qcard__badge.is-ok {
  background: #dcecdf;
  color: #265934;
}

.qcard__badge.is-bad {
  background: #f5ddd6;
  color: #9e3a28;
}

.qcard__badge.is-wait {
  background: #ecece6;
  color: var(--muted);
}

.qcard__scenario {
  padding: 10px 14px;
  border-radius: 10px;
  background: var(--bg);
  border: 1px solid var(--hairline);
  font-size: 13.5px;
  color: var(--soft);
}

.qcard__label {
  display: inline-block;
  font-size: 11px;
  color: var(--accent);
  margin-bottom: 4px;
}

.qcard__stem {
  font-size: 14.5px;
  font-weight: 500;
  color: var(--ink-deep);
  line-height: 1.65;
  white-space: pre-wrap;
}

.opts {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.opt {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  padding: 10px 12px;
  border-radius: 10px;
  border: 1px solid var(--line);
  background: var(--bg);
  cursor: pointer;
  font-size: 13.5px;
  line-height: 1.5;
  transition: border-color 0.15s ease, background 0.15s ease;
}

.opt:hover:not(.is-locked) {
  border-color: var(--accent);
}

.opt.is-picked {
  border-color: var(--accent);
  background: var(--chip);
}

.opt.is-locked {
  cursor: default;
}

.opt input {
  margin-top: 3px;
  accent-color: var(--accent);
}

.opt__label {
  font-weight: 600;
  color: var(--accent);
  flex: none;
}

.code-box {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.code-box__pre {
  margin: 0;
  padding: 14px 16px;
  border-radius: 10px;
  background: #1d2621;
  color: #edf2ec;
  font-size: 13px;
  line-height: 1.6;
  overflow-x: auto;
}

.blanks {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.blank {
  display: flex;
  align-items: center;
  gap: 8px;
}

.blank__label {
  flex: none;
  font-size: 12px;
  color: var(--accent);
}

.blank__input {
  flex: 1;
  min-width: 0;
  padding: 8px 10px;
  border-radius: 8px;
  border: 1px solid var(--line);
  background: var(--bg);
  font-size: 13px;
  outline: none;
}

.blank__input:focus {
  border-color: var(--accent);
}

.essay-box__input {
  width: 100%;
  padding: 10px 12px;
  border-radius: 10px;
  border: 1px solid var(--line);
  background: var(--bg);
  font: inherit;
  font-size: 13.5px;
  line-height: 1.6;
  resize: vertical;
  outline: none;
}

.essay-box__input:focus {
  border-color: var(--accent);
}

.fb {
  margin: 4px 0 0;
  padding-top: 12px;
  border-top: 1px dashed var(--line);
  display: flex;
  flex-direction: column;
  gap: 8px;
  font-size: 13px;
}

.fb__row {
  display: grid;
  grid-template-columns: 88px minmax(0, 1fr);
  gap: 10px;
}

.fb__row dt {
  color: var(--muted);
  font-weight: 600;
}

.fb__row dd {
  margin: 0;
  color: var(--ink);
  white-space: pre-wrap;
  line-height: 1.65;
}

.sheet__err {
  padding: 10px 14px;
  border-radius: 10px;
  background: #fdf0ec;
  border: 1px solid #e6bfb4;
  color: #a13a26;
  font-size: 13.5px;
}

.submit-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 14px;
  padding: 18px 22px;
  border-radius: 14px;
  border: 1px solid #cfd8c5;
  background: var(--chip);
}

.submit-bar__meta {
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.submit-bar__meta strong {
  font-size: 14.5px;
  color: var(--ink-deep);
}

.submit-bar__meta span {
  font-size: 12.5px;
  color: var(--soft);
}

.submit-bar__btn {
  padding: 10px 26px;
  border-radius: 999px;
  background: var(--accent);
  color: #f4f6f0;
  font-size: 14px;
  font-weight: 500;
  transition: opacity 0.16s ease, background 0.16s ease;
}

.submit-bar__btn:hover:not(:disabled) {
  background: var(--accent-2);
}

.submit-bar__btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.done-bar {
  display: flex;
  justify-content: flex-end;
}

.done-bar__btn {
  padding: 9px 20px;
  border-radius: 999px;
  border: 1px solid var(--accent);
  color: var(--accent);
  font-size: 13.5px;
}

.done-bar__btn:hover {
  background: var(--chip);
}

@media (max-width: 720px) {
  .opts,
  .blanks {
    grid-template-columns: 1fr;
  }
  .fb__row {
    grid-template-columns: 1fr;
    gap: 2px;
  }
}
</style>

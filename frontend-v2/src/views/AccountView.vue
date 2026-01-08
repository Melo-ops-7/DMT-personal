<template>
  <div class="account">
    <!-- ================= 未登录：上锁 ================= -->
    <section v-if="!logged" class="band band--tight lock">
      <div class="wrap lock__grid">
        <div>
          <span class="lock__badge" aria-hidden="true">
            <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.6">
              <rect x="4.5" y="10.5" width="15" height="10" rx="2.4" />
              <path d="M8 10.5V7.8a4 4 0 0 1 8 0v2.7" stroke-linecap="round" />
              <circle cx="12" cy="15.6" r="1.15" fill="currentColor" stroke="none" />
            </svg>
          </span>
          <h1 class="lock__title">登录查看您的个人中心</h1>
          <p class="lock__text">
            我的课程、课程练习、章节考试、学情分析、智能助教，这五块都跟着账号走。登录之后，进度、错题和成绩才会存在同一个地方。
          </p>
          <div class="lock__actions">
            <RouterLink class="btn btn--primary" :to="`/login?redirect=${encodeURIComponent('/account')}`">
              登录 / 注册<span class="arr" aria-hidden="true">→</span>
            </RouterLink>
            <RouterLink class="btn btn--line" to="/courses">先去逛课程</RouterLink>
          </div>
        </div>

        <ul class="lock__list">
          <li v-for="m in menus" :key="m.key" class="lock__row">
            <span class="lock__row-name">{{ m.label }}</span>
            <span class="lock__row-hint">{{ m.short }}</span>
            <svg
              class="lock__row-icon"
              viewBox="0 0 24 24"
              width="14"
              height="14"
              fill="none"
              stroke="currentColor"
              stroke-width="1.7"
              aria-hidden="true"
            >
              <rect x="5" y="11" width="14" height="9" rx="2.2" />
              <path d="M8.4 11V8.2a3.6 3.6 0 0 1 7.2 0V11" stroke-linecap="round" />
            </svg>
          </li>
        </ul>
      </div>
    </section>

    <!-- ================= 已登录 ================= -->
    <template v-else>
      <section class="band band--tight account__head">
        <div class="wrap">
          <h1 class="account__cap">个人中心</h1>
          <aside class="account__card">
            <img v-if="avatarUrl" class="account__avatar account__avatar--img" :src="avatarUrl" alt="" />
            <span v-else class="account__avatar" aria-hidden="true">{{ name.slice(0, 1) }}</span>
            <div class="account__id">
              <p class="account__who">
                {{ name }}
                <span class="account__tag">{{ vip ? 'VIP 学员' : '普通学员' }}</span>
              </p>
              <p class="account__meta mono">
                <span>手机号：{{ mobileText }}</span>
                <span>账号 ID：{{ selfId || '—' }}</span>
              </p>
            </div>
          </aside>
        </div>
      </section>

      <section class="wrap dash">
        <nav class="dash__nav" aria-label="个人中心">
          <button
            v-for="(m, i) in menus"
            :key="m.key"
            class="dash__item"
            :class="{ 'is-on': tab === m.key }"
            type="button"
            @click="select(m.key)"
          >
            <span class="dash__idx mono">{{ String(i + 1).padStart(2, '0') }}</span>
            <span class="dash__label">{{ m.label }}</span>
            <span class="dash__chev" aria-hidden="true">→</span>
          </button>
        </nav>

        <div class="dash__panel">
          <header class="panel__head">
            <div>
              <h2 class="panel__title">{{ current.label }}</h2>
            </div>
            <span v-if="countOf(tab) !== null && tab !== 'assistant'" class="panel__tag mono">{{ countOf(tab) }} 条</span>
          </header>

          <!-- 我的课程 -->
          <div v-if="tab === 'courses'">
            <p v-if="panel.courses === 'loading'" class="hint">正在取已购课程…</p>
            <p v-else-if="panel.courses === 'error'" class="hint hint--err">
              {{ errors.courses }}
              <button class="link" type="button" @click="retry('courses')">重试</button>
            </p>
            <p v-else-if="!purchased.length" class="hint">这个账号名下还没有已购课程。</p>

            <div v-else class="courses">
              <article v-for="c in purchased" :key="c.key" class="mcourse">
                <RouterLink v-if="c.learnTo" class="mcourse__cover" :to="c.learnTo" :aria-label="`开始学习 ${c.title}`">
                  <img v-if="c.frame" class="mcourse__fill" :src="c.frame" alt="" aria-hidden="true" />
                  <img v-if="c.cover" class="mcourse__img" :src="c.cover" :alt="c.title" decoding="async" @error="c.cover = ''" />
                  <span v-else class="mcourse__blank" aria-hidden="true"></span>
                  <span class="mcourse__play">
                    <svg viewBox="0 0 24 24" width="16" height="16" fill="currentColor" aria-hidden="true">
                      <path d="M9 6.5v11l9-5.5z" />
                    </svg>
                    开始学习
                  </span>
                </RouterLink>
                <div v-else class="mcourse__cover">
                  <img v-if="c.cover" class="mcourse__img" :src="c.cover" :alt="c.title" decoding="async" @error="c.cover = ''" />
                  <span v-else class="mcourse__blank" aria-hidden="true"></span>
                </div>

                <p class="mcourse__title">{{ c.title }}</p>
                <p class="mcourse__meta">
                  {{ c.lessons ? `${c.lessons} 讲` : '讲数未标注' }}
                  <template v-if="c.hours"> · {{ c.hours }} 小时</template>
                </p>
                <p class="mcourse__links">
                  <RouterLink v-if="c.learnTo" :to="c.learnTo">上课</RouterLink>
                  <RouterLink v-if="c.introTo" :to="c.introTo">大纲</RouterLink>
                  <span v-if="!c.learnTo">本地暂无对应课程</span>
                </p>
              </article>
            </div>
          </div>

          <!-- 课程练习（FR-010 ~ FR-021） -->
          <div v-else-if="tab === 'practice'">
            <PracticePanel
              :student-id="selfId"
              :courses="purchased"
              :history="practices"
              @refresh="refreshPracticeAndAnalytics"
            />
          </div>

          <!-- 章节考试（FR-036 ~ FR-040） -->
          <div v-else-if="tab === 'exam'">
            <ChapterExamPanel
              :student-id="selfId"
              :courses="purchased"
              :history="exams"
              @refresh="refreshPracticeAndAnalytics"
            />
          </div>

          <!-- 学情分析（FR-022 ~ FR-024） -->
          <div v-else-if="tab === 'analytics'">
            <p v-if="panel.analytics === 'loading'" class="hint">正在算学情…</p>
            <p v-else-if="panel.analytics === 'error'" class="hint hint--err">
              {{ errors.analytics }}
              <button class="link" type="button" @click="retry('analytics')">重试</button>
            </p>

            <template v-else>
              <div class="meters">
                <div v-for="m in meters" :key="m.label" class="meter">
                  <span class="meter__value">{{ m.value }}</span>
                  <span class="meter__label">{{ m.label }}</span>
                  <span v-if="m.note" class="meter__note mono">{{ m.note }}</span>
                </div>
              </div>

              <!-- 趋势折线图 + 等高可滑动薄弱点归因 -->
              <div class="analytics-grid">
                <section class="acard">
                  <header class="acard__head">
                    <div>
                      <p class="eyebrow acard__eyebrow">分章节掌握度趋势</p>
                      <p class="acard__sub">按日期统计已判分作答正确率（虚线为 60% 薄弱阈值）</p>
                    </div>
                  </header>
                  <div class="acard__body">
                    <AnalyticsTrendChart :trend="analytics.trend || []" />
                  </div>
                </section>

                <section class="acard">
                  <header class="acard__head">
                    <div>
                      <p class="eyebrow acard__eyebrow">薄弱知识点归因（Top 3）</p>
                      <p class="acard__sub">正确率低于 60% 的章节按升序展示，支持框内滑动</p>
                    </div>
                    <span class="acard__count mono">{{ (analytics.weakPoints || []).length }} 项</span>
                  </header>
                  <div class="acard__body acard__scroll">
                    <p v-if="!analytics.weakPoints?.length" class="hint hint--flat">
                      还没有判出薄弱点。做完练习和章节考试之后，这里会按正确率列出需要补回来的知识点。
                    </p>
                    <ul v-else class="weak-cards">
                      <li v-for="(w, i) in analytics.weakPoints" :key="w.courseId || i" class="wcard">
                        <div class="wcard__top">
                          <span class="wcard__rank mono">#{{ i + 1 }}</span>
                          <span class="wcard__name">{{ w.courseTitle || w.chapterTitle || '未命名章节' }}</span>
                          <span class="wcard__acc mono">{{ percent(w.accuracy) }}</span>
                        </div>
                        <p class="wcard__reason">{{ w.reason || w.advice }}</p>
                      </li>
                    </ul>
                  </div>
                </section>
              </div>

              <AnalyticsChat :student-id="selfId" />
            </template>
          </div>

          <!-- 智能助教：对话框 -->
          <div v-else class="assistant">
            <AssistantChat :student-id="selfId" @saved="refreshAssistant" />
          </div>
        </div>
      </section>
    </template>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { user, profile, displayName, applyProfile, signOut, maskMobile, studentId } from '@/data/session'
import { checkCredentialsApi, getMemberInfoApi, getPurchasedCoursesApi } from '@/api/member'
import { getPracticeHistoryApi, getAnalyticsApi, getConversationsApi } from '@/api/learning'
import AssistantChat from '@/components/AssistantChat.vue'
import AnalyticsChat from '@/components/AnalyticsChat.vue'
import AnalyticsTrendChart from '@/components/AnalyticsTrendChart.vue'
import PracticePanel from '@/components/PracticePanel.vue'
import ChapterExamPanel from '@/components/ChapterExamPanel.vue'
import { findCourseBySourceId, findCourseByName } from '@/data/courses'
import { frameOf } from '@/data/coverFrame'

const route = useRoute()
const router = useRouter()

const menus = [
  { key: 'courses', label: '我的课程', short: '已购课程，点开就上课', title: '我的课程' },
  { key: 'practice', label: '课程练习', short: '按章节做的随堂练习', title: '课程练习' },
  { key: 'exam', label: '章节考试', short: '整章测验与成绩单', title: '章节考试' },
  { key: 'analytics', label: '学情分析', short: '掌握度、薄弱点与趋势', title: '学情分析' },
  { key: 'assistant', label: '智能助教', short: '带着讲义答疑的会话', title: '智能助教' }
]

const tab = ref(['courses', 'practice', 'exam', 'analytics', 'assistant'].includes(route.query.tab) ? route.query.tab : 'courses')
const current = computed(() => menus.find((m) => m.key === tab.value))

const logged = computed(() => !!user.value)
const name = computed(() => displayName() || '学员')
const avatarUrl = computed(() => profile.value?.avatar || '')
const vip = computed(() => Boolean(profile.value?.isVip))
const mobileText = computed(() => maskMobile(profile.value?.mobile) || '手机号未返回')

const panel = reactive({ courses: 'idle', practice: 'idle', exam: 'idle', analytics: 'idle', assistant: 'idle' })
const errors = reactive({ courses: '', practice: '', exam: '', analytics: '', assistant: '' })

const purchased = ref([])
const practices = ref([])
const exams = ref([])
const analytics = ref({})
const conversations = ref([])

/* 助教会话归属的学员 id，登录态变了要跟着变 */
const selfId = computed(() => studentId() || '')

/* 每答完一轮，左侧「智能助教」的会话数跟着更新 */
function refreshAssistant() {
  if (panel.assistant !== 'done') return
  getConversationsApi(studentId())
    .then(({ items }) => {
      conversations.value = (items || []).map(normalizeConversation)
    })
    .catch(() => {})
}

function countOf(key) {
  if (key === 'courses') return panel.courses === 'done' ? purchased.value.length : null
  if (key === 'practice') return panel.practice === 'done' ? practices.value.length : null
  if (key === 'exam') return panel.exam === 'done' ? exams.value.length : null
  if (key === 'assistant') return panel.assistant === 'done' ? conversations.value.length : null
  return null
}

function select(key) {
  tab.value = key
  router.replace({ query: { ...route.query, tab: key } })
  // 助教是对话框，比列表高，切过去时把它整个带进视口，免得输入框卡在屏幕外
  if (key === 'assistant') {
    nextTick(() => {
      const panel = document.querySelector('.dash__panel')
      if (!panel) return
      const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches
      requestAnimationFrame(() => panel.scrollIntoView({ block: 'start', behavior: reduce ? 'auto' : 'smooth' }))
    })
  }
}

watch(tab, (key) => ensure(key))

/* ---------- 记录归一 ---------- */

function formatTime(value) {
  if (!value) return ''
  const s = String(value).replace('T', ' ')
  return s.length >= 16 ? s.slice(0, 16) : s
}

function scoreText(raw) {
  if (raw === null || raw === undefined || raw === '') return null
  const n = Number(raw)
  return Number.isFinite(n) ? `${Math.round(n)} 分` : null
}

function normalizeSession(s) {
  const isExam = (s.sessionType || s.type || '').toLowerCase().includes('exam')
  return {
    id: s.practiceId || s.id || s.sessionId,
    title: s.courseTitle || s.title || s.chapterTitle || '未命名课程',
    questions: Number(s.questionCount ?? s.questionNum ?? s.totalQuestions ?? 0) || '',
    score: scoreText(s.score ?? s.totalScore ?? s.earnedScore),
    status: (s.status || '').toLowerCase(),
    when: formatTime(s.submittedAt || s.createdAt || s.updatedAt),
    pendingText: (s.status || '').toLowerCase().includes('progress') ? '进行中' : '未交卷',
    typeText: isExam || tab.value === 'exam' ? '章节考试' : '随堂练习'
  }
}

function recordsOf(key) {
  const list = key === 'exam' ? exams.value : practices.value
  return list.map((s) => ({ ...normalizeSession(s), typeText: key === 'exam' ? '章节考试' : '随堂练习' }))
}

/* ---------- 面板数据 ---------- */

function normalizeCourse(item, index) {
  const sourceId = item.courseId ?? item.course_id ?? item.id ?? ''
  // 先按上游 id 对；对不上再按标题对（有些课只在已购列表里出现，没有公开 id）
  const local = findCourseBySourceId(sourceId) || findCourseByName(item.title || item.name)
  const cover = local?.cover || item.cover || ''
  const lessons = Number(item.lessonNum ?? item.lesson_num ?? local?.lessons ?? 0)
  const hours = local?.hours || (item.duration ? (Number(item.duration) / 3600).toFixed(1) : '')
  return {
    key: `${sourceId || 'x'}-${index}`,
    sourceId: String(sourceId || local?.sourceId || ''),
    title: item.title || item.name || local?.name || '未命名课程',
    cover,
    frame: local ? frameOf(local.cover) : '',
    lessons,
    hours,
    // 带上这门课在平台上的真实编号，学习页拿它取课时和播放凭证
    learnTo: local ? `/learn/${local.id}${sourceId ? `?source=${encodeURIComponent(sourceId)}` : ''}` : '',
    introTo: local ? `/courses/${local.id}` : ''
  }
}

function normalizeConversation(c, index) {
  const msgs = c.messages || c.messageCount || 0
  return {
    id: c.id || c.conversationId || index,
    title: c.title || c.question || c.lastQuestion || '一次问答',
    turns: Number(c.turnCount ?? c.messageCount ?? msgs ?? 0) || 0,
    when: formatTime(c.updatedAt || c.createdAt)
  }
}

function percent(v) {
  if (v === null || v === undefined || v === '') return '—'
  const n = Number(v)
  if (!Number.isFinite(n)) return '—'
  return `${Math.round(n <= 1 ? n * 100 : n)}%`
}

const meters = computed(() => {
  const p = analytics.value?.profile || {}
  const enrolled = p.enrolledCourses ?? p.purchasedCourseCount ?? purchased.value.length ?? null
  const studied = p.completedVideos ?? p.completedVideoCount ?? null
  const total = p.totalVideos ?? p.totalVideoCount ?? null
  const subj = p.subjectiveAvgScore
  let subjVal = '—'
  let subjNote = '/ 100 分（论述+场景）'
  if (subj !== undefined && subj !== null && Number.isFinite(Number(subj))) {
    const raw = Number(subj)
    const hundred = raw <= 1 ? raw * 100 : raw
    const rounded = Math.round(hundred * 10) / 10
    subjVal = Number.isInteger(rounded) ? `${rounded}` : rounded.toFixed(1)
  }
  return [
    { label: '已购课程', value: enrolled === null ? '—' : `${enrolled}`, note: '门' },
    {
      label: '已学课时',
      value: studied === null ? '—' : `${studied}`,
      note: total === null ? '' : `/ ${total} 讲`
    },
    { label: '平均正确率', value: percent(p.overallAccuracy), note: '练习与考试合并' },
    { label: '主观题均分', value: subjVal, note: subjNote },
    { label: '最近学习', value: formatTime(p.lastActiveAt) ? formatTime(p.lastActiveAt).slice(5, 10) : '—', note: '按最近一次作答' }
  ]
})

function refreshPracticeAndAnalytics() {
  ensure('practice', true)
  ensure('exam', true)
  ensure('analytics', true)
}

async function ensure(key, force = false) {
  if (!logged.value) return
  if (!force && (panel[key] === 'done' || panel[key] === 'loading')) return
  panel[key] = 'loading'
  errors[key] = ''
  try {
    if (key === 'courses') {
      const { list } = await getPurchasedCoursesApi()
      purchased.value = list.map(normalizeCourse)
    } else if (key === 'practice' || key === 'exam') {
      const list = await getPracticeHistoryApi(studentId(), key === 'exam' ? 'chapter_exam' : 'practice')
      const normalized = Array.isArray(list) ? list : []
      if (key === 'exam') exams.value = normalized
      else practices.value = normalized
    } else if (key === 'analytics') {
      analytics.value = (await getAnalyticsApi(studentId())) || {}
    } else if (key === 'assistant') {
      const { items } = await getConversationsApi(studentId())
      conversations.value = (items || []).map(normalizeConversation)
    }
    panel[key] = 'done'
  } catch (e) {
    panel[key] = 'error'
    errors[key] = e?.message || '没取到数据'
  }
}

function retry(key) {
  ensure(key, true)
}

async function loadProfile() {
  try {
    const info = await getMemberInfoApi()
    if (info) applyProfile(info)
  } catch {
    /* 资料拿不到就先用手上缓存的 */
  }
}

onMounted(async () => {
  if (!logged.value) return
  try {
    const valid = await checkCredentialsApi()
    if (!valid) {
      signOut()
      return
    }
  } catch {
    /* 网络问题不算过期 */
  }
  await loadProfile()
  await ensure(tab.value)
  // 其余面板在后台补齐，左侧数字与右上角统计不用等用户点
  for (const key of ['courses', 'practice', 'exam', 'analytics', 'assistant']) {
    if (key !== tab.value) ensure(key)
  }
})
</script>

<style scoped>
.account {
  background: var(--bg);
  min-height: 100vh;
}

/* ================= 上锁态 ================= */

.lock {
  display: flex;
  align-items: center;
  min-height: calc(100vh - 64px);
}

.lock {
  display: flex;
  align-items: center;
  min-height: calc(100vh - 64px);
}

.lock__grid {
  display: grid;
  grid-template-columns: minmax(0, 1.05fr) minmax(0, 0.95fr);
  align-items: center;
  gap: clamp(32px, 5vw, 80px);
}

.lock__badge {
  display: grid;
  place-items: center;
  width: 52px;
  height: 52px;
  margin-bottom: 20px;
  border-radius: 50%;
  background: var(--chip);
  color: var(--accent);
}

.lock__title {
  font-size: clamp(32px, 3.8vw, 48px);
  color: var(--ink-deep);
}

.lock__text {
  margin-top: 14px;
  max-width: 30em;
  font-size: 14px;
  line-height: 1.8;
  color: var(--soft);
}

.lock__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-top: 26px;
}

.lock__list {
  list-style: none;
  margin: 0;
  padding: 0;
  border-top: 1px solid var(--line);
}

.lock__row {
  display: grid;
  grid-template-columns: minmax(0, auto) minmax(0, 1fr) auto;
  align-items: center;
  gap: 14px;
  padding: 15px 2px;
  border-bottom: 1px solid var(--line);
  color: var(--faint);
}

.lock__row-name {
  font-family: var(--serif);
  font-size: 19px;
  color: var(--soft);
}

.lock__row-hint {
  font-size: 12px;
  color: var(--faint);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.lock__row-icon {
  color: var(--faint);
  opacity: 0.8;
}

/* ================= 头部 ================= */

/* 底部一条细线，把问候区和下面的功能面板隔开 */
/* 整体上移贴近导航，底部只留一小段空隙挨住分隔线 */
.account__head {
  padding-block: 28px 26px;
  border-bottom: 1px solid var(--line);
}

/* 圈上面的大字标题 */
.account__cap {
  font-family: var(--serif);
  font-size: clamp(26px, 3vw, 38px);
  letter-spacing: -0.02em;
  color: var(--ink-deep);
}

.account__cap + .account__card {
  margin-top: 20px;
}

/* 资料卡：头像在左，名字+身份标签一行，下面手机号和账号 ID */
.account__card {
  display: flex;
  align-items: center;
  gap: 26px;
  padding: 30px 36px;
  border-radius: 16px;
  background: var(--stage);
  border: 1px solid var(--line);
}

.account__avatar {
  display: grid;
  place-items: center;
  flex: 0 0 auto;
  width: 92px;
  height: 92px;
  border-radius: 50%;
  background: var(--chip);
  color: var(--accent);
  font-family: var(--serif);
  font-size: 38px;
  text-transform: uppercase;
}

.account__avatar--img {
  display: block;
  object-fit: cover;
}

.account__id {
  min-width: 0;
}

.account__who {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  font-family: var(--serif);
  font-size: clamp(24px, 2.4vw, 32px);
  letter-spacing: -0.02em;
  overflow-wrap: anywhere;
}

.account__tag {
  padding: 4px 14px;
  border-radius: 999px;
  background: var(--chip);
  font-family: var(--sans);
  font-size: 13px;
  letter-spacing: 0;
  color: var(--accent);
  white-space: nowrap;
}

.account__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 28px;
  margin-top: 10px;
  font-size: 13px;
  color: var(--faint);
}

/* ================= 仪表盘 ================= */

/* 头部（问候+资料卡）和下面的面板之间用一条细线+空隙明显隔开 */
.dash {
  display: grid;
  grid-template-columns: minmax(180px, 220px) minmax(0, 1fr);
  gap: clamp(22px, 3.4vw, 52px);
  padding-top: clamp(32px, 4.5vw, 60px);
  padding-bottom: clamp(56px, 6vw, 96px);
}

.dash__nav {
  position: sticky;
  top: 84px;
  align-self: start;
  padding-right: 8px;
}

.dash__item {
  display: grid;
  grid-template-columns: 26px minmax(0, 1fr) 14px;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 13px 14px;
  margin-bottom: 2px;
  border: 0;
  border-radius: 10px;
  background: transparent;
  font: inherit;
  text-align: left;
  color: var(--soft);
  cursor: pointer;
  transition: background 0.2s var(--glide), color 0.2s var(--glide);
}

.dash__item:hover {
  background: var(--chip-hover);
  color: var(--ink);
}

.dash__item.is-on {
  background: var(--chip);
  color: var(--ink);
}

.dash__idx {
  font-size: 11.5px;
  color: var(--faint);
}

.dash__item.is-on .dash__idx {
  color: var(--accent);
}

.dash__label {
  font-size: 16px;
  letter-spacing: -0.01em;
}

.dash__chev {
  font-size: 12px;
  color: var(--faint);
  opacity: 0;
  transform: translateX(-3px);
  transition: opacity 0.2s var(--glide), transform 0.2s var(--glide);
}

.dash__item.is-on .dash__chev,
.dash__item:hover .dash__chev {
  opacity: 1;
  transform: translateX(0);
}

.dash__panel {
  min-height: 320px;
  padding-top: 4px;
}

.panel__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 18px;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--line);
  margin-bottom: 22px;
}

.panel__title {
  font-family: var(--serif);
  font-size: clamp(24px, 2.4vw, 30px);
  letter-spacing: -0.02em;
  color: var(--ink-deep);
}

.panel__tag {  flex: none;
  padding: 5px 10px;
  border-radius: var(--pill);
  border: 1px solid var(--line);
  font-size: 10.5px;
  color: var(--soft);
}

.hint {
  padding: 22px 22px;
  border-radius: 14px;
  border: 1px dashed var(--line);
  background: #fff;
  font-size: 13px;
  line-height: 1.75;
  color: var(--soft);
}

.hint--err {
  color: #a4422f;
}

.hint--flat {
  padding: 14px 0;
  border: 0;
  background: transparent;
  color: var(--faint);
  font-size: 12.5px;
}

.hint .link {
  margin-left: 6px;
}

/* ---------- 我的课程 ---------- */

.courses {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: clamp(16px, 2vw, 26px);
}

.mcourse__cover {
  position: relative;
  display: block;
  overflow: hidden;
  aspect-ratio: 16 / 9;
  border-radius: 14px;
  background: #e7e5dc;
  isolation: isolate;
}

.mcourse__fill,
.mcourse__img {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
}

.mcourse__fill {
  object-fit: cover;
  filter: saturate(0.96);
}

.mcourse__img {
  object-fit: contain;
  z-index: 1;
}

.mcourse__blank {
  position: absolute;
  inset: 0;
  background: var(--chip);
}

.mcourse__play {
  position: absolute;
  inset: 0;
  z-index: 2;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  font-size: 12.5px;
  color: #fff;
  background: rgba(20, 29, 24, 0.46);
  opacity: 0;
  transition: opacity 0.22s var(--glide);
}

.mcourse__cover:hover .mcourse__play,
.mcourse__cover:focus-visible .mcourse__play {
  opacity: 1;
}

.mcourse__title {
  margin-top: 11px;
  font-size: 14.5px;
  line-height: 1.45;
  color: var(--ink);
}

.mcourse__meta {
  margin-top: 3px;
  font-size: 11.5px;
  color: var(--faint);
}

.mcourse__links {
  display: flex;
  gap: 12px;
  margin-top: 8px;
  font-size: 12px;
  color: var(--faint);
}

.mcourse__links a {
  color: var(--accent);
  text-decoration: none;
}

.mcourse__links a:hover {
  text-decoration: underline;
  text-underline-offset: 3px;
}

/* ---------- 记录列表 ---------- */

.rows {
  list-style: none;
  margin: 0;
  padding: 0;
  border-top: 1px solid var(--line);
}

.row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
  padding: 14px 2px;
  border-bottom: 1px solid var(--line);
}

.row__main {
  min-width: 0;
}

.row__title {
  font-size: 14px;
  color: var(--ink);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.row__meta {
  display: flex;
  gap: 6px;
  margin-top: 4px;
  font-size: 11px;
  color: var(--faint);
}

.row__score {
  flex: none;
  font-family: var(--serif);
  font-size: 17px;
  color: var(--ink);
}

.row__score--muted {
  font-family: var(--sans);
  font-size: 12px;
  color: var(--faint);
}

/* ---------- 学情 ---------- */

.meters {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 12px;
}

.analytics-grid {
  margin-top: 22px;
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(0, 1fr);
  gap: 16px;
  align-items: stretch;
}

.acard {
  display: flex;
  flex-direction: column;
  height: 410px;
  min-height: 0;
  padding: 20px 20px 16px;
  border-radius: 14px;
  background: var(--stage);
  border: 1px solid var(--line);
}

.acard__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 12px;
  flex: none;
}

.acard__eyebrow {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
}

.acard__sub {
  margin-top: 4px;
  font-size: 13px;
  color: var(--muted);
}

.acard__count {
  font-size: 13px;
  color: #a4422f;
  padding: 3px 10px;
  border-radius: 999px;
  background: #f5e2dc;
  white-space: nowrap;
}

.acard__body {
  flex: 1;
  min-height: 0;
}

.acard__scroll {
  overflow-y: auto;
  padding-right: 4px;
}

.weak-cards {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.wcard {
  padding: 14px 16px;
  border-radius: 10px;
  background: var(--bg);
  border: 1px solid var(--hairline);
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.wcard__top {
  display: flex;
  align-items: center;
  gap: 8px;
}

.wcard__rank {
  font-size: 12.5px;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 999px;
  background: #f2ddd6;
  color: #a4422f;
  flex: none;
}

.wcard__name {
  flex: 1;
  min-width: 0;
  font-size: 15.5px;
  font-weight: 600;
  color: var(--ink-deep);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.wcard__acc {
  font-size: 14.5px;
  font-weight: 600;
  color: #a4422f;
  flex: none;
}

.wcard__reason {
  font-size: 14.5px;
  color: var(--soft);
  line-height: 1.72;
}

.meter {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 18px 16px;
  border-radius: 14px;
  background: var(--stage);
  border: 1px solid var(--line);
}

.meter__value {
  font-family: var(--sans);
  font-size: 28px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  letter-spacing: -0.02em;
  line-height: 1.15;
  color: var(--ink-deep);
}

.meter__label {
  font-size: 14px;
  color: var(--soft);
}

.meter__note {
  font-size: 12.5px;
  color: var(--muted);
}

.sub {
  margin-top: 30px;
  padding-top: 22px;
  border-top: 1px solid var(--line);
}

.weak {
  list-style: none;
  margin: 0;
  padding: 0;
}

.weak__row {
  display: grid;
  grid-template-columns: minmax(0, 1.1fr) 62px minmax(0, 1.6fr);
  align-items: baseline;
  gap: 14px;
  padding: 12px 2px;
  border-bottom: 1px solid var(--hairline);
  font-size: 13px;
}

.weak__name {
  color: var(--ink);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.weak__acc {
  font-size: 11.5px;
  color: #a4422f;
}

.weak__reason {
  font-size: 12.5px;
  color: var(--faint);
  line-height: 1.6;
}

@media (max-width: 1024px) {
  .dash {
    grid-template-columns: 1fr;
    gap: 20px;
  }
  .dash__nav {
    position: static;
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    padding-bottom: 4px;
  }
  .dash__idx,
  .dash__chev {
    display: none;
  }
  .dash__item {
    grid-template-columns: auto;
    width: auto;
    white-space: nowrap;
    padding: 9px 14px;
    border-radius: var(--pill);
    border: 1px solid var(--line);
  }
  .dash__item.is-on {
    border-color: var(--accent);
  }
  .meters {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .analytics-grid {
    grid-template-columns: 1fr;
  }
  .acard {
    height: auto;
  }
  .acard__scroll {
    max-height: 320px;
  }
  .courses {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 900px) {
  .lock__grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 560px) {
  .courses {
    grid-template-columns: 1fr;
  }
  .weak__row {
    grid-template-columns: minmax(0, 1fr) 54px;
    row-gap: 4px;
  }
  .weak__reason {
    grid-column: 1 / -1;
  }
}
</style>

<template>
  <div class="learn">
    <section class="band band--tight learn__head">
      <div class="wrap">
        <p class="learn__crumb mono">
          <RouterLink to="/account">个人中心</RouterLink>
          <span aria-hidden="true">/</span>
          <RouterLink :to="`/courses/${course?.id || ''}`">{{ course?.name || '课程' }}</RouterLink>
        </p>
        <div class="learn__top">
          <div>
            <p class="eyebrow">正在学习</p>
            <h1 class="learn__title">{{ course?.name || '课程找不到' }}</h1>
            <p v-if="course" class="learn__meta mono">
              {{ course.code }} · {{ course.direction }} · {{ course.lessons }} 讲 · {{ course.hours }} 小时 ·
              {{ course.level }}
            </p>
          </div>
          <div v-if="logged" class="learn__prog">
            <span class="learn__prog-num">{{ doneCount }}/{{ videos.length || course?.lessons || 0 }}</span>
            <span class="learn__prog-label">已学课时</span>
          </div>
        </div>
      </div>
    </section>

    <section class="wrap learn__body">
      <div class="learn__main">
        <div class="learn__stage" ref="stageEl">
          <div id="learn-player" class="learn__player" :class="{ 'is-idle': !ready }"></div>

          <!-- 自建控制条：暂停 / 进度 / 时间 / 音量 / 全屏。
               不依赖点播播放器自带的那套皮肤，那套在加密流下会渲染不全。 -->
          <div v-if="state === 'ready'" class="learn__pc">
            <button class="learn__pc-btn" type="button" :aria-label="playing ? '暂停' : '播放'" @click="togglePlay">
              <svg v-if="!playing" viewBox="0 0 16 16" aria-hidden="true">
                <path d="M4 2.6v10.8a.6.6 0 0 0 .92.5l8.1-5.4a.6.6 0 0 0 0-1L4.92 2.1A.6.6 0 0 0 4 2.6Z" fill="currentColor" />
              </svg>
              <svg v-else viewBox="0 0 16 16" aria-hidden="true">
                <rect x="4" y="2.6" width="3.2" height="10.8" rx="1" fill="currentColor" />
                <rect x="8.8" y="2.6" width="3.2" height="10.8" rx="1" fill="currentColor" />
              </svg>
            </button>

            <span class="learn__pc-time mono">{{ timeText(current) }} / {{ timeText(duration) }}</span>

            <input
              class="learn__pc-range"
              type="range"
              min="0"
              :max="duration || 0"
              step="0.1"
              :value="current"
              :style="`--p:${duration ? (current / duration) * 100 : 0}%`"
              aria-label="播放进度"
              @input="onSeekInput"
              @change="onSeekCommit"
              @pointerdown="dragging = true"
              @pointerup="dragging = false"
            />

            <!-- 音量：点按钮静音/恢复，鼠标移上去（或键盘聚焦）拉出小滑杆细调 -->
            <div class="learn__pc-vol">
              <button
                class="learn__pc-btn"
                type="button"
                :aria-label="volume === 0 ? '恢复音量' : '静音'"
                :title="volume === 0 ? '恢复音量' : `静音（当前 ${Math.round(volume * 100)}%）`"
                @click="toggleMute"
              >
                <svg v-if="volume === 0" viewBox="0 0 16 16" aria-hidden="true">
                  <path d="M3 6.2h2.1L8.6 3.4a.5.5 0 0 1 .8.4v8.4a.5.5 0 0 1-.8.4L5.1 9.8H3a.7.7 0 0 1-.7-.7V6.9a.7.7 0 0 1 .7-.7Z" fill="currentColor" />
                  <path d="M10.6 6.3l3.2 3.4M13.8 6.3l-3.2 3.4" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" />
                </svg>
                <svg v-else-if="volume < 0.5" viewBox="0 0 16 16" aria-hidden="true">
                  <path d="M3 6.2h2.1L8.6 3.4a.5.5 0 0 1 .8.4v8.4a.5.5 0 0 1-.8.4L5.1 9.8H3a.7.7 0 0 1-.7-.7V6.9a.7.7 0 0 1 .7-.7Z" fill="currentColor" />
                  <path d="M10.7 6.2a2.6 2.6 0 0 1 0 3.6" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" />
                </svg>
                <svg v-else viewBox="0 0 16 16" aria-hidden="true">
                  <path d="M3 6.2h2.1L8.6 3.4a.5.5 0 0 1 .8.4v8.4a.5.5 0 0 1-.8.4L5.1 9.8H3a.7.7 0 0 1-.7-.7V6.9a.7.7 0 0 1 .7-.7Z" fill="currentColor" />
                  <path d="M10.5 6a2.8 2.8 0 0 1 0 4" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" />
                  <path d="M12.6 4.3a5.4 5.4 0 0 1 0 7.4" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" />
                </svg>
              </button>
              <input
                class="learn__pc-range learn__pc-vol-range"
                type="range"
                min="0"
                max="1"
                step="0.01"
                :value="volume"
                :style="`--p:${volume * 100}%`"
                aria-label="音量"
                @input="onVolumeInput"
              />
            </div>

            <button class="learn__pc-btn" type="button" :aria-label="isFull ? '退出全屏' : '全屏'" @click="toggleFull">
              <svg v-if="!isFull" viewBox="0 0 16 16" aria-hidden="true">
                <path d="M2.4 6.2V3.4a1 1 0 0 1 1-1h2.8M13.6 6.2V3.4a1 1 0 0 0-1-1H9.8M2.4 9.8v2.8a1 1 0 0 0 1 1h2.8M13.6 9.8v2.8a1 1 0 0 1-1 1H9.8" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" />
              </svg>
              <svg v-else viewBox="0 0 16 16" aria-hidden="true">
                <path d="M6 2.6v2.4a1 1 0 0 1-1 1H2.6M10 2.6v2.4a1 1 0 0 0 1 1h2.4M6 13.4V11a1 1 0 0 0-1-1H2.6M10 13.4V11a1 1 0 0 1 1-1h2.4" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" />
              </svg>
            </button>
          </div>

          <div v-if="state !== 'ready'" class="learn__veil">
            <template v-if="state === 'need-login'">
              <p class="learn__veil-title">登录后就能上课</p>
              <p class="learn__veil-text">课时视频绑在你的大码头账号上，登录后这里直接播放。</p>
              <div class="learn__veil-actions">
                <RouterLink class="btn btn--primary" :to="`/login?redirect=${encodeURIComponent(route.fullPath)}`">
                  去登录<span class="arr" aria-hidden="true">→</span>
                </RouterLink>
                <RouterLink class="btn btn--line" to="/courses">先看课程大纲</RouterLink>
              </div>
            </template>

            <template v-else-if="state === 'expired'">
              <p class="learn__veil-title">登录凭证过期了</p>
              <p class="learn__veil-text">重新登录一次，课时和进度都会回来。</p>
              <div class="learn__veil-actions">
                <RouterLink class="btn btn--primary" :to="`/login?redirect=${encodeURIComponent(route.fullPath)}`">
                  重新登录<span class="arr" aria-hidden="true">→</span>
                </RouterLink>
              </div>
            </template>

            <template v-else-if="state === 'loading'">
              <span class="learn__spinner" aria-hidden="true"></span>
              <p class="learn__veil-title">正在连点播服务</p>
              <p class="learn__veil-text">{{ activeVideo?.title || course?.name || '' }}</p>
            </template>

            <template v-else-if="state === 'error'">
              <p class="learn__veil-title">{{ errorTitle }}</p>
              <p class="learn__veil-text">{{ errorText }}</p>
              <div class="learn__veil-actions">
                <button v-if="activeVideo" class="btn btn--line" type="button" @click="pickVideo(activeVideo)">
                  重试
                </button>
                <RouterLink class="btn btn--line" to="/courses">去挑别的课</RouterLink>
              </div>
            </template>

            <template v-else>
              <p class="learn__veil-title">{{ videos.length ? '选一讲开始' : '这门课还没有视频' }}</p>
              <p class="learn__veil-text">
                {{ videos.length ? '右侧目录点一下就播，学完的课时会自动打勾。' : '课时视频还没同步过来，先看看课程大纲。' }}
              </p>
            </template>
          </div>
        </div>

        <div class="learn__bar">
          <div class="learn__now">
            <span class="learn__now-idx mono">{{ activeVideo ? `第 ${activeIndex + 1} 讲` : '未选择' }}</span>
            <strong class="learn__now-title">{{ activeVideo?.title || '请从右侧目录选一讲' }}</strong>
          </div>
          <div class="learn__ctrl">
            <button class="learn__btn" type="button" :disabled="!prevVideo" @click="prevVideo && pickVideo(prevVideo)">
              ← 上一讲
            </button>
            <button class="learn__btn" type="button" :disabled="!nextVideo" @click="nextVideo && pickVideo(nextVideo)">
              下一讲 →
            </button>
            <button
              v-if="activeVideo"
              class="learn__btn learn__btn--done"
              type="button"
              :class="{ 'is-on': completed.includes(activeVideo.id) }"
              @click="toggleDone(activeVideo)"
            >
              {{ completed.includes(activeVideo.id) ? '已标记学完' : '标记学完' }}
            </button>
          </div>
        </div>

        <div v-if="course" class="learn__note">
          <p class="eyebrow">关于这门课</p>
          <p class="learn__desc">{{ course.desc }}</p>
        </div>
      </div>

      <aside class="learn__side">
        <header class="learn__side-head">
          <p class="eyebrow">课程目录</p>
          <span class="mono">{{ videos.length || course?.lessons || 0 }} 讲</span>
        </header>

        <p v-if="!logged" class="learn__side-hint">登录后显示课时。</p>
        <p v-else-if="state === 'loading' && !videos.length" class="learn__side-hint">正在取课时…</p>
        <p v-else-if="!videos.length" class="learn__side-hint">
          {{ expired ? '登录凭证过期，重新登录后再看。' : '这个账号在这门课下没有可播放的课时。' }}
        </p>

        <ol v-else class="learn__list">
          <li v-for="(v, i) in videos" :key="v.id || v.videoSourceId || i">
            <button
              class="learn__item"
              :class="{ 'is-active': activeVideo && activeVideo.id === v.id, 'is-done': completed.includes(v.id) }"
              type="button"
              @click="pickVideo(v)"
            >
              <span class="learn__item-no mono">{{ String(i + 1).padStart(2, '0') }}</span>
              <span class="learn__item-title">{{ v.title || `第 ${i + 1} 讲` }}</span>
              <span class="learn__item-dur mono">{{ durationText(v.duration) }}</span>
            </button>
          </li>
        </ol>
      </aside>
    </section>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { findCourse, findCourseByName } from '@/data/courses'
import { token, user } from '@/data/session'
import { getCourseVideosApi, getPlayAuthApi, reportProgressApi } from '@/api/course'
import { getPurchasedCoursesApi } from '@/api/member'

const route = useRoute()
const course = computed(() => findCourse(route.params.id))
const resolvedSourceId = ref('')
// sourceId 优先用 URL 带过来的平台编号；本地无登记时在 loadVideos 中自动从当前账号已购课程反查
const upstreamId = computed(() =>
  String(route.query.source || course.value?.sourceId || resolvedSourceId.value || '')
)

const logged = computed(() => !!user.value || !!token.value)
const videos = ref([])
const activeVideo = ref(null)
const state = ref('idle') // idle | loading | ready | need-login | expired | error
const errorTitle = ref('')
const errorText = ref('')
const expired = ref(false)
const ready = ref(false)
const completed = ref([])

/* 自建控制条的状态 */
const stageEl = ref(null)
const playing = ref(false)
const current = ref(0)
const duration = ref(0)
const dragging = ref(false)
const isFull = ref(false)

/* 音量：0~1，记在本地，下一讲/下次进来沿用 */
const VOL_KEY = 'mbz:player:volume'

function readVolume() {
  try {
    const raw = localStorage.getItem(VOL_KEY)
    if (raw === null || raw === '') return 1
    const v = Number(raw)
    if (Number.isFinite(v) && v >= 0 && v <= 1) return v
  } catch {
    /* 隐私模式下读不到 */
  }
  return 1
}

const volume = ref(readVolume())
let lastVolume = volume.value > 0 ? volume.value : 0.8

function clampVol(v) {
  return Math.min(1, Math.max(0, Number(v) || 0))
}

/* 真正落到播放器上：0 会被播放器当成静音，正好省一步 */
function applyVolume() {
  try {
    player && player.setVolume(clampVol(volume.value))
  } catch {
    /* 播放器还没建好 */
  }
}

function saveVolume() {
  try {
    localStorage.setItem(VOL_KEY, String(volume.value))
  } catch {
    /* 存不了就算了 */
  }
}

function onVolumeInput(e) {
  const v = clampVol(e.target.value)
  volume.value = v
  if (v > 0) lastVolume = v
  saveVolume()
  applyVolume()
}

function toggleMute() {
  if (volume.value > 0) {
    lastVolume = volume.value
    volume.value = 0
  } else {
    volume.value = lastVolume || 0.8
  }
  saveVolume()
  applyVolume()
}

function timeText(sec) {
  const n = Math.max(0, Math.floor(Number(sec) || 0))
  const m = Math.floor(n / 60)
  const s = n % 60
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
}

function togglePlay() {
  if (!player) return
  if (playing.value) player.pause()
  else player.play()
}

function onSeekInput(e) {
  current.value = Number(e.target.value)
}

function onSeekCommit(e) {
  const t = Number(e.target.value)
  current.value = t
  dragging.value = false
  try {
    player && player.seek(t)
  } catch {
    /* 播放器还没准备好 */
  }
}

async function toggleFull() {
  const el = stageEl.value
  if (!el) return
  try {
    if (document.fullscreenElement) await document.exitFullscreen()
    else await el.requestFullscreen()
  } catch {
    /* 浏览器不允许全屏 */
  }
}

function onFullChange() {
  isFull.value = Boolean(document.fullscreenElement)
}

const activeIndex = computed(() => videos.value.findIndex((v) => v.id === activeVideo.value?.id))
const prevVideo = computed(() => (activeIndex.value > 0 ? videos.value[activeIndex.value - 1] : null))
const nextVideo = computed(() =>
  activeIndex.value >= 0 && activeIndex.value < videos.value.length - 1 ? videos.value[activeIndex.value + 1] : null
)
const doneCount = computed(() => videos.value.filter((v) => completed.value.includes(v.id)).length)

let player = null
let reporter = null

/* ---------- 播放器 ---------- */

const PLAYER_JS = '/vendor/aliplayer/aliplayer-min.js?v=3'
const PLAYER_CSS = '/vendor/aliplayer/aliplayer-min.css?v=3'

function loadSdk() {
  if (typeof window.Aliplayer === 'function') return Promise.resolve()
  if (!document.querySelector('link[data-aliplayer]')) {
    const link = document.createElement('link')
    link.rel = 'stylesheet'
    link.href = PLAYER_CSS
    link.dataset.aliplayer = '1'
    document.head.appendChild(link)
  }
  return new Promise((resolve, reject) => {
    const existing = document.querySelector('script[data-aliplayer]')
    if (existing) {
      existing.addEventListener('load', resolve)
      existing.addEventListener('error', reject)
      return
    }
    const s = document.createElement('script')
    s.src = PLAYER_JS
    s.dataset.aliplayer = '1'
    s.onload = resolve
    s.onerror = reject
    document.head.appendChild(s)
  })
}

function destroyPlayer() {
  stopReporter()
  if (player) {
    try {
      player.dispose()
    } catch {
      /* 已销毁 */
    }
    player = null
  }
  ready.value = false
  playing.value = false
  current.value = 0
  duration.value = 0
}

function startReporter(vid) {
  stopReporter()
  reporter = setInterval(() => {
    if (player && typeof player.getCurrentTime === 'function') reportProgressApi(vid, player.getCurrentTime())
  }, 20000)
}

function stopReporter() {
  if (reporter) {
    clearInterval(reporter)
    reporter = null
  }
}

async function pickVideo(video) {
  if (!video) return
  activeVideo.value = video
  errorTitle.value = ''
  errorText.value = ''

  if (!logged.value) {
    destroyPlayer()
    state.value = 'need-login'
    return
  }
  if (!video.videoSourceId) {
    destroyPlayer()
    errorTitle.value = '这一讲还没绑视频'
    errorText.value = '换一讲试试，或者回课程页看看安排。'
    state.value = 'error'
    return
  }

  state.value = 'loading'
  destroyPlayer()
  await nextTick()

  try {
    const playAuth = await getPlayAuthApi(video.videoSourceId)
    if (!playAuth) throw new Error('播放凭证是空的')
    await loadSdk()
    await nextTick()
    player = new window.Aliplayer(
      {
        id: 'learn-player',
        vid: video.videoSourceId,
        playauth: playAuth,
        encryptType: '1',
        format: 'm3u8',
        mediaType: 'video',
        useH5Prism: true,
        autoplay: true,
        isLive: false,
        replay: false,
        playsinline: true,
        preload: true,
        width: '100%',
        height: '100%',
        cover: course.value?.cover || '',
        controlBarVisibility: 'always'
      },
      (p) => {
        // 等真正能播了再撤掉遮罩，避免一片黑屏
        const reveal = () => {
          ready.value = true
          state.value = 'ready'
          // 播放器每次重建都会回到默认音量，这里补回用户上次调的值
          try {
            p.setVolume(clampVol(volume.value))
          } catch {
            /* 还没到能设音量的阶段 */
          }
        }
        p.on('canplay', reveal)
        p.on('loadedmetadata', reveal)
        p.on('ready', () => {
          reveal()
          duration.value = p.getDuration?.() || 0
        })
        p.on('timeupdate', () => {
          const d = p.getDuration?.() || 0
          if (d && Math.abs(d - duration.value) > 0.5) duration.value = d
          if (!dragging.value) current.value = p.getCurrentTime?.() || 0
        })
        p.on('play', () => {
          ready.value = true
          state.value = 'ready'
          playing.value = true
          startReporter(video.videoSourceId)
        })
        p.on('error', () => {
          stopReporter()
          errorTitle.value = '视频没播起来'
          errorText.value = '播放凭证可能失效，或者网络断了。点重试再拉一次。'
          state.value = 'error'
          destroyPlayer()
        })
        p.on('pause', () => {
          playing.value = false
          stopReporter()
          reportProgressApi(video.videoSourceId, p.getCurrentTime?.() || 0)
        })
        p.on('ended', () => {
          playing.value = false
          stopReporter()
          markDone(video)
          if (nextVideo.value) pickVideo(nextVideo.value)
        })
      }
    )
    // 网络慢也别一直卡在遮罩上：12 秒后交给播放器自己的界面
    window.setTimeout(() => {
      if (state.value === 'loading') {
        ready.value = true
        state.value = 'ready'
      }
    }, 12000)
  } catch (err) {
    destroyPlayer()
    expired.value = err?.expired || /凭证|登录|20081/.test(err?.message || '')
    if (expired.value) {
      state.value = 'expired'
      return
    }
    errorTitle.value = err?.code === 29999 ? '这门课还没买' : '视频没加载出来'
    errorText.value = err?.message || '稍后再试一次，或者换一讲。'
    state.value = 'error'
  }
}

/* ---------- 进度标记 ---------- */

const doneKey = computed(() => `mbz:learn:done:${route.params.id}`)

function readDone() {
  try {
    completed.value = JSON.parse(localStorage.getItem(doneKey.value) || '[]')
  } catch {
    completed.value = []
  }
}

function markDone(video) {
  if (!video?.id || completed.value.includes(video.id)) return
  completed.value = [...completed.value, video.id]
  try {
    localStorage.setItem(doneKey.value, JSON.stringify(completed.value))
  } catch {
    /* 忽略 */
  }
}

function toggleDone(video) {
  if (completed.value.includes(video.id)) {
    completed.value = completed.value.filter((x) => x !== video.id)
  } else {
    completed.value = [...completed.value, video.id]
  }
  try {
    localStorage.setItem(doneKey.value, JSON.stringify(completed.value))
  } catch {
    /* 忽略 */
  }
}

function durationText(sec) {
  const n = Number(sec || 0)
  if (!n) return '—'
  const m = Math.floor(n / 60)
  return m >= 60 ? `${Math.floor(m / 60)}:${String(m % 60).padStart(2, '0')}:00` : `${m}:${String(Math.floor(n % 60)).padStart(2, '0')}`
}

/* ---------- 拉课时 ---------- */

async function resolveSourceIdFromPurchased(targetCourse) {
  try {
    const { list } = await getPurchasedCoursesApi(1, 100)
    const matched = (list || []).find((item) => {
      const local = findCourseByName(item?.title || item?.name)
      return local && local.id === targetCourse.id
    })
    if (!matched) return ''
    return String(matched.courseId ?? matched.course_id ?? matched.id ?? '')
  } catch {
    return ''
  }
}

async function loadVideos() {
  const c = course.value
  if (!c) return
  if (!logged.value) {
    state.value = 'need-login'
    return
  }
  state.value = 'loading'
  let cid = upstreamId.value
  if (!cid) {
    cid = await resolveSourceIdFromPurchased(c)
    if (cid) {
      resolvedSourceId.value = cid
    }
  }
  if (!cid) {
    errorTitle.value = '尚未开通该课程权限'
    errorText.value = '当前账号的已购课程中未找到这门课；开通权限后，无论从「全部课程」还是「我的课程」进入都可以直接播放。'
    state.value = 'error'
    return
  }
  try {
    const { videos: list } = await getCourseVideosApi(cid)
    videos.value = list
    if (!list.length) {
      state.value = 'idle'
      return
    }
    const firstUndone = list.find((v) => !completed.value.includes(v.id)) || list[0]
    await pickVideo(firstUndone)
  } catch (err) {
    expired.value = Boolean(err?.expired)
    if (expired.value) {
      state.value = 'expired'
      return
    }
    errorTitle.value = '课时没取到'
    errorText.value = err?.message || '确认一下登录状态和课程权限'
    state.value = 'error'
  }
}

onMounted(() => {
  readDone()
  document.addEventListener('fullscreenchange', onFullChange)
  loadVideos()
})

watch(
  () => [route.params.id, route.query.source],
  () => {
    destroyPlayer()
    resolvedSourceId.value = ''
    videos.value = []
    activeVideo.value = null
    readDone()
    loadVideos()
  }
)

watch(logged, (v) => {
  if (v) loadVideos()
})

onBeforeUnmount(() => {
  document.removeEventListener('fullscreenchange', onFullChange)
  destroyPlayer()
})
</script>

<style scoped>
.learn {
  background: var(--bg);
  min-height: 100vh;
}

.learn__head {
  padding-bottom: 22px;
  border-bottom: 1px solid var(--line);
}

.learn__crumb {
  display: flex;
  gap: 8px;
  font-size: 11.5px;
  color: var(--faint);
}

.learn__crumb a {
  color: var(--soft);
  text-decoration: none;
}

.learn__crumb a:hover {
  color: var(--accent);
  text-decoration: underline;
  text-underline-offset: 3px;
}

.learn__top {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 24px;
  margin-top: 16px;
}

.learn__title {
  font-size: clamp(28px, 3.2vw, 42px);
  color: var(--ink-deep);
}

.learn__meta {
  margin-top: 8px;
  font-size: 11.5px;
  color: var(--faint);
}

.learn__prog {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 4px;
  padding-bottom: 6px;
}

.learn__prog-num {
  font-family: var(--serif);
  font-size: 30px;
  line-height: 1;
  color: var(--ink);
}

.learn__prog-label {
  font-size: 11.5px;
  color: var(--faint);
}

/* ---------- 主体 ---------- */

.learn__body {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(240px, 300px);
  gap: clamp(20px, 2.6vw, 36px);
  padding-top: clamp(22px, 3vw, 36px);
  padding-bottom: clamp(48px, 6vw, 88px);
}

.learn__stage {
  position: relative;
  aspect-ratio: 16 / 9;
  border-radius: 16px;
  overflow: hidden;
  background: #101614;
  border: 1px solid var(--line);
}

.learn__player {
  position: absolute;
  inset: 0;
  z-index: 1;
}

.learn__player.is-idle {
  opacity: 0;
}

/* 播放器自带的 UI 全部收掉：只留画面，控制交给我们自己的控制条 */
.learn__player :deep(.prism-big-play-btn),
.learn__player :deep(.prism-controlbar),
.learn__player :deep(.prism-progress),
.learn__player :deep(.prism-thumbnail),
.learn__player :deep(.prism-tooltip),
.learn__player :deep(.prism-ErrorMessage),
.learn__player :deep(.prism-info-display) {
  display: none !important;
}

/* ---------- 自建控制条 ---------- */

.learn__pc {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 3;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px 16px 12px;
  background: linear-gradient(to top, rgba(12, 18, 16, 0.72), rgba(12, 18, 16, 0.28) 60%, transparent);
  color: #f2f5f3;
}

.learn__pc-btn {
  flex: none;
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  padding: 0;
  border: 0;
  border-radius: 50%;
  background: transparent;
  color: inherit;
  cursor: pointer;
  transition: background 0.18s var(--glide), color 0.18s var(--glide);
}

.learn__pc-btn svg {
  width: 16px;
  height: 16px;
}

.learn__pc-btn:hover {
  background: rgba(255, 255, 255, 0.16);
  color: #fff;
}

.learn__pc-time {
  flex: none;
  font-size: 11.5px;
  letter-spacing: 0.02em;
  color: rgba(242, 245, 243, 0.86);
  font-variant-numeric: tabular-nums;
}

.learn__pc-range {
  flex: 1;
  min-width: 0;
  height: 22px;
  margin: 0;
  appearance: none;
  background: transparent;
  cursor: pointer;
}

/* 进度轨道用渐变当「已播/未播」，--p 由组件按时间算 */
.learn__pc-range::-webkit-slider-runnable-track {
  height: 4px;
  border-radius: 2px;
  background: linear-gradient(
    to right,
    rgba(255, 255, 255, 0.92) 0,
    rgba(255, 255, 255, 0.92) var(--p, 0%),
    rgba(255, 255, 255, 0.26) var(--p, 0%),
    rgba(255, 255, 255, 0.26) 100%
  );
}

.learn__pc-range::-moz-range-track {
  height: 4px;
  border-radius: 2px;
  background: rgba(255, 255, 255, 0.26);
}

.learn__pc-range::-moz-range-progress {
  height: 4px;
  border-radius: 2px;
  background: rgba(255, 255, 255, 0.92);
}

.learn__pc-range::-webkit-slider-thumb {
  appearance: none;
  width: 11px;
  height: 11px;
  margin-top: -3.5px;
  border-radius: 50%;
  background: #fff;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.35);
}

.learn__pc-range::-moz-range-thumb {
  width: 11px;
  height: 11px;
  border: 0;
  border-radius: 50%;
  background: #fff;
}

/* 音量：按钮常驻，滑杆平时收起来，hover / 键盘聚焦时向左展开 */
.learn__pc-vol {
  flex: none;
  display: flex;
  align-items: center;
}

.learn__pc-vol-range {
  flex: none;
  width: 0;
  margin: 0;
  opacity: 0;
  pointer-events: none;
  transition: width 0.24s var(--glide), opacity 0.18s ease;
}

.learn__pc-vol:hover .learn__pc-vol-range,
.learn__pc-vol:focus-within .learn__pc-vol-range {
  width: 58px;
  opacity: 1;
  pointer-events: auto;
}

/* 触摸设备没有 hover，滑杆不展开，点按钮直接静音/恢复音量 */
@media (hover: none) {
  .learn__pc-vol:hover .learn__pc-vol-range {
    width: 0;
    opacity: 0;
    pointer-events: none;
  }
}

.learn__stage:fullscreen {
  border-radius: 0;
  border: 0;
  background: #000;
}

.learn__veil {
  position: absolute;
  inset: 0;
  z-index: 2;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 28px;
  text-align: center;
  background: radial-gradient(120% 120% at 50% 0%, #1d2a24 0%, #101614 70%);
  color: #f2f5f3;
}

.learn__veil-title {
  font-family: var(--serif);
  font-size: clamp(22px, 2.4vw, 30px);
}

.learn__veil-text {
  max-width: 30em;
  font-size: 13px;
  line-height: 1.7;
  color: rgba(242, 245, 243, 0.72);
}

.learn__veil-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  justify-content: center;
  margin-top: 8px;
}

/* 遮罩是深色底，全局按钮的墨绿字/墨绿底在这里会糊掉，换成浅色一套 */
.learn__veil .btn--line {
  color: #f2f5f3;
  border-color: rgba(242, 245, 243, 0.42);
}

.learn__veil .btn--line:hover {
  border-color: rgba(242, 245, 243, 0.8);
  background: rgba(242, 245, 243, 0.12);
}

.learn__veil .btn--primary {
  background: #f2f5f3;
  color: #17221c;
  box-shadow: 0 10px 26px rgba(0, 0, 0, 0.35);
}

.learn__veil .btn--primary:hover {
  background: #ffffff;
  transform: translateY(-1px);
}

.learn__spinner {
  width: 26px;
  height: 26px;
  border-radius: 50%;
  border: 2px solid rgba(242, 245, 243, 0.25);
  border-top-color: rgba(242, 245, 243, 0.9);
  animation: spin 0.9s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

/* ---------- 控制条 ---------- */

.learn__bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
  flex-wrap: wrap;
  padding: 16px 2px 0;
}

.learn__now {
  display: flex;
  align-items: baseline;
  gap: 10px;
  min-width: 0;
}

.learn__now-idx {
  font-size: 11px;
  color: var(--faint);
}

.learn__now-title {
  font-size: 14px;
  font-weight: 400;
  color: var(--ink);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.learn__ctrl {
  display: flex;
  gap: 8px;
}

.learn__btn {
  padding: 8px 14px;
  border-radius: var(--pill);
  border: 1px solid var(--line);
  background: transparent;
  font: inherit;
  font-size: 12.5px;
  color: var(--soft);
  cursor: pointer;
  transition: border-color 0.2s var(--glide), color 0.2s var(--glide);
}

.learn__btn:hover:not(:disabled) {
  border-color: var(--accent);
  color: var(--ink);
}

.learn__btn:disabled {
  opacity: 0.42;
  cursor: default;
}

.learn__btn--done.is-on {
  border-color: var(--accent);
  background: var(--chip);
  color: var(--accent);
}

.learn__note {
  margin-top: 26px;
  padding-top: 22px;
  border-top: 1px solid var(--line);
}

.learn__desc {
  font-size: 13.5px;
  line-height: 1.85;
  color: var(--soft);
  max-width: 46em;
}

/* ---------- 目录 ---------- */

.learn__side {
  align-self: start;
  padding: 18px 16px;
  border-radius: 16px;
  border: 1px solid var(--line);
  background: #fff;
}

.learn__side-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--hairline);
}

.learn__side-head .mono {
  font-size: 11px;
  color: var(--faint);
}

.learn__side-hint {
  padding: 18px 4px;
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--faint);
}

.learn__list {
  max-height: 62vh;
  overflow-y: auto;
  margin: 6px -6px 0;
  padding: 0;
  list-style: none;
}

.learn__item {
  display: grid;
  grid-template-columns: 26px minmax(0, 1fr) auto;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 10px 8px;
  border: 0;
  border-radius: 10px;
  background: transparent;
  font: inherit;
  text-align: left;
  cursor: pointer;
  transition: background 0.18s var(--glide);
}

.learn__item:hover {
  background: var(--chip-hover);
}

.learn__item.is-active {
  background: var(--chip);
}

.learn__item-no {
  font-size: 10.5px;
  color: var(--faint);
}

.learn__item.is-done .learn__item-no {
  color: var(--accent);
}

.learn__item-title {
  font-size: 12.8px;
  line-height: 1.5;
  color: var(--soft);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.learn__item.is-active .learn__item-title {
  color: var(--ink);
}

.learn__item-dur {
  font-size: 10.5px;
  color: var(--faint);
}

@media (max-width: 900px) {
  .learn__body {
    grid-template-columns: 1fr;
  }
  .learn__list {
    max-height: 46vh;
  }
  .learn__top {
    align-items: flex-start;
  }
}

@media (max-width: 560px) {
  .learn__bar {
    flex-direction: column;
    align-items: flex-start;
  }
  .learn__now-title {
    white-space: normal;
  }
}
</style>

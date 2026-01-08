<template>
  <div class="sales" aria-live="polite">
    <!-- 展开的对话浮窗 -->
    <Transition name="pop">
      <section v-if="isOpen" class="panel" role="dialog" aria-label="顾问客服-达老师">
        <header class="panel__head">
          <img class="panel__avatar" src="/art/assistant/avatar.png" alt="" />
          <div class="panel__meta">
            <div class="panel__title-row">
              <h3>顾问客服-达老师</h3>
            </div>
            <span class="panel__status"><i class="dot"></i>在线 · 课程方向与报名咨询</span>
          </div>
          <div class="panel__actions">
            <button class="icon-btn" type="button" title="开启新对话" aria-label="开启新对话" @click="resetChat">
              <svg viewBox="0 0 16 16" aria-hidden="true">
                <path d="M13.2 6.6a5.4 5.4 0 1 0 .5 4.2" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" />
                <path d="M13.6 3.1v3.6H10" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" />
              </svg>
            </button>
            <button class="icon-btn" type="button" title="收起对话" aria-label="收起对话" @click="closePanel">
              <svg viewBox="0 0 16 16" aria-hidden="true">
                <path d="M4 4l8 8M12 4l-8 8" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" />
              </svg>
            </button>
          </div>
        </header>

        <div ref="bodyEl" class="panel__body">
          <div
            v-for="msg in messages"
            :key="msg.id"
            class="msg"
            :class="msg.role === 'user' ? 'is-user' : 'is-agent'"
          >
            <img v-if="msg.role === 'assistant'" class="msg__avatar" src="/art/assistant/avatar.png" alt="" />

            <div class="msg__stack">
              <div class="msg__bubble" :class="{ 'is-error': msg.isError }">
                <!-- 课程目录：三级表格 -->
                <template v-if="msg.catalogView">
                  <p class="msg__text">{{ tableLeadText(msg) }}</p>

                  <div v-if="msg.catalogView.level === 'directions'" class="table-wrap">
                    <table class="table">
                      <thead>
                        <tr>
                          <th>课程方向</th>
                          <th>涵盖专题</th>
                          <th class="col-act">进入</th>
                        </tr>
                      </thead>
                      <tbody>
                        <tr
                          v-for="row in msg.catalogView.rows"
                          :key="row.id || row.name"
                          class="row is-clickable"
                          :class="{ 'is-busy': sending }"
                          @click="!sending && send(row.name)"
                        >
                          <td class="cell-strong">{{ row.name }}</td>
                          <td class="cell-muted">{{ row.subSummary }}</td>
                          <td class="col-act">
                            <span class="enter">
                              查看
                              <svg viewBox="0 0 16 16" aria-hidden="true">
                                <path d="M6.4 3.8 10.6 8l-4.2 4.2" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" />
                              </svg>
                            </span>
                          </td>
                        </tr>
                      </tbody>
                    </table>
                    <p class="hint">不确定适合哪个方向？也可以直接留下联系方式（电话 / 微信），让老师一对一带你选。</p>
                  </div>

                  <div v-else-if="msg.catalogView.level === 'subprojects'" class="table-wrap">
                    <table class="table">
                      <thead>
                        <tr>
                          <th>课程专题</th>
                          <th class="col-act">查看</th>
                        </tr>
                      </thead>
                      <tbody>
                        <tr
                          v-for="row in msg.catalogView.rows"
                          :key="row.id || row.name"
                          class="row is-clickable"
                          :class="{ 'is-busy': sending }"
                          @click="!sending && send(row.name)"
                        >
                          <td class="cell-strong">{{ row.name }}</td>
                          <td class="col-act">
                            <span v-if="row.courseCount === 0" class="enter is-empty">
                              暂未上架
                              <svg viewBox="0 0 16 16" aria-hidden="true">
                                <path d="M6.4 3.8 10.6 8l-4.2 4.2" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" />
                              </svg>
                            </span>
                            <span v-else class="enter">
                              课程
                              <svg viewBox="0 0 16 16" aria-hidden="true">
                                <path d="M6.4 3.8 10.6 8l-4.2 4.2" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" />
                              </svg>
                            </span>
                          </td>
                        </tr>
                      </tbody>
                    </table>
                    <div class="nav-row">
                      <button class="nav-btn" type="button" :disabled="sending" @click="send('有什么课程推荐？')">
                        <svg viewBox="0 0 16 16" aria-hidden="true">
                          <path d="M9.6 3.8 5.4 8l4.2 4.2" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" />
                        </svg>
                        返回四大方向
                      </button>
                    </div>
                  </div>

                  <div v-else-if="msg.catalogView.level === 'courses'" class="table-wrap">
                    <table v-if="msg.catalogView.rows?.length" class="table table--courses">
                      <thead>
                        <tr>
                          <th class="col-cover">封面</th>
                          <th>课程名称、时长与简介</th>
                        </tr>
                      </thead>
                      <tbody>
                        <tr v-for="row in msg.catalogView.rows" :key="row.courseId || row.name" class="row">
                          <td class="col-cover">
                            <span class="thumb">
                              <img
                                v-if="!brokenCovers[row.courseId || row.name]"
                                :src="thumbFor(row)"
                                :alt="row.name"
                                loading="lazy"
                                @error="brokenCovers[row.courseId || row.name] = true"
                              />
                              <span v-else class="thumb__fallback">{{ (row.name || '课')[0] }}</span>
                            </span>
                          </td>
                          <td class="cell-course">
                            <div class="cell-course__top">
                              <span class="cell-course__name">{{ row.name }}</span>
                              <span v-if="row.durationText" class="chip-time">
                                <svg viewBox="0 0 16 16" aria-hidden="true">
                                  <circle cx="8" cy="8" r="5.4" fill="none" stroke="currentColor" stroke-width="1.3" />
                                  <path d="M8 5.2V8l2 1.3" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" />
                                </svg>
                                {{ row.durationText }}
                              </span>
                            </div>
                            <p class="cell-course__sum">{{ row.summary }}</p>
                          </td>
                        </tr>
                      </tbody>
                    </table>

                    <p v-else class="empty-note">
                      这个专题暂时还没上架课程。留个姓名和联系方式，顾问老师会告诉你后续开课计划。
                    </p>

                    <p class="hint">课程视频要开通对应权限才能看；想了解报名或开通方式，直接在这里问，或留下联系方式。</p>

                    <div class="nav-row">
                      <button
                        v-if="msg.catalogView.direction"
                        class="nav-btn"
                        type="button"
                        :disabled="sending"
                        @click="send(msg.catalogView.direction)"
                      >
                        <svg viewBox="0 0 16 16" aria-hidden="true">
                          <path d="M9.6 3.8 5.4 8l4.2 4.2" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" />
                        </svg>
                        返回「{{ msg.catalogView.direction }}」
                      </button>
                      <button class="nav-btn" type="button" :disabled="sending" @click="send('有什么课程推荐？')">
                        <svg viewBox="0 0 16 16" aria-hidden="true">
                          <path d="M9.6 3.8 5.4 8l4.2 4.2" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" />
                        </svg>
                        返回四大方向
                      </button>
                    </div>
                  </div>
                </template>

                <!-- 普通文本：只放行 **加粗**，其余转义 -->
                <p v-else class="msg__text" v-html="richText(msg.content)"></p>

                <!-- 留资表单 -->
                <form v-if="msg.showContactForm && msg.contactForm" class="lead-form" @submit.prevent="submitLead(msg)">
                  <div class="lead-form__head">
                    <span>预约课程顾问</span>
                    <span v-if="msg.contactForm.submitted" class="lead-form__done">已发送</span>
                  </div>
                  <label class="lead-field">
                    <span>姓名</span>
                    <input
                      v-model.trim="msg.contactForm.name"
                      type="text"
                      placeholder="怎么称呼您"
                      :disabled="sending || msg.contactForm.submitted"
                      maxlength="30"
                    />
                  </label>
                  <label class="lead-field">
                    <span>联系方式</span>
                    <input
                      v-model.trim="msg.contactForm.contact"
                      type="text"
                      placeholder="手机号或微信号"
                      :disabled="sending || msg.contactForm.submitted"
                      maxlength="50"
                    />
                  </label>
                  <p v-if="msg.contactForm.error" class="lead-form__err">{{ msg.contactForm.error }}</p>
                  <button class="lead-submit" type="submit" :disabled="sending || msg.contactForm.submitted">
                    {{ msg.contactForm.submitted ? '已发给顾问老师' : '发送' }}
                  </button>
                </form>

                <div v-if="msg.leadSaved" class="lead-tag">
                  <svg viewBox="0 0 16 16" aria-hidden="true">
                    <path d="M3.6 8.4 6.4 11.2 12.4 4.9" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" />
                  </svg>
                  已登记咨询意向，顾问老师会尽快联系您
                </div>
              </div>
            </div>
          </div>

          <!-- 开场引导 -->
          <div v-if="messages.length === 1 && !sending" class="quick">
            <span class="quick__label">常见咨询</span>
            <button class="quick__chip" type="button" @click="send('有什么课程推荐？')">有什么课程推荐？</button>
          </div>

          <!-- 正在回复 -->
          <div v-if="sending" class="msg is-agent">
            <img class="msg__avatar" src="/art/assistant/avatar.png" alt="" />
            <div class="msg__stack">
              <div class="msg__bubble is-typing">
                <span class="tdot"></span><span class="tdot"></span><span class="tdot"></span>
                <span class="msg__typing-text">正在为您整理课程资讯…</span>
              </div>
            </div>
          </div>
        </div>

        <form class="panel__foot" @submit.prevent="send()">
          <textarea
            ref="inputEl"
            v-model="draft"
            rows="1"
            class="panel__input"
            placeholder="想了解哪方面的课程？直接问我"
            :disabled="sending"
            @keydown.enter.exact.prevent="send()"
          ></textarea>
          <button class="send-btn" type="submit" :disabled="sending || !draft.trim()" aria-label="发送">
            <svg viewBox="0 0 16 16" aria-hidden="true">
              <path d="M2.4 8 13.6 2.9 10.7 13.3 7.9 8.9 2.4 8Z" fill="currentColor" />
            </svg>
          </button>
        </form>
      </section>
    </Transition>

    <!-- 右下角悬浮球：fixed，滚到哪都在右下角 -->
    <button
      v-if="!isOpen"
      class="ball"
      :class="{ 'is-inviting': inviting }"
      type="button"
      aria-label="打开顾问客服-达老师"
      @click="openPanel"
    >
      <span class="ball__halo" aria-hidden="true"></span>
      <img src="/art/assistant/avatar.png" alt="" />
      <span class="ball__dot" :class="{ 'is-idle': !hasNews }"></span>
      <span class="ball__tip">选课咨询</span>
    </button>
  </div>
</template>

<script setup>
import { ref, reactive, nextTick, onMounted, onBeforeUnmount } from 'vue'
import { askSalesAgentApi } from '@/api/sales'
import { courses } from '@/data/courses'
import { token, studentId } from '@/data/session'

const GREETING = '您好，我是顾问客服-达老师，想学哪个方向、想解决什么问题，都可以直接问我。'

let conversationId = null
let seq = 1

const isOpen = ref(false)
const hasNews = ref(true)
/* 进场时做一次「呼吸」引用户点开：本次会话只做一次，刷新页面才会重来 */
const inviting = ref(false)
const INTRO_FLAG = '__mbzAdvisorIntroShown'
let inviteTimer = null
const draft = ref('')
const sending = ref(false)
const messages = ref([greeting()])
const bodyEl = ref(null)
const inputEl = ref(null)
const brokenCovers = reactive({})

function greeting() {
  return {
    id: `m${seq++}`,
    role: 'assistant',
    content: GREETING,
    catalogView: null,
    showContactForm: false,
    contactForm: null,
    leadSaved: false,
    isError: false
  }
}

function newConversation() {
  const stamp = Date.now().toString(36)
  return `sales_${stamp}_${Math.random().toString(36).slice(2, 8)}`
}

/* ---------- 渲染辅助 ---------- */

function escapeHtml(text) {
  return String(text || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

function richText(text) {
  return escapeHtml(text)
    .replace(/^[ \t]*#{1,6}[ \t]+(.+)$/gm, '<strong>$1</strong>')
    .replace(/#/g, '')
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
}

function tableLeadText(msg) {
  const view = msg.catalogView
  if (view.isGuardrail && msg.content) return msg.content
  if (view.level === 'directions') return '课程按四大方向划分，点任意方向可以看它下面的专题：'
  if (view.level === 'subprojects') return `「${view.direction}」下面这些专题，点一个看课程清单：`
  if (view.level === 'courses') return `${view.title || '课程清单'}（只展示课程资讯）：`
  return msg.content
}

/* 优先用站内已有的封面（OSS 直链常 403），没有就退回接口给的 */
function thumbFor(row) {
  const name = String(row?.name || '')
  if (name.length >= 6) {
    const hit =
      courses.find((c) => c.name === name) ||
      courses.find((c) => name.includes(c.name) || c.name.includes(name))
    if (hit) return hit.cover
  }
  return row?.cover || ''
}

/* ---------- 交互 ---------- */

async function toBottom() {
  await nextTick()
  if (bodyEl.value) bodyEl.value.scrollTop = bodyEl.value.scrollHeight
}

function openPanel() {
  if (!conversationId) conversationId = newConversation()
  isOpen.value = true
  hasNews.value = false
  /* 一旦点开过，这次会话的引注意动作就彻底结束 */
  stopInviting()
  toBottom()
  nextTick(() => inputEl.value?.focus())
}

function stopInviting() {
  inviting.value = false
  if (inviteTimer) {
    window.clearTimeout(inviteTimer)
    inviteTimer = null
  }
}

function closePanel() {
  isOpen.value = false
}

function resetChat() {
  conversationId = newConversation()
  draft.value = ''
  messages.value = [greeting()]
  toBottom()
}

async function submitLead(msg) {
  const form = msg?.contactForm
  if (!form || form.submitted || sending.value) return
  if (!form.name) {
    form.error = '请填写您的姓名'
    return
  }
  if (!form.contact) {
    form.error = '请填写手机号或微信号'
    return
  }
  form.error = ''
  form.submitted = true
  await send(`1. 您的姓名：${form.name}\n2. 联系方式：${form.contact}`)
}

async function send(preset) {
  const text = String(preset ?? draft.value).trim()
  if (!text || sending.value) return

  if (!conversationId) conversationId = newConversation()
  isOpen.value = true
  hasNews.value = false

  draft.value = ''
  messages.value.push({ id: `m${seq++}`, role: 'user', content: text, catalogView: null })
  await toBottom()

  sending.value = true
  try {
    const res = await askSalesAgentApi({
      message: text,
      conversationId,
      userId: token.value ? studentId() : null,
      source: 'web_home_widget'
    })

    if (res?.conversationId) conversationId = res.conversationId

    const catalogView = res?.data?.catalogView || null
    const showContactForm = Boolean(res?.data?.showContactForm || catalogView?.level === 'courses')

    messages.value.push({
      id: `m${seq++}`,
      role: 'assistant',
      content: res?.reply || '收到了，还想了解点什么？',
      catalogView,
      showContactForm,
      contactForm: showContactForm ? { name: '', contact: '', submitted: false, error: '' } : null,
      leadSaved: Boolean(res?.data?.leadSaved),
      isError: false
    })
  } catch (err) {
    messages.value.push({
      id: `m${seq++}`,
      role: 'assistant',
      content: err?.message || '智能助手暂时连不上，稍后再发一次试试。',
      catalogView: null,
      showContactForm: false,
      leadSaved: false,
      isError: true
    })
  } finally {
    sending.value = false
    await toBottom()
  }
}

function onKey(e) {
  if (e.key === 'Escape' && isOpen.value) closePanel()
}

onMounted(() => {
  document.addEventListener('keydown', onKey)
  /* 只在「进页面 / 刷新」时引一次注意：点开过、或离开首页再回来都不再动 */
  if (!window[INTRO_FLAG]) {
    window[INTRO_FLAG] = true
    inviting.value = true
    inviteTimer = window.setTimeout(stopInviting, 7400)
  }
})

onBeforeUnmount(() => {
  document.removeEventListener('keydown', onKey)
  if (inviteTimer) window.clearTimeout(inviteTimer)
})
</script>

<style scoped>
/* ---------- 左下角的挂载点：固定定位，与页面滚动无关 ---------- */
.sales {
  position: fixed;
  right: 24px;
  bottom: 24px;
  z-index: 60;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
}

/* ---------- 悬浮球 ----------
   放大到 84px，并做「双环」：内圈墨绿细线 + 外圈白色光环。
   米色页面背景靠墨绿线分开，深色封面/图片上靠白环分开，
   所以不管底下是什么颜色，球都有自己的边界。 */
.ball {
  position: relative;
  width: 96px;
  height: 96px;
  padding: 0;
  border: 0;
  border-radius: 50%;
  background: transparent;
  cursor: pointer;
  isolation: isolate;
  transition: transform 0.34s var(--snap);
}

/* 白色底盘 + 双环 + 分层投影 */
.ball::before {
  content: '';
  position: absolute;
  inset: 0;
  z-index: 0;
  border-radius: 50%;
  background: #fff;
  box-shadow:
    0 0 0 2.5px rgba(24, 36, 30, 0.96),
    0 0 0 5px rgba(255, 255, 255, 0.95),
    0 26px 46px -12px rgba(27, 40, 34, 0.56),
    0 12px 22px -6px rgba(27, 40, 34, 0.32),
    0 3px 8px rgba(27, 40, 34, 0.2);
  transition: box-shadow 0.3s ease;
}

.ball img {
  position: absolute;
  inset: 4.5px;
  z-index: 2;
  width: calc(100% - 9px);
  height: calc(100% - 9px);
  border-radius: 50%;
  object-fit: cover;
  display: block;
  box-shadow: inset 0 0 0 1px rgba(27, 40, 34, 0.1);
}

/* 往外扩散的一圈柔光：无论压在什么背景上都能「浮」出来，
   不做强闪烁，只是缓慢呼吸，存在感够但不吵 */
.ball__halo {
  position: absolute;
  inset: -16px;
  z-index: -1;
  border-radius: 50%;
  background: radial-gradient(
    closest-side,
    rgba(255, 255, 255, 0.62) 0%,
    rgba(255, 255, 255, 0.34) 54%,
    rgba(255, 255, 255, 0) 76%
  );
  opacity: 0.92;
  pointer-events: none;
}

@keyframes halo {
  0%,
  100% {
    transform: scale(1);
    opacity: 0.8;
  }
  50% {
    transform: scale(1.12);
    opacity: 1;
  }
}

/* ---------- 进场引导：轻轻呼吸 + 一圈向外走的涟漪，做三轮就停 ---------- */
.ball.is-inviting {
  animation: invite 2.4s ease-in-out 3;
}

.ball.is-inviting .ball__halo {
  animation: halo 2.4s ease-in-out 3;
}

.ball::after {
  content: '';
  position: absolute;
  inset: -2px;
  z-index: 1;
  border-radius: 50%;
  pointer-events: none;
  opacity: 0;
}

.ball.is-inviting::after {
  border: 2.5px solid rgba(53, 76, 58, 0.62);
  animation: pulse 2.4s ease-out 3;
}

@keyframes invite {
  0%,
  100% {
    transform: scale(1);
  }
  38% {
    transform: scale(1.08);
  }
  72% {
    transform: scale(0.99);
  }
}

@keyframes pulse {
  0% {
    transform: scale(1);
    opacity: 0.75;
  }
  62%,
  100% {
    transform: scale(1.32);
    opacity: 0;
  }
}

/* 鼠标已经移上来，就交给 hover 的抬升，不再抢动作 */
.ball.is-inviting:hover,
.ball.is-inviting:hover .ball__halo {
  animation: none;
}

.ball.is-inviting:hover::after {
  animation: none;
  opacity: 0;
}

.ball:hover {
  transform: translateY(-3px) scale(1.03);
}

.ball:hover::before {
  box-shadow:
    0 0 0 3px rgba(24, 36, 30, 1),
    0 0 0 5.5px rgba(255, 255, 255, 1),
    0 32px 56px -12px rgba(27, 40, 34, 0.62),
    0 14px 26px -6px rgba(27, 40, 34, 0.36),
    0 3px 8px rgba(27, 40, 34, 0.22);
}

.ball:active {
  transform: translateY(-1px) scale(0.99);
}

/* 在线状态点，贴在球右下角内侧 */
.ball__dot {
  position: absolute;
  right: 2px;
  bottom: 5px;
  z-index: 3;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: #46b16a;
  border: 3px solid #fff;
  box-shadow:
    0 0 0 1.5px rgba(27, 40, 34, 0.9),
    0 0 0 5px rgba(70, 177, 106, 0.2);
}

/* 有未读时呼吸，点开过就不闪 */
.ball__dot.is-idle::after {
  content: none;
}

.ball__dot:not(.is-idle)::after {
  content: '';
  position: absolute;
  inset: -3px;
  border-radius: 50%;
  border: 1.5px solid rgba(70, 177, 106, 0.6);
  animation: breathe 2.1s ease-out infinite;
}

@keyframes breathe {
  0% {
    transform: scale(0.9);
    opacity: 0.9;
  }
  70% {
    transform: scale(1.5);
    opacity: 0;
  }
  100% {
    opacity: 0;
  }
}

/* hover 才出现的说明小条，贴在球左侧 */
.ball__tip {
  position: absolute;
  right: calc(100% + 18px);
  top: 50%;
  transform: translateY(-50%) translateX(6px);
  padding: 7px 13px;
  border-radius: var(--pill);
  background: rgba(27, 40, 34, 0.94);
  color: #f7f6ef;
  font-size: 12.5px;
  letter-spacing: 0.04em;
  white-space: nowrap;
  opacity: 0;
  pointer-events: none;
  box-shadow: 0 8px 20px -8px rgba(27, 40, 34, 0.5);
  transition: opacity 0.24s ease, transform 0.28s var(--glide);
}

.ball:hover .ball__tip {
  opacity: 1;
  transform: translateY(-50%) translateX(0);
}

/* ---------- 对话面板 ---------- */
.panel {
  width: 408px;
  max-width: calc(100vw - 32px);
  height: min(620px, calc(100dvh - 112px));
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border-radius: 20px;
  border: 1px solid var(--line);
  background: var(--panel);
  box-shadow:
    0 0 0 1px rgba(27, 40, 34, 0.03),
    0 28px 64px -22px rgba(27, 40, 34, 0.42),
    0 6px 16px rgba(27, 40, 34, 0.07);
}

.panel__head {
  flex: none;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 13px 14px 13px 16px;
  border-bottom: 1px solid var(--hairline);
  background: linear-gradient(180deg, #fbfaf4, #f7f6ef);
}

.panel__avatar {
  flex: none;
  width: 54px;
  height: 54px;
  border-radius: 50%;
  object-fit: cover;
  box-shadow: 0 0 0 1px rgba(27, 40, 34, 0.08);
}

.panel__meta {
  flex: 1;
  min-width: 0;
}

.panel__title-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.panel__title-row h3 {
  margin: 0;
  font-family: var(--serif);
  font-size: 17.5px;
  font-weight: 400;
  letter-spacing: 0.01em;
  color: var(--ink);
}


.panel__status {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11.5px;
  color: var(--soft);
}

.panel__status .dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #46b16a;
}

.panel__actions {
  flex: none;
  display: flex;
  gap: 2px;
}

.icon-btn {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  padding: 0;
  border: 0;
  border-radius: 50%;
  background: transparent;
  color: var(--soft);
  cursor: pointer;
  transition: background 0.18s var(--glide), color 0.18s var(--glide);
}

.icon-btn svg {
  width: 15px;
  height: 15px;
}

.icon-btn:hover {
  background: var(--chip-hover);
  color: var(--ink);
}

/* ---------- 消息区 ---------- */
.panel__body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  padding: 16px 14px 6px;
  background:
    radial-gradient(120% 70% at 100% 0%, rgba(232, 237, 223, 0.5), rgba(232, 237, 223, 0) 60%),
    var(--bg);
  scrollbar-width: thin;
}

.msg {
  display: flex;
  gap: 8px;
  margin-bottom: 14px;
}

.msg.is-user {
  justify-content: flex-end;
}

.msg__avatar {
  flex: none;
  width: 40px;
  height: 40px;
  border-radius: 50%;
  object-fit: cover;
  margin-top: 2px;
  box-shadow: 0 0 0 1px rgba(27, 40, 34, 0.07);
}

.msg__stack {
  min-width: 0;
  max-width: 88%;
}

.msg.is-user .msg__stack {
  max-width: 80%;
}

.msg__bubble {
  padding: 10px 12px;
  border-radius: 14px 14px 14px 4px;
  background: #fff;
  border: 1px solid var(--hairline);
  color: var(--ink);
  font-size: 13.5px;
  line-height: 1.65;
  box-shadow: 0 1px 2px rgba(27, 40, 34, 0.03);
}

.msg.is-user .msg__bubble {
  border-radius: 14px 14px 4px 14px;
  background: var(--accent);
  border-color: var(--accent);
  color: #f6f5ee;
}

.msg__bubble.is-error {
  background: #fdf3f1;
  border-color: #f0d6cf;
  color: #8a3c2c;
}

.msg__bubble :deep(strong) {
  font-weight: 600;
  color: var(--ink-deep);
}

.msg__text {
  margin: 0;
  white-space: pre-wrap;
  word-break: break-word;
}

.msg__text + .table-wrap,
.msg__text + .lead-form {
  margin-top: 8px;
}

/* ---------- 表格 ---------- */
.table-wrap {
  margin-top: 2px;
}

.table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12px;
  border: 1px solid var(--hairline);
  border-radius: 8px;
  overflow: hidden;
}

.table thead th {
  padding: 6px 8px;
  text-align: left;
  font-weight: 500;
  font-size: 11px;
  letter-spacing: 0.04em;
  color: var(--muted);
  background: #f6f6ef;
  border-bottom: 1px solid var(--hairline);
  white-space: nowrap;
}

.table td {
  padding: 8px;
  border-bottom: 1px solid var(--hairline-soft);
  vertical-align: top;
}

.table tbody tr:last-child td {
  border-bottom: 0;
}

.row.is-clickable {
  cursor: pointer;
  transition: background 0.16s ease;
}

.row.is-clickable:hover {
  background: #f3f6ec;
}

.row.is-busy {
  opacity: 0.6;
  cursor: default;
}

.cell-strong {
  font-weight: 600;
  color: var(--ink);
  white-space: nowrap;
}

.cell-muted {
  color: var(--soft);
  font-size: 11.5px;
}

.col-act {
  width: 62px;
  text-align: right;
  white-space: nowrap;
}

.enter {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  font-size: 11px;
  color: var(--accent);
}

.enter svg {
  width: 12px;
  height: 12px;
}

.enter.is-empty {
  color: var(--faint);
}

/* 课程清单：封面 + 名称/时长/简介 */
.col-cover {
  width: 52px;
}

.table--courses .col-cover {
  padding-right: 0;
}

.thumb {
  display: block;
  width: 44px;
  height: 30px;
  border-radius: 4px;
  overflow: hidden;
  background: var(--chip);
}

.thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

.thumb__fallback {
  display: grid;
  place-items: center;
  width: 100%;
  height: 100%;
  font-size: 13px;
  color: var(--soft);
  background: var(--chip);
}

.cell-course__top {
  display: flex;
  align-items: baseline;
  gap: 6px;
  flex-wrap: wrap;
}

.cell-course__name {
  font-weight: 600;
  color: var(--ink);
  line-height: 1.4;
}

.chip-time {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 0 5px;
  border-radius: 3px;
  background: var(--chip);
  font-size: 10.5px;
  color: var(--soft);
  white-space: nowrap;
}

.chip-time svg {
  width: 10px;
  height: 10px;
}

.cell-course__sum {
  margin: 3px 0 0;
  font-size: 11.5px;
  line-height: 1.6;
  color: var(--muted);
}

.hint,
.empty-note {
  margin: 8px 0 0;
  padding: 7px 9px;
  border-radius: 6px;
  background: #f5f5ec;
  font-size: 11px;
  line-height: 1.6;
  color: var(--muted);
}

.empty-note {
  background: #fdf6e8;
  color: #7a6329;
}

.nav-row {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
  margin-top: 8px;
}

.nav-btn {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 4px 9px;
  border-radius: var(--pill);
  border: 1px solid var(--line);
  background: #fff;
  font-size: 11px;
  color: var(--soft);
  cursor: pointer;
  transition: border-color 0.16s ease, color 0.16s ease, background 0.16s ease;
}

.nav-btn svg {
  width: 11px;
  height: 11px;
}

.nav-btn:hover:not(:disabled) {
  border-color: var(--accent);
  color: var(--accent);
  background: #f6f8f1;
}

.nav-btn:disabled {
  opacity: 0.5;
  cursor: default;
}

/* ---------- 留资表单 ---------- */
.lead-form {
  margin-top: 10px;
  padding: 10px;
  border: 1px solid var(--hairline);
  border-radius: 10px;
  background: #fafaf3;
}

.lead-form__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
  font-size: 12px;
  font-weight: 600;
  color: var(--ink);
}

.lead-form__done {
  font-size: 10.5px;
  font-weight: 400;
  color: #3f7a4f;
}

.lead-field {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
}

.lead-field span {
  flex: none;
  width: 48px;
  font-size: 11.5px;
  color: var(--soft);
}

.lead-field input {
  flex: 1;
  min-width: 0;
  padding: 6px 9px;
  border: 1px solid var(--line);
  border-radius: 6px;
  background: #fff;
  font: inherit;
  font-size: 12px;
  color: var(--ink);
  transition: border-color 0.16s ease;
}

.lead-field input:focus {
  outline: none;
  border-color: var(--accent);
}

.lead-field input:disabled {
  background: #f4f4ee;
  color: var(--faint);
}

.lead-form__err {
  margin: 4px 0 6px;
  font-size: 11px;
  color: #b4432c;
}

.lead-submit {
  width: 100%;
  padding: 7px;
  border: 0;
  border-radius: 6px;
  background: var(--accent);
  color: #f6f5ee;
  font-size: 12px;
  cursor: pointer;
  transition: background 0.18s ease;
}

.lead-submit:hover:not(:disabled) {
  background: var(--accent-2);
}

.lead-submit:disabled {
  background: #c8cdc2;
  cursor: default;
}

.lead-tag {
  display: flex;
  align-items: center;
  gap: 5px;
  margin-top: 8px;
  padding: 6px 9px;
  border-radius: 6px;
  background: #eef4e6;
  font-size: 11px;
  color: #3f6b46;
}

.lead-tag svg {
  width: 12px;
  height: 12px;
}

/* ---------- 开场引导 / 打字中 ---------- */
.quick {
  margin: 0 0 12px 34px;
}

.quick__label {
  display: block;
  margin-bottom: 6px;
  font-size: 10.5px;
  letter-spacing: 0.08em;
  color: var(--faint);
}

.quick__chip {
  padding: 6px 12px;
  border-radius: var(--pill);
  border: 1px solid var(--line);
  background: #fff;
  font-size: 12px;
  color: var(--soft);
  cursor: pointer;
  transition: border-color 0.16s ease, color 0.16s ease, background 0.16s ease;
}

.quick__chip:hover {
  border-color: var(--accent);
  color: var(--accent);
  background: #f6f8f1;
}

.msg__bubble.is-typing {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 10px 12px;
}

.tdot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--faint);
  animation: blink 1.2s ease-in-out infinite;
}

.tdot:nth-child(2) {
  animation-delay: 0.16s;
}

.tdot:nth-child(3) {
  animation-delay: 0.32s;
}

.msg__typing-text {
  margin-left: 4px;
  font-size: 11.5px;
  color: var(--muted);
}

@keyframes blink {
  0%,
  60%,
  100% {
    opacity: 0.28;
  }
  30% {
    opacity: 1;
  }
}

/* ---------- 输入区 ---------- */
.panel__foot {
  flex: none;
  display: flex;
  align-items: flex-end;
  gap: 8px;
  padding: 10px 12px 12px;
  border-top: 1px solid var(--hairline);
  background: #fff;
}

.panel__input {
  flex: 1;
  min-width: 0;
  max-height: 92px;
  padding: 9px 11px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: #fbfaf5;
  font: inherit;
  font-size: 13px;
  line-height: 1.5;
  color: var(--ink);
  resize: none;
  transition: border-color 0.18s ease, background 0.18s ease;
}

.panel__input::placeholder {
  color: var(--faint);
}

.panel__input:focus {
  outline: none;
  border-color: var(--accent);
  background: #fff;
}

.send-btn {
  flex: none;
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border: 0;
  border-radius: 50%;
  background: var(--accent);
  color: #f6f5ee;
  cursor: pointer;
  transition: background 0.18s ease, transform 0.18s var(--snap);
}

.send-btn svg {
  width: 15px;
  height: 15px;
  transform: translateX(-1px);
}

.send-btn:hover:not(:disabled) {
  background: var(--accent-2);
  transform: translateY(-1px);
}

.send-btn:disabled {
  background: #cdd2c8;
  cursor: default;
}

/* ---------- 进出场 ---------- */
.pop-enter-active,
.pop-leave-active {
  transition: opacity 0.22s ease, transform 0.3s var(--glide);
  transform-origin: 100% 100%;
}

.pop-enter-from,
.pop-leave-to {
  opacity: 0;
  transform: translateY(12px) scale(0.97);
}

@media (max-width: 520px) {
  .sales {
    right: 14px;
    bottom: 14px;
  }

  .ball {
    width: 78px;
    height: 78px;
  }

  .ball__halo {
    inset: -10px;
  }

  .ball__dot {
    width: 15px;
    height: 15px;
    border-width: 2.5px;
  }

  .panel {
    width: calc(100vw - 24px);
    max-width: calc(100vw - 24px);
    height: min(560px, calc(100dvh - 96px));
    border-radius: 16px;
  }

  .msg__stack {
    max-width: 92%;
  }

  .ball__tip {
    display: none;
  }
}

@media (prefers-reduced-motion: reduce) {
  .ball,
  .ball::after,
  .ball__halo,
  .panel,
  .ball__dot:not(.is-idle)::after,
  .tdot {
    animation: none !important;
    transition: none;
  }
}
</style>

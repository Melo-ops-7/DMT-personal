<template>
  <div class="chat">
    <!-- 对话头 -->
    <header class="chat__head">
      <div class="chat__id">
        <img class="chat__seal chat__seal--img" src="/art/assistant/tutor.png" alt="" aria-hidden="true" />
        <div>
          <p class="chat__name">梁老师</p>
          <p class="chat__state mono">
            <span class="chat__dot" :class="{ 'chat__dot--busy': busy }" aria-hidden="true"></span>
            {{ busy ? '正在翻讲义…' : '在线' }}
          </p>
        </div>
      </div>
      <div class="chat__tools">
        <button
          class="chat__tool"
          :class="{ 'is-on': historyOpen }"
          type="button"
          @click="toggleHistory"
        >
          历史会话（{{ conversations.length }}）
        </button>
        <button v-if="busy" class="chat__tool" type="button" @click="stop">停止</button>
        <button class="chat__tool" type="button" :disabled="busy || !messages.length" @click="reset">新对话</button>
      </div>
    </header>

    <!-- 历史会话抽屉（FR-009） -->
    <aside v-if="historyOpen" class="chat__hist" aria-label="历史答疑会话">
      <div class="chat__hist-head">
        <span class="mono">历史答疑记录</span>
        <button type="button" class="chat__hist-new" :disabled="busy" @click="reset">+ 开启新对话</button>
      </div>
      <p v-if="loadingHist" class="chat__hist-empty">正在读取历史会话…</p>
      <p v-else-if="!conversations.length" class="chat__hist-empty">还没有历史答疑会话，发一条问题就会自动保存。</p>
      <ul v-else class="chat__hist-list">
        <li
          v-for="c in conversations"
          :key="c.id"
          class="chat__hist-item"
          :class="{ 'is-active': c.id === conversationId }"
        >
          <button type="button" class="chat__hist-open" :disabled="busy || loadingMsgs" @click="openConversation(c.id)">
            <span class="chat__hist-title">{{ c.title }}</span>
            <span class="chat__hist-meta mono">{{ c.when }}</span>
          </button>
          <button
            type="button"
            class="chat__hist-del"
            title="删除这条会话"
            aria-label="删除这条会话"
            :disabled="busy"
            @click.stop="removeConversation(c.id)"
          >
            ×
          </button>
        </li>
      </ul>
    </aside>

    <!-- 消息流 -->
    <div ref="body" class="chat__body">
      <div v-if="!messages.length" class="chat__empty">
        <p class="chat__hello">有问题直接问，我按课件答。</p>
        <p class="chat__note">下面几个可以先试试：</p>
        <ul class="chat__asks">
          <li v-for="a in asks" :key="a">
            <button type="button" @click="ask(a)">{{ a }}</button>
          </li>
        </ul>
      </div>

      <div v-for="m in messages" :key="m.id" class="msg" :class="`msg--${m.role}`">
        <img
          v-if="m.role === 'agent'"
          class="msg__avatar"
          src="/art/assistant/tutor.png"
          alt=""
          aria-hidden="true"
        />
        <div class="msg__main">
          <div class="msg__bubble">
            <p v-if="m.role === 'user'" class="msg__text">{{ m.text }}</p>

            <template v-else>
              <p v-if="m.text" class="msg__text" v-html="fmt(m.text)"></p>
              <span v-if="m.pending" class="msg__dots" aria-hidden="true">
                <i></i><i></i><i></i>
              </span>
              <p v-if="m.error" class="msg__err">
                {{ m.error }}
                <button type="button" class="msg__retry" @click="retry(m)">重试</button>
              </p>
            </template>
          </div>

          <ul v-if="m.sources?.length" class="msg__src">
            <li class="msg__src-cap mono">出处</li>
            <li
              v-for="(s, sIdx) in m.sources"
              :key="s.headingPath || sIdx"
              class="msg__src-item"
              :title="s.headingPath"
              @click="toggleSourceDetail(m.id, s)"
            >
              {{ s.sourceRef || s.headingPath }}
            </li>
          </ul>
          <p v-if="activeSource && activeSource.msgId === m.id" class="msg__src-detail mono">
            课件定位：{{ activeSource.headingPath }}
          </p>
        </div>
      </div>
    </div>

    <!-- 输入 -->
    <form class="chat__form" @submit.prevent="send">
      <textarea
        ref="box"
        v-model="draft"
        class="chat__input"
        rows="1"
        :placeholder="busy ? '等这一条答完…' : '问点什么…'"
        title="Enter 发送，Shift + Enter 换行"
        :disabled="busy"
        @input="autosize"
        @keydown.enter.exact.prevent="send"
      ></textarea>
      <button class="chat__send" type="submit" :disabled="!canSend">
        <span>发送</span><span class="chat__arr" aria-hidden="true">→</span>
      </button>
    </form>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { getToken } from '@/api/http'
import {
  deleteConversationApi,
  getConversationMessagesApi,
  getConversationsApi
} from '@/api/learning'

const props = defineProps({
  studentId: { type: String, default: '' }
})
const emit = defineEmits(['saved'])

const BASE = import.meta.env.VITE_API_BASE_URL || ''

const asks = ['什么是 Transformer？', 'RAG 和向量检索有什么区别？', 'LangGraph 和 Agent 记忆怎么管理？']

const body = ref(null)
const box = ref(null)
const messages = ref([])
const draft = ref('')
const busy = ref(false)
const conversationId = ref('')
const historyOpen = ref(false)
const loadingHist = ref(false)
const loadingMsgs = ref(false)
const conversations = ref([])
const activeSource = ref(null)
let seq = 0
let ctrl = null

function formatWhen(v) {
  if (!v) return ''
  const s = String(v).replace('T', ' ')
  return s.length >= 16 ? s.slice(5, 16) : s
}

async function loadHistory() {
  if (!props.studentId) return
  loadingHist.value = true
  try {
    const { items } = await getConversationsApi(props.studentId, 30)
    conversations.value = (items || []).map((c, idx) => ({
      id: c.conversationId || c.id || String(idx),
      title: c.title || c.lastMessage || c.question || '历史问答',
      when: formatWhen(c.updatedAt || c.lastTime || c.createdAt)
    }))
  } catch {
    /* 静默降级，不阻塞答疑 */
  } finally {
    loadingHist.value = false
  }
}

function toggleHistory() {
  historyOpen.value = !historyOpen.value
  if (historyOpen.value) loadHistory()
}

async function openConversation(cid) {
  if (!cid || busy.value || loadingMsgs.value) return
  loadingMsgs.value = true
  activeSource.value = null
  try {
    const items = await getConversationMessagesApi(cid, 100)
    conversationId.value = cid
    messages.value = (items || []).map((m) => ({
      id: ++seq,
      role: m.role === 'user' ? 'user' : 'agent',
      text: m.message || m.content || '',
      sources: Array.isArray(m.sources) ? m.sources : [],
      pending: false,
      error: ''
    }))
    historyOpen.value = false
    scrollSoon()
  } catch {
    /* 保持当前视图 */
  } finally {
    loadingMsgs.value = false
  }
}

async function removeConversation(cid) {
  if (!cid || !props.studentId || busy.value) return
  try {
    await deleteConversationApi(cid, props.studentId)
    conversations.value = conversations.value.filter((c) => c.id !== cid)
    if (conversationId.value === cid) {
      reset()
    }
    emit('saved')
  } catch {
    /* 忽略删除失败 */
  }
}

function toggleSourceDetail(msgId, source) {
  if (activeSource.value && activeSource.value.msgId === msgId && activeSource.value.headingPath === source.headingPath) {
    activeSource.value = null
    return
  }
  activeSource.value = {
    msgId,
    headingPath: source.headingPath || source.sourceRef || ''
  }
}

watch(
  () => props.studentId,
  (sid) => {
    if (sid) loadHistory()
  }
)

onMounted(() => {
  if (props.studentId) loadHistory()
})

const canSend = computed(() => !busy.value && draft.value.trim().length > 0)

/* ---------- 渲染 ---------- */

/* 渲染加粗与行内代码，并彻底过滤 Markdown 标题符号 #（转为加粗小标题） */
function fmt(text) {
  const esc = String(text || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
  return esc
    .replace(/^[ \t]*#{1,6}[ \t]+(.+)$/gm, '<strong>$1</strong>')
    .replace(/#/g, '')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\n{2,}/g, '<br><br>')
    .replace(/\n/g, '<br>')
}

function scrollSoon() {
  nextTick(() => {
    const el = body.value
    if (el) el.scrollTop = el.scrollHeight
  })
}

function autosize() {
  const el = box.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = `${Math.min(el.scrollHeight, 120)}px`
}

/* ---------- 对话 ---------- */

function ask(text) {
  draft.value = text
  autosize()
  send()
}

function reset() {
  if (busy.value) return
  conversationId.value = ''
  messages.value = []
  draft.value = ''
  nextTick(autosize)
}

function stop() {
  if (ctrl) ctrl.abort()
}

function retry(bot) {
  if (busy.value) return
  const idx = messages.value.findIndex((m) => m.id === bot.id)
  const prev = idx > 0 ? messages.value[idx - 1] : null
  if (!prev || prev.role !== 'user') return
  messages.value.splice(idx, 1)
  draft.value = prev.text
  messages.value.splice(idx - 1, 1)
  send()
}

async function send() {
  const question = draft.value.trim()
  if (!question || busy.value) return

  messages.value.push({ id: ++seq, role: 'user', text: question })
  messages.value.push({ id: ++seq, role: 'agent', text: '', sources: [], pending: true, error: '' })
  const bot = messages.value[messages.value.length - 1]

  draft.value = ''
  nextTick(autosize)
  busy.value = true
  scrollSoon()

  ctrl = new AbortController()
  try {
    const res = await fetch(`${BASE}/api/v1/teaching/ask/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(getToken() ? { token: getToken() } : {})
      },
      body: JSON.stringify({
        question,
        studentId: props.studentId || null,
        conversationId: conversationId.value || null
      }),
      signal: ctrl.signal
    })

    if (!res.ok || !res.body) {
      throw new Error(res.status ? `接口返回 HTTP ${res.status}` : '连不上助教服务')
    }

    const reader = res.body.getReader()
    const decoder = new TextDecoder()
    let buf = ''

    for (;;) {
      const { value, done } = await reader.read()
      if (done) break
      buf += decoder.decode(value, { stream: true })

      let cut = buf.indexOf('\n\n')
      while (cut >= 0) {
        const chunk = buf.slice(0, cut).trim()
        buf = buf.slice(cut + 2)

        if (chunk.startsWith('data:')) {
          const payload = chunk.slice(5).trim()
          if (payload) {
            let evt = null
            try {
              evt = JSON.parse(payload)
            } catch {
              evt = null
            }
            if (evt?.type === 'meta') {
              conversationId.value = evt.conversationId || conversationId.value
              bot.sources = Array.isArray(evt.sources) ? evt.sources : []
            } else if (evt?.type === 'delta') {
              bot.text += evt.content || ''
              bot.pending = false
              scrollSoon()
            } else if (evt?.type === 'error') {
              throw new Error(evt.message || '助教这轮没答上来')
            }
          }
        }
        cut = buf.indexOf('\n\n')
      }
    }
  } catch (err) {
    if (err?.name === 'AbortError') {
      bot.pending = false
      if (!bot.text) bot.text = '（已停止）'
    } else {
      bot.pending = false
      bot.error = err?.message || '这一轮没答上来，稍后再试'
    }
  } finally {
    ctrl = null
    busy.value = false
    bot.pending = false
    if (bot.text && !bot.error) {
      loadHistory()
      emit('saved')
    }
    scrollSoon()
  }
}

onBeforeUnmount(() => {
  if (ctrl) ctrl.abort()
})

defineExpose({ reset })
</script>

<style scoped>
.chat {
  display: flex;
  flex-direction: column;
  border: 1px solid var(--hairline);
  border-radius: 16px;
  background: #fffef9;
  overflow: hidden;
}

/* ---------- 头 ---------- */

.chat__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 16px;
  border-bottom: 1px solid var(--hairline-soft);
  background: linear-gradient(180deg, #fbfaf3, #fffef9);
}

.chat__id {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.chat__seal {
  display: grid;
  place-items: center;
  width: 46px;
  height: 46px;
  flex: none;
  border-radius: 50%;
  background: var(--accent);
  color: #f7f5ec;
  font-size: 13px;
  font-weight: 500;
  letter-spacing: 0.02em;
}

.chat__seal--img {
  display: block;
  object-fit: cover;
  background: none;
}

.chat__name {
  font-size: 15.5px;
  font-weight: 600;
  color: var(--ink);
  line-height: 1.3;
}

.chat__state {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 2px;
  font-size: 10.5px;
  letter-spacing: 0.02em;
  color: var(--faint);
}

.chat__dot {
  width: 7px;
  height: 7px;
  flex: none;
  border-radius: 50%;
  background: #3d9e5c;
}

.chat__dot--busy {
  background: var(--faint);
}

.chat__tools {
  display: flex;
  gap: 8px;
}

.chat__tool {
  padding: 5px 11px;
  border: 1px solid var(--hairline);
  border-radius: var(--pill);
  background: transparent;
  font-family: inherit;
  font-size: 12px;
  color: var(--muted);
  cursor: pointer;
  transition: color 0.18s var(--glide), border-color 0.18s var(--glide), background 0.18s var(--glide);
}

.chat__tool.is-on {
  border-color: var(--accent);
  background: var(--chip);
  color: var(--accent);
}

.chat__hist {
  padding: 12px 16px;
  border-bottom: 1px solid var(--hairline-soft);
  background: var(--stage);
  max-height: 220px;
  overflow-y: auto;
}

.chat__hist-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
  font-size: 11.5px;
  color: var(--muted);
}

.chat__hist-new {
  font-size: 12px;
  color: var(--accent);
}

.chat__hist-empty {
  font-size: 12.5px;
  color: var(--faint);
}

.chat__hist-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.chat__hist-item {
  display: flex;
  align-items: center;
  gap: 6px;
  border: 1px solid var(--hairline);
  border-radius: 10px;
  background: var(--bg);
  padding: 4px 8px 4px 10px;
}

.chat__hist-item.is-active {
  border-color: var(--accent);
  background: var(--chip);
}

.chat__hist-open {
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  text-align: left;
  padding: 3px 0;
}

.chat__hist-title {
  font-size: 13px;
  color: var(--ink-deep);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.chat__hist-meta {
  flex: none;
  font-size: 11px;
  color: var(--faint);
}

.chat__hist-del {
  flex: none;
  width: 22px;
  height: 22px;
  border-radius: 999px;
  font-size: 14px;
  color: var(--faint);
  display: grid;
  place-items: center;
}

.chat__hist-del:hover {
  background: #f2dfd8;
  color: #a13a26;
}

.msg__src-item {
  cursor: pointer;
}

.msg__src-item:hover {
  border-color: var(--accent);
  color: var(--accent);
}

.msg__src-detail {
  margin-top: 6px;
  padding: 6px 10px;
  border-radius: 8px;
  background: var(--stage);
  border: 1px solid var(--line);
  font-size: 11.5px;
  color: var(--accent);
}

.chat__tool:hover:not(:disabled) {
  color: var(--ink);
  border-color: #c9cec3;
  background: var(--chip-hover);
}

.chat__tool:disabled {
  opacity: 0.42;
  cursor: default;
}

/* ---------- 消息流 ---------- */

.chat__body {
  height: 440px;
  overflow-y: auto;
  overscroll-behavior: contain;
  padding: 20px 18px 8px;
  scrollbar-width: thin;
}

.chat__empty {
  padding: 22px 4px;
}

.chat__hello {
  font-family: var(--serif);
  font-size: 21px;
  color: var(--ink-deep);
}

.chat__note {
  max-width: 34em;
  margin-top: 8px;
  font-size: 13px;
  line-height: 1.7;
  color: var(--soft);
}

.chat__asks {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin: 16px 0 0;
  padding: 0;
  list-style: none;
}

.chat__asks button {
  padding: 6px 12px;
  border: 1px dashed #cfd5c9;
  border-radius: var(--pill);
  background: #fbfaf3;
  font-family: inherit;
  font-size: 12.5px;
  color: var(--accent);
  cursor: pointer;
  transition: background 0.18s var(--glide), border-color 0.18s var(--glide);
}

.chat__asks button:hover {
  background: var(--chip);
  border-color: #b9c2b2;
}

.msg {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 16px;
}

.msg--user {
  align-items: flex-end;
}

.msg--agent {
  flex-direction: row;
  align-items: flex-start;
  gap: 10px;
}

.msg__avatar {
  width: 34px;
  height: 34px;
  margin-top: 4px;
  flex: none;
  border-radius: 50%;
  object-fit: cover;
  background: var(--accent);
}

.msg__main {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
  max-width: min(90%, 48em);
}

.msg__bubble {
  max-width: 100%;
  padding: 13px 17px;
  border-radius: 14px;
  font-size: 15.5px;
  line-height: 1.8;
}

.msg--user .msg__bubble {
  background: var(--accent);
  color: #f6f4ea;
  border-bottom-right-radius: 5px;
}

.msg--agent .msg__bubble {
  background: #fbfaf3;
  border: 1px solid var(--hairline);
  color: var(--ink);
  border-bottom-left-radius: 5px;
}

.msg__text {
  white-space: pre-wrap;
  word-break: break-word;
}

.msg__text :deep(strong) {
  font-weight: 600;
  color: var(--ink-deep);
}

.msg__text :deep(code) {
  padding: 1px 6px;
  border-radius: 5px;
  background: #eef0e7;
  font-family: var(--mono);
  font-size: 14px;
}

.msg--user .msg__text :deep(code) {
  background: rgba(255, 255, 255, 0.16);
}

.msg__dots {
  display: inline-flex;
  gap: 4px;
  padding: 2px 0;
}

.msg__dots i {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: #b6bdb0;
  animation: dot 1.1s infinite ease-in-out;
}

.msg__dots i:nth-child(2) {
  animation-delay: 0.16s;
}

.msg__dots i:nth-child(3) {
  animation-delay: 0.32s;
}

@keyframes dot {
  0%,
  70%,
  100% {
    opacity: 0.3;
    transform: translateY(0);
  }
  35% {
    opacity: 1;
    transform: translateY(-2px);
  }
}

.msg__err {
  margin-top: 6px;
  font-size: 12.5px;
  color: #9c3d2f;
}

.msg__retry {
  margin-left: 4px;
  padding: 0;
  border: 0;
  background: none;
  font-family: inherit;
  font-size: 12.5px;
  color: #9c3d2f;
  text-decoration: underline;
  cursor: pointer;
}

.msg__src {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin: 0;
  padding: 0;
  list-style: none;
  font-size: 11px;
  color: var(--muted);
}

.msg__src-cap {
  letter-spacing: 0.06em;
  color: var(--faint);
}

.msg__src li:not(.msg__src-cap) {
  padding: 2px 8px;
  border: 1px solid var(--hairline);
  border-radius: var(--pill);
  background: #fbfaf3;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 18em;
}

/* ---------- 输入 ---------- */

.chat__form {
  display: flex;
  align-items: flex-end;
  gap: 10px;
  padding: 12px 14px;
  border-top: 1px solid var(--hairline-soft);
  background: #fffef9;
}

.chat__input {
  flex: 1;
  min-height: 40px;
  max-height: 120px;
  padding: 9px 12px;
  border: 1px solid var(--hairline);
  border-radius: 12px;
  background: #fbfaf3;
  font-family: inherit;
  font-size: 13.5px;
  line-height: 1.6;
  color: var(--ink);
  resize: none;
  overflow-y: auto;
  transition: border-color 0.18s var(--glide), background 0.18s var(--glide);
}

.chat__input:focus {
  outline: none;
  border-color: #aeb8a6;
  background: #fffef9;
}

.chat__input:disabled {
  opacity: 0.7;
  cursor: not-allowed;
}

.chat__input::placeholder {
  color: #a3a99d;
}

/* 自增高到 120px 才真正需要滚动，平时别露出横竖条 */
.chat__input::-webkit-scrollbar {
  width: 0;
  height: 0;
}

.chat__send {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 40px;
  padding: 0 16px;
  flex: none;
  border: 1px solid var(--accent);
  border-radius: 12px;
  background: var(--accent);
  font-family: inherit;
  font-size: 13px;
  color: #f6f4ea;
  cursor: pointer;
  transition: transform 0.18s var(--glide), opacity 0.18s var(--glide);
}

.chat__send:hover:not(:disabled) {
  transform: translateY(-1px);
}

.chat__send:disabled {
  opacity: 0.38;
  cursor: default;
  transform: none;
}

.chat__arr {
  font-size: 12px;
}

/* ---------- 窄屏 ---------- */

@media (max-width: 560px) {
  .chat__body {
    height: 280px;
    padding: 14px 12px 4px;
  }
  .chat__head {
    padding: 10px 12px;
  }
  .chat__state {
    font-size: 10px;
  }
  .msg__main {
    max-width: 94%;
  }
  .chat__form {
    padding: 10px 12px;
    gap: 8px;
  }
  .chat__send {
    padding: 0 13px;
  }
  .chat__send span:first-child {
    display: none;
  }
  .chat__arr {
    font-size: 15px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .msg__dots i {
    animation: none;
    opacity: 0.6;
  }
}
</style>

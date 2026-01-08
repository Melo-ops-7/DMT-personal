<script setup>
/**
 * 学情分析长条聊天：一条输入栏 + 上方可折叠的紧凑回答区。
 * 走 POST /api/v1/analytics/agent，回答只围绕当前学员的学情画像。
 */
import { nextTick, ref } from 'vue'
import { postAnalyticsAgentApi } from '@/api/learning'

const props = defineProps({
  studentId: { type: String, default: '' }
})

const draft = ref('')
const sending = ref(false)
const error = ref('')
const messages = ref([]) // { role: 'me' | 'agent', text }
const open = ref(false) // 回答区是否展开
const listEl = ref(null)
let convId = null

const SUGGESTS = ['我的薄弱点是什么？', '我最近的学习状态怎么样？', '下一步该补哪块？']

function scrollEnd() {
  nextTick(() => {
    const el = listEl.value
    if (el) el.scrollTop = el.scrollHeight
  })
}

/* 渲染加粗与行内代码，并彻底过滤 # 符号（标题行自动转为加粗） */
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

async function ask(text) {
  const q = (text ?? draft.value).trim()
  if (!q || sending.value) return
  draft.value = ''
  error.value = ''
  messages.value.push({ role: 'me', text: q })
  open.value = true
  sending.value = true
  scrollEnd()
  try {
    const d = await postAnalyticsAgentApi({
      message: q,
      studentId: props.studentId,
      conversationId: convId
    })
    const reply = (d?.reply || '').trim() || '这轮没答上来，换种问法试试。'
    if (d?.conversationId) convId = d.conversationId
    messages.value.push({ role: 'agent', text: reply })
  } catch (e) {
    error.value = e?.message || '没连上学情分析，稍后再试。'
  } finally {
    sending.value = false
    scrollEnd()
  }
}

function onKeydown(e) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    ask()
  }
}

function toggle() {
  if (messages.value.length) open.value = !open.value
}
</script>

<template>
  <div class="aq">
    <div v-if="open && messages.length" ref="listEl" class="aq__list">
      <template v-for="(m, i) in messages" :key="i">
        <p v-if="m.role === 'me'" class="aq__q mono">{{ m.text }}</p>
        <p v-else class="aq__a" v-html="fmt(m.text)"></p>
      </template>
      <p v-if="sending" class="aq__a aq__a--pending">正在翻学情数据…</p>
      <p v-if="error" class="aq__err">{{ error }}</p>
    </div>

    <div class="aq__bar">
      <button
        v-if="messages.length"
        class="aq__fold"
        type="button"
        :aria-expanded="open ? 'true' : 'false'"
        @click="toggle"
      >
        {{ open ? '收起' : `对话（${messages.length}）` }}
      </button>
      <span class="aq__cap mono" aria-hidden="true">学情探讨</span>
      <input
        v-model="draft"
        class="aq__input"
        type="text"
        :placeholder="sending ? '等这一条答完…' : '比如：我该先补哪一块？'"
        :disabled="sending"
        @keydown="onKeydown"
      />
      <button class="aq__send" type="button" :disabled="sending || !draft.trim()" @click="ask()">
        {{ sending ? '…' : '发送' }}
      </button>
    </div>

    <div v-if="!messages.length" class="aq__suggests">
      <button v-for="s in SUGGESTS" :key="s" class="aq__chip" type="button" @click="ask(s)">{{ s }}</button>
    </div>
  </div>
</template>

<style scoped>
.aq {
  margin-top: clamp(20px, 3vw, 34px);
  padding-top: 18px;
  border-top: 1px solid var(--line);
}

/* 回答区：字号放大，超了内部滚 */
.aq__list {
  max-height: 250px;
  overflow-y: auto;
  margin-bottom: 12px;
  padding: 16px 20px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--stage);
}

.aq__q {
  margin: 0 0 8px;
  font-size: 14px;
  font-weight: 600;
  color: var(--accent);
}

.aq__a {
  margin: 0 0 12px;
  font-size: 15.5px;
  line-height: 1.8;
  color: var(--ink);
  overflow-wrap: anywhere;
}

.aq__a :deep(strong) {
  font-weight: 600;
  color: var(--ink-deep);
}

.aq__a :deep(code) {
  padding: 1px 6px;
  border-radius: 5px;
  background: #eef0e7;
  font-family: var(--mono);
  font-size: 14px;
}

.aq__a:last-child {
  margin-bottom: 0;
}

.aq__a--pending {
  color: var(--faint);
}

.aq__err {
  margin: 0;
  font-size: 12.5px;
  color: #b04a3a;
}

.aq__err::before {
  content: '！';
  margin-right: 4px;
}

/* 长条输入栏 */
.aq__bar {
  display: flex;
  align-items: center;
  gap: 10px;
  height: 46px;
  padding: 0 8px 0 14px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: var(--stage);
  transition: border-color 0.2s ease;
}

.aq__bar:focus-within {
  border-color: #b7c2b9;
}

.aq__cap {
  flex: none;
  font-size: 13px;
  letter-spacing: 0.06em;
  color: var(--accent);
}

.aq__fold {
  flex: none;
  border: 0;
  background: none;
  padding: 2px 4px;
  font-size: 13.5px;
  color: var(--muted);
  cursor: pointer;
}

.aq__fold:hover {
  color: var(--ink);
}

.aq__input {
  flex: 1;
  min-width: 0;
  height: 100%;
  border: 0;
  background: none;
  font: inherit;
  font-size: 15px;
  color: var(--ink);
  outline: none;
}

.aq__input::placeholder {
  color: #a3a99d;
}

.aq__send {
  flex: none;
  height: 34px;
  padding-inline: 18px;
  border: 1px solid var(--accent);
  border-radius: 999px;
  background: var(--accent);
  color: #f4f6f0;
  font-size: 14px;
  cursor: pointer;
  transition: opacity 0.2s ease;
}

.aq__send:disabled {
  opacity: 0.45;
  cursor: default;
}

/* 还没问过时给三个引导问题 */
.aq__suggests {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 10px;
}

.aq__chip {
  border: 1px solid var(--line);
  border-radius: 999px;
  background: none;
  padding: 7px 15px;
  font-size: 13.5px;
  color: var(--soft);
  cursor: pointer;
  transition: color 0.2s ease, border-color 0.2s ease, background 0.2s ease;
}

.aq__chip:hover {
  color: var(--ink);
  border-color: #b7c2b9;
  background: var(--chip-hover);
}
</style>

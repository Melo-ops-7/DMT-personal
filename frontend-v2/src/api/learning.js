/**
 * 学习类接口：自主练习、章节考试、试卷批改与回顾、学情分析、智能助教与会话管理。
 * 都走本地 FastAPI（/api/v1/...），单端口部署时同源，开发时由 vite 代理到 8001。
 */
import { api } from './http'

function unwrap(res, fallback) {
  if (!res || (res.code !== undefined && res.code !== 0)) {
    throw new Error(res?.message || res?.error || fallback)
  }
  return res.data
}

/* ==================== 自主练习 & 章节考试 ==================== */

/* 练习 / 章节考试记录。sessionType: 'practice' | 'chapter_exam' */
export async function getPracticeHistoryApi(studentId, sessionType) {
  const qs = new URLSearchParams({ studentId })
  if (sessionType) qs.set('sessionType', sessionType)
  const res = await api(`/api/v1/practice/history?${qs.toString()}`)
  const data = unwrap(res, '获取练习记录失败')
  return data?.sessions || []
}

/* FR-012 自主练习：前端传所选视频合并后的 courseDocument 与 videoId 列表，后端直读出题 */
export async function generatePracticeApi({ studentId, courseDocument, videos, courseId = '', courseTitle = '' }) {
  const res = await api('/api/v1/practice/generate', {
    method: 'POST',
    body: {
      studentId: String(studentId),
      courseDocument: String(courseDocument || ''),
      videos: (videos || []).map((v) => ({ videoId: String(v.videoId || v.id || '') })),
      courseId: String(courseId || ''),
      courseTitle: String(courseTitle || '')
    }
  })
  return unwrap(res, '生成自主练习失败')
}

/* FR-037 章节考试：融合课程下各视频标题与 summary，固定 20/5/1/1 出题 */
export async function startChapterExamApi({ studentId, chapterId, courseId = '', courseTitle = '', videos = [] }) {
  const res = await api('/api/v1/practice/chapter-exam', {
    method: 'POST',
    body: {
      studentId: String(studentId),
      chapterId: String(chapterId || courseId || ''),
      courseId: String(courseId || chapterId || ''),
      courseTitle: String(courseTitle || ''),
      videos: videos.map((v) => ({
        videoId: String(v.videoId || v.id || ''),
        title: String(v.title || ''),
        summary: String(v.summary || '')
      }))
    }
  })
  return unwrap(res, '生成章节考试失败')
}

/* FR-019 提交作答并判分（不定项下标数组 / 代码填空数组 / 论述与场景文本） */
export async function gradePracticeApi({ practiceId, answers }) {
  const res = await api('/api/v1/practice/grade', {
    method: 'POST',
    body: { practiceId, answers }
  })
  return unwrap(res, '提交判分失败')
}

/* FR-021 / FR-039 获取单次已提交练习/考试的完整回顾详情 */
export async function getPracticeDetailApi(practiceId) {
  const res = await api(`/api/v1/practice/${encodeURIComponent(practiceId)}`)
  return unwrap(res, '获取试卷回顾失败')
}

/* 断点续做：恢复进行中的练习/考试题卷 */
export async function resumePracticeApi(practiceId) {
  const res = await api(`/api/v1/practice/${encodeURIComponent(practiceId)}/resume`)
  return unwrap(res, '恢复未完成试卷失败')
}

/* ==================== 学情分析 ==================== */

/* 学情分析：画像 + 分章节掌握度趋势 + 薄弱点归因 */
export async function getAnalyticsApi(studentId) {
  const res = await api(`/api/v1/analytics/me?studentId=${encodeURIComponent(studentId)}`)
  return unwrap(res, '获取学情分析失败')
}

/* 学情分析 Agent 对话：围绕学情画像提问 */
export async function postAnalyticsAgentApi({ message, studentId, conversationId }) {
  const res = await api('/api/v1/analytics/agent', {
    method: 'POST',
    body: { message, studentId: studentId || null, conversationId: conversationId || null }
  })
  return unwrap(res, '调用学情分析 Agent 失败')
}

/* ==================== 智能助教 & 历史会话（FR-009） ==================== */

/* 智能助教会话列表 */
export async function getConversationsApi(userId, limit = 30) {
  const res = await api(
    `/api/v1/teaching/conversations?userId=${encodeURIComponent(userId)}&limit=${limit}&offset=0`
  )
  const d = unwrap(res, '获取会话列表失败')
  return { items: d?.items || d?.list || [], total: Number(d?.total ?? 0) }
}

/* 某个历史会话的消息记录 */
export async function getConversationMessagesApi(conversationId, limit = 100) {
  const res = await api(
    `/api/v1/teaching/conversations/${encodeURIComponent(conversationId)}?limit=${limit}&offset=0`
  )
  const d = unwrap(res, '获取历史消息失败')
  return d?.items || d?.messages || []
}

/* 删除某个历史会话 */
export async function deleteConversationApi(conversationId, userId) {
  const res = await api(
    `/api/v1/teaching/conversations/${encodeURIComponent(conversationId)}?userId=${encodeURIComponent(userId)}`,
    { method: 'DELETE' }
  )
  return unwrap(res, '删除会话失败')
}

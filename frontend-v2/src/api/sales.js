/**
 * 营销 / 选课智能体（SalesAgent）。
 * 契约：POST /api/v1/sales/agent
 * 返回统一信封 { code, message, data: { agentName, reply, conversationId, data: { catalogView, leadSaved, showContactForm } } }
 * 和首页那个聊天助手是同一个 agent。
 */
import { api } from './http'

export async function askSalesAgentApi({ message, conversationId = null, userId = null, source = 'web_home_widget' }) {
  const text = String(message || '').trim()
  if (!text) throw new Error('请输入咨询内容')

  const res = await api('/api/v1/sales/agent', {
    method: 'POST',
    body: { message: text, conversationId, userId, source }
  })

  if (!res || res.code !== 0) {
    throw new Error(res?.message || '智能助手暂时无法回复，稍后再试')
  }
  return res.data
}

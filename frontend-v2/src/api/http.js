/**
 * 上游平台请求封装。
 *
 * 登录与会员信息都在 mbz-edu.cn 这套接口上，旧前端（frontend/）也是直连它的：
 *   POST /educenter/member/login              { mobile, password } → data.token
 *   GET  /educenter/member/loginCredentials   header: token
 *   GET  /educenter/member/getMemberInfo      header: token
 *   POST /eduservice/coursefront/getUsersCourseList/{page}/{size}   header: token
 *
 * 开发时由 vite 代理 /educenter、/eduservice 到上游；分发到单端口（8001）时由后端补一层同样的转发，
 * 所以前端这里只用相对路径，不写死域名。
 */
const TOKEN_KEY = 'mbz:token'
const BASE = import.meta.env.VITE_API_BASE_URL || ''

export function getToken() {
  try {
    return localStorage.getItem(TOKEN_KEY) || ''
  } catch {
    return ''
  }
}

export function setToken(token) {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token)
    else localStorage.removeItem(TOKEN_KEY)
  } catch {
    /* 隐私模式下存不了，当次会话仍然有效 */
  }
}

export async function api(path, { method = 'GET', body, token = getToken() } = {}) {
  let res
  try {
    res = await fetch(BASE + path, {
      method,
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { token } : {})
      },
      body: body === undefined ? undefined : JSON.stringify(body)
    })
  } catch {
    throw new Error('连不上服务器，检查网络或后端有没有启动')
  }

  const raw = await res.text()
  let data = null
  try {
    data = raw ? JSON.parse(raw) : null
  } catch {
    throw new Error(`接口返回的不是 JSON（HTTP ${res.status}）`)
  }

  if (!res.ok && !data?.message && !data?.error) {
    throw new Error(`请求失败（HTTP ${res.status}）`)
  }
  return data
}

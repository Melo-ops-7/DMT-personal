/**
 * 会员 / 登录相关接口。返回结构沿用上游：{ success, code, message, data }，
 * 其中 code === 20000 才算成功。
 */
import { api } from './http'

const OK = 20000

/* 登录：返回 token。手机号或密码不对时上游会回 20001 之类，message 是中文，直接抛给页面用 */
export async function loginApi({ mobile, password }) {
  const res = await api('/educenter/member/login', { method: 'POST', body: { mobile, password } })
  if (!res?.success || res.code !== OK || !res.data?.token) {
    throw new Error(res?.message || res?.error || '登录失败，请检查手机号和密码')
  }
  return res.data.token
}

/* 校验当前 token 是否还有效 */
export async function checkCredentialsApi() {
  const res = await api('/educenter/member/loginCredentials')
  return Boolean(res?.success && res.code === OK)
}

/* 会员信息：昵称、头像、手机号、VIP */
export async function getMemberInfoApi() {
  const res = await api('/educenter/member/getMemberInfo')
  if (!res?.success) return null
  return res.data?.userInfo || res.data || null
}

/* 已购课程。上游把列表放在 items / list / records / courseList 里，这里统一成 { list, total } */
export async function getPurchasedCoursesApi(page = 1, size = 24) {
  const res = await api(`/eduservice/coursefront/getUsersCourseList/${page}/${size}`, {
    method: 'POST',
    body: {}
  })
  if (!res?.success) {
    throw new Error(res?.message || res?.error || '已购课程没取到，确认一下登录状态')
  }
  const d = res.data
  if (!d) return { list: [], total: 0 }
  if (Array.isArray(d)) return { list: d, total: d.length }
  const list = d.items || d.list || d.records || d.rows || d.courseList || []
  return { list, total: Number(d.total ?? list.length) }
}

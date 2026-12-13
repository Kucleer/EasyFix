export const SESSION_EVENT_KEY = 'easyfix:session-event'

let pageStudent = null

export function bindStudent(id) {
  if (pageStudent === null && Number.isInteger(id)) pageStudent = id
}

export function expectedStudent() {
  return pageStudent
}

export function announceSessionChange() {
  try {
    localStorage.setItem(SESSION_EVENT_KEY, crypto.randomUUID())
  } catch {
    // 页面请求仍携带预期学生。
  }
}

export function preferenceKey(key) {
  return pageStudent === null ? null : `easyfix:student:${pageStudent}:${key}`
}

export function readStudentPreference(key) {
  const scoped = preferenceKey(key)
  return scoped ? localStorage.getItem(scoped) : null
}

export function writeStudentPreference(key, value) {
  const scoped = preferenceKey(key)
  if (scoped) localStorage.setItem(scoped, value)
}

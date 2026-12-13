import axios from '@/api/http'

const api = axios.create({ baseURL: '/api', timeout: 60000 })
const fresh = { cache: false }

export const onboardingApi = {
  books(params) { return api.get('/textbooks', { ...fresh, params }) },
  units(book) { return api.get(`/textbooks/${book}/units`, fresh) },
  current(subject) { return api.get(`/me/textbooks/${subject}`, fresh) },
  choose(subject, data) { return api.put(`/me/textbooks/${subject}`, data) },
  preview(data) { return api.post('/words/textbook/preview', data) },
  confirm(data) { return api.post('/words/textbook/confirm', data) },
  state(state) { return api.put('/me/onboarding', { state }) },
  photoStatus() { return api.get('/words/scan/status', fresh) },
  uploadPhoto(file) { return api.post('/words/scan', file, { headers: { 'Content-Type': file.type } }) },
  scan(id) { return api.get(`/words/scan/${id}`, fresh) },
  scanPhoto(id) { return api.post(`/words/scan/${id}/advance`, null, { timeout: 180000 }) },
  scanImage(id) { return api.get(`/words/scan/${id}/image`, { ...fresh, responseType: 'blob' }) },
  confirmPhoto(id, data) { return api.post(`/words/scan/${id}/confirm`, data) },
}

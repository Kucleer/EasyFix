import axios from '@/api/http'

const api = axios.create({
  baseURL: '/api',
  timeout: 60000,
})

// 单词相关API
export const wordApi = {
  // 单词读音：按 blob 取回，不走前端缓存（http.js 对 /audio 不缓存）
  audio(id) {
    return api.get(`/words/${id}/audio`, { responseType: 'blob', cache: false })
  },

  // 获取单词列表
  list(params) {
    return api.get('/words', { params })
  },

  // 获取单词详情
  get(id) {
    return api.get(`/words/${id}`)
  },

  // 创建单词
  create(data) {
    return api.post('/words', data)
  },

  // 更新单词
  update(id, data) {
    return api.put(`/words/${id}`, data)
  },

  // 删除单词
  delete(id) {
    return api.delete(`/words/${id}`)
  },

  // 获取单词统计
  getStats() {
    return api.get('/words/stats/summary')
  },

  // 开始复习
  startReview(params) {
    return api.post('/words/review/start', null, { params })
  },

  // 提交复习结果
  submitReview(data) {
    return api.post('/words/review/submit', data)
  },

  // 生成打印PDF
  printPdf(params) {
    return api.post('/words/print-pdf', null, { params })
  },

  // 批量标注词组重点（调用 LLM，耗时较长，单独放宽超时到 120 秒）
  annotateFocus(wordIds) {
    return api.post('/words/focus/annotate', { word_ids: wordIds }, { timeout: 120000 })
  },

  // 批量新增单词（words: [{english, chinese, grade?, semester?}]）
  createBatch(words, options = {}) {
    return api.post('/words/batch', { ...options, words })
  },

  // 获取单词记忆曲线
  getMemoryCurve(wordId) {
    return api.get(`/words/${wordId}/memory-curve`)
  },
}

export default wordApi

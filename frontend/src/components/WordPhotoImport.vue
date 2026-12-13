<template>
  <el-dialog v-model="visible" title="拍课本单词表" width="min(780px, 94vw)" :close-on-click-modal="false">
    <div class="photo-import" v-loading="busy">
      <p>一次识别一页。请对照照片核对英文、释义和音标，再勾选要加入的词条。</p>
      <div class="photo-actions">
        <label class="file-button">拍照<input type="file" accept="image/jpeg,image/png,image/webp" capture="environment" @change="choose" /></label>
        <label class="file-button">选相册<input type="file" accept="image/jpeg,image/png,image/webp" @change="choose" /></label>
        <el-button @click="emit('text')">改用粘贴或文件</el-button>
      </div>
      <el-alert v-if="error" :title="error" type="warning" show-icon :closable="false" />
      <img v-if="photo" class="preview-image" :src="photo" alt="本页课本词表原图" />
      <div v-if="draft && ['pending', 'working', 'failed'].includes(draft.status)" class="photo-actions">
        <el-button type="primary" :disabled="draft.attempts >= 3 && draft.status === 'failed'" @click="recognize">
          {{ draft.status === 'failed' ? '重试识别' : draft.status === 'working' ? '查看识别进度' : '识别此页' }}
        </el-button>
      </div>
      <el-button v-if="file && !draft && !busy" @click="upload">重新上传</el-button>
      <template v-if="draft?.status === 'ready'">
        <label>个人教材名（可选）<el-input v-model="textbook" maxlength="26" /></label>
        <div class="photo-rows">
          <article v-for="(row, index) in rows" :key="row.key" class="photo-row">
            <div class="photo-actions">
              <el-checkbox v-model="row.included">加入第 {{ index + 1 }} 条</el-checkbox>
              <el-button text type="danger" @click="rows.splice(index, 1)">删除此行</el-button>
            </div>
            <div class="fields">
              <label>英文<el-input v-model="row.english" /></label>
              <label>中文<el-input v-model="row.chinese" /></label>
              <label>音标<el-input v-model="row.phonetic" /></label>
              <label>单元<el-input v-model="row.unit" /></label>
              <label>词性<el-input v-model="row.part_of_speech" /></label>
              <label>类型
                <el-select v-model="row.entry_type" placeholder="自动判定">
                  <el-option label="自动判定" :value="null" />
                  <el-option label="单词" value="word" />
                  <el-option label="词组" value="phrase" />
                </el-select>
              </label>
            </div>
            <p v-if="row.note" class="note">{{ row.note }}</p>
          </article>
        </div>
        <div class="photo-actions">
          <el-button @click="append">补一行</el-button>
          <el-button type="primary" :disabled="!rows.some(row => row.included)" @click="confirm">确认加入</el-button>
        </div>
      </template>
      <div v-if="draft?.status === 'confirmed'" class="photo-actions">
        <p>{{ result ? `已加入 ${result.count} 条。` : '这页已确认，可继续识别下一页。' }}</p>
        <el-button v-if="group.length" type="primary" @click="learn('study')">背这一组</el-button>
        <el-button v-if="group.length" @click="learn('dictation')">开始默写</el-button>
      </div>
    </div>
  </el-dialog>
</template>

<script setup>
import { onUnmounted, ref } from 'vue'
import { ElMessageBox } from 'element-plus'
import { onboardingApi } from '@/api/onboarding'

const props = defineProps({ grade: Number, semester: Number })
const visible = defineModel({ type: Boolean, default: false })
const emit = defineEmits(['text', 'learn', 'imported'])
const file = ref(null)
const photo = ref('')
const draft = ref(null)
const rows = ref([])
const result = ref(null)
const textbook = ref('')
const group = ref([])
const busy = ref(false)
const error = ref('')
let rowId = 0

function setPhoto(next) {
  if (photo.value) URL.revokeObjectURL(photo.value)
  photo.value = next ? URL.createObjectURL(next) : ''
}

async function run(action) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    await action()
  } catch (failure) {
    error.value = failure.response?.data?.detail || '操作暂未完成，请重试或改用粘贴、文件。'
  } finally {
    busy.value = false
  }
}

function setDraft(data) {
  draft.value = data
  rows.value = data.rows.map(row => ({ ...row, key: ++rowId,
    included: Boolean(row.english && row.chinese && !row.note) }))
}

const upload = () => run(async () => {
  const { data } = await onboardingApi.uploadPhoto(file.value)
  setDraft(data)
})

async function choose(event) {
  const next = event.target.files?.[0]
  event.target.value = ''
  if (!next || busy.value) return
  if (draft.value?.status === 'ready') {
    try { await ElMessageBox.confirm('本页还有未提交的编辑。要改为上传另一页吗？', '切换照片') } catch { return }
  }
  if (next.size > 10 * 1024 * 1024) {
    error.value = '图片需小于或等于 10 MB。'
    return
  }
  file.value = next
  draft.value = null
  result.value = null
  rows.value = []
  setPhoto(next)
  await upload()
}

const recognize = () => run(async () => {
  const { data } = draft.value.status === 'working'
    ? await onboardingApi.scan(draft.value.id)
    : await onboardingApi.scanPhoto(draft.value.id)
  setDraft(data)
  if (data.status === 'failed') {
    error.value = data.attempts >= 3 ? '多次识别失败，请改用粘贴或文件。' : '本页识别失败。可重试，或改用粘贴或文件。'
  } else if (data.status === 'working') {
    error.value = '此页正在识别，请稍后点查看识别进度。'
  }
})

function append() {
  rows.value.push({ key: ++rowId, included: true, english: '', chinese: '', phonetic: '',
    unit: '', part_of_speech: '', entry_type: null, note: '' })
}

const confirm = () => run(async () => {
  const selected = rows.value.filter(row => row.included)
  if (selected.some(row => !row.english.trim() || !row.chinese.trim())) {
    error.value = '请补齐勾选词条的英文和中文，或取消勾选。'
    return
  }
  const words = selected.map(({ english, chinese, phonetic, unit, part_of_speech, entry_type }) =>
    ({ english: english.trim(), chinese: chinese.trim(), phonetic: phonetic.trim(), unit, part_of_speech, entry_type }))
  const { data } = await onboardingApi.confirmPhoto(draft.value.id, { words, grade: props.grade, semester: props.semester, textbook: textbook.value })
  result.value = data
  group.value = [...new Set([...group.value, ...data.word_ids])]
  draft.value.status = 'confirmed'
  emit('imported')
})

function learn(mode) {
  visible.value = false
  emit('learn', group.value.slice(0, 10), mode)
}

onUnmounted(() => setPhoto(null))
</script>

<style scoped>
.photo-import, .photo-rows { display: grid; gap: 10px; }
.photo-import p { margin: 0; }
.photo-actions { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.file-button { position: relative; padding: 6px 12px; border: 1px solid var(--line); border-radius: var(--r-md); cursor: pointer; }
.file-button:focus-within { outline: 2px solid var(--primary); }
.file-button input { position: absolute; inset: 0; width: 100%; opacity: 0; cursor: pointer; }
.preview-image { max-width: 100%; max-height: 360px; object-fit: contain; justify-self: center; }
.photo-rows { max-height: 46vh; overflow: auto; }
.photo-row { padding: 8px; border: 1px solid var(--line); border-radius: var(--r-md); }
.fields { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px; }
.fields label { min-width: 0; display: grid; gap: 4px; }
.note { color: var(--muted); }
</style>

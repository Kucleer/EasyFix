<template>
  <el-dialog v-model="visible" title="英语教材与单元" width="min(680px, 94vw)" :close-on-click-modal="false">
    <div v-loading="busy" class="picker">
      <p v-if="account.student" class="student">当前学生 {{ account.student.name }}</p>
      <div class="term">
        <label>年级
          <el-select v-model="grade" placeholder="请选择年级" @change="findBooks">
            <el-option v-for="item in GRADE_OPTIONS" :key="item.value" v-bind="item" />
          </el-select>
        </label>
        <label>学期
          <el-select v-model="semester" placeholder="请选择学期" @change="findBooks">
            <el-option v-for="item in SEMESTER_OPTIONS" :key="item.value" v-bind="item" />
          </el-select>
        </label>
        <el-button :disabled="!grade || !semester" :loading="busy" @click="saveTerm">保存默认学段</el-button>
      </div>
      <el-alert v-if="error" :title="error" type="warning" :closable="false" show-icon />
      <template v-if="ready && !outcome">
        <p v-if="!grade || !semester">选择年级和学期后即可查看配套教材。</p>
        <p v-else-if="!books.length">这个学段暂未收录配套词库。可以使用自己的课本词表开始学习。</p>
        <fieldset v-else class="book-list">
          <legend>选择正在使用的教材</legend>
          <label v-for="item in books" :key="item.id" class="book-option">
            <input type="radio" name="english-textbook" :checked="book?.id === item.id" @change="chooseBook(item)">
            <span>
              <strong>{{ item.title }} · {{ item.volume }}</strong>
              <small>{{ [item.publisher, item.series, item.system, item.starting_grade, item.edition].filter(Boolean).join(' · ') }}</small>
              <small>{{ item.first_unit || '暂无单元' }} · 已收录 {{ item.available_units }}/{{ item.total_units }} 个单元</small>
            </span>
          </label>
        </fieldset>
        <div v-if="book && units.length" class="unit-panel">
          <label>学校学到哪个单元了？
            <el-select v-model="currentUnit" placeholder="选择当前单元（可选）" @change="markThrough">
              <el-option v-for="unit in units" :key="unit.id" :label="unit.title" :value="unit.id" />
            </el-select>
          </label>
          <div class="actions">
            <el-button text @click="selectAll(true)">选择所有已收录单元</el-button>
            <el-button text @click="selectAll(false)">取消全选</el-button>
            <el-button text @click="saveBook">仅保存用书和进度</el-button>
          </div>
          <div class="unit-list">
            <el-checkbox v-for="unit in units" :key="unit.id" :model-value="selected.includes(unit.id)"
              :disabled="!unit.verified || !unit.entry_count" @change="toggleUnit(unit.id, $event)">
              {{ unit.title }} · {{ unit.verified ? `${unit.entry_count} 条，已加入 ${unit.joined_count}` : '未收录' }}
            </el-checkbox>
          </div>
          <el-button :disabled="!selected.length" type="primary" @click="previewImport">预览所选单元</el-button>
        </div>
        <div v-if="preview" class="confirm">
          <h3>{{ account.student?.name }} · {{ book.title }} · {{ book.volume }}</h3>
          <p>{{ units.filter(unit => selected.includes(unit.id)).map(unit => unit.title).join('、') }}</p>
          <p>{{ Object.entries(statusNames).map(([key, label]) => `${label} ${preview.counts[key] || 0}`).join(' · ') }}</p>
          <div class="review-rows">
            <div v-for="row in preview.rows" :key="row.entry_id" class="review-row">
              <div>
                <strong>{{ row.english }}</strong> {{ row.chinese }}
                <small v-if="row.focus_error">{{ row.focus_error }}</small>
                <small>{{ statusNames[row.status] }}</small>
              </div>
              <el-select v-if="['conflict','deleted'].includes(row.status)" v-model="choices[row.entry_id]"
                placeholder="请选择处理方式" aria-label="处理词条冲突" @change="requestKey = null">
                <el-option label="跳过" value="skip" />
                <el-option label="另建个人词条" value="new" />
                <el-option v-for="candidate in row.candidates" :key="candidate.id" :value="candidate.id"
                  :label="`关联 ${candidate.english} · ${candidate.chinese} · #${candidate.id}`" />
              </el-select>
              <el-checkbox v-else-if="row.status !== 'invalid'" :model-value="!!choices[row.entry_id]"
                @change="toggleRow(row, $event)">{{ row.status === 'joined' ? '加入本组练习' : '确认处理' }}</el-checkbox>
            </div>
          </div>
          <el-button type="primary" :disabled="!canConfirm" @click="confirmImport">确认导入</el-button>
        </div>
      </template>
      <template v-if="outcome">
        <p role="status">本次新增 {{ outcome.counts.new }} 条，复用 {{ outcome.counts.reused }} 条，已加入 {{ outcome.counts.joined }} 条。</p>
        <div v-if="outcome.word_ids.length" class="actions">
          <el-button type="primary" @click="learn('study')">背这一组</el-button>
          <el-button @click="learn('dictation')">开始默写</el-button>
        </div>
      </template>
    </div>
    <template #footer>
      <div class="actions footer-actions">
        <el-button :disabled="busy" @click="visible = false">{{ outcome ? '关闭' : '稍后选择' }}</el-button>
        <el-button v-if="!outcome" :disabled="busy" @click="personal">找不到教材 · 自行导入</el-button>
        <el-button v-if="outcome" :disabled="busy" @click="goHome">回首页</el-button>
      </div>
    </template>
  </el-dialog>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { onboardingApi } from '@/api/onboarding'
import { useAccountStore } from '@/stores/account'
import { useAppConfigStore } from '@/stores/appConfig'
import { useCatalogStore } from '@/stores/catalog'
import { GRADE_OPTIONS, SEMESTER_OPTIONS } from '@/components/settings/settingsModel'

const visible = defineModel({ type: Boolean, default: false })
const emit = defineEmits(['learn', 'personal', 'imported'])
const router = useRouter()
const account = useAccountStore()
const config = useAppConfigStore()
const catalog = useCatalogStore()
const grade = ref(null)
const semester = ref(null)
const subject = ref(null)
const books = ref([])
const book = ref(null)
const units = ref([])
const currentUnit = ref(null)
const selected = ref([])
const preview = ref(null)
const choices = ref({})
const requestKey = ref(null)
const outcome = ref(null)
const busy = ref(false)
const ready = ref(false)
const error = ref('')
const statusNames = { new: '新增', reuse: '复用', conflict: '需确认', joined: '已加入', deleted: '曾删除', invalid: '无效' }

const canConfirm = computed(() => preview.value?.rows.every(row =>
  !['conflict', 'deleted'].includes(row.status) || choices.value[row.entry_id]) &&
  Object.values(choices.value).some(value => value && value !== 'skip'))

async function run(action) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    await action()
  } catch (failure) {
    error.value = failure.response?.data?.detail || '操作失败，请重试。'
  } finally {
    busy.value = false
  }
}

function clearPreview() {
  preview.value = null
  choices.value = {}
  requestKey.value = null
}

async function loadBook(id) {
  const { data } = await onboardingApi.units(id)
  book.value = data.book
  units.value = data.units
}

async function listBooks() {
  books.value = []
  book.value = null
  units.value = []
  currentUnit.value = null
  selected.value = []
  clearPreview()
  if (grade.value && semester.value && subject.value) {
    const { data } = await onboardingApi.books({ subject_id: subject.value, grade: grade.value, semester: semester.value })
    books.value = data
  }
}

const findBooks = () => run(listBooks)
const saveTerm = () => run(async () => {
  await config.save({ defaultGrade: grade.value, defaultSemester: semester.value })
  ElMessage.success('默认年级和学期已保存')
})

const chooseBook = item => run(async () => {
  await onboardingApi.choose(subject.value, { book_id: item.id, unit_id: null })
  await loadBook(item.id)
  currentUnit.value = null
  selected.value = []
  clearPreview()
})

async function persistProgress() {
  await onboardingApi.choose(subject.value, { book_id: book.value.id, unit_id: currentUnit.value ?? null })
}

const saveBook = () => run(async () => {
  await persistProgress()
  ElMessage.success('已保存用书和学习进度')
})

function markThrough() {
  const progress = units.value.find(item => item.id === currentUnit.value)
  selected.value = units.value.filter(item => item.verified && item.entry_count && item.position <= progress?.position).map(item => item.id)
  clearPreview()
}

function selectAll(select) {
  selected.value = select ? units.value.filter(unit => unit.verified && unit.entry_count).map(unit => unit.id) : []
  clearPreview()
}

function toggleUnit(id, checked) {
  selected.value = checked ? [...selected.value, id] : selected.value.filter(value => value !== id)
  clearPreview()
}

function toggleRow(row, checked) {
  if (checked) choices.value[row.entry_id] = row.status
  else delete choices.value[row.entry_id]
  requestKey.value = null
}

function selection() {
  return { book_id: book.value.id, revision: book.value.revision, unit_ids: selected.value }
}

const previewImport = () => run(async () => {
  await persistProgress()
  const { data } = await onboardingApi.preview(selection())
  preview.value = data
  choices.value = Object.fromEntries(data.rows.filter(row => ['new', 'reuse', 'joined'].includes(row.status))
    .map(row => [row.entry_id, row.status]))
  requestKey.value = null
})

const confirmImport = () => run(async () => {
  requestKey.value ||= crypto.randomUUID()
  const { data } = await onboardingApi.confirm({ ...selection(), token: preview.value.token,
    request_key: requestKey.value, choices: choices.value })
  outcome.value = data
  emit('imported')
})

function learn(mode) {
  visible.value = false
  emit('learn', outcome.value.word_ids.slice(0, 10), mode)
}

function personal() {
  visible.value = false
  emit('personal', { grade: grade.value, semester: semester.value })
}

function goHome() {
  visible.value = false
  router.push('/')
}

watch(visible, open => {
  if (!open) return
  ready.value = false
  outcome.value = null
  run(async () => {
    await config.load()
    grade.value = config.defaultGrade
    semester.value = config.defaultSemester
    subject.value = (await catalog.loadSubjects()).find(item => item.name === '英语')?.id
    const current = subject.value ? (await onboardingApi.current(subject.value)).data : null
    if (current?.available && !grade.value && !semester.value) {
      grade.value = current.grade
      semester.value = current.semester
    }
    await listBooks()
    if (books.value.some(item => item.id === current?.book_id)) {
      await loadBook(current.book_id)
      currentUnit.value = units.value.some(unit => unit.id === current.unit_id) ? current.unit_id : null
      markThrough()
    }
    ready.value = true
  })
})
</script>

<style scoped>
.picker { display: grid; gap: 14px; min-height: 120px; }
.picker p, .picker h3 { margin: 0; }
.student { color: var(--muted); }
.term, .actions { display: flex; gap: 8px 12px; flex-wrap: wrap; align-items: end; }
.term label { display: grid; gap: 4px; flex: 1 1 110px; }
.book-list { display: grid; gap: 6px; padding: 8px; border: 1px solid var(--line); border-radius: var(--r-md); }
.book-option { display: flex; gap: 10px; align-items: flex-start; padding: 7px; cursor: pointer; }
small { display: block; color: var(--muted); }
.unit-panel, .confirm { display: grid; justify-items: start; gap: 10px; }
.unit-panel label .el-select { margin-left: 6px; width: min(180px, 100%); }
.unit-list, .review-rows { width: 100%; display: grid; max-height: 235px; overflow: auto; }
.review-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 8px; padding: 8px 0; border-bottom: 1px solid var(--line); }
.footer-actions { justify-content: flex-end; }
</style>

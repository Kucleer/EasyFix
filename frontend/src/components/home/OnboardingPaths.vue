<template>
  <section class="learning-guide" aria-label="学习入门">
    <div class="guide-head">
      <h2>{{ account.student?.name ? `${account.student.name}的学习起点` : '选择学习起点' }}</h2>
      <div>
        <el-button text @click="update('collapsed')">收起</el-button>
        <el-button text @click="update('dismissed')">不再显示</el-button>
      </div>
    </div>
    <div class="paths">
      <article>
        <h3>单词背诵与默写</h3>
        <p>{{ progress.has_words ? '选一组词开始背诵，准备好后直接默写。' : '选择课本单元，也可以导入手边的单词表。' }}</p>
        <el-button type="primary" @click="progress.has_words ? router.push('/words?learn=1') : (picker = true)">
          {{ progress.has_words ? '背诵和默写' : '选择英语教材' }}
        </el-button>
        <router-link to="/words?personal=1">自行导入</router-link>
      </article>
      <article>
        <h3>错题整理与复习</h3>
        <p>{{ progress.can_practice ? '用已经整理好的题目生成一份练习。' : progress.pending ? '先核对已录入的错题，再用它们出练习卷。' : '拍照或手工录入第一道错题，整理后就能出卷。' }}</p>
        <el-button type="primary" @click="router.push(questionPath)">
          {{ progress.can_practice ? '生成考点卷' : progress.pending ? '核对错题' : '录入错题' }}
        </el-button>
        <router-link v-if="questionPath !== '/upload'" to="/upload">继续录入</router-link>
      </article>
    </div>
    <TextbookPicker v-model="picker" @personal="personal" @learn="learn" />
  </section>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import TextbookPicker from '@/components/TextbookPicker.vue'
import { onboardingApi } from '@/api/onboarding'
import { useAccountStore } from '@/stores/account'

const props = defineProps({ progress: { type: Object, required: true } })
const emit = defineEmits(['update'])
const router = useRouter()
const account = useAccountStore()
const picker = ref(false)
const questionPath = computed(() => props.progress.can_practice ? '/targeted-paper' :
  props.progress.pending ? '/review' : '/upload')

async function update(state) {
  try {
    emit('update', (await onboardingApi.state(state)).data)
  } catch {
    ElMessage.error('学习指南状态未保存，请重试')
  }
}

function personal({ grade, semester }) {
  router.push({ path: '/words', query: { personal: '1', grade: grade || undefined, semester: semester || undefined } })
}

function learn(ids, mode) {
  router.push({ path: '/words', query: { group: ids.join(','), mode } })
}
</script>

<style scoped>
.learning-guide { margin-top: 16px; }
.guide-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; }
.guide-head h2 { font-size: 19px; }
.paths { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
article { padding: clamp(14px, 3vw, 28px); border-radius: var(--r-lg); background: var(--surface); box-shadow: var(--shadow-1); }
h3 { margin: 0; font-size: 18px; }
p { color: var(--muted); margin: 8px 0 16px; }
a { margin-left: 12px; color: var(--primary); }
@media (max-width: 680px) { .paths { grid-template-columns: 1fr; } }
</style>

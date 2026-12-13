<template>
  <div class="practice-sets">
    <PageHeading title="把薄弱处，练扎实" description="有针对性地练习，认真记录每一次订正。" />
    <el-card>
      <template #header>
        <div class="card-header">
          <span>练习集管理</span>
          <div class="header-actions">
            <el-link v-if="pendingGradeCount > 0" type="warning" :underline="false" @click="showPendingGrading">待批改 {{ pendingGradeCount }}</el-link>
            <el-button type="primary" @click="router.push('/targeted-paper')">出练习卷</el-button>
          </div>
        </div>
      </template>

      <!-- 筛选条件 -->
      <div class="filters">
        <el-select v-model="filters.subject_id" placeholder="选择学科" clearable @change="fetchPracticeSets" style="width: 130px">
          <el-option v-for="s in subjects" :key="s.id" :label="s.name" :value="s.id" />
        </el-select>
        <el-select v-model="filters.source_type" placeholder="类型" clearable @change="fetchPracticeSets" style="width: 120px">
          <el-option label="错题练习" value="question" />
          <el-option label="单词复习" value="word" />
          <el-option label="阅读理解" value="reading" />
        </el-select>
        <!-- 错题练习卷叫"待批改/已批改"，单词和阅读叫"未复习/已复习"，筛选时合成"没做完/做完了" -->
        <el-select v-model="filters.reviewed" placeholder="状态" clearable @change="fetchPracticeSets" style="width: 150px">
          <el-option label="待批改 / 未复习" :value="false" />
          <el-option label="已批改 / 已复习" :value="true" />
        </el-select>
        <el-date-picker
          v-model="filters.date_range"
          type="daterange"
          range-separator="至"
          start-placeholder="开始日期"
          end-placeholder="结束日期"
          value-format="YYYY-MM-DD"
          style="width: 400px"
          @change="fetchPracticeSets"
        />
      </div>

      <!-- 批量操作栏 -->
      <!-- 手机上没勾选时不占地方，勾选后浮在底部导航上方 -->
      <div v-if="!is_mobile || selectedIds.length" class="batch-actions" :class="{ 'is-floating': is_mobile }">
        <span class="selected-count">已选择 {{ selectedIds.length }} 项</span>
        <el-button v-if="is_mobile" link @click="selectedIds = []">取消</el-button>
        <el-button
          type="primary"
          size="default"
          :disabled="selectedIds.length === 0"
          @click="batchDownloadPdf"
        >
          {{ is_mobile ? '下载PDF' : '批量下载PDF' }}
        </el-button>
        <el-button
          type="danger"
          size="default"
          :disabled="selectedIds.length === 0"
          @click="batchDelete"
        >
          {{ is_mobile ? '删除' : '批量删除' }}
        </el-button>
      </div>

      <!-- 练习集列表 -->
      <!-- 手机：卡片列表（表格在窄屏只能看到名称和按钮，信息都被挤掉了） -->
      <div v-if="practiceSets.length && is_mobile" class="ps-mobile-list">
        <div
          v-for="row in practiceSets"
          :key="row.id"
          class="ps-mobile-card"
          :class="{ 'is-pending': needsGrading(row), 'is-selected': selectedIds.includes(row.id) }"
        >
          <div class="ps-mobile-top">
            <el-checkbox
              :model-value="selectedIds.includes(row.id)"
              aria-label="选择这份练习"
              @change="toggle_select(row.id)"
            />
            <div class="ps-mobile-title" @click="primary_action(row).run()">{{ row.name }}</div>
            <el-tag :type="statusTagType(row)" size="small" effect="light" round>{{ statusText(row) }}</el-tag>
          </div>
          <div class="ps-mobile-tags">
            <span>{{ row.subject_name || '未分科' }}</span>
            <span>{{ source_type_text(row) }}</span>
            <span v-if="row.kind === 'targeted'" class="tag-warn">考点卷</span>
            <span v-else-if="isQuestionSet(row)">{{ row.question_type === 'original' ? '原题' : '相似题' }}</span>
            <em class="ps-mobile-date">{{ format_short_date(row.created_at) }}</em>
          </div>
          <!-- 底部一行：左边数据，右边按钮 -->
          <div class="ps-mobile-foot">
            <div class="ps-mobile-meta">
              <span><b>{{ row.total_questions ?? 0 }}</b> 题</span>
              <span v-if="accuracy_text(row)">正确率 <b>{{ accuracy_text(row) }}</b></span>
              <span v-if="row.review_count">复习 {{ row.review_count }} 次</span>
            </div>
            <ListActions :primary="primary_action(row)" :actions="more_actions(row)" />
          </div>
        </div>
      </div>

      <el-table
        v-else-if="practiceSets.length"
        :data="practiceSets"
        row-key="id"
        @selection-change="handleSelectionChange"
        style="width: 100%"
      >
        <el-table-column type="selection" width="40" />
        <el-table-column prop="name" label="名称" min-width="300">
          <template #default="{ row }">
            <span class="ps-name">{{ row.name }}</span>
            <el-tag v-if="row.kind === 'targeted'" type="warning" :style="{ marginLeft: '8px', fontSize: '14px' }">考点卷</el-tag>
            <el-tag v-else :type="row.question_type === 'original' ? 'primary' : 'success'" :style="{ marginLeft: '8px', fontSize: '14px' }">
              {{ row.question_type === 'original' ? '原题' : '相似题' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="subject_name" label="学科" width="100" />
        <el-table-column prop="source_type" label="类型" width="100">
          <template #default="{ row }">
            {{ row.source_type === 'word' ? '单词复习' : (row.source_type === 'reading' ? '阅读理解' : '错题练习') }}
          </template>
        </el-table-column>
        <el-table-column prop="total_questions" label="题目数" width="80" align="center" />
        <el-table-column prop="review_count" label="复习次数" width="80" align="center" />
        <el-table-column prop="accuracy" label="正确率" width="80" align="center">
          <template #default="{ row }">
            <span v-if="row.source_type === 'word' && row.word_review_stats?.accuracy != null">
              {{ row.word_review_stats.accuracy }}%
            </span>
            <span v-else-if="row.accuracy != null">{{ row.accuracy }}%</span>
            <span v-else>-</span>
          </template>
        </el-table-column>
        <el-table-column prop="reviewed" label="状态" width="105" align="center">
          <template #default="{ row }">
            <el-tag :type="statusTagType(row)" :style="{ fontSize: '14px' }">
              {{ statusText(row) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="180">
          <template #default="{ row }">
            {{ formatDate(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="160" fixed="right"><template #default="{ row }"><ListActions :primary="primary_action(row)" :actions="more_actions(row)" /></template></el-table-column>
      </el-table>

      <el-empty v-else description="暂无练习集" />

      <!-- 分页 -->
      <div v-if="total > 0" class="pagination">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.limit"
          :page-sizes="[20, 50, 100, 500]"
          :total="total"
          :layout="is_mobile ? 'prev, pager, next' : 'total, sizes, prev, pager, next'"
          :small="is_mobile"
          @change="fetchPracticeSets"
        />
      </div>
    </el-card>

    <!-- 批改弹窗 -->
    <el-dialog v-model="gradingDialogVisible" title="批改练习集" width="900px" destroy-on-close>
      <!-- 进度头部 -->
      <div class="grading-header">
        <div class="grading-header-left">
          <div class="grading-title">批改进度</div>
          <div class="grading-progress-text">
            <span class="text-green-600 font-bold">{{ gradedCount }}</span> / {{ currentPsQuestions.length }} 已批改
          </div>
        </div>
        <div class="grading-header-right">
          <div class="accuracy-display">
            <span class="accuracy-value">{{ getGradingAccuracy() }}%</span>
            <span class="accuracy-label">正确率</span>
          </div>
        </div>
      </div>

      <!-- 进度条 -->
      <div class="grading-progress-bar">
        <div class="progress-bar">
          <div class="progress-fill" :style="{ width: (gradedCount / currentPsQuestions.length * 100) + '%' }"></div>
        </div>
        <div class="grading-stats">
          <span class="stat-correct">✓ 正确 {{ correctCount }}</span>
          <span class="stat-wrong">✗ 错误 {{ wrongCount }}</span>
          <span class="stat-pending">○ 待批改 {{ currentPsQuestions.length - gradedCount }}</span>
        </div>
      </div>

      <!-- 题目列表 -->
      <div class="grading-question-list">
        <div
          v-for="(question, index) in currentPsQuestions"
          :key="question.question_id"
          :class="['question-row', getQuestionRowClass(question.question_id)]"
        >
          <div class="question-number">{{ index + 1 }}</div>
          <div class="question-content">
            <div class="question-text">
              <template v-if="question.original_question_text"><MathText :text="question.original_question_text" /></template>
              <template v-else-if="question.original_image">
                <el-image
                  :src="'/uploads/' + question.original_image"
                  fit="contain"
                  style="max-width: 60px; max-height: 60px; cursor: pointer;"
                  @click="previewImage(question.original_image)"
                />
              </template>
              <template v-else><span class="text-gray-400">无题目内容</span></template>
            </div>
            <div class="question-answer">
              <span class="answer-label">答案：</span>
              <span class="answer-badge readable-answer"><MathText :text="question.original_answer || '-'" /></span>
            </div>
          </div>
          <div class="question-actions">
            <button
              :class="['btn-correct', { active: gradingResults[question.question_id] === true }]"
              @click="handleQuestionGrading(question.question_id, true)"
            >✓ 正确</button>
            <button
              :class="['btn-wrong', { active: gradingResults[question.question_id] === false }]"
              @click="handleQuestionGrading(question.question_id, false)"
            >✗ 错误</button>
            <el-button type="primary" @click="showQuestionDetail(question)">查看原题</el-button>
          </div>
        </div>
      </div>

      <template #footer>
        <div class="grading-footer">
          <div class="footer-stats">
            <span class="text-green-600 font-bold">{{ correctCount }}</span> 正确,
            <span class="text-red-600 font-bold">{{ wrongCount }}</span> 错误
          </div>
          <div class="footer-buttons">
            <el-button @click="gradingDialogVisible = false">返回</el-button>
            <el-button
              type="primary"
              @click="submitGrading"
              :disabled="gradedCount < currentPsQuestions.length"
            >提交批改结果</el-button>
          </div>
        </div>
      </template>
    </el-dialog>

    <!-- 查看原题弹层（二合一） -->
    <el-dialog v-model="gradingDetailDialogVisible" :title="isEditingGradingQuestion ? '编辑原题' : '查看原题'" width="800px" destroy-on-close>
      <!-- 查看模式 -->
      <div v-if="gradingQuestionDetail && !isEditingGradingQuestion" class="question-detail-content">
        <el-row :gutter="20">
          <el-col :span="12">
            <div class="detail-block">
              <div class="detail-label">原题</div>
              <div class="detail-value">
                <p v-if="gradingQuestionDetail.original_question_text"><MathText :text="gradingQuestionDetail.original_question_text" /></p>
                <el-image
                  v-if="gradingQuestionDetail.original_image"
                  :src="'/uploads/' + gradingQuestionDetail.original_image"
                  fit="contain"
                  style="max-width: 100%; max-height: 200px;"
                  :preview-src-list="['/uploads/' + gradingQuestionDetail.original_image]"
                />
                <span v-if="!gradingQuestionDetail.original_question_text && !gradingQuestionDetail.original_image" class="text-gray-400">无</span>
              </div>
            </div>
          </el-col>
          <el-col :span="12">
            <div class="detail-block">
              <div class="detail-label">答案</div>
              <div class="detail-value answer-value readable-answer">
                <MathText :text="gradingQuestionDetail.original_answer || '-'" />
              </div>
            </div>
            <!-- 阅读理解选项 -->
            <div v-if="gradingQuestionDetail.is_reading_question" class="detail-block mt-4">
              <div class="detail-label">选项</div>
              <div class="detail-value reading-options">
                <div class="option-row">{{ formatOption('A', gradingQuestionDetail.option_a) }}</div>
                <div class="option-row">{{ formatOption('B', gradingQuestionDetail.option_b) }}</div>
                <div class="option-row">{{ formatOption('C', gradingQuestionDetail.option_c) }}</div>
                <div class="option-row">{{ formatOption('D', gradingQuestionDetail.option_d) }}</div>
              </div>
            </div>
          </el-col>
        </el-row>
        <div class="detail-meta">
          <span>题目ID: {{ gradingQuestionDetail.question_id }}</span>
          <div v-if="gradingQuestionDetail.knowledge_points?.length" class="grading-knowledge">
            <KnowledgeTag v-for="point in gradingQuestionDetail.knowledge_points" :key="point.id" :point="point" :primary="point.is_primary" :subject-id="gradingQuestionDetail.subject_id" show-path />
          </div>
          <span v-else-if="gradingQuestionDetail.legacy_knowledge_point" class="legacy-knowledge">原标签：{{ gradingQuestionDetail.legacy_knowledge_point }}</span>
          <span v-else-if="currentReviewPs?.source_type === 'question'" class="text-muted">未分类</span>
        </div>
      </div>

      <!-- 编辑模式 -->
      <div v-if="gradingQuestionDetail && isEditingGradingQuestion" class="question-edit-content">
        <el-form :model="gradingQuestionEditForm" label-width="80px">
          <el-form-item label="题目内容">
            <MathEditor v-model="gradingQuestionEditForm.original_question_text" :rows="3" placeholder="请输入题目内容" />
          </el-form-item>
          <el-form-item label="题目图片">
            <div v-if="gradingQuestionDetail.original_image" class="mb-2">
              <el-image
                :src="'/uploads/' + gradingQuestionDetail.original_image"
                fit="contain"
                style="max-width: 200px; max-height: 150px;"
              />
            </div>
            <el-input v-model="gradingQuestionEditForm.original_image" placeholder="图片路径（可选）" />
          </el-form-item>
          <el-form-item label="答案">
            <MathEditor v-model="gradingQuestionEditForm.original_answer" :rows="3" placeholder="请输入答案" />
          </el-form-item>
          <el-form-item v-if="currentReviewPs?.source_type === 'question'" label="知识点">
            <KnowledgePointPicker
              v-model="gradingQuestionEditForm.knowledge_point_ids"
              v-model:primary-id="gradingQuestionEditForm.primary_knowledge_point_id"
              :subject-id="gradingQuestionDetail.subject_id || currentReviewPs?.subject_id"
            />
          </el-form-item>
          <el-form-item label="难度">
            <el-rate v-model="gradingQuestionEditForm.difficulty" :max="5" show-text :texts="['1星', '2星', '3星', '4星', '5星']" />
          </el-form-item>
        </el-form>
      </div>

      <template #footer>
        <el-button @click="gradingDetailDialogVisible = false">关闭</el-button>
        <template v-if="!isEditingGradingQuestion">
          <el-button type="primary" @click="startEditGradingQuestion">编辑此题</el-button>
        </template>
        <template v-else>
          <el-button @click="cancelEditGradingQuestion">取消</el-button>
          <el-button type="success" @click="saveGradingQuestion" :loading="gradingEditLoading">保存</el-button>
        </template>
      </template>
    </el-dialog>

    <!-- 复习完成上传图片弹窗 -->
    <el-dialog v-model="uploadDialogVisible" title="上传复习完成图片" width="600px" destroy-on-close>
      <div class="upload-tips">请上传复习完成的图片（可上传多张）</div>
      <el-upload
        ref="uploadRef"
        :auto-upload="false"
        :multiple="true"
        :limit="9"
        accept="image/*"
        list-type="picture-card"
        :on-change="handleImageChange"
        :on-remove="handleImageRemove"
        :file-list="reviewImages"
      >
        <el-icon><Plus /></el-icon>
      </el-upload>
      <template #footer>
        <el-button @click="uploadDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmMarkReviewed" :loading="uploadLoading">确认</el-button>
      </template>
    </el-dialog>

    <!-- 练习集详情弹窗 -->
    <el-dialog v-model="detailDialogVisible" :title="detailData.name || '练习集详情'" width="1200px" class="practice-detail-dialog" @opened="onDetailDialogOpened">
      <el-tabs v-model="detailActiveTab">
        <!-- 详情页 -->
        <el-tab-pane label="详情" name="detail">
          <div class="detail-info">
            <div class="detail-card">
              <div class="card-header-gray">基本信息</div>
              <div class="card-content">
                <el-descriptions :column="2" border size="small">
                  <el-descriptions-item label="名称">{{ detailData.name }}</el-descriptions-item>
                  <el-descriptions-item label="学科">{{ detailData.subject_name }}</el-descriptions-item>
                  <el-descriptions-item label="类型">{{ detailData.source_type === 'word' ? '单词复习' : (detailData.source_type === 'reading' ? '阅读理解' : '错题练习') }}</el-descriptions-item>
                  <el-descriptions-item label="题目数">{{ detailData.total_questions }}</el-descriptions-item>
                  <el-descriptions-item label="复习次数">{{ detailData.review_count }}</el-descriptions-item>
                  <el-descriptions-item label="备注" :span="2">{{ detailData.notes || '无' }}</el-descriptions-item>
                </el-descriptions>
              </div>
            </div>

            <!-- 单词复习统计 -->
            <div v-if="detailData.source_type === 'word' && detailData.word_review_stats" class="word-stats">
              <div class="detail-card">
                <div class="card-header-green">单词复习统计</div>
                <div class="card-content">
                  <el-descriptions :column="4" border size="small">
                    <el-descriptions-item label="复习类型">{{ getReviewTypeLabel(detailData.word_review_stats.review_type) }}</el-descriptions-item>
                    <el-descriptions-item label="总单词数">{{ detailData.word_review_stats.total_count }}</el-descriptions-item>
                    <el-descriptions-item label="正确数">{{ detailData.word_review_stats.correct_count }}</el-descriptions-item>
                    <el-descriptions-item label="准确率">{{ detailData.word_review_stats.accuracy }}%</el-descriptions-item>
                  </el-descriptions>
                </div>
              </div>
            </div>

            <!-- 错题练习集复习图片 -->
            <div v-if="detailData.source_type !== 'word'" class="review-images">
              <div class="detail-card">
                <div class="card-header-orange"><span>复习完成图片</span>
                  <div>
                    <template v-if="!isEditingImages">
                      <el-button type="primary" size="small" @click="startEditImages">编辑图片</el-button>
                    </template>
                    <template v-else>
                      <el-button type="primary" size="small" @click="saveEditImages" :loading="imageEditLoading">保存</el-button>
                      <el-button size="small" @click="cancelEditImages">取消</el-button>
                    </template>
                  </div>
                </div>
                <div class="card-content">
                  <div v-if="!isEditingImages" class="image-grid">
                    <template v-if="detailData.review_images && detailData.review_images.length > 0">
                      <div v-for="(img, idx) in detailData.review_images" :key="idx" class="image-item">
                        <el-image
                          :src="'/uploads/' + img"
                          :preview-src-list="detailData.review_images.map(i => '/uploads/' + i)"
                          fit="cover"
                          style="width: 120px; height: 120px; border-radius: 8px; cursor: pointer;"
                        />
                      </div>
                    </template>
                    <el-empty v-else description="暂无复习图片" :image-size="60" />
                  </div>
                  <!-- 编辑模式 -->
                  <div v-else class="image-edit-grid">
                    <el-upload
                      ref="imageEditUploadRef"
                      :auto-upload="false"
                      :multiple="true"
                      :limit="9"
                      accept="image/*"
                      list-type="picture-card"
                      :on-change="handleEditImageChange"
                      :on-remove="handleEditImageRemove"
                      :file-list="editImagesFileList"
                    >
                      <el-icon><Plus /></el-icon>
                    </el-upload>
                  </div>
                </div>
              </div>
            </div>

            <!-- 错题练习集题目列表 -->
            <div v-if="detailData.source_type !== 'word' && detailData.questions && detailData.questions.length > 0" class="question-list-section">
              <div class="detail-card">
                <div class="card-header-blue">题目列表</div>
                <div class="card-content">
                  <div class="question-cards">
                    <div
                      v-for="(row, idx) in detailData.questions"
                      :key="row.id"
                      :class="['question-card', row.is_correct === true ? 'card-correct' : row.is_correct === false ? 'card-wrong' : 'card-pending', { 'math-question': hasMathFormula(row.original_question_text) }]"
                    >
                      <div class="card-header-small">
                        <span class="card-index">{{ idx + 1 }}</span>
                        <el-tag :type="row.is_correct === true ? 'success' : row.is_correct === false ? 'danger' : 'info'" size="small">
                          {{ row.is_correct === true ? '正确' : row.is_correct === false ? '错误' : '未批改' }}
                        </el-tag>
                      </div>
                      <div class="card-body">
                        <div class="question-info">
                          <div class="info-row">
                            <span class="label">原题：</span>
                            <span class="value"><MathText :text="row.original_question_text || '无'" /></span>
                          </div>
                          <!-- 阅读理解选项 -->
                          <div v-if="row.is_reading_question" class="reading-options">
                            <div class="option-row">{{ formatOption('A', row.option_a) }}</div>
                            <div class="option-row">{{ formatOption('B', row.option_b) }}</div>
                            <div class="option-row">{{ formatOption('C', row.option_c) }}</div>
                            <div class="option-row">{{ formatOption('D', row.option_d) }}</div>
                          </div>
                          <div class="info-row">
                            <span class="label">答案：</span>
                            <span class="value answer readable-answer"><MathText :text="row.original_answer || '-'" /></span>
                          </div>
                          <div v-if="row.explanation" class="info-row">
                            <span class="label">解析：</span>
                            <span class="value explanation"><MathText :text="row.explanation" /></span>
                          </div>
                        </div>
                        <div v-if="row.original_image" class="question-image">
                          <el-image
                            :src="'/uploads/' + row.original_image"
                            fit="contain"
                            style="width: 60px; height: 60px; cursor: pointer;"
                            @click="previewImage(row.original_image)"
                          />
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </el-tab-pane>

        <!-- 单词练习页（仅单词复习类型显示）：错题优先的紧凑结果 -->
        <el-tab-pane v-if="detailData.source_type === 'word'" label="单词练习" name="words">
          <div class="word-practice-v2">
            <WordResultList :items="detailData.questions || []">
              <template #header>
                <!-- 摘要行：大号正确率 + 概况 + 操作按钮 -->
                <div class="wr-summary">
                  <div class="wr-summary-main">
                    <span class="wr-accuracy">{{ wordAccuracy }}%</span>
                    <span class="wr-meta">
                      {{ wordCorrectCount }} / {{ wordTotalCount }} 正确 ·
                      {{ getReviewTypeLabel(detailData.word_review_stats?.review_type) }} ·
                      用时 {{ formatDuration(detailData.word_review_stats?.duration || 0) }}
                    </span>
                  </div>
                  <div v-if="wordWrongIds.length" class="wr-actions">
                    <el-button @click="printWrongWords">打印错词</el-button>
                    <el-button type="primary" @click="retrainWrongWords">
                      重练 {{ wordWrongIds.length }} 个错词
                    </el-button>
                  </div>
                </div>
                <!-- 细比例条：正确占比 -->
                <div class="wr-bar">
                  <div class="wr-bar-fill" :style="{ width: wordAccuracy + '%' }"></div>
                </div>
              </template>
            </WordResultList>
          </div>
        </el-tab-pane>

        <!-- 编辑页 -->
        <el-tab-pane label="编辑" name="edit">
          <el-form :model="detailForm" label-width="80px">
            <el-form-item label="名称">
              <el-input v-model="detailForm.name" placeholder="请输入练习集名称" />
            </el-form-item>
            <el-form-item label="备注">
              <el-input v-model="detailForm.notes" type="textarea" :rows="4" placeholder="请输入备注" />
            </el-form-item>
          </el-form>
          <div style="text-align: right;">
            <el-button type="primary" @click="saveDetail" :loading="detailLoading">保存</el-button>
          </div>
        </el-tab-pane>
      </el-tabs>
    </el-dialog>
    <el-dialog v-model="pdfOptionsVisible" title="生成练习卷 PDF" width="min(90vw, 420px)"
      :close-on-click-modal="false" :before-close="closePdfOptions">
      <el-checkbox v-model="includePdfAnswers" :disabled="pdfOptionsBusy">PDF 包含答案与解析</el-checkbox>
      <template #footer>
        <el-button :disabled="pdfOptionsBusy" @click="pdfOptionsVisible = false">取消</el-button>
        <el-button type="primary" :loading="pdfOptionsBusy" @click="submitPdfOptions">生成 PDF</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { useCatalogStore } from '@/stores/catalog'
import PageHeading from '@/components/PageHeading.vue'
import MathText from '@/components/MathText.vue'
import MathEditor from '@/components/MathEditor.vue'
import KnowledgePointPicker from '@/components/KnowledgePointPicker.vue'
import WordResultList from '@/components/WordResultList.vue'
import { ref, reactive, computed, onMounted, nextTick } from 'vue'
import { use_is_mobile } from '@/composables/useIsMobile'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage, ElMessageBox, ElLoading } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import { questionApi } from '@/api/question'
import { practiceApi } from '@/api/practice'
import { uploadApi } from '@/api/upload'
import { wordApi } from '@/api/word'
import { targetedApi } from '@/api/targeted'
import { resumeLink } from '@/composables/targetedPaper'

const router = useRouter()
const route = useRoute()

const hasMathFormula = (text = '') => ['\\(', '\\[', '$$'].some(boundary => (text || '').includes(boundary))

const practiceSets = ref([])
const subjects = ref([])
const total = ref(0)
const selectedIds = ref([])
const filters = reactive({
  subject_id: null,
  source_type: null,
  reviewed: null,
  date_range: null,
})
const pagination = reactive({
  page: 1,
  limit: 1000,
})

// 复习完成上传相关
const uploadDialogVisible = ref(false)
const uploadLoading = ref(false)
const reviewImages = ref([])
const currentReviewPs = ref(null)
const uploadRef = ref()

// 详情弹窗相关
const detailDialogVisible = ref(false)
const detailActiveTab = ref('detail')
const detailData = ref({})
const detailLoading = ref(false)
const detailForm = reactive({
  name: '',
  notes: ''
})

// 图片编辑相关
const isEditingImages = ref(false)
const imageEditLoading = ref(false)
const editImagesFileList = ref([])
const editImagesUploaded = ref([])
const imageEditUploadRef = ref()


const fetchPracticeSets = async () => {
  try {
    const params = {
      skip: (pagination.page - 1) * pagination.limit,
      limit: pagination.limit,
      subject_id: filters.subject_id,
      source_type: filters.source_type,
      reviewed: filters.reviewed,
    }
    if (filters.date_range && filters.date_range.length === 2) {
      params.start_date = filters.date_range[0]
      params.end_date = filters.date_range[1]
    }
    const { data } = await practiceApi.list(params)
    practiceSets.value = data.items
    total.value = data.total
  } catch (error) {
    ElMessage.error('获取练习集列表失败')
  }
}

const fetchSubjects = async () => {
  try {
    subjects.value = [...await useCatalogStore().loadSubjects()]
  } catch (error) {
    console.error('获取学科失败:', error)
  }
}

const handleSelectionChange = (selection) => {
  selectedIds.value = selection.map(row => row.id)
}

const generatingPdfIds = ref([])
const pdfOptionsVisible = ref(false)
const pdfPractice = ref(null)
const includePdfAnswers = ref(false)
const pdfOptionsBusy = computed(() => generatingPdfIds.value.includes(pdfPractice.value?.id))

function closePdfOptions(done) {
  if (!pdfOptionsBusy.value) done()
}

async function submitPdfOptions() {
  if (await generatePdf(pdfPractice.value, includePdfAnswers.value)) pdfOptionsVisible.value = false
}

const openPdfOptions = (ps) => {
  // 没批改的考点卷回出卷页生成：那里会先把没准备好的相似题准备完，再生成 PDF
  const link = resumeLink(ps)
  if (link) {
    router.push(link)
    return
  }
  if (!isQuestionSet(ps)) {
    generatePdf(ps)
    return
  }
  pdfPractice.value = ps
  includePdfAnswers.value = ps.kind === 'targeted'
  pdfOptionsVisible.value = true
}

const generatePdf = async (ps, includeAnswers) => {
  if (generatingPdfIds.value.includes(ps.id)) return
  generatingPdfIds.value.push(ps.id)
  try {
    const { data } = await practiceApi.generatePdf(ps.id, includeAnswers)
    ps.pdf_path = data.pdf_url.replace('/uploads/', '')
    ElMessage.success('PDF已生成，可点击下载')
    return true
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || 'PDF生成失败，请稍后重试')
  } finally {
    generatingPdfIds.value = generatingPdfIds.value.filter(id => id !== ps.id)
  }
}

const downloadPdf = (ps) => {
  if (ps.pdf_path) {
    window.open(`/uploads/${ps.pdf_path}`, '_blank')
  }
}

// 错题练习集（考点卷和手动组的卷子）：单词、阅读以外的都是
const isQuestionSet = (ps) => !['word', 'reading'].includes(ps.source_type)

/** 状态文字：错题练习卷是家长批改的，叫"待批改/已批改"；单词、阅读叫"未复习/已复习"。 */
const statusText = (ps) => {
  if (isQuestionSet(ps)) return ps.reviewed ? '已批改' : '待批改'
  return ps.reviewed ? '已复习' : '未复习'
}

/** 状态标签颜色：做完是绿色，待批改是橙色（要家长动手），未复习是灰色。 */
const statusTagType = (ps) => {
  if (ps.reviewed) return 'success'
  return isQuestionSet(ps) ? 'warning' : 'info'
}

/** 这份是不是还没批改的错题练习卷。 */
const needsGrading = (ps) => isQuestionSet(ps) && !ps.reviewed

/** 类型文字：单词复习 / 阅读理解 / 错题练习。 */
const source_type_text = (ps) => {
  if (ps.source_type === 'word') return '单词复习'
  if (ps.source_type === 'reading') return '阅读理解'
  return '错题练习'
}

/** 正确率文字，没有数据时返回空字符串（卡片上就不显示这一项）。 */
const accuracy_text = (ps) => {
  if (ps.source_type === 'word' && ps.word_review_stats?.accuracy != null) return `${ps.word_review_stats.accuracy}%`
  if (ps.accuracy != null) return `${ps.accuracy}%`
  return ''
}

/** 列表里的主按钮：待批改的卷子是"批改"，其余是"查看"。表格和手机卡片共用。 */
const primary_action = (ps) => needsGrading(ps)
  ? { label: '批改', run: () => markReviewed(ps) }
  : { label: '查看', run: () => showDetail(ps) }

/** "更多"下拉里的操作：查看、PDF、批改、删除。表格和手机卡片共用。 */
const more_actions = (ps) => {
  const items = []
  if (needsGrading(ps)) items.push({ label: '查看', run: () => showDetail(ps) })
  // PDF：有就下载；单词复习没有 PDF；正在生成时禁用
  const generating = generatingPdfIds.value.includes(ps.id)
  items.push({
    label: ps.pdf_path ? '下载 PDF' : (ps.source_type === 'word' ? '暂无 PDF' : (generating ? '生成中…' : '生成 PDF')),
    disabled: !ps.pdf_path && (ps.source_type === 'word' || generating),
    run: () => ps.pdf_path ? downloadPdf(ps) : openPdfOptions(ps),
  })
  if (ps.pdf_path && isQuestionSet(ps)) {
    items.push({ label: '重新生成 PDF', disabled: generating, run: () => openPdfOptions(ps) })
  }
  if (!needsGrading(ps)) {
    items.push({
      label: isQuestionSet(ps) && ps.reviewed ? '改批改' : '批改',
      disabled: !isQuestionSet(ps) && ps.reviewed,
      run: () => markReviewed(ps),
    })
  }
  items.push({ label: '删除', danger: true, run: () => deletePracticeSet(ps) })
  return items
}

/** 手机卡片上的勾选：没选中就选上，选中了就取消。 */
const toggle_select = (id) => {
  selectedIds.value = selectedIds.value.includes(id)
    ? selectedIds.value.filter(x => x !== id)
    : [...selectedIds.value, id]
}

/** 手机卡片上的短日期，例如 11/14 16:20。 */
const format_short_date = (dateStr) => {
  if (!dateStr) return ''
  const d = new Date(dateStr)
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getMonth() + 1}/${d.getDate()} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

// 是否手机宽度：手机用卡片列表，电脑用表格
const is_mobile = use_is_mobile()

/** 只看待批改的卷子：类型选错题练习、状态选没做完。 */
const showPendingGrading = () => {
  filters.source_type = 'question'
  filters.reviewed = false
  pagination.page = 1
  fetchPracticeSets()
}

const markReviewed = async (ps) => {
  // 所有错题练习集都在批改页里批改（电脑、手机共用），已批改的也能重新进去改；
  // 旧的批改弹窗只留给阅读练习
  if (isQuestionSet(ps)) {
    router.push(`/grade/${ps.id}`)
    return
  }
  currentReviewPs.value = ps

  // 单词练习集直接标记已复习
  if (ps.source_type === 'word') {
    try {
      await practiceApi.markReviewed(ps.id)
      ElMessage.success('已标记为复习')
      fetchPracticeSets()
    } catch (error) {
      ElMessage.error('操作失败')
    }
    return
  }

  // 只有阅读练习集会走到这里的批改弹窗（错题练习集已在前面直接跳到 /grade/:id）
  gradingDialogVisible.value = true
  initGrading(ps)
}

// ============ 批改相关 ============
const gradingDialogVisible = ref(false)
const gradingResults = ref({}) // { questionId: true/false }
const currentPsQuestions = ref([])

// 计算属性
const gradedCount = computed(() => Object.keys(gradingResults.value).length)
const correctCount = computed(() => Object.values(gradingResults.value).filter(v => v === true).length)
const wrongCount = computed(() => Object.values(gradingResults.value).filter(v => v === false).length)

const gradingDetailDialogVisible = ref(false)
const gradingQuestionDetail = ref(null)
const isEditingGradingQuestion = ref(false)
const gradingEditLoading = ref(false)
const gradingQuestionEditForm = reactive({
  original_question_text: '',
  original_image: '',
  original_answer: '',
  knowledge_point_ids: [],
  primary_knowledge_point_id: null,
  knowledge_revision: 0,
  difficulty: 3
})

const showQuestionDetail = (question) => {
  gradingQuestionDetail.value = question
  isEditingGradingQuestion.value = false
  gradingDetailDialogVisible.value = true
}

const startEditGradingQuestion = () => {
  // 填充编辑表单
  gradingQuestionEditForm.original_question_text = gradingQuestionDetail.value.original_question_text || ''
  gradingQuestionEditForm.original_image = gradingQuestionDetail.value.original_image || ''
  gradingQuestionEditForm.original_answer = gradingQuestionDetail.value.original_answer || ''
  const points = gradingQuestionDetail.value.knowledge_points || []
  gradingQuestionEditForm.knowledge_point_ids = points.map(point => point.id)
  gradingQuestionEditForm.primary_knowledge_point_id = points.find(point => point.is_primary)?.id ?? null
  gradingQuestionEditForm.knowledge_revision = gradingQuestionDetail.value.knowledge_revision || 0
  gradingQuestionEditForm.difficulty = gradingQuestionDetail.value.difficulty || 3
  isEditingGradingQuestion.value = true
}

const cancelEditGradingQuestion = () => {
  isEditingGradingQuestion.value = false
}

const saveGradingQuestion = async () => {
  if (gradingQuestionEditForm.knowledge_point_ids.length && !gradingQuestionEditForm.primary_knowledge_point_id) {
    ElMessage.warning('请为所选知识点指定主考点')
    return
  }
  gradingEditLoading.value = true
  try {
    const { data } = await questionApi.update(gradingQuestionDetail.value.question_id, {
      parsed_question: gradingQuestionEditForm.original_question_text,
      original_image: gradingQuestionEditForm.original_image,
      answer: gradingQuestionEditForm.original_answer,
      knowledge_point_ids: gradingQuestionEditForm.knowledge_point_ids,
      primary_knowledge_point_id: gradingQuestionEditForm.primary_knowledge_point_id,
      knowledge_revision: gradingQuestionEditForm.knowledge_revision,
      difficulty: gradingQuestionEditForm.difficulty
    })
    ElMessage.success('保存成功')
    isEditingGradingQuestion.value = false
    // 使用服务端响应刷新本地条目，不合并表单，避免旧分类残留。
    const idx = currentPsQuestions.value.findIndex(q => q.question_id === gradingQuestionDetail.value.question_id)
    if (idx !== -1) {
      const text = data.parsed_question || data.original_text || ''
      currentPsQuestions.value[idx] = {
        ...currentPsQuestions.value[idx],
        question_text: text,
        original_question_text: text,
        original_answer: data.answer || '',
        answer: data.answer || '',
        original_image: data.original_image || '',
        knowledge_points: data.knowledge_points || [],
        knowledge_point: data.knowledge_point || null,
        legacy_knowledge_point: data.legacy_knowledge_point || null,
        knowledge_revision: data.knowledge_revision || 0,
        difficulty: data.difficulty || 3,
      }
      gradingQuestionDetail.value = currentPsQuestions.value[idx]
    }
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '保存失败')
  } finally {
    gradingEditLoading.value = false
  }
}

const initGrading = async (ps) => {
  // 获取练习集详情（含题目）
  try {
    const { data } = await practiceApi.detail(ps.id)
    currentPsQuestions.value = data.questions || []
    gradingResults.value = {}
  } catch (error) {
    ElMessage.error('获取练习集详情失败')
    gradingDialogVisible.value = false
  }
}

const handleQuestionGrading = (questionId, isCorrect) => {
  gradingResults.value[questionId] = isCorrect
  // 移除自动前进逻辑，支持跳序批改
}

const getQuestionRowClass = (questionId) => {
  if (gradingResults.value[questionId] === true) return 'graded-correct'
  if (gradingResults.value[questionId] === false) return 'graded-wrong'
  return 'graded-pending'
}

const getGradingAccuracy = () => {
  const total = currentPsQuestions.value.length
  if (total === 0) return 0
  const correct = Object.values(gradingResults.value).filter(v => v === true).length
  return Math.round(correct / total * 100)
}

const submitGrading = async () => {
  // 构建批改结果
  const questionResults = Object.entries(gradingResults.value).map(([question_id, is_correct]) => ({
    question_id: parseInt(question_id),
    is_correct
  }))

  // 先提交批改
  try {
    await practiceApi.markReviewed(currentReviewPs.value.id, { question_results: questionResults })
    ElMessage.success('批改完成')
    gradingDialogVisible.value = false

    // 如果有图片，进入图片上传；否则完成
    if (reviewImages.value.length > 0) {
      uploadDialogVisible.value = true
    } else {
      fetchPracticeSets()
    }
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '批改提交失败')
  }
}

const handleImageChange = (file, fileList) => {
  reviewImages.value = fileList
}

const handleImageRemove = (file, fileList) => {
  reviewImages.value = fileList
}

const confirmMarkReviewed = async () => {
  if (!currentReviewPs.value) return

  try {
    uploadLoading.value = true

    // 如果有图片，先上传（使用普通附件上传接口）
    let imagePaths = []
    if (reviewImages.value.length > 0) {
      // 使用批量附件上传接口
      const { data: uploadData } = await uploadApi.uploadImages(reviewImages.value.map(file => file.raw))
      if (uploadData.images) {
        // 只提取图片路径
        imagePaths = uploadData.images
          .filter(img => img.success)
          .map(img => img.image_path)
      }
    }

    // 更新练习集图片（不重复标记已复习）
    await practiceApi.updateReviewImages(currentReviewPs.value.id, imagePaths)

    uploadDialogVisible.value = false

    // 显示完成庆祝
    await ElMessageBox.alert(
      '<div style="text-align: center;">' +
      '<div style="font-size: 80px; margin-bottom: 10px;">🎉</div>' +
      '<div style="font-size: 24px; font-weight: bold; color: #67c23a;">复习完成！</div>' +
      '<div style="font-size: 16px; color: #909399; margin-top: 10px;">继续保持，下次会更棒！</div>' +
      '</div>',
      '恭喜',
      {
        confirmButtonText: '确定',
        dangerouslyUseHTMLString: true,
      }
    )

    fetchPracticeSets()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('操作失败')
    }
  } finally {
    uploadLoading.value = false
  }
}

// 查看详情
const showDetail = async (ps) => {
  // 没批改的考点卷回出卷页查看（可接着准备相似题、换相似题、生成 PDF）；已批改的照旧用详情弹窗
  const link = resumeLink(ps)
  if (link) {
    router.push(link)
    return
  }
  try {
    const { data } = await practiceApi.detail(ps.id)
    detailData.value = data
    detailForm.name = data.name
    detailForm.notes = data.notes || ''
    detailDialogVisible.value = true
  } catch (error) {
    ElMessage.error('获取详情失败')
  }
}

// 弹窗打开后确保详情tab选中
const onDetailDialogOpened = async () => {
  await nextTick()
  detailActiveTab.value = 'detail'
}

// 保存详情
const saveDetail = async () => {
  try {
    detailLoading.value = true
    await practiceApi.update(detailData.value.id, {
      name: detailForm.name,
      notes: detailForm.notes,
    })
    ElMessage.success('保存成功')
    detailDialogVisible.value = false
    fetchPracticeSets()
  } catch (error) {
    ElMessage.error('保存失败')
  } finally {
    detailLoading.value = false
  }
}

// 格式化选项（带字母前缀，避免重复）
const formatOption = (letter, text) => {
  if (!text) return ''
  text = text.trim()
  // 去除已有的选项前缀（A. B. C. D. / A、B、C、D、 / (A) / A) 等各种格式）
  text = text.replace(/^[A-Da-d]\s*[.、．]\s*/, '')
  text = text.replace(/^\([A-Da-d]\)\s*/, '')
  text = text.replace(/^[A-Da-d]\)\s*/, '')
  return letter + '. ' + text
}

// 格式化时长
const formatDuration = (seconds) => {
  if (!seconds && seconds !== 0) return '-'
  if (seconds === 0) return '0秒'
  const mins = Math.floor(seconds / 60)
  const secs = seconds % 60
  return `${mins}分${secs}秒`
}

// 获取复习类型标签
const getReviewTypeLabel = (type) => {
  const labels = { 1: '默写英文', 2: '选择中文', 3: '听力' }
  return labels[type] || '默写英文'
}

// 单词练习结果的汇总（基于逐词明细，保证与下方错题列表一致）
const wordItems = computed(() => detailData.value?.questions || [])
const wordTotalCount = computed(() => wordItems.value.length)
const wordCorrectCount = computed(() => wordItems.value.filter(q => q.is_correct).length)
const wordAccuracy = computed(() =>
  wordTotalCount.value ? Math.round(wordCorrectCount.value / wordTotalCount.value * 100) : 0
)
// 写错单词的 id（用于重练与打印错词）
const wordWrongIds = computed(() =>
  wordItems.value.filter(q => !q.is_correct).map(q => q.question_id).filter(id => id != null)
)

// 重练错词：带着错词 id 跳到单词本的复习
const retrainWrongWords = () => {
  if (!wordWrongIds.value.length) return
  router.push({ path: '/words', query: { review_ids: wordWrongIds.value.join(',') } })
}

// 打印错词：调用打印接口生成只含错词的默写试卷并打开
const printWrongWords = async () => {
  if (!wordWrongIds.value.length) return
  try {
    const { data } = await wordApi.printPdf({ word_ids: wordWrongIds.value.join(',') })
    window.open(data.pdf_url, '_blank')
    ElMessage.success('错词默写 PDF 已生成')
  } catch (error) {
    ElMessage.error('生成错词 PDF 失败')
  }
}

const deletePracticeSet = async (ps) => {
  try {
    await ElMessageBox.confirm('确定要删除这个练习集吗？', '删除确认', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning',
    })
    await practiceApi.remove(ps.id)
    ElMessage.success('删除成功')
    fetchPracticeSets()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('删除失败')
    }
  }
}

// 批量下载PDF
const batchDownloadPdf = async () => {
  if (selectedIds.value.length === 0) {
    ElMessage.warning('请先选择要下载的练习集')
    return
  }
  try {
    const { data } = await practiceApi.batchDownloadPdf(selectedIds.value)
    const results = data.results || []
    const successCount = results.filter(r => r.pdf_url).length

    if (successCount === 0) {
      ElMessage.warning('所选练习集都没有可下载的PDF')
      return
    }

    // 逐个打开PDF链接
    for (const result of results) {
      if (result.pdf_url) {
        window.open(result.pdf_url, '_blank')
      }
    }
    ElMessage.success(`已开始下载 ${successCount} 个PDF文件`)
  } catch (error) {
    ElMessage.error('批量下载失败')
  }
}

// 批量删除
const batchDelete = async () => {
  if (selectedIds.value.length === 0) {
    ElMessage.warning('请先选择要删除的练习集')
    return
  }
  try {
    await ElMessageBox.confirm(
      `确定要删除选中的 ${selectedIds.value.length} 个练习集吗？此操作不可恢复。`,
      '批量删除确认',
      {
        confirmButtonText: '确定删除',
        cancelButtonText: '取消',
        type: 'warning',
      }
    )
    await practiceApi.batchRemove(selectedIds.value)
    ElMessage.success('批量删除成功')
    selectedIds.value = []
    fetchPracticeSets()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('批量删除失败')
    }
  }
}

const previewImage = (imagePath) => {
  if (imagePath) {
    window.open('/uploads/' + imagePath, '_blank')
  }
}

// 图片编辑相关
const startEditImages = () => {
  // 初始化已上传的图片列表
  editImagesUploaded.value = [...(detailData.value.review_images || [])]
  editImagesFileList.value = (detailData.value.review_images || []).map((img, idx) => ({
    name: img,
    url: '/uploads/' + img,
    status: 'success',
    isOld: true,
  }))
  isEditingImages.value = true
}

const handleEditImageChange = (file, fileList) => {
  editImagesFileList.value = fileList
}

const handleEditImageRemove = (file, fileList) => {
  editImagesFileList.value = fileList
}

const cancelEditImages = () => {
  isEditingImages.value = false
  editImagesFileList.value = []
  editImagesUploaded.value = []
}

const saveEditImages = async () => {
  try {
    imageEditLoading.value = true

    // 分离新上传的文件和已有的图片
    const newFiles = editImagesFileList.value.filter(f => !f.isOld)
    // 获取仍然保留的旧图片（从 editImagesFileList 中筛选 isOld 为 true 的）
    const keptOldImages = editImagesFileList.value
      .filter(f => f.isOld)
      .map(f => f.name)
    // 上传新文件
    let newImagePaths = [...keptOldImages]
    if (newFiles.length > 0) {
      const { data: uploadData } = await uploadApi.uploadImages(newFiles.map(file => file.raw))
      if (uploadData.images) {
        const uploadedPaths = uploadData.images
          .filter(img => img.success)
          .map(img => img.image_path)
        newImagePaths = [...keptOldImages, ...uploadedPaths]
      }
    }

    // 更新练习集图片
    await practiceApi.updateReviewImages(detailData.value.id, newImagePaths)

    ElMessage.success('图片更新成功')
    isEditingImages.value = false

    // 刷新详情
    const { data } = await practiceApi.detail(detailData.value.id)
    detailData.value = data
  } catch (error) {
    ElMessage.error('更新图片失败')
  } finally {
    imageEditLoading.value = false
  }
}

const formatDate = (dateStr) => {
  if (!dateStr) return ''
  return new Date(dateStr).toLocaleString('zh-CN')
}

// 待批改的考点卷份数；取不到按 0 处理，不提示
const pendingGradeCount = ref(0)
const loadPendingGradeCount = async () => {
  try {
    const { data } = await targetedApi.status()
    pendingGradeCount.value = data?.pending_count || 0
  } catch {
    pendingGradeCount.value = 0
  }
}

onMounted(() => {
  // 从首页或旧的 /grade 地址进来（?pending=1）时只看待批改的卷子
  if (route.query.pending === '1') {
    filters.source_type = 'question'
    filters.reviewed = false
  }
  fetchPracticeSets()
  fetchSubjects()
  loadPendingGradeCount()
})

</script>

<style scoped>
.header-actions {
  display: flex;
  align-items: center;
  gap: 16px;
}

.card-header  {

  display: flex;

  justify-content: space-between;

  align-items: center;

}


.card-header-inner  {

  display: flex;

  align-items: center;

}


.card-header-inner .ps-name  {

  flex: 1;

  margin-right: 8px;

}


.ps-name  {

  font-weight: bold;

  font-size: 14px;

}


.filters  {

  display: flex;

  gap: 10px;

  flex-wrap: wrap;

  margin-bottom: 20px;

}


:deep(.el-range-separator)  {

  width: 5% !important;

}


:deep(.el-date-editor)  {

  width: 400px !important;

}


:deep(.el-date-editor .el-input__wrapper)  {

  width: 400px !important;

}


:deep(.el-date-editor.el-range-editor)  {

  width: 400px !important;

  max-width: 400px !important;

  min-width: 400px !important;

}


:deep(.el-date-editor.el-range-editor .el-range-input)  {

  width: 100% !important;

}


.batch-actions  {

  display: flex;

  align-items: center;

  gap: 15px;

  padding: 12px 15px;

  background-color: #f5f7fa;

  border-radius: 4px;

  margin-bottom: 20px;

}


.selected-count  {

  color: var(--text-secondary);

  font-size: 13px;

  margin-right: auto;

}


.practice-set-grid  {

  display: grid;

  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));

  gap: 20px;

  margin-top: 20px;

}


.practice-set-card  {

  margin-bottom: 0;

}


.ps-content  {

  padding: 10px 0;

}


.ps-info  {

  margin-bottom: 15px;

}


.ps-info p  {

  margin: 5px 0;

  font-size: 13px;

  color: var(--text-secondary);

}


.ps-actions  {

  display: flex;

  gap: 10px;

  flex-wrap: wrap;

}


.pagination  {

  margin-top: 20px;

  display: flex;

  justify-content: flex-end;

}


.upload-tips  {

  margin-bottom: 15px;

  color: var(--text-muted);

  font-size: 14px;

}


.detail-info  {

  padding: 10px 0;

}


.detail-info h4  {

  margin: 20px 0 10px;

  color: var(--text-primary);

  font-size: 16px;

}


.word-stats  {

  margin-top: 20px;

}


.review-images  {

  margin-top: 20px;

}


.image-grid  {

  display: flex;

  flex-wrap: wrap;

  gap: 10px;

}


.image-item  {

  position: relative;

}


.image-edit-grid  {

  min-height: 150px;

}


.question-list-section  {

  margin-top: 20px;

}


.original-question  {

  font-size: 13px;

  color: var(--text-secondary);

  line-height: 1.4;

}


/* 单词练习样式 */
.word-practice  {

  padding: 10px 0;

}


.word-stats-bar  {

  display: flex;

  gap: 20px;

  padding: 12px 15px;

  background-color: #f5f7fa;

  border-radius: 4px;

  margin-bottom: 20px;

  font-size: 14px;

  color: var(--text-secondary);

}


.word-stats-bar span  {

  margin-right: 15px;

}


.word-list  {

  max-height: 500px;

  overflow-y: auto;

}


.word-item  {

  border: 1px solid #ebeef5;

  border-radius: 8px;

  padding: 12px 15px;

  margin-bottom: 10px;

  background-color: #fff;

}


.word-item.is-correct  {

  border-left: 4px solid #67c23a;

}


.word-item.is-wrong  {

  border-left: 4px solid #f56c6c;

}


.word-header  {

  display: flex;

  align-items: center;

  margin-bottom: 8px;

}


.word-index  {

  display: inline-flex;

  align-items: center;

  justify-content: center;

  width: 24px;

  height: 24px;

  background-color: var(--accent-blue);

  color: #fff;

  border-radius: 50%;

  font-size: 12px;

  margin-right: 10px;

}


.word-english  {

  font-weight: bold;

  font-size: 16px;

  color: var(--text-primary);

}


.word-phonetic  {

  margin-left: 8px;

  color: var(--text-muted);

  font-size: 13px;

}


.word-result  {

  margin-left: auto;

  font-weight: bold;

  font-size: 14px;

}


.word-result.correct  {

  color: #67c23a;

}


.word-result.wrong  {

  color: #f56c6c;

}


.word-content  {

  padding-left: 34px;

}


.word-answer  {

  margin-bottom: 4px;

}


.word-answer .label,
.word-user-answer .label  {

  color: var(--text-muted);

  font-size: 13px;

}


.word-answer .value  {

  color: var(--text-primary);

  font-size: 14px;

}


.word-user-answer .value.wrong  {

  color: #f56c6c;

}


/* 批改弹窗样式 */
.grading-overall  {

  text-align: center;

  padding: 30px 0;

}


.grading-tip  {

  font-size: 16px;

  color: var(--text-secondary);

  margin-bottom: 20px;

}


.grading-subtip  {

  font-size: 14px;

  color: var(--text-muted);

  margin-bottom: 15px;

}


.grading-question  {

  font-size: 18px;

  font-weight: bold;

  color: var(--text-primary);

  margin-bottom: 30px;

}


.grading-buttons  {

  display: flex;

  gap: 20px;

  justify-content: center;

}


.grading-detail  {

  padding: 10px 0;

}


.grading-progress  {

  font-size: 16px;

  color: var(--text-secondary);

  margin-bottom: 20px;

  display: flex;

  justify-content: space-between;

}


.grading-accuracy  {

  color: var(--accent-blue);

  font-weight: bold;

}


.grading-question-item  {

  background: #f5f7fa;

  padding: 20px;

  border-radius: 8px;

  margin-bottom: 20px;

}


.grading-question-item .question-text  {

  font-size: 16px;

  margin-bottom: 10px;

  color: var(--text-primary);

}


.grading-question-item .question-answer  {

  font-size: 14px;

  color: #67c23a;

  white-space: pre-wrap;

  word-break: break-word;

}


.original-question-block,
.original-answer-block  {

  margin-bottom: 16px;

}


.original-question-block:last-child,
.original-answer-block:last-child  {

  margin-bottom: 0;

}


.block-label  {

  font-size: 12px;

  color: var(--text-muted);

  margin-bottom: 6px;

  font-weight: bold;

}


.block-content  {

  background: #fff;

  padding: 12px;

  border-radius: 6px;

}


.answer-text  {

  font-size: 16px;

  color: #67c23a;

  font-weight: bold;

  white-space: pre-wrap;

  word-break: break-word;

  line-height: 1.8;

}


.grading-question-buttons  {

  display: flex;

  gap: 20px;

  justify-content: center;

}


.grading-upload  {

  padding: 10px 0;

}


/* 禁用卡片的hover效果 */
.practice-sets :deep(.el-card)  {

  transition: none;

}

.practice-sets :deep(.el-card:hover)  {

  transform: none;

  box-shadow: var(--shadow-sm) !important;

}


.text-success  {

  color: #67c23a;

}


.text-danger  {

  color: #f56c6c;

}


.el-descriptions--small .el-descriptions__body .el-descriptions__table .el-descriptions__cell  {

  font-size: 16px !important;

}

.el-descriptions--small .el-descriptions__body .el-descriptions__table .el-descriptions__label,
.el-descriptions--small .el-descriptions__body .el-descriptions__table .el-descriptions__content  {

  font-size: 16px !important;

}


/* 卡片通用样式 */
.detail-card  {

  background: #fff;

  border-radius: 12px;

  box-shadow: 0 4px 16px rgba(0,0,0,0.08);

  margin-bottom: 16px;

  overflow: hidden;

}


.card-header-blue  {

  background: linear-gradient(135deg, var(--accent-blue) 0%, #3a8ee6 100%);

  color: #fff;

  padding: 14px 20px;

  font-weight: bold;

  font-size: 18px;

}


.card-header-green  {

  background: linear-gradient(135deg, #67c23a 0%, #5daf34 100%);

  color: #fff;

  padding: 14px 20px;

  font-weight: bold;

  font-size: 18px;

}


.card-header-orange  {

  background: linear-gradient(135deg, #e6a23c 0%, #db8b2e 100%);

  color: #fff;

  padding: 14px 20px;

  font-weight: bold;

  font-size: 18px;

}


.card-header-purple  {

  background: linear-gradient(135deg, #9c27b0 0%, #862491 100%);

  color: #fff;

  padding: 14px 20px;

  font-weight: bold;

  font-size: 18px;

}


.card-header-gray  {

  background: linear-gradient(135deg, var(--text-secondary) 0%, #555558 100%);

  color: #fff;

  padding: 14px 20px;

  font-weight: bold;

  font-size: 18px;

}


.card-header-small  {

  display: flex;

  justify-content: space-between;

  align-items: center;

  margin-bottom: 8px;

}


.card-content  {

  padding: 20px;

}


/* 题目卡片 */
.question-cards  {

  display: grid;

  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));

  gap: 16px;

}


.question-card  {

  background: #f5f7fa;

  border-radius: 8px;

  padding: 16px;

  border-left: 4px solid #67c23a;

}


.question-card.card-wrong  {

  background: #fef0f0;

  border-left-color: #f56c6c;

}


.card-index  {

  font-weight: bold;

  color: var(--text-secondary);

}


.card-body  {

  display: flex;

  justify-content: space-between;

  gap: 12px;

}


.question-info  {

  flex: 1;

  min-width: 0;

}


.question-card  {
   min-width: 0;
   }

.question-card.math-question  {
   grid-column: 1 / -1;
   }

.math-question .info-row .value  {
   display: block;
   max-width: 100%;
   }

.question-image  {
   flex: 0 0 60px;
   }

.question-card.card-pending  {
   border-left-color: var(--text-muted);
   }


.info-row  {

  margin-bottom: 10px;

}


.info-row .label  {

  color: var(--text-muted);

  font-size: 16px;

}


.info-row .value  {

  color: var(--text-primary);

  font-size: 16px;

}


.info-row .value.answer  {

  color: #67c23a;

  font-weight: bold;

  white-space: pre-wrap;

  word-break: break-word;

  line-height: 1.8;

}


.reading-options  {

  margin: 10px 0;

  padding: 10px;

  background: #f5f7fa;

  border-radius: 4px;

  font-size: 14px;

  line-height: 1.8;

}


.reading-options .option-row  {

  margin: 4px 0;

}


.info-row .value.explanation  {

  color: var(--text-muted);

  font-size: 13px;

  white-space: pre-wrap;

  line-height: 1.6;

}


/* 单词练习结果：错题优先的紧凑布局 */
.word-practice-v2 {
  padding: 4px 2px;
}

.wr-summary {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.wr-summary-main {
  display: flex;
  align-items: baseline;
  gap: 14px;
  flex-wrap: wrap;
}

.wr-accuracy {
  font-size: 40px;
  font-weight: var(--font-weight-bold);
  color: var(--accent-blue);
  line-height: 1;
}

.wr-meta {
  color: var(--text-secondary);
  font-size: var(--font-body);
}

.wr-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

/* 正确/错误比例条 */
.wr-bar {
  margin-top: 12px;
  height: 6px;
  border-radius: var(--radius-full);
  background: var(--danger);
  overflow: hidden;
}

.wr-bar-fill {
  height: 100%;
  background: var(--success);
  border-radius: var(--radius-full);
  transition: width .3s ease;
}

@media (max-width: 768px) {
  .wr-accuracy {
    font-size: 32px;
  }
}

/* 单词卡片网格 */
.word-cards-grid  {

  display: grid;

  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));

  gap: 16px;

}


.word-card  {

  background: #f5f7fa;

  border-radius: 8px;

  padding: 12px;

  border-left: 4px solid #67c23a;

}


.word-card.card-wrong  {

  background: #fef0f0;

  border-left-color: #f56c6c;

}


.word-card-header  {

  display: flex;

  justify-content: space-between;

  align-items: center;

  margin-bottom: 8px;

}


.word-index  {

  font-weight: bold;

  color: var(--text-secondary);

}


.word-card-body  {

  display: flex;

  justify-content: space-between;

}


.word-main  {

  flex: 1;

}


.word-english  {

  font-size: 20px;

  font-weight: bold;

  color: var(--text-primary);

  margin-bottom: 6px;

}


.word-chinese  {

  font-size: 16px;

  color: var(--text-secondary);

}


.word-result  {

  text-align: right;

}


.result-label  {

  font-size: 14px;

  color: var(--text-muted);

  margin-bottom: 6px;

}


.result-value  {

  font-size: 18px;

  font-weight: bold;

}


/* 统计摘要 */
.word-stats-summary  {

  margin-bottom: 0;

}


/* 查看原题弹层样式 */
.question-detail-content  {

  padding: 10px 0;

}


.detail-block  {

  margin-bottom: 16px;

}


.detail-label  {

  font-size: 14px;

  color: var(--text-muted);

  margin-bottom: 8px;

  font-weight: bold;

}


.detail-value  {

  font-size: 14px;

  color: var(--text-primary);

  line-height: 1.6;

}


.detail-value.answer-value  {

  font-size: 16px;

  color: #67c23a;

  font-weight: bold;

  white-space: pre-wrap;

  word-break: break-word;

}


.detail-meta  {

  display: flex;

  gap: 20px;

  padding: 12px 0;

  border-top: 1px solid #ebeef5;

  margin-top: 16px;

  font-size: 13px;

  color: var(--text-secondary);

}


.text-gray-400  {

  color: var(--text-muted);

}


/* 批改弹层样式 */
.grading-header  {

  display: flex;

  justify-content: space-between;

  align-items: center;

  padding: 16px 20px;

  background: linear-gradient(135deg, #67c23a 0%, #5daf34 100%);

  color: white;

  border-radius: 8px 8px 0 0;

}


.grading-header-left  {

  display: flex;

  align-items: center;

  gap: 20px;

}


.grading-title  {

  font-size: 18px;

  font-weight: bold;

}


.grading-progress-text  {

  font-size: 14px;

  opacity: 0.9;

}


.accuracy-display  {

  text-align: right;

}


.accuracy-value  {

  font-size: 28px;

  font-weight: bold;

  display: block;

}


.accuracy-label  {

  font-size: 12px;

  opacity: 0.8;

}


.grading-progress-bar  {

  padding: 16px 20px;

  background: #f5f7fa;

  border-bottom: 1px solid #ebeef5;

}


.progress-bar  {

  height: 8px;

  background: #e4e7ed;

  border-radius: 4px;

  overflow: hidden;

}


.progress-fill  {

  height: 100%;

  background: linear-gradient(90deg, #67c23a, #85ce61);

  transition: width 0.3s;

}


.grading-stats  {

  display: flex;

  gap: 20px;

  margin-top: 10px;

  font-size: 13px;

}


.stat-correct  {
   color: #67c23a;
   }

.stat-wrong  {
   color: #f56c6c;
   }

.stat-pending  {
   color: var(--text-muted);
   }


/* 题目列表 */
.grading-question-list  {

  max-height: 500px;

  overflow-y: auto;

  padding: 16px 20px;

}


.question-row  {

  background: white;

  border-radius: 8px;

  margin-bottom: 12px;

  padding: 16px 20px;

  display: flex;

  align-items: center;

  gap: 16px;

  box-shadow: 0 2px 8px rgba(0,0,0,0.06);

  transition: all 0.2s;

  border-left: 4px solid #e4e7ed;

}


.question-row:hover  {

  box-shadow: 0 4px 12px rgba(0,0,0,0.1);

}


.question-row.graded-correct  {

  border-left-color: #67c23a;

  background: linear-gradient(90deg, #f0f9eb 0%, white 30%);

}


.question-row.graded-wrong  {

  border-left-color: #f56c6c;

  background: linear-gradient(90deg, #fef0f0 0%, white 30%);

}


.question-row.graded-pending  {

  border-left-color: #e4e7ed;

}


.question-number  {

  width: 40px;

  height: 40px;

  background: var(--accent-blue);

  color: white;

  border-radius: 50%;

  display: flex;

  align-items: center;

  justify-content: center;

  font-weight: bold;

  flex-shrink: 0;

}


.question-content  {

  flex: 1;

  min-width: 0;

}


.question-text  {

  font-size: 14px;

  color: var(--text-primary);

  margin-bottom: 8px;

  line-height: 1.5;

  word-break: break-word;

}


.question-answer  {

  display: flex;

  align-items: center;

  gap: 8px;

}


.answer-label  {

  font-size: 13px;

  color: var(--text-muted);

}


.answer-badge  {

  background: #67c23a;

  color: white;

  padding: 2px 10px;

  border-radius: 4px;

  font-size: 13px;

  font-weight: 500;

  display: inline-block;

  white-space: pre-wrap;

  word-break: break-word;

}


.question-actions  {

  display: flex;

  gap: 8px;

  flex-shrink: 0;

}


.btn-correct,
.btn-wrong  {

  border: none;

  padding: 8px 16px;

  border-radius: 6px;

  cursor: pointer;

  font-size: 14px;

  transition: all 0.2s;

  color: white;

}


.btn-correct  {

  background: #67c23a;

}


.btn-correct:hover  {

  background: #5daf34;

  transform: scale(1.02);

}


.btn-correct.active  {

  background: #529b2e;

  box-shadow: inset 0 2px 4px rgba(0,0,0,0.15);

}


.btn-wrong  {

  background: #f56c6c;

}


.btn-wrong:hover  {

  background: #e64242;

  transform: scale(1.02);

}


.btn-wrong.active  {

  background: #d93636;

  box-shadow: inset 0 2px 4px rgba(0,0,0,0.15);

}


/* 底部栏 */
.grading-footer  {

  display: flex;

  justify-content: space-between;

  align-items: center;

}


.footer-stats  {

  font-size: 14px;

  color: var(--text-secondary);

}


.footer-buttons  {

  display: flex;

  gap: 10px;

}


/* 查看原题弹层 */
.question-detail-content  {

  padding: 10px 0;

}


.detail-block  {

  margin-bottom: 16px;

}


.detail-label  {

  font-size: 13px;

  color: var(--text-muted);

  font-weight: bold;

  margin-bottom: 8px;

}


.detail-value  {

  background: #f5f7fa;

  padding: 12px;

  border-radius: 6px;

  font-size: 14px;

  color: var(--text-primary);

  line-height: 1.6;

}


.detail-value.answer-value  {

  background: #f0f9eb;

  color: #67c23a;

  font-weight: bold;

  font-size: 16px;

  white-space: pre-wrap;

  word-break: break-word;

}


.reading-options .option-row  {

  margin: 4px 0;

}


.detail-meta  {

  display: flex;

  gap: 20px;

  padding: 12px 0;

  border-top: 1px solid #ebeef5;

  font-size: 13px;

  color: var(--text-secondary);

}


.readable-answer,
.detail-value.answer-value.readable-answer  {

  /* 衬线字形保留 i 的圆点及 l 的底部特征，避免小号粗体混淆。 */
  font-family: Georgia, 'Times New Roman', 'Microsoft YaHei', serif;

  font-size: 16px;

  font-weight: 400;

  line-height: 1.9;

}


.detail-meta span  {

  display: flex;

  align-items: center;

  gap: 4px;

}

.practice-set-grid {
  grid-template-columns:repeat(auto-fill,minmax(270px,1fr));
  gap:14px;
  margin-top:14px}
.filters {
  margin-bottom:14px}
.ps-info {
  margin-bottom:12px}
.ps-content {
  padding:3px 0}
.ps-actions {
  gap:6px}
.ps-actions :deep(.el-button+.el-button) {
  margin-left:0}
.batch-actions {
  flex-wrap:wrap;
  gap:8px}
.filters :deep(.el-date-editor.el-range-editor) {
  min-width:0!important;
  max-width:100%!important;
  width:320px!important}
.filters :deep(.el-date-editor .el-input__wrapper) {
  width:100%!important}
@media(max-width:768px) {
  .practice-set-grid {
  grid-template-columns:minmax(0,1fr)}
.filters :deep(.el-date-editor) {
  width:100%!important;
  min-width:0!important}
}

/* ---------- 手机端：筛选、卡片列表、浮动批量栏 ---------- */
@media (max-width: 768px) {
  .practice-sets :deep(.el-card__header) { padding: 14px 16px; }
  .practice-sets :deep(.el-card__body) { padding: 12px; }
  .card-header > span { font-size: 16px; font-weight: 600; }
  .header-actions { gap: 12px; }
  /* 三个下拉一行排开，日期单独一行 */
  .filters { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
  .filters :deep(.el-select) { width: 100% !important; }
  .filters :deep(.el-date-editor) { grid-column: 1 / -1; }
  /* 勾选后批量栏贴在底部导航上方 */
  .batch-actions.is-floating {
    position: fixed; left: 12px; right: 12px; z-index: 20;
    bottom: calc(76px + env(safe-area-inset-bottom));
    margin: 0; padding: 10px 12px; gap: 8px; flex-wrap: nowrap;
    background: var(--el-bg-color, #fff); border-radius: 12px;
    box-shadow: 0 6px 24px rgba(15, 23, 42, .16);
  }
  .batch-actions.is-floating :deep(.el-button + .el-button) { margin-left: 0; }
  .pagination { justify-content: center; }
}

/* 手机卡片：标题+状态 / 标签 / 数据 / 操作 四层 */
.ps-mobile-list { display: flex; flex-direction: column; gap: 10px; }
.ps-mobile-card {
  padding: 12px 14px; border-radius: 12px;
  background: var(--el-bg-color, #fff);
  border: 1px solid var(--el-border-color-lighter, #ebeef5);
  border-left: 3px solid transparent;
}
.ps-mobile-card.is-pending { border-left-color: var(--el-color-warning); }
.ps-mobile-card.is-selected { border-color: var(--el-color-primary-light-5); background: var(--el-color-primary-light-9); }
.ps-mobile-top { display: flex; align-items: flex-start; gap: 10px; }
.ps-mobile-top :deep(.el-checkbox) { height: 22px; }
.ps-mobile-title {
  flex: 1; min-width: 0; font-size: 15px; font-weight: 600; line-height: 22px;
  color: var(--el-text-color-primary); overflow-wrap: anywhere;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
}
.ps-mobile-tags { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: 8px; padding-left: 24px; }
.ps-mobile-tags span {
  font-size: 12px; line-height: 20px; padding: 0 8px; border-radius: 10px;
  color: var(--el-text-color-regular); background: var(--el-fill-color-light, #f5f7fa);
}
.ps-mobile-tags .tag-warn { color: var(--el-color-warning-dark-2); background: var(--el-color-warning-light-9); }
.ps-mobile-date { margin-left: auto; font-style: normal; font-size: 12px; color: var(--el-text-color-placeholder); }
.ps-mobile-foot {
  display: flex; align-items: center; justify-content: space-between; gap: 8px;
  margin-top: 10px; padding-top: 10px; padding-left: 24px;
  border-top: 1px dashed var(--el-border-color-lighter, #ebeef5);
}
.ps-mobile-meta { display: flex; flex-wrap: wrap; gap: 2px 12px; min-width: 0; font-size: 13px; color: var(--el-text-color-secondary); }
.ps-mobile-meta b { color: var(--el-text-color-primary); font-weight: 600; }

.ps-name { white-space: normal; overflow-wrap: anywhere; line-height: 1.7; }
.grading-knowledge { display: flex; flex-wrap: wrap; gap: 4px; }
.legacy-knowledge { color: var(--text-muted); font-size: 12px; font-style: italic; }
</style>
<style>
.practice-detail-dialog .el-descriptions--small .el-descriptions__body .el-descriptions__table .el-descriptions__cell  {

  font-size: 16px !important;

}

.practice-detail-dialog .el-descriptions--small .el-descriptions__body .el-descriptions__table .el-descriptions__label,
.practice-detail-dialog .el-descriptions--small .el-descriptions__body .el-descriptions__table .el-descriptions__content  {

  font-size: 16px !important;

}

</style>

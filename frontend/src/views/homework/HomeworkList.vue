<template>
  <div>
    <h2 style="margin-bottom:12px">📝 作业管理</h2>

    <!-- 工具栏 -->
    <el-card shadow="hover" body-style="padding:12px;margin-bottom:12px">
      <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
        <el-select v-model="fClass" placeholder="班级" clearable @change="load" size="small" style="width:150px">
          <el-option v-for="c in classes" :key="c.id" :label="c.grade+c.name" :value="c.id" />
        </el-select>
        <el-button size="small" @click="load">查询</el-button>
        <el-button v-if="isTeacher" size="small" type="primary" @click="openCreate">＋ 发布作业</el-button>
        <span style="margin-left:auto;font-size:13px;color:#909399">共 {{ list.length }} 条作业</span>
      </div>
    </el-card>

    <!-- 作业卡片列表 -->
    <el-row :gutter="12">
      <el-col v-for="hw in list" :key="hw.id" :span="8" style="margin-bottom:12px">
        <el-card shadow="hover" body-style="padding:14px" @click="openDetail(hw)" style="cursor:pointer">
          <div style="display:flex;justify-content:space-between;align-items:flex-start">
            <div style="font-weight:bold;font-size:15px;color:#303133;flex:1">{{ hw.title }}</div>
            <div style="display:flex;gap:4px;flex-wrap:wrap">
              <el-tag v-if="hw.deadline && isExpired(hw.deadline)" size="small" type="danger">已截止</el-tag>
              <el-tag v-else size="small" type="success">进行中</el-tag>
              <el-tag :type="{draft:'info',pending:'warning',approved:'success',rejected:'danger'}[hw.status]" size="small">
                {{ {draft:'草稿',pending:'待审批',approved:'已发布',rejected:'已驳回'}[hw.status]||hw.status }}
              </el-tag>
            </div>
          </div>
          <div style="font-size:13px;color:#909399;margin-top:6px">
            <div v-if="hw.content" style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ hw.content }}</div>
            <div style="margin-top:4px">截止：{{ formatTime(hw.deadline) }}</div>
          </div>
          <div v-if="isTeacher" style="margin-top:8px;padding-top:8px;border-top:1px solid #f0f0f0;display:flex;justify-content:space-between;font-size:12px;color:#606266">
            <span>已交：<b style="color:#67C23A">{{ statsMap[hw.id]?.submitted || 0 }}</b>/{{ statsMap[hw.id]?.total || 0 }}</span>
            <span>未交：<b style="color:#F56C6C">{{ (statsMap[hw.id]?.total || 0) - (statsMap[hw.id]?.submitted || 0) }}</b></span>
          </div>
          <!-- 审批操作 -->
          <div v-if="isAdmin && hw.status==='pending'" style="margin-top:8px;padding-top:8px;border-top:1px solid #f0f0f0;display:flex;gap:8px;justify-content:flex-end" @click.stop>
            <el-button size="small" type="success" @click="handleApprove(hw.id)">通过</el-button>
            <el-button size="small" type="danger" @click="handleReject(hw.id)">驳回</el-button>
          </div>
          <div v-if="isTeacher && hw.status==='draft'" style="margin-top:8px;padding-top:8px;border-top:1px solid #f0f0f0;text-align:right" @click.stop>
            <el-button size="small" type="primary" link @click="handleSubmitApproval(hw.id)">提交审批</el-button>
          </div>
        </el-card>
      </el-col>
    </el-row>
    <el-empty v-if="!loading && list.length===0" description="暂无作业" />

    <!-- 发布/编辑对话框 -->
    <el-dialog v-model="showForm" :title="editing ? '编辑作业' : '发布作业'" width="550px">
      <el-form :model="form" label-width="80px">
        <el-form-item label="班级"><el-select v-model="form.class_ids" multiple filterable collapse-tags style="width:100%"><el-option v-for="c in classes" :key="c.id" :label="c.grade+c.name" :value="c.id" /></el-select></el-form-item>
        <el-form-item label="标题"><el-input v-model="form.title" placeholder="输入作业标题" /></el-form-item>
        <el-form-item label="内容"><el-input v-model="form.content" type="textarea" :rows="4" placeholder="作业要求、题目等" /></el-form-item>
        <el-form-item label="截止时间"><el-date-picker v-model="form.deadline" type="datetime" value-format="YYYY-MM-DD HH:mm:ss" placeholder="选择截止时间" style="width:100%" /></el-form-item>
        <el-form-item label="附件URL"><el-input v-model="form.attachment_url" placeholder="可选，文件链接" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showForm=false">取消</el-button>
        <el-button type="primary" @click="handleSave" :loading="saving">{{ editing ? '保存修改' : '发布' }}</el-button>
      </template>
    </el-dialog>

    <!-- 详情对话框 -->
    <el-dialog v-model="showDetail" :title="detailData?.title || '作业详情'" width="700px">
      <template v-if="detailData">
        <div style="margin-bottom:12px;padding:12px;background:#f9f9f9;border-radius:6px">
          <div style="font-size:14px;color:#606266;white-space:pre-wrap">{{ detailData.content || '无具体内容' }}</div>
          <div style="margin-top:8px;font-size:12px;color:#909399">
            截止时间：{{ formatTime(detailData.deadline) }}
            <el-tag v-if="detailData.attachment_url" style="margin-left:8px" size="small"><a :href="detailData.attachment_url" target="_blank">查看附件</a></el-tag>
          </div>
        </div>

        <!-- 教师视角：查看提交 -->
        <div v-if="isTeacher">
          <div style="font-weight:bold;margin-bottom:8px">学生提交情况（{{ submissions.length }}）</div>
          <el-table :data="submissions" size="small" stripe max-height="300">
            <el-table-column prop="student_id" label="学生" width="180">
              <template #default="{row}">{{ sn(row.student_id) }}</template>
            </el-table-column>
            <el-table-column prop="status" label="状态" width="80">
              <template #default="{row}"><el-tag :type="row.status==='graded'?'success':row.status==='submitted'?'primary':'info'" size="small">{{ {pending:'未交',submitted:'已交',graded:'已批改'}[row.status]||row.status }}</el-tag></template>
            </el-table-column>
            <el-table-column prop="score" label="分数" width="60">
              <template #default="{row}">{{ row.score ?? '-' }}</template>
            </el-table-column>
            <el-table-column label="批改" width="160">
              <template #default="{row}">
                <el-button v-if="row.status==='submitted'" size="small" type="primary" link @click="openGrade(row)">批改</el-button>
                <span v-else-if="row.status==='graded'" style="color:#909399;font-size:12px">{{ row.feedback || '已批改' }}</span>
                <span v-else style="color:#909399;font-size:12px">未提交</span>
              </template>
            </el-table-column>
          </el-table>
        </div>

        <!-- 学生视角：提交作业 -->
        <div v-else-if="isStudent || isGuardian">
          <div v-if="!mySubmission" style="padding:20px">
            <el-input v-model="submitContent" type="textarea" :rows="4" placeholder="输入作业内容..." style="margin-bottom:12px" />
            <div style="margin-bottom:12px">
              <div style="font-size:13px;color:#909399;margin-bottom:4px">或上传文件（Word/PDF/图片）：</div>
              <el-input v-model="submitFileUrl" placeholder="粘贴文件链接" style="margin-bottom:4px" />
              <el-upload
                :action="`/api/attachments/upload`"
                :headers="{Authorization: 'Bearer '+auth.token}"
                :on-success="handleUploadSuccess"
                :on-error="()=>ElMessage.error('上传失败')"
                :limit="1"
              >
                <el-button size="small" type="primary">选择文件上传</el-button>
                <template #tip><div style="font-size:12px;color:#909399">支持图片、Word、PDF</div></template>
              </el-upload>
            </div>
            <el-button type="primary" @click="handleSubmit(detailData.id)">提交作业</el-button>
          </div>
          <div v-else style="padding:12px;background:#f0f9eb;border-radius:6px">
            <div style="font-weight:bold;color:#67C23A">✅ 已提交（{{ mySubmission.status }}）</div>
            <div v-if="mySubmission.content" style="margin-top:4px;font-size:13px;color:#606266;white-space:pre-wrap">{{ mySubmission.content }}</div>
            <div v-if="mySubmission.attachment_url" style="margin-top:6px">
              <el-tag type="primary" size="small">
                <a :href="mySubmission.attachment_url" target="_blank" style="color:#fff;text-decoration:none">📎 查看附件</a>
              </el-tag>
            </div>
            <div v-if="mySubmission.score !== null" style="margin-top:8px;font-size:15px">得分：<b style="color:#67C23A">{{ mySubmission.score }}</b></div>
            <div v-if="mySubmission.feedback" style="margin-top:4px;font-size:13px;color:#606266">教师评语：{{ mySubmission.feedback }}</div>
          </div>
        </div>
      </template>
    </el-dialog>

    <!-- 批改对话框 -->
    <el-dialog v-model="showGrade" title="批改作业" width="400px">
      <el-form :model="gradeForm" label-width="70px">
        <el-form-item label="分数"><el-input-number v-model="gradeForm.score" :min="0" :max="100" /></el-form-item>
        <el-form-item label="评语"><el-input v-model="gradeForm.feedback" type="textarea" :rows="3" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showGrade=false">取消</el-button>
        <el-button type="primary" @click="handleGrade">保存批改</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import http from '@/api'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
const auth = useAuthStore()
const router = useRouter()

const classes = ref([]); const students = ref([]); const list = ref([]); const loading = ref(false); const fClass = ref(null)
const showForm = ref(false); const editing = ref(false); const saving = ref(false)
const showDetail = ref(false); const detailData = ref(null); const submissions = ref([])
const showGrade = ref(false); const gradeForm = ref({ student_id: null, sub_id: null, score: 80, feedback: '' })
const submitContent = ref(''); const submitFileUrl = ref(''); const mySubmission = ref(null)
const statsMap = ref({})

const isTeacher = computed(() => ['system_admin','school_admin','teacher'].includes(auth.role))
const isAdmin = computed(() => ['system_admin','school_admin'].includes(auth.role))
const isStudent = computed(() => auth.role === 'student')
const isGuardian = computed(() => auth.role === 'guardian')

const form = ref({ school_id: 1, class_ids: [], course_id: 1, title: '', content: '', deadline: null, attachment_url: '' })

function formatTime(t) { if (!t) return '无'; try { return t.split(' ')[0] } catch { return t } }
function isExpired(t) { if (!t) return false; return new Date(t) < new Date() }

function sn(id) { const s = students.value.find(s => s.id === id); return s ? `${s.name}(${s.student_no})` : id }

async function load() {
  loading.value = true
  try {
    const r = await http.get('/homework', { params: { class_id: fClass.value || undefined } })
    list.value = r.data
    // 获取各作业提交统计
    for (const hw of r.data) {
      try { const s = await http.get(`/homework/${hw.id}/stats`); statsMap.value[hw.id] = s.data } catch {}
    }
  } catch {} finally { loading.value = false }
}

function openCreate() { editing.value = false; form.value = { school_id:1, class_ids:[], course_id:1, title:'', content:'', deadline:null, attachment_url:'' }; showForm.value = true }

async function handleSave() {
  if (!form.value.class_ids?.length) { ElMessage.warning('请选择至少一个班级'); return }
  saving.value = true
  try {
    if (editing.value) { await http.put(`/homework/${editing.value}`, form.value) }
    else { await http.post('/homework', form.value) }
    ElMessage.success(editing.value ? '作业已更新' : '作业已发布'); showForm.value = false; load()
  } catch (e) { ElMessage.error(e.response?.data?.detail || '操作失败') } finally { saving.value = false }
}

async function openDetail(hw) {
  detailData.value = hw
  submissions.value = []
  mySubmission.value = null
  showDetail.value = true
  // 教师查看提交列表
  if (isTeacher.value) {
    try { const r = await http.get(`/homework/${hw.id}/submissions`); submissions.value = r.data } catch {}
  }
  // 学生查看自己的提交
  if (isStudent.value || isGuardian.value) {
    try {
      const r = await http.get(`/homework/${hw.id}/submissions`)
      const sid = isStudent.value ? (await http.get('/students')).data.find(s => s.user_id === auth.user?.id)?.id : null
      mySubmission.value = r.data.find(s => s.student_id === sid)
    } catch {}
  }
}

function openGrade(sub) {
  gradeForm.value = { sub_id: sub.id, student_id: sub.student_id, score: sub.score || 80, feedback: sub.feedback || '' }
  showGrade.value = true
}

async function handleGrade() {
  try {
    await http.put(`/homework/submissions/${gradeForm.value.sub_id}`, { score: gradeForm.value.score, feedback: gradeForm.value.feedback })
    ElMessage.success('批改完成'); showGrade.value = false; openDetail(detailData.value)
  } catch (e) { ElMessage.error(e.response?.data?.detail || '批改失败') }
}

async function handleSubmitApproval(hwId) {
  try { await http.post(`/homework/${hwId}/submit-approval`); ElMessage.success('已提交审批'); load() }
  catch (e) { ElMessage.error(e.response?.data?.detail || '提交失败') }
}
async function handleApprove(hwId) {
  try { await http.post(`/homework/${hwId}/approve`); ElMessage.success('已审批通过'); load() }
  catch (e) { ElMessage.error(e.response?.data?.detail || '审批失败') }
}
async function handleReject(hwId) {
  try { await http.post(`/homework/${hwId}/reject`); ElMessage.success('已驳回'); load() }
  catch (e) { ElMessage.error(e.response?.data?.detail || '驳回失败') }
}
function handleUploadSuccess(res) {
  submitFileUrl.value = typeof res === 'string' ? res : (res.url || `/api/attachments/${res.id}`)
  ElMessage.success('文件上传成功')
}

async function handleSubmit(hwId) {
  if (!submitContent.value && !submitFileUrl.value) { ElMessage.warning('请填写作业内容或上传文件'); return }
  try {
    await http.post(`/homework/${hwId}/submit`, { content: submitContent.value, attachment_url: submitFileUrl.value || undefined })
    ElMessage.success('提交成功'); submitContent.value = ''; submitFileUrl.value = ''; openDetail(detailData.value)
  } catch (e) { ElMessage.error(e.response?.data?.detail || '提交失败') }
}

onMounted(async () => {
  try { const [cr, sr] = await Promise.all([http.get('/classes'), http.get('/students')]); classes.value = cr.data; students.value = sr.data } catch {}
  load()
})
</script>

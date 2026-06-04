<template>
  <div><h2>成绩管理</h2>
    <el-card>
      <!-- 视图切换 -->
      <div style="margin-bottom:12px">
        <el-radio-group v-model="viewMode" size="small">
          <el-radio-button value="student">按学生查看</el-radio-button>
          <el-radio-button value="class">按班级查看</el-radio-button>
        </el-radio-group>
      </div>

      <!-- 按学生查看 -->
      <template v-if="viewMode === 'student'">
        <div style="margin-bottom:16px;display:flex;gap:12px;flex-wrap:wrap">
          <el-select v-model="fStudent" placeholder="选择学生" filterable style="width:200px" @change="loadStudent">
            <el-option v-for="s in students" :key="s.id" :label="`${s.name}(${s.student_no})`" :value="s.id" />
          </el-select>
          <el-select v-model="fCourse" placeholder="科目" clearable @change="loadStudent" style="width:120px">
            <el-option label="语文" value="语文" /><el-option label="数学" value="数学" /><el-option label="英语" value="英语" />
            <el-option label="物理" value="物理" /><el-option label="化学" value="化学" />
          </el-select>
          <el-button size="small" @click="loadStudent">查询</el-button>
          <el-button v-if="canEdit" size="small" type="primary" @click="showForm=true">录入成绩</el-button>
        </div>
        <el-table :data="studentGrades" stripe v-loading="loading" v-if="fStudent" size="small">
          <el-table-column prop="course" label="科目" width="80" />
          <el-table-column prop="exam_name" label="考试" width="100" />
          <el-table-column prop="score" label="分数" width="80" />
          <el-table-column prop="full_score" label="满分" width="60" />
          <el-table-column prop="exam_date" label="日期" width="110" />
          <el-table-column prop="remark" label="备注" />
        </el-table>
        <div v-if="!fStudent" style="text-align:center;padding:40px;color:#909399">请先选择学生</div>
        <el-card v-if="trend" shadow="hover" style="margin-top:16px">
          <template #header><span>成绩趋势</span></template>
          <div>趋势: <el-tag :type="trend.trend==='improving'?'success':trend.trend==='declining'?'danger':'info'">{{ {improving:'上升',declining:'下降',stable:'稳定'}[trend.trend]||trend.trend }}</el-tag></div>
          <div>平均分: {{ trend.average_score }}</div>
        </el-card>
      </template>

      <!-- 按班级查看 -->
      <template v-if="viewMode === 'class'">
        <div style="margin-bottom:16px;display:flex;gap:12px;flex-wrap:wrap;align-items:center">
          <el-select v-model="fClass" placeholder="选择班级" filterable style="width:180px" size="small" @change="loadClass">
            <el-option v-for="c in classes" :key="c.id" :label="c.grade+c.name" :value="c.id" />
          </el-select>
          <el-select v-model="fExamName" placeholder="考试名称" filterable style="width:150px" size="small" @change="loadClass">
            <el-option v-for="e in examNames" :key="e" :label="e" :value="e" />
          </el-select>
          <el-button size="small" @click="loadClass">查询</el-button>
        </div>
        <el-table v-if="classGrades.length > 0" :data="classGrades" stripe v-loading="loading" size="small" style="width:100%">
          <el-table-column type="index" label="排名" width="60" align="center" />
          <el-table-column prop="student_name" label="姓名" width="100" />
          <el-table-column prop="student_no" label="学号" width="100" />
          <el-table-column v-for="c in examCourses" :key="c" :prop="'s_'+c" :label="c" width="80" align="center">
            <template #default="{row}">{{ row['s_'+c] ?? '-' }}</template>
          </el-table-column>
          <el-table-column prop="total" label="总分" width="80" align="center">
            <template #default="{row}"><b>{{ row.total }}</b></template>
          </el-table-column>
        </el-table>
        <div v-if="!fClass" style="text-align:center;padding:40px;color:#909399">请先选择班级和考试</div>
      </template>
    </el-card>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import http from '@/api'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
const authStore = useAuthStore()
const canEdit = computed(() => !['guardian','student'].includes(authStore.role))
const viewMode = ref('student')
const students = ref([]); const classes = ref([]); const loading = ref(false)
const fStudent = ref(null); const fCourse = ref(''); const fClass = ref(null); const fExamName = ref('')
const studentGrades = ref([]); const trend = ref(null); const showForm = ref(false)
const classGrades = ref([]); const examNames = ref([]); const examCourses = ref([])
const form = ref({ student_id: '', course: '', exam_name: '', score: 80, full_score: 100, exam_date: '' })

async function loadStudent() {
  if (!fStudent.value) return; loading.value = true
  try {
    const r = await http.get('/grades', { params: { student_id: fStudent.value, course: fCourse.value || undefined } })
    studentGrades.value = r.data
    if (fCourse.value) { const t = await http.get('/grades/trend', { params: { student_id: fStudent.value, course: fCourse.value } }); trend.value = t.data }
    else trend.value = null
  } finally { loading.value = false }
}

async function loadClass() {
  if (!fClass.value || !fExamName.value) return; loading.value = true
  try {
    // 获取该班级所有学生的该考试全部成绩
    const studentsInClass = students.value.filter(s => s.class_id === fClass.value)
    const sids = studentsInClass.map(s => s.id)
    if (sids.length === 0) { classGrades.value = []; return }
    const r = await http.get('/grades', { params: { student_ids: sids.join(','), exam_name: fExamName.value } })
    const grades = r.data
    // 按科目分组
    const courses = [...new Set(grades.map(g => g.course))]
    examCourses.value = courses
    // 构建每个学生的成绩行
    const rows = studentsInClass.map(stu => {
      const row = { student_id: stu.id, student_name: stu.name, student_no: stu.student_no, total: 0 }
      courses.forEach(c => { const g = grades.find(gg => gg.student_id === stu.id && gg.course === c); row['s_'+c] = g ? g.score : null; if (g) row.total += g.score })
      return row
    })
    rows.sort((a, b) => b.total - a.total)
    classGrades.value = rows
  } finally { loading.value = false }
}

async function handleCreate() { try { await http.post('/grades', form.value); ElMessage.success('录入成功'); showForm.value = false; loadStudent() } catch {} }

onMounted(async () => {
  try {
    const [sr, cr] = await Promise.all([http.get('/students'), http.get('/classes')])
    students.value = sr.data; classes.value = cr.data
    // 获取所有考试名称
    const gr = await http.get('/grades', { params: { limit: 500 } })
    examNames.value = [...new Set(gr.data.map(g => g.exam_name))]
  } catch {}
})
</script>

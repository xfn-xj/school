<template>
  <div>
    <h2 style="margin-bottom:12px">📅 课表管理</h2>

    <!-- 工具栏 -->
    <el-card shadow="hover" body-style="padding:12px;margin-bottom:12px">
      <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
        <el-select v-model="viewMode" style="width:120px" size="small" @change="load">
          <el-option label="查看课表" value="view" />
          <el-option label="编辑课表" value="edit" />
        </el-select>
        <el-select v-model="fClass" placeholder="选择班级" filterable style="width:200px" size="small" @change="load">
          <el-option v-for="c in classes" :key="c.id" :label="c.grade+c.name" :value="c.id" />
        </el-select>
        <el-button size="small" @click="load">刷新</el-button>
        <span v-if="fClass && classInfo" style="margin-left:12px;font-size:14px;font-weight:bold;color:#303133">{{ classInfo.grade }}{{ classInfo.name }}</span>
        <span style="margin-left:auto;font-size:13px;color:#909399">共 {{ schedules.length }} 条排课</span>
      </div>
    </el-card>

    <!-- 课表网格 -->
    <el-card v-if="fClass" shadow="hover" body-style="padding:0">
      <!-- 上午 -->
      <div style="border-bottom:2px solid #409EFF;padding:8px 12px;background:#ecf5ff;font-weight:bold;color:#409EFF">☀️ 上午</div>
      <el-table :data="periods.filter(r=>r<=4)" border style="width:100%" :header-cell-style="{background:'#f5f7fa',color:'#303133',fontWeight:'bold'}" size="small">
        <el-table-column label="节次" width="70" align="center">
          <template #default="{row}">{{ periodLabels[row-1] }}</template>
        </el-table-column>
        <el-table-column v-for="d in 5" :key="d" :label="'周' + ['一','二','三','四','五'][d-1]" min-width="130" align="center">
          <template #default="{row}">
            <div v-if="getCell(d, row)" style="padding:4px 0">
              <div style="font-weight:bold;font-size:14px;color:#303133">{{ getCell(d, row).course_name }}</div>
              <div style="font-size:12px;color:#909399;margin-top:2px">{{ getCell(d, row).teacher_name }}</div>
              <div v-if="viewMode==='edit'" style="margin-top:4px">
                <el-button size="small" type="primary" link @click.stop="openEdit(getCell(d, row))">编辑</el-button>
                <el-button size="small" type="danger" link @click.stop="handleDelete(getCell(d, row).id)">删除</el-button>
              </div>
            </div>
            <div v-else>
              <div style="color:#dcdfe6;font-size:12px">—</div>
              <el-button v-if="viewMode==='edit'" size="small" type="primary" link @click.stop="openAdd(d, row)">＋添加</el-button>
            </div>
          </template>
        </el-table-column>
      </el-table>
      <!-- 下午 -->
      <div style="border-bottom:2px solid #E6A23C;padding:8px 12px;background:#fdf6ec;font-weight:bold;color:#E6A23C;margin-top:12px">🌤️ 下午</div>
      <el-table :data="periods.filter(r=>r>=5&&r<=8)" border style="width:100%" :header-cell-style="{background:'#f5f7fa',color:'#303133',fontWeight:'bold'}" size="small">
        <el-table-column label="节次" width="70" align="center">
          <template #default="{row}">{{ periodLabels[row-1] }}</template>
        </el-table-column>
        <el-table-column v-for="d in 5" :key="d" :label="'周' + ['一','二','三','四','五'][d-1]" min-width="130" align="center">
          <template #default="{row}">
            <div v-if="getCell(d, row)" style="padding:4px 0">
              <div style="font-weight:bold;font-size:14px;color:#303133">{{ getCell(d, row).course_name }}</div>
              <div style="font-size:12px;color:#909399;margin-top:2px">{{ getCell(d, row).teacher_name }}</div>
              <div v-if="viewMode==='edit'" style="margin-top:4px">
                <el-button size="small" type="primary" link @click.stop="openEdit(getCell(d, row))">编辑</el-button>
                <el-button size="small" type="danger" link @click.stop="handleDelete(getCell(d, row).id)">删除</el-button>
              </div>
            </div>
            <div v-else>
              <div style="color:#dcdfe6;font-size:12px">—</div>
              <el-button v-if="viewMode==='edit'" size="small" type="primary" link @click.stop="openAdd(d, row)">＋添加</el-button>
            </div>
          </template>
        </el-table-column>
      </el-table>
      <!-- 晚上 -->
      <div style="border-bottom:2px solid #67C23A;padding:8px 12px;background:#f0f9eb;font-weight:bold;color:#67C23A;margin-top:12px">🌙 晚上</div>
      <el-table :data="periods.filter(r=>r>=9)" border style="width:100%" :header-cell-style="{background:'#f5f7fa',color:'#303133',fontWeight:'bold'}" size="small">
        <el-table-column label="节次" width="70" align="center">
          <template #default="{row}">{{ periodLabels[row-1] }}</template>
        </el-table-column>
        <el-table-column v-for="d in 5" :key="d" :label="'周' + ['一','二','三','四','五'][d-1]" min-width="130" align="center">
          <template #default="{row}">
            <div v-if="getCell(d, row)" style="padding:4px 0">
              <div style="font-weight:bold;font-size:14px;color:#303133">{{ getCell(d, row).course_name }}</div>
              <div style="font-size:12px;color:#909399;margin-top:2px">{{ getCell(d, row).teacher_name }}</div>
              <div v-if="viewMode==='edit'" style="margin-top:4px">
                <el-button size="small" type="primary" link @click.stop="openEdit(getCell(d, row))">编辑</el-button>
                <el-button size="small" type="danger" link @click.stop="handleDelete(getCell(d, row).id)">删除</el-button>
              </div>
            </div>
            <div v-else>
              <div style="color:#dcdfe6;font-size:12px">—</div>
              <el-button v-if="viewMode==='edit'" size="small" type="primary" link @click.stop="openAdd(d, row)">＋添加</el-button>
            </div>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
    <el-empty v-else-if="!loading && !fClass" description="请先选择班级" />

    <!-- 添加/编辑对话框 -->
    <el-dialog v-model="showForm" :title="editing ? '编辑排课' : '添加排课'" width="450px">
      <el-form :model="form" label-width="80px">
        <el-form-item label="星期"><el-input :model-value="'周' + ['一','二','三','四','五'][form.day_of_week-1]" disabled /></el-form-item>
        <el-form-item label="节次"><el-input :model-value="periodLabels[form.period_number-1]" disabled /></el-form-item>
        <el-form-item label="课程"><el-select v-model="form.course_id" filterable style="width:100%"><el-option v-for="c in courses" :key="c.id" :label="c.name" :value="c.id" /></el-select></el-form-item>
        <el-form-item label="教师"><el-select v-model="form.teacher_id" filterable style="width:100%"><el-option v-for="t in teachers" :key="t.id" :label="t.name" :value="t.id" /></el-select></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showForm=false">取消</el-button>
        <el-button type="primary" @click="handleSave" :loading="saving">{{ editing ? '保存修改' : '添加' }}</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import http from '@/api'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
const auth = useAuthStore()

const viewMode = ref('view')
const classes = ref([]); const teachers = ref([]); const courses = ref([])
const schedules = ref([]); const loading = ref(false); const fClass = ref(null)
const classInfo = ref(null); const showForm = ref(false); const editing = ref(false); const saving = ref(false)

const form = ref({ school_id: 1, class_id: null, course_id: null, teacher_id: null, day_of_week: 1, period_number: 1 })
const periodLabels = ['早读','第一节','第二节','第三节','第四节','午休','第五节','第六节','第七节','第八节','晚自习一','晚自习二','晚自习三']
const periods = [1,2,3,4,5,6,7,8,9,10,11,12,13]

function getCell(day, period) {
  const s = schedules.value.find(s => s.day_of_week === day && s.period_number === period)
  if (s) {
    const cn = courses.value.find(c => c.id === s.course_id)?.name || '课程' + s.course_id
    const tn = teachers.value.find(t => t.id === s.teacher_id)?.name || '教师' + s.teacher_id
    return { ...s, course_name: cn, teacher_name: tn }
  }
  return null
}

async function load() {
  if (!fClass.value) return
  loading.value = true; schedules.value = []
  try {
    const [cr, sr] = await Promise.all([
      http.get(`/classes/${fClass.value}`),
      http.get('/schedules', { params: { class_id: fClass.value } }),
    ])
    classInfo.value = cr.data; schedules.value = sr.data
  } catch (e) { console.error(e) } finally { loading.value = false }
}

function openAdd(day, period) {
  editing.value = false
  form.value = { school_id: auth.schoolId || 1, class_id: fClass.value, course_id: null, teacher_id: null, day_of_week: day, period_number: period }
  showForm.value = true
}
function openEdit(s) {
  editing.value = s.id
  form.value = { school_id: auth.schoolId || 1, class_id: fClass.value, course_id: s.course_id, teacher_id: s.teacher_id, day_of_week: s.day_of_week, period_number: s.period_number }
  showForm.value = true
}

async function handleSave() {
  if (!form.value.course_id || !form.value.teacher_id) { ElMessage.warning('请选择课程和教师'); return }
  saving.value = true
  try {
    if (editing.value) {
      await http.put(`/schedules/${editing.value}`, form.value)
      ElMessage.success('课表已更新')
    } else {
      await http.post('/schedules', form.value)
      ElMessage.success('排课已添加')
    }
    showForm.value = false; load()
  } catch (e) { ElMessage.error(e.response?.data?.detail || '操作失败') } finally { saving.value = false }
}

async function handleDelete(id) {
  try {
    await ElMessageBox.confirm('确认删除这条排课记录？', '提示', { type: 'warning' })
    await http.delete(`/schedules/${id}`)
    ElMessage.success('已删除'); load()
  } catch (e) { if (e !== 'cancel') ElMessage.error('删除失败') }
}

onMounted(async () => {
  try {
    const [cr, tr, cour] = await Promise.all([http.get('/classes'), http.get('/teachers'), http.get('/courses')])
    classes.value = cr.data; teachers.value = tr.data; courses.value = cour.data
  } catch {}
})
</script>

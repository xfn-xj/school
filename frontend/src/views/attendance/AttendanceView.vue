<template>
  <div><h2>考勤管理</h2>
    <el-card>
      <div style="margin-bottom:16px;display:flex;gap:12px;flex-wrap:wrap;align-items:center">
        <el-date-picker v-model="queryDate" type="date" placeholder="选择日期" value-format="YYYY-MM-DD" @change="load" />
        <el-select v-model="fClass" placeholder="班级" clearable @change="load" style="width:150px">
          <el-option v-for="c in classes" :key="c.id" :label="c.grade+c.name" :value="c.id" />
        </el-select>
        <el-select v-model="fPeriod" placeholder="时段" clearable @change="load" style="width:100px">
          <el-option label="上午" value="morning" /><el-option label="下午" value="afternoon" /><el-option label="晚上" value="evening" />
        </el-select>
        <el-button @click="load">查询</el-button>
        <el-button type="primary" @click="showBatch=true">批量晨检</el-button>
      </div>
      <el-dialog v-model="showBatch" title="批量晨检" width="600px">
        <el-form :model="batchForm">
          <el-form-item label="班级"><el-select v-model="batchForm.class_id" @change="loadBatchStudents"><el-option v-for="c in classes" :key="c.id" :label="c.grade+c.name" :value="c.id" /></el-select></el-form-item>
          <el-form-item label="日期"><el-date-picker v-model="batchForm.date" type="date" value-format="YYYY-MM-DD" /></el-form-item>
        </el-form>
        <el-table :data="batchStudents" max-height="400">
          <el-table-column prop="name" label="姓名" width="100" />
          <el-table-column label="状态">
            <template #default="{ $index }">
              <el-select v-model="batchForm.records[$index].status">
                <el-option label="正常" value="present" /><el-option label="迟到" value="late" />
                <el-option label="缺勤" value="absent" /><el-option label="请假" value="leave" /><el-option label="病假" value="sick" />
              </el-select>
            </template>
          </el-table-column>
        </el-table>
        <template #footer><el-button type="primary" @click="handleBatch">提交晨检</el-button></template>
      </el-dialog>
      <el-table :data="list" stripe v-loading="loading">
        <el-table-column prop="date" label="日期" width="110" />
        <el-table-column label="学生" width="130">
          <template #default="{row}">{{ sn(row.student_id) }}</template>
        </el-table-column>
        <el-table-column prop="period" label="时段" :formatter="(r)=>pMap[r.period]||r.period" width="60" />
        <el-table-column prop="status" label="状态" width="80">
          <template #default="{row}"><el-tag :type="sMap[row.status]?.type">{{ sMap[row.status]?.label || row.status }}</el-tag></template>
        </el-table-column>
        <el-table-column prop="remark" label="备注" />
      </el-table>
    </el-card>
  </div>
</template>
<script setup>
import { ref, reactive, onMounted } from 'vue'
import http from '@/api'
import { ElMessage } from 'element-plus'
const list = ref([]); const classes = ref([]); const students = ref([]); const loading = ref(false)
const queryDate = ref(''); const fClass = ref(null); const fPeriod = ref('')
const showBatch = ref(false); const batchStudents = ref([])
const pMap = { morning: '上午', afternoon: '下午', evening: '晚上' }
const sMap = { present: { label: '正常', type: 'success' }, late: { label: '迟到', type: 'warning' }, absent: { label: '缺勤', type: 'danger' }, leave: { label: '请假', type: 'info' }, sick: { label: '病假', type: '' } }
const batchForm = reactive({ class_id: null, date: '', records: [] })
function sn(id) { const s = students.value.find(s => s.id === id); return s ? `${s.name}(${s.student_no})` : id }
async function load() {
  loading.value = true
  try {
    const p = { class_id: fClass.value || undefined, period: fPeriod.value || undefined }
    if (queryDate.value) { p.start_date = queryDate.value; p.end_date = queryDate.value }
    const r = await http.get('/attendance/records', { params: p }); list.value = r.data
  } finally { loading.value = false }
}
async function loadBatchStudents() {
  if (!batchForm.class_id) return
  const r = await http.get('/students', { params: { class_id: batchForm.class_id } })
  batchStudents.value = r.data
  batchForm.records = r.data.map(s => ({ student_id: s.id, status: 'present' }))
}
async function handleBatch() {
  try { await http.post('/attendance/batch', batchForm); ElMessage.success('晨检提交成功'); showBatch.value = false; load() } catch {} }
onMounted(async () => {
  try { const [cr, sr] = await Promise.all([http.get('/classes'), http.get('/students')]); classes.value = cr.data; students.value = sr.data } catch {}
  load()
})
</script>

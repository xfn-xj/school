<template>
  <div>
    <h2 style="margin-bottom:12px">学生管理</h2>
    <el-card shadow="hover" body-style="padding:12px">
      <!-- 工具栏 -->
      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px">
        <el-button size="small" type="primary" @click="showForm=true">新增学生</el-button>
        <el-input v-model="keyword" placeholder="姓名/学号" style="width:180px" clearable @clear="load" size="small" />
        <el-select v-model="fClass" placeholder="班级" clearable @change="load" style="width:140px" size="small">
          <el-option v-for="c in classes" :key="c.id" :label="c.grade+c.name" :value="c.id" />
        </el-select>
        <el-button size="small" @click="load">查询</el-button>
      </div>
      <!-- 表单 -->
      <el-form v-if="showForm" :model="form" inline size="small" style="margin-bottom:10px;padding:10px;background:#fafafa;border-radius:6px">
        <el-form-item label="姓名"><el-input v-model="form.name" style="width:120px" /></el-form-item>
        <el-form-item label="性别"><el-select v-model="form.gender" style="width:90px"><el-option label="男" value="男" /><el-option label="女" value="女" /></el-select></el-form-item>
        <el-form-item label="学号"><el-input v-model="form.student_no" style="width:120px" /></el-form-item>
        <el-form-item label="班级"><el-select v-model="form.class_id" style="width:130px"><el-option v-for="c in classes" :key="c.id" :label="c.grade+c.name" :value="c.id" /></el-select></el-form-item>
        <el-form-item><el-button type="primary" @click="handleSave">保存</el-button><el-button @click="showForm=false">取消</el-button></el-form-item>
      </el-form>
      <!-- 表格 -->
      <el-table :data="list" stripe v-loading="loading" size="small" style="width:100%">
        <el-table-column prop="id" label="ID" width="50" />
        <el-table-column prop="student_no" label="学号" width="100" />
        <el-table-column prop="name" label="姓名" />
        <el-table-column prop="gender" label="性别" width="60" />
        <el-table-column label="班级" width="100">
          <template #default="{row}">{{ className(row.class_id) }}</template>
        </el-table-column>
        <el-table-column label="班主任" width="90">
          <template #default="{row}">{{ headTeacherName(row.class_id) }}</template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="70" />
        <el-table-column label="操作" width="170">
          <template #default="{row}">
            <el-button size="small" link @click="editRow=row;showForm=true;Object.assign(form,{name:row.name,gender:row.gender,student_no:row.student_no,class_id:row.class_id})">编辑</el-button>
            <el-popconfirm title="确认删除？" @confirm="handleDelete(row.id)"><template #reference><el-button size="small" type="danger" link>删除</el-button></template></el-popconfirm>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>
<script setup>
import { ref, reactive, onMounted } from 'vue'
import http from '@/api'
import { ElMessage } from 'element-plus'
const list = ref([]); const classes = ref([]); const teachers = ref([]); const loading = ref(false)
const showForm = ref(false); const editRow = ref(null); const keyword = ref(''); const fClass = ref(null)
const form = reactive({ name: '', gender: '男', student_no: '', class_id: null, school_id: 1 })
function className(id) { const c = classes.value.find(c => c.id === id); return c ? c.grade + c.name : '-' }
function headTeacherName(cid) {
  const c = classes.value.find(c => c.id === cid)
  if (!c || !c.head_teacher_id) return '-'
  const t = teachers.value.find(t => t.id === c.head_teacher_id)
  return t ? t.name : '-'
}
async function load() {
  loading.value = true
  try { const r = await http.get('/students', { params: { keyword: keyword.value || undefined, class_id: fClass.value || undefined } }); list.value = r.data } finally { loading.value = false }
}
async function handleSave() {
  try {
    if (editRow.value) { await http.put(`/students/${editRow.value.id}`, form) } else { await http.post('/students', form) }
    ElMessage.success('操作成功'); showForm.value = false; editRow.value = null; load()
  } catch {} }
async function handleDelete(id) { try { await http.delete(`/students/${id}`); ElMessage.success('已删除'); load() } catch {} }
onMounted(async () => { try { const [cr, tr] = await Promise.all([http.get('/classes'), http.get('/teachers')]); classes.value = cr.data; teachers.value = tr.data } catch {}; load() })
</script>

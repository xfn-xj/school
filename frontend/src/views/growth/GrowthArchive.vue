<template>
  <div><h2>成长档案</h2>
    <el-card>
      <div style="margin-bottom:16px;display:flex;gap:12px;flex-wrap:wrap">
        <el-select v-model="fStudent" placeholder="选择学生" filterable style="width:200px" @change="load">
          <el-option v-for="s in students" :key="s.id" :label="`${s.name}(${s.student_no})`" :value="s.id" />
        </el-select>
        <el-select v-model="fCategory" placeholder="分类" clearable @change="load" style="width:120px">
          <el-option v-for="(label,key) in categories" :key="key" :label="label" :value="key" />
        </el-select>
        <el-button @click="load">查询</el-button>
        <el-button v-if="authStore.role!=='guardian'&&authStore.role!=='student'" type="primary" @click="showForm=true">记录事件</el-button>
      </div>
      <el-dialog v-model="showForm" title="记录成长事件" width="500px">
        <el-form :model="form" label-width="80px">
          <el-form-item label="学生"><el-select v-model="form.student_id" filterable style="width:100%"><el-option v-for="s in students" :key="s.id" :label="`${s.name}(${s.student_no})`" :value="s.id" /></el-select></el-form-item>
          <el-form-item label="分类"><el-select v-model="form.category"><el-option v-for="(label,key) in categories" :key="key" :label="label" :value="key" /></el-select></el-form-item>
          <el-form-item label="标题"><el-input v-model="form.title" /></el-form-item>
          <el-form-item label="描述"><el-input v-model="form.description" type="textarea" /></el-form-item>
          <el-form-item label="教师备注"><el-input v-model="form.teacher_notes" type="textarea" /></el-form-item>
        </el-form>
        <template #footer><el-button type="primary" @click="handleCreate">保存</el-button></template>
      </el-dialog>
      <el-table :data="list" stripe v-loading="loading" v-if="fStudent">
        <el-table-column prop="category" label="分类" width="80" :formatter="r=>categories[r.category]||r.category" />
        <el-table-column prop="title" label="标题" min-width="150" />
        <el-table-column prop="description" label="描述" min-width="180" show-overflow-tooltip />
        <el-table-column prop="teacher_notes" label="教师备注" min-width="150" show-overflow-tooltip />
        <el-table-column prop="created_at" label="时间" width="160" />
      </el-table>
      <div v-if="!fStudent" style="text-align:center;padding:40px;color:#909399">请先选择学生</div>
    </el-card>
  </div>
</template>
<script setup>
import { ref, onMounted } from 'vue'
import http from '@/api'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
const authStore = useAuthStore()
const categories = { moral:'德育', academic:'学业', sports:'体育', art:'美育', labor:'劳动', reading:'阅读', practice:'社会实践' }
const list = ref([]); const students = ref([]); const loading = ref(false)
const fStudent = ref(null); const fCategory = ref(''); const showForm = ref(false)
const form = ref({ student_id: '', category: 'moral', title: '', description: '', teacher_notes: '' })
async function load() {
  if (!fStudent.value) return
  loading.value = true
  try { const r = await http.get('/growth', { params: { student_id: fStudent.value, category: fCategory.value || undefined } }); list.value = r.data } finally { loading.value = false }
}
async function handleCreate() { try { await http.post('/growth', form.value); ElMessage.success('记录成功'); showForm.value = false; load() } catch {} }
onMounted(async () => {
  try { const r = await http.get('/students'); students.value = r.data } catch {}
})
</script>

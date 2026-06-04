<template>
  <div><h2>教师管理</h2>
    <el-card>
      <el-button type="primary" style="margin-bottom:16px" @click="showForm=true">新增教师</el-button>
      <el-form v-if="showForm" :model="form" inline>
        <el-form-item label="姓名"><el-input v-model="form.name" /></el-form-item>
        <el-form-item label="科目"><el-input v-model="form.subject" /></el-form-item>
        <el-form-item label="职称"><el-input v-model="form.title" /></el-form-item>
        <el-form-item label="电话"><el-input v-model="form.phone" /></el-form-item>
        <el-form-item><el-button type="primary" @click="handleSave">保存</el-button><el-button @click="showForm=false">取消</el-button></el-form-item>
      </el-form>
      <el-table :data="list" stripe v-loading="loading">
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column prop="name" label="姓名" />
        <el-table-column prop="subject" label="科目" />
        <el-table-column prop="title" label="职称" />
        <el-table-column prop="phone" label="电话" />
        <el-table-column label="操作" width="200">
          <template #default="{row}">
            <el-button size="small" @click="editRow=row;showForm=true;Object.assign(form,row)">编辑</el-button>
            <el-popconfirm title="确认删除？" @confirm="handleDelete(row.id)"><template #reference><el-button size="small" type="danger">删除</el-button></template></el-popconfirm>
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
const list = ref([]); const loading = ref(false); const showForm = ref(false); const editRow = ref(null)
const form = reactive({ name: '', subject: '', title: '', phone: '', school_id: 1 })
async function load() { loading.value = true; try { const r = await http.get('/teachers'); list.value = r.data } finally { loading.value = false } }
async function handleSave() {
  try { if (editRow.value) { await http.put(`/teachers/${editRow.value.id}`, form) } else { await http.post('/teachers', form) }
    ElMessage.success('操作成功'); showForm.value = false; editRow.value = null; load()
  } catch {} }
async function handleDelete(id) { try { await http.delete(`/teachers/${id}`); ElMessage.success('已删除'); load() } catch {} }
onMounted(load)
</script>

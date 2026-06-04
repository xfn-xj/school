<template>
  <div><h2>学校管理</h2>
    <el-card>
      <div style="margin-bottom:16px"><el-button size="small" type="primary" @click="showForm=!showForm">新增学校</el-button></div>
      <el-form v-if="showForm" :model="form" inline>
        <el-form-item label="学校名称"><el-input v-model="form.name" /></el-form-item>
        <el-form-item label="省份"><el-input v-model="form.province" style="width:120px" /></el-form-item>
        <el-form-item label="城市"><el-input v-model="form.city" style="width:120px" /></el-form-item>
        <el-form-item label="类型"><el-select v-model="form.type"><el-option label="初中" value="初中" /><el-option label="小学" value="小学" /><el-option label="高中" value="高中" /></el-select></el-form-item>
        <el-form-item><el-button type="primary" @click="handleSave">保存</el-button><el-button @click="showForm=false">取消</el-button></el-form-item>
      </el-form>
      <el-table :data="list" stripe v-loading="loading">
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column prop="name" label="学校名称" />
        <el-table-column prop="province" label="省份" width="100" />
        <el-table-column prop="city" label="城市" width="100" />
        <el-table-column prop="type" label="类型" width="80" />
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
const form = reactive({ name: '', province: '', city: '', district: '', type: '' })
async function load() { loading.value = true; try { const r = await http.get('/schools'); list.value = r.data } finally { loading.value = false } }
async function handleSave() {
  try { if (editRow.value) { await http.put(`/schools/${editRow.value.id}`, form) } else { await http.post('/schools', form) }
    ElMessage.success('操作成功'); showForm.value = false; editRow.value = null; Object.assign(form, { name: '', province: '', city: '', district: '', type: '' }); load()
  } catch {} }
async function handleDelete(id) { try { await http.delete(`/schools/${id}`); ElMessage.success('已删除'); load() } catch {} }
onMounted(load)
</script>

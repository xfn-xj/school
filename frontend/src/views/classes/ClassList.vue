<template>
  <div><h2>班级管理</h2>
    <el-card>
      <div style="margin-bottom:16px"><el-button size="small" type="primary" @click="showForm=true">新增班级</el-button></div>
      <el-form v-if="showForm" :model="form" inline>
        <el-form-item label="年级"><el-select v-model="form.grade"><el-option label="初一" value="初一" /><el-option label="初二" value="初二" /><el-option label="初三" value="初三" /></el-select></el-form-item>
        <el-form-item label="班级名称"><el-input v-model="form.name" style="width:120px" /></el-form-item>
        <el-form-item label="学年"><el-input v-model="form.academic_year" style="width:120px" placeholder="2025-2026" /></el-form-item>
        <el-form-item><el-button type="primary" @click="handleSave">保存</el-button><el-button @click="showForm=false">取消</el-button></el-form-item>
      </el-form>
      <el-table :data="list" stripe v-loading="loading">
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column prop="grade" label="年级" width="80" />
        <el-table-column prop="name" label="班级名称" />
        <el-table-column label="班主任" width="120">
          <template #default="{row}">{{ teacherName(row.head_teacher_id) }}</template>
        </el-table-column>
        <el-table-column label="学生数" width="70" align="center">
          <template #default="{row}">{{ studentCount(row.id) }}</template>
        </el-table-column>
        <el-table-column prop="academic_year" label="学年" width="120" />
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
const list = ref([]); const teachers = ref([]); const students = ref([]); const loading = ref(false); const showForm = ref(false); const editRow = ref(null)
const form = reactive({ school_id: 1, grade: '', name: '', academic_year: '' })
function teacherName(id) { const t = teachers.value.find(t => t.id === id); return t ? t.name : id }
function studentCount(cid) { return students.value.filter(s => s.class_id === cid).length }
async function load() { loading.value = true; try { const [cr, tr, sr] = await Promise.all([http.get('/classes'), http.get('/teachers'), http.get('/students')]); list.value = cr.data; teachers.value = tr.data; students.value = sr.data } finally { loading.value = false } }
async function handleSave() {
  try { if (editRow.value) { await http.put(`/classes/${editRow.value.id}`, form) } else { await http.post('/classes', form) }
    ElMessage.success('操作成功'); showForm.value = false; editRow.value = null; Object.assign(form, { school_id: 1, grade: '', name: '', academic_year: '' }); load()
  } catch {} }
async function handleDelete(id) { try { await http.delete(`/classes/${id}`); ElMessage.success('已删除'); load() } catch {} }
onMounted(load)
</script>

<template>
  <div><h2>请假审批</h2>
    <el-card>
      <div style="margin-bottom:16px;display:flex;gap:12px">
        <el-select v-model="fStatus" placeholder="状态" clearable @change="load" style="width:120px">
          <el-option label="待审批" value="pending" /><el-option label="已通过" value="approved" /><el-option label="已驳回" value="rejected" />
        </el-select>
        <el-button @click="load">查询</el-button>
      </div>
      <el-table :data="list" stripe v-loading="loading">
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column label="学生" width="130">
          <template #default="{row}">{{ sn(row.student_id) }}</template>
        </el-table-column>
        <el-table-column prop="start_time" label="开始时间" width="160" />
        <el-table-column prop="end_time" label="结束时间" width="160" />
        <el-table-column prop="reason" label="原因" min-width="150" show-overflow-tooltip />
        <el-table-column prop="status" label="状态" width="80">
          <template #default="{row}"><el-tag :type="row.status==='approved'?'success':row.status==='rejected'?'danger':'warning'">{{ {pending:'待审批',approved:'已通过',rejected:'已驳回'}[row.status]||row.status }}</el-tag></template>
        </el-table-column>
        <el-table-column label="操作" width="180" v-if="authStore.role !== 'guardian'">
          <template #default="{row}">
            <el-button v-if="row.status==='pending'" size="small" type="success" @click="handleApprove(row.id,'approve')">通过</el-button>
            <el-button v-if="row.status==='pending'" size="small" type="danger" @click="handleApprove(row.id,'reject')">驳回</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-button v-if="authStore.role==='guardian'" type="primary" style="margin-top:16px" @click="showForm=true">提交请假</el-button>
      <el-dialog v-model="showForm" title="提交请假" width="500px">
        <el-form :model="leaveForm" label-width="80px">
          <el-form-item label="学生"><el-select v-model="leaveForm.student_id" filterable style="width:100%"><el-option v-for="s in students" :key="s.id" :label="`${s.name}(${s.student_no})`" :value="s.id" /></el-select></el-form-item>
          <el-form-item label="开始时间"><el-date-picker v-model="leaveForm.start_time" type="datetime" value-format="YYYY-MM-DDTHH:mm:ssZ" /></el-form-item>
          <el-form-item label="结束时间"><el-date-picker v-model="leaveForm.end_time" type="datetime" value-format="YYYY-MM-DDTHH:mm:ssZ" /></el-form-item>
          <el-form-item label="原因"><el-input v-model="leaveForm.reason" type="textarea" /></el-form-item>
        </el-form>
        <template #footer><el-button type="primary" @click="handleSubmitLeave">提交</el-button></template>
      </el-dialog>
    </el-card>
  </div>
</template>
<script setup>
import { ref, onMounted } from 'vue'
import http from '@/api'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
const authStore = useAuthStore()
const list = ref([]); const students = ref([]); const loading = ref(false); const fStatus = ref('pending')
const showForm = ref(false)
const leaveForm = ref({ student_id: '', start_time: '', end_time: '', reason: '' })
function sn(id) { const s = students.value.find(s => s.id === id); return s ? `${s.name}(${s.student_no})` : id }
async function load() {
  loading.value = true
  try { const r = await http.get('/leave-requests', { params: { status: fStatus.value || undefined } }); list.value = r.data } finally { loading.value = false }
}
async function handleApprove(id, action) {
  try { await http.post(`/leave-requests/${id}/approve`, { action }); ElMessage.success('操作成功'); load() } catch {} }
async function handleSubmitLeave() {
  try { await http.post('/leave-requests', leaveForm.value); ElMessage.success('提交成功'); showForm.value = false; load() } catch {} }
onMounted(async () => { try { const r = await http.get('/students'); students.value = r.data } catch {}; load() })
</script>

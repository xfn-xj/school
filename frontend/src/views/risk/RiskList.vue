<template>
  <div><h2>风险工单</h2>
    <el-card>
      <div style="margin-bottom:16px;display:flex;gap:12px;flex-wrap:wrap">
        <el-button type="primary" @click="showForm=true">提交风险线索</el-button>
        <el-select v-model="fType" placeholder="风险类型" clearable @change="load" style="width:150px">
          <el-option v-for="(l,k) in riskTypes" :key="k" :label="l" :value="k" />
        </el-select>
        <el-select v-model="fStatus" placeholder="状态" clearable @change="load" style="width:120px">
          <el-option label="待处理" value="open" /><el-option label="已分派" value="assigned" />
          <el-option label="处理中" value="processing" /><el-option label="已解决" value="resolved" /><el-option label="已关闭" value="closed" />
        </el-select>
        <el-button @click="load">查询</el-button>
      </div>
      <el-dialog v-model="showForm" title="提交风险线索" width="500px">
        <el-form :model="form" label-width="90px">
          <el-form-item label="风险类型"><el-select v-model="form.risk_type"><el-option v-for="(l,k) in riskTypes" :key="k" :label="l" :value="k" /></el-select></el-form-item>
          <el-form-item label="标题"><el-input v-model="form.title" /></el-form-item>
          <el-form-item label="描述"><el-input v-model="form.description" type="textarea" /></el-form-item>
          <el-form-item label="严重程度"><el-select v-model="form.severity"><el-option label="低" value="low" /><el-option label="中" value="medium" /><el-option label="高" value="high" /><el-option label="严重" value="critical" /></el-select></el-form-item>
          <el-form-item label="关联学生"><el-select v-model="form.student_id" filterable clearable placeholder="可选" style="width:100%"><el-option v-for="s in students" :key="s.id" :label="`${s.name}(${s.student_no})`" :value="s.id" /></el-select></el-form-item>
          <el-form-item v-if="authStore.role==='student'" label="匿名提交"><el-switch v-model="form.is_anonymous" /></el-form-item>
        </el-form>
        <template #footer><el-button type="primary" @click="handleCreate">提交</el-button></template>
      </el-dialog>
      <el-table :data="list" stripe v-loading="loading">
        <el-table-column prop="risk_type" label="类型" width="100" :formatter="r=>riskTypes[r.risk_type]||r.risk_type" />
        <el-table-column prop="title" label="标题" min-width="150" />
        <el-table-column prop="severity" label="严重程度" width="80">
          <template #default="{row}"><el-tag :type="{low:'info',medium:'warning',high:'danger',critical:'danger'}[row.severity]">{{ {low:'低',medium:'中',high:'高',critical:'严重'}[row.severity]||row.severity }}</el-tag></template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="80">
          <template #default="{row}"><el-tag :type="{open:'warning',assigned:'primary',processing:'',resolved:'success',closed:'info'}[row.status]">{{ {open:'待处理',assigned:'已分派',processing:'处理中',resolved:'已解决',closed:'已关闭'}[row.status]||row.status }}</el-tag></template>
        </el-table-column>
        <el-table-column prop="is_anonymous" label="匿名" width="60" :formatter="r=>r.is_anonymous?'是':'否'" />
        <el-table-column label="关联学生" width="150">
          <template #default="{row}">{{ row.student_id ? sn(row.student_id) : '-' }}</template>
        </el-table-column>
        <el-table-column label="操作" width="200">
          <template #default="{row}">
            <el-button size="small" @click="viewLog(row)">日志</el-button>
            <el-button v-if="canManage" size="small" type="primary" @click="openProcess(row)">处理</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-dialog v-model="showLog" title="处理日志" width="500px">
        <el-timeline>
          <el-timeline-item v-for="log in logs" :key="log.id" :timestamp="log.created_at">
            <p>{{ log.action }}: {{ log.comment || '无备注' }}</p>
          </el-timeline-item>
        </el-timeline>
      </el-dialog>
      <el-dialog v-model="showProcess" title="处理风险" width="400px">
        <el-form :model="processForm" label-width="80px">
          <el-form-item label="操作"><el-select v-model="processForm.action"><el-option label="开始处理" value="process" /><el-option label="解决" value="resolve" /><el-option label="关闭" value="close" /></el-select></el-form-item>
          <el-form-item label="备注"><el-input v-model="processForm.comment" type="textarea" /></el-form-item>
          <el-form-item label="处理结果"><el-input v-model="processForm.resolution" type="textarea" /></el-form-item>
        </el-form>
        <template #footer><el-button type="primary" @click="handleProcess">确认</el-button></template>
      </el-dialog>
    </el-card>
  </div>
</template>
<script setup>
import { ref, computed, onMounted } from 'vue'
import http from '@/api'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
const authStore = useAuthStore()
const riskTypes = { attendance_absent:'异常缺勤', bullying_report:'欺凌线索', health_issue:'健康异常', psychological_care:'心理关怀', safety_incident:'安全事件', device_hazard:'设备隐患', family_support:'家庭支持' }
const canManage = computed(() => ['system_admin','school_admin'].includes(authStore.role))
const list = ref([]); const students = ref([]); const loading = ref(false); const fType = ref(''); const fStatus = ref('')
const showForm = ref(false); const showLog = ref(false); const showProcess = ref(false); const logs = ref([])
const processRow = ref(null)
function sn(id) { const s = students.value.find(s => s.id === id); return s ? `${s.name}(${s.student_no})` : id }
const form = ref({ school_id: 1, risk_type: 'health_issue', title: '', description: '', severity: 'medium', student_id: null, is_anonymous: false })
const processForm = ref({ action: 'process', comment: '', resolution: '' })
async function load() {
  loading.value = true
  try {
    const r = await http.get('/risk-alerts', { params: { risk_type: fType.value || undefined, status: fStatus.value || undefined } })
    list.value = r.data
  } finally { loading.value = false }
}
async function handleCreate() { try { await http.post('/risk-alerts', form.value); ElMessage.success('提交成功'); showForm.value = false; load() } catch {} }
async function viewLog(row) {
  try { const r = await http.get(`/risk-alerts/${row.id}/logs`); logs.value = r.data; showLog.value = true } catch {} }
function openProcess(row) { processRow.value = row; processForm.value = { action:'process', comment:'', resolution:'' }; showProcess.value = true }
async function handleProcess() {
  try { await http.post(`/risk-alerts/${processRow.value.id}/process`, processForm.value); ElMessage.success('操作成功'); showProcess.value = false; load() } catch {} }
onMounted(async () => { try { const r = await http.get('/students'); students.value = r.data } catch {}; load() })
</script>

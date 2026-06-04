<template>
  <div><h2 style="margin-bottom:12px">🌱 学生成长护航计划</h2>
    <el-card shadow="hover">
      <div style="margin-bottom:12px;display:flex;gap:8px;flex-wrap:wrap">
        <el-select v-model="fStudent" placeholder="选择学生" filterable style="width:200px" size="small" @change="load">
          <el-option v-for="s in students" :key="s.id" :label="`${s.name}(${s.student_no})`" :value="s.id" />
        </el-select>
        <el-button size="small" @click="load">查询</el-button>
        <el-button v-if="canEdit" size="small" type="primary" @click="openCreate">＋ 创建护航计划</el-button>
      </div>

      <!-- 护航计划列表 -->
      <el-table :data="plans" stripe v-loading="loading" size="small" style="width:100%">
        <el-table-column prop="title" label="计划名称" min-width="150" />
        <el-table-column prop="goal" label="目标" min-width="200" show-overflow-tooltip />
        <el-table-column prop="priority" label="优先级" width="80">
          <template #default="{row}"><el-tag :type="row.priority==='high'?'danger':row.priority==='medium'?'warning':'info'" size="small">{{ {high:'高',medium:'中',low:'低'}[row.priority]||row.priority }}</el-tag></template>
        </el-table-column>
        <el-table-column label="状态" width="80">
          <template #default="{row}">{{ {active:'进行中',paused:'已暂停',completed:'已完成',archived:'已归档'}[row.status]||row.status }}</template>
        </el-table-column>
        <el-table-column label="AI草稿" width="70">
          <template #default="{row}"><el-tag v-if="row.ai_draft" type="warning" size="small">AI</el-tag><span v-else style="color:#909399">-</span></template>
        </el-table-column>
        <el-table-column label="操作" width="160">
          <template #default="{row}">
            <el-button v-if="row.ai_draft && canEdit" size="small" type="success" link @click="confirmPlan(row.id)">确认</el-button>
            <el-button size="small" type="primary" link @click="viewInterventions(row)">干预记录</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!loading && plans.length===0" description="暂无护航计划" />
    </el-card>

    <!-- 创建对话框 -->
    <el-dialog v-model="showForm" title="创建护航计划" width="550px">
      <el-form :model="form" label-width="80px">
        <el-form-item label="学生"><el-select v-model="form.student_id" filterable style="width:100%"><el-option v-for="s in students" :key="s.id" :label="`${s.name}(${s.student_no})`" :value="s.id" /></el-select></el-form-item>
        <el-form-item label="计划名称"><el-input v-model="form.title" /></el-form-item>
        <el-form-item label="目标"><el-input v-model="form.goal" type="textarea" :rows="3" /></el-form-item>
        <el-form-item label="行动项"><el-input v-model="form.action_items" type="textarea" :rows="3" placeholder="每行一项" /></el-form-item>
        <el-form-item label="优先级"><el-select v-model="form.priority" style="width:100%"><el-option label="高" value="high" /><el-option label="中" value="medium" /><el-option label="低" value="low" /></el-select></el-form-item>
      </el-form>
      <template #footer><el-button @click="showForm=false">取消</el-button><el-button type="primary" @click="handleCreate">创建</el-button></template>
    </el-dialog>

    <!-- 干预记录 -->
    <el-dialog v-model="showIntervention" :title="'干预记录 - '+(selectedPlan?.title||'')" width="600px">
      <div v-if="canEdit" style="margin-bottom:12px;display:flex;gap:8px">
        <el-select v-model="ivType" placeholder="类型" size="small" style="width:120px">
          <el-option label="谈话" value="conversation" /><el-option label="家访" value="home_visit" />
          <el-option label="表扬" value="reward" /><el-option label="阶段复盘" value="review" />
        </el-select>
        <el-input v-model="ivContent" placeholder="记录内容" size="small" style="flex:1" />
        <el-button size="small" type="primary" @click="addIntervention">添加</el-button>
      </div>
      <el-timeline>
        <el-timeline-item v-for="r in interventions" :key="r.id" :timestamp="r.created_at?.split('T')[0]||''">
          <p><b>{{ {conversation:'谈话',home_visit:'家访',group_activity:'小组活动',reward:'表扬',review:'复盘'}[r.record_type]||r.record_type }}</b>：{{ r.content }}</p>
        </el-timeline-item>
      </el-timeline>
      <el-empty v-if="interventions.length===0" description="暂无记录" />
    </el-dialog>
  </div>
</template>
<script setup>
import { ref, computed, onMounted } from 'vue'
import http from '@/api'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
const auth = useAuthStore()
const canEdit = computed(() => ['system_admin','school_admin','teacher'].includes(auth.role))
const students = ref([]); const plans = ref([]); const loading = ref(false)
const fStudent = ref(null); const showForm = ref(false); const showIntervention = ref(false); const selectedPlan = ref(null)
const interventions = ref([]); const ivType = ref('conversation'); const ivContent = ref('')
const form = ref({ student_id: null, title: '', goal: '', action_items: '', priority: 'medium' })

async function load() {
  loading.value = true
  try { const r = await http.get('/support/plans', { params: { student_id: fStudent.value || undefined } }); plans.value = r.data } finally { loading.value = false }
}
function openCreate() { form.value = { student_id: null, title: '', goal: '', action_items: '', priority: 'medium' }; showForm.value = true }
async function handleCreate() {
  try { await http.post('/support/plans', { ...form.value, ai_draft: true }); ElMessage.success('创建成功（AI 草稿，需教师确认）'); showForm.value = false; load() }
  catch (e) { ElMessage.error(e.response?.data?.detail || '创建失败') }
}
async function confirmPlan(id) {
  try { await http.put(`/support/plans/${id}/confirm`); ElMessage.success('已确认'); load() } catch {}
}
async function viewInterventions(plan) {
  selectedPlan.value = plan; showIntervention.value = true
  const r = await http.get('/support/interventions', { params: { student_id: plan.student_id } })
  interventions.value = r.data
}
async function addIntervention() {
  if (!ivContent.value) return
  try { await http.post('/support/interventions', { student_id: selectedPlan.value.student_id, plan_id: selectedPlan.value.id, record_type: ivType.value, content: ivContent.value })
    ElMessage.success('已添加'); ivContent.value = ''; viewInterventions(selectedPlan.value)
  } catch {}
}
onMounted(async () => { try { const r = await http.get('/students'); students.value = r.data } catch {} })
</script>

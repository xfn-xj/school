<template>
  <div>
    <h2>家长管理</h2>

    <!-- 绑定家长 -->
    <el-card shadow="hover" style="margin-bottom:20px">
      <template #header><span>绑定家长</span></template>
      <el-form :model="bindForm" label-width="100px" inline>
        <el-form-item label="学生">
          <el-select v-model="bindForm.student_id" filterable placeholder="选择学生" style="width:220px" @change="onStudentChange">
            <el-option v-for="s in students" :key="s.id" :label="`${s.name}(${s.student_no})`" :value="s.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="家长用户名">
          <el-input v-model="bindForm.username" placeholder="输入用户名" style="width:160px" />
        </el-form-item>
        <el-form-item label="姓名">
          <el-input v-model="bindForm.name" placeholder="家长姓名" style="width:140px" />
        </el-form-item>
        <el-form-item label="电话">
          <el-input v-model="bindForm.phone" placeholder="手机号" style="width:140px" />
        </el-form-item>
        <el-form-item label="关系">
          <el-select v-model="bindForm.relation" placeholder="关系" style="width:110px">
            <el-option label="父亲" value="父亲" /><el-option label="母亲" value="母亲" />
            <el-option label="爷爷" value="爷爷" /><el-option label="奶奶" value="奶奶" />
            <el-option label="外公" value="外公" /><el-option label="外婆" value="外婆" />
            <el-option label="其他" value="其他" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="handleBind" :loading="binding">确认绑定</el-button>
        </el-form-item>
      </el-form>
      <div v-if="bindResult" :style="{ color: bindResult.ok ? '#67C23A' : '#F56C6C', fontSize: '14px' }">{{ bindResult.msg }}</div>
      <div v-if="bindForm.student_id && currentStudentBindings.length > 0" style="margin-top:10px;padding:10px;background:#f0f9eb;border-radius:6px">
        <span style="font-weight:bold;color:#67C23A">当前学生已有家长：</span>
        <el-tag v-for="b in currentStudentBindings" :key="b.user_id" style="margin:2px 4px" type="success">
          {{ b.guardian_name }}({{ b.relation }}) - {{ b.phone || '无电话' }}
        </el-tag>
      </div>
    </el-card>

    <!-- 家长列表 -->
    <el-card shadow="hover">
      <template #header><span>所有家长绑定（{{ guardians.length }}）</span></template>
      <el-table :data="guardians" stripe v-loading="loading" style="width:100%">
        <el-table-column prop="username" label="用户名" width="130" />
        <el-table-column prop="guardian_name" label="姓名" width="90" />
        <el-table-column prop="phone" label="电话" width="130" />
        <el-table-column prop="relation" label="关系" width="70" />
        <el-table-column label="绑定学生" min-width="280">
          <template #default="{row}">
            <span v-if="row.students.length === 0" style="color:#909399">未绑定</span>
            <el-tag v-for="s in row.students" :key="s.student_id" style="margin:2px" size="small" type="info">
              {{ s.student_name }}({{ s.student_no }}) <span v-if="s.class_name">{{ s.class_name }}</span>
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="120" fixed="right">
          <template #default="{row}">
            <el-button size="small" type="primary" link @click="openEdit(row)">编辑</el-button>
            <el-button size="small" type="danger" link @click="handleDelete(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 编辑对话框 -->
      <el-dialog v-model="editVisible" title="修改绑定关系" width="500px">
        <el-form :model="editForm" label-width="100px">
          <el-form-item label="家长用户名"><el-input v-model="editForm.username" disabled /></el-form-item>
          <el-form-item label="姓名"><el-input v-model="editForm.name" /></el-form-item>
          <el-form-item label="电话"><el-input v-model="editForm.phone" /></el-form-item>
          <el-form-item label="关系"><el-select v-model="editForm.relation" style="width:100%">
            <el-option label="父亲" value="父亲" /><el-option label="母亲" value="母亲" />
            <el-option label="爷爷" value="爷爷" /><el-option label="奶奶" value="奶奶" />
            <el-option label="其他" value="其他" />
          </el-select></el-form-item>
          <el-form-item label="绑定学生"><el-select v-model="editForm.student_id" filterable style="width:100%">
            <el-option v-for="s in students" :key="s.id" :label="`${s.name}(${s.student_no})`" :value="s.id" />
          </el-select></el-form-item>
        </el-form>
        <template #footer>
          <el-button @click="editVisible=false">取消</el-button>
          <el-button type="primary" @click="saveEdit" :loading="saving">保存</el-button>
        </template>
      </el-dialog>
    </el-card>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import http from '@/api'
import { ElMessage, ElMessageBox } from 'element-plus'

const students = ref([])
const guardians = ref([])
const loading = ref(false)
const binding = ref(false)
const bindResult = ref(null)
const currentStudentBindings = ref([])

const bindForm = ref({
  student_id: null, username: '', name: '', phone: '', relation: '',
})

async function onStudentChange() {
  if (!bindForm.value.student_id) { currentStudentBindings.value = []; return }
  const related = guardians.value.filter(g =>
    g.students.some(s => s.student_id === bindForm.value.student_id)
  )
  currentStudentBindings.value = related.map(g => ({
    user_id: g.user_id, guardian_name: g.guardian_name,
    phone: g.phone, relation: g.relation,
  }))
}

async function handleBind() {
  if (!bindForm.value.student_id || !bindForm.value.username) {
    bindResult.value = { ok: false, msg: '请选择学生并填写家长用户名' }; return
  }
  binding.value = true; bindResult.value = null
  try {
    // 查找或创建家长用户
    let userId = null
    const r = await http.get('/auth/users', { params: { keyword: bindForm.value.username, role: 'guardian' } })
    if (r.data.length > 0) {
      userId = r.data[0].id
    } else {
      const cr = await http.post('/auth/users', {
        username: bindForm.value.username,
        password: 'Test@123456',
        role: 'guardian',
      })
      userId = cr.data.id
    }
    // 绑定家长到学生
    await http.post('/guardian/bindings', {
      guardian_user_id: userId,
      student_id: bindForm.value.student_id,
      name: bindForm.value.name || bindForm.value.username,
      phone: bindForm.value.phone,
      relation: bindForm.value.relation,
    })
    bindResult.value = { ok: true, msg: '绑定成功！' }
    bindForm.value = { student_id: null, username: '', name: '', phone: '', relation: '' }
    currentStudentBindings.value = []
    load()
  } catch (e) {
    bindResult.value = { ok: false, msg: e.response?.data?.detail || '绑定失败' }
  } finally { binding.value = false }
}

async function load() {
  loading.value = true
  try {
    const [s, g] = await Promise.all([http.get('/students'), http.get('/guardian/list')])
    students.value = s.data
    guardians.value = g.data
  } catch {} finally { loading.value = false }
}

// 编辑功能
const editVisible = ref(false)
const saving = ref(false)
const editForm = ref({})
const editingBindingId = ref(null)

function openEdit(row) {
  const bindingId = row.students?.[0]?.binding_id
  editingBindingId.value = bindingId
  editForm.value = {
    username: row.username,
    name: row.guardian_name,
    phone: row.phone,
    relation: row.relation,
    student_id: row.students?.[0]?.student_id || null,
  }
  editVisible.value = true
}

async function saveEdit() {
  saving.value = true
  try {
    await http.put(`/guardian/bindings/${editingBindingId.value}`, {
      student_id: editForm.value.student_id,
      name: editForm.value.name,
      phone: editForm.value.phone,
      relation: editForm.value.relation,
    })
    ElMessage.success('修改成功')
    editVisible.value = false
    load()
  } catch (e) { ElMessage.error(e.response?.data?.detail || '修改失败') }
  finally { saving.value = false }
}

async function handleDelete(row) {
  const bindingId = row.students?.[0]?.binding_id
  if (!bindingId) { ElMessage.warning('该家长没有绑定记录'); return }
  try {
    await ElMessageBox.confirm(`确认删除家长 ${row.username} 的绑定关系？`, '确认删除', { type: 'warning' })
    await http.delete(`/guardian/bindings/${bindingId}`)
    ElMessage.success('已删除')
    load()
  } catch (e) {
    if (e !== 'cancel') ElMessage.error(e.response?.data?.detail || '删除失败')
  }
}

onMounted(load)
</script>

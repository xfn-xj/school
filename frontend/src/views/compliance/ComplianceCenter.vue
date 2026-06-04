<template>
  <div><h2 style="margin-bottom:12px">⚖️ 未成年人数据合规中心</h2>
    <el-tabs v-model="tab">
      <!-- 监护人授权 -->
      <el-tab-pane label="📝 监护人授权" name="consent">
        <el-card shadow="hover">
          <div style="margin-bottom:12px;display:flex;gap:8px;flex-wrap:wrap">
            <el-button v-if="role==='guardian'" size="small" type="primary" @click="showConsentForm=true">新增授权</el-button>
          </div>
          <el-table :data="consents" stripe v-loading="loadingConsent" size="small">
            <el-table-column prop="student_id" label="学生ID" width="80" />
            <el-table-column prop="consent_type" label="授权类型" width="150" />
            <el-table-column prop="is_consented" label="状态" width="80">
              <template #default="{row}"><el-tag :type="row.is_consented?'success':'danger'" size="small">{{ row.is_consented?'已授权':'未授权' }}</el-tag></template>
            </el-table-column>
            <el-table-column prop="consented_at" label="授权时间" width="160" />
          </el-table>
        </el-card>
      </el-tab-pane>

      <!-- 敏感数据访问日志 -->
      <el-tab-pane label="🔒 敏感数据访问日志" name="access">
        <el-card shadow="hover">
          <div style="margin-bottom:12px;display:flex;gap:8px;flex-wrap:wrap">
            <el-button v-if="isAdmin" size="small" type="primary" @click="showAccessForm=true">记录访问</el-button>
          </div>
          <el-table :data="accessLogs" stripe v-loading="loadingAccess" size="small">
            <el-table-column prop="accessor_id" label="访问者" width="80" />
            <el-table-column prop="data_category" label="数据类型" width="130" />
            <el-table-column prop="student_id" label="学生ID" width="80" />
            <el-table-column prop="reason" label="访问原因" min-width="200" />
            <el-table-column prop="is_anonymized" label="脱敏" width="60">
              <template #default="{row}">{{ row.is_anonymized?'是':'否' }}</template>
            </el-table-column>
            <el-table-column prop="created_at" label="时间" width="160" />
          </el-table>
        </el-card>
      </el-tab-pane>

      <!-- 家庭行动卡 -->
      <el-tab-pane v-if="role==='guardian'" label="🏠 家庭行动卡" name="action">
        <el-card shadow="hover">
          <div style="margin-bottom:12px">
            <el-select v-model="actionStudent" placeholder="选择孩子" filterable style="width:200px" @change="loadActionCard">
              <el-option v-for="c in children" :key="c.student_id" :label="c.name" :value="c.student_id" />
            </el-select>
          </div>
          <div v-if="actionCard" style="padding:12px;background:#f0f9eb;border-radius:8px">
            <div style="font-size:16px;font-weight:bold;color:#67C23A;margin-bottom:8px">{{ actionCard.student_name }} 的本周行动卡</div>
            <div style="font-size:13px;color:#909399;margin-bottom:12px">本周出勤：正常{{ actionCard.summary?.attendance_normal }}次 · 异常{{ actionCard.summary?.absent }}次 · 成长事件{{ actionCard.summary?.growth_events }}次</div>
            <el-timeline>
              <el-timeline-item v-for="(a,i) in actionCard.action_card" :key="i" :timestamp="'建议 '+(i+1)" placement="top" :type="['primary','success','warning'][i]">
                <p style="font-size:14px">{{ a.suggestion }}</p>
              </el-timeline-item>
            </el-timeline>
            <div style="font-size:12px;color:#909399;margin-top:8px">{{ actionCard.disclaimer }}</div>
          </div>
          <el-empty v-else-if="actionStudent && !actionCard" description="暂无行动卡数据" />
          <div v-else-if="!actionStudent" style="text-align:center;padding:40px;color:#909399">请先选择孩子</div>
        </el-card>
      </el-tab-pane>
    </el-tabs>

    <!-- 授权对话框 -->
    <el-dialog v-model="showConsentForm" title="新增授权" width="400px">
      <el-form :model="consentForm" label-width="100px">
        <el-form-item label="学生ID"><el-input v-model="consentForm.student_id" type="number" /></el-form-item>
        <el-form-item label="授权类型"><el-select v-model="consentForm.consent_type" style="width:100%">
          <el-option label="照片使用" value="photo_use" /><el-option label="数据共享" value="data_share" />
          <el-option label="健康信息" value="health_info" /><el-option label="学业记录" value="academic_record" />
          <el-option label="行为记录" value="behavior_record" /><el-option label="AI 分析" value="ai_analysis" />
        </el-select></el-form-item>
        <el-form-item label="是否授权"><el-switch v-model="consentForm.is_consented" /></el-form-item>
      </el-form>
      <template #footer><el-button type="primary" @click="submitConsent">提交</el-button></template>
    </el-dialog>

    <!-- 访问日志对话框 -->
    <el-dialog v-model="showAccessForm" title="记录敏感数据访问" width="450px">
      <el-form :model="accessForm" label-width="100px">
        <el-form-item label="数据类型"><el-select v-model="accessForm.data_category" style="width:100%">
          <el-option label="行为记录" value="behavior_record" /><el-option label="健康信息" value="health_info" />
          <el-option label="心理记录" value="psychological_record" /><el-option label="家庭信息" value="family_info" />
          <el-option label="学业记录" value="academic_record" />
        </el-select></el-form-item>
        <el-form-item label="学生ID"><el-input v-model="accessForm.student_id" type="number" /></el-form-item>
        <el-form-item label="访问原因"><el-input v-model="accessForm.reason" type="textarea" :rows="3" /></el-form-item>
        <el-form-item label="脱敏处理"><el-switch v-model="accessForm.is_anonymized" /></el-form-item>
      </el-form>
      <template #footer><el-button type="primary" @click="submitAccess">提交</el-button></template>
    </el-dialog>
  </div>
</template>
<script setup>
import { ref, computed, onMounted } from 'vue'
import http from '@/api'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
const auth = useAuthStore()
const role = computed(() => auth.role)
const isAdmin = computed(() => ['system_admin','school_admin'].includes(auth.role))
const tab = ref('consent'); const showConsentForm = ref(false); const showAccessForm = ref(false)
const consents = ref([]); const accessLogs = ref([]); const loadingConsent = ref(false); const loadingAccess = ref(false)
const children = ref([]); const actionStudent = ref(null); const actionCard = ref(null)
const consentForm = ref({ student_id: null, consent_type: 'photo_use', is_consented: true })
const accessForm = ref({ data_category: 'behavior_record', student_id: null, reason: '', is_anonymized: false })

async function loadConsents() { loadingConsent.value = true; try { const r = await http.get('/compliance/consent'); consents.value = r.data } finally { loadingConsent.value = false } }
async function loadAccessLogs() { loadingAccess.value = true; try { const r = await http.get('/compliance/access-log'); accessLogs.value = r.data } finally { loadingAccess.value = false } }
async function submitConsent() { try { await http.post('/compliance/consent', consentForm.value); ElMessage.success('授权已记录'); showConsentForm.value = false; loadConsents() } catch {} }
async function submitAccess() { if (!accessForm.value.reason) { ElMessage.warning('请填写访问原因'); return }
  try { await http.post('/compliance/access-log', accessForm.value); ElMessage.success('已记录'); showAccessForm.value = false; loadAccessLogs() } catch {} }
async function loadActionCard() {
  if (!actionStudent.value) return
  try { const r = await http.get(`/guardian/children/${actionStudent.value}/weekly-action-card`); actionCard.value = r.data } catch {}
}

onMounted(async () => {
  loadConsents()
  if (isAdmin.value) loadAccessLogs()
  if (role.value === 'guardian') {
    try { const r = await http.get('/guardian/my-children'); children.value = r.data; if (r.data.length) actionStudent.value = r.data[0].student_id; loadActionCard() } catch {}
  }
})
</script>

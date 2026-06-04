<template>
  <div><h2>通知公告</h2>
    <el-card>
      <div style="margin-bottom:16px;display:flex;gap:8px;flex-wrap:wrap">
        <el-button v-if="canCreate" type="primary" @click="openCreate">发布通知</el-button>
      </div>
      <!-- 发布/编辑对话框 -->
      <el-dialog v-model="showForm" :title="editingId ? '编辑通知' : '发布通知'" width="550px">
        <el-form :model="form" label-width="80px">
          <el-form-item label="标题"><el-input v-model="form.title" /></el-form-item>
          <el-form-item label="内容"><el-input v-model="form.content" type="textarea" :rows="4" /></el-form-item>
          <el-form-item label="范围"><el-select v-model="form.target_type" style="width:100%">
            <el-option label="全校" value="school" /><el-option label="年级" value="grade" /><el-option label="班级" value="class" />
          </el-select></el-form-item>
          <el-form-item v-if="form.target_type==='grade'" label="年级"><el-input v-model="form.target_id" placeholder="例如：初一" /></el-form-item>
          <el-form-item v-if="form.target_type==='class'" label="班级"><el-select v-model="form.target_id" filterable style="width:100%"><el-option v-for="c in classes" :key="c.id" :label="c.grade+c.name" :value="c.id" /></el-select></el-form-item>
          <el-form-item label="附件">
            <el-upload
              :action="`/api/attachments/upload`"
              :headers="{Authorization: 'Bearer '+(authStore.token||'')}"
              :on-success="handleUploadSuccess"
              :on-error="()=>ElMessage.error('上传失败')"
              :show-file-list="false"
              style="width:100%"
            >
              <el-button size="small" type="primary">＋ 添加附件</el-button>
              <template #tip><div style="font-size:12px;color:#909399;display:inline;margin-left:8px">支持图片、Word、PDF，可添加多个</div></template>
            </el-upload>
            <!-- 已上传附件列表 -->
            <div v-if="fileList.length > 0" style="margin-top:6px">
              <div v-for="(f, i) in fileList" :key="i" style="display:flex;align-items:center;padding:4px 8px;background:#f5f7fa;border-radius:4px;margin-bottom:4px">
                <span style="font-size:13px;flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ getFileName(f) }}</span>
                <el-button size="small" type="danger" link @click="removeFile(i)">删除</el-button>
              </div>
            </div>
          </el-form-item>
        </el-form>
        <template #footer>
          <el-button @click="showForm=false">取消</el-button>
          <el-button type="primary" @click="handleSave" :loading="saving">{{ editingId ? '保存修改' : '发布' }}</el-button>
        </template>
      </el-dialog>
      <el-table :data="list" stripe v-loading="loading" @row-click="openDetail" style="cursor:pointer">
        <el-table-column prop="title" label="标题" min-width="160" />
        <el-table-column prop="content" label="内容" min-width="200" show-overflow-tooltip />
        <el-table-column label="附件" width="80" align="center">
          <template #default="{row}">
            <span v-if="row.attachment_url" style="font-size:13px">📎<span style="color:#909399;margin-left:2px">{{ row.attachment_url.split(',').length }}</span></span>
            <span v-else style="color:#dcdfe6">-</span>
          </template>
        </el-table-column>
        <el-table-column prop="target_type" label="范围" width="70" :formatter="r=>targetLabels[r.target_type]||r.target_type" />
        <el-table-column prop="created_at" label="时间" width="150" />
        <el-table-column label="操作" width="200">
          <template #default="{row}">
            <el-button size="small" type="primary" link @click.stop="openEdit(row)" v-if="canCreate">编辑</el-button>
            <el-button size="small" type="danger" link @click.stop="handleDelete(row.id)" v-if="canDelete">删除</el-button>
            <el-button size="small" link @click.stop="handleConfirm(row.id)" :disabled="confirmedIds.has(row.id)">确认</el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 查看详情对话框 -->
      <el-dialog v-model="showDetail" :title="detail?.title || '通知详情'" width="600px">
        <div v-if="detail" style="min-height:150px">
          <div style="font-size:13px;color:#909399;margin-bottom:12px">
            范围：{{ targetLabels[detail.target_type] || detail.target_type }}
            <span style="margin-left:16px">{{ detail.created_at }}</span>
          </div>
          <div style="font-size:15px;line-height:1.8;white-space:pre-wrap;color:#303133;margin-bottom:16px">{{ detail.content || '无内容' }}</div>
          <div v-if="detail.attachment_urls && detail.attachment_urls.length > 0">
            <el-divider />
            <div style="font-weight:bold;font-size:14px;margin-bottom:8px">附件列表（{{ detail.attachment_urls.length }}）</div>
            <div v-for="(url, idx) in detail.attachment_urls" :key="idx" style="display:flex;align-items:center;gap:8px;padding:6px 8px;background:#f5f7fa;border-radius:4px;margin-bottom:4px">
              <span style="font-size:14px;flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">📎 {{ getFileName(url) }}</span>
              <el-button size="small" type="primary" link @click="downloadFile(url)">下载</el-button>
            </div>
          </div>
        </div>
      </el-dialog>

    </el-card>
  </div>
</template>
<script setup>
import { ref, computed, onMounted } from 'vue'
import http from '@/api'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
const authStore = useAuthStore()
const targetLabels = { school:'全校', grade:'年级', class:'班级', student:'指定学生' }
const canCreate = computed(() => ['system_admin','school_admin','teacher'].includes(authStore.role))
const canDelete = computed(() => ['system_admin','school_admin'].includes(authStore.role))
const list = ref([]); const classes = ref([]); const loading = ref(false)
const showForm = ref(false); const showDetail = ref(false); const detail = ref(null)
const editingId = ref(null); const saving = ref(false); const confirmedIds = ref(new Set())
const form = ref({ school_id: 1, title: '', content: '', target_type: 'school', target_id: null })
const fileList = ref([])

function openDetail(row) {
  detail.value = { ...row, attachment_urls: row.attachment_url ? row.attachment_url.split(',').filter(Boolean) : [] }
  showDetail.value = true
}

function getFileName(url) {
  if (!url) return ''
  const parts = url.split('/')
  return parts[parts.length-1] || url
}
function isImage(url) { return /\.(jpg|jpeg|png|gif|bmp|webp|svg)$/i.test(url) }
function getAuthUrl(url) {
  const token = localStorage.getItem('hycampus_token') || ''
  return url + (url.includes('?') ? '&' : '?') + 'authorization=Bearer+' + encodeURIComponent(token)
}
async function previewFile(url) {
  previewUrl.value = url
  previewFullscreen.value = false
  const token = localStorage.getItem('hycampus_token') || ''
  const isImg = isImage(url)
}
async function downloadFile(url) {
  try {
    const token = localStorage.getItem('hycampus_token') || ''
    const r = await fetch(url, { headers: { 'Authorization': 'Bearer ' + token } })
    if (!r.ok) throw new Error('下载失败')
    const blob = await r.blob()
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = getFileName(url)
    document.body.appendChild(a); a.click(); document.body.removeChild(a)
    URL.revokeObjectURL(a.href)
  } catch (e) { alert('下载失败：' + e.message) }
}

function handleUploadSuccess(res) {
  const url = typeof res === 'string' ? res : (res.url || `/api/attachments/${res.id}`)
  fileList.value.push(url)
  if (fileList.value.length === 1) form.value.target_type = form.value.target_type || 'school'
  ElMessage.success('附件上传成功')
}

function removeFile(index) { fileList.value.splice(index, 1) }

function openCreate() {
  editingId.value = null
  form.value = { school_id: 1, title: '', content: '', target_type: 'school', target_id: null }
  fileList.value = []
  showForm.value = true
}

function openEdit(row) {
  editingId.value = row.id
  form.value = {
    school_id: row.school_id, title: row.title, content: row.content,
    target_type: row.target_type, target_id: row.target_id,
  }
  fileList.value = row.attachment_url ? row.attachment_url.split(',').filter(Boolean) : []
  showForm.value = true
}

async function handleSave() {
  saving.value = true
  try {
    const payload = { ...form.value, attachment_url: fileList.value.join(',') || null }
    if (editingId.value) { await http.put(`/notices/${editingId.value}`, payload); ElMessage.success('已更新') }
    else { await http.post('/notices', payload); ElMessage.success('发布成功') }
    showForm.value = false; editingId.value = null; fileList.value = []; load()
  } catch (e) { ElMessage.error(e.response?.data?.detail || '操作失败') }
  finally { saving.value = false }
}

async function handleDelete(id) {
  try { await ElMessageBox.confirm('确认删除此通知？', '提示', { type: 'warning' })
    await http.delete(`/notices/${id}`); ElMessage.success('已删除'); load()
  } catch (e) { if (e !== 'cancel') ElMessage.error('删除失败') }
}

async function load() { loading.value = true; try { const r = await http.get('/notices'); list.value = r.data } finally { loading.value = false } }
async function handleConfirm(id) { try { await http.post(`/notices/${id}/confirm`); ElMessage.success('已确认'); confirmedIds.value.add(id) } catch {} }
onMounted(async () => { try { const r = await http.get('/classes'); classes.value = r.data } catch {}; load() })
</script>

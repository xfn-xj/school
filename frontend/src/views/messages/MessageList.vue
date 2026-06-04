<template>
  <div>
    <h2 style="margin-bottom:12px">💬 消息中心</h2>

    <el-row :gutter="12">
      <!-- 消息列表 -->
      <el-col :span="16">
        <el-card shadow="hover" body-style="padding:0">
          <el-table :data="list" stripe v-loading="loading" size="small" @row-click="openDetail" style="cursor:pointer">
            <el-table-column width="40">
              <template #default="{row}"><span v-if="!readSet.has(row.id)" style="display:inline-block;width:8px;height:8px;background:#409EFF;border-radius:50%"></span></template>
            </el-table-column>
            <el-table-column prop="title" label="标题" min-width="200">
              <template #default="{row}"><span :style="{fontWeight: readSet.has(row.id)?'normal':'bold'}">{{ row.title }}</span></template>
            </el-table-column>
            <el-table-column prop="message_type" label="类型" width="80">
              <template #default="{row}"><el-tag size="small">{{ {notice:'通知',approval:'审批',system:'系统'}[row.message_type]||row.message_type }}</el-tag></template>
            </el-table-column>
            <el-table-column label="时间" width="140">
              <template #default="{row}">{{ row.created_at?.split('T')[0] || '' }}</template>
            </el-table-column>
            <el-table-column label="操作" width="80" @click.stop>
              <template #default="{row}">
                <el-button size="small" type="danger" link @click.stop="handleDelete(row.id)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
          <el-empty v-if="!loading && list.length===0" description="暂无消息" />
        </el-card>
      </el-col>

      <!-- 消息详情 -->
      <el-col :span="8">
        <el-card shadow="hover" v-if="detail">
          <template #header><span style="font-weight:bold">{{ detail.title }}</span></template>
          <div style="font-size:13px;color:#606266;white-space:pre-wrap;min-height:100px">{{ detail.content || '无内容' }}</div>
          <div style="margin-top:16px;font-size:12px;color:#909399">{{ detail.created_at }}</div>
        </el-card>
        <el-card v-else shadow="hover">
          <div style="text-align:center;padding:40px;color:#909399">点击左侧消息查看详情</div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import http from '@/api'
import { ElMessage, ElMessageBox } from 'element-plus'
const list = ref([]); const loading = ref(false); const detail = ref(null); const readSet = ref(new Set())

async function load() {
  loading.value = true
  try { const r = await http.get('/messages'); list.value = r.data } catch {} finally { loading.value = false }
}

async function openDetail(row) {
  detail.value = row
  readSet.value.add(row.id)
  try { await http.put(`/messages/${row.id}/read`) } catch {}
}

async function handleDelete(id) {
  try {
    await ElMessageBox.confirm('确认删除此消息？', '提示', { type: 'warning' })
    await http.delete(`/messages/${id}`)
    ElMessage.success('已删除')
    if (detail.value?.id === id) detail.value = null
    load()
  } catch (e) { if (e !== 'cancel') ElMessage.error('删除失败') }
}

onMounted(load)
</script>

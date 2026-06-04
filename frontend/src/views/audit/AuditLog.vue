<template>
  <div><h2>审计日志</h2>
    <el-card>
      <el-alert title="所有敏感操作（创建、修改、删除、审批）均记录在此" type="info" show-icon :closable="false" style="margin-bottom:16px" />
      <el-table :data="logs" stripe v-loading="loading">
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column prop="action" label="操作" width="80" />
        <el-table-column prop="resource_type" label="资源类型" width="100" />
        <el-table-column prop="resource_id" label="资源ID" width="80" />
        <el-table-column prop="detail" label="详情" min-width="200" show-overflow-tooltip />
        <el-table-column prop="created_at" label="时间" width="160" />
      </el-table>
      <el-empty v-if="!loading && logs.length === 0" description="暂无审计日志" />
    </el-card>
  </div>
</template>
<script setup>
import { ref, onMounted } from 'vue'
import http from '@/api'
const logs = ref([]); const loading = ref(false)
onMounted(async () => {
  loading.value = true
  try { const r = await http.get('/audit-logs'); logs.value = r.data } catch { logs.value = [] }
  finally { loading.value = false }
})
</script>

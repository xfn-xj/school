<template>
  <div>
    <h2 style="margin-bottom:12px">🤖 AI 班主任工作台</h2>

    <div style="margin-bottom:16px;display:flex;gap:8px;align-items:center">
      <el-button type="primary" @click="loadBriefing" :loading="loading">🔄 生成今日简报</el-button>
      <span style="font-size:13px;color:#909399">{{ briefing?.date ? '简报日期：'+briefing.date : '' }}</span>
    </div>

    <!-- 今日摘要 -->
    <el-row :gutter="12" v-if="briefing">
      <el-col v-for="(val,key) in briefing.summary" :key="key" :span="4">
        <el-card shadow="hover" body-style="padding:12px;text-align:center">
          <div style="font-size:24px;font-weight:bold;color:#409EFF">{{ val }}</div>
          <div style="font-size:12px;color:#909399;margin-top:4px">{{ ({absent:'未到校',pending_leaves:'待审批请假',unconfirmed_notices:'未确认通知',open_risks:'风险工单',active_plans:'护航计划',watch_students_count:'需关注'})[key]||key }}</div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 需关注学生 -->
    <el-card v-if="briefing?.watch_students?.length" shadow="hover" style="margin-top:16px">
      <template #header><span style="color:#E6A23C">⚠️ 需关注学生</span></template>
      <el-tag v-for="s in briefing.watch_students" :key="s.id" style="margin:4px">{{ s.name }}</el-tag>
    </el-card>

    <!-- 工作建议 -->
    <el-card v-if="briefing" shadow="hover" style="margin-top:16px">
      <template #header><span>💡 今日工作建议</span></template>
      <el-timeline>
        <el-timeline-item v-for="(s,i) in briefing.suggestions" :key="i" :timestamp="'建议 '+(i+1)" placement="top">
          <p>{{ s }}</p>
        </el-timeline-item>
      </el-timeline>
      <div style="font-size:12px;color:#909399;margin-top:8px">{{ briefing.disclaimer }}</div>
    </el-card>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import http from '@/api'
const briefing = ref(null); const loading = ref(false)
async function loadBriefing() {
  loading.value = true
  try { const r = await http.get('/copilot/daily-briefing'); briefing.value = r.data } catch {}
  finally { loading.value = false }
}
</script>

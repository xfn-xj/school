<template>
  <div>
    <!-- 欢迎栏 + 天气 -->
    <el-row :gutter="20" style="margin-bottom:16px">
      <el-col :span="18">
        <div style="font-size:22px;font-weight:bold;color:#303133">{{ greeting }}，{{ auth.user?.username }}</div>
        <div style="font-size:14px;color:#909399;margin-top:4px">{{ todayStr }} · {{ weekDay }}</div>
      </el-col>
      <el-col :span="6">
        <div style="text-align:right;padding:8px 16px;background:linear-gradient(135deg,#667eea,#764ba2);border-radius:10px;color:#fff">
          <div style="font-size:28px">{{ weatherEmoji }}</div>
          <div style="font-size:16px;font-weight:bold">{{ weatherTemp }}</div>
          <div style="font-size:13px;opacity:0.9">{{ weatherText }}</div>
        </div>
      </el-col>
    </el-row>

    <el-row :gutter="20">
      <el-col v-for="card in statsCards" :key="card.label" :span="6">
        <el-card shadow="hover" style="margin-bottom:20px;text-align:center;cursor:pointer" @click="router.push(card.path)">
          <div :style="{ fontSize:'32px', color: card.color }">{{ card.value }}</div>
          <div style="color:#909399;margin-top:8px">{{ card.label }}</div>
        </el-card>
      </el-col>
    </el-row>
    <el-row :gutter="20">
      <el-col :span="14">
        <el-card shadow="hover">
          <template #header><span>最近通知</span></template>
          <div v-if="notices.length === 0" style="color:#909399;text-align:center;padding:20px">暂无通知</div>
          <div v-for="n in notices" :key="n.id" style="padding:8px 0;border-bottom:1px solid #f0f0f0;display:flex;justify-content:space-between;cursor:pointer" @click="router.push('/notices')">
            <span>{{ n.title }}</span>
            <span style="color:#909399;font-size:12px">{{ formatTime(n.created_at) }}</span>
          </div>
        </el-card>
      </el-col>
      <el-col :span="10">
        <el-card shadow="hover">
          <template #header><span>快捷操作</span></template>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
            <el-button v-for="act in quickActions" :key="act.label" @click="act.click" :type="act.type" style="height:44px;font-size:14px" plain>{{ act.label }}</el-button>
          </div>
        </el-card>
        <el-card shadow="hover" style="margin-top:20px">
          <template #header><span>当前用户</span></template>
          <div><b>用户名：</b>{{ auth.user?.username }}</div>
          <div><b>角色：</b>{{ roleLabel }}</div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import http from '@/api'
import dayjs from 'dayjs'

const router = useRouter()
const auth = useAuthStore()
const statsCards = ref([])
const notices = ref([])

const now = new Date()
const hour = now.getHours()
const greeting = hour < 6 ? '夜深了' : hour < 9 ? '早上好' : hour < 12 ? '上午好' : hour < 14 ? '中午好' : hour < 18 ? '下午好' : '晚上好'
const weekDays = ['日', '一', '二', '三', '四', '五', '六']
const weekDay = '星期' + weekDays[now.getDay()]
const todayStr = `${now.getFullYear()}年${now.getMonth()+1}月${now.getDate()}日`

// 模拟天气（基于日期生成一个固定值，同一天相同）
const weatherSeed = now.getFullYear() * 10000 + (now.getMonth()+1) * 100 + now.getDate()
const weatherList = [
  { emoji: '☀️', temp: '22°C ~ 28°C', text: '晴' },
  { emoji: '⛅', temp: '18°C ~ 24°C', text: '多云' },
  { emoji: '🌤️', temp: '20°C ~ 26°C', text: '晴间多云' },
  { emoji: '🌥️', temp: '16°C ~ 22°C', text: '阴天' },
  { emoji: '🌦️', temp: '15°C ~ 20°C', text: '小雨' },
]
const weatherIdx = weatherSeed % weatherList.length
const weatherEmoji = weatherList[weatherIdx].emoji
const weatherTemp = weatherList[weatherIdx].temp
const weatherText = weatherList[weatherIdx].text

const roleLabel = computed(() => ({
  system_admin: '超级管理员', school_admin: '管理员',
  teacher: '教师', guardian: '家长', student: '学生',
  psychology_teacher: '心理教师',
}[auth.role] || auth.role))

const quickActions = computed(() => [
  { label: '学生管理', type: 'primary', click: () => router.push('/students') },
  { label: '考勤记录', type: 'primary', click: () => router.push('/attendance') },
  { label: '请假审批', type: 'warning', click: () => router.push('/leave') },
  { label: '通知公告', type: 'success', click: () => router.push('/notices') },
  { label: '成绩管理', type: 'success', click: () => router.push('/grades') },
  { label: '风险工单', type: 'danger', click: () => router.push('/risk') },
])

function formatTime(t) { return t ? dayjs(t).format('MM-DD HH:mm') : '' }

onMounted(async () => {
  try {
    const [stu, cls, lea, not] = await Promise.all([
      http.get('/students').catch(() => ({ data: [] })),
      http.get('/classes').catch(() => ({ data: [] })),
      http.get('/leave-requests?status=pending').catch(() => ({ data: [] })),
      http.get('/notices').catch(() => ({ data: [] })),
    ])
    statsCards.value = [
      { label: '学生总数', value: stu.data.length, color: '#409EFF', path: '/students' },
      { label: '班级总数', value: cls.data.length, color: '#409EFF', path: '/classes' },
      { label: '待审批请假', value: lea.data.length, color: '#409EFF', path: '/leave' },
      { label: '通知数量', value: not.data.length, color: '#409EFF', path: '/notices' },
    ]
    notices.value = not.data.slice(0, 5)
  } catch {}
})
</script>

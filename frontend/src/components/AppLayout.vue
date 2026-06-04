<template>
  <el-container style="min-height:100vh">
    <!-- 侧边栏 -->
    <el-aside :width="collapse ? '64px' : '230px'" style="background:#1f2d3d;transition:width 0.3s;overflow:hidden">
      <!-- Logo -->
      <div class="logo" :style="{ width: collapse ? '64px' : '230px' }">
        <span v-if="!collapse" style="color:#fff;font-size:18px;font-weight:bold">🌿 慧育校园</span>
        <span v-else style="color:#fff;font-size:18px">🌿</span>
      </div>

      <!-- 角色信息 -->
      <div v-if="!collapse" class="role-badge">
        <el-tag :type="roleTagType" size="small" effect="dark" style="border-radius:12px">{{ roleLabel }}</el-tag>
        <div style="color:#8a9aa8;font-size:12px;margin-top:4px">{{ auth.user?.username }}</div>
      </div>

      <!-- 菜单 -->
      <el-menu
        :default-active="route.path"
        :collapse="collapse"
        background-color="#1f2d3d"
        text-color="#bfcbd9"
        active-text-color="#409EFF"
        router
      >
        <template v-for="group in menuGroups" :key="group.title">
          <el-menu-item-group v-if="!collapse" :title="group.title">
            <el-menu-item v-for="item in group.items" :key="item.path" :index="item.path" v-show="hasRole(item.roles)">
              <span style="font-size:16px;margin-right:4px">{{ item.icon }}</span>
              <template #title>{{ item.title }}</template>
            </el-menu-item>
          </el-menu-item-group>
          <template v-else>
            <el-menu-item v-for="item in group.items" :key="item.path" :index="item.path" v-show="hasRole(item.roles)">
              <span style="font-size:16px">{{ item.icon }}</span>
              <template #title>{{ item.title }}</template>
            </el-menu-item>
          </template>
        </template>
      </el-menu>
    </el-aside>

    <!-- 主区域 -->
    <el-container>
      <!-- 顶部栏 -->
      <el-header style="background:#fff;border-bottom:1px solid #e6e6e6;display:flex;align-items:center;justify-content:space-between;height:50px;padding:0 20px;box-shadow:0 1px 4px rgba(0,0,0,0.04)">
        <el-button text @click="collapse = !collapse" style="font-size:18px">{{ collapse ? '▶' : '◀' }}</el-button>
        <div style="display:flex;align-items:center;gap:16px">
          <span style="color:#606266;font-size:14px">{{ currentPageTitle }}</span>

          <!-- 消息通知 -->
          <el-badge :value="unreadCount" :hidden="unreadCount===0" class="item">
            <el-button text size="default" @click="router.push('/messages')" style="font-size:18px;position:relative">
              <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/></svg>
            </el-button>
          </el-badge>

          <!-- 消息预览下拉 -->
          <el-dropdown trigger="click" @visible-change="fetchUnread">
            <el-button text size="default" style="font-size:16px">
              <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 2L11 13"/><path d="M22 2l-7 20-4-9-9-4 20-7z"/></svg>
            </el-button>
            <template #dropdown>
              <div style="width:320px;padding:8px">
                <div style="font-weight:bold;padding:4px 8px;border-bottom:1px solid #eee;margin-bottom:4px">最近消息</div>
                <div v-for="msg in recentMessages" :key="msg.id" style="padding:8px;border-bottom:1px solid #f5f5f5;cursor:pointer" @click="router.push('/messages')">
                  <div style="display:flex;justify-content:space-between">
                    <span style="font-weight:bold;font-size:13px">{{ msg.title.slice(0,20) }}</span>
                    <span style="font-size:11px;color:#909399">{{ msg.created_at?.split('T')[0] }}</span>
                  </div>
                  <div style="font-size:12px;color:#909399;margin-top:2px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ msg.content || '无内容' }}</div>
                </div>
                <div v-if="recentMessages.length===0" style="text-align:center;padding:12px;color:#909399;font-size:13px">暂无新消息</div>
                <div style="text-align:center;padding-top:4px">
                  <el-button size="small" link @click="router.push('/messages')">查看全部消息</el-button>
                </div>
              </div>
            </template>
          </el-dropdown>

          <el-dropdown trigger="click">
            <span style="cursor:pointer;display:flex;align-items:center;gap:8px;padding:4px 8px;border-radius:6px;transition:background 0.2s;hover:background:#f5f7fa">
              <el-avatar :size="28" style="background:#409EFF">{{ auth.user?.username?.[0]?.toUpperCase() || 'U' }}</el-avatar>
              <span style="color:#303133;font-weight:500">{{ auth.user?.username }}</span>
              <el-tag :type="roleTagType" size="small" effect="plain" style="border-radius:10px">{{ roleLabel }}</el-tag>
            </span>
            <template #dropdown>
              <el-dropdown-item @click="router.push('/messages')">消息中心</el-dropdown-item>
              <el-dropdown-item divided @click="handleLogout" style="color:#f56c6c">退出登录</el-dropdown-item>
            </template>
          </el-dropdown>
        </div>
      </el-header>

      <!-- 页面内容 -->
      <el-main style="background:#f0f2f5;padding:20px;overflow-y:auto;height:calc(100vh - 50px)">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import http from '@/api'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const collapse = ref(false)
const unreadCount = ref(0)
const recentMessages = ref([])

async function fetchUnread() {
  try {
    const [c, r] = await Promise.allSettled([
      http.get('/messages/unread-count'),
      http.get('/messages'),
    ])
    if (c.status === 'fulfilled') unreadCount.value = c.value.data.unread
    if (r.status === 'fulfilled') recentMessages.value = r.value.data.slice(0, 5)
  } catch {}
}

// 定期轮询未读消息
import { onMounted, onUnmounted } from 'vue'
let timer
onMounted(() => { fetchUnread(); timer = setInterval(fetchUnread, 30000) })
onUnmounted(() => clearInterval(timer))

const roleLabel = computed(() => ({
  system_admin: '超级管理员', school_admin: '管理员',
  teacher: '教师', guardian: '家长', student: '学生',
  psychology_teacher: '心理教师',
}[auth.role] || auth.role))

const roleTagType = computed(() => ({
  system_admin: 'danger', school_admin: 'warning',
  teacher: 'primary', guardian: 'success', student: 'info',
  psychology_teacher: 'success',
}[auth.role] || 'info'))

const currentPageTitle = computed(() => {
  const m = menuGroups.value.flatMap(g => g.items).find(i => i.path === route.path)
  return m ? m.title : ''
})

function hasRole(roles) { return !roles || roles.includes(auth.role) }

const menuGroups = computed(() => {
  const role = auth.role
  return [
    {
      title: '总览', items: [
        { path: '/dashboard', title: '首页看板', icon: '📊', roles: null },
      ]
    },
    {
      title: '教务管理', items: [
        { path: '/schools', title: '学校管理', icon: '🏫', roles: ['system_admin', 'school_admin'] },
        { path: '/classes', title: '班级管理', icon: '📋', roles: ['system_admin', 'school_admin', 'teacher'] },
        { path: '/students', title: '学生管理', icon: '👤', roles: ['system_admin', 'school_admin', 'teacher'] },
        { path: '/teachers', title: '教师管理', icon: '👨‍🏫', roles: ['system_admin', 'school_admin'] },
        { path: '/guardian', title: '家长管理', icon: '👪', roles: ['system_admin', 'school_admin'] },
      ].filter(m => hasRole(m.roles))
    },
    {
      title: '日常业务', items: [
        { path: '/attendance', title: '考勤管理', icon: '📅', roles: ['system_admin', 'school_admin', 'teacher', 'guardian'] },
        { path: '/leave', title: '请假审批', icon: '📝', roles: ['system_admin', 'school_admin', 'teacher'] },
        { path: '/notices', title: '通知公告', icon: '📢', roles: null },
        { path: '/grades', title: '成绩管理', icon: '📈', roles: null },
        { path: '/growth', title: '成长档案', icon: '🌱', roles: null },
        { path: '/schedule', title: '课表', icon: '📅', roles: null },
        { path: '/homework', title: '作业管理', icon: '✏️', roles: null },
        { path: '/messages', title: '消息中心', icon: '📢', roles: null },
      ].filter(m => hasRole(m.roles))
    },
    {
      title: 'AI 护航', items: [
        { path: '/copilot', title: 'AI 工作台', icon: '🤖', roles: ['system_admin', 'school_admin', 'teacher'] },
        { path: '/support', title: '护航计划', icon: '🌱', roles: ['system_admin', 'school_admin', 'teacher', 'guardian'] },
        { path: '/compliance', title: '合规中心', icon: '⚖️', roles: null },
      ].filter(m => hasRole(m.roles))
    },
    {
      title: '安全管理', items: [
        { path: '/risk', title: '风险工单', icon: '⚠️', roles: ['system_admin', 'school_admin', 'teacher'] },
        { path: '/audit', title: '审计日志', icon: '📄', roles: ['system_admin', 'school_admin'] },
      ].filter(m => hasRole(m.roles))
    },
  ].filter(g => g.items.length > 0)
})

function handleLogout() { auth.logout(); router.push('/login') }
</script>

<style scoped>
.logo { height:56px;display:flex;align-items:center;justify-content:center;border-bottom:1px solid rgba(255,255,255,0.06) }
.role-badge { padding:12px 16px;border-bottom:1px solid rgba(255,255,255,0.06);text-align:center }
.el-menu { border-right: none }
.el-menu-item-group :deep(.el-menu-item-group__title) { color:#8a9aa8;font-size:12px;padding:16px 0 8px 20px;text-transform:uppercase;letter-spacing:1px }
</style>

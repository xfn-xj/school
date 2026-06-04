import { createRouter, createWebHashHistory } from 'vue-router'
import AppLayout from '@/components/AppLayout.vue'

const routes = [
  { path: '/login', name: 'Login', component: () => import('@/views/Login.vue') },
  {
    path: '/',
    component: AppLayout,
    redirect: '/dashboard',
    children: [
      { path: 'dashboard', name: 'Dashboard', component: () => import('@/views/Dashboard.vue'), meta: { title: '首页看板', roles: ['system_admin', 'school_admin', 'teacher', 'guardian', 'student'] } },
      { path: 'schools', name: 'Schools', component: () => import('@/views/schools/SchoolList.vue'), meta: { title: '学校管理', roles: ['system_admin', 'school_admin'] } },
      { path: 'classes', name: 'Classes', component: () => import('@/views/classes/ClassList.vue'), meta: { title: '班级管理', roles: ['system_admin', 'school_admin', 'teacher'] } },
      { path: 'students', name: 'Students', component: () => import('@/views/students/StudentList.vue'), meta: { title: '学生管理', roles: ['system_admin', 'school_admin', 'teacher'] } },
      { path: 'teachers', name: 'Teachers', component: () => import('@/views/teachers/TeacherList.vue'), meta: { title: '教师管理', roles: ['system_admin', 'school_admin'] } },
      { path: 'guardian', name: 'Guardian', component: () => import('@/views/guardian/GuardianList.vue'), meta: { title: '家长管理', roles: ['system_admin', 'school_admin'] } },
      { path: 'attendance', name: 'Attendance', component: () => import('@/views/attendance/AttendanceView.vue'), meta: { title: '考勤管理', roles: ['system_admin', 'school_admin', 'teacher', 'guardian'] } },
      { path: 'leave', name: 'Leave', component: () => import('@/views/leave/LeaveApproval.vue'), meta: { title: '请假审批', roles: ['system_admin', 'school_admin', 'teacher'] } },
      { path: 'notices', name: 'Notices', component: () => import('@/views/notices/NoticeList.vue'), meta: { title: '通知公告', roles: ['system_admin', 'school_admin', 'teacher', 'guardian', 'student'] } },
      { path: 'grades', name: 'Grades', component: () => import('@/views/grades/GradeList.vue'), meta: { title: '成绩管理', roles: ['system_admin', 'school_admin', 'teacher', 'guardian', 'student'] } },
      { path: 'growth', name: 'Growth', component: () => import('@/views/growth/GrowthArchive.vue'), meta: { title: '成长档案', roles: ['system_admin', 'school_admin', 'teacher', 'guardian', 'student'] } },
      { path: 'risk', name: 'Risk', component: () => import('@/views/risk/RiskList.vue'), meta: { title: '风险工单', roles: ['system_admin', 'school_admin', 'teacher'] } },
      { path: 'schedule', name: 'Schedule', component: () => import('@/views/schedule/ScheduleView.vue'), meta: { title: '课表', roles: null } },
      { path: 'homework', name: 'Homework', component: () => import('@/views/homework/HomeworkList.vue'), meta: { title: '作业管理', roles: ['system_admin', 'school_admin', 'teacher', 'guardian', 'student'] } },
      { path: 'messages', name: 'Messages', component: () => import('@/views/messages/MessageList.vue'), meta: { title: '消息中心', roles: null } },
      { path: 'copilot', name: 'Copilot', component: () => import('@/views/copilot/CopilotWorkbench.vue'), meta: { title: 'AI 工作台', roles: ['system_admin', 'school_admin', 'teacher'] } },
      { path: 'support', name: 'Support', component: () => import('@/views/support/SupportPlans.vue'), meta: { title: '护航计划', roles: ['system_admin', 'school_admin', 'teacher', 'guardian'] } },
      { path: 'compliance', name: 'Compliance', component: () => import('@/views/compliance/ComplianceCenter.vue'), meta: { title: '合规中心', roles: null } },
      { path: 'audit', name: 'Audit', component: () => import('@/views/audit/AuditLog.vue'), meta: { title: '审计日志', roles: ['system_admin', 'school_admin'] } },
    ],
  },
]

const router = createRouter({ history: createWebHashHistory(), routes })

router.beforeEach((to, from, next) => {
  const token = localStorage.getItem('hycampus_token')
  if (to.path !== '/login' && !token) return next('/login')
  if (to.path === '/login' && token) return next('/dashboard')
  next()
})

export default router

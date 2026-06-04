import axios from 'axios'
import { ElMessage } from 'element-plus'

const http = axios.create({
  baseURL: '/api',
  timeout: 15000,
})

http.interceptors.request.use((config) => {
  const token = localStorage.getItem('hycampus_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

http.interceptors.response.use(
  (res) => res,
  (err) => {
    const msg = err.response?.data?.detail || err.message
    if (err.response?.status === 401) {
      localStorage.removeItem('hycampus_token')
      localStorage.removeItem('hycampus_user')
      window.location.href = '/#/login'
    }
    ElMessage.error(msg)
    return Promise.reject(err)
  },
)

export default http

export const api = {
  // Auth
  login: (data) => http.post('/auth/login', data),
  me: () => http.get('/auth/me'),

  // Schools
  getSchools: () => http.get('/schools'),
  createSchool: (d) => http.post('/schools', d),
  updateSchool: (id, d) => http.put(`/schools/${id}`, d),
  deleteSchool: (id) => http.delete(`/schools/${id}`),

  // Classes
  getClasses: (p) => http.get('/classes', { params: p }),
  createClass: (d) => http.post('/classes', d),
  updateClass: (id, d) => http.put(`/classes/${id}`, d),
  deleteClass: (id) => http.delete(`/classes/${id}`),

  // Students
  getStudents: (p) => http.get('/students', { params: p }),
  createStudent: (d) => http.post('/students', d),
  updateStudent: (id, d) => http.put(`/students/${id}`, d),
  deleteStudent: (id) => http.delete(`/students/${id}`),

  // Teachers
  getTeachers: (p) => http.get('/teachers', { params: p }),
  createTeacher: (d) => http.post('/teachers', d),
  updateTeacher: (id, d) => http.put(`/teachers/${id}`, d),

  // Attendance
  getAttendance: (p) => http.get('/attendance/records', { params: p }),
  createAttendance: (d) => http.post('/attendance', d),
  batchAttendance: (d) => http.post('/attendance/batch', d),
  getTodayAttendance: (p) => http.get('/attendance/today', { params: p }),

  // Leave
  getLeaves: (p) => http.get('/leave-requests', { params: p }),
  createLeave: (d) => http.post('/leave-requests', d),
  approveLeave: (id, d) => http.post(`/leave-requests/${id}/approve`, d),

  // Notices
  getNotices: () => http.get('/notices'),
  createNotice: (d) => http.post('/notices', d),
  confirmNotice: (id) => http.post(`/notices/${id}/confirm`),

  // Grades
  getGrades: (p) => http.get('/grades', { params: p }),
  createGrade: (d) => http.post('/grades', d),
  getGradeTrend: (p) => http.get('/grades/trend', { params: p }),

  // Growth
  getGrowth: (p) => http.get('/growth', { params: p }),
  createGrowth: (d) => http.post('/growth', d),

  // Risk
  getRisks: (p) => http.get('/risk-alerts', { params: p }),
  createRisk: (d) => http.post('/risk-alerts', d),
  processRisk: (id, d) => http.post(`/risk-alerts/${id}/process`, d),
  getRiskLogs: (id) => http.get(`/risk-alerts/${id}/logs`),

  // Guardian
  getMyChildren: () => http.get('/guardian/my-children'),
  bindGuardian: (d) => http.post('/guardian/bindings', d),
  getChildAttendance: (id) => http.get(`/guardian/children/${id}/attendance`),

  // Audit
  getAuditLogs: () => http.get('/audit-logs'),
}

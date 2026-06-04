import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import http from '@/api'

export const useAuthStore = defineStore('auth', () => {
  const user = ref(JSON.parse(localStorage.getItem('hycampus_user') || 'null'))
  const token = ref(localStorage.getItem('hycampus_token') || '')

  const isLoggedIn = computed(() => !!token.value)
  const role = computed(() => user.value?.role || '')
  const schoolId = computed(() => user.value?.school_id || null)

  function setAuth(t, u) {
    token.value = t
    user.value = u
    localStorage.setItem('hycampus_token', t)
    localStorage.setItem('hycampus_user', JSON.stringify(u))
  }

  function logout() {
    token.value = ''
    user.value = null
    localStorage.removeItem('hycampus_token')
    localStorage.removeItem('hycampus_user')
  }

  async function login(username, password) {
    const r = await http.post('/auth/login', { username, password })
    setAuth(r.data.access_token, r.data.user)
    return r.data
  }

  return { user, token, isLoggedIn, role, schoolId, setAuth, logout, login }
})

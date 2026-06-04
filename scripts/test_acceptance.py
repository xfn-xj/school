"""
v0.8 验收测试 — 覆盖全部核心场景
运行: python scripts/test_acceptance.py
"""
import requests, sys, json

BASE = "http://127.0.0.1:8001"
passed = 0; failed = 0; errors = []

def login(u, p="Test@123456"):
    r = requests.post(f"{BASE}/api/auth/login", json={"username": u, "password": p})
    return r.json()["access_token"] if r.ok else None

def test(cid, desc, fn):
    global passed, failed
    try:
        ok, msg = fn()
        if ok: passed += 1; print(f"[PASS] #{cid} {desc}")
        else: failed += 1; print(f"[FAIL] #{cid} {desc}: {msg}"); errors.append(f"#{cid} {desc}: {msg}")
    except Exception as e:
        failed += 1; print(f"[FAIL] #{cid} {desc}: {e}"); errors.append(f"#{cid} {desc}: {e}")

print("=" * 60)
print("  慧育校园 v0.8 验收测试")
print("=" * 60)

# ──────────── 1. 登录测试 ────────────
print("\n--- 1. 登录测试 ---")

def t_01():
    t = login("admin", "Admin@123456")
    return bool(t), f"token={'OK' if t else 'FAIL'}"
test("1.01", "超级管理员登录", t_01)

def t_02():
    t = login("school_admin", "Admin@123456")
    return bool(t), f"token={'OK' if t else 'FAIL'}"
test("1.02", "学校管理员登录", t_02)

def t_03():
    for u in ["headteacher_zhang","teacher_wu","principal","academic_admin","psych_teacher"]:
        if not login(u): return False, f"{u} 登录失败"
    return True, "5 teachers OK"
test("1.03", "教师类账号登录", t_03)

def t_04():
    for u in ["guardian_张明","guardian_李华"]:
        if not login(u): return False, f"{u} 登录失败"
    return True, "guardians OK"
test("1.04", "家长账号登录", t_04)

def t_05():
    for u in ["student_张明","student_李华"]:
        if not login(u): return False, f"{u} 登录失败"
    return True, "students OK"
test("1.05", "学生账号登录", t_05)

def t_06():
    r = requests.post(f"{BASE}/api/auth/login", json={"username":"admin","password":"wrong"})
    return r.status_code == 401, str(r.status_code)
test("1.06", "错误密码返回401", t_06)

def t_07():
    r = requests.get(f"{BASE}/api/students")
    return r.status_code == 401, str(r.status_code)
test("1.07", "未登录返回401", t_07)

# ──────────── 2. RBAC 权限测试 ────────────
print("\n--- 2. RBAC 权限测试 ---")

adm = login("admin", "Admin@123456")
hz = login("headteacher_zhang")
gz = login("guardian_张明")
sz = login("student_张明")
tw = login("teacher_wu")

def t_08():
    r = requests.get(f"{BASE}/api/students/8", headers={"Authorization": f"Bearer {gz}"})
    return r.status_code == 403, f"parent access other child: {r.status_code}"
test("2.01", "家长不能查看非绑定学生", t_08)

def t_09():
    r = requests.get(f"{BASE}/api/students/8", headers={"Authorization": f"Bearer {sz}"})
    return r.status_code == 403, f"student access other: {r.status_code}"
test("2.02", "学生不能查看其他学生", t_09)

def t_10():
    r = requests.get(f"{BASE}/api/students", headers={"Authorization": f"Bearer {gz}"})
    return len(r.json()) == 1, f"guardian sees {len(r.json())} students"
test("2.03", "家长只看到自己孩子", t_10)

def t_11():
    r = requests.get(f"{BASE}/api/schools/999", headers={"Authorization": f"Bearer {adm}"})
    return r.status_code == 404, str(r.status_code)
test("2.04", "不存在的学校返回404", t_11)

def t_12():
    r = requests.post(f"{BASE}/api/schools", headers={"Authorization": f"Bearer {hz}"}, json={"name":"test"})
    return r.status_code == 403, f"teacher create school: {r.status_code}"
test("2.05", "教师不能创建学校", t_12)

# ──────────── 3. 核心数据测试 ────────────
print("\n--- 3. 核心数据测试 ---")

def t_13():
    r = requests.get(f"{BASE}/api/students", headers={"Authorization": f"Bearer {adm}"})
    return len(r.json()) >= 40, f"only {len(r.json())} students"
test("3.01", "学生数据≥40条", t_13)

def t_14():
    r = requests.get(f"{BASE}/api/teachers", headers={"Authorization": f"Bearer {adm}"})
    return len(r.json()) >= 12, f"only {len(r.json())} teachers"
test("3.02", "教师数据≥12条", t_14)

def t_15():
    r = requests.get(f"{BASE}/api/classes", headers={"Authorization": f"Bearer {adm}"})
    return len(r.json()) >= 4, f"only {len(r.json())} classes"
test("3.03", "班级数据≥4个", t_15)

def t_16():
    r = requests.get(f"{BASE}/api/attendance/records", headers={"Authorization": f"Bearer {adm}"})
    return len(r.json()) >= 100, f"only {len(r.json())} records"
test("3.04", "考勤记录≥100条", t_16)

def t_17():
    r = requests.get(f"{BASE}/api/grades", headers={"Authorization": f"Bearer {adm}"})
    return len(r.json()) >= 50, f"only {len(r.json())} grades"
test("3.05", "成绩记录≥50条", t_17)

def t_18():
    r = requests.get(f"{BASE}/api/notices", headers={"Authorization": f"Bearer {adm}"})
    return len(r.json()) >= 3, f"only {len(r.json())} notices"
test("3.06", "通知数据≥3条", t_18)

def t_19():
    r = requests.get(f"{BASE}/api/risk-alerts", headers={"Authorization": f"Bearer {adm}"})
    return len(r.json()) >= 3, f"only {len(r.json())} risks"
test("3.07", "风险工单≥3条", t_19)

def t_20():
    r = requests.get(f"{BASE}/api/growth", headers={"Authorization": f"Bearer {adm}"})
    return len(r.json()) >= 6, f"only {len(r.json())} growth events"
test("3.08", "成长事件≥6条", t_20)

def t_21():
    r = requests.get(f"{BASE}/api/dashboard/principal", headers={"Authorization": f"Bearer {adm}"})
    d = r.json()
    return d.get("total_students",0) > 0, f"no student count"
test("3.09", "校长看板有统计数据", t_21)

# ──────────── 4. 业务功能测试 ────────────
print("\n--- 4. 业务功能测试 ---")

def t_22():
    r = requests.post(f"{BASE}/api/leave-requests", headers={"Authorization": f"Bearer {gz}"},
        json={"student_id":7,"start_time":"2026-07-01T08:00:00Z","end_time":"2026-07-01T16:00:00Z","reason":"test"})
    return r.status_code in (201, 409), str(r.status_code)
test("4.01", "家长提交请假", t_22)

def t_23():
    r = requests.post(f"{BASE}/api/attendance", headers={"Authorization": f"Bearer {hz}"},
        json={"student_id":7,"class_id":4,"date":"2026-07-01","period":"morning","status":"present"})
    return r.status_code in (201, 409), str(r.status_code)
test("4.02", "班主任录入考勤", t_23)

def t_24():
    r = requests.get(f"{BASE}/api/excel/templates/students", headers={"Authorization": f"Bearer {adm}"})
    return r.status_code == 200 and r.headers.get("content-type","").startswith("application/vnd"), f"{r.status_code} {r.headers.get('content-type','')}"
test("4.03", "Excel模板下载", t_24)

def t_25():
    r = requests.get(f"{BASE}/api/auth/me", headers={"Authorization": f"Bearer {adm}"})
    return r.json().get("username") == "admin", str(r.json())
test("4.04", "当前用户信息", t_25)

def t_26():
    r = requests.get(f"{BASE}/api/audit-logs", headers={"Authorization": f"Bearer {adm}"})
    return len(r.json()) > 0, "no audit logs"
test("4.05", "审计日志有记录", t_26)

def t_27():
    r = requests.get(f"{BASE}/api/reports/student-roster", headers={"Authorization": f"Bearer {adm}"})
    return r.status_code == 200, str(r.status_code)
test("4.06", "报表导出:学生花名册", t_27)

def t_28():
    r = requests.post(f"{BASE}/api/risk-alerts", headers={"Authorization": f"Bearer {sz}"},
        json={"school_id":1,"risk_type":"bullying_report","title":"匿名测试","is_anonymous":True})
    return r.status_code == 201, str(r.status_code)
test("4.07", "学生匿名提交风险", t_28)

# ──────────── 5. v0.4-v0.7 新功能测试 ────────────
print("\n--- 5. 新功能冒烟 ---")

def t_29():
    r = requests.get(f"{BASE}/api/teacher-workbench", headers={"Authorization": f"Bearer {hz}"})
    return r.status_code == 200, str(r.status_code)
test("5.01", "教师工作台", t_29)

def t_30():
    r = requests.get(f"{BASE}/api/head-teacher-workbench", headers={"Authorization": f"Bearer {hz}"})
    return r.status_code == 200, str(r.status_code)
test("5.02", "班主任工作台", t_30)

def t_31():
    r = requests.get(f"{BASE}/api/office/contacts", headers={"Authorization": f"Bearer {adm}"})
    return r.status_code == 200, str(r.status_code)
test("5.03", "通讯录", t_31)

def t_32():
    r = requests.get(f"{BASE}/api/office/announcements", headers={"Authorization": f"Bearer {adm}"})
    return r.status_code == 200, str(r.status_code)
test("5.04", "校务公告", t_32)

def t_33():
    r = requests.get(f"{BASE}/api/reports/principal-board", headers={"Authorization": f"Bearer {adm}"})
    return r.status_code == 200, str(r.status_code)
test("5.05", "校长看板增强", t_33)

def t_34():
    r = requests.get(f"{BASE}/api/reports/student-growth-pdf?student_id=7", headers={"Authorization": f"Bearer {hz}"})
    return r.status_code == 200, str(r.status_code)
test("5.06", "成长报告PDF导出", t_34)

# ──────────── 结果 ────────────
print("\n" + "=" * 60)
print(f"  验收结果: {passed} 通过, {failed} 失败, [{passed+failed}] 总计")
if errors:
    print("  --- 失败详情 ---")
    for e in errors: print(f"  {e}")
print("=" * 60)
sys.exit(0 if failed == 0 and passed > 20 else 1)

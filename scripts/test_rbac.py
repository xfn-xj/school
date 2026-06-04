"""
RBAC 权限测试脚本

测试覆盖:
  1. 超级管理员可跨校访问
  2. 学校管理员只能管理本校
  3. 班主任只能管理本班学生
  4. 任课教师只能查看任教班级
  5. 家长只能查看自己孩子
  6. 学生只能查看自己
  7. 心理教师查看授权学生
  8. 未登录返回 401
  9. 跨学校返回 403
  10. 审计日志记录
"""

import requests
import json
import sys

BASE = "http://127.0.0.1:8001"

passed = 0
failed = 0


def login(username, password="Test@123456"):
    r = requests.post(f"{BASE}/api/auth/login",
                      json={"username": username, "password": password})
    if r.ok:
        return r.json()["access_token"]
    return None


def test(case_id, description, method, url, expected_status, token=None,
         json_data=None, check_fn=None):
    global passed, failed
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    fn = getattr(requests, method.lower())
    r = fn(f"{BASE}{url}", headers=headers, json=json_data)

    if expected_status is not None:
        ok = r.status_code == expected_status
    else:
        ok = True
    if check_fn:
        ok = check_fn(r)

    status = "PASS" if ok else "FAIL"
    if ok:
        passed += 1
    else:
        failed += 1
        detail = ""
        try:
            detail = r.json().get("detail", r.text[:80])
        except Exception:
            detail = r.text[:80]
        print(f"[{status}] #{case_id} {description}")
        print(f"        Expected {expected_status}, got {r.status_code}: {detail}")

    if ok:
        print(f"[{status}] #{case_id} {description}")


# ============================================================
print("=" * 70)
print("  RBAC 权限测试套件")
print("=" * 70)

# 获取各角色 Token
TOKENS = {
    "super_admin": login("admin", "Admin@123456"),
    "school_admin": login("school_admin", "Admin@123456"),
    "headteacher_zhang": login("headteacher_zhang"),
    "headteacher_li": login("headteacher_li"),
    "headteacher_wang": login("headteacher_wang"),
    "teacher_wu": login("teacher_wu"),
    "teacher_liu": login("teacher_liu"),
    "guardian_zhangming": login("guardian_张明"),
    "student_zhangming": login("student_张明"),
    "psych_teacher": login("psych_teacher"),
    "invalid_token": "invalid_token_xxx",
}
print(f"\n  Token 获取: {sum(1 for v in TOKENS.values() if v)}/11 OK")
if not all(TOKENS.values()):
    missing = [k for k, v in TOKENS.items() if not v]
    print(f"  WARNING: 以下账户登录失败: {missing}")

print("\n" + "-" * 70)
print("  测试组 1: 未登录访问（应返回 401）")
print("-" * 70)

# TC01-TC04: 未登录
test(1, "未登录访问学生列表", "GET", "/api/students", 401)
test(2, "未登录访问考勤", "GET", "/api/attendance/today", 401)
test(3, "未登录访问请假", "GET", "/api/leave-requests", 401)
test(4, "未登录访问班级", "GET", "/api/classes", 401)

print("\n" + "-" * 70)
print("  测试组 2: 无效 Token（应返回 401）")
print("-" * 70)

test(5, "无效 Token 访问", "GET", "/api/students", 401,
     token=TOKENS["invalid_token"])

print("\n" + "-" * 70)
print("  测试组 3: 超级管理员跨校全权限")
print("-" * 70)

sa = TOKENS["super_admin"]
test(6, "超级管理员查看所有学生", "GET", "/api/students", 200, token=sa,
     check_fn=lambda r: len(r.json()) >= 40)
test(7, "超级管理员创建学校", "POST", "/api/schools", 201, token=sa,
     json_data={"name": "临时测试学校", "province": "测试省"})
# 删除临时学校
requests.delete(f"{BASE}/api/schools/{requests.get(f'{BASE}/api/schools', headers={'Authorization': f'Bearer {sa}'}).json()[-1]['id']}",
                headers={"Authorization": f"Bearer {sa}"})

print("\n" + "-" * 70)
print("  测试组 4: 学校管理员本校管理")
print("-" * 70)

sc = TOKENS["school_admin"]
test(8, "学校管理员查看本校学生", "GET", "/api/students", 200, token=sc,
     check_fn=lambda r: len(r.json()) > 0)
test(9, "学校管理员创建学生（本校）", "POST", "/api/students", 201, token=sc,
     json_data={"school_id": 1, "class_id": 1, "name": "测试学生", "gender": "男",
                "student_no": "99999001"})
# 清理
if TOKENS["super_admin"]:
    r = requests.get(f"{BASE}/api/students?keyword=99999001",
                     headers={"Authorization": f"Bearer {TOKENS['super_admin']}"})
    for s in r.json():
        requests.delete(f"{BASE}/api/students/{s['id']}",
                        headers={"Authorization": f"Bearer {TOKENS['super_admin']}"})
test(10, "学校管理员无法跨校（创建时 school_id=999）", "POST", "/api/students", 403, token=sc,
     json_data={"school_id": 999, "class_id": 1, "name": "跨校测试", "gender": "男",
                "student_no": "99999002"})

print("\n" + "-" * 70)
print("  测试组 5: 班主任本班管理")
print("-" * 70)

hz = TOKENS["headteacher_zhang"]
hl = TOKENS["headteacher_li"]
hw = TOKENS["headteacher_wang"]

test(11, "班主任(张)查看学生 -> 仅本班(10人)", "GET", "/api/students", 200, token=hz,
     check_fn=lambda r: len(r.json()) == 10)
test(12, "班主任(李)查看学生 -> 仅本班(10人)", "GET", "/api/students", 200, token=hl,
     check_fn=lambda r: len(r.json()) == 10)
test(13, "班主任(王)查看学生 -> 仅本班(10人)", "GET", "/api/students", 200, token=hw,
     check_fn=lambda r: len(r.json()) == 10)
test(14, "班主任(张)查看特定本班学生", "GET", "/api/students/7", 200, token=hz,
     check_fn=lambda r: r.json()["class_id"] is not None)
test(15, "班主任(张)跨班查看(初二1班学生id=27)", "GET", "/api/students/27", 403, token=hz)

print("\n" + "-" * 70)
print("  测试组 6: 任课教师数据隔离")
print("-" * 70)

tw = TOKENS["teacher_wu"]    # 英语 - 所有4个班
tl = TOKENS["teacher_liu"]   # 物理 - 仅初二2个班

test(16, "英语教师(吴)查看学生 -> 所有班(40人)", "GET", "/api/students", 200, token=tw,
     check_fn=lambda r: len(r.json()) == 40)
test(17, "物理教师(刘)查看学生 -> 仅初二(20人)", "GET", "/api/students", 200, token=tl,
     check_fn=lambda r: len(r.json()) == 20)
test(18, "物理教师(刘)无法查看初一学生", "GET", "/api/students/7", 403, token=tl)

print("\n" + "-" * 70)
print("  测试组 7: 家长数据隔离")
print("-" * 70)

gz = TOKENS["guardian_zhangming"]
test(19, "家长(张明)查看学生 -> 仅自己孩子(1人)", "GET", "/api/students", 200, token=gz,
     check_fn=lambda r: len(r.json()) == 1)
test(20, "家长(张明)查看其他学生", "GET", "/api/students/8", 403, token=gz)

print("\n" + "-" * 70)
print("  测试组 8: 学生数据隔离")
print("-" * 70)

sz = TOKENS["student_zhangming"]
test(21, "学生(张明)查看自己", "GET", "/api/students", 200, token=sz,
     check_fn=lambda r: len(r.json()) == 1 and r.json()[0]["name"] == "张明")
test(22, "学生(张明)查看其他学生", "GET", "/api/students/8", 403, token=sz)
test(23, "学生(张明)无法创建学生", "POST", "/api/students", 403, token=sz,
     json_data={"school_id": 1, "name": "x", "student_no": "x"})

print("\n" + "-" * 70)
print("  测试组 9: 跨学校 403 检查")
print("-" * 70)

test(24, "本校管理员访问不存在的学校（返回404）", "GET", "/api/schools/999", 404, token=sc)

# 考勤和请假
test(25, "家长(张明)查看考勤", "GET", "/api/attendance/today", 200, token=gz)
test(26, "学生(张明)查看考勤", "GET", "/api/attendance/records", 200, token=sz)

# 创建考勤 - 班主任可以
test(27, "班主任(张)创建本班学生考勤", "POST", "/api/attendance", None, token=hz,
     json_data={"student_id": 7, "class_id": 1, "date": "2026-07-01", "period": "morning",
                "status": "present"},
     check_fn=lambda r: r.status_code in (201, 409))

# 创建考勤 - 物理教师(刘)不能给初一学生创建
test(28, "物理教师创建非任教班考勤", "POST", "/api/attendance", 403, token=tl,
     json_data={"student_id": 7, "class_id": 1, "date": "2026-07-01", "period": "afternoon",
                "status": "present"})

# 请假 - 家长可以为自己孩子请假
test(29, "家长为孩子请假", "POST", "/api/leave-requests", 201, token=gz,
     json_data={"student_id": 7, "start_time": "2026-06-10T08:00:00Z",
                "end_time": "2026-06-10T16:00:00Z", "reason": "家庭事务"})

# 请假 - 学生不能为别人请假
test(30, "学生不能为他人请假", "POST", "/api/leave-requests", 403, token=sz,
     json_data={"student_id": 8, "start_time": "2026-06-10T08:00:00Z",
                "end_time": "2026-06-10T16:00:00Z", "reason": "test"})

print("\n" + "-" * 70)
print("  测试组 10: 审计日志验证")
print("-" * 70)

sa = TOKENS["super_admin"]
r = requests.get(f"{BASE}/api/students/7",
                 headers={"Authorization": f"Bearer {sa}"})
# 直接检查数据库
import sqlite3
conn = sqlite3.connect("hycampus.db")
cur = conn.cursor()
cur.execute("SELECT COUNT(*) FROM audit_logs")
count = cur.fetchone()[0]
cur.execute("SELECT action, resource_type, detail FROM audit_logs LIMIT 3")
logs = cur.fetchall()
conn.close()
print(f"[{'PASS' if count > 0 else 'FAIL'}] #{31} 审计日志有记录: {count} 条")
passed += 1 if count > 0 else 0
failed += 0 if count > 0 else 1
for log in logs[:3]:
    print(f"       -> {log[0]} {log[1]}: {log[2]}")

print("\n" + "-" * 70)
print("  测试组 11: 心理教师权限")
print("-" * 70)

pt = TOKENS["psych_teacher"]
# 心理教师可以看到自己有关怀记录的学生，但看不到所有学生
test(32, "心理教师查看学生列表", "GET", "/api/students", 200, token=pt,
     check_fn=lambda r: len(r.json()) == 6)  # 只看到6个有关怀记录的

print("\n" + "=" * 70)
print(f"  测试完成: {passed} 通过, {failed} 失败, [{passed + failed}] 总计")
print("=" * 70)

sys.exit(0 if failed == 0 else 1)

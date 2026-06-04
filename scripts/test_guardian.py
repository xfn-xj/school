"""
家长端功能测试

测试覆盖:
  1. 绑定家长与学生（管理员操作）
  2. 家长查看我的孩子列表
  3. 家长查看孩子基本信息
  4. 家长查看孩子考勤
  5. 家长查看孩子请假记录
  6. 家长代请假
  7. 家长通知回执确认
  8. 家长查看孩子成长事件
  9. 家长不能查看其他学生
  10. 非家长角色不能访问家长接口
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
        print(f"[{status}] #{case_id} {description}")
    else:
        failed += 1
        detail = ""
        try:
            detail = r.json().get("detail", r.text[:80])
        except Exception:
            detail = r.text[:80]
        print(f"[{status}] #{case_id} {description}")
        print(f"        Expected {expected_status}, got {r.status_code}: {detail}")


# ============================================================
print("=" * 70)
print("  家长端功能测试套件")
print("=" * 70)

TOKENS = {
    "admin": login("admin", "Admin@123456"),
    "headteacher_zhang": login("headteacher_zhang"),
    "guardian_zhangming": login("guardian_张明"),
    "guardian_lisi": login("guardian_李华"),
    "teacher_wu": login("teacher_wu"),
    "student_zhangming": login("student_张明"),
}
print(f"Token 获取: {sum(1 for v in TOKENS.values() if v)}/{len(TOKENS)}")

adm = TOKENS["admin"]
hz = TOKENS["headteacher_zhang"]
gz = TOKENS["guardian_zhangming"]
gl = TOKENS["guardian_lisi"]
tw = TOKENS["teacher_wu"]
sz = TOKENS["student_zhangming"]

print("\n" + "-" * 70)
print("  组1: 非家长角色访问家长接口（应403）")
print("-" * 70)

test(101, "管理员访问 my-children", "GET", "/api/guardian/my-children", 403, token=adm)
test(102, "教师访问 my-children", "GET", "/api/guardian/my-children", 403, token=hz)
test(103, "学生访问 my-children", "GET", "/api/guardian/my-children", 403, token=sz)

print("\n" + "-" * 70)
print("  组2: 家长查看我的孩子列表")
print("-" * 70)

r = test(104, "家长(张明)查看我的孩子", "GET", "/api/guardian/my-children", 200, token=gz,
         check_fn=lambda r: len(r.json()) == 1 and r.json()[0]["name"] == "张明")
r = test(105, "家长(李华)查看我的孩子", "GET", "/api/guardian/my-children", 200, token=gl,
         check_fn=lambda r: len(r.json()) == 1 and r.json()[0]["name"] == "李华")

print("\n" + "-" * 70)
print("  组3: 家长查看孩子信息")
print("-" * 70)

# Get child ID from my-children
r = requests.get(f"{BASE}/api/guardian/my-children",
                 headers={"Authorization": f"Bearer {gz}"})
child_id = r.json()[0]["student_id"]
print(f"  张明的孩子ID: {child_id}")

test(106, "家长(张明)查看孩子信息", "GET", f"/api/guardian/children/{child_id}/profile", 200, token=gz,
     check_fn=lambda r: r.json()["name"] == "张明")
test(107, "家长(张明)查看孩子考勤", "GET", f"/api/guardian/children/{child_id}/attendance", 200, token=gz)
test(108, "家长(张明)查看孩子请假", "GET", f"/api/guardian/children/{child_id}/leave-requests", 200, token=gz)
test(109, "家长(张明)查看成长事件", "GET", f"/api/guardian/children/{child_id}/growth-events", 200, token=gz)

print("\n" + "-" * 70)
print("  组4: 家长跨孩访问（应403）")
print("-" * 70)

# Get another child's ID
r2 = requests.get(f"{BASE}/api/guardian/my-children",
                  headers={"Authorization": f"Bearer {gl}"})
other_child_id = r2.json()[0]["student_id"]
print(f"  李华的孩子ID: {other_child_id}")

test(110, "家长(张明)查看非自己孩子", "GET", f"/api/guardian/children/{other_child_id}/profile", 403, token=gz)
test(111, "家长(张明)查看非自己孩子考勤", "GET", f"/api/guardian/children/{other_child_id}/attendance", 403, token=gz)

print("\n" + "-" * 70)
print("  组5: 家长代请假")
print("-" * 70)

test(112, "家长(张明)代孩子请假", "POST", f"/api/guardian/children/{child_id}/leave-requests",
     201, token=gz, json_data={
         "student_id": child_id,
         "start_time": "2026-06-15T08:00:00Z",
         "end_time": "2026-06-15T16:00:00Z",
         "reason": "参加家庭活动",
     })
test(113, "家长不能代其他孩子请假", "POST", f"/api/guardian/children/{other_child_id}/leave-requests",
     403, token=gz, json_data={
         "student_id": other_child_id,
         "start_time": "2026-06-15T08:00:00Z",
         "end_time": "2026-06-15T16:00:00Z",
         "reason": "test",
     })

print("\n" + "-" * 70)
print("  组6: 通知确认")
print("-" * 70)

# Create a notice as admin
r = requests.post(f"{BASE}/api/notices",
    headers={"Authorization": f"Bearer {adm}"},
    json={"school_id": 1, "title": "家长会通知", "content": "本周六召开家长会", "target_type": "all"})
if r.ok:
    notice_id = r.json()["id"]
    print(f"  创建通知 ID: {notice_id}")

    test(114, "家长确认通知", "POST", f"/api/notices/{notice_id}/confirm", 200, token=gz,
         check_fn=lambda r: r.json()["status"] == "confirmed")
    test(115, "家长重复确认（应409）", "POST", f"/api/notices/{notice_id}/confirm", 409, token=gz)
else:
    print(f"  [FAIL] 创建通知失败: {r.status_code}")
    failed += 1

print("\n" + "-" * 70)
print("  组7: 管理员绑定家长")
print("-" * 70)

# Create a new guardian user and bind to a student
r = requests.post(f"{BASE}/api/auth/login",
    json={"username": "school_admin", "password": "Admin@123456"})
sa_token = r.json()["access_token"]

# Get student list to find a student
r = requests.get(f"{BASE}/api/students",
    headers={"Authorization": f"Bearer {adm}"})
students = r.json()
target_student = next((s for s in students if s["name"] == "张晨"), None)
if target_student:
    # Try binding a non-guardian user (should fail)
    test(116, "绑定非家长用户（应404）", "POST", "/api/guardian/bindings", 404, token=adm,
         json_data={"guardian_user_id": 1, "student_id": target_student["id"]})

print("\n" + "-" * 70)
print("  组8: 未登录/越权访问")
print("-" * 70)

test(117, "未登录访问my-children", "GET", "/api/guardian/my-children", 401)
test(118, "教师可以确认通知回执", "POST", "/api/notices/1/confirm", None, token=hz,
     check_fn=lambda r: r.status_code in (200, 409))

print("\n" + "=" * 70)
print(f"  完成: {passed} 通过, {failed} 失败, [{passed + failed}] 总计")
print("=" * 70)

sys.exit(0 if failed == 0 else 1)

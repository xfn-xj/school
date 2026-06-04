"""
考勤-请假完整业务闭环测试

测试场景:
  1. 班主任批量晨检（正常情况）
  2. 家长提交请假 → 审批通过 → 自动同步考勤
  3. 缺勤无请假 → 自动生成工单
  4. 有已审批请假时录入考勤 → 自动标记leave
  5. 超期未返校检查
  6. 考勤统计
  7. 权限校验（非班主任不能批量晨检）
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


print("=" * 70)
print("  考勤-请假完整业务闭环测试")
print("=" * 70)

TK = {
    "admin": login("admin", "Admin@123456"),
    "hz": login("headteacher_zhang"),   # 初一1班班主任
    "hl": login("headteacher_li"),      # 初一2班班主任
    "tw": login("teacher_wu"),          # 英语教师（非班主任）
    "gz": login("guardian_张明"),       # 张明家长（张明在初一1班）
    "sz": login("student_张明"),
}
print(f"Token 获取: {sum(1 for v in TK.values() if v)}/{len(TK)}")
adm, hz, hl, tw, gz, sz = TK["admin"], TK["hz"], TK["hl"], TK["tw"], TK["gz"], TK["sz"]

# 获取学生ID
r = requests.get(f"{BASE}/api/students", headers={"Authorization": f"Bearer {adm}"})
students = r.json()
student_zhangming = next(s for s in students if s["name"] == "张明")
student_lihua = next(s for s in students if s["name"] == "李华")
student_wangqiang = next(s for s in students if s["name"] == "王强")
student_zhangchen = next(s for s in students if s["name"] == "张晨")
print(f"  学生: 张明(id={student_zhangming['id']}), 李华(id={student_lihua['id']})")

# 获取班级信息
r = requests.get(f"{BASE}/api/classes?school_id=1",
                 headers={"Authorization": f"Bearer {adm}"})
classes = r.json()
class1_1 = next(c for c in classes if c["grade"] == "初一" and c["name"] == "1班")
class1_2 = next(c for c in classes if c["grade"] == "初一" and c["name"] == "2班")
print(f"  初一1班(id={class1_1['id']}), 初一2班(id={class1_2['id']})")

TEST_DATE = "2026-06-15"

print("\n" + "=" * 70)
print("  场景1: 班主任批量晨检")
print("=" * 70)

# 班主任张老师批量提交初一1班晨检
records = [
    {"student_id": student_zhangming["id"], "status": "present"},
    {"student_id": student_lihua["id"], "status": "present"},
    {"student_id": student_wangqiang["id"], "status": "absent"},
]
test(201, "班主任批量晨检(本班)", "POST", "/api/attendance/batch", 201, token=hz, json_data={
    "class_id": class1_1["id"],
    "date": TEST_DATE,
    "period": "morning",
    "records": records,
}, check_fn=lambda r: r.json()["created"] + r.json()["skipped"] == 3)

# 非班主任不能提交其他班
test(202, "非班主任提交跨班晨检(403)", "POST", "/api/attendance/batch", 403, token=hl, json_data={
    "class_id": class1_1["id"],
    "date": TEST_DATE,
    "period": "morning",
    "records": [{"student_id": student_zhangming["id"], "status": "present"}],
})

# 任课教师不能批量晨检
test(203, "任课教师不能批量晨检(403)", "POST", "/api/attendance/batch", 403, token=tw, json_data={
    "class_id": class1_1["id"],
    "date": TEST_DATE,
    "period": "morning",
    "records": [{"student_id": student_zhangming["id"], "status": "present"}],
})

print("\n" + "=" * 70)
print("  场景2: 缺勤无请假 → 自动生成工单")
print("=" * 70)

# 王强是缺席，没有请假 -> 应该生成工单
r = requests.get(f"{BASE}/api/attendance/records?student_id={student_wangqiang['id']}&date={TEST_DATE}",
                 headers={"Authorization": f"Bearer {adm}"})
absent_records = [rec for rec in r.json() if rec["status"] == "absent"]
test(204, "缺勤记录已创建", "GET",
     f"/api/attendance/records?student_id={student_wangqiang['id']}&date={TEST_DATE}",
     200, token=adm, check_fn=lambda r: len(absent_records) > 0)

# 检查工单
r = requests.get(f"{BASE}/api/attendance/absent-without-leave?class_id={class1_1['id']}&start_date={TEST_DATE}",
                 headers={"Authorization": f"Bearer {hz}"})
test(205, "缺勤未请假名单有记录", "GET",
     f"/api/attendance/absent-without-leave?class_id={class1_1['id']}&start_date={TEST_DATE}",
     200, token=hz, check_fn=lambda r: len(r.json()) > 0)

print("\n" + "=" * 70)
print("  场景3: 家长提交请假 → 审批 → 自动同步考勤")
print("=" * 70)

gl = login("guardian_李华")
print(f"  李华家长token: {'OK' if gl else 'FAIL'}")

# 家长为李华请假
leave_req = {
    "student_id": student_lihua["id"],
    "start_time": f"{TEST_DATE}T08:00:00Z",
    "end_time": f"{TEST_DATE}T16:00:00Z",
    "reason": "生病请假",
}
test(206, "家长提交请假", "POST", "/api/leave-requests", 201, token=gl,
     json_data=leave_req, check_fn=lambda r: r.json()["status"] == "pending")
# Get leave ID from test result
r = requests.post(f"{BASE}/api/leave-requests",
    headers={"Authorization": f"Bearer {gl}"}, json=leave_req)
leave_id = r.json()["id"]

# 班主任审批通过
test(207, "班主任审批通过", "POST", f"/api/leave-requests/{leave_id}/approve", 200, token=hz,
     json_data={"action": "approve"},
     check_fn=lambda r: r.json()["status"] == "approved")

# 检查考勤是否自动同步为 leave
r = requests.get(f"{BASE}/api/attendance/records?student_id={student_lihua['id']}&date={TEST_DATE}",
                 headers={"Authorization": f"Bearer {adm}"})
auto_leave = [rec for rec in r.json() if rec["status"] == "leave"]
test(208, "审批通过后考勤自动标记为leave", "GET",
     f"/api/attendance/records?student_id={student_lihua['id']}",
     200, token=adm, check_fn=lambda r: len(auto_leave) > 0)

print("\n" + "=" * 70)
print("  场景4: 有已审批请假时录入考勤 → 自动 leave")
print("=" * 70)

# 李华已有已审批请假，再录入考勤为 present -> 应自动转为 leave
test(209, "有请假时考勤自动变leave", "POST", "/api/attendance", None, token=hz,
     json_data={
         "student_id": student_lihua["id"],
         "class_id": class1_1["id"],
         "date": TEST_DATE,
         "period": "evening",
         "status": "present",
     },
     check_fn=lambda r: (r.status_code == 201 and r.json()["status"] == "leave")
                        or (r.status_code == 409))

print("\n" + "=" * 70)
print("  场景5: 考勤查询与统计")
print("=" * 70)

r = requests.get(f"{BASE}/api/attendance/records?class_id={class1_1['id']}&date={TEST_DATE}",
                 headers={"Authorization": f"Bearer {adm}"})
test(210, "按班级+日期查询考勤", "GET",
     f"/api/attendance/records?class_id={class1_1['id']}&date={TEST_DATE}",
     200, token=adm, check_fn=lambda r: len(r.json()) >= 3)

r = requests.get(f"{BASE}/api/attendance/summary?class_id={class1_1['id']}&start_date={TEST_DATE}&end_date={TEST_DATE}",
                 headers={"Authorization": f"Bearer {hz}"})
test(211, "考勤统计概览", "GET",
     f"/api/attendance/summary?class_id={class1_1['id']}",
     200, token=hz, check_fn=lambda r: r.json()["total_records"] > 0)

print("\n" + "=" * 70)
print("  场景6: 超期未返校检查")
print("=" * 70)

# 创建一个过去时间的请假并审批通过 (王强 - 也在初一1班, 家长不是张明)
gp_wangqiang = login("guardian_王强")
r = requests.post(f"{BASE}/api/leave-requests",
    headers={"Authorization": f"Bearer {gp_wangqiang}"},
    json={
        "student_id": student_wangqiang["id"],
        "start_time": "2026-05-01T08:00:00Z",
        "end_time": "2026-05-02T16:00:00Z",
        "reason": "过去的事假",
    })
old_leave_id = r.json()["id"]
requests.post(f"{BASE}/api/leave-requests/{old_leave_id}/approve",
    headers={"Authorization": f"Bearer {hz}"},
    json={"action": "approve"})

r = requests.post(f"{BASE}/api/leave-requests/check-overdue",
    headers={"Authorization": f"Bearer {adm}"})
test(212, "超期未返校检查", "POST", "/api/leave-requests/check-overdue", 200, token=adm,
     check_fn=lambda r: "overdue_found" in r.json() and "details" in r.json())

print("\n" + "=" * 70)
print("  场景7: 家长端数据一致性")
print("=" * 70)

# 家长查看孩子考勤中有请假
r = requests.get(f"{BASE}/api/guardian/children/{student_lihua['id']}/attendance",
                 headers={"Authorization": f"Bearer {gz}"})  # 张明家长 -> 李华 -> 403!
test(213, "家长不能查看非自己孩子考勤", "GET",
     f"/api/guardian/children/{student_lihua['id']}/attendance", 403, token=gz)

# 张明家长查看张明考勤
r = requests.get(f"{BASE}/api/guardian/children/{student_zhangming['id']}/attendance",
                 headers={"Authorization": f"Bearer {gz}"})
test(214, "家长查看自己孩子考勤", "GET",
     f"/api/guardian/children/{student_zhangming['id']}/attendance", 200, token=gz,
     check_fn=lambda r: len(r.json()) > 0)

print("\n" + "=" * 70)
print(f"  完成: {passed} 通过, {failed} 失败, [{passed + failed}] 总计")
print("=" * 70)
sys.exit(0 if failed == 0 else 1)

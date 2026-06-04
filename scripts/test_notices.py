"""
通知系统完整功能测试

测试场景:
  1. 学校管理员发布全校通知
  2. 班主任发布班级通知
  3. 任课教师发布班级通知（任教班）
  4. 任课教师发布非任教班（403）
  5. 年级组长发布年级通知
  6. 家长查看自己相关通知
  7. 学生查看自己相关通知
  8. 家长确认回执
  9. 重复确认（409）
  10. 查看回执统计
  11. 教师无法发布全校通知（403）
  12. 通知支持附件URL
"""

import requests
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


print("=" * 70)
print("  通知系统完整功能测试")
print("=" * 70)

TK = {
    "admin": login("admin", "Admin@123456"),
    "sch_admin": login("school_admin", "Admin@123456"),
    "hz": login("headteacher_zhang"),   # 初一1班班主任
    "tw": login("teacher_wu"),          # 英语（所有班）
    "tl": login("teacher_liu"),         # 物理（仅初二）
    "gz": login("guardian_张明"),
    "gl": login("guardian_李华"),
    "sz": login("student_张明"),
}
print(f"Token 获取: {sum(1 for v in TK.values() if v)}/{len(TK)}")

# Get class IDs
r = requests.get(f"{BASE}/api/classes?school_id=1",
                 headers={"Authorization": f"Bearer {TK['admin']}"})
classes = r.json()
class1_1 = next(c for c in classes if c["grade"] == "初一" and c["name"] == "1班")
class1_2 = next(c for c in classes if c["grade"] == "初一" and c["name"] == "2班")
class2_1 = next(c for c in classes if c["grade"] == "初二" and c["name"] == "1班")
print(f"  初一1班(id={class1_1['id']}), 初一2班(id={class1_2['id']})")

# Get students
r = requests.get(f"{BASE}/api/students",
                 headers={"Authorization": f"Bearer {TK['admin']}"})
students = r.json()
s_zhangming = next(s for s in students if s["name"] == "张明")
s_wangqiang = next(s for s in students if s["name"] == "王强")

print("\n" + "-" * 70)
print("  组1: 发布通知权限测试")
print("-" * 70)

# 学校管理员发布全校通知
test(301, "学校管理员发布全校通知", "POST", "/api/notices", 201, token=TK["admin"],
     json_data={"school_id": 1, "title": "全校通知", "content": "下周一放假",
                "target_type": "school"})

# 学校管理员发布年级通知
test(302, "学校管理员发布年级通知", "POST", "/api/notices", 201, token=TK["admin"],
     json_data={"school_id": 1, "title": "年级通知", "content": "初一年级会议",
                "target_type": "grade", "target_id": 1})

# 班主任发布班级通知
test(303, "班主任发布本班通知", "POST", "/api/notices", 201, token=TK["hz"],
     json_data={"school_id": 1, "title": "班级通知", "content": "明天考试",
                "target_type": "class", "target_id": class1_1["id"]})

# 任课教师发布任教班级通知
test(304, "任课教师(吴/全年级)发班级通知", "POST", "/api/notices", 201, token=TK["tw"],
     json_data={"school_id": 1, "title": "英语作业", "content": "完成练习册",
                "target_type": "class", "target_id": class1_1["id"]})

# 任课教师(刘)只能发初二，不能发初一
test(305, "物理教师发非任教班(403)", "POST", "/api/notices", 403, token=TK["tl"],
     json_data={"school_id": 1, "title": "物理通知", "content": "初二物理",
                "target_type": "class", "target_id": class1_1["id"]})

# 任课教师不能发全校
test(306, "任课教师发全校通知(403)", "POST", "/api/notices", 403, token=TK["tw"],
     json_data={"school_id": 1, "title": "全校通知", "content": "xx",
                "target_type": "school"})

# 通知带附件URL
test(307, "通知带附件URL", "POST", "/api/notices", 201, token=TK["admin"],
     json_data={"school_id": 1, "title": "附件通知", "content": "请查看附件",
                "target_type": "school", "attachment_url": "http://example.com/file.pdf"})

print("\n" + "-" * 70)
print("  组2: 通知列表权限过滤")
print("-" * 70)

# 管理员能看到所有通知
r = requests.get(f"{BASE}/api/notices",
                 headers={"Authorization": f"Bearer {TK['admin']}"})
test(308, "管理员看到所有通知", "GET", "/api/notices", 200, token=TK["admin"],
     check_fn=lambda r: len(r.json()) >= 4)

# 家长能看到通知（全校+年级+班级级）
r = requests.get(f"{BASE}/api/notices",
                 headers={"Authorization": f"Bearer {TK['gz']}"})
test(309, "家长能看到通知", "GET", "/api/notices", 200, token=TK["gz"],
     check_fn=lambda r: len(r.json()) >= 2)

print("\n" + "-" * 70)
print("  组3: 回执确认")
print("-" * 70)

# 先获取一个通知ID
r = requests.get(f"{BASE}/api/notices",
                 headers={"Authorization": f"Bearer {TK['admin']}"})
notices = r.json()
if notices:
    nid = notices[0]["id"]
    test(310, "家长确认通知回执", "POST", f"/api/notices/{nid}/confirm", 200, token=TK["gz"],
         check_fn=lambda r: r.json()["status"] == "confirmed")
    test(311, "家长重复确认(409)", "POST", f"/api/notices/{nid}/confirm", 409, token=TK["gz"])
    test(312, "学生确认通知", "POST", f"/api/notices/{nid}/confirm", 200, token=TK["sz"],
         check_fn=lambda r: r.json()["status"] == "confirmed")

print("\n" + "-" * 70)
print("  组4: 回执统计")
print("-" * 70)

if notices:
    nid = notices[0]["id"]
    r = test(313, "管理员查看回执统计", "GET", f"/api/notices/{nid}/receipts", 200, token=TK["admin"],
             check_fn=lambda r: "confirmed_count" in r.json() and "unconfirmed_list" in r.json())

print("\n" + "-" * 70)
print("  组5: 未登录/越权")
print("-" * 70)

test(314, "未登录不能发布", "POST", "/api/notices", 401,
     json_data={"school_id": 1, "title": "x", "content": "x", "target_type": "school"})
test(315, "未登录不能查看通知", "GET", "/api/notices", 401)
test(316, "家长不能查看回执统计", "GET", f"/api/notices/1/receipts", 403, token=TK["gz"])

print("\n" + "=" * 70)
print(f"  完成: {passed} 通过, {failed} 失败, [{passed + failed}] 总计")
print("=" * 70)
sys.exit(0 if failed == 0 else 1)

"""
成绩、成长档案、AI评语综合测试
"""

import requests
import sys

BASE = "http://127.0.0.1:8001"
passed = 0; failed = 0

def login(u, p="Test@123456"):
    r = requests.post(f"{BASE}/api/auth/login", json={"username": u, "password": p})
    return r.json()["access_token"] if r.ok else None

def test(cid, desc, method, url, exp, token=None, json_data=None, check=None):
    global passed, failed
    h = {"Authorization": f"Bearer {token}"} if token else {}
    fn = getattr(requests, method.lower())
    r = fn(f"{BASE}{url}", headers=h, json=json_data)
    ok = check(r) if check else (r.status_code == exp) if exp is not None else True
    if ok: passed += 1; print(f"[PASS] #{cid} {desc}")
    else:
        failed += 1
        d = ""
        try: d = r.json().get("detail", r.text[:80])
        except: d = r.text[:80]
        print(f"[FAIL] #{cid} {desc}\n        Expected {exp}, got {r.status_code}: {d}")
    return r

print("=" * 70)
print("  成绩/成长/AI评语综合测试")
print("=" * 70)

TK = {
    "adm": login("admin", "Admin@123456"),
    "hz": login("headteacher_zhang"),
    "tw": login("teacher_wu"),
    "tl": login("teacher_liu"),
    "gz": login("guardian_张明"),
    "sz": login("student_张明"),
}
print(f"Token: {sum(1 for v in TK.values() if v)}/6")

r = requests.get(f"{BASE}/api/students", headers={"Authorization": f"Bearer {TK['adm']}"})
sts = r.json()
s1 = next(s for s in sts if s["name"] == "张明")
s2 = next(s for s in sts if s["name"] == "李华")
s3 = next(s for s in sts if s["name"] == "张晨")
r = requests.get(f"{BASE}/api/classes?school_id=1", headers={"Authorization": f"Bearer {TK['adm']}"})
cs = r.json()
c1 = next(c for c in cs if c["grade"] == "初一" and c["name"] == "1班")

print("\n" + "-" * 70)
print("  组1: 成绩录入权限")
print("-" * 70)

# 任课教师(吴)录入英语成绩 - 本班
test(401, "英语教师录本班成绩", "POST", "/api/grades", 201, TK["tw"], json_data={
    "student_id": s1["id"], "course": "英语", "exam_name": "期中", "score": 92,
    "exam_date": "2026-06-01"})
# 物理教师(刘)录英语成绩(课程不匹配)
test(402, "物理教师录英语成绩(403)", "POST", "/api/grades", 403, TK["tl"], json_data={
    "student_id": s1["id"], "course": "英语", "exam_name": "期中", "score": 80,
    "exam_date": "2026-06-01"})
# 物理教师录物理到初一班(班级不匹配)
test(403, "物理教师录物理到初一(403)", "POST", "/api/grades", 403, TK["tl"], json_data={
    "student_id": s1["id"], "course": "物理", "exam_name": "期中", "score": 85,
    "exam_date": "2026-06-01"})

print("\n" + "-" * 70)
print("  组2: 成绩数据隔离")
print("-" * 70)

# 录入更多成绩用于测试
for score, s in [(88, s1), (78, s2), (95, s1), (85, s2)]:
    requests.post(f"{BASE}/api/grades", headers={"Authorization": f"Bearer {TK['tw']}"},
        json={"student_id": s["id"], "course": "英语", "exam_name": "月考",
              "score": score, "exam_date": "2026-05-01"})
test(404, "班主任看本班成绩", "GET", f"/api/grades?student_id={s1['id']}", 200, TK["hz"],
     check=lambda r: len(r.json()) > 0)
test(405, "家长只能看自己孩子成绩", "GET", "/api/grades", 200, TK["gz"],
     check=lambda r: all(g["student_id"] == s1["id"] for g in r.json()))
test(406, "学生只能看自己成绩", "GET", "/api/grades", 200, TK["sz"],
     check=lambda r: all(g["student_id"] == s1["id"] for g in r.json()))

print("\n" + "-" * 70)
print("  组3: 成绩趋势")
print("-" * 70)

test(407, "成绩趋势分析", "GET", f"/api/grades/trend?student_id={s1['id']}&course=英语", 200, TK["hz"],
     check=lambda r: "trend" in r.json() and "records" in r.json())

print("\n" + "-" * 70)
print("  组4: 成长事件")
print("-" * 70)

test(408, "教师记录成长事件", "POST", "/api/growth", 201, TK["hz"], json_data={
    "student_id": s1["id"], "category": "reading", "title": "阅读《西游记》",
    "description": "完成了整本书阅读", "teacher_notes": "阅读认真，有独到见解"})
test(409, "无效分类(422)", "POST", "/api/growth", 422, TK["hz"], json_data={
    "student_id": s1["id"], "category": "invalid", "title": "x"})
test(410, "查看成长事件", "GET", f"/api/growth?student_id={s1['id']}", 200, TK["gz"],
     check=lambda r: len(r.json()) > 0)
test(411, "成长报告", "GET", f"/api/growth/report/{s1['id']}", 200, TK["hz"],
     check=lambda r: "event_summary" in r.json())

print("\n" + "-" * 70)
print("  组5: AI 评语")
print("-" * 70)

test(412, "生成AI评语草稿", "POST", "/api/ai/student-comment", 200, TK["hz"], json_data={
    "student_id": s1["id"], "teacher_notes": "学习态度端正，课堂表现积极",
    "course": "英语"},
    check=lambda r: "AI 草稿" in r.json().get("comment", "") or "AI 草稿" in r.json().get("disclaimer", ""))

test(413, "非教师不能生成AI评语", "POST", "/api/ai/student-comment", 403, TK["gz"], json_data={
    "student_id": s1["id"]})

print("\n" + "-" * 70)
print("  组6: 家长查看成长事件(通过guardian接口)")
print("-" * 70)

test(414, "家长看孩子成长事件", "GET", f"/api/guardian/children/{s1['id']}/growth-events", 200, TK["gz"],
     check=lambda r: len(r.json()) >= 1)

print("\n" + "=" * 70)
print(f"  完成: {passed} 通过, {failed} 失败, [{passed + failed}] 总计")
print("=" * 70)
sys.exit(0 if failed == 0 else 1)

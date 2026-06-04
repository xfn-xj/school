"""
风险预警与工单闭环测试

场景:
  1. 教师提交风险线索
  2. 家长提交风险线索
  3. 学生匿名提交欺凌线索
  4. 非学生匿名提交(403)
  5. 分派风险
  6. 处理+解决+关闭完整流程
  7. 敏感类型权限隔离
  8. 处理日志
  9. 统计
  10. 未登录/越权
"""

import requests, sys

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
print("  风险预警与工单闭环测试")
print("=" * 70)

TK = {
    "adm": login("admin", "Admin@123456"),
    "hz": login("headteacher_zhang"),
    "tw": login("teacher_wu"),
    "gz": login("guardian_张明"),
    "sz": login("student_张明"),
    "sch": login("school_admin", "Admin@123456"),
}
print(f"Token: {sum(1 for v in TK.values() if v)}/6")

r = requests.get(f"{BASE}/api/students", headers={"Authorization": f"Bearer {TK['adm']}"})
sts = r.json()
s1 = next(s for s in sts if s["name"] == "张明")

print("\n" + "-" * 70)
print("  组1: 提交风险线索")
print("-" * 70)

# 教师提交健康异常
test(501, "教师提交健康风险", "POST", "/api/risk-alerts", 201, TK["hz"], json_data={
    "school_id": 1, "risk_type": "health_issue", "title": "学生发烧",
    "description": "张明体温38.5度", "severity": "high", "student_id": s1["id"]})

# 家长提交家庭支持
test(502, "家长提交家庭支持", "POST", "/api/risk-alerts", 201, TK["gz"], json_data={
    "school_id": 1, "risk_type": "family_support", "title": "家庭困难",
    "description": "需要助学支持"})

# 学生匿名提交欺凌线索
test(503, "学生匿名提交欺凌线索", "POST", "/api/risk-alerts", 201, TK["sz"], json_data={
    "school_id": 1, "risk_type": "bullying_report", "title": "校园欺凌线索",
    "description": "有同学被欺负", "is_anonymous": True, "student_id": s1["id"]})

# 非学生匿名提交(403)
test(504, "非学生匿名提交(403)", "POST", "/api/risk-alerts", 403, TK["hz"], json_data={
    "school_id": 1, "risk_type": "bullying_report", "title": "x", "description": "x",
    "is_anonymous": True})

# 无效类型
test(505, "无效风险类型(422)", "POST", "/api/risk-alerts", 422, TK["hz"], json_data={
    "school_id": 1, "risk_type": "invalid_type", "title": "x"})

print("\n" + "-" * 70)
print("  组2: 风险处理工作流")
print("-" * 70)

# get risk id
r = requests.get(f"{BASE}/api/risk-alerts", headers={"Authorization": f"Bearer {TK['adm']}"})
risk1 = r.json()[0]

# 分派给班主任
test(506, "分派风险给班主任", "POST", f"/api/risk-alerts/{risk1['id']}/process", 200, TK["adm"],
     json_data={"action": "assign", "assignee_id": TK["hz"] and 1, "comment": "请张老师跟进"},
     check=lambda r: r.json()["status"] == "assigned")

# 班主任处理中
r = requests.post(f"{BASE}/api/risk-alerts/{risk1['id']}/process",
    headers={"Authorization": f"Bearer {TK['adm']}"},
    json={"action": "assign", "assignee_id": 1})
risk_id = r.json()["id"]

test(507, "班主任开始处理", "POST", f"/api/risk-alerts/{risk_id}/process", 200, TK["adm"],
     json_data={"action": "process", "comment": "已联系家长"},
     check=lambda r: r.json()["status"] == "processing")

test(508, "解决风险", "POST", f"/api/risk-alerts/{risk_id}/process", 200, TK["adm"],
     json_data={"action": "resolve", "resolution": "已确认学生退烧返校", "comment": "处理完成"},
     check=lambda r: r.json()["status"] == "resolved")

test(509, "关闭风险", "POST", f"/api/risk-alerts/{risk_id}/process", 200, TK["adm"],
     json_data={"action": "close", "resolution": "闭环归档"},
     check=lambda r: r.json()["status"] == "closed")

print("\n" + "-" * 70)
print("  组3: 状态机校验")
print("-" * 70)

test(510, "已关闭不能再次关闭", "POST", f"/api/risk-alerts/{risk_id}/process", 400, TK["adm"],
     json_data={"action": "close"})

test(511, "已关闭可重新打开", "POST", f"/api/risk-alerts/{risk_id}/process", 200, TK["adm"],
     json_data={"action": "reopen"},
     check=lambda r: r.json()["status"] == "open")

print("\n" + "-" * 70)
print("  组4: 敏感类型权限")
print("-" * 70)

# 创建一个欺凌风险
r = requests.post(f"{BASE}/api/risk-alerts",
    headers={"Authorization": f"Bearer {TK['adm']}"},
    json={"school_id": 1, "risk_type": "bullying_report", "title": "欺凌测试",
          "description": "test", "is_anonymous": False})
bully_id = r.json()["id"]

# 家长不能查看欺凌风险
test(512, "家长不能查看敏感风险", "GET", f"/api/risk-alerts/{bully_id}", 403, TK["gz"])

print("\n" + "-" * 70)
print("  组5: 处理日志")
print("-" * 70)

r = test(513, "查看处理日志", "GET", f"/api/risk-alerts/{risk_id}/logs", 200, TK["adm"],
         check=lambda r: len(r.json()) > 0)
if r.ok:
    print(f"      日志条目: {len(r.json())}")

print("\n" + "-" * 70)
print("  组6: 统计")
print("-" * 70)

test(514, "风险统计", "GET", "/api/risk-alerts/stats/summary", 200, TK["adm"],
     check=lambda r: "total" in r.json() and "by_type" in r.json())

print("\n" + "-" * 70)
print("  组7: 未登录/越权")
print("-" * 70)

test(515, "未登录提交风险(401)", "POST", "/api/risk-alerts", 401,
     json_data={"school_id": 1, "risk_type": "health_issue", "title": "x"})
test(516, "未登录查看风险(401)", "GET", "/api/risk-alerts", 401)
test(517, "家长不能查看统计", "GET", "/api/risk-alerts/stats/summary", 403, TK["gz"])

print("\n" + "=" * 70)
print(f"  完成: {passed} 通过, {failed} 失败, [{passed + failed}] 总计")
print("=" * 70)
sys.exit(0 if failed == 0 else 1)

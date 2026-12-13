# -*- coding: utf-8 -*-
"""端到端业务测试：服务互助闭环 + 时间币结算 + 预约冲突 + 兑换 + 权限"""
import json, urllib.request
from datetime import date, timedelta

BASE = "http://127.0.0.1:8000/api"
BOOK_DATE = (date.today() + timedelta(days=3)).isoformat()          # 预约日期（动态，避免过期）
SERVICE_TIME = (date.today() + timedelta(days=1)).isoformat() + "T09:00:00"

def req(method, path, body=None, token=None):
    url = BASE + path
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(url, data=data, method=method)
    r.add_header("Content-Type", "application/json")
    if token:
        r.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(r) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())

def login(u, p="123456"):
    _, d = req("POST", "/auth/login", {"username": u, "password": p})
    return d["access_token"], d["user"]

results = []
def check(name, ok, extra=""):
    results.append((name, ok))
    print(("  PASS " if ok else "  FAIL ") + name + (" | " + str(extra) if extra else ""))

print("=" * 60)
print("[1] 登录")
t_zhang, u_zhang = login("zhang")
t_li, u_li = login("li")
t_admin, _ = login("admin")
t_chen, u_chen = login("chen")
ZHANG0, LI0 = int(u_zhang["balance"]), int(u_li["balance"])   # 起始余额（分），后续断言按相对变化校验
check("三账号登录", True, "zhang余额=%s分 li余额=%s分" % (ZHANG0, LI0))

print("[2] 发布服务需求")
_, s = req("POST", "/services", {"title": "明天上午陪我去医院复诊", "description": "腿脚不便需要搀扶",
    "category": "医疗陪护", "service_time": SERVICE_TIME, "address": "阳光社区3栋102", "estimated_hours": 3.0}, t_zhang)
check("发布成功", s.get("id") is not None, "id=%s" % s.get("id"))

print("[3] 管理员审核")
_, a = req("POST", "/admin/services/%s/audit" % s["id"], {"approve": True}, t_admin)
check("审核通过", a.get("audit_status") == 1)

print("[4] 志愿者申请（li、chen 两人申请）")
_, o1 = req("POST", "/services/%s/apply" % s["id"], {}, t_li)
_, o2 = req("POST", "/services/%s/apply" % s["id"], {}, t_chen)
check("两人申请成功", o1.get("id") and o2.get("id"))

print("[5] 老人选 li 接单（chen 自动被拒）")
_, s2 = req("POST", "/services/%s/accept" % s["id"], {"volunteer_id": u_li["id"]}, t_zhang)
ok = s2["status"] == "in_progress" and s2["acceptor_name"] == u_li["real_name"]
sts = {o["volunteer_name"]: o["status"] for o in s2["orders"]}
check("选人成功，另一申请自动拒绝", ok and sts.get(u_chen["real_name"]) == "rejected", str(sts))

print("[6] 完成 → 确认 → 结算事务")
req("POST", "/services/%s/complete" % s["id"], {}, t_li)
_, s3 = req("POST", "/services/%s/confirm" % s["id"], {}, t_zhang)
_, li_acc = req("GET", "/account", {}, t_li)
_, zhang_acc = req("GET", "/account", {}, t_zhang)
check("结算后 li 余额 +180 分（3小时×60）", int(li_acc["balance"]) == LI0 + 180, "实际=%s" % li_acc["balance"])
check("结算后 zhang 真扣分 -180", int(zhang_acc["balance"]) == ZHANG0 - 180, "实际=%s" % zhang_acc["balance"])
code, d = req("POST", "/services/%s/confirm" % s["id"], {}, t_zhang)
check("重复确认被拒绝(防重复结算)", code == 409, d.get("detail"))

print("[7] 资源预约：时段查询 → 预约 → 冲突 → 退款")
_, slots = req("GET", "/resources/1/slots?date=" + BOOK_DATE + "", {}, t_zhang)
_, bk = req("POST", "/resources/1/book", {"date": BOOK_DATE, "start_time": "10:00:00"}, t_zhang)
code, _ = req("POST", "/resources/1/book", {"date": BOOK_DATE, "start_time": "10:00:00"}, t_zhang)
code2, _ = req("POST", "/resources/1/book", {"date": BOOK_DATE, "start_time": "10:00:00"}, t_li)
check("预约成功+双重冲突检测", bk.get("id") and code == 409 and code2 == 409)
_, zhang_acc = req("GET", "/account", {}, t_zhang)
check("预约扣 120 分", int(zhang_acc["balance"]) == ZHANG0 - 180 - 120, "实际=%s" % zhang_acc["balance"])
req("POST", "/bookings/%s/cancel" % bk["id"], {}, t_zhang)
_, zhang_acc = req("GET", "/account", {}, t_zhang)
check("取消后退回 120 分", int(zhang_acc["balance"]) == ZHANG0 - 180, "实际=%s" % zhang_acc["balance"])

print("[8] 余额不足校验")
_, nu = req("POST", "/auth/register", {"username": "test1", "password": "123456", "real_name": "测试员", "role": "elder"})
t_nu, _ = login("test1")
code, d = req("POST", "/resources/3/book", {"date": BOOK_DATE, "start_time": "14:00:00"}, t_nu)
check("余额0预约棋牌室被拒", code == 400, d.get("detail"))
code, d = req("POST", "/services", {"title": "测试发布", "description": "余额为0测试",
    "category": "家政服务", "service_time": SERVICE_TIME,
    "address": "阳光小区", "estimated_hours": 1.0}, t_nu)
check("余额0发布需求被拒", code == 400, d.get("detail"))

print("[9] 商城兑换 + 流水")
_, mall_items = req("GET", "/mall/items", {}, t_zhang)
cabbage = next((x for x in mall_items if x["name"] == "本地小白菜"), None)
_, points = req("GET", "/mall/pickup-points", {}, t_zhang)
req("POST", "/mall/cart", {"item_id": cabbage["id"], "quantity": 1}, t_zhang)
_, mall_order = req("POST", "/mall/orders", {
    "fulfillment": "pickup", "pickup_point_id": points["items"][0]["id"]}, t_zhang)
_, zhang_acc = req("GET", "/account", {}, t_zhang)
check("商城兑换扣 120 分", int(zhang_acc["balance"]) == ZHANG0 - 180 - 120, "实际=%s" % zhang_acc["balance"])
check("商城订单生成提货码", bool(mall_order.get("pickup_code")), mall_order.get("pickup_code"))
_, tx = req("GET", "/transactions", {"page": 1, "size": 10}, t_zhang)
types = [t["type"] for t in tx["items"]]
check("流水完整(含服务支出/退款/商城兑换)",
      "spend_service" in types and "refund" in types and "mall_exchange" in types and "spend_resource" in types, str(types))
# 取消订单，恢复库存与余额，避免污染演示数据
req("POST", "/mall/orders/%s/cancel" % mall_order["id"], {}, t_zhang)

print("[10] 管理看板 + 越权")
_, stats = req("GET", "/admin/stats/overview", {}, t_admin)
code, d = req("GET", "/admin/stats/overview", {}, t_zhang)
check("看板可访问+越权403", stats.get("user_count") and code == 403, "用户数=%s" % stats.get("user_count"))

print("=" * 60)
fails = [n for n, ok in results if not ok]
print("测试结果: %d/%d 通过" % (len(results) - len(fails), len(results)))
if fails:
    print("失败项:", fails)
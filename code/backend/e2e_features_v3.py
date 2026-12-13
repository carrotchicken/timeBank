# -*- coding: utf-8 -*-
"""第三轮新功能端到端测试：智能匹配/超时自动派单 + 紧急呼救 + 社区活动接龙

- 使用临时账号 tb_e3（老人）/ tb_v3a、tb_v3b、tb_v3c（志愿者），测试结束自动清理；
- 运行前请先启动后端（127.0.0.1:8000），然后执行：
      python e2e_features_v3.py
"""
import json
import os
import urllib.request
import uuid
from datetime import date, datetime, timedelta

import pymysql

BASE = "http://127.0.0.1:8000/api"
ROOT = "http://127.0.0.1:8000"
MEDIA_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "media")
DB = dict(host="127.0.0.1", port=3306, user="root", password="1234",
          charset="utf8mb4", database="time_bank")
TMP_USERNAMES = ["tb_e3", "tb_v3a", "tb_v3b", "tb_v3c"]
TMP_NAMES = ["测试老人E3", "测试志愿者A", "测试志愿者B", "测试志愿者C"]
SERVICE_TIME = (date.today() + timedelta(days=1)).isoformat() + "T09:00:00"
ACT_TIME = (datetime.now() + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%S")

results = []


def check(name, ok, extra=""):
    results.append((name, ok))
    print(("  PASS " if ok else "  FAIL ") + name + (" | " + str(extra) if extra else ""))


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


def req_multipart(path, fields, files, token=None):
    """multipart/form-data 请求（故事录音上传用）"""
    boundary = "----tb" + uuid.uuid4().hex
    body = b""
    for k, v in fields.items():
        body += (f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n').encode("utf-8")
    for k, (fname, content, ctype) in files.items():
        body += (f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"; filename="{fname}"\r\n'
                 f"Content-Type: {ctype}\r\n\r\n").encode("utf-8") + content + b"\r\n"
    body += f"--{boundary}--\r\n".encode()
    r = urllib.request.Request(ROOT + path, data=body, method="POST")
    r.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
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


# ---------------- 测试数据清理（幂等，跑前跑后各一次） ----------------
def cleanup():
    conn = pymysql.connect(**DB)
    cur = conn.cursor()
    fmt = ",".join(["%s"] * len(TMP_USERNAMES))
    cur.execute(f"SELECT id FROM users WHERE username IN ({fmt})", TMP_USERNAMES)
    ids = [r[0] for r in cur.fetchall()]
    cur.execute("SELECT id FROM users WHERE username='__pool__'")
    pool_row = cur.fetchone()
    pool_id = pool_row[0] if pool_row else None

    if ids:
        fids = ",".join(["%s"] * len(ids))
        # 先取出临时用户上传/关联的活动照片路径（删除记录前）
        cur.execute(f"SELECT path FROM activity_photos WHERE uploader_id IN ({fids}) OR activity_id IN "
                    f"(SELECT id FROM activities WHERE organizer_id IN ({fids}))", ids + ids)
        photos = [r[0] for r in cur.fetchall()]

        # 蓄水池侧流水：所有与临时账号相关的记录（备注里含临时账号姓名：捐赠回执/救助补助/周榜奖励），
        # 删除后按删除行的净额还原池子余额
        if pool_id:
            name_clauses = " OR ".join(["remark LIKE %s"] * len(TMP_NAMES))
            cur.execute("SELECT id, amount FROM time_transactions "
                        "WHERE user_id=%%s AND (%s)" % name_clauses,
                        [pool_id] + ["%%%s%%" % n for n in TMP_NAMES])
            rows = cur.fetchall()
            if rows:
                delta = sum(float(r[1]) for r in rows)
                cur.execute(f"DELETE FROM time_transactions WHERE id IN ({','.join(['%s'] * len(rows))})",
                            [r[0] for r in rows])
                cur.execute("UPDATE time_accounts SET balance = balance - %s WHERE user_id = %s", (delta, pool_id))

        # 删除临时用户相关业务数据（按外键依赖逆序）
        cur.execute(f"DELETE FROM activity_photos WHERE uploader_id IN ({fids}) OR activity_id IN "
                    f"(SELECT id FROM activities WHERE organizer_id IN ({fids}))", ids + ids)
        cur.execute(f"DELETE FROM activity_signups WHERE user_id IN ({fids}) OR activity_id IN "
                    f"(SELECT id FROM activities WHERE organizer_id IN ({fids}))", ids + ids)
        cur.execute(f"DELETE FROM activities WHERE organizer_id IN ({fids})", ids)
        cur.execute(f"DELETE FROM emergency_calls WHERE elder_id IN ({fids}) OR responder_id IN ({fids})", ids + ids)
        cur.execute(f"DELETE FROM service_reviews WHERE reviewer_id IN ({fids}) OR reviewed_id IN ({fids})", ids + ids)
        cur.execute(f"DELETE FROM service_invites WHERE volunteer_id IN ({fids}) OR request_id IN "
                    f"(SELECT id FROM service_requests WHERE publisher_id IN ({fids}))", ids + ids)
        cur.execute(f"DELETE FROM service_orders WHERE volunteer_id IN ({fids}) OR request_id IN "
                    f"(SELECT id FROM service_requests WHERE publisher_id IN ({fids}))", ids + ids)
        cur.execute(f"DELETE FROM service_requests WHERE publisher_id IN ({fids})", ids)
        cur.execute(f"DELETE FROM resource_bookings WHERE user_id IN ({fids})", ids)
        cur.execute(f"DELETE FROM time_transactions WHERE user_id IN ({fids})", ids)
        cur.execute(f"DELETE FROM time_accounts WHERE user_id IN ({fids})", ids)
        cur.execute(f"DELETE FROM messages WHERE from_id IN ({fids}) OR to_id IN ({fids})", ids + ids)
        cur.execute(f"DELETE FROM friendships WHERE user_id IN ({fids}) OR friend_id IN ({fids})", ids + ids)
        cur.execute(f"DELETE FROM friend_requests WHERE from_id IN ({fids}) OR to_id IN ({fids})", ids + ids)
        cur.execute(f"DELETE FROM care_warnings WHERE user_id IN ({fids})", ids)
        cur.execute(f"DELETE FROM elder_care_settings WHERE user_id IN ({fids})", ids)
        cur.execute(f"DELETE FROM time_loans WHERE borrower_id IN ({fids}) OR lender_id IN ({fids})", ids + ids)
        cur.execute(f"DELETE FROM users WHERE id IN ({fids})", ids)

        # 删除测试上传的活动照片
        for path in photos:
            fp = os.path.join(MEDIA_ROOT, path) if path else None
            if fp and os.path.exists(fp):
                os.remove(fp)

    conn.commit()
    cur.close()
    conn.close()
    print("  （临时测试数据已清理）")


# ==================== 测试开始 ====================
print("=" * 60)
print("[0] 清理旧测试数据 + 注册临时账号")
cleanup()
t_admin, _ = login("admin")
for u, n, role in zip(TMP_USERNAMES, TMP_NAMES, ["elder", "volunteer", "volunteer", "volunteer"]):
    req("POST", "/auth/register", {"username": u, "password": "123456", "real_name": n, "role": role})
t_e, u_e = login("tb_e3")
t_a, u_a = login("tb_v3a")
t_b, u_b = login("tb_v3b")
t_c, u_c = login("tb_v3c")
# 注资：老人 20 时间币、志愿者 A 20 时间币（用于后续打赏/捐赠）
req("POST", f"/admin/users/{u_e['id']}/adjust", {"amount": 1200, "remark": "自动化测试注资"}, t_admin)
req("POST", f"/admin/users/{u_a['id']}/adjust", {"amount": 1200, "remark": "自动化测试注资"}, t_admin)
_, me_a = req("GET", "/users/me", {}, t_a)
check("临时账号注册 + 注资成功（1200 分）", int(me_a["balance"]) == 1200, "v3a 余额=%s" % me_a["balance"])

print("[1] 智能匹配：发布 → 审核 → 推荐 Top5")
_, s1 = req("POST", "/services", {"title": "智能匹配测试-陪诊", "description": "测试",
    "category": "医疗陪护", "service_time": SERVICE_TIME, "address": "阳光社区9栋901",
    "estimated_hours": 1.0}, t_e)
req("POST", f"/admin/services/{s1['id']}/audit", {"approve": True}, t_admin)
_, rec = req("GET", f"/services/{s1['id']}/recommend", {}, t_e)
names = [i["volunteer_name"] for i in rec.get("items", [])]
scores = [i["score"] for i in rec.get("items", [])]
# 推荐池包含志愿者与持证银龄志愿者（演示数据中张奶奶可能已获资格），只校验排序与有效性
ok = len(rec.get("items", [])) >= 2 and scores == sorted(scores, reverse=True) \
     and all(i["score"] > 0 for i in rec.get("items", []))
check("推荐 Top5（按匹配分降序，含银龄志愿者）", ok, str(list(zip(names, scores))))
sample = rec["items"][0] if rec.get("items") else {}
check("含匹配分与推荐理由标签", sample.get("score", 0) > 0 and len(sample.get("tags", [])) > 0,
      f"score={sample.get('score')} tags={sample.get('tags')}")
code, _ = req("GET", f"/services/{s1['id']}/recommend", {}, t_b)
check("非发布者查看推荐被拒(403)", code == 403)

print("[2] 邀请 → 接受 → 选人后邀请失效")
_, iv_a = req("POST", f"/services/{s1['id']}/invite", {"volunteer_id": u_a["id"]}, t_e)
code, _ = req("POST", f"/services/{s1['id']}/invite", {"volunteer_id": u_a["id"]}, t_e)
check("邀请成功 + 重复邀请被拒(409)", iv_a.get("invite_id") and code == 409)
_, iv_b = req("POST", f"/services/{s1['id']}/invite", {"volunteer_id": u_b["id"]}, t_e)
_, my_iv = req("GET", "/services/invites/mine", {}, t_a)
item = next((x for x in my_iv if x["request_id"] == s1["id"]), None)
check("志愿者收到邀请（含匹配分/来源/发布者）",
      item and item["status"] == "pending" and item["source"] == "manual" and item["match_score"] > 0,
      item and f"score={item['match_score']}")
_, cnt = req("GET", "/friends/requests/count", {}, t_a)
check("导航红点统计含接单邀请", cnt.get("invites", 0) >= 1, "invites=%s" % cnt.get("invites"))
code, d = req("POST", f"/services/invites/{iv_a['invite_id']}/accept", {}, t_b)
check("非本人接受邀请被拒(403)", code == 403)
req("POST", f"/services/invites/{iv_a['invite_id']}/accept", {}, t_a)
_, applied = req("GET", "/services/applied", {}, t_a)
check("接受邀请后自动生成接单申请", any(r["id"] == s1["id"] for r in applied))
req("POST", f"/services/{s1['id']}/apply", {}, t_b)   # B 未接受邀请，改为手动申请
_, s1b = req("POST", f"/services/{s1['id']}/accept", {"volunteer_id": u_a["id"]}, t_e)
sts = {o["volunteer_name"]: o["status"] for o in s1b["orders"]}
first = s1b["orders"][0]
check("发布者选人：A承接/B自动拒绝", sts.get("测试志愿者A") == "accepted" and sts.get("测试志愿者B") == "rejected", str(sts))
check("申请列表带匹配分（按匹配分排序）", first.get("match_score") is not None, f"首位={first['volunteer_name']} score={first.get('match_score')}")
_, my_iv_b = req("GET", "/services/invites/mine", {}, t_b)
iv_b2 = next((x for x in my_iv_b if x["request_id"] == s1["id"]), None)
check("需求被承接后：未处理的邀请自动失效(expired)", iv_b2 and iv_b2["status"] == "expired", iv_b2 and iv_b2["status"])
_, my_iv_a3 = req("GET", "/services/invites/mine", {}, t_a)
iv_a2 = next((x for x in my_iv_a3 if x["request_id"] == s1["id"]), None)
check("已接受的邀请保持 accepted", iv_a2 and iv_a2["status"] == "accepted", iv_a2 and iv_a2["status"])

print("[3] 超时自动派单（管理员演示接口：指定需求立即派单）")
_, s2 = req("POST", "/services", {"title": "自动派单测试-代购", "description": "测试",
    "category": "代办跑腿", "service_time": SERVICE_TIME, "address": "阳光社区9栋901",
    "estimated_hours": 1.0}, t_e)
req("POST", f"/admin/services/{s2['id']}/audit", {"approve": True}, t_admin)
_, disp = req("POST", f"/admin/services/dispatch?request_id={s2['id']}", {}, t_admin)
names = [(i["volunteer_name"], i["score"]) for i in disp.get("invites", [])]
ok = disp.get("created") == 3 and all(i["request_id"] == s2["id"] and i["score"] > 0 and i["reason"]
                                      for i in disp["invites"])
check("自动派单：向匹配分 Top3 志愿者发邀请（含匹配分与理由）", ok, str(names))
# 匹配分最高的志愿者（李阿姨 80 分）应在「接单邀请」中收到系统派单
t_li, _ = login("li")
_, inbox_li = req("GET", "/services/invites/mine", {}, t_li)
found = any(x["request_id"] == s2["id"] and x["source"] == "auto" and x["status"] == "pending"
            for x in inbox_li if x["request_id"] == s2["id"])
check("受邀志愿者可见系统派单邀请（source=auto）", found and "李阿姨" in [n for n, _ in names], str(names))
code, _ = req("POST", f"/admin/services/dispatch?request_id={s2['id']}", {}, t_b)
check("非管理员触发派单被拒(403)", code == 403)

print("[4] 紧急呼救：信息设置 → 呼救 → 响应 → 处置+蓄水池补助")
req("POST", "/emergency/info", {"address": "阳光社区9栋901", "emergency_contact": "测试子女 13000000000",
    "medical_note": "高血压"}, t_e)
_, info = req("GET", "/emergency/info", {}, t_e)
check("紧急信息保存/读取", info.get("address") == "阳光社区9栋901" and info.get("medical_note") == "高血压")
_, call1 = req("POST", "/emergency/call", {"reason": "头晕摔倒"}, t_e)
c1 = call1["call"]
check("一键呼救触发（快照住址/病史）",
      c1["status"] == "triggered" and c1["address"] == "阳光社区9栋901" and c1["medical_note"] == "高血压")
_, call2 = req("POST", "/emergency/call", {"reason": "重复呼救"}, t_e)
check("防误触：已有进行中呼救不重复创建", call2.get("is_active") and call2["call"]["id"] == c1["id"])
code, _ = req("POST", f"/emergency/{c1['id']}/respond", {}, t_e)
check("老人不能自己响应(403)", code == 403)
_, resp1 = req("POST", f"/emergency/{c1['id']}/respond", {}, t_a)
check("志愿者响应成功（记录响应人）",
      resp1["call"]["status"] == "responding" and resp1["call"]["responder_name"] == "测试志愿者A")
code, d = req("POST", f"/emergency/{c1['id']}/respond", {}, t_b)
check("并发抢响应：第二人被拒(409)", code == 409, d.get("detail"))
req("POST", "/pool/donate", {"amount": 600, "remark": "测试捐赠"}, t_a)
code, _ = req("POST", f"/admin/emergency/{c1['id']}/handle", {"note": "测试处置", "reward_amount": 120}, t_a)
check("非管理员处置被拒(403)", code == 403)
_, h1 = req("POST", f"/admin/emergency/{c1['id']}/handle",
            {"note": "已上门查看，无大碍，家属已到", "reward_amount": 120}, t_admin)
_, me_a2 = req("GET", "/users/me", {}, t_a)
check("管理员处置 + 蓄水池发放救助补助 120 分",
      h1["call"]["status"] == "handled" and int(h1["call"]["reward_amount"]) == 120
      and int(me_a2["balance"]) == 720, f"v3a余额={me_a2['balance']}")
_, call3 = req("POST", "/emergency/call", {"reason": "误报测试"}, t_e)
_, cancel = req("POST", f"/emergency/{call3['call']['id']}/cancel", {}, t_e)
check("呼救取消（误报）", cancel["call"]["status"] == "cancelled")
_, am = req("GET", f"/emergency/{c1['id']}", {}, t_a)
check("响应者可见呼救详情", am["status"] == "handled" and am["handle_note"].startswith("已上门"))

print("[5] 社区活动：发起 → 审核 → 接龙报名 → 志愿岗 → 状态流转 → 结束结算 + 活动相册")
_, acts = req("GET", "/activities", {}, t_e)
demo = [a for a in acts if a["title"] == "重阳节包饺子活动"]
check("演示活动与接龙名单已就绪", len(acts) >= 2 and demo and demo[0]["signup_count"] >= 3,
      str([(a["title"], a["signup_count"]) for a in acts]))
_, act1 = req("POST", "/activities", {"title": "测试活动-邻里茶话会", "category": "文体娱乐",
    "description": "自动化测试", "location": "社区活动室", "start_time": ACT_TIME,
    "capacity": 5, "need_volunteer": True, "volunteer_slots": 1, "volunteer_reward": 60,
    "volunteer_desc": "1名摄影志愿者"}, t_e)
check("居民发起活动（待审核）", act1.get("id") and act1.get("audit_status") == 0, str(act1))
code, _ = req("POST", f"/activities/{act1['id']}/signup", {}, t_b)
check("未审核活动不能报名(409)", code == 409)
_, pend = req("GET", "/admin/activities/pending", {}, t_admin)
check("管理员待审列表含该活动", any(a["id"] == act1["id"] for a in pend))
code, _ = req("POST", f"/admin/activities/{act1['id']}/audit", {"approve": False}, t_admin)
check("驳回必须填原因(400)", code == 400)
req("POST", f"/admin/activities/{act1['id']}/audit", {"approve": True}, t_admin)

_, s_b = req("POST", f"/activities/{act1['id']}/signup", {"remark": "带老伴一起去"}, t_b)
check("接龙报名成功（第1位，带备注）",
      s_b["signup"]["seq"] == 1 and s_b["signup"]["remark"] == "带老伴一起去", str(s_b["signup"]))
_, s_a = req("POST", f"/activities/{act1['id']}/signup", {"is_volunteer": True}, t_a)
check("认领志愿岗位", s_a["signup"]["seq"] == 2 and s_a["signup"]["is_volunteer"] is True)
code, _ = req("POST", f"/activities/{act1['id']}/signup", {}, t_b)
check("重复报名被拒(409)", code == 409)
code, d = req("POST", f"/activities/{act1['id']}/signup", {"is_volunteer": True}, t_c)
check("志愿岗位已满被拒(409)", code == 409, d.get("detail"))
code, _ = req("POST", f"/activities/{act1['id']}/signup", {}, t_e)
check("发起人不能报名(400)", code == 400)
req("POST", f"/activities/{act1['id']}/signup", {}, t_c)
_, det = req("GET", f"/activities/{act1['id']}", {}, t_b)
check("接龙名单按序号展示", [x["seq"] for x in det["signups"]] == [1, 2, 3]
      and det["signups"][2]["user_name"] == "测试志愿者C",
      str([(x["seq"], x["user_name"]) for x in det["signups"]]))
check("报名计数与志愿计数", det["signup_count"] == 3 and det["volunteer_count"] == 1)
req("POST", f"/activities/{act1['id']}/leave", {}, t_c)
_, det2 = req("GET", f"/activities/{act1['id']}", {}, t_b)
check("取消报名生效", det2["signup_count"] == 2)
req("POST", f"/activities/{act1['id']}/signup", {}, t_c)

_, act2 = req("POST", "/activities", {"title": "测试活动-限量报名", "category": "学习讲座",
    "location": "社区活动室", "start_time": ACT_TIME, "capacity": 1}, t_e)
req("POST", f"/admin/activities/{act2['id']}/audit", {"approve": True}, t_admin)
req("POST", f"/activities/{act2['id']}/signup", {}, t_b)
code, d = req("POST", f"/activities/{act2['id']}/signup", {}, t_c)
check("人数上限：满员后报名被拒(409)", code == 409, d.get("detail"))

conn = pymysql.connect(**DB)
cur = conn.cursor()
cur.execute("UPDATE activities SET start_time = DATE_SUB(NOW(), INTERVAL 1 HOUR) WHERE id=%s", (act1["id"],))
conn.commit()
cur.close()
conn.close()
_, adv = req("POST", "/admin/activities/advance", {}, t_admin)
_, det3 = req("GET", f"/activities/{act1['id']}", {}, t_b)
check("定时流转：活动进入进行中（报名截止）", det3["status"] == "ongoing" and adv["advanced"] >= 1)
t_li, _ = login("li")
code, d = req("POST", f"/activities/{act1['id']}/signup", {}, t_li)
check("活动开始后报名截止(409)", code == 409, d.get("detail"))
code, _ = req("POST", f"/activities/{act1['id']}/leave", {}, t_c)
check("活动开始后不能取消报名(409)", code == 409)

code, ph = req_multipart(f"/api/activities/{act1['id']}/photos", {},
    {"files": ("site.png", b"\x89PNG\r\n\x1a\nfake-image-bytes", "image/png")}, t_e)
check("发起人上传活动照片", code == 200 and "上传" in str(ph.get("message")), str(ph))
_, det4 = req("GET", f"/activities/{act1['id']}", {}, t_b)
check("活动相册可展示", len(det4["photos"]) == 1)
r = urllib.request.Request(ROOT + det4["photos"][0]["path"])
with urllib.request.urlopen(r) as resp:
    img_ok = resp.status == 200 and len(resp.read()) > 0
check("照片通过静态服务可访问", img_ok)
code, _ = req_multipart(f"/api/activities/{act1['id']}/photos", {},
    {"files": ("x.png", b"xx", "image/png")}, t_b)
check("非发起人上传照片被拒(403)", code == 403)

_, me_a3 = req("GET", "/users/me", {}, t_a)
bal_before = int(me_a3["balance"])
code, _ = req("POST", f"/activities/{act1['id']}/finish", {"volunteer_ids": [s_a["signup"]["id"]]}, t_c)
check("非发起人结束活动被拒(403)", code == 403)
_, fin = req("POST", f"/activities/{act1['id']}/finish", {"volunteer_ids": [s_a["signup"]["id"]]}, t_e)
_, me_a4 = req("GET", "/users/me", {}, t_a)
check("结束活动：蓄水池发放 60 分志愿补助",
      fin["rewarded_count"] == 1 and int(me_a4["balance"]) == bal_before + 60,
      f"志愿者余额 {bal_before} -> {me_a4['balance']}")
code, _ = req("POST", f"/activities/{act1['id']}/finish", {"volunteer_ids": []}, t_e)
check("重复结算被拒(409)", code == 409)
_, det5 = req("GET", f"/activities/{act1['id']}", {}, t_b)
check("结束后状态与到场/发放记录", det5["status"] == "finished" and det5["settled_at"] is not None
      and any(x["rewarded"] and x["attended"] for x in det5["signups"]))
req("POST", f"/activities/{act2['id']}/cancel", {}, t_e)
_, det6 = req("GET", f"/activities/{act2['id']}", {}, t_e)
check("发起人取消活动", det6["status"] == "cancelled")

print("[6] 清理测试数据")
cleanup()

print("=" * 60)
fails = [n for n, ok in results if not ok]
print("测试结果: %d/%d 通过" % (len(results) - len(fails), len(results)))
if fails:
    print("失败项:", fails)
    raise SystemExit(1)

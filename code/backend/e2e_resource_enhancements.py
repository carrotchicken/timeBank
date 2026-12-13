# -*- coding: utf-8 -*-
"""端到端测试：资源收藏 / 候补队列 / 归还审核 / 逾期提醒

运行前：
    1. 后端已启动
    2. 已执行 database/migrate_v12.py 与 migrate_v13.py

用法（在 code/backend 目录）：
    python e2e_resource_enhancements.py
测试结束会清理预约、流水、候补、收藏、照片与提醒消息，并恢复演示账号余额。
"""
import base64
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import httpx
import pymysql

BASE = "http://127.0.0.1:8000/api"
DB = dict(host="127.0.0.1", port=3306, user="root", password="1234",
          charset="utf8mb4", database="time_bank")
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk"
    "YAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)

passed = 0
failed = 0
created_bookings = []
created_waitlists = []
created_photos = []
balance_snapshot = {}
message_pairs = []


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print("  [OK] %s" % name)
    else:
        failed += 1
        print("  [FAIL] %s %s" % (name, detail))


def login(client, username):
    r = client.post("/auth/login", json={"username": username, "password": "123456"})
    r.raise_for_status()
    data = r.json()
    return {"Authorization": "Bearer " + data["access_token"]}, data["user"]


def cleanup():
    conn = pymysql.connect(**DB)
    cur = conn.cursor()
    for bid in created_bookings:
        cur.execute("SELECT return_photo FROM resource_bookings WHERE id=%s", (bid,))
        row = cur.fetchone()
        if row and row[0] and row[0].startswith("/media/returns/"):
            p = Path(__file__).resolve().parent / "media" / "returns" / row[0].rsplit("/", 1)[-1]
            try:
                p.unlink()
            except FileNotFoundError:
                pass
        cur.execute("DELETE FROM time_transactions WHERE ref_type='resource' AND ref_id=%s", (bid,))
        cur.execute("DELETE FROM resource_bookings WHERE id=%s", (bid,))
    for wid in created_waitlists:
        cur.execute("DELETE FROM resource_waitlist WHERE id=%s", (wid,))
    # 删除测试产生的候补/审核/逾期系统消息
    cur.execute("DELETE FROM messages WHERE content LIKE %s OR content LIKE %s OR content LIKE %s",
                ("%资源候补通知%", "%归还审核%", "%资源归还提醒%"))
    for uid, balance in balance_snapshot.items():
        cur.execute("UPDATE time_accounts SET balance=%s WHERE user_id=%s", (balance, uid))
    conn.commit()
    conn.close()


def find_free_slot(client, h, min_offset=40):
    resources = client.get("/resources", headers=h).json()
    for r in resources:
        for offset in range(min_offset, min_offset + 40):
            day = (date.today() + timedelta(days=offset)).isoformat()
            data = client.get("/resources/%s/slots" % r["id"], headers=h, params={"date": day}).json()
            free = [s for s in data["slots"] if s["status"] == "free"]
            if free:
                return r, day, free[0]
    return None, None, None


def main():
    client = httpx.Client(base_url=BASE, timeout=30)
    hz, zhang = login(client, "zhang")
    hg, gatito = login(client, "gatito")
    ha, admin = login(client, "admin")
    balance_snapshot[zhang["id"]] = client.get("/account", headers=hz).json()["balance"]

    try:
        print("\n== 一、常用资源收藏 ==")
        resources = client.get("/resources", headers=hz).json()
        target = resources[0]
        r = client.post("/resources/%s/favorite" % target["id"], headers=hz)
        check("收藏资源成功", r.status_code == 200)
        resources = client.get("/resources", headers=hz).json()
        check("列表返回 is_favorite=True",
              any(x["id"] == target["id"] and x["is_favorite"] for x in resources))
        r = client.delete("/resources/%s/favorite" % target["id"], headers=hz)
        check("取消收藏成功", r.status_code == 200)
        resources = client.get("/resources", headers=hz).json()
        check("取消后 is_favorite=False",
              all(not x["is_favorite"] for x in resources if x["id"] == target["id"]))

        print("\n== 二、资源候补队列 ==")
        res, day, slot = find_free_slot(client, hz)
        check("找到可预约资源", res is not None)
        if res:
            r = client.post("/resources/%s/book" % res["id"], headers=hz,
                            json={"date": day, "start_time": slot["start"] + ":00"})
            check("创建占用预约", r.status_code == 200, r.text[:160])
            booking = r.json()
            created_bookings.append(booking["id"])
            r = client.post("/resources/%s/waitlist" % res["id"], headers=hg,
                            json={"date": day, "start_time": slot["start"] + ":00"})
            check("其他用户加入候补", r.status_code == 200, r.text[:160])
            wid = r.json().get("id")
            created_waitlists.append(wid)
            waits = client.get("/bookings/waitlist/mine", headers=hg).json()
            check("候补列表状态为 waiting",
                  any(w["id"] == wid and w["status"] == "waiting" for w in waits))
            r = client.post("/bookings/%s/cancel" % booking["id"], headers=hz)
            check("原预约取消", r.status_code == 200, r.text[:160])
            waits = client.get("/bookings/waitlist/mine", headers=hg).json()
            check("取消后候补变为已通知",
                  any(w["id"] == wid and w["status"] == "notified" for w in waits))
            msgs = client.get("/messages/%s" % admin["id"], headers=hg).json()
            check("候补用户收到系统通知",
                  any("资源候补通知" in m["content"] for m in msgs))

        print("\n== 三、归还审核 ==")
        res, day, slot = find_free_slot(client, hz)
        if res:
            r = client.post("/resources/%s/book" % res["id"], headers=hz,
                            json={"date": day, "start_time": slot["start"] + ":00"})
            booking = r.json()
            bid = booking["id"]
            created_bookings.append(bid)
            r = client.post("/bookings/%s/return" % bid, headers=hz,
                            data={"returned_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
                                  "note": "测试归还审核"},
                            files={"file": ("return.png", PNG, "image/png")})
            check("居民归还成功", r.status_code == 200, r.text[:160])
            r = client.get("/admin/resource-bookings", headers=ha,
                           params={"status": "returned", "review": "pending"})
            rows = [x for x in r.json() if x["id"] == bid]
            check("管理员待审核列表可见", len(rows) == 1)
            r = client.post("/admin/resource-bookings/%s/review" % bid, headers=ha,
                            json={"condition": "good", "note": "测试审核：完好"})
            check("管理员审核成功", r.status_code == 200, r.text[:160])
            check("审核结果为完好", r.json().get("return_condition") == "good")
            msgs = client.get("/messages/%s" % admin["id"], headers=hz).json()
            check("居民收到审核结果消息",
                  any("归还审核" in m["content"] for m in msgs))

        print("\n== 四、逾期自动提醒 ==")
        conn = pymysql.connect(**DB)
        cur = conn.cursor()
        cur.execute("SELECT id FROM resources ORDER BY id LIMIT 1")
        rid = cur.fetchone()[0]
        yesterday = date.today() - timedelta(days=1)
        cur.execute("""
            INSERT INTO resource_bookings
                (resource_id, user_id, booking_date, start_time, end_time, cost, status)
            VALUES (%s, %s, %s, '08:00:00', '10:00:00', 0, 'booked')
        """, (rid, zhang["id"], yesterday))
        overdue_id = cur.lastrowid
        created_bookings.append(overdue_id)
        conn.commit()
        conn.close()
        r = client.post("/admin/resource-bookings/check-overdue", headers=ha)
        check("逾期检查接口正常", r.status_code == 200, r.text[:160])
        check("至少提醒一条逾期记录", r.json().get("reminded", 0) >= 1)
        conn = pymysql.connect(**DB)
        cur = conn.cursor()
        cur.execute("SELECT overdue_reminded_at FROM resource_bookings WHERE id=%s", (overdue_id,))
        check("逾期记录写入提醒时间", cur.fetchone()[0] is not None)
        conn.close()
        msgs = client.get("/messages/%s" % admin["id"], headers=hz).json()
        check("居民收到逾期提醒消息",
              any("资源归还提醒" in m["content"] for m in msgs))

    finally:
        cleanup()
        client.close()

    print("\n测试完成：通过 %d 项，失败 %d 项" % (passed, failed))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

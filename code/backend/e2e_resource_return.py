# -*- coding: utf-8 -*-
"""端到端测试：资源预约记录 + 归还（时间/照片/备注）

运行前：
    1. 后端已启动
    2. 已执行 database/migrate_v12.py

用法（在 code/backend 目录）：
    python e2e_resource_return.py
测试会自动创建一个未来预约，归还后清理预约、流水与照片，并恢复演示账号余额。
"""
import base64
import sys
from datetime import date, datetime, timedelta

import httpx
import pymysql

BASE = "http://127.0.0.1:8000/api"
DB = dict(host="127.0.0.1", port=3306, user="root", password="1234",
          charset="utf8mb4", database="time_bank")

# 1x1 透明 PNG
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk"
    "YAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)

passed = 0
failed = 0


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


def cleanup(booking_id=None, user_id=None, cost=0, photo=None, balance=None):
    if booking_id is None:
        return
    conn = pymysql.connect(**DB)
    cur = conn.cursor()
    if photo and photo.startswith("/media/returns/"):
        from pathlib import Path
        p = Path(__file__).resolve().parent / "media" / "returns" / photo.rsplit("/", 1)[-1]
        try:
            p.unlink()
        except FileNotFoundError:
            pass
    cur.execute("DELETE FROM time_transactions WHERE ref_type='resource' AND ref_id=%s", (booking_id,))
    cur.execute("DELETE FROM resource_bookings WHERE id=%s", (booking_id,))
    if user_id is not None and balance is not None:
        cur.execute("UPDATE time_accounts SET balance=%s WHERE user_id=%s", (balance, user_id))
    conn.commit()
    conn.close()


def main():
    client = httpx.Client(base_url=BASE, timeout=30)
    h, user = login(client, "zhang")
    balance_before = client.get("/account", headers=h).json()["balance"]
    booking_id = None
    cost = 0
    photo = None

    try:
        print("\n== 资源预约 + 归还 ==")
        resources = client.get("/resources", headers=h).json()
        check("资源列表非空", len(resources) > 0)

        target = None
        slot = None
        for offset in range(1, 30):
            day = (date.today() + timedelta(days=offset + 20)).isoformat()
            for r in resources:
                if r["price_per_slot"] > balance_before:
                    continue
                data = client.get("/resources/%s/slots" % r["id"], headers=h, params={"date": day}).json()
                free = [s for s in data["slots"] if s["status"] == "free"]
                if free:
                    target, slot, booking_day = r, free[0], day
                    break
            if target:
                break
        check("找到可预约的免费时段", target is not None)
        if not target:
            return

        r = client.post("/resources/%s/book" % target["id"], headers=h,
                        json={"date": booking_day, "start_time": slot["start"] + ":00"})
        check("创建预约成功", r.status_code == 200, r.text[:200])
        booking = r.json() if r.status_code == 200 else {}
        booking_id = booking.get("id")
        cost = int(booking.get("cost") or 0)
        check("预约状态为待归还", booking.get("status") == "booked")
        check("预约返回资源分类/位置", bool(booking.get("resource_category")))

        r = client.get("/bookings/mine", headers=h)
        mine = [b for b in r.json() if b["id"] == booking_id]
        check("我的预约记录包含该预约", len(mine) == 1)

        # 未上传照片时应被拒绝
        r = client.post("/bookings/%s/return" % booking_id, headers=h,
                        data={"returned_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S")})
        check("归还必须上传照片", r.status_code == 422, r.text[:160])

        r = client.post("/bookings/%s/return" % booking_id, headers=h,
                        data={"returned_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
                              "note": "测试归还：物件完好"},
                        files={"file": ("return.png", PNG, "image/png")})
        check("归还成功", r.status_code == 200, r.text[:200])
        ret = r.json() if r.status_code == 200 else {}
        photo = ret.get("return_photo")
        check("状态变为已归还", ret.get("status") == "returned")
        check("记录归还时间", bool(ret.get("returned_at")))
        check("保存归还照片", bool(photo and photo.startswith("/media/returns/")))
        check("保存归还备注", ret.get("return_note") == "测试归还：物件完好")

        r = httpx.get("http://127.0.0.1:8000" + photo, timeout=30)
        check("归还照片可通过静态服务访问", r.status_code == 200 and len(r.content) > 0)

        r = client.post("/bookings/%s/return" % booking_id, headers=h,
                        data={"returned_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S")},
                        files={"file": ("return.png", PNG, "image/png")})
        check("重复归还被拒绝", r.status_code == 409, r.text[:160])

        r = client.get("/bookings/mine", headers=h)
        mine = [b for b in r.json() if b["id"] == booking_id][0]
        check("预约记录显示归还照片", bool(mine.get("return_photo")))

        # 清理时恢复余额（归还本身不退时间分）
        bal_after = client.get("/account", headers=h).json()["balance"]
        check("预约扣分后余额正确", balance_before - bal_after == cost,
              "%s -> %s" % (balance_before, bal_after))

    finally:
        cleanup(booking_id, user.get("id"), cost, photo, balance_before)
        client.close()

    print("\n测试完成：通过 %d 项，失败 %d 项" % (passed, failed))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""端到端测试：互助时光年报 + 亲情时间分月供

运行前请确认：
    1. 后端已启动（http://127.0.0.1:8000）
    2. 已执行 database/migrate_v11.py

用法（在 code/backend 目录）：
    python e2e_new_features.py
脚本开跑前会清理上一次测试残留，结束后也会清理，不影响演示数据。
"""
import sys
from datetime import datetime

import httpx
import pymysql

BASE = "http://127.0.0.1:8000/api"
DB = dict(host="127.0.0.1", port=3306, user="root", password="1234",
          charset="utf8mb4", database="time_bank")

PAYER = "li"          # 李阿姨
RECEIVER = "gatito"   # 吴娇
AMOUNT = 30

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


def cleanup():
    conn = pymysql.connect(**DB)
    cur = conn.cursor()
    cur.execute("""
        SELECT fs.id, fs.payer_id, fs.receiver_id
        FROM family_supports fs
        JOIN users p ON p.id = fs.payer_id
        JOIN users r ON r.id = fs.receiver_id
        WHERE p.username=%s AND r.username=%s
    """, (PAYER, RECEIVER))
    rows = cur.fetchall()
    for sid, a, b in rows:
        cur.execute("DELETE FROM time_transactions WHERE ref_type='family_support' AND ref_id=%s", (sid,))
        cur.execute("DELETE FROM messages WHERE content LIKE %s AND "
                    "((from_id=%s AND to_id=%s) OR (from_id=%s AND to_id=%s))",
                    ("%亲情月供%", a, b, b, a))
        cur.execute("DELETE FROM family_supports WHERE id=%s", (sid,))
    conn.commit()
    conn.close()


def main():
    cleanup()
    client = httpx.Client(base_url=BASE, timeout=30)

    hz, zhang = login(client, "zhang")
    hl, li = login(client, PAYER)
    hg, gatito = login(client, RECEIVER)
    ha, admin = login(client, "admin")
    year = datetime.now().year

    # 记录测试前余额，结束后恢复
    bal_before = {
        li["id"]: client.get("/account", headers=hl).json()["balance"],
        gatito["id"]: client.get("/account", headers=hg).json()["balance"],
    }

    try:
        print("\n== 一、互助时光年报 ==")
        r = client.get("/reports/yearly", params={"year": year}, headers=hz)
        check("年报接口返回 200", r.status_code == 200, r.text[:200])
        report = r.json() if r.status_code == 200 else {}
        s = report.get("summary", {})
        check("包含年度概览字段", all(k in s for k in ("earned", "spent", "balance", "volunteer_hours")))
        check("年报文案非空", bool(report.get("narrative")))
        check("可选年份包含当前年", year in report.get("available_years", []))
        check("月度流向为 12 个月", len(report.get("monthly_flow", [])) == 12)
        check("年度关键词非空", bool(report.get("badges")))

        print("\n== 二、亲情时间分月供 ==")
        r = client.post("/family-support", headers=hl,
                        json={"receiver_id": gatito["id"], "relation": "朋友",
                              "monthly_amount": AMOUNT})
        check("赠送方发起月供", r.status_code == 200, r.text[:200])
        support = r.json() if r.status_code == 200 else {}
        sid = support.get("id")
        check("初始状态为待确认", support.get("status") == "pending")

        r = client.post("/family-support", headers=hl,
                        json={"receiver_id": gatito["id"], "relation": "朋友",
                              "monthly_amount": AMOUNT})
        check("重复发起被拒绝", r.status_code == 409, r.text[:200])

        r = client.get("/family-support/mine", headers=hg)
        pending = [x for x in r.json()["as_receiver"] if x["id"] == sid]
        check("受赠方看到待确认月供", len(pending) == 1 and pending[0]["status"] == "pending")

        r = client.post("/family-support/%s/respond" % sid, headers=hg, json={"accept": True})
        check("受赠方接受月供", r.status_code == 200 and r.json().get("status") == "active",
              r.text[:200])

        r = client.post("/family-support/%s/transfer" % sid, headers=hl)
        check("赠送方立即赠送本月", r.status_code == 200, r.text[:200])
        transferred = r.json() if r.status_code == 200 else {}
        check("本月已转出标记", transferred.get("current_month_transferred") is True)

        bal_after = {
            li["id"]: client.get("/account", headers=hl).json()["balance"],
            gatito["id"]: client.get("/account", headers=hg).json()["balance"],
        }
        check("赠送方扣除正确", bal_before[li["id"]] - bal_after[li["id"]] == AMOUNT,
              "%s -> %s" % (bal_before[li["id"]], bal_after[li["id"]]))
        check("受赠方到账正确", bal_after[gatito["id"]] - bal_before[gatito["id"]] == AMOUNT,
              "%s -> %s" % (bal_before[gatito["id"]], bal_after[gatito["id"]]))

        r = client.post("/family-support/%s/transfer" % sid, headers=hl)
        check("同月重复赠送被拒绝", r.status_code == 409, r.text[:200])

        r = client.get("/transactions", params={"type": "family_support"}, headers=hg)
        check("流水出现亲情月供类型",
              r.status_code == 200 and any(t["type"] == "family_support" for t in r.json()["items"]))

        # 受赠方余额较低时，管理员扫描应提醒赠送方（每对关系每月最多一次）
        low_now = bal_after[gatito["id"]] < 120
        r = client.post("/family-support/check-low-balance", headers=ha)
        check("余额提醒扫描接口正常", r.status_code == 200, r.text[:200])
        check("低余额提醒数量符合预期",
              (r.json().get("reminded", 0) >= 1) if low_now else True)

        r = client.get("/messages/%s" % li["id"], headers=hg)
        check("受赠方会话中有月供系统消息",
              r.status_code == 200 and any("亲情月供" in m["content"] for m in r.json()))

        r = client.get("/reports/yearly", params={"year": year}, headers=hg)
        check("月供计入受赠方年报收入",
              r.status_code == 200 and r.json()["summary"]["earned"] >= AMOUNT,
              r.text[:200])

    finally:
        cleanup()
        # 恢复测试前余额（清理只删流水，不恢复余额）
        conn = pymysql.connect(**DB)
        cur = conn.cursor()
        for uid, balance in bal_before.items():
            cur.execute("UPDATE time_accounts SET balance=%s WHERE user_id=%s", (balance, uid))
        conn.commit()
        conn.close()
        client.close()

    print("\n测试完成：通过 %d 项，失败 %d 项" % (passed, failed))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

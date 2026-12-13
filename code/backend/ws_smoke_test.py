# -*- coding: utf-8 -*-
"""WebSocket 实时推送冒烟测试：紧急呼救触发/响应时，在线的管理员与志愿者即时收到推送

运行前请启动后端，然后执行：python ws_smoke_test.py
"""
import asyncio
import json
import urllib.request

import pymysql

BASE = "http://127.0.0.1:8000/api"
WS = "ws://127.0.0.1:8000/api/ws?token="
DB = dict(host="127.0.0.1", port=3306, user="root", password="1234",
          charset="utf8mb4", database="time_bank")


def req(method, path, body=None, token=None):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(BASE + path, data=data, method=method)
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


def cleanup_db():
    conn = pymysql.connect(**DB)
    cur = conn.cursor()
    cur.execute("SELECT id FROM users WHERE username='tb_ws'")
    row = cur.fetchone()
    if row:
        uid = row[0]
        # 注册后会自动与管理员互为好友并产生欢迎消息，清理时一并删除
        cur.execute("DELETE FROM messages WHERE from_id=%s OR to_id=%s", (uid, uid))
        cur.execute("DELETE FROM friendships WHERE user_id=%s OR friend_id=%s", (uid, uid))
        cur.execute("DELETE FROM ai_conversations WHERE user_id=%s", (uid,))
        cur.execute("DELETE FROM emergency_calls WHERE elder_id=%s OR responder_id=%s", (uid, uid))
        cur.execute("DELETE FROM time_transactions WHERE user_id=%s", (uid,))
        cur.execute("DELETE FROM time_accounts WHERE user_id=%s", (uid,))
        cur.execute("DELETE FROM users WHERE id=%s", (uid,))
    conn.commit()
    cur.close()
    conn.close()


async def main():
    import websockets

    cleanup_db()
    req("POST", "/auth/register", {"username": "tb_ws", "password": "123456",
                                   "real_name": "测试呼救员", "role": "elder"})
    t_tmp, u_tmp = login("tb_ws")
    t_admin, _ = login("admin")
    t_li, u_li = login("li")
    req("POST", "/emergency/info", {"address": "测试地址 1 号", "medical_note": "无"}, t_tmp)

    print("连接 3 个 WebSocket（老人 / 管理员 / 志愿者 li）…")
    async with websockets.connect(WS + t_tmp) as w_elder, \
               websockets.connect(WS + t_admin) as w_admin, \
               websockets.connect(WS + t_li) as w_li:
        _, call = req("POST", "/emergency/call", {"reason": "WS 测试呼救"}, t_tmp)
        cid = call["call"]["id"]
        m_admin = json.loads(await asyncio.wait_for(w_admin.recv(), timeout=5))
        m_li = json.loads(await asyncio.wait_for(w_li.recv(), timeout=5))
        ok1 = (m_admin["type"] == "emergency_new" and m_li["type"] == "emergency_new"
               and m_admin["call"]["id"] == cid and m_li["call"]["elder_name"] == "测试呼救员")
        print(("  PASS " if ok1 else "  FAIL ") + "呼救触发 → 管理员与志愿者实时收到推送")

        req("POST", f"/emergency/{cid}/respond", {}, t_li)
        m_admin2 = json.loads(await asyncio.wait_for(w_admin.recv(), timeout=5))
        m_li2 = json.loads(await asyncio.wait_for(w_li.recv(), timeout=5))
        m_elder = json.loads(await asyncio.wait_for(w_elder.recv(), timeout=5))
        ok2 = (m_admin2["call"]["status"] == "responding" and m_li2["call"]["responder_name"] == "李阿姨"
               and m_elder["call"]["status"] == "responding")
        print(("  PASS " if ok2 else "  FAIL ") + "志愿者响应 → 管理员/其他志愿者/老人三方即时收到状态更新")

        req("POST", f"/emergency/{cid}/cancel", {}, t_tmp)
        m_admin3 = json.loads(await asyncio.wait_for(w_admin.recv(), timeout=5))
        print(("  PASS " if m_admin3["call"]["status"] == "cancelled" else "  FAIL ") + "取消呼救 → 管理员即时收到更新")

    cleanup_db()
    print("测试数据已清理")
    if not (ok1 and ok2):
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())

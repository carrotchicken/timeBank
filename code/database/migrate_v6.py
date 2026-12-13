# -*- coding: utf-8 -*-
"""数据初始化：将社区管理员设为所有现有用户的预置好友

- 新用户注册时后端已自动建立与 admin 的好友关系并发送欢迎消息；
- 本脚本用于把已有账号（演示账号等）补齐同样的关系，方便直接演示；
- 可重复执行（幂等）：已存在的好友关系与欢迎消息不会重复写入。

用法（在 code/database 目录）：
    python migrate_v6.py
"""
import pymysql

DB = dict(host="127.0.0.1", port=3306, user="root", password="1234",
          charset="utf8mb4", database="time_bank")

WELCOME = "您好，我是社区管理员，使用平台遇到任何问题都可以在这里咨询我。"


def main():
    conn = pymysql.connect(**DB)
    cur = conn.cursor()

    cur.execute("SELECT id FROM users WHERE role='admin' AND is_system=0 AND status=1 "
                "ORDER BY id LIMIT 1")
    row = cur.fetchone()
    if row is None:
        print("未找到管理员账号，跳过")
        conn.close()
        return
    admin_id = row[0]

    cur.execute("SELECT id, username, real_name FROM users "
                "WHERE id != %s AND role != 'admin' AND is_system = 0", (admin_id,))
    users = cur.fetchall()

    friend_added = msg_added = 0
    for uid, username, real_name in users:
        # 双向好友关系
        for a, b in ((uid, admin_id), (admin_id, uid)):
            cur.execute("SELECT COUNT(*) FROM friendships WHERE user_id=%s AND friend_id=%s", (a, b))
            if cur.fetchone()[0] == 0:
                cur.execute("INSERT INTO friendships (user_id, friend_id) VALUES (%s, %s)", (a, b))
                friend_added += 1
        # 欢迎消息（一次）
        cur.execute("SELECT COUNT(*) FROM messages WHERE from_id=%s AND to_id=%s "
                    "AND is_system=1 AND content LIKE %s",
                    (admin_id, uid, WELCOME[:12] + "%"))
        if cur.fetchone()[0] == 0:
            cur.execute("INSERT INTO messages (from_id, to_id, content, is_system, is_read) "
                        "VALUES (%s, %s, %s, 1, 0)", (admin_id, uid, WELCOME))
            cur.execute("INSERT INTO messages (from_id, to_id, content, is_system, is_read) "
                        "VALUES (%s, %s, %s, 1, 0)", (uid, admin_id, WELCOME))
            msg_added += 1
        print("已处理：%s（%s）" % (real_name, username))

    conn.commit()
    cur.close()
    conn.close()
    print("完成 ✅ 新增好友关系 %d 条，新增欢迎会话 %d 个" % (friend_added, msg_added))


if __name__ == "__main__":
    main()

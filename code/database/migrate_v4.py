# -*- coding: utf-8 -*-
"""增量迁移脚本：时间积分整数化（1 小时 = 60 分）+ AI 助手数据表

新增/变更内容：
  1. 所有时间分金额字段由 DECIMAL 改为 INT，并把存量数值乘以 60（保持原有价值不变）：
     time_accounts.balance / time_transactions.amount,balance_after /
     service_requests.settled_amount / resources.price_per_slot /
     resource_bookings.cost / exchange_items.price / exchange_records.cost /
     time_loans.amount / emergency_calls.reward_amount / activities.volunteer_reward
  2. 新增 ai_conversations（AI 会话）、ai_messages（AI 消息）两张表

用法（在 code/database 目录）：
    python migrate_v4.py
脚本可重复执行（幂等），已转换过的字段会自动跳过。
"""
import pymysql

DB = dict(host="127.0.0.1", port=3306, user="root", password="1234",
          charset="utf8mb4", database="time_bank")

# (表, 字段, 转换后的列定义)
MONEY_COLUMNS = [
    ("time_accounts", "balance", "INT NOT NULL DEFAULT 0 COMMENT '时间分余额（整数，1小时=60分）'"),
    ("time_transactions", "amount", "INT NOT NULL COMMENT '时间分变动：正=收入 负=支出'"),
    ("time_transactions", "balance_after", "INT NOT NULL COMMENT '交易后余额快照（整数）'"),
    ("service_requests", "settled_amount", "INT DEFAULT NULL COMMENT '结算时间分（整数）'"),
    ("resources", "price_per_slot", "INT NOT NULL DEFAULT 60 COMMENT '每时段价格（时间分）'"),
    ("resource_bookings", "cost", "INT NOT NULL COMMENT '消耗时间分'"),
    ("exchange_items", "price", "INT NOT NULL COMMENT '所需时间分'"),
    ("exchange_records", "cost", "INT NOT NULL COMMENT '消耗时间分'"),
    ("time_loans", "amount", "INT NOT NULL COMMENT '借取金额（时间分，整数）'"),
    ("emergency_calls", "reward_amount", "INT DEFAULT NULL COMMENT '救助补助（时间分）'"),
    ("activities", "volunteer_reward", "INT NOT NULL DEFAULT 60 COMMENT '志愿补助（时间分/人）'"),
]

NEW_TABLES = {
    "ai_conversations": """
        CREATE TABLE ai_conversations (
            id         BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
            user_id    BIGINT UNSIGNED NOT NULL COMMENT '所属用户',
            title      VARCHAR(100) NOT NULL DEFAULT '新对话' COMMENT '会话标题',
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            KEY idx_ai_conv_user (user_id, updated_at),
            CONSTRAINT fk_ai_conv_user FOREIGN KEY (user_id) REFERENCES users(id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='AI 助手会话表'
    """,
    "ai_messages": """
        CREATE TABLE ai_messages (
            id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
            conversation_id BIGINT UNSIGNED NOT NULL COMMENT '所属会话',
            role            ENUM('user','assistant') NOT NULL COMMENT '角色',
            content         TEXT NOT NULL COMMENT '消息内容',
            created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            KEY idx_ai_msg_conv (conversation_id, id),
            CONSTRAINT fk_ai_msg_conv FOREIGN KEY (conversation_id) REFERENCES ai_conversations(id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='AI 助手消息表'
    """,
}


def column_type(cur, table, col):
    cur.execute("SELECT COLUMN_TYPE FROM information_schema.columns "
                "WHERE table_schema=%s AND table_name=%s AND column_name=%s",
                (DB["database"], table, col))
    row = cur.fetchone()
    return row[0] if row else None


def table_exists(cur, table):
    cur.execute("SELECT COUNT(*) FROM information_schema.tables "
                "WHERE table_schema=%s AND table_name=%s", (DB["database"], table))
    return cur.fetchone()[0] > 0


def main():
    conn = pymysql.connect(**DB)
    cur = conn.cursor()

    # 1) 金额字段：DECIMAL -> INT（存量 ×60）
    for table, col, ddl in MONEY_COLUMNS:
        ctype = column_type(cur, table, col)
        if ctype is None:
            print("跳过 %s.%s（字段不存在）" % (table, col))
            continue
        if "int" in ctype.lower():
            print("跳过 %s.%s（已是整数）" % (table, col))
            continue
        cur.execute("SELECT COUNT(*) FROM %s WHERE %s IS NOT NULL" % (table, col))
        n = cur.fetchone()[0]
        cur.execute("UPDATE %s SET %s = ROUND(%s * 60) WHERE %s IS NOT NULL" % (table, col, col, col))
        cur.execute("ALTER TABLE %s MODIFY COLUMN %s %s" % (table, col, ddl))
        print("已转换 %s.%s：%d 行 ×60 -> INT" % (table, col, n))

    # 2) AI 助手两张表
    for name, ddl in NEW_TABLES.items():
        if table_exists(cur, name):
            print("跳过 %s（已存在）" % name)
        else:
            cur.execute(ddl)
            print("已创建表 %s" % name)

    conn.commit()
    cur.close()
    conn.close()
    print("迁移完成 ✅（时间分规则：1 小时 = 60 分）")


if __name__ == "__main__":
    main()

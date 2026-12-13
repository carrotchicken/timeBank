# -*- coding: utf-8 -*-
"""增量迁移：资源归还审核 / 逾期提醒 / 候补队列 / 常用收藏

新增内容：
  1. resource_bookings：return_condition、return_review_note、
     return_reviewed_by、return_reviewed_at、overdue_reminded_at
  2. resource_waitlist：资源候补队列
  3. resource_favorites：常用资源收藏

用法（在 code/database 目录）：
    python migrate_v13.py
脚本可重复执行（幂等）。
"""
import pymysql

DB = dict(host="127.0.0.1", port=3306, user="root", password="1234",
          charset="utf8mb4", database="time_bank")

COLUMNS = {
    "return_condition": "VARCHAR(20) DEFAULT NULL COMMENT '管理员审核：good完好 / damaged有损坏'",
    "return_review_note": "VARCHAR(255) DEFAULT NULL COMMENT '管理员审核备注'",
    "return_reviewed_by": "BIGINT UNSIGNED DEFAULT NULL COMMENT '审核管理员'",
    "return_reviewed_at": "DATETIME DEFAULT NULL COMMENT '审核时间'",
    "overdue_reminded_at": "DATETIME DEFAULT NULL COMMENT '逾期系统提醒时间（防重复）'",
}


def column_exists(cur, table, col):
    cur.execute("SELECT COUNT(*) FROM information_schema.columns "
                "WHERE table_schema=%s AND table_name=%s AND column_name=%s",
                (DB["database"], table, col))
    return cur.fetchone()[0] > 0


def table_exists(cur, table):
    cur.execute("SELECT COUNT(*) FROM information_schema.tables "
                "WHERE table_schema=%s AND table_name=%s", (DB["database"], table))
    return cur.fetchone()[0] > 0


def constraint_exists(cur, table, name):
    cur.execute("SELECT COUNT(*) FROM information_schema.table_constraints "
                "WHERE table_schema=%s AND table_name=%s AND constraint_name=%s",
                (DB["database"], table, name))
    return cur.fetchone()[0] > 0


def main():
    conn = pymysql.connect(**DB)
    cur = conn.cursor()

    for col, ddl in COLUMNS.items():
        if not column_exists(cur, "resource_bookings", col):
            cur.execute("ALTER TABLE resource_bookings ADD COLUMN %s %s" % (col, ddl))
            print("已添加 resource_bookings.%s" % col)
        else:
            print("跳过 resource_bookings.%s（已存在）" % col)

    if not constraint_exists(cur, "resource_bookings", "fk_bk_reviewer"):
        cur.execute("ALTER TABLE resource_bookings ADD CONSTRAINT fk_bk_reviewer "
                    "FOREIGN KEY (return_reviewed_by) REFERENCES users(id)")
        print("已添加外键 fk_bk_reviewer")
    else:
        print("跳过外键 fk_bk_reviewer（已存在）")

    if not table_exists(cur, "resource_waitlist"):
        cur.execute("""
            CREATE TABLE resource_waitlist (
                id           BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
                resource_id  BIGINT UNSIGNED NOT NULL,
                user_id      BIGINT UNSIGNED NOT NULL,
                booking_date DATE NOT NULL,
                start_time   TIME NOT NULL,
                status       ENUM('waiting','notified','converted','cancelled','expired')
                             NOT NULL DEFAULT 'waiting'
                             COMMENT '等待中/已通知/已转预约/已取消/已失效',
                created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                notified_at  DATETIME DEFAULT NULL,
                UNIQUE KEY uk_waitlist_slot_user (resource_id, booking_date, start_time, user_id),
                KEY idx_waitlist_user (user_id, status),
                CONSTRAINT fk_waitlist_resource FOREIGN KEY (resource_id) REFERENCES resources(id),
                CONSTRAINT fk_waitlist_user FOREIGN KEY (user_id) REFERENCES users(id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='资源候补队列表'
        """)
        print("已创建 resource_waitlist")
    else:
        print("跳过 resource_waitlist（已存在）")

    if not table_exists(cur, "resource_favorites"):
        cur.execute("""
            CREATE TABLE resource_favorites (
                id          BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
                user_id     BIGINT UNSIGNED NOT NULL,
                resource_id BIGINT UNSIGNED NOT NULL,
                created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uk_fav_user_res (user_id, resource_id),
                KEY idx_fav_resource (resource_id),
                CONSTRAINT fk_fav_user FOREIGN KEY (user_id) REFERENCES users(id),
                CONSTRAINT fk_fav_resource FOREIGN KEY (resource_id) REFERENCES resources(id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='常用资源收藏表'
        """)
        print("已创建 resource_favorites")
    else:
        print("跳过 resource_favorites（已存在）")

    cur.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema=%s",
                (DB["database"],))
    print("当前数据库表数量：%d" % cur.fetchone()[0])
    conn.commit()
    cur.close()
    conn.close()
    print("迁移完成")


if __name__ == "__main__":
    main()

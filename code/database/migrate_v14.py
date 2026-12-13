# -*- coding: utf-8 -*-
"""增量迁移：允许取消后重新预约同一时段

原唯一索引 uk_resource_slot(resource_id, booking_date, start_time) 会把
“已取消”的历史记录也算作占用，导致取消后该时段永远无法重新预约，候补通知也无法兑现。
本迁移改为生成列 slot_lock：
    仅 status 为 booked/finished 时生成资源+日期+时段字符串；
    cancelled/returned 为 NULL，MySQL 唯一索引允许多个 NULL。
这样既保留历史预约记录，又允许取消/归还后重新预约。

用法（在 code/database 目录）：
    python migrate_v14.py
脚本可重复执行（幂等）。
"""
import pymysql

DB = dict(host="127.0.0.1", port=3306, user="root", password="1234",
          charset="utf8mb4", database="time_bank")


def column_exists(cur, table, col):
    cur.execute("SELECT COUNT(*) FROM information_schema.columns "
                "WHERE table_schema=%s AND table_name=%s AND column_name=%s",
                (DB["database"], table, col))
    return cur.fetchone()[0] > 0


def index_exists(cur, table, name):
    cur.execute("SELECT COUNT(*) FROM information_schema.statistics "
                "WHERE table_schema=%s AND table_name=%s AND index_name=%s",
                (DB["database"], table, name))
    return cur.fetchone()[0] > 0


def main():
    conn = pymysql.connect(**DB)
    cur = conn.cursor()

    # 外键 fk_bk_resource 需要以 resource_id 开头的索引；
    # 旧唯一索引删除前先补一个普通索引，避免 #1553 错误。
    if not index_exists(cur, "resource_bookings", "idx_resource"):
        cur.execute("ALTER TABLE resource_bookings ADD KEY idx_resource (resource_id)")
        print("已添加普通索引 idx_resource")

    if index_exists(cur, "resource_bookings", "uk_resource_slot"):
        cur.execute("ALTER TABLE resource_bookings DROP INDEX uk_resource_slot")
        print("已删除旧唯一索引 uk_resource_slot")
    else:
        print("跳过旧唯一索引 uk_resource_slot（不存在）")

    if not column_exists(cur, "resource_bookings", "slot_lock"):
        cur.execute("""
            ALTER TABLE resource_bookings ADD COLUMN slot_lock VARCHAR(80)
            GENERATED ALWAYS AS (
                CASE WHEN status IN ('booked','finished')
                     THEN CONCAT(resource_id, ':', booking_date, ':', start_time)
                     ELSE NULL END
            ) STORED COMMENT '有效时段唯一键（NULL 不参与唯一约束）'
        """)
        print("已添加生成列 slot_lock")
    else:
        print("跳过 slot_lock（已存在）")

    if not index_exists(cur, "resource_bookings", "uk_resource_slot_lock"):
        cur.execute("ALTER TABLE resource_bookings ADD UNIQUE KEY uk_resource_slot_lock (slot_lock)")
        print("已添加唯一索引 uk_resource_slot_lock")
    else:
        print("跳过唯一索引 uk_resource_slot_lock（已存在）")

    conn.commit()
    cur.close()
    conn.close()
    print("迁移完成")


if __name__ == "__main__":
    main()

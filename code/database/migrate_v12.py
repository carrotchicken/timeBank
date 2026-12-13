# -*- coding: utf-8 -*-
"""增量迁移：资源归还功能

新增内容：
  1. resource_bookings.status 增加 returned（已归还）
  2. resource_bookings 增加 returned_at / return_photo / return_note

用法（在 code/database 目录）：
    python migrate_v12.py
脚本可重复执行（幂等）。
"""
import pymysql

DB = dict(host="127.0.0.1", port=3306, user="root", password="1234",
          charset="utf8mb4", database="time_bank")

STATUS_ENUM = "ENUM('booked','returned','finished','cancelled')"


def column_exists(cur, table, col):
    cur.execute("SELECT COUNT(*) FROM information_schema.columns "
                "WHERE table_schema=%s AND table_name=%s AND column_name=%s",
                (DB["database"], table, col))
    return cur.fetchone()[0] > 0


def main():
    conn = pymysql.connect(**DB)
    cur = conn.cursor()

    cur.execute("ALTER TABLE resource_bookings MODIFY COLUMN status %s NOT NULL DEFAULT 'booked' "
                "COMMENT '待归还/已归还/已完成(旧数据)/已取消'" % STATUS_ENUM)
    print("已扩展 resource_bookings.status（含 returned）")

    if not column_exists(cur, "resource_bookings", "returned_at"):
        cur.execute("ALTER TABLE resource_bookings ADD COLUMN returned_at DATETIME DEFAULT NULL "
                    "COMMENT '实际归还时间' AFTER status")
        print("已添加 resource_bookings.returned_at")
    else:
        print("跳过 resource_bookings.returned_at（已存在）")

    if not column_exists(cur, "resource_bookings", "return_photo"):
        cur.execute("ALTER TABLE resource_bookings ADD COLUMN return_photo VARCHAR(255) DEFAULT NULL "
                    "COMMENT '归还照片（/media/returns/xxx）' AFTER returned_at")
        print("已添加 resource_bookings.return_photo")
    else:
        print("跳过 resource_bookings.return_photo（已存在）")

    if not column_exists(cur, "resource_bookings", "return_note"):
        cur.execute("ALTER TABLE resource_bookings ADD COLUMN return_note VARCHAR(255) DEFAULT NULL "
                    "COMMENT '归还备注（损坏说明等）' AFTER return_photo")
        print("已添加 resource_bookings.return_note")
    else:
        print("跳过 resource_bookings.return_note（已存在）")

    conn.commit()
    cur.close()
    conn.close()
    print("迁移完成")


if __name__ == "__main__":
    main()

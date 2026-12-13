# -*- coding: utf-8 -*-
"""增量迁移：商城体验增强

新增内容：
  1. pickup_points.creator_id —— 记录“居民地图选点添加”的自提点创建人（可为空）
  2. exchange_items.attributes —— 商品规格参数（多行“名称：值”，用于商品详情页）
  3. 按分类为演示商品补齐默认规格参数

用法（在 code/database 目录）：
    python migrate_v9.py
脚本可重复执行（幂等）。
"""
import pymysql

DB = dict(host="127.0.0.1", port=3306, user="root", password="1234",
          charset="utf8mb4", database="time_bank")

CATEGORY_ATTRS = {
    "新鲜果蔬": "产地：本地社区助农基地\n保质期：2-3天\n储存方式：冷藏保存",
    "肉禽蛋奶": "产地：本地\n保质期：见包装\n储存方式：冷藏保存",
    "粮油调味": "产地：本地\n保质期：12个月\n储存方式：阴凉干燥处",
    "日用百货": "品牌：社区合作商超\n材质：见包装\n储存方式：常温保存",
    "休闲零食": "保质期：6个月\n储存方式：阴凉干燥处",
    "社区助农": "产地：社区助农基地\n采收方式：农户直供\n储存方式：阴凉干燥处",
}


def column_exists(cur, table, col):
    cur.execute("SELECT COUNT(*) FROM information_schema.columns "
                "WHERE table_schema=%s AND table_name=%s AND column_name=%s",
                (DB["database"], table, col))
    return cur.fetchone()[0] > 0


def main():
    conn = pymysql.connect(**DB)
    cur = conn.cursor()

    if not column_exists(cur, "pickup_points", "creator_id"):
        cur.execute("ALTER TABLE pickup_points ADD COLUMN creator_id BIGINT UNSIGNED DEFAULT NULL "
                    "COMMENT '创建人（居民地图选点添加，管理员添加为空）' AFTER status")
        cur.execute("ALTER TABLE pickup_points ADD KEY idx_pickup_creator (creator_id)")
        print("已添加 pickup_points.creator_id")
    else:
        print("跳过 pickup_points.creator_id（已存在）")

    if not column_exists(cur, "exchange_items", "attributes"):
        cur.execute("ALTER TABLE exchange_items ADD COLUMN attributes TEXT "
                    "COMMENT '规格参数（每行：名称：值）' AFTER description")
        print("已添加 exchange_items.attributes")
    else:
        print("跳过 exchange_items.attributes（已存在）")

    # 按分类补齐默认规格参数（只填空值）
    for name, attrs in CATEGORY_ATTRS.items():
        cur.execute("""
            UPDATE exchange_items i
            JOIN goods_categories c ON c.id = i.category_id
            SET i.attributes = %s
            WHERE c.name = %s AND (i.attributes IS NULL OR i.attributes = '')
        """, (attrs, name))
        if cur.rowcount:
            print("已为「%s」分类 %d 件商品补齐规格参数" % (name, cur.rowcount))

    conn.commit()
    cur.close()
    conn.close()
    print("迁移完成 ✅")


if __name__ == "__main__":
    main()

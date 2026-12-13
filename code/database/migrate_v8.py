# -*- coding: utf-8 -*-
"""增量迁移：时间分商城（多多买菜式社区商城 + 天地图自提点 + 志愿者配送）

新增/变更：
  1. users 新增 home_lng / home_lat（家庭住址坐标，用于地图与距离展示，可为空）
  2. time_transactions 枚举新增 mall_exchange（商品兑换）/ mall_delivery（配送费）
  3. 新表：goods_categories（商品分类）、pickup_points（自提点）、
          cart_items（购物车）、exchange_orders（商城订单）、exchange_order_items（订单明细）
  4. exchange_items 扩展：category_id / unit / emoji / sales / sort
  5. 新增系统账号 __mall__（商城账户：商品分沉淀 + 配送费托管）
  6. 旧 exchange_records 迁移为商城订单后删除旧表
  7. 演示数据：6 个分类、3 个自提点、16 件商品、演示用户坐标

用法（在 code/database 目录）：
    python migrate_v8.py
脚本可重复执行（幂等）。
"""
import random
import string
from datetime import datetime, timedelta

import pymysql

DB = dict(host="127.0.0.1", port=3306, user="root", password="1234",
          charset="utf8mb4", database="time_bank")

CATEGORIES = [
    ("新鲜果蔬", 1), ("肉禽蛋奶", 2), ("粮油调味", 3),
    ("日用百货", 4), ("休闲零食", 5), ("社区助农", 6),
]

PICKUP_POINTS = [
    ("社区服务中心·一楼大厅", "阳光社区中心广场东侧", 116.397500, 39.908700, "08:00-18:00", "010-88880001"),
    ("小区南门门卫室", "阳光社区南门", 116.398200, 39.907900, "07:00-21:00", "010-88880002"),
    ("社区活动中心·201室", "阳光社区活动中心2层", 116.396800, 39.909300, "09:00-17:00", "010-88880003"),
]

# (名称, 分类, 价格分, 库存, 单位, emoji, 描述)
ITEMS = [
    ("东北大米 5kg", "粮油调味", 3000, 20, "5kg/袋", "🍚", "社区合作商超提供"),
    ("洗衣液 3L", "日用百货", 1800, 15, "3L/瓶", "🧴", "社区合作商超提供"),
    ("保温杯", "日用百货", 2400, 10, "1 个", "🥤", "社区定制款"),
    ("本地小白菜", "新鲜果蔬", 120, 50, "500g/份", "🥬", "当日采摘，新鲜直达"),
    ("红富士苹果", "新鲜果蔬", 480, 40, "1kg/份", "🍎", "脆甜多汁"),
    ("土豆", "新鲜果蔬", 240, 60, "1kg/份", "🥔", "本地农家土豆"),
    ("时令蔬菜礼盒", "社区助农", 1200, 15, "约3kg/盒", "🧺", "社区助农直供"),
    ("鲜鸡蛋", "肉禽蛋奶", 600, 40, "10 枚/盒", "🥚", "农家散养鸡蛋"),
    ("纯牛奶", "肉禽蛋奶", 900, 30, "250ml×12", "🥛", "常温纯牛奶"),
    ("猪里脊", "肉禽蛋奶", 800, 20, "500g/份", "🥩", "当日冷鲜"),
    ("食用油", "粮油调味", 2800, 20, "5L/桶", "🛢️", "非转基因调和油"),
    ("挂面", "粮油调味", 600, 30, "1kg/袋", "🍜", "细挂面"),
    ("生抽", "粮油调味", 400, 25, "500ml/瓶", "🧂", "酿造酱油"),
    ("抽纸", "日用百货", 900, 40, "6 包/提", "🧻", "原木浆抽纸"),
    ("垃圾袋", "日用百货", 500, 30, "100 只/卷", "🗑️", "加厚耐用"),
    ("桃酥", "休闲零食", 800, 20, "500g/盒", "🍪", "传统老式桃酥"),
    ("无糖饼干", "休闲零食", 700, 20, "400g/盒", "🍘", "适合老人食用"),
    ("农家土蜂蜜", "社区助农", 1500, 10, "500g/瓶", "🍯", "社区助农直供"),
    ("农家小米", "社区助农", 1600, 15, "2.5kg/袋", "🌾", "本地新米"),
]

CATEGORY_EMOJI = {name: emoji for name, emoji in
                  [("新鲜果蔬", "🥬"), ("肉禽蛋奶", "🥩"), ("粮油调味", "🍚"),
                   ("日用百货", "🧻"), ("休闲零食", "🍪"), ("社区助农", "🌾")]}


def column_exists(cur, table, col):
    cur.execute("SELECT COUNT(*) FROM information_schema.columns "
                "WHERE table_schema=%s AND table_name=%s AND column_name=%s",
                (DB["database"], table, col))
    return cur.fetchone()[0] > 0


def table_exists(cur, table):
    cur.execute("SELECT COUNT(*) FROM information_schema.tables "
                "WHERE table_schema=%s AND table_name=%s", (DB["database"], table))
    return cur.fetchone()[0] > 0


def merchant(cur, table, col):
    """获取列定义（用于幂等建表）"""
    cur.execute("SHOW COLUMNS FROM %s LIKE %s", (table, col))
    return cur.fetchone()


def create_tables(cur):
    cur.execute("""
        CREATE TABLE IF NOT EXISTS goods_categories (
            id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(50) NOT NULL,
            sort INT NOT NULL DEFAULT 0,
            status TINYINT NOT NULL DEFAULT 1 COMMENT '1启用 0停用',
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE KEY uk_category_name (name)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='商城商品分类'
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS pickup_points (
            id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            address VARCHAR(255) NOT NULL,
            lng DECIMAL(10,6) DEFAULT NULL COMMENT '经度（天地图）',
            lat DECIMAL(10,6) DEFAULT NULL COMMENT '纬度（天地图）',
            open_hours VARCHAR(100) DEFAULT NULL COMMENT '开放时间',
            phone VARCHAR(20) DEFAULT NULL,
            status TINYINT NOT NULL DEFAULT 1 COMMENT '1启用 0停用',
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='商城自提点'
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS cart_items (
            id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
            user_id BIGINT UNSIGNED NOT NULL,
            item_id BIGINT UNSIGNED NOT NULL,
            quantity INT NOT NULL DEFAULT 1,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE KEY uk_cart_user_item (user_id, item_id),
            KEY idx_cart_user (user_id),
            CONSTRAINT fk_cart_user FOREIGN KEY (user_id) REFERENCES users(id),
            CONSTRAINT fk_cart_item FOREIGN KEY (item_id) REFERENCES exchange_items(id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='商城购物车'
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS exchange_orders (
            id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
            order_no VARCHAR(32) NOT NULL,
            user_id BIGINT UNSIGNED NOT NULL,
            fulfillment ENUM('pickup','delivery') NOT NULL COMMENT '自提/送货上门',
            pickup_point_id BIGINT UNSIGNED DEFAULT NULL,
            pickup_code VARCHAR(8) DEFAULT NULL COMMENT '自提提货码',
            pickup_date DATE DEFAULT NULL COMMENT '预计自提日期',
            delivery_address VARCHAR(255) DEFAULT NULL,
            goods_amount INT NOT NULL DEFAULT 0,
            delivery_fee INT NOT NULL DEFAULT 0,
            total_amount INT NOT NULL DEFAULT 0,
            status ENUM('pending_pickup','pending_delivery','delivering','completed','cancelled')
                   NOT NULL DEFAULT 'pending_pickup',
            courier_id BIGINT UNSIGNED DEFAULT NULL COMMENT '配送志愿者',
            courier_fee INT NOT NULL DEFAULT 0 COMMENT '配送所得（时间分）',
            remark VARCHAR(255) DEFAULT NULL,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            completed_at DATETIME DEFAULT NULL,
            cancelled_at DATETIME DEFAULT NULL,
            UNIQUE KEY uk_order_no (order_no),
            UNIQUE KEY uk_pickup_code (pickup_code),
            KEY idx_order_user (user_id, status),
            KEY idx_order_status (status),
            CONSTRAINT fk_order_user FOREIGN KEY (user_id) REFERENCES users(id),
            CONSTRAINT fk_order_pickup FOREIGN KEY (pickup_point_id) REFERENCES pickup_points(id),
            CONSTRAINT fk_order_courier FOREIGN KEY (courier_id) REFERENCES users(id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='商城订单'
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS exchange_order_items (
            id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
            order_id BIGINT UNSIGNED NOT NULL,
            item_id BIGINT UNSIGNED NOT NULL,
            item_name VARCHAR(100) NOT NULL,
            price INT NOT NULL,
            quantity INT NOT NULL DEFAULT 1,
            subtotal INT NOT NULL,
            KEY idx_oi_order (order_id),
            CONSTRAINT fk_oi_order FOREIGN KEY (order_id) REFERENCES exchange_orders(id),
            CONSTRAINT fk_oi_item FOREIGN KEY (item_id) REFERENCES exchange_items(id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='商城订单明细'
    """)


def add_columns(cur):
    if not column_exists(cur, "users", "home_lng"):
        cur.execute("ALTER TABLE users ADD COLUMN home_lng DECIMAL(10,6) DEFAULT NULL COMMENT '家庭住址经度'")
        print("已添加 users.home_lng")
    if not column_exists(cur, "users", "home_lat"):
        cur.execute("ALTER TABLE users ADD COLUMN home_lat DECIMAL(10,6) DEFAULT NULL COMMENT '家庭住址纬度'")
        print("已添加 users.home_lat")
    for col, ddl in [
        ("category_id", "BIGINT UNSIGNED DEFAULT NULL COMMENT '商品分类'"),
        ("unit", "VARCHAR(30) DEFAULT NULL COMMENT '规格单位'"),
        ("emoji", "VARCHAR(10) DEFAULT NULL COMMENT '商品图标（emoji）'"),
        ("sales", "INT NOT NULL DEFAULT 0 COMMENT '累计兑换数量'"),
        ("sort", "INT NOT NULL DEFAULT 0 COMMENT '排序（小的在前）'"),
    ]:
        if not column_exists(cur, "exchange_items", col):
            cur.execute("ALTER TABLE exchange_items ADD COLUMN %s %s" % (col, ddl))
            print("已添加 exchange_items.%s" % col)


def extend_enum(cur):
    cur.execute("SHOW COLUMNS FROM time_transactions LIKE 'type'")
    row = cur.fetchone()
    if row and "mall_exchange" not in row[1]:
        cur.execute("""
            ALTER TABLE time_transactions MODIFY COLUMN type
            ENUM('earn_service','spend_service','spend_resource','exchange','refund','admin_adjust',
                 'loan_out','loan_in','loan_repay','loan_recover','pool_donate','pool_grant',
                 'mall_exchange','mall_delivery')
            NOT NULL COMMENT '来源：服务所得/服务支出/资源消耗/兑换/退款/管理员调整/借出/借入/还款/收回借款/捐赠入池/池补助/商城兑换/商城配送'
        """)
        print("已扩展 time_transactions.type（+mall_exchange,+mall_delivery）")


def seed(cur):
    # 商城系统账号
    cur.execute("SELECT id FROM users WHERE username='__mall__'")
    if not cur.fetchone():
        cur.execute("INSERT INTO users (username, password, real_name, role, status, is_system) "
                    "VALUES ('__mall__', '$2b$12$C6UzMDM.H6dfI/f/IKcEeO7Z1vB7r1iWzQmZxGqyXkE8y9j1m3n5a', "
                    "'社区商城', 'admin', 1, 1)")
        uid = cur.lastrowid
        cur.execute("INSERT INTO time_accounts (user_id, balance) VALUES (%s, 0)", (uid,))
        print("已创建商城系统账号 __mall__")
    else:
        cur.execute("SELECT id FROM users WHERE username='__mall__'")
        uid = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM time_accounts WHERE user_id=%s", (uid,))
        if cur.fetchone()[0] == 0:
            cur.execute("INSERT INTO time_accounts (user_id, balance) VALUES (%s, 0)", (uid,))

    # 分类
    cat_ids = {}
    for name, sort in CATEGORIES:
        cur.execute("SELECT id FROM goods_categories WHERE name=%s", (name,))
        row = cur.fetchone()
        if row:
            cat_ids[name] = row[0]
        else:
            cur.execute("INSERT INTO goods_categories (name, sort) VALUES (%s, %s)", (name, sort))
            cat_ids[name] = cur.lastrowid
    print("分类就绪：", len(cat_ids))

    # 自提点
    for name, address, lng, lat, hours, phone in PICKUP_POINTS:
        cur.execute("SELECT id FROM pickup_points WHERE name=%s", (name,))
        if not cur.fetchone():
            cur.execute("INSERT INTO pickup_points (name, address, lng, lat, open_hours, phone) "
                        "VALUES (%s,%s,%s,%s,%s,%s)", (name, address, lng, lat, hours, phone))
    print("自提点就绪")

    # 商品（按名称幂等）
    for i, (name, cat, price, stock, unit, emoji, desc) in enumerate(ITEMS):
        cur.execute("SELECT id FROM exchange_items WHERE name=%s", (name,))
        row = cur.fetchone()
        if row:
            cur.execute("UPDATE exchange_items SET category_id=%s, unit=%s, emoji=%s, sort=%s WHERE id=%s",
                        (cat_ids[cat], unit, emoji, i, row[0]))
        else:
            cur.execute("INSERT INTO exchange_items (name, price, stock, description, status, category_id, unit, emoji, sort) "
                        "VALUES (%s,%s,%s,%s,1,%s,%s,%s,%s)",
                        (name, price, stock, desc, cat_ids[cat], unit, emoji, i))
    print("商品就绪：", len(ITEMS))

    # 演示家庭坐标（仅当为空）
    cur.execute("UPDATE users SET home_lng=116.397100, home_lat=39.908200 "
                "WHERE username='zhang' AND home_lng IS NULL")
    cur.execute("UPDATE users SET home_lng=116.396900, home_lat=39.908900 "
                "WHERE username='wang' AND home_lng IS NULL")


def migrate_old_records(cur):
    if not table_exists(cur, "exchange_records"):
        print("旧兑换记录表不存在，跳过迁移")
        return
    cur.execute("SELECT id, user_id, item_id, cost, status, created_at FROM exchange_records")
    rows = cur.fetchall()
    cur.execute("SELECT id FROM pickup_points WHERE status=1 ORDER BY id LIMIT 1")
    p = cur.fetchone()
    pickup_id = p[0] if p else None

    def gen_order_no():
        return "M" + datetime.now().strftime("%Y%m%d%H%M%S") + "".join(random.choices(string.digits, k=4))

    def gen_code():
        for _ in range(20):
            code = "".join(random.choices(string.digits, k=6))
            cur.execute("SELECT COUNT(*) FROM exchange_orders WHERE pickup_code=%s", (code,))
            if cur.fetchone()[0] == 0:
                return code
        return None

    status_map = {"pending": "pending_pickup", "done": "completed", "cancelled": "cancelled"}
    migrated = 0
    for rid, uid, item_id, cost, st, created in rows:
        cur.execute("SELECT name FROM exchange_items WHERE id=%s", (item_id,))
        it = cur.fetchone()
        name = it[0] if it else "历史兑换商品"
        status = status_map.get(st, "pending_pickup")
        code = gen_code()
        cur.execute("""
            INSERT INTO exchange_orders
              (order_no, user_id, fulfillment, pickup_point_id, pickup_code, pickup_date,
               goods_amount, delivery_fee, total_amount, status, created_at, completed_at)
            VALUES (%s,%s,'pickup',%s,%s,%s,%s,0,%s,%s,%s,%s)
        """, (gen_order_no(), uid, pickup_id, code,
              (created.date() + timedelta(days=1)) if created else None,
              int(cost), int(cost), status, created,
              created if status == "completed" else None))
        oid = cur.lastrowid
        cur.execute("INSERT INTO exchange_order_items (order_id, item_id, item_name, price, quantity, subtotal) "
                    "VALUES (%s,%s,%s,%s,1,%s)", (oid, item_id, name, int(cost), int(cost)))
        migrated += 1
    if migrated:
        cur.execute("DROP TABLE exchange_records")
        print("旧兑换记录已迁移 %d 条，并删除 exchange_records" % migrated)
    else:
        cur.execute("DROP TABLE exchange_records")
        print("exchange_records 为空，已删除旧表")


def ensure_legacy_escrow(cur):
    """为迁移过来的未完成订单补齐商城托管资金（否则取消退款会让商城账户透支）"""
    cur.execute("SELECT id FROM users WHERE username='__mall__'")
    row = cur.fetchone()
    if not row:
        return
    mall_id = row[0]
    cur.execute("""
        SELECT o.id, o.goods_amount, o.delivery_fee
        FROM exchange_orders o
        WHERE o.status IN ('pending_pickup','pending_delivery')
          AND NOT EXISTS (
              SELECT 1 FROM time_transactions t
              WHERE t.user_id=%s AND t.ref_type='mall' AND t.ref_id=o.id
          )
    """, (mall_id,))
    pending = cur.fetchall()
    if not pending:
        return
    cur.execute("SELECT balance FROM time_accounts WHERE user_id=%s", (mall_id,))
    bal = int(cur.fetchone()[0])
    for oid, goods, fee in pending:
        total = int(goods) + int(fee)
        if total <= 0:
            continue
        bal += total
        cur.execute("INSERT INTO time_transactions "
                    "(user_id, amount, balance_after, type, ref_type, ref_id, remark) "
                    "VALUES (%s,%s,%s,'mall_exchange','mall',%s,%s)",
                    (mall_id, total, bal, oid, '历史兑换订单资金迁移（订单 #%s）' % oid))
    cur.execute("UPDATE time_accounts SET balance=%s WHERE user_id=%s", (bal, mall_id))
    print("已为 %d 笔历史未完成订单补齐商城托管资金" % len(pending))


def main():
    conn = pymysql.connect(**DB)
    cur = conn.cursor()
    add_columns(cur)
    extend_enum(cur)
    create_tables(cur)
    seed(cur)
    migrate_old_records(cur)
    ensure_legacy_escrow(cur)
    conn.commit()
    cur.close()
    conn.close()
    print("迁移完成 ✅（商城数据表与演示商品已就绪）")


if __name__ == "__main__":
    main()

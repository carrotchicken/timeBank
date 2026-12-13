# -*- coding: utf-8 -*-
"""增量迁移：亲情时间分月供 + 流水类型扩展

新增内容：
  1. family_supports 表：亲友每月自动赠与时间分（不产生借条，不需要偿还）
  2. time_transactions.type 增加 family_support 枚举值

用法（在 code/database 目录）：
    python migrate_v11.py
脚本可重复执行（幂等）。
"""
import pymysql

DB = dict(host="127.0.0.1", port=3306, user="root", password="1234",
          charset="utf8mb4", database="time_bank")

ENUM_TYPE = ("ENUM('earn_service','spend_service','spend_resource','exchange','refund','admin_adjust',"
             "'loan_out','loan_in','loan_repay','loan_recover','pool_donate','pool_grant',"
             "'mall_exchange','mall_delivery','family_support')")


def table_exists(cur, table):
    cur.execute("SELECT COUNT(*) FROM information_schema.tables "
                "WHERE table_schema=%s AND table_name=%s", (DB["database"], table))
    return cur.fetchone()[0] > 0


def main():
    conn = pymysql.connect(**DB)
    cur = conn.cursor()

    if not table_exists(cur, "family_supports"):
        cur.execute("""
            CREATE TABLE family_supports (
                id                  BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
                payer_id            BIGINT UNSIGNED NOT NULL COMMENT '赠送方',
                receiver_id         BIGINT UNSIGNED NOT NULL COMMENT '受赠方',
                relation            VARCHAR(20) NOT NULL DEFAULT '亲属' COMMENT '关系：子女/父母/亲属/朋友/其他',
                monthly_amount      INT NOT NULL DEFAULT 60 COMMENT '每月赠送时间分',
                status              ENUM('pending','active','paused','closed') NOT NULL DEFAULT 'pending'
                                    COMMENT '待确认/生效中/已暂停/已关闭',
                last_transfer_month VARCHAR(7) DEFAULT NULL COMMENT '最近转出月份 YYYY-MM（幂等）',
                last_remind_month   VARCHAR(7) DEFAULT NULL COMMENT '最近余额提醒月份（防重复）',
                total_amount        INT NOT NULL DEFAULT 0 COMMENT '累计已赠送时间分',
                created_at          DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at          DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                UNIQUE KEY uk_family_pair (payer_id, receiver_id),
                KEY idx_family_receiver (receiver_id, status),
                CONSTRAINT fk_family_payer    FOREIGN KEY (payer_id)    REFERENCES users(id),
                CONSTRAINT fk_family_receiver FOREIGN KEY (receiver_id) REFERENCES users(id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='亲情时间分月供表'
        """)
        print("已创建 family_supports")
    else:
        print("跳过 family_supports（已存在）")

    cur.execute("ALTER TABLE time_transactions MODIFY COLUMN type %s NOT NULL "
                "COMMENT '来源：服务所得/服务支出/资源消耗/兑换/退款/管理员调整/借出/借入/"
                "还款/收回借款/捐赠入池/池补助/商城兑换/商城配送/亲情月供'" % ENUM_TYPE)
    print("已扩展 time_transactions.type（含 family_support）")

    cur.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema=%s",
                (DB["database"],))
    print("当前数据库表数量：%d" % cur.fetchone()[0])

    conn.commit()
    cur.close()
    conn.close()
    print("迁移完成")


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""增量迁移：银龄志愿者资格（老人接单准入机制）

新增内容：
  1. 新表 elder_volunteer_qualifications（银龄志愿者资格与评估记录）
  2. activities 表新增 allow_elder_volunteer 字段（低风险活动允许银龄参与志愿岗）

资格规则（与后端 routers/volunteers.py 保持一致）：
  - 60-69 岁：可申请，按能力评估分 A/B/C 级
  - 70-79 岁：可申请，最高 B 级
  - 80 岁及以上：不开放接单资格，仅可参加经审核的社区活动志愿岗
  - 能力评估（参照 GB/T 42195-2022 四维度简化）：8 题×0-2 分，总分 0-16
    ≥14 A级；10-13 B级；6-9 C级；<6 不符合

用法（在 code/database 目录）：
    python migrate_v7.py
脚本可重复执行（幂等）。
"""
import pymysql

DB = dict(host="127.0.0.1", port=3306, user="root", password="1234",
          charset="utf8mb4", database="time_bank")

CREATE_QUALIFICATION = """
CREATE TABLE IF NOT EXISTS elder_volunteer_qualifications (
    id                 BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id            BIGINT UNSIGNED NOT NULL COMMENT '申请老人',
    age_at_apply       INT NOT NULL COMMENT '申请时年龄',
    answers            TEXT COMMENT '评估答案（JSON）',
    score              INT NOT NULL COMMENT '评估总分 0-16',
    level              ENUM('A','B','C') DEFAULT NULL COMMENT '能力等级（管理员可调整）',
    status             ENUM('pending','approved','rejected','suspended') NOT NULL DEFAULT 'pending'
                       COMMENT '待审核/已通过/已驳回/已暂停',
    max_hours          DECIMAL(3,1) DEFAULT NULL COMMENT '单次服务最长时长（小时）',
    allowed_categories VARCHAR(255) DEFAULT NULL COMMENT '可接服务类型（逗号分隔）',
    valid_until        DATE DEFAULT NULL COMMENT '资格有效期至',
    consent            TINYINT NOT NULL DEFAULT 0 COMMENT '1=已签署知情同意',
    reviewer_id        BIGINT UNSIGNED DEFAULT NULL COMMENT '审核管理员',
    review_note        VARCHAR(500) DEFAULT NULL COMMENT '审核意见（驳回原因）',
    suspended_reason   VARCHAR(255) DEFAULT NULL COMMENT '暂停原因',
    applied_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    reviewed_at        DATETIME DEFAULT NULL,
    updated_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_silver_user (user_id),
    KEY idx_silver_status (status),
    CONSTRAINT fk_silver_user FOREIGN KEY (user_id) REFERENCES users(id),
    CONSTRAINT fk_silver_reviewer FOREIGN KEY (reviewer_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='银龄志愿者资格与评估表'
"""


def column_exists(cur, table, col):
    cur.execute("SELECT COUNT(*) FROM information_schema.columns "
                "WHERE table_schema=%s AND table_name=%s AND column_name=%s",
                (DB["database"], table, col))
    return cur.fetchone()[0] > 0


def main():
    conn = pymysql.connect(**DB)
    cur = conn.cursor()

    cur.execute("SHOW TABLES LIKE 'elder_volunteer_qualifications'")
    if cur.fetchone():
        print("跳过 elder_volunteer_qualifications（已存在）")
    else:
        cur.execute(CREATE_QUALIFICATION)
        print("已创建 elder_volunteer_qualifications")

    if column_exists(cur, "activities", "allow_elder_volunteer"):
        print("跳过 activities.allow_elder_volunteer（已存在）")
    else:
        cur.execute("ALTER TABLE activities ADD COLUMN allow_elder_volunteer TINYINT NOT NULL DEFAULT 0 "
                    "COMMENT '1=允许银龄志愿者参与（低风险活动）' AFTER need_volunteer")
        print("已添加 activities.allow_elder_volunteer")

    conn.commit()
    cur.close()
    conn.close()
    print("迁移完成 ✅")


if __name__ == "__main__":
    main()

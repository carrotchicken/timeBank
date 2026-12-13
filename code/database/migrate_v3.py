# -*- coding: utf-8 -*-
"""增量迁移脚本：为已有的 time_bank 库补充第三轮新功能的表与字段（不重置数据）

新增内容：
  users 表：address / emergency_contact / medical_note 3 个字段（紧急呼救）
  新表：service_invites（智能匹配邀请）、emergency_calls（紧急呼救）、
        activities（社区活动）、activity_signups（接龙报名）、activity_photos（活动相册）
  清理：如存在已废弃的电台表（story_posts / story_rewards）则删除，并还原流水类型枚举

用法（在 code/database 目录）：
    python migrate_v3.py
脚本可重复执行（幂等），已存在的表/字段会自动跳过。
"""
import pymysql

DB = dict(host="127.0.0.1", port=3306, user="root", password="1234",
          charset="utf8mb4", database="time_bank")

USERS_COLUMNS = [
    ("address", "VARCHAR(255) DEFAULT NULL COMMENT '家庭住址（紧急呼救时提供给救助志愿者）'"),
    ("emergency_contact", "VARCHAR(100) DEFAULT NULL COMMENT '紧急联系人（姓名+电话）'"),
    ("medical_note", "VARCHAR(255) DEFAULT NULL COMMENT '既往病史/过敏信息（紧急救助参考）'"),
]

TXN_ENUM_BASE = ("ENUM('earn_service','spend_service','spend_resource','exchange','refund','admin_adjust',"
                 "'loan_out','loan_in','loan_repay','loan_recover','pool_donate','pool_grant') "
                 "NOT NULL COMMENT '来源：服务所得/服务支出/资源消耗/兑换/退款/管理员调整/"
                 "借出/借入/还款/收回借款/捐赠入池/池补助'")

NEW_TABLES = {
    "service_invites": """
        CREATE TABLE service_invites (
            id           BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
            request_id   BIGINT UNSIGNED NOT NULL COMMENT '服务需求',
            volunteer_id BIGINT UNSIGNED NOT NULL COMMENT '被邀请的志愿者',
            source       ENUM('manual','auto') NOT NULL DEFAULT 'manual'
                         COMMENT '邀请来源：manual发布者邀请 / auto超时系统派单',
            match_score  DECIMAL(5,2) DEFAULT NULL COMMENT '发起邀请时的智能匹配分（0-100）',
            reason       VARCHAR(255) DEFAULT NULL COMMENT '匹配理由（如：信用分高、同类服务好评率高）',
            status       ENUM('pending','accepted','ignored','expired') NOT NULL DEFAULT 'pending'
                         COMMENT '待处理/已接受/已忽略/已失效（需求被承接或取消）',
            created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            handled_at   DATETIME DEFAULT NULL,
            UNIQUE KEY uk_invite (request_id, volunteer_id) COMMENT '同一需求对同一志愿者只邀请一次',
            KEY idx_invite_vol (volunteer_id, status),
            CONSTRAINT fk_invite_request FOREIGN KEY (request_id) REFERENCES service_requests(id),
            CONSTRAINT fk_invite_vol     FOREIGN KEY (volunteer_id) REFERENCES users(id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='服务邀请表（智能匹配与自动派单）'
    """,
    "emergency_calls": """
        CREATE TABLE emergency_calls (
            id           BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
            elder_id     BIGINT UNSIGNED NOT NULL COMMENT '呼救人（老人）',
            reason       VARCHAR(255) DEFAULT NULL COMMENT '呼救说明（身体不适/摔倒/其他）',
            address      VARCHAR(255) DEFAULT NULL COMMENT '触发时快照的家庭住址',
            contact_phone VARCHAR(20) DEFAULT NULL COMMENT '呼救人联系电话快照',
            emergency_contact VARCHAR(100) DEFAULT NULL COMMENT '紧急联系人快照',
            medical_note VARCHAR(255) DEFAULT NULL COMMENT '病史/过敏信息快照（救助参考）',
            status       ENUM('triggered','responding','handled','cancelled') NOT NULL DEFAULT 'triggered'
                         COMMENT '待响应/志愿者已响应/已处置/已取消（误报）',
            responder_id BIGINT UNSIGNED DEFAULT NULL COMMENT '响应救助的志愿者（首个响应者）',
            responded_at DATETIME DEFAULT NULL,
            handler_id   BIGINT UNSIGNED DEFAULT NULL COMMENT '处置管理员',
            handle_note  VARCHAR(500) DEFAULT NULL COMMENT '处置记录',
            reward_amount DECIMAL(10,2) DEFAULT NULL COMMENT '从公共蓄水池发放的救助补助',
            handled_at   DATETIME DEFAULT NULL,
            created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            KEY idx_call_status (status),
            KEY idx_call_elder (elder_id),
            CONSTRAINT fk_call_elder     FOREIGN KEY (elder_id) REFERENCES users(id),
            CONSTRAINT fk_call_responder FOREIGN KEY (responder_id) REFERENCES users(id),
            CONSTRAINT fk_call_handler   FOREIGN KEY (handler_id) REFERENCES users(id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='紧急呼救表'
    """,
    "activities": """
        CREATE TABLE activities (
            id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
            organizer_id    BIGINT UNSIGNED NOT NULL COMMENT '发起人',
            title           VARCHAR(100) NOT NULL COMMENT '活动标题',
            category        VARCHAR(50)  NOT NULL COMMENT '分类：文体娱乐/健康义诊/节日聚会/学习讲座/志愿服务等',
            description     TEXT COMMENT '活动说明',
            location        VARCHAR(255) NOT NULL COMMENT '活动地点',
            start_time      DATETIME NOT NULL COMMENT '活动开始时间（= 报名截止时间）',
            capacity        INT NOT NULL DEFAULT 0 COMMENT '人数上限（0=不限，含志愿者）',
            need_volunteer  TINYINT NOT NULL DEFAULT 0 COMMENT '1=招募活动志愿者',
            volunteer_slots INT NOT NULL DEFAULT 0 COMMENT '志愿岗位数',
            volunteer_reward DECIMAL(4,1) NOT NULL DEFAULT 1.0 COMMENT '每位志愿者补助（时间币，由公共蓄水池发放）',
            volunteer_desc  VARCHAR(255) DEFAULT NULL COMMENT '岗位说明（如：需要2名帮厨、1名摄影）',
            audit_status    TINYINT NOT NULL DEFAULT 0 COMMENT '审核状态：0待审核 1通过 2驳回',
            audit_remark    VARCHAR(255) DEFAULT NULL COMMENT '审核意见（驳回原因，发起人可见）',
            status          ENUM('signup','ongoing','finished','cancelled') NOT NULL DEFAULT 'signup'
                            COMMENT '报名中/进行中/已结束/已取消',
            settled_at      DATETIME DEFAULT NULL COMMENT '结束结算时间（防重复结算志愿补助）',
            created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            KEY idx_act_status (status, start_time),
            KEY idx_act_organizer (organizer_id),
            CONSTRAINT fk_act_organizer FOREIGN KEY (organizer_id) REFERENCES users(id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='社区活动表'
    """,
    "activity_signups": """
        CREATE TABLE activity_signups (
            id           BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
            activity_id  BIGINT UNSIGNED NOT NULL COMMENT '活动',
            user_id      BIGINT UNSIGNED NOT NULL COMMENT '报名的居民',
            is_volunteer TINYINT NOT NULL DEFAULT 0 COMMENT '1=认领志愿岗位',
            remark       VARCHAR(100) DEFAULT NULL COMMENT '接龙备注（如：带老伴一起去）',
            attended     TINYINT NOT NULL DEFAULT 0 COMMENT '是否到场（结束结算时由发起人确认）',
            rewarded     TINYINT NOT NULL DEFAULT 0 COMMENT '志愿补助是否已发放',
            created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE KEY uk_act_user (activity_id, user_id) COMMENT '同一活动每人只能报名一次（并发兜底）',
            KEY idx_signup_act (activity_id),
            CONSTRAINT fk_signup_act  FOREIGN KEY (activity_id) REFERENCES activities(id),
            CONSTRAINT fk_signup_user FOREIGN KEY (user_id)     REFERENCES users(id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='活动接龙报名表'
    """,
    "activity_photos": """
        CREATE TABLE activity_photos (
            id          BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
            activity_id BIGINT UNSIGNED NOT NULL COMMENT '活动',
            uploader_id BIGINT UNSIGNED NOT NULL COMMENT '上传人（发起人/管理员）',
            path        VARCHAR(255) NOT NULL COMMENT '图片相对路径（activities/xxx.jpg）',
            created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            KEY idx_photo_act (activity_id),
            CONSTRAINT fk_photo_act  FOREIGN KEY (activity_id) REFERENCES activities(id),
            CONSTRAINT fk_photo_user FOREIGN KEY (uploader_id) REFERENCES users(id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='活动相册表'
    """,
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


def main():
    conn = pymysql.connect(**DB)
    cur = conn.cursor()

    # 1) users 新增字段
    for col, ddl in USERS_COLUMNS:
        if column_exists(cur, "users", col):
            print("跳过 users.%s（已存在）" % col)
        else:
            cur.execute("ALTER TABLE users ADD COLUMN %s %s" % (col, ddl))
            print("已添加 users.%s" % col)

    # 2) 清理已废弃的电台表（如存在），并还原流水类型枚举
    for t in ("story_rewards", "story_posts"):
        if table_exists(cur, t):
            cur.execute("DROP TABLE %s" % t)
            print("已删除废弃表 %s（怀旧电台已下线）" % t)
    cur.execute("SHOW COLUMNS FROM time_transactions LIKE 'type'")
    row = cur.fetchone()
    if row and "story_reward" in row[1]:
        cur.execute("SELECT COUNT(*) FROM time_transactions WHERE type='story_reward'")
        n = cur.fetchone()[0]
        if n:
            print("跳过枚举还原：仍有 %d 条 story_reward 流水（请先处理）" % n)
        else:
            cur.execute("ALTER TABLE time_transactions MODIFY COLUMN type " + TXN_ENUM_BASE)
            print("已还原 time_transactions.type 枚举（移除 story_reward）")
    else:
        print("跳过 time_transactions.type（已是最终枚举）")

    # 3) 新表
    for name, ddl in NEW_TABLES.items():
        if table_exists(cur, name):
            print("跳过 %s（已存在）" % name)
        else:
            cur.execute(ddl)
            print("已创建表 %s" % name)

    # 4) 演示数据：老人紧急信息 + 社区活动（仅在缺失时插入）
    cur.execute("UPDATE users SET address='阳光社区3栋102', emergency_contact='女儿 张丽 13800001234',"
                " medical_note='高血压，青霉素过敏' WHERE username='zhang' AND (address IS NULL OR address='')")
    cur.execute("UPDATE users SET address='阳光社区5栋201', emergency_contact='儿子 王强 13900005678',"
                " medical_note='糖尿病（Ⅱ型）' WHERE username='wang' AND (address IS NULL OR address='')")
    cur.execute("SELECT COUNT(*) FROM activities")
    if cur.fetchone()[0] == 0:
        cur.execute(
            "INSERT INTO activities (organizer_id, title, category, description, location, start_time, capacity,"
            " need_volunteer, volunteer_slots, volunteer_reward, volunteer_desc, audit_status, status) VALUES "
            "((SELECT id FROM users WHERE username='admin'), '重阳节包饺子活动', '节日聚会', %s, '社区活动中心·一楼食堂',"
            " DATE_ADD(NOW(), INTERVAL 3 DAY), 20, 1, 3, 1.0, '需要2名帮厨、1名摄影志愿者', 1, 'signup'),"
            "((SELECT id FROM users WHERE username='admin'), '免费量血压·健康义诊', '健康义诊', %s, '社区服务中心·大厅',"
            " DATE_ADD(NOW(), INTERVAL 6 DAY), 0, 1, 2, 1.0, '需要2名现场秩序维护志愿者', 1, 'signup')",
            ('大家一起包饺子、吃饺子，欢迎带上老伴、邻居一起来热闹热闹',
             '社区卫生服务中心医生坐诊，免费测量血压、血糖，可现场咨询用药问题'))
        cur.execute(
            "INSERT INTO activity_signups (activity_id, user_id, is_volunteer, remark) VALUES "
            "((SELECT id FROM activities WHERE title='重阳节包饺子活动'), (SELECT id FROM users WHERE username='zhang'), 0, '带老伴一起去'),"
            "((SELECT id FROM activities WHERE title='重阳节包饺子活动'), (SELECT id FROM users WHERE username='wang'), 0, NULL),"
            "((SELECT id FROM activities WHERE title='重阳节包饺子活动'), (SELECT id FROM users WHERE username='li'), 1, NULL)")
        print("已插入 2 场演示活动 + 3 条演示接龙报名")
    else:
        print("跳过演示活动（已存在）")

    conn.commit()
    cur.close()
    conn.close()
    print("迁移完成 ✅")


if __name__ == "__main__":
    main()

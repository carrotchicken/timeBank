# -*- coding: utf-8 -*-
"""增量迁移脚本：个人资料侧边栏（用户档案 / 紧急联系人 / 显示偏好）

users 表新增字段：
  基本信息：gender、age、education、health_status、illness_note、medication_note、
           living_alone（独居，列入重点关怀）、id_card、family_info
  紧急联系人：emergency_contact_name、emergency_contact_phone、
             emergency_contact_relation、emergency_contact_workplace
  显示偏好：font_scale（字体缩放百分比，默认 100）、theme（主题，默认 blue）

用法（在 code/database 目录）：
    python migrate_v5.py
脚本可重复执行（幂等）。
"""
import pymysql

DB = dict(host="127.0.0.1", port=3306, user="root", password="1234",
          charset="utf8mb4", database="time_bank")

COLUMNS = [
    ("gender", "VARCHAR(10) DEFAULT NULL COMMENT '性别：男/女/其他'"),
    ("age", "INT DEFAULT NULL COMMENT '年龄'"),
    ("education", "VARCHAR(20) DEFAULT NULL COMMENT '文化程度'"),
    ("health_status", "VARCHAR(50) DEFAULT NULL COMMENT '身体状况'"),
    ("illness_note", "VARCHAR(500) DEFAULT NULL COMMENT '患病状况'"),
    ("medication_note", "VARCHAR(500) DEFAULT NULL COMMENT '用药状况'"),
    ("living_alone", "TINYINT NOT NULL DEFAULT 0 COMMENT '1=独居（列入社区重点关注对象）'"),
    ("id_card", "VARCHAR(30) DEFAULT NULL COMMENT '身份证号'"),
    ("family_info", "VARCHAR(500) DEFAULT NULL COMMENT '家庭成员信息'"),
    ("emergency_contact_name", "VARCHAR(50) DEFAULT NULL COMMENT '紧急联系人姓名'"),
    ("emergency_contact_phone", "VARCHAR(20) DEFAULT NULL COMMENT '紧急联系人电话'"),
    ("emergency_contact_relation", "VARCHAR(30) DEFAULT NULL COMMENT '与本人关系'"),
    ("emergency_contact_workplace", "VARCHAR(100) DEFAULT NULL COMMENT '紧急联系人工作地点'"),
    ("font_scale", "INT NOT NULL DEFAULT 100 COMMENT '界面字体缩放百分比（80-130）'"),
    ("theme", "VARCHAR(20) NOT NULL DEFAULT 'blue' COMMENT '界面主题：blue/green/orange/purple/red'"),
]


def column_exists(cur, table, col):
    cur.execute("SELECT COUNT(*) FROM information_schema.columns "
                "WHERE table_schema=%s AND table_name=%s AND column_name=%s",
                (DB["database"], table, col))
    return cur.fetchone()[0] > 0


def main():
    conn = pymysql.connect(**DB)
    cur = conn.cursor()
    for name, ddl in COLUMNS:
        if column_exists(cur, "users", name):
            print("跳过 users.%s（已存在）" % name)
        else:
            cur.execute("ALTER TABLE users ADD COLUMN %s %s" % (name, ddl))
            print("已添加 users.%s" % name)

    # 演示数据：为张奶奶/王大爷补齐档案（仅在结构化字段为空时写入）
    cur.execute("SELECT COUNT(*) FROM users WHERE username='zhang' AND emergency_contact_name IS NULL")
    if cur.fetchone()[0]:
        cur.execute(
            "UPDATE users SET gender='女', age=72, education='初中', health_status='一般',"
            " illness_note='高血压，青霉素过敏', medication_note='每天早上一片降压药',"
            " living_alone=1, family_info='老伴已故；女儿张丽在市区工作，每周末回来',"
            " emergency_contact_name='张丽', emergency_contact_phone='13800001234',"
            " emergency_contact_relation='女儿', emergency_contact_workplace='市第一医院'"
            " WHERE username='zhang'")
        print("已补齐张奶奶档案（独居，列入重点关注）")
    cur.execute("SELECT COUNT(*) FROM users WHERE username='wang' AND emergency_contact_name IS NULL")
    if cur.fetchone()[0]:
        cur.execute(
            "UPDATE users SET gender='男', age=75, education='小学', health_status='一般',"
            " illness_note='糖尿病（Ⅱ型）', medication_note='饭前服用降糖药',"
            " living_alone=0, family_info='老伴健在；儿子王强同住',"
            " emergency_contact_name='王强', emergency_contact_phone='13900005678',"
            " emergency_contact_relation='儿子', emergency_contact_workplace='阳光社区物业'"
            " WHERE username='wang'")
        print("已补齐王大爷档案")

    conn.commit()
    cur.close()
    conn.close()
    print("迁移完成 ✅")


if __name__ == "__main__":
    main()

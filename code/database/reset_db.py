# -*- coding: utf-8 -*-
"""数据库重置工具：备份现有数据 -> 重建 time_bank 库（初始演示数据）

用法：
    python reset_db.py                # 仅重置
    python reset_db.py --no-backup    # 不备份直接重置
"""
import datetime
import sys
from pathlib import Path

import pymysql

DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME = "127.0.0.1", 3306, "root", "1234", "time_bank"
SQL_FILE = Path(__file__).parent / "time_bank.sql"


def connect():
    return pymysql.connect(host=DB_HOST, port=DB_PORT, user=DB_USER,
                           password=DB_PASSWORD, charset="utf8mb4")


def sql_value(v):
    """把 Python 值转成 SQL 字面量"""
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, (int, float)):
        return str(v)
    return "'" + str(v).replace("\\", "\\\\").replace("'", "''") + "'"


def backup(conn, out_dir):
    """把每张表导出为 INSERT 语句"""
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "time_bank_backup.sql"
    lines = ["-- 时间银行 time_bank 库备份（自动生成）",
             "-- 时间: %s" % datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
             "CREATE DATABASE IF NOT EXISTS %s DEFAULT CHARACTER SET utf8mb4;" % DB_NAME,
             "USE %s;" % DB_NAME]
    with conn.cursor() as cur:
        cur.execute("USE %s" % DB_NAME)
        cur.execute("SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema=%s ORDER BY table_name", (DB_NAME,))
        tables = [r[0] for r in cur.fetchall()]
        for t in tables:
            cur.execute("SELECT * FROM %s" % t)
            rows = cur.fetchall()
            cur.execute("SHOW COLUMNS FROM %s" % t)
            cols = [r[0] for r in cur.fetchall()]
            for row in rows:
                vals = ", ".join(sql_value(v) for v in row)
                lines.append("INSERT INTO %s (%s) VALUES (%s);"
                             % (t, ", ".join("`%s`" % c for c in cols), vals))
    out.write_text("\n".join(lines), encoding="utf-8")
    print("备份完成 -> %s（%d 行数据）" % (out, len(lines) - 4))


def reset(conn):
    """执行建表脚本重建库（脚本自带 DROP TABLE）"""
    import bcrypt  # 与后端 auth.py 一致（需用后端 venv 的 python 运行）
    pwd_hash = bcrypt.hashpw(b"123456", bcrypt.gensalt()).decode("utf-8")
    script = SQL_FILE.read_text(encoding="utf-8")
    # 剔除注释行，按语句累积（以分号结尾为一句）执行
    stmts, buf = [], ""
    for line in script.splitlines():
        line = line.strip()
        if not line or line.startswith("--"):
            continue
        buf += " " + line
        if line.endswith(";"):
            stmts.append(buf.rstrip(";"))
            buf = ""
    if buf.strip():
        stmts.append(buf.rstrip(";"))
    with conn.cursor() as cur:
        for stmt in stmts:
            if stmt:
                cur.execute(stmt)
        # SQL 脚本中的密码是占位哈希，统一替换为 123456 的真实 bcrypt 哈希
        cur.execute("UPDATE %s.users SET password=%%s" % DB_NAME, (pwd_hash,))
    conn.commit()
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM %s.users" % DB_NAME)
        n = cur.fetchone()[0]
    print("重置完成：time_bank 库已重建，初始用户 %d 个（admin/zhang/li/chen，密码 123456）" % n)


if __name__ == "__main__":
    do_backup = "--no-backup" not in sys.argv
    conn = connect()
    try:
        if do_backup:
            backup(conn, Path(__file__).parent / ("backup_%s" % datetime.date.today().strftime("%Y-%m-%d")))
        reset(conn)
    finally:
        conn.close()

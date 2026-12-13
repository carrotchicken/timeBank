# -*- coding: utf-8 -*-
"""全局配置"""
import os

# 数据库连接（MySQL 8.0）
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "1234")
DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = os.getenv("DB_PORT", "3306")
DB_NAME = os.getenv("DB_NAME", "time_bank")
DATABASE_URL = (
    f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
    "?charset=utf8mb4"
)

# JWT 认证
SECRET_KEY = os.getenv("SECRET_KEY", "time-bank-graduation-project-secret-2026")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24 小时

# AI 智能助手（DeepSeek）
# 注意：API Key 仅保存在本机后端，不随前端下发；请通过环境变量 DEEPSEEK_API_KEY 配置，
# 不要把真实 Key 提交到公开代码仓库。
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "").strip()
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

# 天地图（地图展示 / 地理编码）
# 浏览器端密钥配置在前端 .env.local 的 VITE_TIANDITU_KEY；
# 服务端地理编码通过环境变量 TIANDITU_KEY 配置，天地图要求携带 Referer。
TIANDITU_KEY = os.getenv("TIANDITU_KEY", "").strip()
TIANDITU_REFERER = os.getenv("TIANDITU_REFERER", "http://localhost:5173/")

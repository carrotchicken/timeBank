# -*- coding: utf-8 -*-
"""闲置养老资源分类定义（用户端分类展示 + 管理端资源管理共用）

命名与数据库 resources.category、建库脚本演示数据保持一致。
"""

RESOURCE_CATEGORIES = [
    {"name": "康复助行", "emoji": "🦽", "description": "轮椅、助行器、拐杖、洗澡椅等"},
    {"name": "健康监测", "emoji": "🩺", "description": "血压计、血氧仪、血糖仪、理疗仪等"},
    {"name": "居家生活", "emoji": "🏠", "description": "买菜车、取物器、放大镜、适老餐具等"},
    {"name": "文娱休闲", "emoji": "🎭", "description": "棋牌、太极、书法、乐器等文娱用品"},
    {"name": "活动场地", "emoji": "🏟️", "description": "棋牌室、书画室、休息室等活动场地"},
    {"name": "便民工具", "emoji": "🧰", "description": "工具箱、手推车、理发工具等低频工具"},
]

RESOURCE_CATEGORY_NAMES = [c["name"] for c in RESOURCE_CATEGORIES]


def validate_category(category: str):
    """返回规范化后的分类名；不合法时抛 ValueError（由路由转成 400）"""
    name = (category or "").strip()
    if name not in RESOURCE_CATEGORY_NAMES:
        raise ValueError("资源分类不合法，请选择：" + "、".join(RESOURCE_CATEGORY_NAMES))
    return name

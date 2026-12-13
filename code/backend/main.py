# -*- coding: utf-8 -*-
"""应用入口：FastAPI + CORS + 路由注册 + 定时任务 + 静态文件（活动相册图片）

启动: uvicorn main:app --reload --port 8000
接口文档: http://localhost:8000/docs
"""
import asyncio
import os

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

import ws
from database import SessionLocal
from routers import (
    account, activities, admin, ai, auth, care, emergency, family, friends, loans, mall,
    pool, reports, resources, reviews, services, users, volunteers,
)

app = FastAPI(
    title="时间银行·社区互助养老与资源共享平台 API",
    description="基于时间银行的社区互助养老与资源共享平台后端服务",
    version="1.0.0",
)

# 跨域：允许前端开发服务器（Vite 默认 5173 端口）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api", tags=["认证"])
app.include_router(users.router, prefix="/api", tags=["用户"])
app.include_router(services.router, prefix="/api", tags=["服务互助"])
app.include_router(account.router, prefix="/api", tags=["时间银行"])
app.include_router(resources.router, prefix="/api", tags=["资源预约"])
app.include_router(family.router, prefix="/api", tags=["亲情月供"])
app.include_router(reports.router, prefix="/api", tags=["互助年报"])
app.include_router(mall.router, prefix="/api", tags=["时间分商城"])
app.include_router(mall.admin_router, prefix="/api/admin", tags=["商城管理"])
app.include_router(friends.router, prefix="/api", tags=["好友与消息"])
app.include_router(loans.router, prefix="/api", tags=["时间币借条"])
app.include_router(reviews.router, prefix="/api", tags=["评价与信用分"])
app.include_router(care.router, prefix="/api", tags=["独居关怀打卡"])
app.include_router(care.admin_router, prefix="/api/admin", tags=["关怀预警"])
app.include_router(pool.router, prefix="/api", tags=["互助蓄水池"])
app.include_router(pool.admin_router, prefix="/api/admin", tags=["蓄水池管理"])
app.include_router(emergency.router, prefix="/api", tags=["紧急呼救"])
app.include_router(emergency.admin_router, prefix="/api/admin", tags=["紧急呼救管理"])
app.include_router(activities.router, prefix="/api", tags=["社区活动"])
app.include_router(activities.admin_router, prefix="/api/admin", tags=["活动管理"])
app.include_router(ai.router, prefix="/api", tags=["AI 智能助手"])
app.include_router(ai.admin_router, prefix="/api/admin", tags=["AI 使用记录"])
app.include_router(volunteers.router, prefix="/api", tags=["银龄志愿者"])
app.include_router(volunteers.admin_router, prefix="/api/admin", tags=["银龄志愿者管理"])
app.include_router(services.admin_router, prefix="/api/admin", tags=["智能派单"])
app.include_router(ws.router, prefix="/api", tags=["实时推送"])
app.include_router(admin.router, prefix="/api/admin", tags=["管理后台"])

# 活动相册等静态文件（/media/activities/xxx.jpg）
MEDIA_DIR = os.path.join(os.path.dirname(__file__), "media")
os.makedirs(MEDIA_DIR, exist_ok=True)
app.mount("/media", StaticFiles(directory=MEDIA_DIR), name="media")


# ---------- 定时任务 ----------
# ① 每天 09:00  扫描未打卡老人，生成安全预警
# ② 每 30 分钟  扫描超时无人接单的服务需求，按匹配分自动派单（邀请 Top3 志愿者）
# ③ 每 10 分钟  活动状态流转：到点的"报名中"活动自动转为"进行中"（截止报名）
scheduler = BackgroundScheduler(timezone="Asia/Shanghai")


@app.on_event("startup")
async def start_scheduler():
    ws.set_loop(asyncio.get_running_loop())

    from routers.activities import advance_activities
    from routers.care import scan_care_warnings
    from routers.family import check_low_balance, run_monthly_transfers
    from routers.resources import scan_overdue_bookings
    from routers.services import dispatch_stale_requests

    def care_job():
        db = SessionLocal()
        try:
            created = scan_care_warnings(db)
            if created:
                print("[关怀预警] 本次扫描生成预警 %d 条" % len(created))
        finally:
            db.close()

    def dispatch_job():
        db = SessionLocal()
        try:
            created = dispatch_stale_requests(db)
            if created:
                print("[智能派单] 本次自动派单 %d 条" % len(created))
        finally:
            db.close()

    def activity_job():
        db = SessionLocal()
        try:
            n = advance_activities(db)
            if n:
                print("[社区活动] 本次流转 %d 场活动为进行中" % n)
        finally:
            db.close()

    def family_transfer_job():
        db = SessionLocal()
        try:
            n = run_monthly_transfers(db)
            if n:
                print("[亲情月供] 本次自动转出 %d 笔" % n)
        finally:
            db.close()

    def family_remind_job():
        db = SessionLocal()
        try:
            n = check_low_balance(db)
            if n:
                print("[亲情月供] 本次发出余额提醒 %d 条" % n)
        finally:
            db.close()

    def resource_overdue_job():
        db = SessionLocal()
        try:
            n = scan_overdue_bookings(db)
            if n:
                print("[资源归还] 本次发出逾期提醒 %d 条" % n)
        finally:
            db.close()

    scheduler.add_job(care_job, "cron", hour=9, minute=0, id="care_scan", replace_existing=True)
    scheduler.add_job(dispatch_job, "cron", minute="5,35", id="service_dispatch", replace_existing=True)
    scheduler.add_job(activity_job, "cron", minute="*/10", id="activity_advance", replace_existing=True)
    scheduler.add_job(family_transfer_job, "cron", day=1, hour=0, minute=10,
                      id="family_monthly", replace_existing=True)
    scheduler.add_job(family_remind_job, "cron", hour=9, minute=15,
                      id="family_remind", replace_existing=True)
    scheduler.add_job(resource_overdue_job, "cron", hour=9, minute=30,
                      id="resource_overdue", replace_existing=True)
    scheduler.start()


@app.on_event("shutdown")
def stop_scheduler():
    if scheduler.running:
        scheduler.shutdown(wait=False)


@app.get("/")
def root():
    return {"app": "时间银行·社区互助养老与资源共享平台", "docs": "/docs", "status": "running"}

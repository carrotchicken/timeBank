# -*- coding: utf-8 -*-
"""个人互助年度报告：实时聚合当前用户一年的互助足迹

数据来源：
    时间分流水、服务需求/承接、活动报名、资源预约、商城订单、蓄水池捐赠、新增好友
设计原则：
    1. 不新增报表表，按年份实时聚合（当前数据量完全够用）；
    2. 只统计当前用户自己的数据，不展示其他居民姓名，保护隐私；
    3. 返回结构化数据 + 一段可直接语音朗读的年报文案。
"""
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from auth import get_current_user
from database import get_db
from models import (
    Activity,
    ActivitySignup,
    ExchangeOrder,
    Friendship,
    ResourceBooking,
    ServiceOrder,
    ServiceRequest,
    TimeAccount,
    TimeTransaction,
    User,
)
from schemas import (
    BadgeOut,
    CategoryStatOut,
    MonthlyFlowOut,
    YearlyReportOut,
    YearlySummaryOut,
)

router = APIRouter()


def _year_bounds(year: int):
    return datetime(year, 1, 1), datetime(year + 1, 1, 1)


def _build_badges(summary: YearlySummaryOut):
    """规则生成的年度关键词，不使用 AI 编造。"""
    badges = []
    if summary.volunteer_service_count >= 5:
        badges.append(BadgeOut(label="社区热心人", description="一年完成 5 次以上志愿服务"))
    elif summary.volunteer_service_count >= 1:
        badges.append(BadgeOut(label="互助新星", description="开始用自己的时间帮助邻居"))
    if summary.volunteer_hours >= 10:
        badges.append(BadgeOut(label="金牌志愿者", description="年度志愿服务累计超过 10 小时"))
    if summary.donation_count > 0:
        badges.append(BadgeOut(label="爱心捐赠者", description="向社区公共蓄水池捐赠过时间分"))
    if summary.activity_count >= 3:
        badges.append(BadgeOut(label="活动积极分子", description="一年参加 3 场以上社区活动"))
    if summary.resource_booking_count >= 3:
        badges.append(BadgeOut(label="资源共享达人", description="一年预约共享资源 3 次以上"))
    if summary.new_friends >= 3:
        badges.append(BadgeOut(label="邻里熟人", description="一年新认识 3 位以上邻居"))
    if not badges:
        badges.append(BadgeOut(label="互助新星", description="新的一年，从一次小帮忙开始"))
    return badges[:3]


def _build_narrative(year: int, s: YearlySummaryOut) -> str:
    parts = [f"{year} 年，你在社区里赚取了 {s.earned} 时间分，支出了 {s.spent} 时间分。"]
    if s.volunteer_service_count:
        parts.append(
            f"作为志愿者完成了 {s.volunteer_service_count} 次服务，累计 {s.volunteer_hours:g} 小时，"
            f"帮助了 {s.helped_people} 位邻居。"
        )
    if s.received_service_count:
        parts.append(f"也接受了 {s.received_service_count} 次邻里帮助，感受到了社区的温暖。")
    if s.activity_count:
        parts.append(f"参加了 {s.activity_count} 场社区活动。")
    if s.resource_booking_count:
        parts.append(f"预约了 {s.resource_booking_count} 次共享资源。")
    if s.mall_order_count:
        parts.append(f"用时间分兑换了 {s.mall_order_count} 次生活物资。")
    if s.donation_points:
        parts.append(f"向互助蓄水池捐赠了 {s.donation_points} 时间分。")
    if s.new_friends:
        parts.append(f"认识了 {s.new_friends} 位新邻居。")
    if len(parts) == 1:
        return f"{year} 年，你还没有留下互助记录。新的一年，从一次小帮忙、一次活动或一次资源共享开始吧。"
    parts.append("每一分时间，都是社区互助的见证。")
    return "".join(parts)


@router.get("/reports/yearly", response_model=YearlyReportOut)
def yearly_report(year: int = Query(default=None, ge=2020, le=2100),
                  user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    """生成当前用户指定年份的互助年报（实时统计，不写报表表）"""
    now = datetime.now()
    year = year or now.year
    start, end = _year_bounds(year)
    uid = user.id

    # ---------- 时间分流水 ----------
    txs = db.query(TimeTransaction).filter(
        TimeTransaction.user_id == uid,
        TimeTransaction.created_at >= start,
        TimeTransaction.created_at < end,
    ).all()
    earned = sum(int(t.amount) for t in txs if t.amount > 0)
    spent = sum(-int(t.amount) for t in txs if t.amount < 0)
    monthly = [{"month": m, "earned": 0, "spent": 0} for m in range(1, 13)]
    for t in txs:
        slot = monthly[t.created_at.month - 1]
        if t.amount > 0:
            slot["earned"] += int(t.amount)
        else:
            slot["spent"] += -int(t.amount)

    account = db.query(TimeAccount).filter(TimeAccount.user_id == uid).first()
    balance = int(account.balance) if account else 0

    # ---------- 作为志愿者完成的服务 ----------
    vol_rows = db.query(ServiceRequest).join(
        ServiceOrder, ServiceOrder.request_id == ServiceRequest.id,
    ).filter(
        ServiceOrder.volunteer_id == uid,
        ServiceOrder.status == "accepted",
        ServiceRequest.status == "completed",
        ServiceRequest.completed_at.isnot(None),
        ServiceRequest.completed_at >= start,
        ServiceRequest.completed_at < end,
    ).all()
    volunteer_count = len(vol_rows)
    helped_people = len({r.publisher_id for r in vol_rows})
    service_minutes = 0.0
    cat_map = {}
    for r in vol_rows:
        minutes = float(r.settled_amount) if r.settled_amount is not None else float(r.estimated_hours) * 60
        service_minutes += minutes
        item = cat_map.setdefault(r.category, {"count": 0, "minutes": 0.0})
        item["count"] += 1
        item["minutes"] += minutes
    service_categories = [
        CategoryStatOut(name=name, count=v["count"], hours=round(v["minutes"] / 60, 1))
        for name, v in sorted(cat_map.items(), key=lambda kv: kv[1]["count"], reverse=True)
    ]

    # ---------- 作为老人接受的服务 ----------
    received_rows = db.query(ServiceRequest).filter(
        ServiceRequest.publisher_id == uid,
        ServiceRequest.status == "completed",
        ServiceRequest.completed_at.isnot(None),
        ServiceRequest.completed_at >= start,
        ServiceRequest.completed_at < end,
    ).all()
    received_count = len(received_rows)
    received_people = len({r.acceptor_id for r in received_rows if r.acceptor_id})

    # ---------- 社区活动 ----------
    act_rows = db.query(ActivitySignup, Activity).join(
        Activity, Activity.id == ActivitySignup.activity_id,
    ).filter(
        ActivitySignup.user_id == uid,
        Activity.status != "cancelled",
        Activity.start_time >= start,
        Activity.start_time < end,
    ).all()
    activity_count = len(act_rows)
    act_map = {}
    for _signup, activity in act_rows:
        act_map[activity.category] = act_map.get(activity.category, 0) + 1
    activity_categories = [
        CategoryStatOut(name=name, count=count)
        for name, count in sorted(act_map.items(), key=lambda kv: kv[1], reverse=True)
    ]

    # ---------- 资源、商城、捐赠、好友 ----------
    resource_booking_count = db.query(func.count(ResourceBooking.id)).filter(
        ResourceBooking.user_id == uid,
        ResourceBooking.booking_date >= start.date(),
        ResourceBooking.booking_date < end.date(),
        ResourceBooking.status != "cancelled",
    ).scalar() or 0
    mall_order_count = db.query(func.count(ExchangeOrder.id)).filter(
        ExchangeOrder.user_id == uid,
        ExchangeOrder.created_at >= start,
        ExchangeOrder.created_at < end,
        ExchangeOrder.status != "cancelled",
    ).scalar() or 0
    donation_rows = [t for t in txs if t.type == "pool_donate"]
    donation_points = sum(-int(t.amount) for t in donation_rows)
    donation_count = len(donation_rows)
    new_friends = db.query(func.count(Friendship.id)).filter(
        Friendship.user_id == uid,
        Friendship.created_at >= start,
        Friendship.created_at < end,
    ).scalar() or 0

    summary = YearlySummaryOut(
        earned=earned, spent=spent, net=earned - spent, balance=balance,
        volunteer_service_count=volunteer_count,
        volunteer_hours=round(service_minutes / 60, 1),
        helped_people=helped_people,
        received_service_count=received_count,
        received_help_people=received_people,
        activity_count=activity_count,
        resource_booking_count=int(resource_booking_count),
        mall_order_count=int(mall_order_count),
        donation_points=donation_points,
        donation_count=donation_count,
        new_friends=int(new_friends),
    )

    # ---------- 可选年份 ----------
    years = {now.year, now.year - 1, now.year - 2}
    min_tx = db.query(func.min(TimeTransaction.created_at)).filter(
        TimeTransaction.user_id == uid).scalar()
    if min_tx:
        years.add(min_tx.year)
    available_years = sorted(years, reverse=True)[:5]

    return YearlyReportOut(
        year=year,
        user_name=user.real_name,
        role=user.role,
        available_years=available_years,
        generated_at=now,
        summary=summary,
        monthly_flow=[MonthlyFlowOut(**m) for m in monthly],
        service_categories=service_categories,
        activity_categories=activity_categories,
        badges=_build_badges(summary),
        narrative=_build_narrative(year, summary),
    )

# -*- coding: utf-8 -*-
"""管理后台接口：审核管理、用户管理、数据看板（全部要求 admin 角色）"""
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from auth import require_role
from database import get_db
from models import (
    Message,
    Resource,
    ResourceBooking,
    ServiceRequest,
    TimeAccount,
    TimeTransaction,
    User,
)
from resource_categories import validate_category
from schemas import AdjustIn, AuditIn, ResourceAdminIn, ReturnReviewIn, StatusIn, UserOut

router = APIRouter(dependencies=[Depends(require_role("admin"))])


# ---------- 服务审核 ----------
@router.get("/services/pending")
def pending_services(db: Session = Depends(get_db)):
    """待审核需求列表：附带发布人当前时间分余额，供管理员判断其能否支付"""
    rows = db.query(ServiceRequest).options(
        joinedload(ServiceRequest.publisher).joinedload(User.account)
    ).filter(ServiceRequest.audit_status == 0).all()
    out = []
    for r in rows:
        pub = r.publisher
        balance = int(pub.account.balance) if pub and pub.account else 0
        hours = float(r.estimated_hours)
        need_points = int(round(hours * 60))     # 1 小时 = 60 分
        out.append({
            "id": r.id, "title": r.title, "category": r.category,
            "description": r.description,
            "publisher_id": r.publisher_id,
            "publisher_name": pub.real_name if pub else None,
            "publisher_username": pub.username if pub else None,
            "publisher_balance": balance,
            "enough_balance": balance >= need_points,
            "service_time": r.service_time, "address": r.address,
            "estimated_hours": hours, "need_points": need_points,
            "created_at": r.created_at,
        })
    return out


@router.post("/services/{req_id}/audit")
def audit_service(req_id: int, data: AuditIn, db: Session = Depends(get_db),
                  admin: User = Depends(require_role("admin"))):
    """审核服务需求：通过 / 驳回（驳回原因存入 audit_remark，发布者可见）"""
    req = db.get(ServiceRequest, req_id)
    if req is None:
        raise HTTPException(status_code=404, detail="需求不存在")
    if not data.approve and not (data.remark or "").strip():
        raise HTTPException(status_code=400, detail="驳回时必须填写原因，供发布者查看")
    req.audit_status = 1 if data.approve else 2
    req.audit_remark = (data.remark or "").strip() or ("审核通过" if data.approve else None)
    db.commit()
    return {"id": req.id, "audit_status": req.audit_status, "remark": req.audit_remark}


# ---------- 资源审核 ----------
@router.get("/resources/pending")
def pending_resources(db: Session = Depends(get_db)):
    rows = db.query(Resource).filter(Resource.audit_status == 0).all()
    return [{
        "id": r.id, "name": r.name, "category": r.category,
        "location": r.location, "price_per_slot": int(r.price_per_slot),
        "publisher_name": r.publisher.real_name if r.publisher else None,
        "created_at": r.created_at,
    } for r in rows]


@router.post("/resources/{res_id}/audit")
def audit_resource(res_id: int, data: AuditIn, db: Session = Depends(get_db)):
    r = db.get(Resource, res_id)
    if r is None:
        raise HTTPException(status_code=404, detail="资源不存在")
    r.audit_status = 1 if data.approve else 2
    db.commit()
    return {"id": r.id, "audit_status": r.audit_status, "remark": data.remark}


# ---------- 资源管理（增删改查） ----------
def _admin_resource_out(r: Resource, booking_count: int = 0) -> dict:
    return {
        "id": r.id, "name": r.name, "category": r.category,
        "description": r.description, "location": r.location,
        "price_per_slot": int(r.price_per_slot), "image": r.image,
        "status": r.status, "audit_status": r.audit_status,
        "publisher_id": r.publisher_id,
        "publisher_name": r.publisher.real_name if r.publisher else None,
        "booking_count": booking_count,
        "created_at": r.created_at,
    }


@router.get("/resources")
def list_resources_admin(keyword: str = None, category: str = None,
                         status: int = None, audit_status: int = None,
                         db: Session = Depends(get_db)):
    """资源管理列表：支持名称/分类/上下架/审核状态筛选，并返回全局统计"""
    q = db.query(Resource)
    if keyword:
        q = q.filter(Resource.name.contains(keyword))
    if category:
        q = q.filter(Resource.category == category)
    if status is not None:
        q = q.filter(Resource.status == status)
    if audit_status is not None:
        q = q.filter(Resource.audit_status == audit_status)
    rows = q.order_by(Resource.id.desc()).all()

    ids = [r.id for r in rows]
    counts = {}
    if ids:
        counts = dict(db.query(ResourceBooking.resource_id, func.count(ResourceBooking.id))
                      .filter(ResourceBooking.resource_id.in_(ids))
                      .group_by(ResourceBooking.resource_id).all())

    summary = {
        "total": db.query(func.count(Resource.id)).scalar() or 0,
        "online": db.query(func.count(Resource.id)).filter(
            Resource.status == 1, Resource.audit_status == 1).scalar() or 0,
        "pending": db.query(func.count(Resource.id)).filter(
            Resource.audit_status == 0).scalar() or 0,
        "offline": db.query(func.count(Resource.id)).filter(
            Resource.status == 0).scalar() or 0,
    }
    return {
        "total": len(rows),
        "summary": summary,
        "items": [_admin_resource_out(r, int(counts.get(r.id, 0))) for r in rows],
    }


@router.post("/resources")
def create_resource_admin(data: ResourceAdminIn, db: Session = Depends(get_db)):
    """管理员录入资源（默认直接审核通过，可立即在用户端展示）"""
    try:
        category = validate_category(data.category)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    r = Resource(
        name=data.name.strip(), category=category,
        description=(data.description or "").strip() or None,
        location=(data.location or "").strip() or None,
        image=(data.image or "").strip() or None,
        price_per_slot=data.price_per_slot,
        status=data.status, audit_status=data.audit_status,
        publisher_id=None,
    )
    db.add(r)
    db.commit()
    db.refresh(r)
    return _admin_resource_out(r)


@router.put("/resources/{res_id}")
def update_resource_admin(res_id: int, data: ResourceAdminIn, db: Session = Depends(get_db)):
    r = db.get(Resource, res_id)
    if r is None:
        raise HTTPException(status_code=404, detail="资源不存在")
    try:
        category = validate_category(data.category)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    r.name = data.name.strip()
    r.category = category
    r.description = (data.description or "").strip() or None
    r.location = (data.location or "").strip() or None
    r.image = (data.image or "").strip() or None
    r.price_per_slot = data.price_per_slot
    r.status = data.status
    r.audit_status = data.audit_status
    db.commit()
    db.refresh(r)
    cnt = db.query(func.count(ResourceBooking.id)).filter(
        ResourceBooking.resource_id == r.id).scalar() or 0
    return _admin_resource_out(r, int(cnt))


@router.delete("/resources/{res_id}")
def delete_resource_admin(res_id: int, db: Session = Depends(get_db)):
    """删除资源；已有预约记录的资源禁止删除，避免破坏历史台账"""
    r = db.get(Resource, res_id)
    if r is None:
        raise HTTPException(status_code=404, detail="资源不存在")
    cnt = db.query(func.count(ResourceBooking.id)).filter(
        ResourceBooking.resource_id == res_id).scalar() or 0
    if cnt:
        raise HTTPException(
            status_code=409,
            detail=f"该资源已有 {cnt} 条预约记录，不能删除；可将其下架以保留历史记录。",
        )
    db.delete(r)
    db.commit()
    return {"message": "资源已删除"}


# ---------- 资源归还审核 ----------
def _admin_booking_out(b: ResourceBooking) -> dict:
    end_dt = datetime.combine(b.booking_date, b.end_time)
    return {
        "id": b.id,
        "resource_id": b.resource_id,
        "resource_name": b.resource.name if b.resource else None,
        "resource_category": b.resource.category if b.resource else None,
        "user_id": b.user_id,
        "user_name": b.user.real_name if b.user else None,
        "username": b.user.username if b.user else None,
        "booking_date": b.booking_date,
        "start_time": b.start_time,
        "end_time": b.end_time,
        "cost": int(b.cost),
        "status": b.status,
        "returned_at": b.returned_at,
        "return_photo": b.return_photo,
        "return_note": b.return_note,
        "return_condition": b.return_condition,
        "return_review_note": b.return_review_note,
        "return_reviewed_at": b.return_reviewed_at,
        "overdue": b.status == "booked" and datetime.now() > end_dt,
    }


@router.get("/resource-bookings")
def list_resource_bookings(keyword: str = None, status: str = None,
                           review: str = None, db: Session = Depends(get_db)):
    """资源预约/归还记录：默认返回全部，可用 status=returned、review=pending 筛选待审核"""
    q = db.query(ResourceBooking).options(
        joinedload(ResourceBooking.resource), joinedload(ResourceBooking.user))
    if status:
        q = q.filter(ResourceBooking.status == status)
    if review == "pending":
        q = q.filter(ResourceBooking.status == "returned",
                     ResourceBooking.return_condition.is_(None))
    elif review in ("good", "damaged"):
        q = q.filter(ResourceBooking.return_condition == review)
    if keyword:
        q = q.join(Resource, ResourceBooking.resource_id == Resource.id) \
             .join(User, ResourceBooking.user_id == User.id) \
             .filter(or_(Resource.name.contains(keyword),
                         User.real_name.contains(keyword),
                         User.username.contains(keyword)))
    rows = q.order_by(ResourceBooking.id.desc()).all()
    return [_admin_booking_out(b) for b in rows]


@router.post("/resource-bookings/{booking_id}/review")
def review_resource_booking(booking_id: int, data: ReturnReviewIn,
                            admin: User = Depends(require_role("admin")),
                            db: Session = Depends(get_db)):
    """管理员审核归还：标记完好/有损坏，并可登记备注；结果通知预约人。"""
    b = db.get(ResourceBooking, booking_id)
    if b is None:
        raise HTTPException(status_code=404, detail="预约记录不存在")
    if b.status != "returned":
        raise HTTPException(status_code=409, detail="该预约尚未归还，不能审核")
    b.return_condition = data.condition
    b.return_review_note = (data.note or "").strip()[:255] or None
    b.return_reviewed_by = admin.id
    b.return_reviewed_at = datetime.now()
    label = "完好" if data.condition == "good" else "有损坏"
    note = f"，备注：{b.return_review_note}" if b.return_review_note else ""
    db.add(Message(
        from_id=admin.id, to_id=b.user_id,
        content=f"【归还审核】你归还的「{b.resource.name if b.resource else '共享资源'}」"
                f"已由社区审核为「{label}」{note}。",
        is_system=1, is_read=0,
    ))
    db.commit()
    return _admin_booking_out(b)


@router.post("/resource-bookings/check-overdue")
def check_overdue_bookings(admin: User = Depends(require_role("admin")),
                           db: Session = Depends(get_db)):
    """管理员手动触发逾期提醒扫描（演示/测试用）"""
    from routers.resources import scan_overdue_bookings
    return {"reminded": scan_overdue_bookings(db)}


# ---------- 用户管理 ----------
@router.get("/users")
def list_users(keyword: str = None, key_focus: bool = None,
               page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100),
               db: Session = Depends(get_db)):
    """用户列表（支持关键字搜索；key_focus=true 只看重点关注老人）

    重点关注老人 = 独居 + 年龄 ≥ 60 岁 + 非管理员（三个条件同时满足）。
    """
    q = db.query(User).filter(User.is_system == 0)   # 系统账号（公共蓄水池）不展示
    if keyword:
        q = q.filter(User.real_name.contains(keyword) | User.username.contains(keyword))
    if key_focus:
        q = q.filter(User.living_alone == 1, User.age >= 60, User.role != "admin")
    total = q.count()
    # 重点关注老人总数（不受当前筛选影响）
    focus_total = db.query(func.count(User.id)).filter(
        User.is_system == 0, User.living_alone == 1,
        User.age >= 60, User.role != "admin").scalar() or 0
    users = q.order_by(User.id).offset((page - 1) * size).limit(size).all()
    return {"total": total, "key_focus_total": focus_total, "items": [UserOut(
        id=u.id, username=u.username, real_name=u.real_name, phone=u.phone,
        avatar=u.avatar, role=u.role, status=u.status,
        credit_score=u.credit_score, review_count=u.review_count,
        living_alone=u.living_alone, key_focus=u.key_focus,
    ) for u in users]}


@router.put("/users/{user_id}/status")
def set_user_status(user_id: int, data: StatusIn, db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if u is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    if u.role == "admin":
        raise HTTPException(status_code=400, detail="不能禁用管理员账号")
    u.status = data.status
    db.commit()
    return {"id": u.id, "status": u.status}


@router.post("/users/{user_id}/adjust")
def adjust_balance(user_id: int, data: AdjustIn, db: Session = Depends(get_db),
                   admin: User = Depends(require_role("admin"))):
    """管理员补偿/纠错（系统故障补偿、活动奖励等），走事务 + 流水

    约束：① 必须填写原因 ② 流水中记录操作管理员，可追溯到人
    ③ 该笔记录会出现在用户自己的时间银行流水中（公开透明）
    """
    account = db.query(TimeAccount).filter(
        TimeAccount.user_id == user_id).with_for_update().first()
    if account is None:
        raise HTTPException(status_code=404, detail="用户账户不存在")
    account.balance += data.amount
    account.version += 1
    db.add(TimeTransaction(
        user_id=user_id, amount=data.amount, balance_after=account.balance,
        type="admin_adjust", ref_type="admin",
        remark=f"管理员【{admin.real_name}】操作：{data.remark}",
    ))
    db.commit()
    return {"user_id": user_id, "balance": account.balance}


# ---------- 数据看板 ----------
@router.get("/stats/overview")
def stats_overview(db: Session = Depends(get_db)):
    """看板总览：服务人次、资源使用率、时间分流通"""
    user_count = db.query(func.count(User.id)).filter(User.is_system == 0).scalar()
    service_count = db.query(func.count(ServiceRequest.id)).filter(
        ServiceRequest.audit_status == 1).scalar()
    completed_services = db.query(func.count(ServiceRequest.id)).filter(
        ServiceRequest.status == "completed").scalar()
    booking_count = db.query(func.count(ResourceBooking.id)).scalar()
    coin_issued = db.query(func.coalesce(func.sum(TimeTransaction.amount), 0)).filter(
        TimeTransaction.amount > 0).scalar()

    # 资源使用率：按资源统计已预约时段数 / 可预约时段总数
    resources = db.query(Resource).filter(Resource.status == 1, Resource.audit_status == 1).all()
    resource_usage = []
    for r in resources:
        used = db.query(func.count(ResourceBooking.id)).filter(
            ResourceBooking.resource_id == r.id,
            ResourceBooking.status.in_(["booked", "returned", "finished"])).scalar()
        total = db.query(func.count(func.distinct(ResourceBooking.booking_date))).filter(
            ResourceBooking.resource_id == r.id).scalar()
        resource_usage.append({
            "name": r.name,
            "usage_rate": round(used / max(total, 1), 2) if total else 0,
            "booking_count": used,
        })

    # 近 7 日服务趋势
    week_ago = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=6)
    trend = db.query(
        func.date_format(ServiceRequest.created_at, "%Y-%m-%d").label("d"),
        func.count(ServiceRequest.id),
    ).filter(ServiceRequest.created_at >= week_ago
    ).group_by("d").order_by("d").all()

    return {
        "user_count": user_count,
        "service_count": service_count,
        "completed_services": completed_services,
        "booking_count": booking_count,
        "coin_issued": int(coin_issued),
        "service_trend": [{"date": r[0], "count": r[1]} for r in trend],
        "resource_usage": resource_usage,
    }


@router.get("/stats/credit")
def stats_credit(db: Session = Depends(get_db)):
    """信用分统计：分数段分布 + 低信用用户名单（供管理看板预警）"""
    users = db.query(User).filter(User.role != "admin").all()
    buckets = {"4.5-5.0": 0, "4.0-4.49": 0, "3.0-3.99": 0, "2.0-2.99": 0, "2.0以下": 0, "暂无评价": 0}
    low_credit = []
    for u in users:
        if (u.review_count or 0) == 0:
            buckets["暂无评价"] += 1
            continue
        s = float(u.credit_score or 5)
        if s >= 4.5:
            buckets["4.5-5.0"] += 1
        elif s >= 4:
            buckets["4.0-4.49"] += 1
        elif s >= 3:
            buckets["3.0-3.99"] += 1
        elif s >= 2:
            buckets["2.0-2.99"] += 1
        else:
            buckets["2.0以下"] += 1
        if s < 3.0:
            low_credit.append({
                "id": u.id, "username": u.username, "real_name": u.real_name,
                "role": u.role, "credit_score": s, "review_count": u.review_count,
            })
    low_credit.sort(key=lambda x: x["credit_score"])
    return {
        "distribution": [{"range": k, "count": v} for k, v in buckets.items()],
        "low_credit_users": low_credit,
    }


@router.get("/stats/time-coin-flow")
def time_coin_flow(db: Session = Depends(get_db)):
    """时间分流入/流出统计（ECharts 双轴图数据源）"""
    rows = db.query(
        func.date_format(TimeTransaction.created_at, "%Y-%m-%d").label("d"),
        func.sum(func.if_(TimeTransaction.amount > 0, TimeTransaction.amount, 0)).label("inflow"),
        func.sum(func.if_(TimeTransaction.amount < 0, -TimeTransaction.amount, 0)).label("outflow"),
    ).group_by("d").order_by("d").all()
    return [{"date": r[0], "inflow": int(r[1]), "outflow": int(r[2])} for r in rows]

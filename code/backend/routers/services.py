# -*- coding: utf-8 -*-
"""服务互助接口：发布/列表/接单申请/选人/完成/确认结算 + 智能匹配与超时自动派单

订单状态机：
    pending(待接单) → in_progress(进行中) → confirming(待确认) → completed(已完成)
    任意状态可 → cancelled(已取消)
核心事务：老人确认完成时，向志愿者结算时间币（账户+流水，同一事务）

智能匹配（答辩算法点）：
    匹配分 = 信用分(60%) + 同类服务好评率(30%) + 近30天活跃度(10%)，满分 100。
    说明：平台不采集用户实时定位（隐私考虑），因此未使用"距离"维度，
    以"近30天完成单数"衡量志愿者近期的接单积极性。
    同一算法应用于两处：① 申请接单列表按匹配分排序；② 发布者侧"智能推荐接单人 Top5"。
超时自动派单：
    需求审核通过后 2 小时仍无人申请 → 定时任务按匹配分向 Top3 志愿者发送接单邀请。
"""
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from auth import get_current_user, require_role
from database import get_db
from models import (
    ElderVolunteerQualification, ServiceInvite, ServiceOrder, ServiceRequest,
    ServiceReview, TimeAccount, TimeTransaction, User,
)
from routers.friends import friend_ids_of, pending_pairs
from routers.volunteers import check_silver_service_rules
from schemas import AcceptIn, InviteIn, OrderOut, ServiceCreateIn, ServiceOut

router = APIRouter()
admin_router = APIRouter(dependencies=[Depends(require_role("admin"))])

# ---- 智能匹配参数 ----
NEW_VOLUNTEER_CREDIT = 4.2      # 暂无评价的新志愿者按中性信用分参与匹配（防冷启动歧视）
NEUTRAL_PRAISE = 0.8            # 无任何历史评价时的中性好评率
ACTIVITY_CAP = 5                # 近30天完成 5 单即拿满活跃度分
RECOMMEND_TOP_N = 5             # 发布者侧推荐人数
AUTO_DISPATCH_AFTER_HOURS = 2   # 审核通过后多久无人接单触发自动派单
AUTO_DISPATCH_TOP_N = 3         # 自动派单邀请人数


def _friend_ctx(db: Session, me_id: int, other_ids) -> dict:
    """当前用户与一批用户的关系：friend已好友 / requested对方已申请我 / sent我已申请对方 / none"""
    friends = friend_ids_of(db, me_id)
    pend = pending_pairs(db, me_id)
    ctx = {}
    for oid in set(other_ids):
        if oid in friends:
            ctx[oid] = "friend"
        elif pend.get(oid) == "incoming":
            ctx[oid] = "requested"
        elif pend.get(oid) == "outgoing":
            ctx[oid] = "sent"
        else:
            ctx[oid] = "none"
    return ctx


def _praise_rate(db: Session, volunteer_id: int, category: str):
    """好评率（星级 ≥4 视为好评）：优先用同类服务的评价；无同类记录退化为总体好评率

    返回 (好评率, 参与统计的评价数, 是否同类数据)
    """
    base = db.query(ServiceReview.score).join(
        ServiceRequest, ServiceReview.request_id == ServiceRequest.id).filter(
        ServiceReview.reviewed_id == volunteer_id)
    same = [s for (s,) in base.filter(ServiceRequest.category == category).all()]
    if same:
        return sum(1 for s in same if s >= 4) / len(same), len(same), True
    allrows = [s for (s,) in base.all()]
    if allrows:
        return sum(1 for s in allrows if s >= 4) / len(allrows), len(allrows), False
    return NEUTRAL_PRAISE, 0, False


def _recent_done(db: Session, volunteer_id: int) -> int:
    """近30天完成的服务单数（活跃度）"""
    since = datetime.now() - timedelta(days=30)
    return db.query(func.count(ServiceRequest.id)).filter(
        ServiceRequest.acceptor_id == volunteer_id,
        ServiceRequest.status == "completed",
        ServiceRequest.completed_at >= since).scalar() or 0


def _match_score(db: Session, v: User, category: str) -> dict:
    """加权匹配分（0-100）+ 推荐理由标签

    信用分 60% + 同类服务好评率 30% + 近30天活跃度 10%
    """
    credit = float(v.credit_score) if v.credit_score is not None else 5.0
    review_n = v.review_count or 0
    credit_eff = credit if review_n > 0 else NEW_VOLUNTEER_CREDIT
    praise, praise_n, same_cat = _praise_rate(db, v.id, category)
    done = _recent_done(db, v.id)
    activity = min(done / ACTIVITY_CAP, 1.0)
    score = round(credit_eff / 5 * 60 + praise * 30 + activity * 10, 1)

    tags = []
    if v.role == "elder":
        tags.append("银龄志愿者")
    if review_n > 0 and credit >= 4.5:
        tags.append(f"信用分 {credit:.1f}")
    if same_cat and praise >= 0.8:
        tags.append(f"同类服务好评率 {praise * 100:.0f}%")
    if done >= 2:
        tags.append(f"近30天完成 {done} 单")
    if review_n == 0:
        tags.append("新志愿者")
    if not tags:
        tags.append("综合匹配")
    return {
        "volunteer_id": v.id, "volunteer_name": v.real_name,
        "credit_score": credit, "review_count": review_n,
        "recent_done": done, "same_category": same_cat,
        "praise_rate": round(praise, 2),
        "score": score, "tags": tags,
    }


def _volunteer_pool(db: Session, req: ServiceRequest, exclude_ids=()) -> list:
    """候选服务提供者池：志愿者 + 持有效资格的银龄志愿者

    （排除系统账号、发布者本人、指定排除者）
    """
    q = db.query(User).filter(
        User.role == "volunteer", User.status == 1, User.is_system == 0,
        User.id != req.publisher_id)
    if exclude_ids:
        q = q.filter(User.id.notin_(list(exclude_ids)))
    users = q.all()

    # 已通过审核且未过期的银龄志愿者
    today = datetime.now().date()
    silver_ids = [r[0] for r in db.query(ElderVolunteerQualification.user_id).filter(
        ElderVolunteerQualification.status == "approved",
        ElderVolunteerQualification.valid_until >= today,
    ).all()]
    if silver_ids:
        sq = db.query(User).filter(
            User.id.in_(silver_ids), User.role == "elder", User.status == 1,
            User.is_system == 0, User.id != req.publisher_id)
        if exclude_ids:
            sq = sq.filter(User.id.notin_(list(exclude_ids)))
        users += sq.all()
    return users


def _silver_levels(db: Session, volunteer_ids) -> dict:
    """批量获取银龄志愿者等级 {user_id: level}（仅有效资格）"""
    if not volunteer_ids:
        return {}
    today = datetime.now().date()
    rows = db.query(ElderVolunteerQualification).filter(
        ElderVolunteerQualification.user_id.in_(list(volunteer_ids)),
        ElderVolunteerQualification.status == "approved",
        ElderVolunteerQualification.valid_until >= today,
    ).all()
    return {r.user_id: r.level for r in rows}


def _sorted_orders(req: ServiceRequest, db: Session, friend_ctx: dict = None) -> list:
    """接单申请排序：按智能匹配分降序（未在申请中的历史记录按申请时间排后）"""
    orders = list(req.orders or [])
    active, others = [], []
    cache = {}
    for o in orders:
        if o.status in ("applied", "accepted") and o.volunteer is not None:
            if o.volunteer_id not in cache:
                cache[o.volunteer_id] = _match_score(db, o.volunteer, req.category)
            active.append(o)
        else:
            others.append(o)
    active.sort(key=lambda o: cache[o.volunteer_id]["score"], reverse=True)
    others.sort(key=lambda o: o.id or 0, reverse=True)
    return active + others, cache


def _order_out(o: ServiceOrder, friend_ctx: dict, match: dict = None,
               silver_level: str = None) -> OrderOut:
    v = o.volunteer
    return OrderOut(
        id=o.id, volunteer_id=o.volunteer_id,
        volunteer_name=v.real_name if v else None,
        status=o.status, applied_at=o.applied_at,
        friend_status=(friend_ctx or {}).get(o.volunteer_id, "none"),
        volunteer_credit=float(v.credit_score) if v and v.credit_score is not None else None,
        volunteer_review_count=v.review_count if v else None,
        match_score=match["score"] if match else None,
        match_tags=match["tags"] if match else [],
        silver_level=silver_level,
    )


def _request_out(req: ServiceRequest, friend_ctx: dict = None, db: Session = None) -> ServiceOut:
    orders, match_cache = _sorted_orders(req, db, friend_ctx) if db is not None else (list(req.orders or []), {})
    silver = _silver_levels(db, [o.volunteer_id for o in orders]) if db is not None else {}
    return ServiceOut(
        id=req.id,
        publisher_id=req.publisher_id,
        publisher_name=req.publisher.real_name if req.publisher else None,
        title=req.title, description=req.description, category=req.category,
        service_time=req.service_time, address=req.address,
        estimated_hours=float(req.estimated_hours),
        audit_status=req.audit_status, audit_remark=req.audit_remark, status=req.status,
        acceptor_id=req.acceptor_id,
        acceptor_name=req.acceptor.real_name if req.acceptor else None,
        accepted_at=req.accepted_at, completed_at=req.completed_at,
        settled_amount=req.settled_amount, created_at=req.created_at,
        order_count=len(req.orders) if req.orders else 0,
        orders=[_order_out(o, friend_ctx, match_cache.get(o.volunteer_id),
                           silver.get(o.volunteer_id)) for o in orders],
    )


@router.post("/services", response_model=ServiceOut)
def create_service(data: ServiceCreateIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """发布服务需求（老人/志愿者均可发布，提交后待管理员审核）

    发布前预校验：时间分余额须 ≥ 预估时长对应的分数（1 小时 = 60 分），
    防止余额不足的用户发布无法结算的需求（结算时还会再校验一次，双重校验）。
    """
    if user.role == "admin":
        raise HTTPException(status_code=403, detail="管理员不能发布服务需求")

    account = db.query(TimeAccount).filter(TimeAccount.user_id == user.id).first()
    balance = int(account.balance) if account else 0
    need = int(round(float(data.estimated_hours) * 60))
    if balance < need:
        raise HTTPException(
            status_code=400,
            detail=f"时间分余额不足（当前 {balance} 分，本需求需 {need} 分），请先借时间分或赚取后再发布",
        )

    req = ServiceRequest(
        publisher_id=user.id, title=data.title, description=data.description,
        category=data.category, service_time=data.service_time,
        address=data.address, estimated_hours=data.estimated_hours,
        audit_status=0, status="pending",
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return _request_out(req, db=db)


@router.get("/services", response_model=list[ServiceOut])
def list_services(
    status: str = "approved",
    category: str = None,
    keyword: str = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """需求列表：默认仅展示已过审（approved）且未取消的需求"""
    q = db.query(ServiceRequest).options(
        joinedload(ServiceRequest.publisher),
        joinedload(ServiceRequest.acceptor),
        joinedload(ServiceRequest.orders).joinedload(ServiceOrder.volunteer),
    )
    if status == "approved":
        q = q.filter(ServiceRequest.audit_status == 1, ServiceRequest.status != "cancelled")
    elif status == "pending_review":
        q = q.filter(ServiceRequest.audit_status == 0)
    if category:
        q = q.filter(ServiceRequest.category == category)
    if keyword:
        q = q.filter(ServiceRequest.title.contains(keyword))
    reqs = q.order_by(ServiceRequest.created_at.desc()).all()
    return [_request_out(r, db=db) for r in reqs]


@router.get("/services/mine", response_model=list[ServiceOut])
def my_services(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """我发布的（老人视角）"""
    reqs = db.query(ServiceRequest).options(
        joinedload(ServiceRequest.publisher),
        joinedload(ServiceRequest.acceptor),
        joinedload(ServiceRequest.orders).joinedload(ServiceOrder.volunteer),
    ).filter(ServiceRequest.publisher_id == user.id).order_by(ServiceRequest.created_at.desc()).all()
    return [_request_out(r, db=db) for r in reqs]


@router.get("/services/applied", response_model=list[ServiceOut])
def applied_services(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """我申请接单的（志愿者视角）"""
    order_ids = db.query(ServiceOrder.request_id).filter(ServiceOrder.volunteer_id == user.id)
    reqs = db.query(ServiceRequest).options(
        joinedload(ServiceRequest.publisher),
        joinedload(ServiceRequest.acceptor),
        joinedload(ServiceRequest.orders).joinedload(ServiceOrder.volunteer),
    ).filter(ServiceRequest.id.in_(order_ids)).all()
    return [_request_out(r, db=db) for r in reqs]


# ---------------- 智能匹配：推荐与邀请 ----------------
def _invite_out(iv: ServiceInvite) -> dict:
    req = iv.request
    return {
        "id": iv.id,
        "request_id": iv.request_id,
        "volunteer_id": iv.volunteer_id,
        "source": iv.source,
        "source_text": "发布者邀请" if iv.source == "manual" else "系统智能派单",
        "match_score": float(iv.match_score) if iv.match_score is not None else None,
        "reason": iv.reason,
        "status": iv.status,
        "created_at": iv.created_at,
        "handled_at": iv.handled_at,
        "title": req.title if req else None,
        "category": req.category if req else None,
        "address": req.address if req else None,
        "service_time": req.service_time if req else None,
        "estimated_hours": float(req.estimated_hours) if req else None,
        "publisher_name": req.publisher.real_name if req and req.publisher else None,
    }


@router.get("/services/invites/mine")
def my_invites(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """我的接单邀请（志愿者视角）：发布者邀请 + 系统超时派单，待处理在前"""
    rows = db.query(ServiceInvite).options(
        joinedload(ServiceInvite.request).joinedload(ServiceRequest.publisher),
    ).filter(ServiceInvite.volunteer_id == user.id).order_by(ServiceInvite.id.desc()).limit(50).all()
    items = [_invite_out(iv) for iv in rows]
    items.sort(key=lambda x: (x["status"] != "pending", -x["id"]))
    return items


@router.post("/services/invites/{invite_id}/accept")
def accept_invite(invite_id: int, user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    """接受接单邀请 → 自动转为正式接单申请（等待发布者选定）"""
    iv = db.get(ServiceInvite, invite_id)
    if iv is None:
        raise HTTPException(status_code=404, detail="邀请不存在")
    if iv.volunteer_id != user.id:
        raise HTTPException(status_code=403, detail="只能处理自己的邀请")
    if iv.status != "pending":
        raise HTTPException(status_code=409, detail="该邀请已处理或已失效")
    req = db.get(ServiceRequest, iv.request_id)
    if req is None or req.audit_status != 1 or req.status != "pending":
        iv.status = "expired"
        iv.handled_at = datetime.now()
        db.commit()
        raise HTTPException(status_code=409, detail="该需求已被承接、取消或未通过审核")

    exists = db.query(ServiceOrder).filter(
        ServiceOrder.request_id == req.id, ServiceOrder.volunteer_id == user.id).first()
    if exists is None:
        db.add(ServiceOrder(request_id=req.id, volunteer_id=user.id, status="applied"))
    iv.status = "accepted"
    iv.handled_at = datetime.now()
    db.commit()
    return {"invite_id": iv.id, "request_id": req.id,
            "message": "已接受邀请，正在等待发布者选定"}


@router.post("/services/invites/{invite_id}/ignore")
def ignore_invite(invite_id: int, user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    """忽略接单邀请（不影响后续手动申请）"""
    iv = db.get(ServiceInvite, invite_id)
    if iv is None:
        raise HTTPException(status_code=404, detail="邀请不存在")
    if iv.volunteer_id != user.id:
        raise HTTPException(status_code=403, detail="只能处理自己的邀请")
    if iv.status != "pending":
        raise HTTPException(status_code=409, detail="该邀请已处理")
    iv.status = "ignored"
    iv.handled_at = datetime.now()
    db.commit()
    return {"invite_id": iv.id, "status": iv.status}


@router.get("/services/{req_id}/recommend")
def recommend_volunteers(req_id: int, user: User = Depends(get_current_user),
                         db: Session = Depends(get_db)):
    """发布者视角：智能推荐接单人 Top5（仅自己发布、待接单且已过审的需求）

    匹配分 = 信用分 60% + 同类服务好评率 30% + 近30天活跃度 10%
    """
    req = db.query(ServiceRequest).filter(ServiceRequest.id == req_id).first()
    if req is None:
        raise HTTPException(status_code=404, detail="需求不存在")
    if req.publisher_id != user.id:
        raise HTTPException(status_code=403, detail="只有发布者可以查看推荐接单人")
    if req.audit_status != 1 or req.status != "pending":
        return {"items": [], "message": "需求不在待接单状态，无需推荐"}

    applied_ids = {r[0] for r in db.query(ServiceOrder.volunteer_id).filter(
        ServiceOrder.request_id == req_id).all()}
    invited_ids = {r[0] for r in db.query(ServiceInvite.volunteer_id).filter(
        ServiceInvite.request_id == req_id, ServiceInvite.status == "pending").all()}
    pool = _volunteer_pool(db, req, exclude_ids=applied_ids | invited_ids)
    scored = [_match_score(db, v, req.category) for v in pool]
    scored.sort(key=lambda x: x["score"], reverse=True)
    return {
        "items": scored[:RECOMMEND_TOP_N],
        "applied_count": len(applied_ids),
        "total_volunteers": len(pool),
        "message": "已按信用分、同类服务好评率、近期活跃度综合排序",
    }


@router.post("/services/{req_id}/invite")
def invite_volunteer(req_id: int, data: InviteIn, user: User = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    """发布者手动邀请某位志愿者接单（对方在「接单邀请」中接受后自动申请）"""
    req = db.get(ServiceRequest, req_id)
    if req is None:
        raise HTTPException(status_code=404, detail="需求不存在")
    if req.publisher_id != user.id:
        raise HTTPException(status_code=403, detail="只有发布者可以邀请接单人")
    if req.audit_status != 1 or req.status != "pending":
        raise HTTPException(status_code=409, detail="需求不在待接单状态")
    target = db.get(User, data.volunteer_id)
    if target is None or target.role != "volunteer" or target.is_system or target.status != 1:
        raise HTTPException(status_code=404, detail="该志愿者不存在或不可邀请")
    if target.id == user.id:
        raise HTTPException(status_code=400, detail="不能邀请自己")

    exists = db.query(ServiceInvite).filter(
        ServiceInvite.request_id == req_id,
        ServiceInvite.volunteer_id == target.id).first()
    if exists:
        raise HTTPException(status_code=409, detail="已邀请过该志愿者，请勿重复邀请")

    m = _match_score(db, target, req.category)
    iv = ServiceInvite(request_id=req_id, volunteer_id=target.id, source="manual",
                       match_score=m["score"], reason=" · ".join(m["tags"]))
    db.add(iv)
    db.commit()
    db.refresh(iv)
    return {"invite_id": iv.id, "message": f"已向 {target.real_name} 发送接单邀请，TA 在接受后即可接单"}


def dispatch_stale_requests(db: Session, after_hours: float = None,
                            only_request_id: int = None) -> list:
    """超时自动派单：审核通过后超过 N 小时仍无人申请的需求，按匹配分向 Top3 志愿者发邀请

    由 APScheduler 定时调用（每 30 分钟一次），也可由管理员手动触发（答辩演示：
    指定 request_id 可对某个需求立即派单，不受时间阈值限制）。
    """
    hours = AUTO_DISPATCH_AFTER_HOURS if after_hours is None else after_hours
    deadline = datetime.now() - timedelta(hours=hours)
    q = db.query(ServiceRequest).filter(
        ServiceRequest.audit_status == 1,
        ServiceRequest.status == "pending",
    )
    if only_request_id is not None:
        q = q.filter(ServiceRequest.id == only_request_id)
    else:
        q = q.filter(ServiceRequest.created_at <= deadline)
    reqs = q.all()
    created = []
    for req in reqs:
        has_order = db.query(ServiceOrder).filter(
            ServiceOrder.request_id == req.id).first()
        if has_order:
            continue    # 已有人申请，无需派单
        already = {r[0] for r in db.query(ServiceInvite.volunteer_id).filter(
            ServiceInvite.request_id == req.id).all()}
        pool = _volunteer_pool(db, req, exclude_ids=already)
        scored = [_match_score(db, v, req.category) for v in pool]
        scored.sort(key=lambda x: x["score"], reverse=True)
        for m in scored[:AUTO_DISPATCH_TOP_N]:
            iv = ServiceInvite(request_id=req.id, volunteer_id=m["volunteer_id"],
                               source="auto", match_score=m["score"],
                               reason=" · ".join(m["tags"]))
            db.add(iv)
            created.append({"request_id": req.id, "title": req.title,
                            "volunteer_id": m["volunteer_id"],
                            "volunteer_name": m["volunteer_name"],
                            "score": m["score"], "reason": " · ".join(m["tags"])})
    if created:
        db.commit()
    return created


@admin_router.post("/services/dispatch")
def manual_dispatch(request_id: int = None, hours: float = None,
                    db: Session = Depends(get_db)):
    """手动触发一次自动派单（答辩演示用：不必等定时任务；

    request_id 指定需求可立即派单，hours 可覆盖"超时"阈值）
    """
    created = dispatch_stale_requests(db, after_hours=hours, only_request_id=request_id)
    return {"created": len(created), "invites": created}


@router.get("/services/{req_id}", response_model=ServiceOut)
def get_service(req_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    req = db.query(ServiceRequest).options(
        joinedload(ServiceRequest.publisher),
        joinedload(ServiceRequest.acceptor),
        joinedload(ServiceRequest.orders).joinedload(ServiceOrder.volunteer),
    ).filter(ServiceRequest.id == req_id).first()
    if req is None:
        raise HTTPException(status_code=404, detail="需求不存在")
    ctx = _friend_ctx(db, user.id, [o.volunteer_id for o in req.orders]) if req.orders else None
    return _request_out(req, ctx, db=db)


@router.post("/services/{req_id}/apply", response_model=OrderOut)
def apply_service(req_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """志愿者申请接单（自己不能接自己的单，一个需求只能申请一次）"""
    req = db.get(ServiceRequest, req_id)
    if req is None:
        raise HTTPException(status_code=404, detail="需求不存在")
    if req.publisher_id == user.id:
        raise HTTPException(status_code=400, detail="不能接自己发布的需求")
    if user.role == "admin":
        raise HTTPException(status_code=403, detail="管理员不能申请接单")
    # 老人接单需要「银龄志愿者资格」并通过分级授权校验
    if user.role == "elder":
        ok, reason = check_silver_service_rules(db, user, req)
        if not ok:
            raise HTTPException(status_code=403, detail=reason)
    if req.audit_status != 1 or req.status != "pending":
        raise HTTPException(status_code=409, detail="该需求当前不可接单")
    exists = db.query(ServiceOrder).filter(
        ServiceOrder.request_id == req_id, ServiceOrder.volunteer_id == user.id).first()
    if exists:
        raise HTTPException(status_code=409, detail="您已申请过该需求")
    order = ServiceOrder(request_id=req_id, volunteer_id=user.id, status="applied")
    db.add(order)
    db.commit()
    db.refresh(order)
    return OrderOut(id=order.id, volunteer_id=order.volunteer_id,
                    volunteer_name=user.real_name, status=order.status, applied_at=order.applied_at)


@router.post("/services/{req_id}/accept", response_model=ServiceOut)
def accept_service(req_id: int, data: AcceptIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """发布者从申请人中选定志愿者：该申请转 accepted，其余自动 rejected，需求进入进行中"""
    req = db.query(ServiceRequest).options(
        joinedload(ServiceRequest.publisher),
        joinedload(ServiceRequest.acceptor),
        joinedload(ServiceRequest.orders).joinedload(ServiceOrder.volunteer),
    ).filter(ServiceRequest.id == req_id).first()
    if req is None:
        raise HTTPException(status_code=404, detail="需求不存在")
    if req.publisher_id != user.id:
        raise HTTPException(status_code=403, detail="只有发布者可以选定志愿者")
    if req.status != "pending" or req.audit_status != 1:
        raise HTTPException(status_code=409, detail="需求当前状态不可选人")
    order = db.query(ServiceOrder).filter(
        ServiceOrder.request_id == req_id, ServiceOrder.volunteer_id == data.volunteer_id).first()
    if order is None:
        raise HTTPException(status_code=404, detail="该志愿者未申请此需求")
    order.status = "accepted"
    order.accepted_at = datetime.now()
    # 其余申请自动拒绝
    db.query(ServiceOrder).filter(
        ServiceOrder.request_id == req_id, ServiceOrder.status == "applied").update(
        {"status": "rejected"})
    # 该需求的待处理邀请全部失效（需求已被承接）
    db.query(ServiceInvite).filter(
        ServiceInvite.request_id == req_id, ServiceInvite.status == "pending").update(
        {"status": "expired", "handled_at": datetime.now()})
    req.status = "in_progress"
    req.acceptor_id = data.volunteer_id
    req.accepted_at = datetime.now()
    db.commit()
    db.refresh(req)
    # 附上与所选志愿者的好友状态，供前端决定"是否通过好友申请 → 进入聊天"
    ctx = _friend_ctx(db, user.id, [data.volunteer_id])
    return _request_out(req, ctx, db=db)


@router.post("/services/{req_id}/complete", response_model=ServiceOut)
def complete_service(req_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """接单志愿者标记服务完成 → confirming（待老人确认）"""
    req = db.get(ServiceRequest, req_id)
    if req is None:
        raise HTTPException(status_code=404, detail="需求不存在")
    if req.acceptor_id != user.id:
        raise HTTPException(status_code=403, detail="只有承接志愿者可以标记完成")
    if req.status != "in_progress":
        raise HTTPException(status_code=409, detail="当前状态不可操作")
    req.status = "confirming"
    db.commit()
    db.refresh(req)
    return _request_out(req, db=db)


@router.post("/services/{req_id}/confirm", response_model=ServiceOut)
def confirm_service(req_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """老人确认完成 → 核心结算事务（真实转账）：
    1. 行级锁锁定需求行，校验状态防重复结算
    2. 按 user_id 升序行级锁锁定「发布者 + 志愿者」双方账户（防死锁）
    3. 校验发布者余额足够支付（防止 0 币结算）
    4. 发布者扣币 + 志愿者收币 + 写入双方流水，同一事务提交
    """
    req = db.query(ServiceRequest).filter(ServiceRequest.id == req_id).with_for_update().first()
    if req is None:
        raise HTTPException(status_code=404, detail="需求不存在")
    if req.publisher_id != user.id:
        raise HTTPException(status_code=403, detail="只有发布者可以确认完成")
    if req.status != "confirming":
        raise HTTPException(status_code=409, detail="当前状态不可确认，或已完成结算")

    # 结算金额 = 预估时长 × 60（整数时间分），规则：1 小时 = 60 分
    amount = int(round(float(req.estimated_hours) * 60))

    # 行级锁：按 user_id 升序锁定双方账户，避免并发结算死锁
    ids = sorted([req.publisher_id, req.acceptor_id])
    locked = db.query(TimeAccount).filter(
        TimeAccount.user_id.in_(ids)).order_by(TimeAccount.user_id).with_for_update().all()
    acc_map = {a.user_id: a for a in locked}
    payer, payee = acc_map.get(req.publisher_id), acc_map.get(req.acceptor_id)
    if payer is None or payee is None:
        raise HTTPException(status_code=500, detail="时间分账户异常")

    # 结算校验：发布者余额必须足够支付本次服务（与发布时校验构成双重校验）
    if payer.balance < amount:
        raise HTTPException(
            status_code=400,
            detail=f"时间分余额不足（当前 {payer.balance} 分，本次需支付 {amount} 分），请先借时间分或赚取后再确认",
        )

    # 真实转账：发布者 → 志愿者（双边流水 + 余额快照，同一事务提交）
    payer.balance = payer.balance - amount
    payer.version += 1
    payee.balance = payee.balance + amount
    payee.version += 1

    db.add(TimeTransaction(
        user_id=req.publisher_id, amount=-amount, balance_after=payer.balance,
        type="spend_service", ref_type="service", ref_id=req.id,
        remark=f"服务支出：{req.title}",
    ))
    db.add(TimeTransaction(
        user_id=req.acceptor_id, amount=amount, balance_after=payee.balance,
        type="earn_service", ref_type="service", ref_id=req.id,
        remark=f"服务所得：{req.title}",
    ))
    req.status = "completed"
    req.settled_amount = amount
    req.completed_at = datetime.now()
    db.commit()
    db.refresh(req)
    return _request_out(req, db=db)


@router.post("/services/{req_id}/cancel", response_model=ServiceOut)
def cancel_service(req_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """取消需求（发布者本人或管理员）"""
    req = db.get(ServiceRequest, req_id)
    if req is None:
        raise HTTPException(status_code=404, detail="需求不存在")
    if req.publisher_id != user.id and user.role != "admin":
        raise HTTPException(status_code=403, detail="无权取消该需求")
    if req.status in ("completed", "cancelled"):
        raise HTTPException(status_code=409, detail="当前状态不可取消")
    req.status = "cancelled"
    # 该需求的待处理邀请全部失效
    db.query(ServiceInvite).filter(
        ServiceInvite.request_id == req_id, ServiceInvite.status == "pending").update(
        {"status": "expired", "handled_at": datetime.now()})
    db.commit()
    db.refresh(req)
    return _request_out(req, db=db)


@router.get("/services/categories", response_model=list[str])
def list_categories(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """服务分类统计（下拉框数据源）"""
    rows = db.query(ServiceRequest.category, func.count(ServiceRequest.id)).group_by(
        ServiceRequest.category).all()
    return [r[0] for r in rows]

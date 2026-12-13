# -*- coding: utf-8 -*-
"""服务评价与信用分接口

信用分算法（论文可写：基于时间衰减的加权评分）：
    信用分 = Σ(星级 × 权重) / Σ(权重)
    权重 w = 0.5 ^ (距今天数 / 半衰期)，半衰期取 30 天
即越近的评价权重越高（30 天内权重最高，半年前的旧评价衰减到 1/8），
信用分反映的是"最近的服务口碑"，而非历史平均。

规则：
- 只有状态为「已完成」的服务才能评价，完成后 7 天内有效；
- 服务双方互评（老人评志愿者 / 志愿者评老人），每条服务每人限评一次（唯一索引兜底）。
"""
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from auth import get_current_user
from database import get_db
from models import ServiceRequest, ServiceReview, User
from schemas import ReviewIn

router = APIRouter()

REVIEW_WINDOW_DAYS = 7      # 服务完成后可评价的天数
HALF_LIFE_DAYS = 30         # 信用分时间衰减半衰期（天）

# 预设评价标签（前端按被评价人角色选择对应标签组，减少老人打字）
TAGS = {
    "volunteer": ["守时", "耐心", "沟通好", "服务专业", "热心周到"],
    "elder": ["守约", "沟通顺畅", "态度友善", "配合服务"],
}


def recalc_credit(db: Session, user_id: int) -> float:
    """重算并更新某用户的信用分（时间衰减加权平均）"""
    reviews = db.query(ServiceReview).filter(ServiceReview.reviewed_id == user_id).all()
    now = datetime.now()
    num = den = 0.0
    for r in reviews:
        days = max((now - r.created_at).days, 0)
        weight = 0.5 ** (days / HALF_LIFE_DAYS)
        num += float(r.score) * weight
        den += weight
    score = round(num / den, 2) if den > 0 else 5.0
    user = db.get(User, user_id)
    if user is not None:
        user.credit_score = score
        user.review_count = len(reviews)
    return score


def _review_out(r: ServiceReview) -> dict:
    return {
        "id": r.id,
        "request_id": r.request_id,
        "reviewer_id": r.reviewer_id,
        "reviewer_name": r.reviewer.real_name if r.reviewer else None,
        "reviewed_id": r.reviewed_id,
        "reviewed_name": r.reviewed.real_name if r.reviewed else None,
        "score": r.score,
        "tags": [t for t in (r.tags or "").split(",") if t],
        "content": r.content,
        "created_at": r.created_at,
    }


@router.post("/reviews")
def create_review(data: ReviewIn, user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    """提交评价（自动判定被评价人为服务另一方），并重算对方信用分"""
    req = db.get(ServiceRequest, data.request_id)
    if req is None:
        raise HTTPException(status_code=404, detail="服务需求不存在")
    if req.status != "completed":
        raise HTTPException(status_code=400, detail="服务完成结算后才能评价")

    # 判定被评价人：发布者 ↔ 接单志愿者
    if user.id == req.publisher_id:
        reviewed_id = req.acceptor_id
    elif user.id == req.acceptor_id:
        reviewed_id = req.publisher_id
    else:
        raise HTTPException(status_code=403, detail="只有服务的双方可以互相评价")
    if reviewed_id is None:
        raise HTTPException(status_code=400, detail="该服务没有可评价的对方")

    # 评价有效期
    if req.completed_at and datetime.now() > req.completed_at + timedelta(days=REVIEW_WINDOW_DAYS):
        raise HTTPException(status_code=400, detail=f"评价有效期（服务完成后 {REVIEW_WINDOW_DAYS} 天）已过")

    # 防重复（唯一索引兜底）
    exists = db.query(ServiceReview).filter(
        ServiceReview.request_id == req.id, ServiceReview.reviewer_id == user.id).first()
    if exists:
        raise HTTPException(status_code=409, detail="你已评价过本次服务")

    review = ServiceReview(
        request_id=req.id, reviewer_id=user.id, reviewed_id=reviewed_id,
        score=data.score,
        tags=",".join(t.strip() for t in (data.tags or []) if t.strip()) or None,
        content=(data.content or "").strip() or None,
    )
    db.add(review)
    db.flush()
    score = recalc_credit(db, reviewed_id)   # 评价后实时重算信用分
    db.commit()
    db.refresh(review)
    out = _review_out(review)
    out["reviewed_credit_score"] = score
    return out


@router.get("/reviews/request/{request_id}")
def request_reviews(request_id: int, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    """某服务的评价情况 + 当前用户能否评价"""
    req = db.get(ServiceRequest, request_id)
    if req is None:
        raise HTTPException(status_code=404, detail="服务需求不存在")

    rows = db.query(ServiceReview).options(
        joinedload(ServiceReview.reviewer)).filter(
        ServiceReview.request_id == request_id).order_by(ServiceReview.id).all()
    mine = next((r for r in rows if r.reviewer_id == user.id), None)

    can_review, reason, target_role = False, "", None
    if user.id == req.publisher_id and req.acceptor_id:
        target_id, target_role = req.acceptor_id, "volunteer"
    elif user.id == req.acceptor_id:
        target_id, target_role = req.publisher_id, "elder"
    if target_role:
        if req.status != "completed":
            reason = "服务完成结算后才能评价"
        elif mine:
            reason = "你已评价过本次服务"
        elif req.completed_at and datetime.now() > req.completed_at + timedelta(days=REVIEW_WINDOW_DAYS):
            reason = "评价有效期已过"
        else:
            can_review = True
            if req.completed_at:
                reason = (req.completed_at + timedelta(days=REVIEW_WINDOW_DAYS)).strftime("%Y-%m-%d %H:%M") + " 前可评价"

    return {
        "reviews": [_review_out(r) for r in rows],
        "my_review": _review_out(mine) if mine else None,
        "can_review": can_review,
        "reason": reason,
        "target_role": target_role,     # 我要评价的人的角色（决定展示哪组标签）
        "tags": TAGS,
    }


@router.get("/reviews/user/{user_id}")
def user_reviews(user_id: int, page: int = Query(1, ge=1), size: int = Query(10, ge=1, le=50),
                 db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    """某用户收到的评价（含信用分与星级分布）"""
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    q = db.query(ServiceReview).options(joinedload(ServiceReview.reviewer)).filter(
        ServiceReview.reviewed_id == user_id)
    total = q.count()
    rows = q.order_by(ServiceReview.id.desc()).offset((page - 1) * size).limit(size).all()

    distribution = {5: 0, 4: 0, 3: 0, 2: 0, 1: 0}
    for (s,) in db.query(ServiceReview.score).filter(ServiceReview.reviewed_id == user_id).all():
        distribution[s] = distribution.get(s, 0) + 1

    return {
        "user_id": user_id,
        "real_name": target.real_name,
        "role": target.role,
        "credit_score": float(target.credit_score or 5),
        "review_count": target.review_count or 0,
        "distribution": distribution,
        "total": total,
        "items": [_review_out(r) for r in rows],
    }

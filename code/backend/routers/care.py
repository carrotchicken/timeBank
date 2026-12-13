# -*- coding: utf-8 -*-
"""独居老人安全预警接口：一键报平安打卡 + 超时未打卡自动预警 + 关怀台账

业务流程：
    老人开启「关怀打卡」（可设置连续几天未打卡触发预警）
      → 每天点一次「今日平安」大按钮（无需打字）
      → 定时任务（APScheduler 每天 9:00）扫描：连续未打卡达到阈值 → 生成预警
      → 管理员在「关怀预警」页看到预警名单 → 线下电话/上门关怀 → 填写关怀记录 → 标记已关怀

设计说明：
- 同一老人同一时段只保留一条「待处理」预警，避免重复堆积；
- 提供管理员手动触发扫描的接口（/admin/care/check），方便答辩现场即时演示预警效果。
"""
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from auth import get_current_user, require_role
from database import get_db
from models import CareWarning, ElderCareSetting, User
from schemas import CareHandleIn, CareSettingsIn

router = APIRouter()
admin_router = APIRouter(dependencies=[Depends(require_role("admin"))])


def _get_or_create(db: Session, user_id: int) -> ElderCareSetting:
    s = db.query(ElderCareSetting).filter(ElderCareSetting.user_id == user_id).first()
    if s is None:
        s = ElderCareSetting(user_id=user_id, enabled=0, warn_days=2)
        db.add(s)
        db.flush()
    return s


def _silent_days(s: ElderCareSetting) -> int:
    """已静默天数（按自然日计算）"""
    base = s.last_checkin_at or s.created_at or datetime.now()
    return max((date.today() - base.date()).days, 0)


def _status_out(s: ElderCareSetting) -> dict:
    silent = _silent_days(s)
    checked_today = bool(s.last_checkin_at and s.last_checkin_at.date() == date.today())
    return {
        "enabled": bool(s.enabled),
        "warn_days": s.warn_days,
        "checked_today": checked_today,
        "checkin_streak": s.checkin_streak or 0,
        "total_checkins": s.total_checkins or 0,
        "last_checkin_at": s.last_checkin_at,
        "silent_days": silent,
        "at_risk": bool(s.enabled) and silent >= (s.warn_days or 2),
    }


def scan_care_warnings(db: Session) -> list:
    """扫描开启关怀打卡的用户：连续未打卡达到阈值即生成预警

    规则：一次"静默期"（从上一次打卡到下一次打卡之间）只预警一次，
    无论预警是否已处理，都不会重复上报同一次未打卡，避免预警堆积。
    """
    now = datetime.now()
    created = []
    for s in db.query(ElderCareSetting).filter(ElderCareSetting.enabled == 1).all():
        silent = _silent_days(s)
        if silent < (s.warn_days or 2):
            continue
        # 本次静默期内是否已经预警过（含已处理的）
        base = s.last_checkin_at or s.created_at
        last_warn = db.query(CareWarning).filter(
            CareWarning.user_id == s.user_id).order_by(CareWarning.id.desc()).first()
        if last_warn and base and last_warn.warn_time >= base:
            continue
        w = CareWarning(user_id=s.user_id, warn_time=now, silent_days=silent)
        db.add(w)
        created.append(w)
    if created:
        db.commit()
        for w in created:
            db.refresh(w)
    return created


# ---------------- 用户端 ----------------
@router.get("/care/status")
def care_status(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """我的关怀打卡状态"""
    s = _get_or_create(db, user.id)
    db.commit()
    return _status_out(s)


@router.post("/care/checkin")
def care_checkin(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """一键报平安（每天一次，连续打卡天数自动累计）"""
    s = _get_or_create(db, user.id)
    today = date.today()
    if s.last_checkin_at and s.last_checkin_at.date() == today:
        return {"ok": False, "message": "今天已经报过平安啦", **_status_out(s)}

    yesterday = today - timedelta(days=1)
    if s.last_checkin_at and s.last_checkin_at.date() == yesterday:
        s.checkin_streak = (s.checkin_streak or 0) + 1
    else:
        s.checkin_streak = 1
    s.last_checkin_at = datetime.now()
    s.total_checkins = (s.total_checkins or 0) + 1
    db.commit()
    db.refresh(s)
    return {"ok": True, "message": "已报平安，社区会持续关注您", **_status_out(s)}


@router.post("/care/settings")
def care_settings(data: CareSettingsIn, user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    """开启 / 关闭关怀打卡，并设置预警阈值（连续几天未打卡触发预警）"""
    s = _get_or_create(db, user.id)
    s.enabled = 1 if data.enabled else 0
    s.warn_days = data.warn_days
    # 说明：刚开启且从未打卡时，静默天数以「开启时间」(created_at) 为基准计算，
    # 因此不会立刻触发预警，也不会占用今天的打卡机会
    db.commit()
    db.refresh(s)
    return _status_out(s)


# ---------------- 管理端 ----------------
@admin_router.get("/care/warnings")
def list_warnings(status: str = None, db: Session = Depends(get_db)):
    """预警列表（默认待处理在前）"""
    q = db.query(CareWarning).options(
        joinedload(CareWarning.user), joinedload(CareWarning.handler))
    if status:
        q = q.filter(CareWarning.status == status)
    rows = q.order_by(CareWarning.status.asc(), CareWarning.id.desc()).all()
    return [{
        "id": w.id,
        "user_id": w.user_id,
        "user_name": w.user.real_name if w.user else None,
        "username": w.user.username if w.user else None,
        "phone": w.user.phone if w.user else None,
        "silent_days": w.silent_days,
        "warn_time": w.warn_time,
        "status": w.status,
        "handle_note": w.handle_note,
        "handler_name": w.handler.real_name if w.handler else None,
        "handled_at": w.handled_at,
        "living_alone": bool(w.user.living_alone) if w.user else False,
        "key_focus": w.user.key_focus if w.user else False,
    } for w in rows]


@admin_router.post("/care/warnings/{warn_id}/handle")
def handle_warning(warn_id: int, data: CareHandleIn,
                   admin: User = Depends(require_role("admin")),
                   db: Session = Depends(get_db)):
    """填写关怀记录并标记已处理（线下电话/上门关怀后登记）"""
    w = db.get(CareWarning, warn_id)
    if w is None:
        raise HTTPException(status_code=404, detail="预警记录不存在")
    if w.status == "handled":
        raise HTTPException(status_code=409, detail="该预警已处理")
    w.status = "handled"
    w.handler_id = admin.id
    w.handle_note = data.note.strip()
    w.handled_at = datetime.now()
    db.commit()
    return {"id": w.id, "status": w.status, "handle_note": w.handle_note}


@admin_router.post("/care/check")
def manual_scan(db: Session = Depends(get_db)):
    """手动触发一次扫描（答辩演示用：不必等定时任务）"""
    created = scan_care_warnings(db)
    return {
        "created": len(created),
        "users": [{"user_id": w.user_id, "silent_days": w.silent_days} for w in created],
    }


@admin_router.post("/care/simulate/{user_id}")
def simulate_silence(user_id: int, days: int = 3, db: Session = Depends(get_db)):
    """【演示用】把某位老人的最后打卡时间回拨 N 天，便于现场演示预警效果
    （真实场景由每天 09:00 的定时任务自动扫描，无需此接口）"""
    s = db.query(ElderCareSetting).filter(ElderCareSetting.user_id == user_id).first()
    if s is None:
        raise HTTPException(status_code=404, detail="该用户未开启关怀打卡")
    s.last_checkin_at = datetime.now() - timedelta(days=max(days, 1))
    db.commit()
    db.refresh(s)
    return {"user_id": user_id, "last_checkin_at": s.last_checkin_at, "silent_days": _silent_days(s)}


@admin_router.get("/care/elders")
def care_elders(db: Session = Depends(get_db)):
    """所有开启关怀打卡的用户及其打卡情况"""
    rows = db.query(ElderCareSetting).options(
        joinedload(ElderCareSetting.user)).filter(
        ElderCareSetting.enabled == 1).all()
    out = []
    for s in rows:
        out.append({
            "user_id": s.user_id,
            "real_name": s.user.real_name if s.user else None,
            "username": s.user.username if s.user else None,
            "phone": s.user.phone if s.user else None,
            "last_checkin_at": s.last_checkin_at,
            "silent_days": _silent_days(s),
            "warn_days": s.warn_days,
            "checkin_streak": s.checkin_streak,
            "total_checkins": s.total_checkins,
            "at_risk": _silent_days(s) >= (s.warn_days or 2),
            "living_alone": bool(s.user.living_alone) if s.user else False,
            "key_focus": s.user.key_focus if s.user else False,
        })
    out.sort(key=lambda x: x["silent_days"], reverse=True)
    return out

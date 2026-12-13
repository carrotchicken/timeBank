# -*- coding: utf-8 -*-
"""紧急呼救接口：一键呼救（WebSocket 实时推送）→ 在线志愿者响应 → 管理员处置

业务流程：
    老人完善紧急信息（住址/紧急联系人/病史）
      → 任意页面一键呼救（触发瞬间对紧急信息做快照，保证信息可追溯）
      → WebSocket 实时推送给在线的管理员与志愿者
      → 志愿者点击「响应救助」（行级锁保证只有第一个响应者生效）
      → 管理员线下处置后填写处置记录，可从公共蓄水池向响应者发放救助补助

安全设计：
- 同一老人同时只允许一条进行中的呼救（防误触刷屏）；
- 响应用 SELECT ... FOR UPDATE 行级锁 + 状态机校验，并发下只有一人能响应成功；
- 补助发放复用蓄水池标准双边转账（同一事务，可追溯）。
"""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from auth import get_current_user, require_role
from database import get_db
from models import EmergencyCall, User
from routers.pool import _pool_user, _transfer
from schemas import EmergencyCallIn, EmergencyHandleIn, EmergencyInfoIn
from ws import push

router = APIRouter()
admin_router = APIRouter(dependencies=[Depends(require_role("admin"))])

# 呼救状态机：triggered待响应 → responding已响应 → handled已处置；任意状态可 → cancelled已取消
ACTIVE_STATUS = ("triggered", "responding")


def _call_out(c: EmergencyCall) -> dict:
    return {
        "id": c.id,
        "elder_id": c.elder_id,
        "elder_name": c.elder.real_name if c.elder else None,
        "elder_phone": c.contact_phone,
        "reason": c.reason,
        "address": c.address,
        "emergency_contact": c.emergency_contact,
        "medical_note": c.medical_note,
        "status": c.status,
        "responder_id": c.responder_id,
        "responder_name": c.responder.real_name if c.responder else None,
        "responded_at": c.responded_at,
        "handler_name": c.handler.real_name if c.handler else None,
        "handle_note": c.handle_note,
        "reward_amount": int(c.reward_amount) if c.reward_amount is not None else None,
        "handled_at": c.handled_at,
        "created_at": c.created_at,
    }


def _load(db: Session, call_id: int) -> EmergencyCall:
    c = db.query(EmergencyCall).options(
        joinedload(EmergencyCall.elder), joinedload(EmergencyCall.responder),
        joinedload(EmergencyCall.handler),
    ).filter(EmergencyCall.id == call_id).first()
    if c is None:
        raise HTTPException(status_code=404, detail="呼救记录不存在")
    return c


# ---------------- 用户端 ----------------
@router.get("/emergency/info")
def get_info(user: User = Depends(get_current_user)):
    """我的紧急信息（一键呼救时提供给救助志愿者）"""
    return {
        "real_name": user.real_name,
        "phone": user.phone,
        "address": user.address,
        "emergency_contact": user.emergency_contact,
        "medical_note": user.medical_note,
    }


@router.post("/emergency/info")
def save_info(data: EmergencyInfoIn, user: User = Depends(get_current_user),
              db: Session = Depends(get_db)):
    """完善紧急信息（住址/紧急联系人/病史过敏）"""
    user.address = (data.address or "").strip() or None
    user.emergency_contact = (data.emergency_contact or "").strip() or None
    user.medical_note = (data.medical_note or "").strip() or None
    db.commit()
    return {"message": "紧急信息已保存", "address": user.address,
            "emergency_contact": user.emergency_contact, "medical_note": user.medical_note}


@router.post("/emergency/call")
def trigger_call(data: EmergencyCallIn, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    """一键呼救：生成呼救记录并实时广播给在线管理员与志愿者"""
    if user.role == "admin":
        raise HTTPException(status_code=403, detail="管理员使用管理后台处置呼救")

    # 防误触刷屏：已有进行中的呼救则直接返回该条
    active = db.query(EmergencyCall).filter(
        EmergencyCall.elder_id == user.id,
        EmergencyCall.status.in_(ACTIVE_STATUS),
    ).order_by(EmergencyCall.id.desc()).first()
    if active is not None:
        return {"call": _call_out(active), "is_active": True,
                "message": "您已有一条进行中的呼救，社区正在处理"}

    call = EmergencyCall(
        elder_id=user.id,
        reason=(data.reason or "").strip() or "紧急求助",
        address=user.address,                    # 触发瞬间快照，保证后续处置有据可查
        contact_phone=user.phone,
        emergency_contact=user.emergency_contact,
        medical_note=user.medical_note,
    )
    db.add(call)
    db.commit()
    db.refresh(call)

    call = _load(db, call.id)
    push({"type": "emergency_new", "call": _call_out(call)}, roles={"admin", "volunteer"})
    return {"call": _call_out(call), "is_active": False,
            "message": "呼救已发出，正在通知社区志愿者"}


@router.get("/emergency/mine")
def my_calls(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """我发起的呼救记录（老人视角）"""
    rows = db.query(EmergencyCall).options(
        joinedload(EmergencyCall.responder), joinedload(EmergencyCall.handler),
    ).filter(EmergencyCall.elder_id == user.id).order_by(EmergencyCall.id.desc()).limit(20).all()
    return [_call_out(c) for c in rows]


@router.get("/emergency/{call_id}")
def call_detail(call_id: int, user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    """呼救详情（老人轮询状态 / 志愿者查看现场信息）"""
    c = _load(db, call_id)
    allowed = (
        user.id == c.elder_id or user.id == c.responder_id
        or user.role == "admin"
        or (user.role == "volunteer" and c.status in ACTIVE_STATUS)
    )
    if not allowed:
        raise HTTPException(status_code=403, detail="无权查看该呼救记录")
    return _call_out(c)


@router.post("/emergency/{call_id}/respond")
def respond(call_id: int, user: User = Depends(get_current_user),
            db: Session = Depends(get_db)):
    """志愿者响应救助（行级锁 + 状态机：并发下只有第一个响应者生效）"""
    if user.role != "volunteer":
        raise HTTPException(status_code=403, detail="只有志愿者可以响应救助")
    c = db.query(EmergencyCall).filter(
        EmergencyCall.id == call_id).with_for_update().first()
    if c is None:
        raise HTTPException(status_code=404, detail="呼救记录不存在")
    if c.status == "responding":
        raise HTTPException(status_code=409, detail=f"已有志愿者（{c.responder.real_name if c.responder else '其他志愿者'}）响应，请勿重复前往")
    if c.status != "triggered":
        raise HTTPException(status_code=409, detail="该呼救已结束，无需响应")

    c.status = "responding"
    c.responder_id = user.id
    c.responded_at = datetime.now()
    db.commit()

    c = _load(db, call_id)
    push({"type": "emergency_update", "call": _call_out(c)},
         roles={"admin", "volunteer"}, user_ids=[c.elder_id])
    return {"call": _call_out(c),
            "message": f"响应成功，请尽快前往：{c.address or '（住址未填写，请联系老人）'}"}


@router.post("/emergency/{call_id}/cancel")
def cancel_call(call_id: int, user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    """取消呼救（老人本人误报取消 / 管理员核实后取消）"""
    c = db.query(EmergencyCall).filter(
        EmergencyCall.id == call_id).with_for_update().first()
    if c is None:
        raise HTTPException(status_code=404, detail="呼救记录不存在")
    if c.elder_id != user.id and user.role != "admin":
        raise HTTPException(status_code=403, detail="只能取消自己的呼救")
    if c.status not in ACTIVE_STATUS:
        raise HTTPException(status_code=409, detail="该呼救已结束")
    c.status = "cancelled"
    db.commit()

    c = _load(db, call_id)
    push({"type": "emergency_update", "call": _call_out(c)},
         roles={"admin", "volunteer"},
         user_ids=[x for x in (c.elder_id, c.responder_id) if x])
    return {"call": _call_out(c), "message": "呼救已取消"}


# ---------------- 管理端 ----------------
@admin_router.get("/emergency/calls")
def admin_calls(status: str = None, db: Session = Depends(get_db)):
    """呼救列表（管理后台，进行中的排前面）"""
    q = db.query(EmergencyCall).options(
        joinedload(EmergencyCall.elder), joinedload(EmergencyCall.responder),
        joinedload(EmergencyCall.handler),
    )
    if status:
        q = q.filter(EmergencyCall.status == status)
    rows = q.order_by(EmergencyCall.id.desc()).limit(100).all()
    rows.sort(key=lambda c: (c.status not in ACTIVE_STATUS, -c.id))
    return [_call_out(c) for c in rows]


@admin_router.post("/emergency/{call_id}/handle")
def handle_call(call_id: int, data: EmergencyHandleIn,
                admin: User = Depends(require_role("admin")),
                db: Session = Depends(get_db)):
    """处置呼救：填写处置记录；可同时从公共蓄水池向响应志愿者发放救助补助"""
    c = db.query(EmergencyCall).filter(
        EmergencyCall.id == call_id).with_for_update().first()
    if c is None:
        raise HTTPException(status_code=404, detail="呼救记录不存在")
    if c.status not in ACTIVE_STATUS:
        raise HTTPException(status_code=409, detail="该呼救已处置或已取消")

    reward = int(data.reward_amount or 0)
    if reward > 0:
        if c.responder_id is None:
            raise HTTPException(status_code=400, detail="尚无志愿者响应，不能发放救助补助")
        pool = _pool_user(db)
        target = db.get(User, c.responder_id)
        _transfer(
            db, pool.id, target.id, data.reward_amount,
            payer_txn=dict(type="pool_grant", ref_type="emergency", ref_id=c.id,
                           remark=f"紧急救助补助：{c.elder.real_name if c.elder else ''}的呼救由 {target.real_name} 响应（管理员【{admin.real_name}】）"),
            payee_txn=dict(type="pool_grant", ref_type="emergency", ref_id=c.id,
                           remark="紧急救助响应补助（社区互助蓄水池发放）"),
        )
        c.reward_amount = data.reward_amount

    c.status = "handled"
    c.handler_id = admin.id
    c.handle_note = data.note.strip()
    c.handled_at = datetime.now()
    db.commit()

    c = _load(db, call_id)
    push({"type": "emergency_update", "call": _call_out(c)},
         roles={"admin", "volunteer"},
         user_ids=[x for x in (c.elder_id, c.responder_id) if x])
    msg = "处置完成，台账已记录"
    if reward > 0:
        msg += f"，已从蓄水池发放 {reward} 分救助补助"
    return {"call": _call_out(c), "message": msg}

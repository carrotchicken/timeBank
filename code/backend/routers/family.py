# -*- coding: utf-8 -*-
"""亲情时间分月供：亲友之间每月自动赠与时间分（不产生借条、不需要偿还）

与借条的区别：
    借条 = 债务，到期要还；亲情月供 = 赠与，不用还。
业务边界（刻意保持轻量）：
    1. 只解决“资金供给”，不做家属代理操作；
    2. 只允许好友之间建立，需受赠方确认；
    3. 每月 1 日自动转出，也可由赠送方手动“立即赠送本月”；
    4. 受赠方余额低于阈值时，每天扫描一次并提醒赠送方（每对关系每月最多提醒一次）。
"""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from auth import get_current_user, require_role
from database import get_db
from models import FamilySupport, Message, TimeAccount, TimeTransaction, User
from routers.friends import friend_ids_of
from schemas import FamilyRespondIn, FamilySupportIn, FamilySupportUpdateIn

router = APIRouter()

LOW_BALANCE_THRESHOLD = 120      # 低于 120 分（2 小时）视为余额不足
VALID_STATUS = {"active", "paused", "closed"}


def current_month() -> str:
    return datetime.now().strftime("%Y-%m")


def _sys_message(db: Session, to_id: int, peer_id: int, text: str):
    """系统消息：from_id 记为对方，便于在两人会话中展示；不单独 commit。"""
    db.add(Message(from_id=peer_id, to_id=to_id, content=text, is_system=1, is_read=0))


def _support_out(fs: FamilySupport) -> dict:
    return {
        "id": fs.id,
        "payer_id": fs.payer_id,
        "payer_name": fs.payer.real_name if fs.payer else None,
        "payer_avatar": fs.payer.avatar if fs.payer else None,
        "receiver_id": fs.receiver_id,
        "receiver_name": fs.receiver.real_name if fs.receiver else None,
        "receiver_avatar": fs.receiver.avatar if fs.receiver else None,
        "relation": fs.relation,
        "monthly_amount": int(fs.monthly_amount),
        "status": fs.status,
        "last_transfer_month": fs.last_transfer_month,
        "total_amount": int(fs.total_amount or 0),
        "current_month_transferred": fs.last_transfer_month == current_month(),
        "created_at": fs.created_at,
    }


def _lock_accounts(db: Session, user_ids):
    """按 user_id 升序锁定账户，避免死锁。"""
    rows = db.query(TimeAccount).filter(
        TimeAccount.user_id.in_(user_ids)).order_by(TimeAccount.user_id).with_for_update().all()
    return {a.user_id: a for a in rows}


def _do_transfer(db: Session, fs: FamilySupport, month: str) -> dict:
    """执行一次月供转账（调用方需已锁定 fs，并负责 commit）。"""
    accounts = _lock_accounts(db, [fs.payer_id, fs.receiver_id])
    payer_acc = accounts.get(fs.payer_id)
    receiver_acc = accounts.get(fs.receiver_id)
    if payer_acc is None or receiver_acc is None:
        raise HTTPException(status_code=400, detail="账户不存在，无法完成亲情月供")
    amount = int(fs.monthly_amount)
    if payer_acc.balance < amount:
        raise HTTPException(
            status_code=400,
            detail=f"赠送方时间分余额不足（当前 {payer_acc.balance} 分，需 {amount} 分）",
        )

    payer_acc.balance -= amount
    payer_acc.version += 1
    receiver_acc.balance += amount
    receiver_acc.version += 1
    db.add(TimeTransaction(
        user_id=fs.payer_id, amount=-amount, balance_after=payer_acc.balance,
        type="family_support", ref_type="family_support", ref_id=fs.id,
        remark=f"亲情月供：赠送给 {fs.receiver.real_name}（{month}）",
    ))
    db.add(TimeTransaction(
        user_id=fs.receiver_id, amount=amount, balance_after=receiver_acc.balance,
        type="family_support", ref_type="family_support", ref_id=fs.id,
        remark=f"亲情月供：来自 {fs.payer.real_name}（{month}）",
    ))
    fs.last_transfer_month = month
    fs.total_amount = int(fs.total_amount or 0) + amount
    _sys_message(
        db, fs.payer_id, fs.receiver_id,
        f"【亲情月供】已向 {fs.receiver.real_name} 转出 {amount} 时间分（{month}）。",
    )
    _sys_message(
        db, fs.receiver_id, fs.payer_id,
        f"【亲情月供】收到 {fs.payer.real_name} 的 {amount} 时间分（{month}），无需偿还。",
    )
    db.commit()
    db.refresh(fs)
    return _support_out(fs)


@router.get("/family-support/mine")
def my_supports(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """我收到的月供 + 我设置的月供"""
    as_receiver = db.query(FamilySupport).filter(
        FamilySupport.receiver_id == user.id).order_by(FamilySupport.created_at.desc()).all()
    as_payer = db.query(FamilySupport).filter(
        FamilySupport.payer_id == user.id).order_by(FamilySupport.created_at.desc()).all()
    return {
        "as_receiver": [_support_out(fs) for fs in as_receiver],
        "as_payer": [_support_out(fs) for fs in as_payer],
        "current_month": current_month(),
        "low_threshold": LOW_BALANCE_THRESHOLD,
    }


@router.post("/family-support")
def create_support(data: FamilySupportIn, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    """赠送方发起亲情月供（需对方确认）"""
    if data.receiver_id == user.id:
        raise HTTPException(status_code=400, detail="不能给自己设置亲情月供")
    receiver = db.get(User, data.receiver_id)
    if receiver is None or receiver.is_system:
        raise HTTPException(status_code=404, detail="受赠用户不存在")
    if data.receiver_id not in friend_ids_of(db, user.id):
        raise HTTPException(status_code=400, detail="只能给好友设置亲情月供，请先添加好友")

    relation = (data.relation or "亲属").strip()[:20] or "亲属"
    existing = db.query(FamilySupport).filter(
        FamilySupport.payer_id == user.id,
        FamilySupport.receiver_id == data.receiver_id,
    ).with_for_update().first()
    if existing:
        if existing.status != "closed":
            raise HTTPException(status_code=409, detail="已经存在与这位亲友的月供关系")
        # 已关闭的旧关系：重新发起，复用同一行（唯一索引）
        existing.relation = relation
        existing.monthly_amount = data.monthly_amount
        existing.status = "pending"
        existing.last_transfer_month = None
        existing.last_remind_month = None
        fs = existing
    else:
        fs = FamilySupport(
            payer_id=user.id, receiver_id=data.receiver_id,
            relation=relation, monthly_amount=data.monthly_amount,
            status="pending", total_amount=0,
        )
        db.add(fs)
    db.flush()
    _sys_message(
        db, fs.receiver_id, fs.payer_id,
        f"【亲情月供】{user.real_name} 想每月赠送你 {fs.monthly_amount} 时间分（{relation}），"
        f"请到「时间银行 - 亲情月供」确认。",
    )
    db.commit()
    db.refresh(fs)
    return _support_out(fs)


@router.post("/family-support/{support_id}/respond")
def respond_support(support_id: int, data: FamilyRespondIn,
                    user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """受赠方接受/拒绝月供"""
    fs = db.query(FamilySupport).filter(
        FamilySupport.id == support_id).with_for_update().first()
    if fs is None:
        raise HTTPException(status_code=404, detail="月供关系不存在")
    if fs.receiver_id != user.id:
        raise HTTPException(status_code=403, detail="只有受赠方可以处理")
    if fs.status != "pending":
        raise HTTPException(status_code=409, detail="当前状态不可处理")
    if data.accept:
        fs.status = "active"
        _sys_message(
            db, fs.payer_id, fs.receiver_id,
            f"【亲情月供】{user.real_name} 已接受每月 {fs.monthly_amount} 时间分的月供，每月 1 日自动转出。",
        )
    else:
        fs.status = "closed"
        _sys_message(
            db, fs.payer_id, fs.receiver_id,
            f"【亲情月供】{user.real_name} 已拒绝本次月供设置。",
        )
    db.commit()
    db.refresh(fs)
    return _support_out(fs)


@router.put("/family-support/{support_id}")
def update_support(support_id: int, data: FamilySupportUpdateIn,
                   user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """赠送方修改额度/关系/状态（暂停、恢复、关闭）"""
    fs = db.query(FamilySupport).filter(
        FamilySupport.id == support_id).with_for_update().first()
    if fs is None:
        raise HTTPException(status_code=404, detail="月供关系不存在")
    if fs.payer_id != user.id:
        raise HTTPException(status_code=403, detail="只有赠送方可以修改")
    if data.monthly_amount is not None:
        fs.monthly_amount = data.monthly_amount
    if data.relation is not None:
        fs.relation = data.relation.strip()[:20] or fs.relation
    if data.status is not None:
        if data.status not in VALID_STATUS:
            raise HTTPException(status_code=400, detail="状态不合法")
        if fs.status == "pending" and data.status == "active":
            raise HTTPException(status_code=409, detail="请等待受赠方确认后再启用")
        if fs.status == "closed" and data.status != "closed":
            raise HTTPException(status_code=409, detail="已关闭的月供不能直接恢复，请重新发起")
        fs.status = data.status
        if data.status == "paused":
            _sys_message(db, fs.receiver_id, fs.payer_id,
                         f"【亲情月供】{user.real_name} 已暂停本月起的月供。")
        elif data.status == "closed":
            _sys_message(db, fs.receiver_id, fs.payer_id,
                         f"【亲情月供】{user.real_name} 已关闭亲情月供。")
    db.commit()
    db.refresh(fs)
    return _support_out(fs)


@router.post("/family-support/{support_id}/transfer")
def transfer_now(support_id: int, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    """赠送方手动执行本月月供（每月只能成功一次，幂等）"""
    fs = db.query(FamilySupport).filter(
        FamilySupport.id == support_id).with_for_update().first()
    if fs is None:
        raise HTTPException(status_code=404, detail="月供关系不存在")
    if fs.payer_id != user.id:
        raise HTTPException(status_code=403, detail="只有赠送方可以操作")
    if fs.status != "active":
        raise HTTPException(status_code=409, detail="月供未生效，无法转出")
    month = current_month()
    if fs.last_transfer_month == month:
        raise HTTPException(status_code=409, detail="本月月供已经转出，无需重复赠送")
    return _do_transfer(db, fs, month)


def run_monthly_transfers(db: Session, month: str = None) -> int:
    """定时任务：每月 1 日给所有生效中的月供转账；返回成功笔数。"""
    month = month or current_month()
    rows = db.query(FamilySupport).filter(
        FamilySupport.status == "active",
        or_(FamilySupport.last_transfer_month.is_(None),
            FamilySupport.last_transfer_month != month),
    ).all()
    done = 0
    for row in rows:
        fs = db.query(FamilySupport).filter(
            FamilySupport.id == row.id).with_for_update().first()
        if fs is None or fs.status != "active" or fs.last_transfer_month == month:
            continue
        try:
            _do_transfer(db, fs, month)
            done += 1
        except HTTPException:
            db.rollback()
            # 赠送方余额不足：站内提醒，等下个月或手动赠送
            acc = db.query(TimeAccount).filter(TimeAccount.user_id == fs.payer_id).first()
            _sys_message(
                db, fs.payer_id, fs.receiver_id,
                f"【亲情月供】本月（{month}）月供未转出：时间分余额不足"
                f"（当前 {acc.balance if acc else 0} 分，需 {fs.monthly_amount} 分）。",
            )
            db.commit()
    return done


def check_low_balance(db: Session) -> int:
    """定时任务：受赠方余额低于阈值时提醒赠送方（每对关系每月最多一次）。"""
    month = current_month()
    rows = db.query(FamilySupport).filter(FamilySupport.status == "active").all()
    reminded = 0
    for fs in rows:
        acc = db.query(TimeAccount).filter(TimeAccount.user_id == fs.receiver_id).first()
        balance = int(acc.balance) if acc else 0
        if balance >= LOW_BALANCE_THRESHOLD:
            continue
        if fs.last_remind_month == month:
            continue
        _sys_message(
            db, fs.payer_id, fs.receiver_id,
            f"【亲情月供提醒】{fs.receiver.real_name} 当前时间分余额为 {balance} 分，"
            f"低于 {LOW_BALANCE_THRESHOLD} 分。如本月月供尚未转出，可在"
            f"「时间银行 - 亲情月供」中立即赠送。",
        )
        fs.last_remind_month = month
        reminded += 1
    db.commit()
    return reminded


@router.post("/family-support/check-low-balance")
def trigger_low_balance_check(user: User = Depends(require_role("admin")),
                              db: Session = Depends(get_db)):
    """管理员手动触发一次余额提醒扫描（演示/测试用）"""
    return {"reminded": check_low_balance(db)}

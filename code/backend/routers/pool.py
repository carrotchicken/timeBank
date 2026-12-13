# -*- coding: utf-8 -*-
"""社区公共互助蓄水池接口（时间分，整数，1小时=60分）

设计说明：
    公共池由「系统账号」承载（users.is_system=1，username='__pool__'），
    捐赠与补助全程走标准转账逻辑（双边行级锁 + 双方流水 + 余额快照），资金可完整追溯。

- 捐赠：任何用户可自愿把时间分转入公共池，不指定受益人（防止人情寻租）；
- 补助：管理员从池中定向发放给特困老人，必须填写理由并记入流水，公开可查；
- 台账：池子余额、累计捐赠/补助、每一笔流水对所有用户公开。
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Session, joinedload

from auth import get_current_user, require_role
from database import get_db
from models import TimeAccount, TimeTransaction, User
from schemas import PoolDonateIn, PoolGrantIn

router = APIRouter()
admin_router = APIRouter(dependencies=[Depends(require_role("admin"))])

POOL_USERNAME = "__pool__"


def _pool_user(db: Session) -> User:
    u = db.query(User).filter(User.username == POOL_USERNAME, User.is_system == 1).first()
    if u is None:
        raise HTTPException(status_code=500, detail="公共蓄水池账户未初始化，请执行建库脚本")
    return u


def _transfer(db: Session, payer_id: int, payee_id: int,
              amount, payer_txn: dict, payee_txn: dict):
    """标准双边转账：按 user_id 升序行级锁双方账户 → 转账 → 写双方流水（同一事务）"""
    ids = sorted([payer_id, payee_id])
    accs = db.query(TimeAccount).filter(TimeAccount.user_id.in_(ids)
                ).order_by(TimeAccount.user_id).with_for_update().all()
    acc_map = {a.user_id: a for a in accs}
    payer, payee = acc_map.get(payer_id), acc_map.get(payee_id)
    if payer is None or payee is None:
        raise HTTPException(status_code=500, detail="时间分账户异常")
    if payer.balance < amount:
        raise HTTPException(
            status_code=400,
            detail=f"时间分余额不足（当前 {payer.balance} 分，需 {amount} 分）",
        )
    payer.balance = payer.balance - amount
    payer.version += 1
    payee.balance = payee.balance + amount
    payee.version += 1
    db.add(TimeTransaction(user_id=payer_id, amount=-amount,
                           balance_after=payer.balance, **payer_txn))
    db.add(TimeTransaction(user_id=payee_id, amount=amount,
                           balance_after=payee.balance, **payee_txn))
    return payer, payee


# ---------------- 用户端 ----------------
@router.get("/pool/overview")
def pool_overview(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """蓄水池总览（所有登录用户可见）"""
    pool = _pool_user(db)
    acc = db.query(TimeAccount).filter(TimeAccount.user_id == pool.id).first()
    donated = db.query(func.coalesce(func.sum(TimeTransaction.amount), 0)).filter(
        TimeTransaction.type == "pool_donate", TimeTransaction.amount > 0).scalar()
    granted = db.query(func.coalesce(func.sum(TimeTransaction.amount), 0)).filter(
        TimeTransaction.type == "pool_grant", TimeTransaction.amount > 0).scalar()
    donor_count = db.query(func.count(func.distinct(TimeTransaction.user_id))).filter(
        TimeTransaction.type == "pool_donate", TimeTransaction.amount < 0).scalar()
    aided_count = db.query(func.count(func.distinct(TimeTransaction.user_id))).filter(
        TimeTransaction.type == "pool_grant", TimeTransaction.amount > 0).scalar()
    my_donated = db.query(func.coalesce(func.sum(TimeTransaction.amount), 0)).filter(
        TimeTransaction.type == "pool_donate", TimeTransaction.user_id == user.id).scalar()
    return {
        "balance": int(acc.balance) if acc else 0,
        "total_donated": int(donated),
        "total_granted": int(granted),
        "donor_count": donor_count,
        "aided_count": aided_count,
        "my_donated": abs(int(my_donated)),
    }


@router.get("/pool/records")
def pool_records(page: int = Query(1, ge=1), size: int = Query(10, ge=1, le=50),
                 user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """公开台账：每一笔捐赠与补助（谁捐的、补助给谁、理由）"""
    pool = _pool_user(db)
    # 只取"用户侧"那一行（池子侧那行 user_id 为池子账号）
    q = db.query(TimeTransaction).options(joinedload(TimeTransaction.user)).filter(
        TimeTransaction.type.in_(["pool_donate", "pool_grant"]),
        TimeTransaction.user_id != pool.id,
    )
    total = q.count()
    rows = q.order_by(TimeTransaction.id.desc()).offset((page - 1) * size).limit(size).all()
    return {
        "total": total,
        "items": [{
            "id": t.id,
            "type": t.type,
            "type_text": "捐赠入池" if t.type == "pool_donate" else "池补助发放",
            "user_id": t.user_id,
            "user_name": t.user.real_name if t.user else None,
            "amount": abs(int(t.amount)),
            "remark": t.remark,
            "created_at": t.created_at,
        } for t in rows],
    }


@router.post("/pool/donate")
def donate(data: PoolDonateIn, user: User = Depends(get_current_user),
           db: Session = Depends(get_db)):
    """自愿捐赠时间分进入社区公共蓄水池（不可指定受益人）"""
    if user.is_system:
        raise HTTPException(status_code=400, detail="系统账号不可捐赠")
    pool = _pool_user(db)
    payer, payee = _transfer(
        db, user.id, pool.id, data.amount,
        payer_txn=dict(type="pool_donate", ref_type="pool",
                       remark=(data.remark or "").strip() or "自愿捐赠社区互助蓄水池"),
        payee_txn=dict(type="pool_donate", ref_type="pool",
                       remark=f"收到 {user.real_name} 的捐赠"),
    )
    db.commit()
    return {
        "balance_after": int(payer.balance),
        "pool_balance": int(payee.balance),
        "message": f"已捐赠 {data.amount} 分，感谢您的爱心",
    }


# ---------------- 管理端 ----------------
@admin_router.post("/pool/grant")
def grant(data: PoolGrantIn, admin: User = Depends(require_role("admin")),
          db: Session = Depends(get_db)):
    """管理员从池中定向补助特困老人（必填理由，写入流水公开可查）"""
    pool = _pool_user(db)
    target = db.get(User, data.user_id)
    if target is None or target.is_system:
        raise HTTPException(status_code=404, detail="受助用户不存在")
    if target.id == pool.id:
        raise HTTPException(status_code=400, detail="不能补助蓄水池本身")
    payer, payee = _transfer(
        db, pool.id, target.id, data.amount,
        payer_txn=dict(type="pool_grant", ref_type="pool",
                       remark=f"补助 {target.real_name}：{data.reason.strip()}（管理员【{admin.real_name}】）"),
        payee_txn=dict(type="pool_grant", ref_type="pool",
                       remark=f"社区互助蓄水池补助：{data.reason.strip()}"),
    )
    db.commit()
    return {
        "user_id": target.id,
        "amount": int(data.amount),
        "pool_balance": int(payer.balance),
        "user_balance": int(payee.balance),
        "message": f"已向 {target.real_name} 发放补助 {data.amount} 分",
    }

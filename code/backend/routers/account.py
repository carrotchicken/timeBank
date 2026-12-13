# -*- coding: utf-8 -*-
"""时间银行接口：余额、收支流水、统计"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from auth import get_current_user
from database import get_db
from models import TimeAccount, TimeTransaction, User
from schemas import AccountOut, PageOut, TransactionOut

router = APIRouter()


@router.get("/account", response_model=AccountOut)
def get_account(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """我的时间分账户"""
    account = db.query(TimeAccount).filter(TimeAccount.user_id == user.id).first()
    if account is None:
        account = TimeAccount(user_id=user.id, balance=0)
        db.add(account)
        db.commit()
    return AccountOut(user_id=account.user_id, balance=account.balance, version=account.version)


@router.get("/transactions", response_model=PageOut)
def list_transactions(
    type: str = None,
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=50),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """我的收支流水（分页）"""
    q = db.query(TimeTransaction).filter(TimeTransaction.user_id == user.id)
    if type:
        q = q.filter(TimeTransaction.type == type)
    total = q.count()
    items = q.order_by(TimeTransaction.created_at.desc(), TimeTransaction.id.desc()) \
        .offset((page - 1) * size).limit(size).all()
    return PageOut(total=total, items=[TransactionOut(
        id=t.id, amount=t.amount, balance_after=t.balance_after,
        type=t.type, remark=t.remark, created_at=t.created_at,
    ) for t in items])


@router.get("/transactions/stats")
def transaction_stats(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """收支统计（按类型汇总，供 ECharts 饼图/柱状图）"""
    rows = db.query(TimeTransaction.type, func.count(TimeTransaction.id),
                    func.sum(TimeTransaction.amount)).filter(
        TimeTransaction.user_id == user.id).group_by(TimeTransaction.type).all()
    return [{"type": r[0], "count": r[1], "amount": int(r[2])} for r in rows]

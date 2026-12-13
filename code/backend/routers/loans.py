# -*- coding: utf-8 -*-
"""时间分借条接口：好友之间借还时间分（整数，1小时=60分）

业务流程：
    借款人发起借分申请（金额/偿还日期/偿还方式）
      → 出借人同意（校验出借人余额 → 转账：出借人-、借款人+，双方各记流水）
      → 借款人偿还（校验借款人余额 → 转账回去）
      → 借条结清；到期未还读取时标记逾期（只提醒，不自动扣款）

设计说明：时间币只能在好友之间借还；每次状态变化都会给对方发一条系统消息（复用消息模块）。
"""
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from auth import get_current_user
from database import get_db
from models import TimeAccount, TimeLoan, TimeTransaction, User
from routers.friends import are_friends, sys_message_one
from schemas import LoanCreateIn

router = APIRouter()

METHOD_TEXT = {"coin": "用时间分偿还", "other": "其他方式偿还"}


def _method_desc(loan: TimeLoan) -> str:
    if loan.repay_method == "other":
        return f"其他方式偿还（{loan.repay_note}）" if loan.repay_note else "其他方式偿还"
    return "用时间币偿还"


def _loan_out(l: TimeLoan, me_id: int) -> dict:
    """借条输出：附带角色、逾期标记"""
    return {
        "id": l.id,
        "borrower_id": l.borrower_id,
        "borrower_name": l.borrower.real_name if l.borrower else None,
        "lender_id": l.lender_id,
        "lender_name": l.lender.real_name if l.lender else None,
        "amount": int(l.amount),
        "purpose": l.purpose,
        "repay_date": l.repay_date.isoformat() if l.repay_date else None,
        "repay_method": l.repay_method,
        "repay_note": l.repay_note,
        "status": l.status,
        # 逾期：已借出且过了约定日期仍未还（读取时计算，不落库）
        "overdue": l.status == "active" and l.repay_date is not None and l.repay_date < date.today(),
        "role": "borrower" if l.borrower_id == me_id else "lender",
        "created_at": l.created_at,
        "repaid_at": l.repaid_at,
    }


@router.post("/loans")
def create_loan(data: LoanCreateIn, user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    """借款人向好友发起借分申请"""
    if data.lender_id == user.id:
        raise HTTPException(status_code=400, detail="不能向自己借时间分")
    lender = db.get(User, data.lender_id)
    if lender is None or lender.role == "admin":
        raise HTTPException(status_code=404, detail="该用户不存在")
    if not are_friends(db, user.id, lender.id):
        raise HTTPException(status_code=403, detail="只能向好友借时间分，请先加为好友")
    if data.repay_date < date.today():
        raise HTTPException(status_code=400, detail="偿还日期不能早于今天")

    exists = db.query(TimeLoan).filter(
        TimeLoan.borrower_id == user.id, TimeLoan.lender_id == lender.id,
        TimeLoan.status == "pending").first()
    if exists:
        raise HTTPException(status_code=409, detail="你已向该好友发起过借分申请，请等待对方处理")

    loan = TimeLoan(
        borrower_id=user.id, lender_id=lender.id, amount=data.amount,
        purpose=data.purpose, repay_date=data.repay_date,
        repay_method=data.repay_method, repay_note=data.repay_note,
    )
    db.add(loan)
    db.flush()
    sys_message_one(db, lender.id, user.id,
                    f"【借分申请】{user.real_name} 向你申请借 {data.amount} 分，"
                    f"约定 {data.repay_date} 前归还（{_method_desc(loan)}）。"
                    f"请在「时间银行 → 我的借条」中处理。")
    sys_message_one(db, user.id, lender.id,
                    f"【借分申请】你已向 {lender.real_name} 申请借 {data.amount} 分，等待对方同意。")
    db.commit()
    db.refresh(loan)
    return _loan_out(loan, user.id)


@router.get("/loans/mine")
def my_loans(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """我的借条：借入的（我是借款人）与借出的（我是出借人）"""
    rows = db.query(TimeLoan).options(
        joinedload(TimeLoan.borrower), joinedload(TimeLoan.lender),
    ).filter(or_(TimeLoan.borrower_id == user.id, TimeLoan.lender_id == user.id)
    ).order_by(TimeLoan.id.desc()).all()
    return {
        "borrowed": [_loan_out(l, user.id) for l in rows if l.borrower_id == user.id],
        "lent": [_loan_out(l, user.id) for l in rows if l.lender_id == user.id],
    }


@router.post("/loans/{loan_id}/accept")
def accept_loan(loan_id: int, user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    """出借人同意借出：校验余额 → 转账（出借人-、借款人+）→ 借条生效"""
    loan = db.query(TimeLoan).filter(TimeLoan.id == loan_id).with_for_update().first()
    if loan is None:
        raise HTTPException(status_code=404, detail="借条不存在")
    if loan.lender_id != user.id:
        raise HTTPException(status_code=403, detail="只有出借人可以处理该申请")
    if loan.status != "pending":
        raise HTTPException(status_code=409, detail="该申请已处理")

    # 行级锁按 user_id 升序锁定双方账户，避免死锁
    ids = sorted([loan.borrower_id, loan.lender_id])
    accs = db.query(TimeAccount).filter(TimeAccount.user_id.in_(ids)
                ).order_by(TimeAccount.user_id).with_for_update().all()
    acc_map = {a.user_id: a for a in accs}
    lender_acc, borrower_acc = acc_map.get(loan.lender_id), acc_map.get(loan.borrower_id)
    if lender_acc is None or borrower_acc is None:
        raise HTTPException(status_code=500, detail="时间分账户异常")
    if lender_acc.balance < loan.amount:
        raise HTTPException(
            status_code=400,
            detail=f"你的时间分余额不足（当前 {lender_acc.balance} 分，需出借 {loan.amount} 分）",
        )

    amount = loan.amount
    lender_acc.balance = lender_acc.balance - amount
    lender_acc.version += 1
    borrower_acc.balance = borrower_acc.balance + amount
    borrower_acc.version += 1
    db.add(TimeTransaction(
        user_id=loan.lender_id, amount=-amount, balance_after=lender_acc.balance,
        type="loan_out", ref_type="loan", ref_id=loan.id,
        remark=f"借出给 {loan.borrower.real_name if loan.borrower else ''}",
    ))
    db.add(TimeTransaction(
        user_id=loan.borrower_id, amount=amount, balance_after=borrower_acc.balance,
        type="loan_in", ref_type="loan", ref_id=loan.id,
        remark=f"向 {loan.lender.real_name if loan.lender else ''} 借入",
    ))
    loan.status = "active"
    loan.handled_at = datetime.now()
    sys_message_one(db, loan.borrower_id, loan.lender_id,
                    f"【借分】{user.real_name} 已同意你的借分申请，{amount} 分已到账，"
                    f"请于 {loan.repay_date} 前归还。")
    db.commit()
    db.refresh(loan)
    return _loan_out(loan, user.id)


@router.post("/loans/{loan_id}/reject")
def reject_loan(loan_id: int, user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    loan = db.get(TimeLoan, loan_id)
    if loan is None:
        raise HTTPException(status_code=404, detail="借条不存在")
    if loan.lender_id != user.id:
        raise HTTPException(status_code=403, detail="只有出借人可以处理该申请")
    if loan.status != "pending":
        raise HTTPException(status_code=409, detail="该申请已处理")
    loan.status = "rejected"
    loan.handled_at = datetime.now()
    sys_message_one(db, loan.borrower_id, loan.lender_id,
                    f"【借币】{user.real_name} 婉拒了你的借币申请。")
    db.commit()
    return _loan_out(loan, user.id)


@router.post("/loans/{loan_id}/repay")
def repay_loan(loan_id: int, user: User = Depends(get_current_user),
               db: Session = Depends(get_db)):
    """借款人偿还：校验余额 → 转账回去 → 借条结清"""
    loan = db.query(TimeLoan).filter(TimeLoan.id == loan_id).with_for_update().first()
    if loan is None:
        raise HTTPException(status_code=404, detail="借条不存在")
    if loan.borrower_id != user.id:
        raise HTTPException(status_code=403, detail="只有借款人可以偿还该借条")
    if loan.status != "active":
        raise HTTPException(status_code=409, detail="该借条当前不可偿还")

    ids = sorted([loan.borrower_id, loan.lender_id])
    accs = db.query(TimeAccount).filter(TimeAccount.user_id.in_(ids)
                ).order_by(TimeAccount.user_id).with_for_update().all()
    acc_map = {a.user_id: a for a in accs}
    borrower_acc, lender_acc = acc_map.get(loan.borrower_id), acc_map.get(loan.lender_id)
    if lender_acc is None or borrower_acc is None:
        raise HTTPException(status_code=500, detail="时间分账户异常")
    if borrower_acc.balance < loan.amount:
        raise HTTPException(
            status_code=400,
            detail=f"你的时间分余额不足（当前 {borrower_acc.balance} 分，需归还 {loan.amount} 分），"
                   f"可以先接单赚取时间分",
        )

    amount = loan.amount
    borrower_acc.balance = borrower_acc.balance - amount
    borrower_acc.version += 1
    lender_acc.balance = lender_acc.balance + amount
    lender_acc.version += 1
    db.add(TimeTransaction(
        user_id=loan.borrower_id, amount=-amount, balance_after=borrower_acc.balance,
        type="loan_repay", ref_type="loan", ref_id=loan.id,
        remark=f"归还借款给 {loan.lender.real_name if loan.lender else ''}",
    ))
    db.add(TimeTransaction(
        user_id=loan.lender_id, amount=amount, balance_after=lender_acc.balance,
        type="loan_recover", ref_type="loan", ref_id=loan.id,
        remark=f"收回借款（借款人 {loan.borrower.real_name if loan.borrower else ''}）",
    ))
    loan.status = "repaid"
    loan.repaid_at = datetime.now()
    sys_message_one(db, loan.lender_id, loan.borrower_id,
                    f"【借分】{user.real_name} 已归还 {amount} 分，借条结清。")
    db.commit()
    db.refresh(loan)
    return _loan_out(loan, user.id)

# -*- coding: utf-8 -*-
"""认证接口：注册、登录"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

import auth as auth_utils
from database import get_db
from models import TimeAccount, User
from schemas import LoginIn, LoginOut, RegisterIn, UserOut

router = APIRouter()


def _user_out(user: User, balance=None) -> UserOut:
    return UserOut(
        id=user.id, username=user.username, real_name=user.real_name,
        phone=user.phone, avatar=user.avatar, role=user.role, status=user.status,
        balance=balance, credit_score=user.credit_score, review_count=user.review_count,
        font_scale=user.font_scale, theme=user.theme, living_alone=user.living_alone,
        key_focus=user.key_focus,
        has_emergency_contact=bool(user.emergency_contact_name and user.emergency_contact_phone),
    )


@router.post("/auth/register", response_model=UserOut)
def register(data: RegisterIn, db: Session = Depends(get_db)):
    """注册：创建用户 + 自动开通时间币账户（一个事务）"""
    exists = db.query(User).filter(User.username == data.username).first()
    if exists:
        raise HTTPException(status_code=409, detail="用户名已存在")
    user = User(
        username=data.username,
        password=auth_utils.hash_password(data.password),
        real_name=data.real_name,
        phone=data.phone,
        role=data.role,
    )
    db.add(user)
    db.flush()  # 获取自增ID
    db.add(TimeAccount(user_id=user.id, balance=0))

    # 预置社区管理员为好友：新用户注册后自动拥有 admin 好友，方便咨询
    from routers.friends import make_friends, sys_message  # 局部导入避免循环依赖
    admin = db.query(User).filter(
        User.role == "admin", User.is_system == 0, User.status == 1,
    ).order_by(User.id).first()
    if admin is not None:
        make_friends(db, user.id, admin.id)
        sys_message(db, user.id, admin.id,
                    "您好，我是社区管理员，使用平台遇到任何问题都可以在这里咨询我。")

    db.commit()
    db.refresh(user)
    return _user_out(user, balance=0)


@router.post("/auth/login", response_model=LoginOut)
def login(data: LoginIn, db: Session = Depends(get_db)):
    """登录：校验密码，签发 JWT"""
    user = db.query(User).filter(User.username == data.username).first()
    if user is None or not auth_utils.verify_password(data.password, user.password):
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    if user.is_system:
        raise HTTPException(status_code=403, detail="系统账号不可登录")
    if user.status != 1:
        raise HTTPException(status_code=403, detail="账号已被禁用，请联系管理员")
    token = auth_utils.create_access_token(user.id, user.role)
    account = db.query(TimeAccount).filter(TimeAccount.user_id == user.id).first()
    return LoginOut(access_token=token, user=_user_out(user, balance=account.balance if account else 0))

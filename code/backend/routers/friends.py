# -*- coding: utf-8 -*-
"""好友与消息接口：搜索用户、发好友申请、申请菜单、通过/拒绝、好友列表、私信

设计说明：
- 好友关系双向各存一行（friendships），便于"我的好友"直接查询
- 消息 from_id 为空 = 系统消息（新成为好友时的自动打招呼）
- 服务互助流程会调用本模块的 make_friends / sys_message 实现"选人即建立联系"
"""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Session

from auth import get_current_user
from database import get_db
from models import FriendRequest, Friendship, Message, User
from schemas import FriendRequestBody, FriendRequestActionIn, MessageIn

router = APIRouter()


# ---------- 公共工具（服务模块复用） ----------
def friend_ids_of(db: Session, user_id: int) -> set:
    """我的好友 id 集合"""
    rows = db.query(Friendship.friend_id).filter(Friendship.user_id == user_id).all()
    return {r[0] for r in rows}


def pending_pairs(db: Session, user_id: int) -> dict:
    """与本人相关的待处理申请：{对方id: 'incoming' 对方申请我 / 'outgoing' 我申请对方}"""
    out = {}
    rows = db.query(FriendRequest).filter(
        FriendRequest.status == "pending",
        or_(FriendRequest.from_id == user_id, FriendRequest.to_id == user_id)).all()
    for r in rows:
        out[r.from_id if r.to_id == user_id else r.to_id] = "incoming" if r.to_id == user_id else "outgoing"
    return out


def are_friends(db: Session, a: int, b: int) -> bool:
    return db.query(Friendship).filter(
        Friendship.user_id == a, Friendship.friend_id == b).first() is not None


def make_friends(db: Session, a: int, b: int):
    """建立双向好友关系（幂等）"""
    for x, y in ((a, b), (b, a)):
        exists = db.query(Friendship).filter(
            Friendship.user_id == x, Friendship.friend_id == y).first()
        if not exists:
            db.add(Friendship(user_id=x, friend_id=y))


def sys_message_one(db: Session, to_id: int, peer_id: int, text: str):
    """给某人发一条系统消息（from_id 记为对方，便于会话按两人过滤；is_system=1 标识）"""
    db.add(Message(from_id=peer_id, to_id=to_id, content=text, is_system=1, is_read=0))


def sys_message(db: Session, a: int, b: int, text: str):
    """系统消息：双方各存一条，两人打开会话都能看到"""
    sys_message_one(db, a, b, text)
    sys_message_one(db, b, a, text)


def _user_brief(u: User) -> dict:
    return {"id": u.id, "username": u.username, "real_name": u.real_name,
            "role": u.role, "avatar": u.avatar}


# ---------- 搜索用户 ----------
@router.get("/friends/search")
def search_users(keyword: str = "", user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    """按账号或姓名搜索用户（排除自己与管理员），带关系状态"""
    kw = (keyword or "").strip()
    if not kw:
        return []
    rows = db.query(User).filter(
        User.id != user.id, User.role != "admin",
        or_(User.username.contains(kw), User.real_name.contains(kw)),
    ).limit(20).all()
    friends = friend_ids_of(db, user.id)
    pend = pending_pairs(db, user.id)
    return [{
        **_user_brief(u),
        # friend已好友 / incoming对方已申请我 / outgoing我已申请对方 / none无关系
        "relation": "friend" if u.id in friends else pend.get(u.id, "none"),
    } for u in rows]


# ---------- 好友申请 ----------
@router.post("/friends/requests")
def send_request(data: FriendRequestBody, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    """发送好友申请（带打招呼消息）"""
    if data.to_user_id == user.id:
        raise HTTPException(status_code=400, detail="不能添加自己为好友")
    target = db.get(User, data.to_user_id)
    if target is None or target.role == "admin":
        raise HTTPException(status_code=404, detail="用户不存在")
    if are_friends(db, user.id, target.id):
        raise HTTPException(status_code=409, detail="你们已经是好友了")
    if pending_pairs(db, user.id).get(target.id):
        raise HTTPException(status_code=409, detail="已有待处理的好友申请，请勿重复发送")

    fr = FriendRequest(
        from_id=user.id, to_id=target.id,
        message=(data.message or "").strip() or "你好，我想加你为好友",
    )
    db.add(fr)
    db.commit()
    db.refresh(fr)
    return {"id": fr.id, "status": fr.status}


@router.get("/friends/requests")
def list_requests(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """我收到的好友申请（待处理）"""
    rows = db.query(FriendRequest).filter(
        FriendRequest.to_id == user.id, FriendRequest.status == "pending",
    ).order_by(FriendRequest.id.desc()).all()
    out = []
    for r in rows:
        d = {"id": r.id, "message": r.message, "created_at": r.created_at}
        if r.from_user:
            d["from_id"] = r.from_user.id
            d["from_username"] = r.from_user.username
            d["from_name"] = r.from_user.real_name
            d["from_role"] = r.from_user.role
            d["from_avatar"] = r.from_user.avatar
        out.append(d)
    return out


@router.get("/friends/requests/count")
def requests_count(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """待处理申请数 + 未读消息数 + 待处理借条数 + 待处理接单邀请数（导航红点用）"""
    from models import ServiceInvite, TimeLoan   # 局部导入避免与 loans/services 模块循环依赖
    req_n = db.query(func.count(FriendRequest.id)).filter(
        FriendRequest.to_id == user.id, FriendRequest.status == "pending").scalar()
    msg_n = db.query(func.count(Message.id)).filter(
        Message.to_id == user.id, Message.is_read == 0).scalar()
    loan_n = db.query(func.count(TimeLoan.id)).filter(
        TimeLoan.lender_id == user.id, TimeLoan.status == "pending").scalar()
    invite_n = db.query(func.count(ServiceInvite.id)).filter(
        ServiceInvite.volunteer_id == user.id, ServiceInvite.status == "pending").scalar()
    return {"requests": req_n, "messages": msg_n, "loans": loan_n, "invites": invite_n}


@router.post("/friends/requests/{req_id}/accept")
def accept_request(req_id: int, data: FriendRequestActionIn = FriendRequestActionIn(),
                   user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """通过好友申请 → 建立双向好友关系 + 自动系统打招呼（可附服务场景说明）"""
    fr = db.get(FriendRequest, req_id)
    if fr is None:
        raise HTTPException(status_code=404, detail="申请不存在")
    if fr.to_id != user.id:
        raise HTTPException(status_code=403, detail="只能处理自己收到的申请")
    if fr.status != "pending":
        raise HTTPException(status_code=409, detail="该申请已处理")

    fr.status = "accepted"
    fr.handled_at = datetime.now()
    make_friends(db, fr.from_id, fr.to_id)
    text = "你们已成为好友，现在可以开始聊天了。"
    if data.context:
        text = f"你们已成为好友。{data.context}，可在此沟通服务细节。"
    sys_message(db, fr.from_id, fr.to_id, text)
    db.commit()
    return {"id": fr.id, "status": fr.status, "friend_id": fr.from_id}


@router.post("/friends/requests/{req_id}/reject")
def reject_request(req_id: int, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    fr = db.get(FriendRequest, req_id)
    if fr is None:
        raise HTTPException(status_code=404, detail="申请不存在")
    if fr.to_id != user.id:
        raise HTTPException(status_code=403, detail="只能处理自己收到的申请")
    if fr.status != "pending":
        raise HTTPException(status_code=409, detail="该申请已处理")
    fr.status = "rejected"
    fr.handled_at = datetime.now()
    db.commit()
    return {"id": fr.id, "status": fr.status}


# ---------- 好友列表 ----------
@router.get("/friends")
def my_friends(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """好友列表：含未读数与最后一条消息，按最近活跃排序"""
    rows = db.query(Friendship).filter(Friendship.user_id == user.id).all()
    out = []
    for f in rows:
        u = f.friend
        if u is None:
            continue
        unread = db.query(func.count(Message.id)).filter(
            Message.to_id == user.id, Message.from_id == u.id, Message.is_read == 0).scalar()
        last = db.query(Message).filter(
            or_(and_(Message.from_id == user.id, Message.to_id == u.id, Message.is_system == 0),
                and_(Message.from_id == u.id, Message.to_id == user.id)),
        ).order_by(Message.id.desc()).first()
        item = {**_user_brief(u), "unread": unread, "became_friend_at": f.created_at}
        item["last_message"] = ("[系统] " + last.content) if (last and last.is_system) else (last.content if last else None)
        item["last_time"] = last.created_at if last else None
        out.append(item)
    out.sort(key=lambda x: x["last_time"] or x["became_friend_at"], reverse=True)
    return out


# ---------- 私信 ----------
@router.post("/messages")
def send_message(data: MessageIn, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    """给好友发消息（仅限好友之间）"""
    if data.to_user_id == user.id:
        raise HTTPException(status_code=400, detail="不能给自己发消息")
    if not are_friends(db, user.id, data.to_user_id):
        raise HTTPException(status_code=403, detail="只能给好友发送消息")
    m = Message(from_id=user.id, to_id=data.to_user_id, content=data.content.strip())
    db.add(m)
    db.commit()
    db.refresh(m)
    return {"id": m.id, "from_id": m.from_id, "to_id": m.to_id,
            "content": m.content, "created_at": m.created_at}


@router.get("/messages/unread-count")
def unread_count(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """未读消息总数（注意：必须声明在 /messages/{friend_id} 之前，否则会被当作路径参数）"""
    n = db.query(func.count(Message.id)).filter(
        Message.to_id == user.id, Message.is_read == 0).scalar()
    return {"count": n}


@router.get("/messages/{friend_id}")
def conversation(friend_id: int, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    """与某位好友的会话记录（同时把对方发来的消息标记为已读）"""
    db.query(Message).filter(
        Message.from_id == friend_id, Message.to_id == user.id,
        Message.is_read == 0).update({"is_read": 1})
    db.commit()
    # 我发出的普通消息 + 发给我的消息（含发给我的系统消息，避免系统消息重复出现）
    rows = db.query(Message).filter(
        or_(and_(Message.from_id == user.id, Message.to_id == friend_id, Message.is_system == 0),
            and_(Message.from_id == friend_id, Message.to_id == user.id)),
    ).order_by(Message.id.asc()).limit(300).all()
    return [{
        "id": m.id, "from_id": m.from_id, "content": m.content,
        "is_system": m.is_system, "created_at": m.created_at,
    } for m in rows]

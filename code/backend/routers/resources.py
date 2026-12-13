# -*- coding: utf-8 -*-
"""资源共享预约接口：浏览/共享/时段查询/预约（冲突检测事务）/取消

时段模型：每日 8:00-20:00，每 2 小时一个时段槽（08:00,10:00,12:00,14:00,16:00,18:00）
预约事务（答辩重点）：
    1. 锁资源行 → 2. 冲突检测（同资源同日期同时段已占用则拒绝）
    3. 锁用户账户校验余额 → 4. 扣减时间分 → 5. 写预约记录（唯一索引兜底）→ 6. 写流水
"""
import uuid
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session

from auth import get_current_user
from database import get_db
from models import (Message, Resource, ResourceBooking, ResourceFavorite,
                    ResourceWaitlist, TimeAccount, TimeTransaction, User)
from resource_categories import RESOURCE_CATEGORIES, validate_category
from schemas import (BookIn, BookingOut, ResourceCategoryListOut, ResourceCategoryOut,
                     ResourceCreateIn, ResourceOut, SlotListOut, SlotOut, WaitlistOut)

router = APIRouter()

SLOT_START = 8     # 起始小时
SLOT_END = 20      # 结束小时
SLOT_HOURS = 2     # 每档时长
RETURN_DIR = Path(__file__).resolve().parent.parent / "media" / "returns"
RETURN_DIR.mkdir(parents=True, exist_ok=True)
ALLOWED_IMG_EXT = {".jpg", ".jpeg", ".png", ".webp"}
MAX_IMG_MB = 5


def _resource_out(r: Resource, favorite_ids: set = None) -> ResourceOut:
    return ResourceOut(
        id=r.id, name=r.name, category=r.category, description=r.description,
        location=r.location, price_per_slot=r.price_per_slot, image=r.image,
        status=r.status, publisher_id=r.publisher_id,
        is_favorite=bool(favorite_ids and r.id in favorite_ids),
    )


def _booking_out(b: ResourceBooking) -> BookingOut:
    now = datetime.now()
    end_dt = datetime.combine(b.booking_date, b.end_time)
    overdue = b.status == "booked" and now > end_dt
    late_return = bool(b.status == "returned" and b.returned_at and b.returned_at > end_dt)
    return BookingOut(
        id=b.id, resource_id=b.resource_id,
        resource_name=b.resource.name if b.resource else None,
        resource_category=b.resource.category if b.resource else None,
        resource_image=b.resource.image if b.resource else None,
        resource_location=b.resource.location if b.resource else None,
        booking_date=b.booking_date, start_time=b.start_time, end_time=b.end_time,
        cost=b.cost, status=b.status,
        returned_at=b.returned_at, return_photo=b.return_photo,
        return_note=b.return_note, return_condition=b.return_condition,
        return_review_note=b.return_review_note,
        return_reviewed_at=b.return_reviewed_at,
        overdue=overdue, late_return=late_return,
        created_at=b.created_at,
    )


def _admin_user(db: Session):
    return db.query(User).filter(User.role == "admin", User.is_system == 0).first()


def _notify_next_waitlist(db: Session, resource_id: int, booking_date, start_time) -> bool:
    """有人取消预约后，通知该时段排队最早的一位候补用户。"""
    w = db.query(ResourceWaitlist).filter(
        ResourceWaitlist.resource_id == resource_id,
        ResourceWaitlist.booking_date == booking_date,
        ResourceWaitlist.start_time == start_time,
        ResourceWaitlist.status == "waiting",
    ).order_by(ResourceWaitlist.created_at).with_for_update().first()
    if w is None:
        return False
    w.status = "notified"
    w.notified_at = datetime.now()
    r = db.get(Resource, resource_id)
    admin = _admin_user(db)
    db.add(Message(
        from_id=admin.id if admin else None, to_id=w.user_id,
        content=f"【资源候补通知】你候补的「{r.name if r else '共享资源'}」"
                f"{booking_date} {start_time.strftime('%H:%M')} 时段已空出，请尽快前往「资源预约」预约。",
        is_system=1, is_read=0,
    ))
    db.commit()
    return True


def scan_overdue_bookings(db: Session) -> int:
    """定时任务：扫到超过预约时段仍未归还的资源，给预约人发一次站内提醒。"""
    now = datetime.now()
    rows = db.query(ResourceBooking).filter(
        ResourceBooking.status == "booked",
        ResourceBooking.overdue_reminded_at.is_(None),
    ).all()
    admin = _admin_user(db)
    count = 0
    for b in rows:
        end_dt = datetime.combine(b.booking_date, b.end_time)
        if now <= end_dt:
            continue
        db.add(Message(
            from_id=admin.id if admin else None, to_id=b.user_id,
            content=f"【资源归还提醒】你预约的「{b.resource.name if b.resource else '共享资源'}」"
                    f"{b.booking_date} {b.start_time.strftime('%H:%M')}-{b.end_time.strftime('%H:%M')} 已超过归还时间，请尽快归还并上传归还照片。",
            is_system=1, is_read=0,
        ))
        b.overdue_reminded_at = now
        count += 1
    if count:
        db.commit()
    return count


@router.get("/resources", response_model=list[ResourceOut])
def list_resources(category: str = None, keyword: str = None,
                   user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """资源列表（仅展示已上架且已过审）"""
    q = db.query(Resource).filter(Resource.status == 1, Resource.audit_status == 1)
    if category:
        q = q.filter(Resource.category == category)
    if keyword:
        q = q.filter(Resource.name.contains(keyword))
    favorite_ids = {row[0] for row in db.query(ResourceFavorite.resource_id).filter(
        ResourceFavorite.user_id == user.id).all()}
    return [_resource_out(r, favorite_ids)
            for r in q.order_by(Resource.created_at.desc()).all()]


@router.get("/resources/categories", response_model=ResourceCategoryListOut)
def list_resource_categories(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """资源分类及在架数量（必须声明在 /resources/{res_id} 之前，避免被路径参数吞掉）"""
    rows = db.query(Resource.category, func.count(Resource.id)).filter(
        Resource.status == 1, Resource.audit_status == 1,
    ).group_by(Resource.category).all()
    counts = {name: int(cnt) for name, cnt in rows}
    return ResourceCategoryListOut(
        total=sum(counts.values()),
        categories=[ResourceCategoryOut(**c, count=counts.get(c["name"], 0))
                    for c in RESOURCE_CATEGORIES],
    )


@router.get("/resources/{res_id}", response_model=ResourceOut)
def get_resource(res_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = db.get(Resource, res_id)
    if r is None:
        raise HTTPException(status_code=404, detail="资源不存在")
    fav = db.query(ResourceFavorite).filter(
        ResourceFavorite.user_id == user.id,
        ResourceFavorite.resource_id == res_id).first()
    return _resource_out(r, {res_id} if fav else set())


@router.post("/resources/{res_id}/favorite")
def add_favorite(res_id: int, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    """收藏常用资源（收藏后列表置顶）"""
    r = db.get(Resource, res_id)
    if r is None:
        raise HTTPException(status_code=404, detail="资源不存在")
    exists = db.query(ResourceFavorite).filter(
        ResourceFavorite.user_id == user.id,
        ResourceFavorite.resource_id == res_id).first()
    if exists is None:
        db.add(ResourceFavorite(user_id=user.id, resource_id=res_id))
        db.commit()
    return {"favorited": True}


@router.delete("/resources/{res_id}/favorite")
def remove_favorite(res_id: int, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    db.query(ResourceFavorite).filter(
        ResourceFavorite.user_id == user.id,
        ResourceFavorite.resource_id == res_id).delete()
    db.commit()
    return {"favorited": False}


@router.post("/resources/{res_id}/waitlist")
def join_waitlist(res_id: int, data: BookIn,
                  user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    """时段已约满时加入候补；有人取消后按排队顺序通知"""
    r = db.get(Resource, res_id)
    if r is None or r.status != 1 or r.audit_status != 1:
        raise HTTPException(status_code=404, detail="资源不存在或不可预约")
    if data.date < date.today():
        raise HTTPException(status_code=400, detail="不能候补过去的日期")

    occupied = db.query(ResourceBooking).filter(
        ResourceBooking.resource_id == res_id,
        ResourceBooking.booking_date == data.date,
        ResourceBooking.start_time == data.start_time,
        ResourceBooking.status.in_(["booked", "finished", "returned"]),
    ).first()
    if occupied is None:
        raise HTTPException(status_code=400, detail="该时段尚可直接预约，无需候补")
    if occupied.user_id == user.id:
        raise HTTPException(status_code=400, detail="该时段是你自己的预约")

    existing = db.query(ResourceWaitlist).filter(
        ResourceWaitlist.resource_id == res_id,
        ResourceWaitlist.user_id == user.id,
        ResourceWaitlist.booking_date == data.date,
        ResourceWaitlist.start_time == data.start_time,
    ).first()
    if existing and existing.status in ("waiting", "notified"):
        raise HTTPException(status_code=409, detail="你已在该时段的候补队列中")
    if existing:
        # 取消/已转预约/已失效后重新候补：复用同一行，避免唯一索引冲突
        existing.status = "waiting"
        existing.created_at = datetime.now()
        existing.notified_at = None
        w = existing
    else:
        w = ResourceWaitlist(
            resource_id=res_id, user_id=user.id,
            booking_date=data.date, start_time=data.start_time, status="waiting",
        )
        db.add(w)
    db.commit()
    db.refresh(w)
    return {"id": w.id, "status": w.status, "message": "已加入候补，有人取消时会通知你"}


@router.get("/bookings/waitlist/mine", response_model=list[WaitlistOut])
def my_waitlist(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(ResourceWaitlist).filter(
        ResourceWaitlist.user_id == user.id,
    ).order_by(ResourceWaitlist.created_at.desc()).all()
    return [WaitlistOut(
        id=w.id, resource_id=w.resource_id,
        resource_name=w.resource.name if w.resource else None,
        resource_category=w.resource.category if w.resource else None,
        resource_image=w.resource.image if w.resource else None,
        booking_date=w.booking_date, start_time=w.start_time,
        status=w.status, created_at=w.created_at, notified_at=w.notified_at,
    ) for w in rows]


@router.delete("/bookings/waitlist/{waitlist_id}")
def cancel_waitlist(waitlist_id: int, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    w = db.get(ResourceWaitlist, waitlist_id)
    if w is None or w.user_id != user.id:
        raise HTTPException(status_code=404, detail="候补记录不存在")
    if w.status in ("waiting", "notified"):
        w.status = "cancelled"
        db.commit()
    return {"message": "已取消候补"}


@router.post("/resources", response_model=ResourceOut)
def share_resource(data: ResourceCreateIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """用户共享闲置资源（提交后待管理员审核）"""
    try:
        category = validate_category(data.category)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    r = Resource(
        name=data.name, category=category, description=data.description,
        location=data.location, image=(data.image or "").strip() or None,
        price_per_slot=data.price_per_slot,
        publisher_id=user.id, audit_status=0, status=1,
    )
    db.add(r)
    db.commit()
    db.refresh(r)
    return _resource_out(r)


@router.get("/resources/{res_id}/slots", response_model=SlotListOut)
def resource_slots(res_id: int, d: date = Query(..., alias="date"),
                   user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """查某日可用时段：已占用/可预约一目了然（前端日历组件的数据源）"""
    r = db.get(Resource, res_id)
    if r is None:
        raise HTTPException(status_code=404, detail="资源不存在")
    booked = set()
    rows = db.query(ResourceBooking.start_time).filter(
        ResourceBooking.resource_id == res_id,
        ResourceBooking.booking_date == d,
        ResourceBooking.status.in_(["booked", "returned", "finished"]),
    ).all()
    for (st,) in rows:
        booked.add(st.strftime("%H:%M"))

    today = date.today()
    slots = []
    cursor = datetime.combine(d, time(SLOT_START))
    while cursor.hour < SLOT_END:
        start = cursor.time().strftime("%H:%M")
        end = (cursor + timedelta(hours=SLOT_HOURS)).time().strftime("%H:%M")
        if start in booked:
            st = "occupied"
        elif d < today or (d == today and cursor.time() <= datetime.now().time()):
            st = "past"
        else:
            st = "free"
        slots.append(SlotOut(start=start, end=end, status=st))
        cursor += timedelta(hours=SLOT_HOURS)
    return SlotListOut(date=d, price_per_slot=r.price_per_slot, slots=slots)


@router.post("/resources/{res_id}/book", response_model=BookingOut)
def book_resource(res_id: int, data: BookIn, user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    """预约资源：核心事务（冲突检测 + 余额校验 + 双重扣减）"""
    # 1. 行级锁锁定资源行
    r = db.query(Resource).filter(Resource.id == res_id).with_for_update().first()
    if r is None:
        raise HTTPException(status_code=404, detail="资源不存在")
    if r.status != 1 or r.audit_status != 1:
        raise HTTPException(status_code=409, detail="该资源当前不可预约")

    # 2. 时段合法性校验
    if data.start_time.hour < SLOT_START or data.start_time.hour >= SLOT_END:
        raise HTTPException(status_code=400, detail="可预约时段为 8:00-20:00")
    end_time = (datetime.combine(data.date, data.start_time) + timedelta(hours=SLOT_HOURS)).time()
    if data.date < date.today():
        raise HTTPException(status_code=400, detail="不能预约过去的日期")

    # 3. 冲突检测：同资源同日期同开始时段已占用则拒绝
    exists = db.query(ResourceBooking).filter(
        ResourceBooking.resource_id == res_id,
        ResourceBooking.booking_date == data.date,
        ResourceBooking.start_time == data.start_time,
        ResourceBooking.status.in_(["booked", "returned", "finished"]),
    ).with_for_update().first()
    if exists:
        raise HTTPException(status_code=409, detail="该时段已被预约，请选择其他时段")

    # 4. 行级锁锁定用户账户，校验余额
    account = db.query(TimeAccount).filter(
        TimeAccount.user_id == user.id).with_for_update().first()
    if account is None:
        account = TimeAccount(user_id=user.id, balance=0)
        db.add(account)
        db.flush()
    cost = r.price_per_slot
    if account.balance < cost:
        raise HTTPException(status_code=400, detail=f"时间分余额不足（当前 {account.balance} 分，需 {cost} 分）")

    # 5. 双重扣减：账户扣分 + 写预约记录 + 写流水（同一事务）
    account.balance -= cost
    account.version += 1
    booking = ResourceBooking(
        resource_id=res_id, user_id=user.id, booking_date=data.date,
        start_time=data.start_time, end_time=end_time, cost=cost, status="booked",
    )
    db.add(booking)
    db.flush()
    # 如果本人候补过该时段，预约成功后标记为已转预约
    db.query(ResourceWaitlist).filter(
        ResourceWaitlist.resource_id == res_id,
        ResourceWaitlist.user_id == user.id,
        ResourceWaitlist.booking_date == data.date,
        ResourceWaitlist.start_time == data.start_time,
        ResourceWaitlist.status.in_(["waiting", "notified"]),
    ).update({"status": "converted"}, synchronize_session=False)
    db.add(TimeTransaction(
        user_id=user.id, amount=-cost, balance_after=account.balance,
        type="spend_resource", ref_type="resource", ref_id=booking.id,
        remark=f"预约资源：{r.name}（{data.date} {data.start_time}）",
    ))
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(status_code=409, detail="该时段刚被他人预约，请刷新后重选")
    db.refresh(booking)
    return _booking_out(booking)


@router.get("/bookings/mine", response_model=list[BookingOut])
def my_bookings(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """我的预约记录"""
    rows = db.query(ResourceBooking).filter(ResourceBooking.user_id == user.id) \
        .order_by(ResourceBooking.booking_date.desc(), ResourceBooking.start_time.desc()).all()
    return [_booking_out(b) for b in rows]


@router.post("/bookings/{booking_id}/return", response_model=BookingOut)
async def return_booking(booking_id: int,
                         file: UploadFile = File(..., description="归还照片"),
                         returned_at: Optional[datetime] = Form(default=None),
                         note: Optional[str] = Form(default=None, max_length=255),
                         user: User = Depends(get_current_user),
                         db: Session = Depends(get_db)):
    """归还资源：记录实际归还时间 + 上传物件照片，供社区留档、避免损坏纠纷。"""
    booking = db.query(ResourceBooking).filter(
        ResourceBooking.id == booking_id).with_for_update().first()
    if booking is None:
        raise HTTPException(status_code=404, detail="预约记录不存在")
    if booking.user_id != user.id:
        raise HTTPException(status_code=403, detail="无权归还该预约")
    if booking.status == "returned":
        raise HTTPException(status_code=409, detail="该预约已经归还")
    if booking.status != "booked":
        raise HTTPException(status_code=409, detail="当前状态不可归还")

    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_IMG_EXT:
        raise HTTPException(status_code=400, detail="归还照片仅支持 jpg/jpeg/png/webp 格式")
    content = await file.read()
    if len(content) > MAX_IMG_MB * 1024 * 1024:
        raise HTTPException(status_code=400, detail=f"归还照片不能超过 {MAX_IMG_MB}MB")
    if not content:
        raise HTTPException(status_code=400, detail="请上传归还照片")

    now = datetime.now()
    if returned_at is None:
        returned_at = now
    elif returned_at.tzinfo is not None:
        returned_at = returned_at.replace(tzinfo=None)
    if returned_at > now + timedelta(minutes=5):
        raise HTTPException(status_code=400, detail="归还时间不能晚于当前时间")

    fname = f"b{booking.id}_{uuid.uuid4().hex[:10]}{ext}"
    (RETURN_DIR / fname).write_bytes(content)
    booking.status = "returned"
    booking.returned_at = returned_at
    booking.return_photo = "/media/returns/" + fname
    booking.return_note = (note or "").strip()[:255] or None
    db.commit()
    db.refresh(booking)
    return _booking_out(booking)


@router.post("/bookings/{booking_id}/cancel", response_model=BookingOut)
def cancel_booking(booking_id: int, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    """取消预约：释放时段 + 退回时间分（同一事务）"""
    booking = db.query(ResourceBooking).filter(
        ResourceBooking.id == booking_id).with_for_update().first()
    if booking is None:
        raise HTTPException(status_code=404, detail="预约记录不存在")
    if booking.user_id != user.id and user.role != "admin":
        raise HTTPException(status_code=403, detail="无权取消该预约")
    if booking.status != "booked":
        raise HTTPException(status_code=409, detail="当前状态不可取消")
    account = db.query(TimeAccount).filter(
        TimeAccount.user_id == booking.user_id).with_for_update().first()
    account.balance += booking.cost
    account.version += 1
    booking.status = "cancelled"
    db.add(TimeTransaction(
        user_id=booking.user_id, amount=booking.cost, balance_after=account.balance,
        type="refund", ref_type="resource", ref_id=booking.id,
        remark=f"取消预约退款：{booking.resource.name if booking.resource else ''}",
    ))
    db.commit()
    db.refresh(booking)
    # 释放时段后，按排队顺序通知一位候补用户
    _notify_next_waitlist(db, booking.resource_id, booking.booking_date, booking.start_time)
    return _booking_out(booking)

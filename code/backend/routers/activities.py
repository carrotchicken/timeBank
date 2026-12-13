# -*- coding: utf-8 -*-
"""社区活动与接龙报名接口（微信"群接龙"式）

业务流程：
    管理员/居民发起活动（居民发起需管理员审核，管理员发起直接发布）
      → 居民接龙报名（可备注、可认领志愿岗位；人数上限满员即止）
      → 活动开始：定时任务把"报名中"流转为"进行中"，同时截止报名
      → 发起人上传活动照片（活动相册）
      → 活动结束：发起人勾选实际到场的志愿者 → 由公共蓄水池统一发放志愿补助（同一事务）

并发与一致性设计：
- 抢名额：报名时对活动行加行级锁（with_for_update）后重查人数，再插入报名记录；
  唯一索引 uk_act_user 兜底防止重复报名；
- 补助发放：结束结算前先校验蓄水池余额（总额校验），随后逐人转账（同一事务提交），
  活动表 settled_at 标记防重复结算。
"""
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from auth import get_current_user, require_role
from database import get_db
from models import Activity, ActivityPhoto, ActivitySignup, TimeAccount, User
from routers.pool import _pool_user, _transfer
from routers.volunteers import get_valid_qualification
from schemas import ActivityAuditIn, ActivityCreateIn, ActivityFinishIn, ActivitySignupIn

router = APIRouter()
admin_router = APIRouter(dependencies=[Depends(require_role("admin"))])

MEDIA_DIR = Path(__file__).resolve().parent.parent / "media" / "activities"
MEDIA_DIR.mkdir(parents=True, exist_ok=True)
ALLOWED_IMG_EXT = {".jpg", ".jpeg", ".png", ".webp"}
MAX_IMG_MB = 5
MAX_PHOTOS = 20

CATEGORIES = ["文体娱乐", "健康义诊", "节日聚会", "学习讲座", "志愿服务", "其他"]
STATUS_ORDER = {"signup": 0, "ongoing": 1, "finished": 2, "cancelled": 3}

# 前端 Date.toISOString() 会带 UTC 时区（如 2026-12-10T02:00:00Z）；
# 数据库 DATETIME 是本地时间（中国标准时间 UTC+8，无夏令时）。
CN_TZ = timezone(timedelta(hours=8))


def _local_naive(dt: datetime) -> datetime:
    """把带时区的 datetime 转成中国本地时间的 naive datetime。"""
    if dt.tzinfo is None:
        return dt
    return dt.astimezone(CN_TZ).replace(tzinfo=None)


def advance_activities(db: Session) -> int:
    """定时任务：把已到开始时间的"报名中"活动流转为"进行中"（同时截止报名）"""
    now = datetime.now()
    n = db.query(Activity).filter(
        Activity.audit_status == 1, Activity.status == "signup",
        Activity.start_time <= now).update({"status": "ongoing"})
    if n:
        db.commit()
    return n


def _counts(db: Session, activity_ids) -> dict:
    """批量统计报名人数与志愿者人数 {activity_id: (报名数, 志愿者数)}"""
    if not activity_ids:
        return {}
    rows = db.query(
        ActivitySignup.activity_id,
        func.count(ActivitySignup.id),
        func.coalesce(func.sum(ActivitySignup.is_volunteer), 0),
    ).filter(ActivitySignup.activity_id.in_(list(activity_ids))
             ).group_by(ActivitySignup.activity_id).all()
    return {r[0]: (r[1], int(r[2])) for r in rows}


def _signup_out(s: ActivitySignup, seq: int = None) -> dict:
    return {
        "id": s.id, "seq": seq,
        "activity_id": s.activity_id, "user_id": s.user_id,
        "user_name": s.user.real_name if s.user else None,
        "username": s.user.username if s.user else None,
        "is_volunteer": bool(s.is_volunteer),
        "remark": s.remark,
        "attended": bool(s.attended), "rewarded": bool(s.rewarded),
        "created_at": s.created_at,
    }


def _activity_out(db: Session, a: Activity, me: User = None,
                  counts: dict = None, my_signup: ActivitySignup = None,
                  with_detail: bool = False) -> dict:
    c = (counts or {}).get(a.id) or (0, 0)
    out = {
        "id": a.id,
        "organizer_id": a.organizer_id,
        "organizer_name": a.organizer.real_name if a.organizer else None,
        "title": a.title, "category": a.category, "description": a.description,
        "location": a.location, "start_time": a.start_time,
        "capacity": a.capacity,
        "signup_count": c[0], "volunteer_count": c[1],
        "need_volunteer": bool(a.need_volunteer),
        "allow_elder_volunteer": bool(a.allow_elder_volunteer),
        "volunteer_slots": a.volunteer_slots,
        "volunteer_reward": int(a.volunteer_reward),
        "volunteer_desc": a.volunteer_desc,
        "audit_status": a.audit_status, "audit_remark": a.audit_remark,
        "status": a.status, "settled_at": a.settled_at,
        "created_at": a.created_at,
        "is_organizer": bool(me and me.id == a.organizer_id),
        "my_signup": _signup_out(my_signup) if my_signup else None,
    }
    if with_detail:
        signups = db.query(ActivitySignup).options(
            joinedload(ActivitySignup.user)).filter(
            ActivitySignup.activity_id == a.id).order_by(ActivitySignup.id.asc()).all()
        out["signups"] = [_signup_out(s, i + 1) for i, s in enumerate(signups)]
        photos = db.query(ActivityPhoto).options(joinedload(ActivityPhoto.uploader)).filter(
            ActivityPhoto.activity_id == a.id).order_by(ActivityPhoto.id.asc()).all()
        out["photos"] = [{
            "id": p.id, "path": "/media/" + p.path,
            "uploader_name": p.uploader.real_name if p.uploader else None,
            "created_at": p.created_at,
        } for p in photos]
    return out


def _load(db: Session, activity_id: int) -> Activity:
    a = db.query(Activity).options(joinedload(Activity.organizer)).filter(
        Activity.id == activity_id).first()
    if a is None:
        raise HTTPException(status_code=404, detail="活动不存在")
    return a


# ---------------- 用户端 ----------------
@router.get("/activities")
def list_activities(category: str = None, status: str = None, keyword: str = None,
                    user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """活动列表：报名中/进行中排前面（按开始时间升序），已结束的在后面"""
    q = db.query(Activity).options(joinedload(Activity.organizer)).filter(Activity.audit_status == 1)
    if category:
        q = q.filter(Activity.category == category)
    if status:
        q = q.filter(Activity.status == status)
    rows = q.limit(200).all()
    if keyword:
        rows = [a for a in rows if keyword in a.title]
    counts = _counts(db, [a.id for a in rows])
    mine = {s.activity_id: s for s in db.query(ActivitySignup).filter(
        ActivitySignup.user_id == user.id,
        ActivitySignup.activity_id.in_([a.id for a in rows] or [0])).all()}
    items = [_activity_out(db, a, user, counts, mine.get(a.id)) for a in rows]
    upcoming = [i for i in items if i["status"] in ("signup", "ongoing")]
    upcoming.sort(key=lambda x: x["start_time"])
    done = [i for i in items if i["status"] not in ("signup", "ongoing")]
    done.sort(key=lambda x: x["start_time"], reverse=True)
    return upcoming + done


@router.get("/activities/mine")
def my_activities(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """我发起的 / 我报名的"""
    organized = db.query(Activity).options(joinedload(Activity.organizer)).filter(
        Activity.organizer_id == user.id).order_by(Activity.id.desc()).all()
    joined_rows = db.query(ActivitySignup).filter(
        ActivitySignup.user_id == user.id).order_by(ActivitySignup.id.desc()).all()
    joined = db.query(Activity).options(joinedload(Activity.organizer)).filter(
        Activity.id.in_([s.activity_id for s in joined_rows] or [0])).all()
    joined_map = {s.activity_id: s for s in joined_rows}
    counts = _counts(db, [a.id for a in organized] + [a.id for a in joined])
    return {
        "organized": [_activity_out(db, a, user, counts, joined_map.get(a.id))
                      for a in organized if a.organizer_id == user.id],
        "joined": [_activity_out(db, a, user, counts, joined_map.get(a.id)) for a in joined],
    }


@router.get("/activities/categories")
def activity_categories(user: User = Depends(get_current_user)):
    return CATEGORIES


@router.get("/activities/{activity_id}")
def activity_detail(activity_id: int, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    """活动详情：含接龙名单（带序号）、志愿岗位与活动相册"""
    a = _load(db, activity_id)
    if a.audit_status != 1 and a.organizer_id != user.id and user.role != "admin":
        raise HTTPException(status_code=403, detail="该活动尚未通过审核")
    my_signup = db.query(ActivitySignup).filter(
        ActivitySignup.activity_id == activity_id, ActivitySignup.user_id == user.id).first()
    return _activity_out(db, a, user, _counts(db, [a.id]), my_signup, with_detail=True)


@router.post("/activities")
def create_activity(data: ActivityCreateIn, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    """发起活动（居民发起需管理员审核；管理员发起直接发布）"""
    if data.category not in CATEGORIES:
        raise HTTPException(status_code=400, detail="请选择有效的活动分类")
    start_time = _local_naive(data.start_time)
    if start_time <= datetime.now():
        raise HTTPException(status_code=400, detail="活动开始时间必须晚于当前时间")
    if data.need_volunteer and data.volunteer_slots < 1:
        raise HTTPException(status_code=400, detail="招募志愿者时请设置志愿岗位数（至少1个）")
    if data.capacity and data.need_volunteer and data.volunteer_slots > data.capacity:
        raise HTTPException(status_code=400, detail="志愿岗位数不能超过人数上限")

    a = Activity(
        organizer_id=user.id, title=data.title.strip(), category=data.category,
        description=(data.description or "").strip() or None,
        location=data.location.strip(), start_time=start_time,
        capacity=data.capacity,
        need_volunteer=1 if data.need_volunteer else 0,
        allow_elder_volunteer=1 if (data.need_volunteer and data.allow_elder_volunteer) else 0,
        volunteer_slots=data.volunteer_slots if data.need_volunteer else 0,
        volunteer_reward=data.volunteer_reward if data.need_volunteer else 0,
        volunteer_desc=(data.volunteer_desc or "").strip() or None,
        audit_status=1 if user.role == "admin" else 0,
        status="signup",
    )
    db.add(a)
    db.commit()
    db.refresh(a)
    tip = "活动已发布，欢迎大家接龙报名" if a.audit_status == 1 else "活动已提交，等待管理员审核"
    return {"id": a.id, "audit_status": a.audit_status, "message": tip}


@router.post("/activities/{activity_id}/signup")
def signup(activity_id: int, data: ActivitySignupIn,
           user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """接龙报名（行级锁防超员；可认领志愿岗位）"""
    # 行级锁锁定活动行：并发报名时人数校验与插入在同一事务内串行执行
    a = db.query(Activity).filter(Activity.id == activity_id).with_for_update().first()
    if a is None:
        raise HTTPException(status_code=404, detail="活动不存在")
    if a.audit_status != 1:
        raise HTTPException(status_code=409, detail="该活动尚未通过审核")
    if a.status != "signup" or a.start_time <= datetime.now():
        raise HTTPException(status_code=409, detail="活动已开始或已结束，报名已截止")
    if a.organizer_id == user.id:
        raise HTTPException(status_code=400, detail="您是活动发起人，无需报名")
    exists = db.query(ActivitySignup).filter(
        ActivitySignup.activity_id == activity_id,
        ActivitySignup.user_id == user.id).first()
    if exists:
        raise HTTPException(status_code=409, detail="您已接龙报名过该活动")

    total, volunteers = _counts(db, [activity_id]).get(activity_id, (0, 0))
    if a.capacity and total >= a.capacity:
        raise HTTPException(status_code=409, detail=f"报名人数已满（{a.capacity} 人）")
    if data.is_volunteer:
        if not a.need_volunteer:
            raise HTTPException(status_code=400, detail="该活动不招募志愿者")
        # 老人认领活动志愿岗：需持有有效银龄志愿者资格，或活动明确开放银龄参与（低风险）
        if user.role == "elder" and get_valid_qualification(db, user.id) is None \
                and not a.allow_elder_volunteer:
            raise HTTPException(
                status_code=400,
                detail="该活动未开放银龄志愿岗，且您尚未取得银龄志愿者资格；可先正常接龙参加活动")
        if volunteers >= a.volunteer_slots:
            raise HTTPException(status_code=409, detail=f"志愿岗位已满（{a.volunteer_slots} 个）")

    s = ActivitySignup(activity_id=activity_id, user_id=user.id,
                       is_volunteer=1 if data.is_volunteer else 0,
                       remark=(data.remark or "").strip() or None)
    db.add(s)
    db.commit()
    db.refresh(s)
    tip = "已认领志愿岗位，活动当天请准时到场" if s.is_volunteer else "接龙成功，欢迎参加活动"
    return {"message": tip, "signup": _signup_out(s, total + 1)}


@router.post("/activities/{activity_id}/leave")
def leave(activity_id: int, user: User = Depends(get_current_user),
          db: Session = Depends(get_db)):
    """取消报名（活动开始前可取消）"""
    a = db.get(Activity, activity_id)
    if a is None:
        raise HTTPException(status_code=404, detail="活动不存在")
    if a.status != "signup" or a.start_time <= datetime.now():
        raise HTTPException(status_code=409, detail="活动已开始，无法取消报名")
    s = db.query(ActivitySignup).filter(
        ActivitySignup.activity_id == activity_id,
        ActivitySignup.user_id == user.id).first()
    if s is None:
        raise HTTPException(status_code=404, detail="您没有报名该活动")
    db.delete(s)
    db.commit()
    return {"message": "已取消报名"}


@router.post("/activities/{activity_id}/finish")
def finish(activity_id: int, data: ActivityFinishIn,
           user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """结束活动：确认到场志愿者并由公共蓄水池发放志愿补助（同一事务，防重复结算）"""
    a = db.query(Activity).filter(Activity.id == activity_id).with_for_update().first()
    if a is None:
        raise HTTPException(status_code=404, detail="活动不存在")
    if a.organizer_id != user.id and user.role != "admin":
        raise HTTPException(status_code=403, detail="只有发起人或管理员可以结束活动")
    if a.status not in ("signup", "ongoing"):
        raise HTTPException(status_code=409, detail="活动已结束或已取消")
    if a.start_time > datetime.now():
        raise HTTPException(status_code=409, detail="活动尚未开始，不能结束")
    if a.settled_at is not None:
        raise HTTPException(status_code=409, detail="该活动已结算过，不能重复发放")

    reward = int(a.volunteer_reward or 0)
    volunteers = []
    if data.volunteer_ids:
        volunteers = db.query(ActivitySignup).filter(
            ActivitySignup.id.in_(data.volunteer_ids),
            ActivitySignup.activity_id == a.id,
            ActivitySignup.is_volunteer == 1,
            ActivitySignup.rewarded == 0).all()
        if len(volunteers) != len(set(data.volunteer_ids)):
            raise HTTPException(status_code=400, detail="志愿者名单有误（可能包含已发放或非志愿者记录）")

    total_reward = 0
    if volunteers and reward > 0:
        total_reward = reward * len(volunteers)
        pool = _pool_user(db)
        # 先做总额校验（便于给出友好提示），逐笔转账时 _transfer 内还会再校验一次余额
        pool_balance = db.query(TimeAccount.balance).filter(
            TimeAccount.user_id == pool.id).scalar() or 0
        if pool_balance < total_reward:
            raise HTTPException(
                status_code=400,
                detail=f"蓄水池余额不足（当前 {pool_balance} 分，本次需发放 {total_reward} 分），"
                       f"请先向蓄水池捐赠后再结算")
        for s in volunteers:
            _transfer(
                db, pool.id, s.user_id, a.volunteer_reward,
                payer_txn=dict(type="pool_grant", ref_type="activity", ref_id=a.id,
                               remark=f"社区活动志愿补助：《{a.title}》（{len(volunteers)} 名志愿者，发起人【{user.real_name}】确认）"),
                payee_txn=dict(type="pool_grant", ref_type="activity", ref_id=a.id,
                               remark=f"社区活动志愿补助：《{a.title}》（公共蓄水池发放）"),
            )
            s.rewarded = 1
            s.attended = 1
    elif volunteers:
        for s in volunteers:
            s.attended = 1      # 补助为 0 的活动只记录到场

    a.status = "finished"
    a.settled_at = datetime.now()
    db.commit()
    msg = f"活动已结束（{len(volunteers)} 名志愿者到场）"
    if total_reward > 0:
        msg += f"，已从公共蓄水池发放志愿补助共 {total_reward} 分"
    return {"message": msg, "rewarded_count": len(volunteers), "total_reward": total_reward}


@router.post("/activities/{activity_id}/cancel")
def cancel_activity(activity_id: int, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    """取消活动（发起人或管理员；已结算的活动不可取消）"""
    a = db.get(Activity, activity_id)
    if a is None:
        raise HTTPException(status_code=404, detail="活动不存在")
    if a.organizer_id != user.id and user.role != "admin":
        raise HTTPException(status_code=403, detail="只有发起人或管理员可以取消活动")
    if a.status in ("finished", "cancelled"):
        raise HTTPException(status_code=409, detail="活动已结束或已取消")
    a.status = "cancelled"
    db.commit()
    return {"message": "活动已取消，已报名的居民请留意通知"}


@router.post("/activities/{activity_id}/photos")
async def upload_photos(activity_id: int,
                        files: List[UploadFile] = File(...),
                        user: User = Depends(get_current_user),
                        db: Session = Depends(get_db)):
    """上传活动照片（发起人或管理员；活动开始后可上传）"""
    a = db.get(Activity, activity_id)
    if a is None:
        raise HTTPException(status_code=404, detail="活动不存在")
    if a.organizer_id != user.id and user.role != "admin":
        raise HTTPException(status_code=403, detail="只有发起人可以上传活动照片")
    if a.status not in ("ongoing", "finished"):
        raise HTTPException(status_code=409, detail="活动开始后才能上传照片")
    existing = db.query(func.count(ActivityPhoto.id)).filter(
        ActivityPhoto.activity_id == activity_id).scalar() or 0
    if existing + len(files) > MAX_PHOTOS:
        raise HTTPException(status_code=400, detail=f"每个活动最多上传 {MAX_PHOTOS} 张照片")

    saved = 0
    for f in files:
        ext = Path(f.filename or "").suffix.lower()
        if ext not in ALLOWED_IMG_EXT:
            raise HTTPException(status_code=400, detail="仅支持 jpg/jpeg/png/webp 图片")
        data = await f.read()
        if len(data) > MAX_IMG_MB * 1024 * 1024:
            raise HTTPException(status_code=400, detail=f"单张图片不能超过 {MAX_IMG_MB}MB")
        fname = uuid.uuid4().hex + ext
        (MEDIA_DIR / fname).write_bytes(data)
        db.add(ActivityPhoto(activity_id=activity_id, uploader_id=user.id,
                             path="activities/" + fname))
        saved += 1
    db.commit()
    return {"message": f"已上传 {saved} 张活动照片"}


# ---------------- 管理端 ----------------
@admin_router.get("/activities/pending")
def pending_activities(db: Session = Depends(get_db)):
    """待审核的活动列表"""
    rows = db.query(Activity).options(joinedload(Activity.organizer)).filter(
        Activity.audit_status == 0).order_by(Activity.id.desc()).all()
    counts = _counts(db, [a.id for a in rows])
    return [_activity_out(db, a, None, counts) for a in rows]


@admin_router.post("/activities/{activity_id}/audit")
def audit_activity(activity_id: int, data: ActivityAuditIn,
                   admin: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    """审核活动（驳回必须填写原因，发起人可见）"""
    a = db.get(Activity, activity_id)
    if a is None:
        raise HTTPException(status_code=404, detail="活动不存在")
    if a.audit_status != 0:
        raise HTTPException(status_code=409, detail="该活动已审核")
    if not data.approve and not (data.remark or "").strip():
        raise HTTPException(status_code=400, detail="驳回必须填写原因")
    a.audit_status = 1 if data.approve else 2
    a.audit_remark = (data.remark or "").strip() or None
    db.commit()
    return {"id": a.id, "audit_status": a.audit_status, "audit_remark": a.audit_remark}


@admin_router.post("/activities/advance")
def manual_advance(db: Session = Depends(get_db)):
    """手动触发活动状态流转（答辩演示用：不必等定时任务）"""
    n = advance_activities(db)
    return {"advanced": n, "message": f"已将 {n} 场到期活动流转为\"进行中\""}


@admin_router.post("/activities/{activity_id}/start")
def force_start(activity_id: int, db: Session = Depends(get_db)):
    """【演示用】立即开始某场活动：把开始时间改为当前并流转为"进行中"
    （真实场景由定时任务在到达开始时间后自动流转，无需此接口）"""
    a = db.get(Activity, activity_id)
    if a is None:
        raise HTTPException(status_code=404, detail="活动不存在")
    if a.status != "signup":
        raise HTTPException(status_code=409, detail="该活动已开始或已结束")
    if a.audit_status != 1:
        raise HTTPException(status_code=409, detail="该活动尚未通过审核")
    a.start_time = datetime.now()
    a.status = "ongoing"
    db.commit()
    return {"id": a.id, "status": a.status, "message": f"《{a.title}》已进入进行中（报名截止，可上传照片/结束结算）"}

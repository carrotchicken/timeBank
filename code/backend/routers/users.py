# -*- coding: utf-8 -*-
"""用户接口：个人信息查询与修改、头像上传、个人资料（档案）与显示偏好

说明：
- 个人资料侧边栏的资料保存在 users 表；紧急联系人字段与一键呼救联动——
  保存资料时会把紧急联系人与病史自动拼接进 emergency_contact / medical_note，
  呼救快照直接使用这两个字段，保证救助信息完整；
- 头像上传保存到 backend/media/avatars/，通过 /media 静态服务访问；
- 字体缩放与主题保存在用户账号上，换设备登录也能保持。
"""
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from auth import get_current_user
from database import get_db
from models import TimeAccount, User
from schemas import PreferencesIn, ProfileUpdateIn, UserOut, UserUpdateIn

router = APIRouter()

AVATAR_DIR = Path(__file__).resolve().parent.parent / "media" / "avatars"
AVATAR_DIR.mkdir(parents=True, exist_ok=True)
ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".webp"}
MAX_AVATAR_MB = 2


def _user_out(user: User, balance=None) -> UserOut:
    return UserOut(
        id=user.id, username=user.username, real_name=user.real_name,
        phone=user.phone, avatar=user.avatar, role=user.role, status=user.status,
        balance=balance, credit_score=user.credit_score, review_count=user.review_count,
        font_scale=user.font_scale, theme=user.theme, living_alone=user.living_alone,
        key_focus=user.key_focus,
        has_emergency_contact=bool(user.emergency_contact_name and user.emergency_contact_phone),
    )


def _profile_out(user: User) -> dict:
    return {
        "id": user.id, "username": user.username, "real_name": user.real_name,
        "role": user.role, "avatar": user.avatar, "phone": user.phone,
        "gender": user.gender, "age": user.age, "education": user.education,
        "health_status": user.health_status,
        "illness_note": user.illness_note, "medication_note": user.medication_note,
        "living_alone": bool(user.living_alone),
        "key_focus": user.key_focus,          # 重点关注老人（独居 + 年龄≥60 + 非管理员）
        "id_card": user.id_card, "family_info": user.family_info,
        "address": user.address,
        "emergency_contact_name": user.emergency_contact_name,
        "emergency_contact_phone": user.emergency_contact_phone,
        "emergency_contact_relation": user.emergency_contact_relation,
        "emergency_contact_workplace": user.emergency_contact_workplace,
        "emergency_contact": user.emergency_contact,
        "medical_note": user.medical_note,
        "font_scale": user.font_scale or 100,
        "theme": user.theme or "blue",
        "home_lng": float(user.home_lng) if user.home_lng is not None else None,
        "home_lat": float(user.home_lat) if user.home_lat is not None else None,
    }


@router.get("/users/me", response_model=UserOut)
def get_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """当前登录用户信息（含时间分余额与显示偏好）"""
    account = db.query(TimeAccount).filter(TimeAccount.user_id == user.id).first()
    return _user_out(user, balance=account.balance if account else 0)


@router.put("/users/me", response_model=UserOut)
def update_me(data: UserUpdateIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """修改个人资料（姓名/电话/头像链接）"""
    if data.real_name is not None:
        user.real_name = data.real_name
    if data.phone is not None:
        user.phone = data.phone
    if data.avatar is not None:
        user.avatar = data.avatar
    db.commit()
    db.refresh(user)
    return _user_out(user)


# ---------------- 个人资料（头像侧边栏） ----------------
@router.get("/users/me/profile")
def get_profile(user: User = Depends(get_current_user)):
    """我的完整资料（个人档案 + 紧急联系人 + 显示偏好）"""
    return _profile_out(user)


@router.put("/users/me/profile")
def update_profile(data: ProfileUpdateIn, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    """保存个人资料（紧急联系人必填，保存后自动同步到一键呼救信息）"""
    name = data.emergency_contact_name.strip()
    phone = data.emergency_contact_phone.strip()
    if not name or not phone:
        raise HTTPException(status_code=400, detail="请填写紧急联系人姓名和电话（一键呼救必须使用）")

    user.phone = (data.phone or "").strip() or None
    user.gender = (data.gender or "").strip() or None
    user.age = data.age
    user.education = (data.education or "").strip() or None
    user.health_status = (data.health_status or "").strip() or None
    user.illness_note = (data.illness_note or "").strip() or None
    user.medication_note = (data.medication_note or "").strip() or None
    user.living_alone = 1 if data.living_alone else 0
    user.id_card = (data.id_card or "").strip() or None
    user.family_info = (data.family_info or "").strip() or None
    old_address = user.address
    user.address = (data.address or "").strip() or None
    # 地址变更时尝试用天地图解析家庭坐标（失败不影响保存；地图仅作为增强功能）
    if user.address and user.address != old_address:
        from geocode import geocode
        coords = geocode(user.address)
        if coords:
            user.home_lng, user.home_lat = coords
    user.emergency_contact_name = name
    user.emergency_contact_phone = phone
    user.emergency_contact_relation = (data.emergency_contact_relation or "").strip() or None
    user.emergency_contact_workplace = (data.emergency_contact_workplace or "").strip() or None

    # 同步到一键呼救使用的字段（快照来源）
    relation = user.emergency_contact_relation or "紧急联系人"
    user.emergency_contact = f"{relation} {name} {phone}"[:100]
    parts = []
    if user.illness_note:
        parts.append("患病：" + user.illness_note)
    if user.medication_note:
        parts.append("用药：" + user.medication_note)
    user.medical_note = "；".join(parts)[:255] or None

    db.commit()
    db.refresh(user)
    return {"message": "个人资料已保存", "profile": _profile_out(user)}


@router.put("/users/me/preferences")
def save_preferences(data: PreferencesIn, user: User = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    """保存显示偏好（字体大小 / 主题），随账号同步"""
    user.font_scale = data.font_scale
    user.theme = data.theme
    db.commit()
    return {"font_scale": user.font_scale, "theme": user.theme}


# ---------------- 头像 ----------------
@router.post("/users/me/avatar")
async def upload_avatar(file: UploadFile = File(...),
                        user: User = Depends(get_current_user),
                        db: Session = Depends(get_db)):
    """上传头像（jpg/png/webp，≤2MB）。默认头像由前端按姓名首字生成，无需上传。"""
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(status_code=400, detail="仅支持 jpg/jpeg/png/webp 格式的图片")
    content = await file.read()
    if len(content) > MAX_AVATAR_MB * 1024 * 1024:
        raise HTTPException(status_code=400, detail=f"头像大小不能超过 {MAX_AVATAR_MB}MB")

    # 删除旧头像文件（仅限本系统上传的）
    if user.avatar and user.avatar.startswith("/media/avatars/"):
        old = AVATAR_DIR / user.avatar.rsplit("/", 1)[-1]
        if old.exists():
            old.unlink()

    fname = f"u{user.id}_{uuid.uuid4().hex[:10]}{ext}"
    (AVATAR_DIR / fname).write_bytes(content)
    user.avatar = "/media/avatars/" + fname
    db.commit()
    return {"avatar": user.avatar}


@router.delete("/users/me/avatar")
def delete_avatar(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """恢复默认头像"""
    if user.avatar and user.avatar.startswith("/media/avatars/"):
        old = AVATAR_DIR / user.avatar.rsplit("/", 1)[-1]
        if old.exists():
            old.unlink()
    user.avatar = None
    db.commit()
    return {"avatar": None}

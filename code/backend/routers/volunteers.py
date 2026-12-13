# -*- coding: utf-8 -*-
"""银龄志愿者资格接口（老人接单准入机制）

背景与标准（论文可写）：
    互助养老中"低龄健康老人"既可以是服务的接受者，也可以成为服务提供者。
    但老年人身体状况差异大，直接允许所有老人接单存在安全风险。本模块设计
    "年龄分层 + 能力评估 + 分级授权 + 动态复核"四层准入标准：

    ① 年龄分层：60-69 岁可申请；70-79 岁最高 B 级；80 岁及以上不开放接单，
       仅可参加经审核的低风险社区活动志愿岗；
    ② 能力评估：参照 GB/T 42195-2022《老年人能力评估规范》的四个维度
       （自理能力、基础运动能力、精神状态、感知觉与社会参与）设计 8 道
       简化自评题（每题 0-2 分，总分 0-16）：≥14 A 级、10-13 B 级、6-9 C 级、
       <6 不符合；系统自评仅作初筛，由管理员结合面谈/体检确认；
    ③ 分级授权：A 级可接生活照料/代办跑腿/精神陪伴/其他（单次≤2h）；
       B 级可接代办跑腿/精神陪伴/其他（≤1.5h）；C 级仅精神陪伴（≤1h）；
       医疗陪护、重体力家政不对银龄志愿者开放；服务时间 08:00-18:00；
       A/B 级每日最多 1 单，C 级每周最多 2 单；
    ④ 动态复核：资格 6 个月有效，到期自动失效；管理员可暂停/恢复；
       发生事故或投诉进入复核。
"""
import json
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from auth import get_current_user, require_role
from database import get_db
from models import ElderVolunteerQualification, ServiceRequest, User
from schemas import QualificationApplyIn, QualificationReviewIn, QualificationSuspendIn

router = APIRouter()
admin_router = APIRouter(dependencies=[Depends(require_role("admin"))])

# ---- 规则常量（前端通过 /volunteer-qualification/mine 获取） ----
ELDER_AGE_MIN = 60
ELDER_AGE_MID_MAX = 79          # 70-79 岁最高 B 级
ELDER_AGE_LOW_MAX = 69
SERVICE_HOUR_START = 8          # 银龄志愿者服务时段 08:00-18:00
SERVICE_HOUR_END = 18
VALIDITY_MONTHS = 6

QUESTIONS = [
    {"key": "q1", "dimension": "自理能力", "text": "能独立进食、如厕、穿脱衣物"},
    {"key": "q2", "dimension": "自理能力", "text": "能独立洗澡或擦身、完成修饰"},
    {"key": "q3", "dimension": "基础运动能力", "text": "能连续平地步行 500 米"},
    {"key": "q4", "dimension": "基础运动能力", "text": "能上下 2 层楼梯"},
    {"key": "q5", "dimension": "精神状态", "text": "记忆与时间、地点定向正常"},
    {"key": "q6", "dimension": "精神状态", "text": "能与他人清楚沟通、表达需求"},
    {"key": "q7", "dimension": "感知觉与社会参与", "text": "视力、听力能满足日常交流"},
    {"key": "q8", "dimension": "感知觉与社会参与", "text": "能独立外出办事（买菜、取药等）"},
]

SCORE_OPTIONS = [
    {"value": 2, "label": "完全可以独立完成"},
    {"value": 1, "label": "需要部分帮助"},
    {"value": 0, "label": "无法完成或需要大量帮助"},
]

EXCLUSIONS = [
    {"key": "hospital", "label": "近 6 个月内住院、手术或心脑血管急性发作"},
    {"key": "chronic", "label": "有未控制的重度慢性病（如重度高血压、心脏病、糖尿病并发症等）"},
    {"key": "cognition", "label": "确诊痴呆或存在认知障碍"},
    {"key": "sensory", "label": "视力/听力严重障碍，影响日常交流"},
    {"key": "mobility", "label": "行动不便，需助行器或长期卧床"},
    {"key": "fall", "label": "近 3 个月有跌倒就医史或频繁头晕"},
    {"key": "infection", "label": "处于传染病活动期"},
]

LEVEL_RULES = {
    "A": {"min_score": 14, "max_hours": 2.0,
          "categories": ["生活照料", "代办跑腿", "精神陪伴", "其他"]},
    "B": {"min_score": 10, "max_hours": 1.5,
          "categories": ["代办跑腿", "精神陪伴", "其他"]},
    "C": {"min_score": 6, "max_hours": 1.0,
          "categories": ["精神陪伴"]},
}


# ---------------- 公共工具（服务/活动模块复用） ----------------
def level_from_score(score: int):
    if score >= LEVEL_RULES["A"]["min_score"]:
        return "A"
    if score >= LEVEL_RULES["B"]["min_score"]:
        return "B"
    if score >= LEVEL_RULES["C"]["min_score"]:
        return "C"
    return None


def cap_level_by_age(level: str, age: int) -> str:
    """70-79 岁最高 B 级（避免高龄老人承担较高强度服务）"""
    if age >= 70 and level == "A":
        return "B"
    return level


def effective_status(q: ElderVolunteerQualification) -> str:
    if q.status == "approved" and q.valid_until and q.valid_until < date.today():
        return "expired"
    return q.status


def get_valid_qualification(db: Session, user_id: int):
    """取得某用户当前有效的银龄志愿者资格（已通过且未过期）"""
    q = db.query(ElderVolunteerQualification).filter(
        ElderVolunteerQualification.user_id == user_id,
        ElderVolunteerQualification.status == "approved",
    ).first()
    if q is None or q.valid_until is None or q.valid_until < date.today():
        return None
    return q


def check_silver_service_rules(db: Session, user: User, req: ServiceRequest):
    """校验银龄志愿者能否承接某个服务需求，返回 (ok, reason)"""
    q = get_valid_qualification(db, user.id)
    if q is None:
        return False, "您当前是老人身份，如需接单请先申请「银龄志愿者资格」"
    categories = [c for c in (q.allowed_categories or "").split(",") if c]
    if req.category not in categories:
        return False, f"您当前为银龄志愿者 {q.level} 级，不可承接「{req.category}」类服务"
    if float(req.estimated_hours) > float(q.max_hours or 0):
        return False, f"您当前等级单次服务时长不能超过 {float(q.max_hours):.1f} 小时"
    st = req.service_time
    if st.hour < SERVICE_HOUR_START or st.hour >= SERVICE_HOUR_END:
        return False, f"银龄志愿者仅可承接 {SERVICE_HOUR_START:02d}:00-{SERVICE_HOUR_END:02d}:00 之间的服务"

    base = db.query(func.count(ServiceRequest.id)).filter(
        ServiceRequest.acceptor_id == user.id,
        ServiceRequest.status.in_(["in_progress", "confirming", "completed"]),
    )
    if q.level in ("A", "B"):
        same_day = base.filter(func.date(ServiceRequest.service_time) == st.date()).scalar() or 0
        if same_day >= 1:
            return False, "银龄志愿者每日最多承接 1 单服务"
    else:
        week_start = st.date() - timedelta(days=st.weekday())
        week_end = week_start + timedelta(days=6)
        same_week = base.filter(
            func.date(ServiceRequest.service_time) >= week_start,
            func.date(ServiceRequest.service_time) <= week_end,
        ).scalar() or 0
        if same_week >= 2:
            return False, "C 级银龄志愿者每周最多承接 2 单服务"
    return True, ""


def _categories_list(q: ElderVolunteerQualification) -> list:
    return [c for c in (q.allowed_categories or "").split(",") if c]


def _qual_out(q: ElderVolunteerQualification) -> dict:
    return {
        "id": q.id,
        "user_id": q.user_id,
        "age_at_apply": q.age_at_apply,
        "score": q.score,
        "level": q.level,
        "status": effective_status(q),
        "max_hours": float(q.max_hours) if q.max_hours is not None else None,
        "allowed_categories": _categories_list(q),
        "valid_until": q.valid_until.isoformat() if q.valid_until else None,
        "consent": bool(q.consent),
        "review_note": q.review_note,
        "suspended_reason": q.suspended_reason,
        "applied_at": q.applied_at,
        "reviewed_at": q.reviewed_at,
        "answers": json.loads(q.answers) if q.answers else {},
    }


def _apply_status(user: User, q) -> tuple:
    """是否可申请 + 原因说明"""
    if user.role != "elder":
        return False, "仅老人角色可申请银龄志愿者资格（志愿者角色本身即可接单）"
    if q is not None:
        es = effective_status(q)
        if es == "approved":
            return False, "您已拥有有效的银龄志愿者资格"
        if es == "pending":
            return False, "申请正在审核中，请等待管理员审核"
        if es == "suspended":
            return False, "资格已被暂停，请联系社区管理员"
    if user.age is None:
        return False, "请先在「个人资料」中填写年龄"
    if user.age < ELDER_AGE_MIN:
        return False, f"未满 {ELDER_AGE_MIN} 岁，不符合银龄志愿者申请条件"
    if user.age > ELDER_AGE_MID_MAX:
        return False, f"{ELDER_AGE_MIN + 20} 岁及以上不开放接单资格，可参加社区活动志愿岗"
    if not (user.emergency_contact_name and user.emergency_contact_phone):
        return False, "请先在「个人资料」中设置紧急联系人"
    return True, ""


# ---------------- 用户端 ----------------
@router.get("/volunteer-qualification/mine")
def my_qualification(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """我的银龄志愿者资格状态 + 申请所需的评估题目与规则"""
    q = db.query(ElderVolunteerQualification).filter(
        ElderVolunteerQualification.user_id == user.id).first()
    can_apply, reason = _apply_status(user, q)
    return {
        "role": user.role,
        "age": user.age,
        "has_emergency_contact": bool(user.emergency_contact_name and user.emergency_contact_phone),
        "can_apply": can_apply,
        "apply_reason": reason,
        "qualification": _qual_out(q) if q else None,
        "questions": QUESTIONS,
        "score_options": SCORE_OPTIONS,
        "exclusions": EXCLUSIONS,
        "level_rules": LEVEL_RULES,
        "age_rules": {
            "min": ELDER_AGE_MIN,
            "low_max": ELDER_AGE_LOW_MAX,
            "mid_max": ELDER_AGE_MID_MAX,
            "service_start": SERVICE_HOUR_START,
            "service_end": SERVICE_HOUR_END,
            "valid_months": VALIDITY_MONTHS,
        },
    }


@router.post("/volunteer-qualification/apply")
def apply_qualification(data: QualificationApplyIn,
                        user: User = Depends(get_current_user),
                        db: Session = Depends(get_db)):
    """提交银龄志愿者资格申请（8 道能力评估 + 健康排除项 + 知情同意）"""
    if user.role != "elder":
        raise HTTPException(status_code=403, detail="仅老人角色可申请银龄志愿者资格")
    if user.age is None or user.age < ELDER_AGE_MIN or user.age > ELDER_AGE_MID_MAX:
        raise HTTPException(status_code=400,
                            detail=f"年龄需在 {ELDER_AGE_MIN}-{ELDER_AGE_MID_MAX} 岁之间；80 岁及以上不开放接单资格")
    if not (user.emergency_contact_name and user.emergency_contact_phone):
        raise HTTPException(status_code=400, detail="请先在个人资料中设置紧急联系人")
    if not data.consent:
        raise HTTPException(status_code=400, detail="请先阅读并同意《银龄志愿服务知情同意书》")

    q = db.query(ElderVolunteerQualification).filter(
        ElderVolunteerQualification.user_id == user.id).first()
    if q is not None:
        es = effective_status(q)
        if es == "approved":
            raise HTTPException(status_code=409, detail="您已拥有有效的银龄志愿者资格")
        if es == "pending":
            raise HTTPException(status_code=409, detail="申请正在审核中，请勿重复提交")
        if es == "suspended":
            raise HTTPException(status_code=409, detail="资格已被暂停，请联系社区管理员")

    # 健康排除项
    valid_exclusion_keys = {e["key"] for e in EXCLUSIONS}
    hits = [key for key in (data.exclusions or []) if key in valid_exclusion_keys]
    if hits:
        labels = [e["label"] for e in EXCLUSIONS if e["key"] in hits]
        raise HTTPException(status_code=400,
                            detail="存在以下情况，暂不符合申请条件：" + "；".join(labels))

    # 评估答案
    score = 0
    for item in QUESTIONS:
        v = data.answers.get(item["key"])
        if v not in (0, 1, 2):
            raise HTTPException(status_code=400, detail="请完成全部 8 道能力评估题")
        score += int(v)
    suggested = level_from_score(score)
    if suggested is None:
        raise HTTPException(status_code=400,
                            detail=f"评估得分 {score} 分，未达到最低要求（6 分），暂不符合申请条件")
    suggested = cap_level_by_age(suggested, user.age)

    if q is None:
        q = ElderVolunteerQualification(user_id=user.id)
        db.add(q)
    q.age_at_apply = user.age
    q.answers = json.dumps(data.answers, ensure_ascii=False)
    q.score = score
    q.level = suggested
    q.status = "pending"
    q.valid_until = None
    q.max_hours = None
    q.allowed_categories = None
    q.consent = 1 if data.consent else 0
    q.reviewer_id = None
    q.review_note = None
    q.suspended_reason = None
    q.applied_at = datetime.now()
    q.reviewed_at = None
    db.commit()
    db.refresh(q)
    return {"message": f"申请已提交，评估得分 {score} 分（建议 {suggested} 级），等待管理员审核",
            "qualification": _qual_out(q)}


# ---------------- 管理端 ----------------
def _admin_qual_out(q: ElderVolunteerQualification) -> dict:
    u = q.user
    out = _qual_out(q)
    out.update({
        "user_id": q.user_id,
        "real_name": u.real_name if u else None,
        "username": u.username if u else None,
        "phone": u.phone if u else None,
        "age": u.age if u else None,
        "gender": u.gender if u else None,
        "avatar": u.avatar if u else None,
        "living_alone": bool(u.living_alone) if u else False,
        "emergency_contact_name": u.emergency_contact_name if u else None,
        "emergency_contact_phone": u.emergency_contact_phone if u else None,
        "reviewer_name": q.reviewer.real_name if q.reviewer else None,
    })
    return out


@admin_router.get("/volunteer-qualifications")
def list_qualifications(status: str = None, keyword: str = None,
                        db: Session = Depends(get_db)):
    """银龄志愿者资格申请/台账（默认待审核在前）"""
    q = db.query(ElderVolunteerQualification).options(
        joinedload(ElderVolunteerQualification.user),
        joinedload(ElderVolunteerQualification.reviewer),
    ).join(User, ElderVolunteerQualification.user_id == User.id)
    if keyword:
        q = q.filter(or_(User.real_name.contains(keyword), User.username.contains(keyword)))
    rows = q.order_by(ElderVolunteerQualification.applied_at.desc()).limit(300).all()
    if status == "expired":
        rows = [r for r in rows if effective_status(r) == "expired"]
    elif status:
        rows = [r for r in rows if effective_status(r) == status]
    rows.sort(key=lambda r: (effective_status(r) != "pending", -r.id))
    return [_admin_qual_out(r) for r in rows]


@admin_router.post("/volunteer-qualifications/{qual_id}/review")
def review_qualification(qual_id: int, data: QualificationReviewIn,
                         admin: User = Depends(require_role("admin")),
                         db: Session = Depends(get_db)):
    """审核申请：通过（可调整等级/有效期）或驳回（必须填原因）"""
    q = db.get(ElderVolunteerQualification, qual_id)
    if q is None:
        raise HTTPException(status_code=404, detail="申请不存在")
    if q.status != "pending":
        raise HTTPException(status_code=409, detail="该申请已审核")

    if not data.approve:
        if not (data.note or "").strip():
            raise HTTPException(status_code=400, detail="驳回时必须填写原因")
        q.status = "rejected"
        q.review_note = data.note.strip()
        q.reviewer_id = admin.id
        q.reviewed_at = datetime.now()
        db.commit()
        return {"message": "已驳回", "qualification": _admin_qual_out(q)}

    level = data.level or q.level
    if level not in LEVEL_RULES:
        raise HTTPException(status_code=400, detail="等级无效")
    level = cap_level_by_age(level, q.user.age or q.age_at_apply)
    rules = LEVEL_RULES[level]
    q.level = level
    q.status = "approved"
    q.max_hours = rules["max_hours"]
    q.allowed_categories = ",".join(rules["categories"])
    q.valid_until = date.today() + timedelta(days=30 * data.valid_months)
    q.reviewer_id = admin.id
    q.reviewed_at = datetime.now()
    q.review_note = (data.note or "").strip() or "审核通过"
    q.suspended_reason = None
    db.commit()
    db.refresh(q)
    return {"message": f"审核通过：{level} 级，有效期至 {q.valid_until}",
            "qualification": _admin_qual_out(q)}


@admin_router.post("/volunteer-qualifications/{qual_id}/suspend")
def suspend_qualification(qual_id: int, data: QualificationSuspendIn,
                          admin: User = Depends(require_role("admin")),
                          db: Session = Depends(get_db)):
    """暂停银龄志愿者资格（健康状况变化、投诉或事故复核）"""
    q = db.get(ElderVolunteerQualification, qual_id)
    if q is None:
        raise HTTPException(status_code=404, detail="资格记录不存在")
    if q.status != "approved":
        raise HTTPException(status_code=409, detail="仅可暂停已通过的资格")
    q.status = "suspended"
    q.suspended_reason = data.reason.strip()
    q.reviewer_id = admin.id
    q.reviewed_at = datetime.now()
    db.commit()
    return {"message": "资格已暂停", "qualification": _admin_qual_out(q)}


@admin_router.post("/volunteer-qualifications/{qual_id}/resume")
def resume_qualification(qual_id: int, admin: User = Depends(require_role("admin")),
                         db: Session = Depends(get_db)):
    """恢复已暂停的资格（已过期需重新申请）"""
    q = db.get(ElderVolunteerQualification, qual_id)
    if q is None:
        raise HTTPException(status_code=404, detail="资格记录不存在")
    if q.status != "suspended":
        raise HTTPException(status_code=409, detail="仅可恢复已暂停的资格")
    if q.valid_until is None or q.valid_until < date.today():
        raise HTTPException(status_code=400, detail="资格已过期，请通知老人重新申请")
    q.status = "approved"
    q.suspended_reason = None
    q.reviewer_id = admin.id
    q.reviewed_at = datetime.now()
    db.commit()
    return {"message": "资格已恢复", "qualification": _admin_qual_out(q)}

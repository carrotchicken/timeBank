# -*- coding: utf-8 -*-
"""Pydantic 请求/响应模型（TS 前端类型约束的对应物）"""
from datetime import date, datetime, time
from decimal import Decimal
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


# ---------- 认证与用户 ----------
class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=6, max_length=50)
    real_name: str = Field(min_length=1, max_length=50)
    phone: Optional[str] = None
    role: str = Field(default="elder", pattern="^(elder|volunteer)$")


class LoginIn(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    id: int
    username: str
    real_name: str
    phone: Optional[str] = None
    avatar: Optional[str] = None
    role: str
    status: int
    balance: Optional[int] = None            # 时间分余额（整数，1小时=60分）
    credit_score: Optional[Decimal] = None   # 信用分（0-5）
    review_count: Optional[int] = None       # 收到的评价数
    font_scale: Optional[int] = None         # 界面字体缩放百分比
    theme: Optional[str] = None              # 界面主题
    living_alone: Optional[int] = None       # 是否独居
    key_focus: Optional[bool] = None         # 重点关注老人（独居且年龄≥60且非管理员，派生）
    has_emergency_contact: Optional[bool] = None   # 是否已设置紧急联系人（用于头像红点提醒）

    class Config:
        from_attributes = True


class ProfileUpdateIn(BaseModel):
    """个人资料（头像侧边栏）更新"""
    phone: Optional[str] = Field(default=None, max_length=20)
    gender: Optional[str] = Field(default=None, max_length=10)
    age: Optional[int] = Field(default=None, ge=1, le=120)
    education: Optional[str] = Field(default=None, max_length=20)
    health_status: Optional[str] = Field(default=None, max_length=50)
    illness_note: Optional[str] = Field(default=None, max_length=500)
    medication_note: Optional[str] = Field(default=None, max_length=500)
    living_alone: bool = False
    id_card: Optional[str] = Field(default=None, max_length=30)
    family_info: Optional[str] = Field(default=None, max_length=500)
    address: Optional[str] = Field(default=None, max_length=255)
    emergency_contact_name: str = Field(min_length=1, max_length=50, description="紧急联系人姓名（必填）")
    emergency_contact_phone: str = Field(min_length=5, max_length=20, description="紧急联系人电话（必填）")
    emergency_contact_relation: Optional[str] = Field(default=None, max_length=30)
    emergency_contact_workplace: Optional[str] = Field(default=None, max_length=100)


class PreferencesIn(BaseModel):
    """界面显示偏好（字体大小 / 主题）"""
    font_scale: int = Field(ge=80, le=130, description="字体缩放百分比 80-130")
    theme: str = Field(pattern="^(blue|green|orange|purple|red)$", description="主题标识")


class LoginOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class UserUpdateIn(BaseModel):
    real_name: Optional[str] = None
    phone: Optional[str] = None
    avatar: Optional[str] = None


# ---------- 服务互助 ----------
class ServiceCreateIn(BaseModel):
    title: str = Field(min_length=2, max_length=100)
    description: Optional[str] = None
    category: str
    service_time: datetime
    address: str = Field(min_length=2, max_length=255)
    estimated_hours: float = Field(default=1.0, gt=0, le=24)


class ServiceOut(BaseModel):
    id: int
    publisher_id: int
    publisher_name: Optional[str] = None
    title: str
    description: Optional[str] = None
    category: str
    service_time: datetime
    address: str
    estimated_hours: float
    audit_status: int
    audit_remark: Optional[str] = None    # 审核意见（驳回原因，发布者可见）
    status: str
    acceptor_id: Optional[int] = None
    acceptor_name: Optional[str] = None
    accepted_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    settled_amount: Optional[int] = None      # 结算时间分（整数）
    created_at: Optional[datetime] = None
    order_count: Optional[int] = 0        # 申请人数
    orders: Optional[List["OrderOut"]] = []


class OrderOut(BaseModel):
    id: int
    volunteer_id: int
    volunteer_name: Optional[str] = None
    status: str
    applied_at: Optional[datetime] = None
    friend_status: Optional[str] = None   # friend已好友 / requested对方已申请我 / sent我已申请对方 / none
    volunteer_credit: Optional[float] = None        # 志愿者信用分
    volunteer_review_count: Optional[int] = None    # 志愿者收到的评价数
    match_score: Optional[float] = None             # 智能匹配分（0-100，申请列表按此排序）
    match_tags: Optional[List[str]] = []            # 匹配理由标签（信用分高/同类好评率100%等）
    silver_level: Optional[str] = None              # 银龄志愿者等级（A/B/C，非银龄为空）


class AcceptIn(BaseModel):
    volunteer_id: int


class InviteIn(BaseModel):
    volunteer_id: int


# ---------- 紧急呼救 ----------
class EmergencyInfoIn(BaseModel):
    address: Optional[str] = Field(default=None, max_length=255, description="家庭住址")
    emergency_contact: Optional[str] = Field(default=None, max_length=100, description="紧急联系人（姓名+电话）")
    medical_note: Optional[str] = Field(default=None, max_length=255, description="既往病史/过敏信息")


class EmergencyCallIn(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=255, description="呼救说明：身体不适/摔倒/其他")


class EmergencyHandleIn(BaseModel):
    note: str = Field(min_length=2, max_length=500, description="处置记录")
    reward_amount: int = Field(default=0, ge=0, le=600, description="从蓄水池发放的救助补助（分，0=不发放）")


# ---------- 社区活动与接龙报名 ----------
class ActivityCreateIn(BaseModel):
    title: str = Field(min_length=2, max_length=100)
    category: str
    description: Optional[str] = Field(default=None, max_length=2000)
    location: str = Field(min_length=2, max_length=255)
    start_time: datetime
    capacity: int = Field(default=0, ge=0, le=500, description="人数上限（0=不限）")
    need_volunteer: bool = False
    allow_elder_volunteer: bool = Field(default=False, description="是否允许银龄志愿者参与（低风险活动）")
    volunteer_slots: int = Field(default=0, ge=0, le=20, description="志愿岗位数")
    volunteer_reward: int = Field(default=60, ge=0, le=300, description="每位志愿者补助（分，1小时=60分）")
    volunteer_desc: Optional[str] = Field(default=None, max_length=255, description="岗位说明")


class ActivitySignupIn(BaseModel):
    is_volunteer: bool = False
    remark: Optional[str] = Field(default=None, max_length=100, description="接龙备注")


class ActivityFinishIn(BaseModel):
    volunteer_ids: List[int] = Field(default=[], description="确认到场的志愿者报名记录ID（结算补助）")


class ActivityAuditIn(BaseModel):
    approve: bool
    remark: Optional[str] = Field(default=None, max_length=255, description="审核意见（驳回原因）")


# ---------- 银龄志愿者资格 ----------
class QualificationApplyIn(BaseModel):
    answers: Dict[str, int] = Field(description="8 道评估题得分（q1-q8，值 0/1/2）")
    exclusions: List[str] = Field(default=[], description="存在的健康排除项标识")
    consent: bool = Field(default=False, description="是否已签署知情同意")


class QualificationReviewIn(BaseModel):
    approve: bool
    level: Optional[str] = Field(default=None, pattern="^[ABC]$", description="核定等级（默认按评估结果）")
    valid_months: int = Field(default=6, ge=1, le=12, description="有效期（月）")
    note: Optional[str] = Field(default=None, max_length=500, description="审核意见（驳回必填）")


class QualificationSuspendIn(BaseModel):
    reason: str = Field(min_length=2, max_length=255, description="暂停原因")


# ---------- AI 智能助手 ----------
class AiChatIn(BaseModel):
    content: str = Field(default="", max_length=2000, description="用户提问")
    regenerate: bool = Field(default=False, description="是否重新生成上一条回复")


class AiRenameIn(BaseModel):
    title: str = Field(min_length=1, max_length=100, description="会话标题")


# ---------- 时间银行 ----------
class AccountOut(BaseModel):
    user_id: int
    balance: int
    version: int


class TransactionOut(BaseModel):
    id: int
    amount: int
    balance_after: int
    type: str
    remark: Optional[str] = None
    created_at: Optional[datetime] = None


class PageOut(BaseModel):
    total: int
    items: List


# ---------- 资源预约 ----------
class ResourceOut(BaseModel):
    id: int
    name: str
    category: str
    description: Optional[str] = None
    location: Optional[str] = None
    price_per_slot: int
    image: Optional[str] = None
    status: int
    publisher_id: Optional[int] = None
    is_favorite: bool = False


class ResourceCreateIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    category: str
    description: Optional[str] = None
    location: Optional[str] = None
    image: Optional[str] = Field(default=None, max_length=500, description="图片 URL（可选）")
    price_per_slot: int = Field(default=60, ge=1, le=6000, description="每时段所需时间分")


class ResourceAdminIn(BaseModel):
    """管理端新增/编辑资源（管理员录入默认已审核）"""
    name: str = Field(min_length=2, max_length=100)
    category: str
    description: Optional[str] = None
    location: Optional[str] = None
    image: Optional[str] = Field(default=None, max_length=500)
    price_per_slot: int = Field(default=60, ge=1, le=6000)
    status: int = Field(default=1, ge=0, le=1, description="1 上架 / 0 下架")
    audit_status: int = Field(default=1, ge=0, le=2, description="0 待审核 / 1 通过 / 2 驳回")


class ResourceCategoryOut(BaseModel):
    """资源分类及在架数量（前端分类展示用）"""
    name: str
    emoji: str
    description: str
    count: int


class ResourceCategoryListOut(BaseModel):
    total: int
    categories: List[ResourceCategoryOut]


class SlotOut(BaseModel):
    start: str
    end: str
    status: str  # free / occupied / past


class SlotListOut(BaseModel):
    date: date
    price_per_slot: int
    slots: List[SlotOut]


class BookIn(BaseModel):
    date: date
    start_time: time


class ReturnReviewIn(BaseModel):
    condition: str = Field(pattern="^(good|damaged)$", description="good完好 / damaged有损坏")
    note: Optional[str] = Field(default=None, max_length=255)


class WaitlistOut(BaseModel):
    id: int
    resource_id: int
    resource_name: Optional[str] = None
    resource_category: Optional[str] = None
    resource_image: Optional[str] = None
    booking_date: date
    start_time: time
    status: str
    created_at: Optional[datetime] = None
    notified_at: Optional[datetime] = None


class BookingOut(BaseModel):
    id: int
    resource_id: int
    resource_name: Optional[str] = None
    resource_category: Optional[str] = None
    resource_image: Optional[str] = None
    resource_location: Optional[str] = None
    booking_date: date
    start_time: time
    end_time: time
    cost: int
    status: str
    returned_at: Optional[datetime] = None
    return_photo: Optional[str] = None
    return_note: Optional[str] = None
    return_condition: Optional[str] = None
    return_review_note: Optional[str] = None
    return_reviewed_at: Optional[datetime] = None
    overdue: bool = False
    late_return: bool = False
    created_at: Optional[datetime] = None


# ---------- 商城 ----------
# 商城接口以字典返回完整商品/订单信息（见 routers/mall.py），此处保留请求模型。


# ---------- 时间分商城 ----------
class CartAddIn(BaseModel):
    item_id: int
    quantity: int = Field(default=1, ge=1, le=99)


class CartUpdateIn(BaseModel):
    quantity: int = Field(ge=0, le=99)


class MallOrderCreateIn(BaseModel):
    fulfillment: str = Field(pattern="^(pickup|delivery)$", description="pickup自提 / delivery送货上门")
    pickup_point_id: Optional[int] = Field(default=None, description="自提点（自提时必填）")
    remark: Optional[str] = Field(default=None, max_length=200)


class MallVerifyIn(BaseModel):
    code: str = Field(min_length=4, max_length=8, description="自提提货码")


class MallCategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    sort: int = Field(default=0, ge=0, le=999)
    status: int = Field(default=1, ge=0, le=1)


class MallItemIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    price: int = Field(ge=1, le=60000)
    stock: int = Field(ge=0, le=99999)
    category_id: Optional[int] = None
    unit: Optional[str] = Field(default=None, max_length=30)
    emoji: Optional[str] = Field(default=None, max_length=10)
    image: Optional[str] = Field(default=None, max_length=500, description="商品图片 URL（可选）")
    attributes: Optional[str] = Field(default=None, max_length=2000, description="规格参数（每行：名称：值）")
    description: Optional[str] = Field(default=None, max_length=255)
    status: int = Field(default=1, ge=0, le=1)
    sort: int = Field(default=0, ge=0, le=999)


class PickupPointIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    address: str = Field(min_length=2, max_length=255)
    lng: Optional[float] = Field(default=None, ge=-180, le=180)
    lat: Optional[float] = Field(default=None, ge=-90, le=90)
    open_hours: Optional[str] = Field(default=None, max_length=100)
    phone: Optional[str] = Field(default=None, max_length=20)
    status: int = Field(default=1, ge=0, le=1)


# ---------- 管理后台 ----------
class AuditIn(BaseModel):
    approve: bool
    remark: Optional[str] = None


class StatusIn(BaseModel):
    status: int  # 1正常 0禁用


class AdjustIn(BaseModel):
    amount: int      # 时间分，正加负减
    remark: str = Field(min_length=2, max_length=255)


# ---------- 社区公共互助蓄水池 ----------
class PoolDonateIn(BaseModel):
    amount: int = Field(gt=0, le=60000, description="捐赠时间分数量")
    remark: Optional[str] = Field(default=None, max_length=100, description="捐赠留言（选填）")


class PoolGrantIn(BaseModel):
    user_id: int = Field(description="受助用户")
    amount: int = Field(gt=0, le=60000, description="补助时间分数量")
    reason: str = Field(min_length=2, max_length=200, description="补助理由（写入流水，公开可查）")


# ---------- 独居关怀打卡 ----------
class CareSettingsIn(BaseModel):
    enabled: bool
    warn_days: int = Field(default=2, ge=1, le=7, description="连续未打卡多少天触发预警（1-7）")


class CareHandleIn(BaseModel):
    note: str = Field(min_length=2, max_length=500, description="关怀处理记录")


# ---------- 评价与信用分 ----------
class ReviewIn(BaseModel):
    request_id: int
    score: int = Field(ge=1, le=5, description="评分星级 1-5")
    tags: Optional[List[str]] = Field(default=None, description="评价标签")
    content: Optional[str] = Field(default=None, max_length=500)


# ---------- 借条 ----------
class LoanCreateIn(BaseModel):
    lender_id: int
    amount: int = Field(gt=0, le=60000, description="借取金额（时间分）")
    purpose: Optional[str] = Field(default=None, max_length=255)          # 借款用途
    repay_date: date                                                       # 约定偿还日期
    repay_method: str = Field(default="coin", pattern="^(coin|other)$")    # coin时间币 / other自行协商
    repay_note: Optional[str] = Field(default=None, max_length=255)        # 其他方式的说明


# ---------- 好友与消息 ----------
class FriendRequestBody(BaseModel):
    to_user_id: int
    message: Optional[str] = Field(default=None, max_length=255)   # 打招呼消息


class FriendRequestActionIn(BaseModel):
    context: Optional[str] = Field(default=None, max_length=255)   # 通过时附带的系统招呼说明（如服务场景）


class MessageIn(BaseModel):
    to_user_id: int
    content: str = Field(min_length=1, max_length=500)


# ---------- 亲情时间分月供 ----------
class FamilySupportIn(BaseModel):
    receiver_id: int
    relation: str = Field(default="亲属", max_length=20)
    monthly_amount: int = Field(default=60, ge=30, le=6000, description="每月赠送时间分")


class FamilySupportUpdateIn(BaseModel):
    monthly_amount: Optional[int] = Field(default=None, ge=30, le=6000)
    relation: Optional[str] = Field(default=None, max_length=20)
    status: Optional[str] = Field(default=None, pattern="^(active|paused|closed)$")


class FamilyRespondIn(BaseModel):
    accept: bool


# ---------- 个人互助年度报告 ----------
class YearlySummaryOut(BaseModel):
    earned: int
    spent: int
    net: int
    balance: int
    volunteer_service_count: int
    volunteer_hours: float
    helped_people: int
    received_service_count: int
    received_help_people: int
    activity_count: int
    resource_booking_count: int
    mall_order_count: int
    donation_points: int
    donation_count: int
    new_friends: int


class MonthlyFlowOut(BaseModel):
    month: int
    earned: int
    spent: int


class CategoryStatOut(BaseModel):
    name: str
    count: int
    hours: float = 0


class BadgeOut(BaseModel):
    label: str
    description: str


class YearlyReportOut(BaseModel):
    year: int
    user_name: str
    role: str
    available_years: List[int]
    generated_at: datetime
    summary: YearlySummaryOut
    monthly_flow: List[MonthlyFlowOut]
    service_categories: List[CategoryStatOut]
    activity_categories: List[CategoryStatOut]
    badges: List[BadgeOut]
    narrative: str

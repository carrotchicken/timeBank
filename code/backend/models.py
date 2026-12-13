# -*- coding: utf-8 -*-
"""ORM 模型（对应 time_bank 数据库 31 张表）"""
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Column,
    Date,
    DateTime,
    DECIMAL,
    ForeignKey,
    Integer,
    String,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from database import Base


class User(Base):
    """用户表"""
    __tablename__ = "users"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    username = Column(String(50), unique=True, nullable=False)
    password = Column(String(255), nullable=False)          # bcrypt 哈希
    real_name = Column(String(50), nullable=False)
    phone = Column(String(20), nullable=True)
    avatar = Column(String(255), nullable=True)
    role = Column(String(20), nullable=False, default="elder")  # elder/volunteer/admin
    status = Column(Integer, nullable=False, default=1)     # 1正常 0禁用
    credit_score = Column(DECIMAL(3, 2), nullable=False, default=5)   # 信用分（加权平均星级 0-5）
    review_count = Column(Integer, nullable=False, default=0)         # 收到的评价数
    is_system = Column(Integer, nullable=False, default=0)            # 1=系统账号（公共蓄水池等），不参与用户管理与统计
    address = Column(String(255), nullable=True)            # 家庭住址（紧急呼救时提供给救助志愿者）
    emergency_contact = Column(String(100), nullable=True)  # 紧急联系人（由结构化联系人字段自动拼接）
    medical_note = Column(String(255), nullable=True)       # 既往病史/过敏信息（由患病与用药情况自动拼接）
    # ---- 个人资料（头像侧边栏） ----
    gender = Column(String(10), nullable=True)                  # 男/女/其他
    age = Column(Integer, nullable=True)
    education = Column(String(20), nullable=True)               # 文化程度
    health_status = Column(String(50), nullable=True)           # 身体状况
    illness_note = Column(String(500), nullable=True)           # 患病状况
    medication_note = Column(String(500), nullable=True)        # 用药状况
    living_alone = Column(Integer, nullable=False, default=0)   # 1=独居（列入重点关注）
    id_card = Column(String(30), nullable=True)                 # 身份证号
    family_info = Column(String(500), nullable=True)            # 家庭成员信息
    emergency_contact_name = Column(String(50), nullable=True)
    emergency_contact_phone = Column(String(20), nullable=True)
    emergency_contact_relation = Column(String(30), nullable=True)
    emergency_contact_workplace = Column(String(100), nullable=True)
    font_scale = Column(Integer, nullable=False, default=100)   # 字体缩放百分比 80-130
    theme = Column(String(20), nullable=False, default="blue")  # 主题：blue/green/orange/purple/red
    home_lng = Column(DECIMAL(10, 6), nullable=True)            # 家庭住址经度（天地图）
    home_lat = Column(DECIMAL(10, 6), nullable=True)            # 家庭住址纬度（天地图）
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    account = relationship("TimeAccount", back_populates="user", uselist=False)

    @property
    def key_focus(self) -> bool:
        """重点关注老人（派生字段，不落库）：
        同时满足「独居」+「年龄 ≥ 60 岁」+「非管理员」。
        单独勾选独居的年轻人、或管理员账号，都不属于重点关注对象。"""
        return bool(self.living_alone) and (self.age or 0) >= 60 and self.role != "admin"


class ServiceRequest(Base):
    """服务需求表"""
    __tablename__ = "service_requests"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    publisher_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    title = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    category = Column(String(50), nullable=False)
    service_time = Column(DateTime, nullable=False)
    address = Column(String(255), nullable=False)
    estimated_hours = Column(DECIMAL(4, 1), nullable=False, default=1.0)   # 预估时长（小时，结算时 1小时=60分）
    audit_status = Column(Integer, nullable=False, default=0)   # 0待审核 1通过 2驳回
    audit_remark = Column(String(255), nullable=True)           # 审核意见（驳回原因，发布者可见）
    status = Column(String(20), nullable=False, default="pending")
    # 状态机: pending待接单 / in_progress进行中 / confirming待确认 / completed已完成 / cancelled已取消
    acceptor_id = Column(BigInteger, ForeignKey("users.id"), nullable=True)
    accepted_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    settled_amount = Column(Integer, nullable=True)            # 结算时间分（整数，1小时=60分）
    created_at = Column(DateTime, default=datetime.now)

    publisher = relationship("User", foreign_keys=[publisher_id])
    acceptor = relationship("User", foreign_keys=[acceptor_id])
    orders = relationship("ServiceOrder", backref="request")


class ServiceOrder(Base):
    """服务承接记录表（接单申请与承接）"""
    __tablename__ = "service_orders"
    __table_args__ = (UniqueConstraint("request_id", "volunteer_id", name="uk_req_vol"),)

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    request_id = Column(BigInteger, ForeignKey("service_requests.id"), nullable=False)
    volunteer_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    status = Column(String(20), nullable=False, default="applied")
    # applied申请中 / accepted已承接 / rejected已拒绝 / cancelled已取消
    applied_at = Column(DateTime, default=datetime.now)
    accepted_at = Column(DateTime, nullable=True)

    volunteer = relationship("User", foreign_keys=[volunteer_id])


class TimeAccount(Base):
    """时间币账户表"""
    __tablename__ = "time_accounts"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id"), unique=True, nullable=False)
    balance = Column(Integer, nullable=False, default=0)    # 时间分余额（整数，1小时=60分）
    version = Column(Integer, nullable=False, default=0)    # 乐观锁版本号
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    user = relationship("User", back_populates="account")


class TimeTransaction(Base):
    """时间币流水表"""
    __tablename__ = "time_transactions"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    amount = Column(Integer, nullable=False)                # 时间分变动：正=收入 负=支出（整数）
    balance_after = Column(Integer, nullable=False)         # 交易后余额快照（整数）
    type = Column(String(20), nullable=False)
    # earn_service / spend_service / spend_resource / exchange / refund / admin_adjust
    # loan_out借出 / loan_in借入 / loan_repay还款 / loan_recover收回借款
    ref_type = Column(String(30), nullable=True)
    ref_id = Column(BigInteger, nullable=True)
    remark = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.now)

    user = relationship("User")


class Resource(Base):
    """共享资源表"""
    __tablename__ = "resources"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False)
    category = Column(String(50), nullable=False)
    description = Column(Text, nullable=True)
    location = Column(String(255), nullable=True)
    price_per_slot = Column(Integer, nullable=False, default=60)      # 每时段价格（时间分）
    image = Column(String(255), nullable=True)
    audit_status = Column(Integer, nullable=False, default=0)
    status = Column(Integer, nullable=False, default=1)     # 1上架 0下架
    publisher_id = Column(BigInteger, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.now)

    publisher = relationship("User")


class ResourceBooking(Base):
    """资源预约表"""
    __tablename__ = "resource_bookings"
    __table_args__ = (UniqueConstraint("resource_id", "booking_date", "start_time", name="uk_resource_slot"),)

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    resource_id = Column(BigInteger, ForeignKey("resources.id"), nullable=False)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    booking_date = Column(Date, nullable=False)
    start_time = Column(Time, nullable=False)
    end_time = Column(Time, nullable=False)
    cost = Column(Integer, nullable=False)                 # 消耗时间分（整数）
    status = Column(String(20), nullable=False, default="booked")
    # booked待归还 / returned已归还 / finished已完成（旧数据） / cancelled已取消
    returned_at = Column(DateTime, nullable=True)          # 实际归还时间
    return_photo = Column(String(255), nullable=True)      # 归还照片（/media/returns/xxx）
    return_note = Column(String(255), nullable=True)       # 归还备注（损坏说明等）
    return_condition = Column(String(20), nullable=True)   # 管理员审核：good完好 / damaged有损坏
    return_review_note = Column(String(255), nullable=True)  # 管理员审核备注
    return_reviewed_by = Column(BigInteger, ForeignKey("users.id"), nullable=True)
    return_reviewed_at = Column(DateTime, nullable=True)
    overdue_reminded_at = Column(DateTime, nullable=True)  # 逾期系统提醒时间（防重复）
    created_at = Column(DateTime, default=datetime.now)

    resource = relationship("Resource")
    user = relationship("User", foreign_keys=[user_id])
    reviewer = relationship("User", foreign_keys=[return_reviewed_by])


class ResourceWaitlist(Base):
    """资源候补队列：时段被占满时排队，有人取消后按顺序通知"""
    __tablename__ = "resource_waitlist"
    __table_args__ = (UniqueConstraint("resource_id", "booking_date", "start_time", "user_id",
                                       name="uk_waitlist_slot_user"),)

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    resource_id = Column(BigInteger, ForeignKey("resources.id"), nullable=False)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    booking_date = Column(Date, nullable=False)
    start_time = Column(Time, nullable=False)
    status = Column(String(20), nullable=False, default="waiting")
    # waiting等待中 / notified已通知 / converted已转预约 / cancelled已取消 / expired已失效
    created_at = Column(DateTime, default=datetime.now)
    notified_at = Column(DateTime, nullable=True)

    resource = relationship("Resource")
    user = relationship("User", foreign_keys=[user_id])


class ResourceFavorite(Base):
    """常用资源收藏（收藏的资源在列表前排展示）"""
    __tablename__ = "resource_favorites"
    __table_args__ = (UniqueConstraint("user_id", "resource_id", name="uk_fav_user_res"),)

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    resource_id = Column(BigInteger, ForeignKey("resources.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.now)

    resource = relationship("Resource")


class GoodsCategory(Base):
    """商城商品分类表"""
    __tablename__ = "goods_categories"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    name = Column(String(50), unique=True, nullable=False)
    sort = Column(Integer, nullable=False, default=0)
    status = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime, default=datetime.now)


class ExchangeItem(Base):
    """商城商品表（时间分消费出口）"""
    __tablename__ = "exchange_items"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False)
    price = Column(Integer, nullable=False)                # 所需时间分（整数）
    stock = Column(Integer, nullable=False, default=0)
    description = Column(String(255), nullable=True)
    attributes = Column(Text, nullable=True)                # 规格参数（每行：名称：值）
    image = Column(String(255), nullable=True)
    status = Column(Integer, nullable=False, default=1)     # 1可兑换 0下架
    category_id = Column(BigInteger, ForeignKey("goods_categories.id"), nullable=True)
    unit = Column(String(30), nullable=True)                # 规格单位
    emoji = Column(String(10), nullable=True)               # 商品图标
    sales = Column(Integer, nullable=False, default=0)      # 累计兑换数量
    sort = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, default=datetime.now)

    category = relationship("GoodsCategory")


class PickupPoint(Base):
    """商城自提点表"""
    __tablename__ = "pickup_points"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False)
    address = Column(String(255), nullable=False)
    lng = Column(DECIMAL(10, 6), nullable=True)
    lat = Column(DECIMAL(10, 6), nullable=True)
    open_hours = Column(String(100), nullable=True)
    phone = Column(String(20), nullable=True)
    status = Column(Integer, nullable=False, default=1)
    creator_id = Column(BigInteger, nullable=True)   # 居民地图选点添加的创建人
    created_at = Column(DateTime, default=datetime.now)


class CartItem(Base):
    """商城购物车表"""
    __tablename__ = "cart_items"
    __table_args__ = (UniqueConstraint("user_id", "item_id", name="uk_cart_user_item"),)

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    item_id = Column(BigInteger, ForeignKey("exchange_items.id"), nullable=False)
    quantity = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime, default=datetime.now)

    item = relationship("ExchangeItem")


class ExchangeOrder(Base):
    """商城订单表（自提/送货上门；配送费由商城系统账号托管）"""
    __tablename__ = "exchange_orders"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    order_no = Column(String(32), unique=True, nullable=False)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    fulfillment = Column(String(20), nullable=False)        # pickup / delivery
    pickup_point_id = Column(BigInteger, ForeignKey("pickup_points.id"), nullable=True)
    pickup_code = Column(String(8), unique=True, nullable=True)
    pickup_date = Column(Date, nullable=True)
    delivery_address = Column(String(255), nullable=True)
    goods_amount = Column(Integer, nullable=False, default=0)
    delivery_fee = Column(Integer, nullable=False, default=0)
    total_amount = Column(Integer, nullable=False, default=0)
    status = Column(String(20), nullable=False, default="pending_pickup")
    # pending_pickup待自提 / pending_delivery待配送 / delivering配送中 / completed已完成 / cancelled已取消
    courier_id = Column(BigInteger, ForeignKey("users.id"), nullable=True)
    courier_fee = Column(Integer, nullable=False, default=0)
    remark = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.now)
    completed_at = Column(DateTime, nullable=True)
    cancelled_at = Column(DateTime, nullable=True)

    user = relationship("User", foreign_keys=[user_id])
    pickup_point = relationship("PickupPoint")
    courier = relationship("User", foreign_keys=[courier_id])
    items = relationship("ExchangeOrderItem", backref="order")


class ExchangeOrderItem(Base):
    """商城订单明细表"""
    __tablename__ = "exchange_order_items"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    order_id = Column(BigInteger, ForeignKey("exchange_orders.id"), nullable=False)
    item_id = Column(BigInteger, ForeignKey("exchange_items.id"), nullable=False)
    item_name = Column(String(100), nullable=False)
    price = Column(Integer, nullable=False)
    quantity = Column(Integer, nullable=False, default=1)
    subtotal = Column(Integer, nullable=False)

    item = relationship("ExchangeItem")


class FriendRequest(Base):
    """好友申请表"""
    __tablename__ = "friend_requests"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    from_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    to_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    message = Column(String(255), nullable=True)        # 打招呼消息
    status = Column(String(20), nullable=False, default="pending")
    # pending待处理 / accepted已通过 / rejected已拒绝
    created_at = Column(DateTime, default=datetime.now)
    handled_at = Column(DateTime, nullable=True)

    from_user = relationship("User", foreign_keys=[from_id])
    to_user = relationship("User", foreign_keys=[to_id])


class Friendship(Base):
    """好友关系表（双向各存一行：A→B 与 B→A）"""
    __tablename__ = "friendships"
    __table_args__ = (UniqueConstraint("user_id", "friend_id", name="uk_friend_pair"),)

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    friend_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.now)

    friend = relationship("User", foreign_keys=[friend_id])


class ElderCareSetting(Base):
    """独居关怀打卡设置表（老人开启"一键报平安"）"""
    __tablename__ = "elder_care_settings"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id"), unique=True, nullable=False)
    enabled = Column(Integer, nullable=False, default=0)          # 1已开启 0未开启
    warn_days = Column(Integer, nullable=False, default=2)        # 连续未打卡多少天触发预警
    last_checkin_at = Column(DateTime, nullable=True)             # 最后一次打卡时间
    checkin_streak = Column(Integer, nullable=False, default=0)   # 连续打卡天数
    total_checkins = Column(Integer, nullable=False, default=0)   # 累计打卡次数
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    user = relationship("User")


class CareWarning(Base):
    """安全预警与关怀台账表（扫描未打卡老人后生成，管理员填写关怀记录）"""
    __tablename__ = "care_warnings"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)      # 被预警的老人
    warn_time = Column(DateTime, nullable=False, default=datetime.now)        # 预警生成时间
    silent_days = Column(Integer, nullable=False)                             # 已静默天数
    status = Column(String(20), nullable=False, default="pending")            # pending待处理 / handled已关怀
    handler_id = Column(BigInteger, ForeignKey("users.id"), nullable=True)    # 处理的管理员
    handle_note = Column(String(500), nullable=True)                          # 关怀处理记录
    handled_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.now)

    user = relationship("User", foreign_keys=[user_id])
    handler = relationship("User", foreign_keys=[handler_id])


class ServiceReview(Base):
    """服务评价表（服务完成后双方互评，驱动信用分）"""
    __tablename__ = "service_reviews"
    __table_args__ = (UniqueConstraint("request_id", "reviewer_id", name="uk_request_reviewer"),)

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    request_id = Column(BigInteger, ForeignKey("service_requests.id"), nullable=False)
    reviewer_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)   # 评价人
    reviewed_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)   # 被评价人
    score = Column(Integer, nullable=False)                    # 1-5 星
    tags = Column(String(255), nullable=True)                  # 标签（逗号分隔）
    content = Column(String(500), nullable=True)               # 评价内容
    created_at = Column(DateTime, default=datetime.now)

    reviewer = relationship("User", foreign_keys=[reviewer_id])
    reviewed = relationship("User", foreign_keys=[reviewed_id])


class TimeLoan(Base):
    """时间币借条表（好友之间借还时间币）"""
    __tablename__ = "time_loans"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    borrower_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)   # 借款人
    lender_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)     # 出借人
    amount = Column(Integer, nullable=False)              # 借款金额（时间分，整数）
    purpose = Column(String(255), nullable=True)                # 借款用途
    repay_date = Column(Date, nullable=False)                   # 约定偿还日期
    repay_method = Column(String(20), nullable=False, default="coin")   # coin时间币 / other自行协商
    repay_note = Column(String(255), nullable=True)             # 偿还说明
    status = Column(String(20), nullable=False, default="pending")
    # pending待出借人同意 / active已借出 / repaid已还清 / rejected已拒绝
    created_at = Column(DateTime, default=datetime.now)
    handled_at = Column(DateTime, nullable=True)
    repaid_at = Column(DateTime, nullable=True)

    borrower = relationship("User", foreign_keys=[borrower_id])
    lender = relationship("User", foreign_keys=[lender_id])


class FamilySupport(Base):
    """亲情时间分月供（亲友之间每月自动赠与，不需要偿还）

    与借条的区别：借条是债务、到期要还；亲情月供是赠与、不用还。
    状态：pending 待对方确认 / active 生效中 / paused 已暂停 / closed 已关闭。
    """
    __tablename__ = "family_supports"
    __table_args__ = (UniqueConstraint("payer_id", "receiver_id", name="uk_family_pair"),)

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    payer_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)      # 赠送方
    receiver_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)   # 受赠方
    relation = Column(String(20), nullable=False, default="亲属")              # 子女/父母/亲属/朋友/其他
    monthly_amount = Column(Integer, nullable=False, default=60)               # 每月赠送时间分
    status = Column(String(20), nullable=False, default="pending")
    last_transfer_month = Column(String(7), nullable=True)                     # 最近转出月份 YYYY-MM（幂等）
    last_remind_month = Column(String(7), nullable=True)                       # 最近余额提醒月份（防重复）
    total_amount = Column(Integer, nullable=False, default=0)                  # 累计已赠送
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    payer = relationship("User", foreign_keys=[payer_id])
    receiver = relationship("User", foreign_keys=[receiver_id])


class Message(Base):
    """好友消息表（is_system=1 为系统消息，如新成为好友时的自动招呼）"""
    __tablename__ = "messages"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    from_id = Column(BigInteger, ForeignKey("users.id"), nullable=True)
    to_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    content = Column(String(500), nullable=False)
    is_read = Column(Integer, nullable=False, default=0)     # 1已读 0未读
    is_system = Column(Integer, nullable=False, default=0)   # 1系统消息
    created_at = Column(DateTime, default=datetime.now)


class ServiceInvite(Base):
    """服务邀请表（智能匹配：发布者手动邀请 + 超时无人接单系统自动派单）"""
    __tablename__ = "service_invites"
    __table_args__ = (UniqueConstraint("request_id", "volunteer_id", name="uk_invite"),)

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    request_id = Column(BigInteger, ForeignKey("service_requests.id"), nullable=False)
    volunteer_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    source = Column(String(10), nullable=False, default="manual")   # manual发布者邀请 / auto超时系统派单
    match_score = Column(DECIMAL(5, 2), nullable=True)              # 发起邀请时的智能匹配分（0-100）
    reason = Column(String(255), nullable=True)                     # 匹配理由
    status = Column(String(20), nullable=False, default="pending")  # pending/accepted/ignored/expired
    created_at = Column(DateTime, default=datetime.now)
    handled_at = Column(DateTime, nullable=True)

    request = relationship("ServiceRequest")
    volunteer = relationship("User", foreign_keys=[volunteer_id])


class EmergencyCall(Base):
    """紧急呼救表（一键呼救 → 在线志愿者响应 → 管理员处置）"""
    __tablename__ = "emergency_calls"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    elder_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    reason = Column(String(255), nullable=True)              # 呼救说明
    address = Column(String(255), nullable=True)             # 触发时快照
    contact_phone = Column(String(20), nullable=True)
    emergency_contact = Column(String(100), nullable=True)
    medical_note = Column(String(255), nullable=True)
    status = Column(String(20), nullable=False, default="triggered")
    # triggered待响应 / responding志愿者已响应 / handled已处置 / cancelled已取消（误报）
    responder_id = Column(BigInteger, ForeignKey("users.id"), nullable=True)
    responded_at = Column(DateTime, nullable=True)
    handler_id = Column(BigInteger, ForeignKey("users.id"), nullable=True)
    handle_note = Column(String(500), nullable=True)
    reward_amount = Column(Integer, nullable=True)            # 蓄水池发放的救助补助（时间分，整数）
    handled_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.now)

    elder = relationship("User", foreign_keys=[elder_id])
    responder = relationship("User", foreign_keys=[responder_id])
    handler = relationship("User", foreign_keys=[handler_id])


class Activity(Base):
    """社区活动表（发起 → 审核 → 接龙报名 → 志愿服务 → 结束结算）

    接龙报名：报名截止时间 = 活动开始时间（到点由定时任务流转为"进行中"并截止报名）；
    志愿补助：活动结束后，发起人确认到场志愿者，由公共蓄水池统一发放（社区公益基金）。
    """
    __tablename__ = "activities"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    organizer_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)   # 发起人
    title = Column(String(100), nullable=False)
    category = Column(String(50), nullable=False)
    # 文体娱乐/健康义诊/节日聚会/学习讲座/志愿服务/其他
    description = Column(Text, nullable=True)
    location = Column(String(255), nullable=False)
    start_time = Column(DateTime, nullable=False)          # 活动开始时间（= 报名截止）
    capacity = Column(Integer, nullable=False, default=0)  # 人数上限（0=不限，含志愿者）
    need_volunteer = Column(Integer, nullable=False, default=0)     # 是否招募活动志愿者
    allow_elder_volunteer = Column(Integer, nullable=False, default=0)  # 1=允许银龄志愿者参与（低风险活动）
    volunteer_slots = Column(Integer, nullable=False, default=0)    # 志愿岗位数
    volunteer_reward = Column(Integer, nullable=False, default=60)  # 每位志愿者补助（时间分，1小时=60分）
    volunteer_desc = Column(String(255), nullable=True)    # 岗位说明（需要2名帮厨、1名摄影…）
    audit_status = Column(Integer, nullable=False, default=0)   # 0待审核 1通过 2驳回
    audit_remark = Column(String(255), nullable=True)
    status = Column(String(20), nullable=False, default="signup")
    # signup报名中 / ongoing进行中 / finished已结束 / cancelled已取消
    settled_at = Column(DateTime, nullable=True)           # 结束结算时间（防重复结算）
    created_at = Column(DateTime, default=datetime.now)

    organizer = relationship("User")


class ActivitySignup(Base):
    """活动接龙报名表（含志愿岗位认领；同一活动每人一条，唯一索引兜底防重复）"""
    __tablename__ = "activity_signups"
    __table_args__ = (UniqueConstraint("activity_id", "user_id", name="uk_act_user"),)

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    activity_id = Column(BigInteger, ForeignKey("activities.id"), nullable=False)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    is_volunteer = Column(Integer, nullable=False, default=0)   # 1=认领志愿岗位
    remark = Column(String(100), nullable=True)                 # 接龙备注（如：带老伴一起去）
    attended = Column(Integer, nullable=False, default=0)       # 到场确认（结束结算时勾选）
    rewarded = Column(Integer, nullable=False, default=0)       # 志愿补助是否已发放
    created_at = Column(DateTime, default=datetime.now)

    user = relationship("User")


class ActivityPhoto(Base):
    """活动相册表（活动进行中/结束后由发起人上传）"""
    __tablename__ = "activity_photos"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    activity_id = Column(BigInteger, ForeignKey("activities.id"), nullable=False)
    uploader_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    path = Column(String(255), nullable=False)      # 相对路径（activities/xxx.jpg）
    created_at = Column(DateTime, default=datetime.now)

    uploader = relationship("User")


class ElderVolunteerQualification(Base):
    """银龄志愿者资格与评估表（老人接单准入机制）

    标准（与 routers/volunteers.py 一致）：
      年龄 60-69 可申请；70-79 最高 B 级；80+ 不开放接单资格（仅活动志愿岗）；
      能力评估 8 题×0-2 分，≥14 A 级、10-13 B 级、6-9 C 级、<6 不符合；
      资格有效期 6 个月，可暂停/驳回，管理员审核。
    """
    __tablename__ = "elder_volunteer_qualifications"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id"), unique=True, nullable=False)
    age_at_apply = Column(Integer, nullable=False)
    answers = Column(Text, nullable=True)              # 评估答案 JSON
    score = Column(Integer, nullable=False, default=0)  # 0-16
    level = Column(String(1), nullable=True)            # A / B / C
    status = Column(String(20), nullable=False, default="pending")
    # pending待审核 / approved已通过 / rejected已驳回 / suspended已暂停
    max_hours = Column(DECIMAL(3, 1), nullable=True)    # 单次最长时长（小时）
    allowed_categories = Column(String(255), nullable=True)  # 可接服务类型（逗号分隔）
    valid_until = Column(Date, nullable=True)           # 资格有效期
    consent = Column(Integer, nullable=False, default=0)
    reviewer_id = Column(BigInteger, ForeignKey("users.id"), nullable=True)
    review_note = Column(String(500), nullable=True)
    suspended_reason = Column(String(255), nullable=True)
    applied_at = Column(DateTime, default=datetime.now)
    reviewed_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    user = relationship("User", foreign_keys=[user_id])
    reviewer = relationship("User", foreign_keys=[reviewer_id])


class AiConversation(Base):
    """AI 助手会话表（每个用户可有多个会话，标题取首条提问）"""
    __tablename__ = "ai_conversations"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    title = Column(String(100), nullable=False, default="新对话")
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    user = relationship("User")


class AiMessage(Base):
    """AI 助手消息表（用户与助手的对话消息）"""
    __tablename__ = "ai_messages"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    conversation_id = Column(BigInteger, ForeignKey("ai_conversations.id"), nullable=False)
    role = Column(String(20), nullable=False)       # user / assistant
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.now)

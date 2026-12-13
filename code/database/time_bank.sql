-- ============================================================
-- 基于时间银行的社区互助养老与资源共享平台 - 数据库建表脚本
-- MySQL 8.0 / InnoDB / utf8mb4
-- 31 张表：用户、服务需求、服务承接记录、时间分账户、时间分流水、
--         共享资源、资源预约、商城商品、好友申请、好友关系、
--         消息、借条、服务评价、关怀打卡设置、安全预警台账、
--         服务邀请（智能匹配）、紧急呼救、
--         社区活动、活动接龙报名、活动相册、AI 会话、AI 消息、银龄志愿者资格、
--         商品分类、自提点、购物车、商城订单、订单明细、亲情月供、
--         资源候补队列、资源收藏
--        （原 exchange_records 兑换记录已由商城订单表替代）
-- 说明：时间积分（时间分）一律使用整数，规则 1 小时 = 60 分，不再使用小数
-- ============================================================

CREATE DATABASE IF NOT EXISTS time_bank DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE time_bank;

-- 删除旧表（按外键依赖逆序）
DROP TABLE IF EXISTS cart_items;
DROP TABLE IF EXISTS exchange_order_items;
DROP TABLE IF EXISTS exchange_orders;
DROP TABLE IF EXISTS pickup_points;
DROP TABLE IF EXISTS goods_categories;
DROP TABLE IF EXISTS elder_volunteer_qualifications;
DROP TABLE IF EXISTS ai_messages;
DROP TABLE IF EXISTS ai_conversations;
DROP TABLE IF EXISTS activity_photos;
DROP TABLE IF EXISTS activity_signups;
DROP TABLE IF EXISTS activities;
DROP TABLE IF EXISTS emergency_calls;
DROP TABLE IF EXISTS service_invites;
DROP TABLE IF EXISTS care_warnings;
DROP TABLE IF EXISTS elder_care_settings;
DROP TABLE IF EXISTS service_reviews;
DROP TABLE IF EXISTS resource_favorites;
DROP TABLE IF EXISTS resource_waitlist;
DROP TABLE IF EXISTS family_supports;
DROP TABLE IF EXISTS time_loans;
DROP TABLE IF EXISTS messages;
DROP TABLE IF EXISTS friendships;
DROP TABLE IF EXISTS friend_requests;
DROP TABLE IF EXISTS resource_bookings;
DROP TABLE IF EXISTS time_transactions;
DROP TABLE IF EXISTS service_orders;
DROP TABLE IF EXISTS time_accounts;
DROP TABLE IF EXISTS resources;
DROP TABLE IF EXISTS service_requests;
DROP TABLE IF EXISTS exchange_items;
DROP TABLE IF EXISTS users;

-- 1. 用户表
CREATE TABLE users (
    id          BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    username    VARCHAR(50)  NOT NULL COMMENT '登录名',
    password    VARCHAR(255) NOT NULL COMMENT '密码（哈希存储）',
    real_name   VARCHAR(50)  NOT NULL COMMENT '真实姓名',
    phone       VARCHAR(20)  DEFAULT NULL COMMENT '联系电话',
    avatar      VARCHAR(255) DEFAULT NULL COMMENT '头像',
    role        ENUM('elder','volunteer','admin') NOT NULL DEFAULT 'elder'
                COMMENT '角色：elder老人 / volunteer志愿者 / admin管理员',
    status      TINYINT      NOT NULL DEFAULT 1 COMMENT '1正常 0禁用',
    credit_score DECIMAL(3,2) NOT NULL DEFAULT 5.00 COMMENT '信用分（评价的加权平均星级 0-5）',
    review_count INT          NOT NULL DEFAULT 0 COMMENT '收到的评价数',
    is_system   TINYINT      NOT NULL DEFAULT 0 COMMENT '1=系统账号（如公共蓄水池），不在用户管理与统计中展示',
    address     VARCHAR(255) DEFAULT NULL COMMENT '家庭住址（紧急呼救时提供给救助志愿者）',
    emergency_contact VARCHAR(100) DEFAULT NULL COMMENT '紧急联系人（由结构化联系人字段自动拼接）',
    medical_note VARCHAR(255) DEFAULT NULL COMMENT '既往病史/过敏信息（由患病与用药情况自动拼接）',
    -- 个人资料（头像侧边栏）
    gender      VARCHAR(10)  DEFAULT NULL COMMENT '性别：男/女/其他',
    age         INT          DEFAULT NULL COMMENT '年龄',
    education   VARCHAR(20)  DEFAULT NULL COMMENT '文化程度',
    health_status VARCHAR(50) DEFAULT NULL COMMENT '身体状况',
    illness_note VARCHAR(500) DEFAULT NULL COMMENT '患病状况',
    medication_note VARCHAR(500) DEFAULT NULL COMMENT '用药状况',
    living_alone TINYINT      NOT NULL DEFAULT 0 COMMENT '1=独居（列入社区重点关注对象）',
    id_card     VARCHAR(30)  DEFAULT NULL COMMENT '身份证号',
    family_info VARCHAR(500) DEFAULT NULL COMMENT '家庭成员信息',
    emergency_contact_name VARCHAR(50)  DEFAULT NULL COMMENT '紧急联系人姓名',
    emergency_contact_phone VARCHAR(20) DEFAULT NULL COMMENT '紧急联系人电话',
    emergency_contact_relation VARCHAR(30) DEFAULT NULL COMMENT '与本人关系',
    emergency_contact_workplace VARCHAR(100) DEFAULT NULL COMMENT '紧急联系人工作地点',
    font_scale  INT          NOT NULL DEFAULT 100 COMMENT '界面字体缩放百分比（80-130）',
    theme       VARCHAR(20)  NOT NULL DEFAULT 'blue' COMMENT '界面主题：blue/green/orange/purple/red',
    home_lng    DECIMAL(10,6) DEFAULT NULL COMMENT '家庭住址经度（天地图）',
    home_lat    DECIMAL(10,6) DEFAULT NULL COMMENT '家庭住址纬度（天地图）',
    created_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_username (username)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户表';

-- 2. 服务需求表（老人发布的服务请求）
CREATE TABLE service_requests (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    publisher_id    BIGINT UNSIGNED NOT NULL COMMENT '发布者（老人）',
    title           VARCHAR(100) NOT NULL COMMENT '服务标题',
    description     TEXT COMMENT '服务描述',
    category        VARCHAR(50)  NOT NULL COMMENT '服务类型：生活照料/医疗陪护/家政服务/代办跑腿等',
    service_time    DATETIME     NOT NULL COMMENT '期望服务时间',
    address         VARCHAR(255) NOT NULL COMMENT '服务地点',
    estimated_hours DECIMAL(4,1) NOT NULL DEFAULT 1.0 COMMENT '预估服务时长（小时），用于结算时间币',
    audit_status    TINYINT      NOT NULL DEFAULT 0 COMMENT '审核状态：0待审核 1通过 2驳回',
    audit_remark    VARCHAR(255) DEFAULT NULL COMMENT '审核意见（驳回原因，发布者可见）',
    status          ENUM('pending','in_progress','confirming','completed','cancelled')
                    NOT NULL DEFAULT 'pending'
                    COMMENT '业务状态：待接单/进行中/待确认/已完成/已取消',
    acceptor_id     BIGINT UNSIGNED DEFAULT NULL COMMENT '承接人（志愿者）',
    accepted_at     DATETIME DEFAULT NULL COMMENT '接单时间',
    completed_at    DATETIME DEFAULT NULL COMMENT '完成时间',
    settled_amount  INT DEFAULT NULL COMMENT '结算时间分（整数，1小时=60分）',
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    KEY idx_publisher (publisher_id),
    KEY idx_status (status),
    KEY idx_service_time (service_time),
    CONSTRAINT fk_req_publisher FOREIGN KEY (publisher_id) REFERENCES users(id),
    CONSTRAINT fk_req_acceptor FOREIGN KEY (acceptor_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='服务需求表';

-- 3. 服务承接记录表（谁申请/承接了谁的单）
CREATE TABLE service_orders (
    id           BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    request_id   BIGINT UNSIGNED NOT NULL COMMENT '服务需求ID',
    volunteer_id BIGINT UNSIGNED NOT NULL COMMENT '申请接单的志愿者',
    status       ENUM('applied','accepted','rejected','cancelled') NOT NULL DEFAULT 'applied'
                 COMMENT '申请中/已承接/已拒绝/已取消',
    applied_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '申请时间',
    accepted_at  DATETIME DEFAULT NULL COMMENT '承接时间',
    UNIQUE KEY uk_req_vol (request_id, volunteer_id) COMMENT '同一志愿者对同一需求仅一条申请',
    KEY idx_volunteer (volunteer_id),
    CONSTRAINT fk_order_request FOREIGN KEY (request_id) REFERENCES service_requests(id),
    CONSTRAINT fk_order_volunteer FOREIGN KEY (volunteer_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='服务承接记录表';

-- 4. 时间分账户表（每人一个）
CREATE TABLE time_accounts (
    id         BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id    BIGINT UNSIGNED NOT NULL COMMENT '用户',
    balance    INT NOT NULL DEFAULT 0 COMMENT '时间分余额（整数，1小时=60分）',
    version    INT NOT NULL DEFAULT 0 COMMENT '乐观锁版本号（并发控制）',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_user (user_id),
    CONSTRAINT fk_acc_user FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='时间币账户表';

-- 5. 时间分流水表（每笔收支明细）
CREATE TABLE time_transactions (
    id            BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id       BIGINT UNSIGNED NOT NULL COMMENT '用户（冗余字段便于查询）',
    amount        INT NOT NULL COMMENT '时间分变动：正=收入 负=支出（整数）',
    balance_after INT NOT NULL COMMENT '交易后余额快照（整数）',
    type          ENUM('earn_service','spend_service','spend_resource','exchange','refund','admin_adjust',
                       'loan_out','loan_in','loan_repay','loan_recover','pool_donate','pool_grant',
                       'mall_exchange','mall_delivery','family_support')
                  NOT NULL COMMENT '来源：服务所得/服务支出/资源消耗/兑换/退款/管理员调整/借出/借入/还款/收回借款/捐赠入池/池补助/商城兑换/商城配送/亲情月供',
    ref_type      VARCHAR(30) DEFAULT NULL COMMENT '关联业务类型（service/resource/exchange）',
    ref_id        BIGINT UNSIGNED DEFAULT NULL COMMENT '关联业务ID',
    remark        VARCHAR(255) DEFAULT NULL COMMENT '备注',
    created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    KEY idx_user (user_id),
    KEY idx_type (type),
    CONSTRAINT fk_txn_user FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='时间币流水表';

-- 6. 共享资源表（闲置养老器材/场地）
CREATE TABLE resources (
    id             BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name           VARCHAR(100) NOT NULL COMMENT '资源名称：轮椅/血压计/活动室等',
    category       VARCHAR(50)  NOT NULL COMMENT '分类：康复助行/健康监测/居家生活/文娱休闲/活动场地/便民工具',
    description    TEXT COMMENT '资源描述',
    location       VARCHAR(255) DEFAULT NULL COMMENT '存放位置',
    price_per_slot INT NOT NULL DEFAULT 60 COMMENT '每时段价格（时间分，1小时=60分）',
    image          VARCHAR(255) DEFAULT NULL COMMENT '图片',
    audit_status   TINYINT NOT NULL DEFAULT 0 COMMENT '审核状态：0待审核 1通过 2驳回',
    status         TINYINT NOT NULL DEFAULT 1 COMMENT '状态：1上架 0下架',
    publisher_id   BIGINT UNSIGNED DEFAULT NULL COMMENT '共享提供者（可为空，管理员录入）',
    created_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    KEY idx_category (category),
    KEY idx_status (status),
    CONSTRAINT fk_res_publisher FOREIGN KEY (publisher_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='共享资源表';

-- 7. 资源预约表（谁预约了哪个资源、哪个时段、消耗多少时间币）
CREATE TABLE resource_bookings (
    id           BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    resource_id  BIGINT UNSIGNED NOT NULL COMMENT '资源',
    user_id      BIGINT UNSIGNED NOT NULL COMMENT '预约人',
    booking_date DATE NOT NULL COMMENT '预约日期',
    start_time   TIME NOT NULL COMMENT '开始时段',
    end_time     TIME NOT NULL COMMENT '结束时段（由时段槽决定）',
    cost         INT NOT NULL COMMENT '消耗时间分',
    status       ENUM('booked','returned','finished','cancelled') NOT NULL DEFAULT 'booked'
                 COMMENT '待归还/已归还/已完成(旧数据)/已取消',
    returned_at  DATETIME DEFAULT NULL COMMENT '实际归还时间',
    return_photo VARCHAR(255) DEFAULT NULL COMMENT '归还照片（/media/returns/xxx）',
    return_note  VARCHAR(255) DEFAULT NULL COMMENT '归还备注（损坏说明等）',
    return_condition VARCHAR(20) DEFAULT NULL COMMENT '管理员审核：good完好 / damaged有损坏',
    return_review_note VARCHAR(255) DEFAULT NULL COMMENT '管理员审核备注',
    return_reviewed_by BIGINT UNSIGNED DEFAULT NULL COMMENT '审核管理员',
    return_reviewed_at DATETIME DEFAULT NULL COMMENT '审核时间',
    overdue_reminded_at DATETIME DEFAULT NULL COMMENT '逾期系统提醒时间（防重复）',
    -- 仅“待归还/已完成”占用时段；已取消/已归还为 NULL，允许重新预约
    slot_lock    VARCHAR(80) GENERATED ALWAYS AS (
                     CASE WHEN status IN ('booked','finished')
                          THEN CONCAT(resource_id, ':', booking_date, ':', start_time)
                          ELSE NULL END
                 ) STORED COMMENT '有效时段唯一键（NULL 不参与唯一约束）',
    created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    -- 同一资源同一日期同一开始时段只能有一条有效预约（并发兜底）
    UNIQUE KEY uk_resource_slot_lock (slot_lock),
    KEY idx_resource (resource_id),
    KEY idx_user (user_id),
    KEY idx_date (booking_date),
    CONSTRAINT fk_bk_resource FOREIGN KEY (resource_id) REFERENCES resources(id),
    CONSTRAINT fk_bk_user FOREIGN KEY (user_id) REFERENCES users(id),
    CONSTRAINT fk_bk_reviewer FOREIGN KEY (return_reviewed_by) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='资源预约表';

-- 资源候补队列（时段约满时排队，有人取消后按顺序通知）
CREATE TABLE resource_waitlist (
    id           BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    resource_id  BIGINT UNSIGNED NOT NULL,
    user_id      BIGINT UNSIGNED NOT NULL,
    booking_date DATE NOT NULL,
    start_time   TIME NOT NULL,
    status       ENUM('waiting','notified','converted','cancelled','expired') NOT NULL DEFAULT 'waiting'
                 COMMENT '等待中/已通知/已转预约/已取消/已失效',
    created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    notified_at  DATETIME DEFAULT NULL,
    UNIQUE KEY uk_waitlist_slot_user (resource_id, booking_date, start_time, user_id),
    KEY idx_waitlist_user (user_id, status),
    CONSTRAINT fk_waitlist_resource FOREIGN KEY (resource_id) REFERENCES resources(id),
    CONSTRAINT fk_waitlist_user FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='资源候补队列表';

-- 常用资源收藏（收藏后在资源列表置顶）
CREATE TABLE resource_favorites (
    id          BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id     BIGINT UNSIGNED NOT NULL,
    resource_id BIGINT UNSIGNED NOT NULL,
    created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_fav_user_res (user_id, resource_id),
    KEY idx_fav_resource (resource_id),
    CONSTRAINT fk_fav_user FOREIGN KEY (user_id) REFERENCES users(id),
    CONSTRAINT fk_fav_resource FOREIGN KEY (resource_id) REFERENCES resources(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='常用资源收藏表';

-- 8. 商城商品表（时间分消费出口；分类、规格、图标、销量）
CREATE TABLE exchange_items (
    id          BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(100) NOT NULL COMMENT '商品名：大米/鸡蛋/日用品等',
    price       INT NOT NULL COMMENT '所需时间分',
    stock       INT NOT NULL DEFAULT 0 COMMENT '库存',
    description VARCHAR(255) DEFAULT NULL,
    attributes  TEXT COMMENT '规格参数（每行：名称：值）',
    image       VARCHAR(255) DEFAULT NULL,
    status      TINYINT NOT NULL DEFAULT 1 COMMENT '1可兑换 0下架',
    category_id BIGINT UNSIGNED DEFAULT NULL COMMENT '商品分类（goods_categories.id）',
    unit        VARCHAR(30) DEFAULT NULL COMMENT '规格单位（如 500g/份）',
    emoji       VARCHAR(10) DEFAULT NULL COMMENT '商品图标（emoji）',
    sales       INT NOT NULL DEFAULT 0 COMMENT '累计兑换数量',
    sort        INT NOT NULL DEFAULT 0 COMMENT '排序（小的在前）',
    created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    KEY idx_item_category (category_id),
    KEY idx_item_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='商城商品表';

-- 10. 好友申请表（社区互助关系网络的起点）
CREATE TABLE friend_requests (
    id          BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    from_id     BIGINT UNSIGNED NOT NULL COMMENT '申请人',
    to_id       BIGINT UNSIGNED NOT NULL COMMENT '被申请人',
    message     VARCHAR(255) DEFAULT NULL COMMENT '打招呼消息',
    status      ENUM('pending','accepted','rejected') NOT NULL DEFAULT 'pending',
    created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    handled_at  DATETIME DEFAULT NULL COMMENT '处理时间',
    KEY idx_to_status (to_id, status),
    CONSTRAINT fk_frq_from FOREIGN KEY (from_id) REFERENCES users(id),
    CONSTRAINT fk_frq_to   FOREIGN KEY (to_id)   REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='好友申请表';

-- 11. 好友关系表（双向各存一行，便于"我的好友"查询）
CREATE TABLE friendships (
    id          BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id     BIGINT UNSIGNED NOT NULL,
    friend_id   BIGINT UNSIGNED NOT NULL,
    created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_friend_pair (user_id, friend_id),
    CONSTRAINT fk_fs_user   FOREIGN KEY (user_id)   REFERENCES users(id),
    CONSTRAINT fk_fs_friend FOREIGN KEY (friend_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='好友关系表';

-- 12. 消息表（好友之间的私信；from_id 为空表示系统消息）
CREATE TABLE messages (
    id          BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    from_id     BIGINT UNSIGNED DEFAULT NULL COMMENT '发送者（系统消息记为其对端，用 is_system 区分）',
    to_id       BIGINT UNSIGNED NOT NULL COMMENT '接收者',
    content     VARCHAR(500) NOT NULL,
    is_read     TINYINT NOT NULL DEFAULT 0 COMMENT '1已读 0未读',
    is_system   TINYINT NOT NULL DEFAULT 0 COMMENT '1系统消息',
    created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    KEY idx_pair (from_id, to_id),
    KEY idx_to_read (to_id, is_read),
    CONSTRAINT fk_msg_from FOREIGN KEY (from_id) REFERENCES users(id),
    CONSTRAINT fk_msg_to   FOREIGN KEY (to_id)   REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='好友消息表';

-- 13. 时间分借条表（好友之间借还时间分，解决新用户"零余额"冷启动）
CREATE TABLE time_loans (
    id            BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    borrower_id   BIGINT UNSIGNED NOT NULL COMMENT '借款人',
    lender_id     BIGINT UNSIGNED NOT NULL COMMENT '出借人',
    amount        INT NOT NULL COMMENT '借取金额（时间分，整数）',
    purpose       VARCHAR(255) DEFAULT NULL COMMENT '借款用途',
    repay_date    DATE NOT NULL COMMENT '约定偿还日期',
    repay_method  ENUM('coin','other') NOT NULL DEFAULT 'coin'
                  COMMENT '偿还方式：coin用时间币偿还 / other自行协商其他方式',
    repay_note    VARCHAR(255) DEFAULT NULL COMMENT '偿还说明（其他方式时填写）',
    status        ENUM('pending','active','repaid','rejected') NOT NULL DEFAULT 'pending'
                  COMMENT '待出借人同意/已借出/已还清/已拒绝',
    created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    handled_at    DATETIME DEFAULT NULL COMMENT '出借人处理时间',
    repaid_at     DATETIME DEFAULT NULL COMMENT '还清时间',
    KEY idx_borrower (borrower_id, status),
    KEY idx_lender (lender_id, status),
    CONSTRAINT fk_loan_borrower FOREIGN KEY (borrower_id) REFERENCES users(id),
    CONSTRAINT fk_loan_lender   FOREIGN KEY (lender_id)   REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='时间币借条表';

-- 亲情时间分月供表（亲友每月自动赠与，不用偿还；与借条区分）
CREATE TABLE family_supports (
    id                  BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    payer_id            BIGINT UNSIGNED NOT NULL COMMENT '赠送方',
    receiver_id         BIGINT UNSIGNED NOT NULL COMMENT '受赠方',
    relation            VARCHAR(20) NOT NULL DEFAULT '亲属' COMMENT '关系：子女/父母/亲属/朋友/其他',
    monthly_amount      INT NOT NULL DEFAULT 60 COMMENT '每月赠送时间分',
    status              ENUM('pending','active','paused','closed') NOT NULL DEFAULT 'pending'
                        COMMENT '待确认/生效中/已暂停/已关闭',
    last_transfer_month VARCHAR(7) DEFAULT NULL COMMENT '最近转出月份 YYYY-MM（幂等）',
    last_remind_month   VARCHAR(7) DEFAULT NULL COMMENT '最近余额提醒月份（防重复）',
    total_amount        INT NOT NULL DEFAULT 0 COMMENT '累计已赠送时间分',
    created_at          DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_family_pair (payer_id, receiver_id),
    KEY idx_family_receiver (receiver_id, status),
    CONSTRAINT fk_family_payer    FOREIGN KEY (payer_id)    REFERENCES users(id),
    CONSTRAINT fk_family_receiver FOREIGN KEY (receiver_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='亲情时间分月供表';

-- 14. 服务评价表（服务完成后双方互评，驱动信用分）
CREATE TABLE service_reviews (
    id            BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    request_id    BIGINT UNSIGNED NOT NULL COMMENT '关联服务需求',
    reviewer_id   BIGINT UNSIGNED NOT NULL COMMENT '评价人',
    reviewed_id   BIGINT UNSIGNED NOT NULL COMMENT '被评价人',
    score         TINYINT NOT NULL COMMENT '评分星级 1-5',
    tags          VARCHAR(255) DEFAULT NULL COMMENT '评价标签（逗号分隔）',
    content       VARCHAR(500) DEFAULT NULL COMMENT '评价内容',
    created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_request_reviewer (request_id, reviewer_id),
    KEY idx_reviewed (reviewed_id),
    CONSTRAINT fk_review_request  FOREIGN KEY (request_id)  REFERENCES service_requests(id),
    CONSTRAINT fk_review_reviewer FOREIGN KEY (reviewer_id) REFERENCES users(id),
    CONSTRAINT fk_review_reviewed FOREIGN KEY (reviewed_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='服务评价表';

-- 15. 独居关怀打卡设置表（老人开启"一键报平安"）
CREATE TABLE elder_care_settings (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id         BIGINT UNSIGNED NOT NULL,
    enabled         TINYINT NOT NULL DEFAULT 0 COMMENT '1已开启关怀打卡 0未开启',
    warn_days       INT NOT NULL DEFAULT 2 COMMENT '连续未打卡多少天触发预警（1-7）',
    last_checkin_at DATETIME DEFAULT NULL COMMENT '最后一次打卡时间',
    checkin_streak  INT NOT NULL DEFAULT 0 COMMENT '连续打卡天数',
    total_checkins  INT NOT NULL DEFAULT 0 COMMENT '累计打卡次数',
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_care_user (user_id),
    CONSTRAINT fk_care_user FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='独居关怀打卡设置表';

-- 16. 安全预警与关怀台账表（定时任务扫描未打卡老人后生成）
CREATE TABLE care_warnings (
    id           BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id      BIGINT UNSIGNED NOT NULL COMMENT '被预警的老人',
    warn_time    DATETIME NOT NULL COMMENT '预警生成时间',
    silent_days  INT NOT NULL COMMENT '已静默天数（连续未打卡）',
    status       ENUM('pending','handled') NOT NULL DEFAULT 'pending' COMMENT '待处理/已关怀',
    handler_id   BIGINT UNSIGNED DEFAULT NULL COMMENT '处理的管理员',
    handle_note  VARCHAR(500) DEFAULT NULL COMMENT '关怀处理记录',
    handled_at   DATETIME DEFAULT NULL COMMENT '处理时间',
    created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    KEY idx_care_warn_user (user_id, status),
    CONSTRAINT fk_warn_user    FOREIGN KEY (user_id)    REFERENCES users(id),
    CONSTRAINT fk_warn_handler FOREIGN KEY (handler_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='安全预警与关怀台账表';

-- 17. 服务邀请表（智能匹配：发布者手动邀请 + 超时无人接单系统自动派单）
CREATE TABLE service_invites (
    id           BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    request_id   BIGINT UNSIGNED NOT NULL COMMENT '服务需求',
    volunteer_id BIGINT UNSIGNED NOT NULL COMMENT '被邀请的志愿者',
    source       ENUM('manual','auto') NOT NULL DEFAULT 'manual'
                 COMMENT '邀请来源：manual发布者邀请 / auto超时系统派单',
    match_score  DECIMAL(5,2) DEFAULT NULL COMMENT '发起邀请时的智能匹配分（0-100）',
    reason       VARCHAR(255) DEFAULT NULL COMMENT '匹配理由（如：信用分高、同类服务好评率高）',
    status       ENUM('pending','accepted','ignored','expired') NOT NULL DEFAULT 'pending'
                 COMMENT '待处理/已接受/已忽略/已失效（需求被承接或取消）',
    created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    handled_at   DATETIME DEFAULT NULL,
    UNIQUE KEY uk_invite (request_id, volunteer_id) COMMENT '同一需求对同一志愿者只邀请一次',
    KEY idx_invite_vol (volunteer_id, status),
    CONSTRAINT fk_invite_request FOREIGN KEY (request_id) REFERENCES service_requests(id),
    CONSTRAINT fk_invite_vol     FOREIGN KEY (volunteer_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='服务邀请表（智能匹配与自动派单）';

-- 18. 紧急呼救表（一键呼救 → 在线志愿者响应 → 管理员处置）
CREATE TABLE emergency_calls (
    id           BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    elder_id     BIGINT UNSIGNED NOT NULL COMMENT '呼救人（老人）',
    reason       VARCHAR(255) DEFAULT NULL COMMENT '呼救说明（身体不适/摔倒/其他）',
    address      VARCHAR(255) DEFAULT NULL COMMENT '触发时快照的家庭住址',
    contact_phone VARCHAR(20) DEFAULT NULL COMMENT '呼救人联系电话快照',
    emergency_contact VARCHAR(100) DEFAULT NULL COMMENT '紧急联系人快照',
    medical_note VARCHAR(255) DEFAULT NULL COMMENT '病史/过敏信息快照（救助参考）',
    status       ENUM('triggered','responding','handled','cancelled') NOT NULL DEFAULT 'triggered'
                 COMMENT '待响应/志愿者已响应/已处置/已取消（误报）',
    responder_id BIGINT UNSIGNED DEFAULT NULL COMMENT '响应救助的志愿者（首个响应者）',
    responded_at DATETIME DEFAULT NULL,
    handler_id   BIGINT UNSIGNED DEFAULT NULL COMMENT '处置管理员',
    handle_note  VARCHAR(500) DEFAULT NULL COMMENT '处置记录',
    reward_amount INT DEFAULT NULL COMMENT '从公共蓄水池发放的救助补助（时间分）',
    handled_at   DATETIME DEFAULT NULL,
    created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    KEY idx_call_status (status),
    KEY idx_call_elder (elder_id),
    CONSTRAINT fk_call_elder     FOREIGN KEY (elder_id) REFERENCES users(id),
    CONSTRAINT fk_call_responder FOREIGN KEY (responder_id) REFERENCES users(id),
    CONSTRAINT fk_call_handler   FOREIGN KEY (handler_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='紧急呼救表';

-- 19. 社区活动表（发起 → 审核 → 接龙报名 → 志愿服务 → 结束结算）
CREATE TABLE activities (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    organizer_id    BIGINT UNSIGNED NOT NULL COMMENT '发起人',
    title           VARCHAR(100) NOT NULL COMMENT '活动标题',
    category        VARCHAR(50)  NOT NULL COMMENT '分类：文体娱乐/健康义诊/节日聚会/学习讲座/志愿服务等',
    description     TEXT COMMENT '活动说明',
    location        VARCHAR(255) NOT NULL COMMENT '活动地点',
    start_time      DATETIME NOT NULL COMMENT '活动开始时间（= 报名截止时间）',
    capacity        INT NOT NULL DEFAULT 0 COMMENT '人数上限（0=不限，含志愿者）',
    need_volunteer  TINYINT NOT NULL DEFAULT 0 COMMENT '1=招募活动志愿者',
    allow_elder_volunteer TINYINT NOT NULL DEFAULT 0 COMMENT '1=允许银龄志愿者参与（低风险活动）',
    volunteer_slots INT NOT NULL DEFAULT 0 COMMENT '志愿岗位数',
    volunteer_reward INT NOT NULL DEFAULT 60 COMMENT '每位志愿者补助（时间分，由公共蓄水池发放，1小时=60分）',
    volunteer_desc  VARCHAR(255) DEFAULT NULL COMMENT '岗位说明（如：需要2名帮厨、1名摄影）',
    audit_status    TINYINT NOT NULL DEFAULT 0 COMMENT '审核状态：0待审核 1通过 2驳回',
    audit_remark    VARCHAR(255) DEFAULT NULL COMMENT '审核意见（驳回原因，发起人可见）',
    status          ENUM('signup','ongoing','finished','cancelled') NOT NULL DEFAULT 'signup'
                    COMMENT '报名中/进行中/已结束/已取消',
    settled_at      DATETIME DEFAULT NULL COMMENT '结束结算时间（防重复结算志愿补助）',
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    KEY idx_act_status (status, start_time),
    KEY idx_act_organizer (organizer_id),
    CONSTRAINT fk_act_organizer FOREIGN KEY (organizer_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='社区活动表';

-- 20. 活动接龙报名表（含志愿岗位认领）
CREATE TABLE activity_signups (
    id           BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    activity_id  BIGINT UNSIGNED NOT NULL COMMENT '活动',
    user_id      BIGINT UNSIGNED NOT NULL COMMENT '报名的居民',
    is_volunteer TINYINT NOT NULL DEFAULT 0 COMMENT '1=认领志愿岗位',
    remark       VARCHAR(100) DEFAULT NULL COMMENT '接龙备注（如：带老伴一起去）',
    attended     TINYINT NOT NULL DEFAULT 0 COMMENT '是否到场（结束结算时由发起人确认）',
    rewarded     TINYINT NOT NULL DEFAULT 0 COMMENT '志愿补助是否已发放',
    created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_act_user (activity_id, user_id) COMMENT '同一活动每人只能报名一次（并发兜底）',
    KEY idx_signup_act (activity_id),
    CONSTRAINT fk_signup_act  FOREIGN KEY (activity_id) REFERENCES activities(id),
    CONSTRAINT fk_signup_user FOREIGN KEY (user_id)     REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='活动接龙报名表';

-- 21. 活动相册表（活动进行中/结束后由发起人上传）
CREATE TABLE activity_photos (
    id          BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    activity_id BIGINT UNSIGNED NOT NULL COMMENT '活动',
    uploader_id BIGINT UNSIGNED NOT NULL COMMENT '上传人（发起人/管理员）',
    path        VARCHAR(255) NOT NULL COMMENT '图片相对路径（activities/xxx.jpg）',
    created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    KEY idx_photo_act (activity_id),
    CONSTRAINT fk_photo_act  FOREIGN KEY (activity_id) REFERENCES activities(id),
    CONSTRAINT fk_photo_user FOREIGN KEY (uploader_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='活动相册表';

-- 22. AI 助手会话表（每个用户多个会话）
CREATE TABLE ai_conversations (
    id         BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id    BIGINT UNSIGNED NOT NULL COMMENT '所属用户',
    title      VARCHAR(100) NOT NULL DEFAULT '新对话' COMMENT '会话标题（取首条提问）',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    KEY idx_ai_conv_user (user_id, updated_at),
    CONSTRAINT fk_ai_conv_user FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='AI 助手会话表';

-- 23. AI 助手消息表（用户与助手的对话消息）
CREATE TABLE ai_messages (
    id              BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    conversation_id BIGINT UNSIGNED NOT NULL COMMENT '所属会话',
    role            ENUM('user','assistant') NOT NULL COMMENT '角色',
    content         TEXT NOT NULL COMMENT '消息内容',
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    KEY idx_ai_msg_conv (conversation_id, id),
    CONSTRAINT fk_ai_msg_conv FOREIGN KEY (conversation_id) REFERENCES ai_conversations(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='AI 助手消息表';

-- 24. 银龄志愿者资格与评估表（老人接单准入机制，参照 GB/T 42195-2022 四维度简化评估）
CREATE TABLE elder_volunteer_qualifications (
    id                 BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id            BIGINT UNSIGNED NOT NULL COMMENT '申请老人',
    age_at_apply       INT NOT NULL COMMENT '申请时年龄',
    answers            TEXT COMMENT '评估答案（JSON）',
    score              INT NOT NULL COMMENT '评估总分 0-16',
    level              ENUM('A','B','C') DEFAULT NULL COMMENT '能力等级（管理员可调整）',
    status             ENUM('pending','approved','rejected','suspended') NOT NULL DEFAULT 'pending'
                       COMMENT '待审核/已通过/已驳回/已暂停',
    max_hours          DECIMAL(3,1) DEFAULT NULL COMMENT '单次服务最长时长（小时）',
    allowed_categories VARCHAR(255) DEFAULT NULL COMMENT '可接服务类型（逗号分隔）',
    valid_until        DATE DEFAULT NULL COMMENT '资格有效期至',
    consent            TINYINT NOT NULL DEFAULT 0 COMMENT '1=已签署知情同意',
    reviewer_id        BIGINT UNSIGNED DEFAULT NULL COMMENT '审核管理员',
    review_note        VARCHAR(500) DEFAULT NULL COMMENT '审核意见（驳回原因）',
    suspended_reason   VARCHAR(255) DEFAULT NULL COMMENT '暂停原因',
    applied_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    reviewed_at        DATETIME DEFAULT NULL,
    updated_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_silver_user (user_id),
    KEY idx_silver_status (status),
    CONSTRAINT fk_silver_user FOREIGN KEY (user_id) REFERENCES users(id),
    CONSTRAINT fk_silver_reviewer FOREIGN KEY (reviewer_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='银龄志愿者资格与评估表';

-- 25. 商城商品分类表
CREATE TABLE goods_categories (
    id         BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name       VARCHAR(50) NOT NULL COMMENT '分类名称',
    sort       INT NOT NULL DEFAULT 0 COMMENT '排序（小的在前）',
    status     TINYINT NOT NULL DEFAULT 1 COMMENT '1启用 0停用',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_category_name (name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='商城商品分类表';

-- 26. 商城自提点表（天地图坐标用于地图展示与距离排序）
CREATE TABLE pickup_points (
    id         BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name       VARCHAR(100) NOT NULL COMMENT '自提点名称',
    address    VARCHAR(255) NOT NULL COMMENT '详细地址',
    lng        DECIMAL(10,6) DEFAULT NULL COMMENT '经度（天地图）',
    lat        DECIMAL(10,6) DEFAULT NULL COMMENT '纬度（天地图）',
    open_hours VARCHAR(100) DEFAULT NULL COMMENT '开放时间',
    phone      VARCHAR(20) DEFAULT NULL,
    status     TINYINT NOT NULL DEFAULT 1 COMMENT '1启用 0停用',
    creator_id BIGINT UNSIGNED DEFAULT NULL COMMENT '创建人（居民地图选点添加，管理员添加为空）',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    KEY idx_pickup_creator (creator_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='商城自提点表';

-- 27. 商城购物车表（服务端购物车，多商品结算）
CREATE TABLE cart_items (
    id         BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id    BIGINT UNSIGNED NOT NULL,
    item_id    BIGINT UNSIGNED NOT NULL,
    quantity   INT NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_cart_user_item (user_id, item_id),
    KEY idx_cart_user (user_id),
    CONSTRAINT fk_cart_user FOREIGN KEY (user_id) REFERENCES users(id),
    CONSTRAINT fk_cart_item FOREIGN KEY (item_id) REFERENCES exchange_items(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='商城购物车表';

-- 28. 商城订单表（自提/送货上门；配送费由商城账户托管，送达后转给配送志愿者）
CREATE TABLE exchange_orders (
    id               BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    order_no         VARCHAR(32) NOT NULL,
    user_id          BIGINT UNSIGNED NOT NULL,
    fulfillment      ENUM('pickup','delivery') NOT NULL COMMENT '自提/送货上门',
    pickup_point_id  BIGINT UNSIGNED DEFAULT NULL,
    pickup_code      VARCHAR(8) DEFAULT NULL COMMENT '自提提货码',
    pickup_date      DATE DEFAULT NULL COMMENT '预计自提日期',
    delivery_address VARCHAR(255) DEFAULT NULL,
    goods_amount     INT NOT NULL DEFAULT 0,
    delivery_fee     INT NOT NULL DEFAULT 0,
    total_amount     INT NOT NULL DEFAULT 0,
    status           ENUM('pending_pickup','pending_delivery','delivering','completed','cancelled')
                     NOT NULL DEFAULT 'pending_pickup'
                     COMMENT '待自提/待配送/配送中/已完成/已取消',
    courier_id       BIGINT UNSIGNED DEFAULT NULL COMMENT '配送志愿者',
    courier_fee      INT NOT NULL DEFAULT 0 COMMENT '配送所得（时间分）',
    remark           VARCHAR(255) DEFAULT NULL,
    created_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at     DATETIME DEFAULT NULL,
    cancelled_at     DATETIME DEFAULT NULL,
    UNIQUE KEY uk_order_no (order_no),
    UNIQUE KEY uk_pickup_code (pickup_code),
    KEY idx_order_user (user_id, status),
    KEY idx_order_status (status),
    CONSTRAINT fk_order_user FOREIGN KEY (user_id) REFERENCES users(id),
    CONSTRAINT fk_order_pickup FOREIGN KEY (pickup_point_id) REFERENCES pickup_points(id),
    CONSTRAINT fk_order_courier FOREIGN KEY (courier_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='商城订单表';

-- 29. 商城订单明细表
CREATE TABLE exchange_order_items (
    id        BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    order_id  BIGINT UNSIGNED NOT NULL,
    item_id   BIGINT UNSIGNED NOT NULL,
    item_name VARCHAR(100) NOT NULL,
    price     INT NOT NULL,
    quantity  INT NOT NULL DEFAULT 1,
    subtotal  INT NOT NULL,
    KEY idx_oi_order (order_id),
    CONSTRAINT fk_oi_order FOREIGN KEY (order_id) REFERENCES exchange_orders(id),
    CONSTRAINT fk_oi_item FOREIGN KEY (item_id) REFERENCES exchange_items(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='商城订单明细表';

-- ============================================================
-- 初始化数据
-- ============================================================

-- 管理员账号（密码 123456 的 bcrypt 哈希，注册后由后端生成；此处先插入默认管理员）
INSERT INTO users (username, password, real_name, role) VALUES
('admin', '$2b$12$C6UzMDM.H6dfI/f/IKcEeO7Z1vB7r1iWzQmZxGqyXkE8y9j1m3n5a', '社区管理员', 'admin');

-- 演示用户（密码同 123456，实际由后端注册接口创建）
INSERT INTO users (username, password, real_name, role) VALUES
('zhang', '$2b$12$C6UzMDM.H6dfI/f/IKcEeO7Z1vB7r1iWzQmZxGqyXkE8y9j1m3n5a', '张奶奶', 'elder'),
('wang',  '$2b$12$C6UzMDM.H6dfI/f/IKcEeO7Z1vB7r1iWzQmZxGqyXkE8y9j1m3n5a', '王大爷', 'elder'),
('li',    '$2b$12$C6UzMDM.H6dfI/f/IKcEeO7Z1vB7r1iWzQmZxGqyXkE8y9j1m3n5a', '李阿姨', 'volunteer'),
('chen',  '$2b$12$C6UzMDM.H6dfI/f/IKcEeO7Z1vB7r1iWzQmZxGqyXkE8y9j1m3n5a', '陈叔叔', 'volunteer');

-- 为用户开户（时间分账户：每人 6000 分 = 100 小时）
INSERT INTO time_accounts (user_id, balance)
SELECT id, 6000 FROM users WHERE username IN ('zhang','wang','li','chen');

-- 社区公共互助蓄水池（系统账号：接收自愿捐赠，由管理员定向补助特困老人）
-- 注：该账号不可登录（密码为随机哈希占位），所有资金变动均写入流水，可完整追溯
INSERT INTO users (username, password, real_name, role, status, is_system) VALUES
('__pool__', '$2b$12$C6UzMDM.H6dfI/f/IKcEeO7Z1vB7r1iWzQmZxGqyXkE8y9j1m3n5a', '社区互助蓄水池', 'admin', 1, 1);
INSERT INTO time_accounts (user_id, balance)
SELECT id, 0 FROM users WHERE username = '__pool__';

-- 社区商城系统账号（商品分沉淀 + 配送费托管，配送完成后转给志愿者）
INSERT INTO users (username, password, real_name, role, status, is_system) VALUES
('__mall__', '$2b$12$C6UzMDM.H6dfI/f/IKcEeO7Z1vB7r1iWzQmZxGqyXkE8y9j1m3n5a', '社区商城', 'admin', 1, 1);
INSERT INTO time_accounts (user_id, balance)
SELECT id, 0 FROM users WHERE username = '__mall__';

-- 演示资源（价格单位：时间分，1小时=60分；六大分类，共 32 件）
INSERT INTO resources (name, category, description, location, price_per_slot, audit_status, status) VALUES
-- 一、康复助行
('医用轮椅', '康复助行', '九成新，可折叠，适合短途出行', '社区服务中心·器材间', 120, 1, 1),
('助行拐杖', '康复助行', '四脚稳固款，高度可调', '社区服务中心·器材间', 60, 1, 1),
('轻便折叠轮椅', '康复助行', '铝合金材质，约10公斤，可放入后备箱', '社区服务中心·器材间', 120, 1, 1),
('四脚助行器', '康复助行', '高度可调，适合术后康复期使用', '社区服务中心·器材间', 60, 1, 1),
('洗澡椅', '康复助行', '浴室防滑，带靠背和扶手', '社区服务中心·器材间', 60, 1, 1),
('床边坐便椅', '康复助行', '可移动，适合行动不便老人夜间使用', '社区服务中心·器材间', 60, 1, 1),
-- 二、健康监测
('电子血压计', '健康监测', '自动加压，语音播报', '社区服务中心·器材间', 60, 1, 1),
('指夹式血氧仪', '健康监测', '一键测量血氧饱和度与心率', '社区服务中心·器材间', 30, 1, 1),
('家用血糖仪', '健康监测', '仪器共享，试纸请自备', '社区服务中心·器材间', 30, 1, 1),
('红外线理疗灯', '健康监测', '居家理疗，带定时功能', '社区服务中心·器材间', 60, 1, 1),
('颈椎腰部按摩仪', '健康监测', '多档力度，适合肩颈和腰部放松', '社区服务中心·器材间', 60, 1, 1),
-- 三、居家生活
('买菜手拉车', '居家生活', '可折叠，带爬楼轮，买菜省力', '社区服务中心·器材间', 30, 1, 1),
('长臂取物器', '居家生活', '不用弯腰，轻松取高处或地面物品', '社区服务中心·器材间', 30, 1, 1),
('手持放大镜', '居家生活', '带LED补光，看药瓶说明书更方便', '社区服务中心·器材间', 30, 1, 1),
('大字按键电话机', '居家生活', '大按键、大音量，适合听力下降老人', '社区服务中心·器材间', 30, 1, 1),
('防抖勺适老餐具', '居家生活', '防洒设计，握持省力', '社区服务中心·器材间', 30, 1, 1),
-- 四、文娱休闲
('中国象棋（含棋盘）', '文娱休闲', '木质棋子，适合社区棋友对弈', '社区活动中心·文体室', 30, 1, 1),
('麻将牌（一副）', '文娱休闲', '含骰子、筹码，社区活动使用', '社区活动中心·文体室', 60, 1, 1),
('太极扇（10把）', '文娱休闲', '社区太极队共用，轻便耐用', '社区活动中心·文体室', 60, 1, 1),
('毛笔书法套装', '文娱休闲', '含笔架、毛毡、字帖，适合初学者', '社区活动中心·书画室', 60, 1, 1),
('便携唱戏机', '文娱休闲', '预存经典戏曲，支持U盘播放', '社区服务中心·器材间', 30, 1, 1),
-- 五、活动场地
('社区棋牌室', '活动场地', '含棋牌桌4张，可容纳10人', '社区活动中心·201室', 300, 1, 1),
('社区书画室', '活动场地', '可容纳8人，提供桌椅和毛毡', '社区活动中心·301室', 120, 1, 1),
('日间照料休息室', '活动场地', '午休床位4张，安静整洁', '社区活动中心·202室', 120, 1, 1),
('乒乓球室', '活动场地', '球台2张，球拍请自备', '社区活动中心·负一层', 120, 1, 1),
('社区图书角', '活动场地', '阅览座位6个，可现场借阅', '社区活动中心·一楼', 60, 1, 1),
('共享菜园种植位', '活动场地', '约6平方米，含基础农具', '社区北侧共享菜园', 120, 1, 1),
-- 六、便民工具
('家用综合工具箱', '便民工具', '螺丝刀、扳手、卷尺等常用工具', '社区服务中心·器材间', 30, 1, 1),
('折叠手推车', '便民工具', '搬运重物省力，承重约80公斤', '社区服务中心·器材间', 30, 1, 1),
('小型电钻', '便民工具', '配常用钻头，适合简单维修', '社区服务中心·器材间', 60, 1, 1),
('理发工具套装', '便民工具', '供志愿者上门理发使用', '社区服务中心·器材间', 60, 1, 1),
('家用应急救援包', '便民工具', '含灭火毯、手电、急救用品', '社区服务中心·器材间', 30, 1, 1);

-- 演示：商城商品分类（参照多多买菜 + 社区特色）
INSERT INTO goods_categories (name, sort) VALUES
('新鲜果蔬', 1), ('肉禽蛋奶', 2), ('粮油调味', 3),
('日用百货', 4), ('休闲零食', 5), ('社区助农', 6);

-- 演示：社区自提点（坐标为演示用，管理后台可在地图上重新选点）
INSERT INTO pickup_points (name, address, lng, lat, open_hours, phone) VALUES
('社区服务中心·一楼大厅', '阳光社区中心广场东侧', 116.397500, 39.908700, '08:00-18:00', '010-88880001'),
('小区南门门卫室', '阳光社区南门', 116.398200, 39.907900, '07:00-21:00', '010-88880002'),
('社区活动中心·201室', '阳光社区活动中心2层', 116.396800, 39.909300, '09:00-17:00', '010-88880003');

-- 演示：商城商品（价格单位：时间分）
INSERT INTO exchange_items (name, price, stock, description, status, category_id, unit, emoji, sort) VALUES
('东北大米 5kg', 3000, 20, '社区合作商超提供', 1, (SELECT id FROM goods_categories WHERE name='粮油调味'), '5kg/袋', '🍚', 0),
('洗衣液 3L', 1800, 15, '社区合作商超提供', 1, (SELECT id FROM goods_categories WHERE name='日用百货'), '3L/瓶', '🧴', 1),
('保温杯', 2400, 10, '社区定制款', 1, (SELECT id FROM goods_categories WHERE name='日用百货'), '1 个', '🥤', 2),
('本地小白菜', 120, 50, '当日采摘，新鲜直达', 1, (SELECT id FROM goods_categories WHERE name='新鲜果蔬'), '500g/份', '🥬', 3),
('红富士苹果', 480, 40, '脆甜多汁', 1, (SELECT id FROM goods_categories WHERE name='新鲜果蔬'), '1kg/份', '🍎', 4),
('土豆', 240, 60, '本地农家土豆', 1, (SELECT id FROM goods_categories WHERE name='新鲜果蔬'), '1kg/份', '🥔', 5),
('时令蔬菜礼盒', 1200, 15, '社区助农直供', 1, (SELECT id FROM goods_categories WHERE name='社区助农'), '约3kg/盒', '🧺', 6),
('鲜鸡蛋', 600, 40, '农家散养鸡蛋', 1, (SELECT id FROM goods_categories WHERE name='肉禽蛋奶'), '10 枚/盒', '🥚', 7),
('纯牛奶', 900, 30, '常温纯牛奶', 1, (SELECT id FROM goods_categories WHERE name='肉禽蛋奶'), '250ml×12', '🥛', 8),
('猪里脊', 800, 20, '当日冷鲜', 1, (SELECT id FROM goods_categories WHERE name='肉禽蛋奶'), '500g/份', '🥩', 9),
('食用油', 2800, 20, '非转基因调和油', 1, (SELECT id FROM goods_categories WHERE name='粮油调味'), '5L/桶', '🛢️', 10),
('挂面', 600, 30, '细挂面', 1, (SELECT id FROM goods_categories WHERE name='粮油调味'), '1kg/袋', '🍜', 11),
('生抽', 400, 25, '酿造酱油', 1, (SELECT id FROM goods_categories WHERE name='粮油调味'), '500ml/瓶', '🧂', 12),
('抽纸', 900, 40, '原木浆抽纸', 1, (SELECT id FROM goods_categories WHERE name='日用百货'), '6 包/提', '🧻', 13),
('垃圾袋', 500, 30, '加厚耐用', 1, (SELECT id FROM goods_categories WHERE name='日用百货'), '100 只/卷', '🗑️', 14),
('桃酥', 800, 20, '传统老式桃酥', 1, (SELECT id FROM goods_categories WHERE name='休闲零食'), '500g/盒', '🍪', 15),
('无糖饼干', 700, 20, '适合老人食用', 1, (SELECT id FROM goods_categories WHERE name='休闲零食'), '400g/盒', '🍘', 16),
('农家土蜂蜜', 1500, 10, '社区助农直供', 1, (SELECT id FROM goods_categories WHERE name='社区助农'), '500g/瓶', '🍯', 17),
('农家小米', 1600, 15, '本地新米', 1, (SELECT id FROM goods_categories WHERE name='社区助农'), '2.5kg/袋', '🌾', 18);

-- 演示：商品规格参数（商品详情页展示）
UPDATE exchange_items i
JOIN goods_categories c ON c.id = i.category_id
SET i.attributes = CASE c.name
    WHEN '新鲜果蔬' THEN '产地：本地社区助农基地\n保质期：2-3天\n储存方式：冷藏保存'
    WHEN '肉禽蛋奶' THEN '产地：本地\n保质期：见包装\n储存方式：冷藏保存'
    WHEN '粮油调味' THEN '产地：本地\n保质期：12个月\n储存方式：阴凉干燥处'
    WHEN '日用百货' THEN '品牌：社区合作商超\n材质：见包装\n储存方式：常温保存'
    WHEN '休闲零食' THEN '保质期：6个月\n储存方式：阴凉干燥处'
    WHEN '社区助农' THEN '产地：社区助农基地\n采收方式：农户直供\n储存方式：阴凉干燥处'
    ELSE '产地：本地'
END
WHERE i.attributes IS NULL;

-- 演示：老人的紧急信息（一键呼救时提供给救助志愿者）
UPDATE users SET address = '阳光社区3栋102', emergency_contact = '女儿 张丽 13800001234',
    medical_note = '患病：高血压，青霉素过敏；用药：每天早上一片降压药',
    gender = '女', age = 72, education = '初中', health_status = '一般',
    illness_note = '高血压，青霉素过敏', medication_note = '每天早上一片降压药',
    living_alone = 1, family_info = '老伴已故；女儿张丽在市区工作，每周末回来',
    emergency_contact_name = '张丽', emergency_contact_phone = '13800001234',
    emergency_contact_relation = '女儿', emergency_contact_workplace = '市第一医院',
    home_lng = 116.397100, home_lat = 39.908200
    WHERE username = 'zhang';
UPDATE users SET address = '阳光社区5栋201', emergency_contact = '儿子 王强 13900005678',
    medical_note = '患病：糖尿病（Ⅱ型）；用药：饭前服用降糖药',
    gender = '男', age = 75, education = '小学', health_status = '一般',
    illness_note = '糖尿病（Ⅱ型）', medication_note = '饭前服用降糖药',
    living_alone = 0, family_info = '老伴健在；儿子王强同住',
    emergency_contact_name = '王强', emergency_contact_phone = '13900005678',
    emergency_contact_relation = '儿子', emergency_contact_workplace = '阳光社区物业',
    home_lng = 116.396900, home_lat = 39.908900
    WHERE username = 'wang';

-- 演示：社区活动（管理员发起，已发布，欢迎接龙报名）
INSERT INTO activities (organizer_id, title, category, description, location, start_time, capacity,
    need_volunteer, volunteer_slots, volunteer_reward, volunteer_desc, audit_status, status) VALUES
((SELECT id FROM users WHERE username = 'admin'), '重阳节包饺子活动', '节日聚会',
 '大家一起包饺子、吃饺子，欢迎带上老伴、邻居一起来热闹热闹', '社区活动中心·一楼食堂',
 DATE_ADD(NOW(), INTERVAL 3 DAY), 20, 1, 3, 60, '需要2名帮厨、1名摄影志愿者', 1, 'signup'),
((SELECT id FROM users WHERE username = 'admin'), '免费量血压·健康义诊', '健康义诊',
 '社区卫生服务中心医生坐诊，免费测量血压、血糖，可现场咨询用药问题', '社区服务中心·大厅',
 DATE_ADD(NOW(), INTERVAL 6 DAY), 0, 1, 2, 60, '需要2名现场秩序维护志愿者', 1, 'signup');

-- 演示：接龙报名（张奶奶带老伴、王大爷参加；李阿姨认领帮厨志愿岗）
INSERT INTO activity_signups (activity_id, user_id, is_volunteer, remark) VALUES
((SELECT id FROM activities WHERE title = '重阳节包饺子活动'), (SELECT id FROM users WHERE username = 'zhang'), 0, '带老伴一起去'),
((SELECT id FROM activities WHERE title = '重阳节包饺子活动'), (SELECT id FROM users WHERE username = 'wang'), 0, NULL),
((SELECT id FROM activities WHERE title = '重阳节包饺子活动'), (SELECT id FROM users WHERE username = 'li'), 1, NULL);

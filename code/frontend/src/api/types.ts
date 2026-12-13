/**
 * 全局类型定义（与后端 Pydantic 模型一一对应）
 * 用 TS 类型约束订单状态流转：非法状态转换在编译期即被拦截
 */

/** 用户角色 */
export type Role = 'elder' | 'volunteer' | 'admin'

export interface User {
  id: number
  username: string
  real_name: string
  phone?: string | null
  avatar?: string | null
  role: Role
  status: number
  balance?: number | null
  credit_score?: number | null   // 信用分（0-5）
  review_count?: number | null   // 收到的评价数
  font_scale?: number | null     // 界面字体缩放百分比
  theme?: string | null          // 界面主题
  living_alone?: number | null   // 1=独居
  key_focus?: boolean | null     // 重点关注老人（独居 + 年龄≥60 + 非管理员）
  has_emergency_contact?: boolean | null   // 是否已设置紧急联系人（头像红点提醒）
}

/** 个人资料（头像侧边栏） */
export interface UserProfile extends User {
  gender?: string | null
  age?: number | null
  education?: string | null
  health_status?: string | null
  illness_note?: string | null
  medication_note?: string | null
  id_card?: string | null
  family_info?: string | null
  address?: string | null
  emergency_contact?: string | null
  emergency_contact_name?: string | null
  emergency_contact_phone?: string | null
  emergency_contact_relation?: string | null
  emergency_contact_workplace?: string | null
  medical_note?: string | null
}

/** 服务需求业务状态机 */
export type ServiceStatus =
  | 'pending'      // 待接单
  | 'in_progress'  // 进行中
  | 'confirming'   // 待确认（志愿者已标记完成）
  | 'completed'    // 已完成（已结算）
  | 'cancelled'    // 已取消

/** 服务需求审核状态 */
export type AuditStatus = 0 | 1 | 2 // 待审核 / 通过 / 驳回

export interface ServiceOrder {
  id: number
  volunteer_id: number
  volunteer_name: string
  status: 'applied' | 'accepted' | 'rejected' | 'cancelled'
  applied_at?: string
  // 与当前用户的好友状态：friend已好友 / requested对方已申请我 / sent我已申请对方 / none
  friend_status?: 'friend' | 'requested' | 'sent' | 'none'
  volunteer_credit?: number | null        // 志愿者信用分
  volunteer_review_count?: number | null  // 志愿者收到的评价数
  silver_level?: string | null            // 银龄志愿者等级（A/B/C）
  match_score?: number | null
  match_tags?: string[]
}

// ---------- 银龄志愿者资格 ----------
export interface SilverQualification {
  id: number
  user_id: number
  age_at_apply: number
  score: number
  level: 'A' | 'B' | 'C' | null
  status: 'pending' | 'approved' | 'rejected' | 'suspended' | 'expired'
  max_hours?: number | null
  allowed_categories: string[]
  valid_until?: string | null
  consent: boolean
  review_note?: string | null
  suspended_reason?: string | null
  applied_at?: string
  reviewed_at?: string | null
  answers: Record<string, number>
}

export interface SilverMine {
  role: Role
  age?: number | null
  has_emergency_contact: boolean
  can_apply: boolean
  apply_reason: string
  qualification: SilverQualification | null
  questions: { key: string; dimension: string; text: string }[]
  score_options: { value: number; label: string }[]
  exclusions: { key: string; label: string }[]
  level_rules: Record<string, { min_score: number; max_hours: number; categories: string[] }>
  age_rules: {
    min: number; low_max: number; mid_max: number
    service_start: number; service_end: number; valid_months: number
  }
}

export interface AdminSilverQualification extends SilverQualification {
  real_name?: string | null
  username?: string | null
  phone?: string | null
  age?: number | null
  gender?: string | null
  avatar?: string | null
  living_alone?: boolean
  emergency_contact_name?: string | null
  emergency_contact_phone?: string | null
  reviewer_name?: string | null
}

// ---------- 评价与信用分 ----------
export interface ReviewItem {
  id: number
  request_id: number
  reviewer_id: number
  reviewer_name?: string | null
  reviewed_id: number
  reviewed_name?: string | null
  score: number
  tags: string[]
  content?: string | null
  created_at?: string
}

export interface RequestReviewState {
  reviews: ReviewItem[]
  my_review: ReviewItem | null
  can_review: boolean
  reason?: string
  target_role: 'volunteer' | 'elder' | null
  tags: { volunteer: string[]; elder: string[] }
}

export interface ServiceRequest {
  id: number
  publisher_id: number
  publisher_name?: string
  title: string
  description?: string | null
  category: string
  service_time: string
  address: string
  estimated_hours: number
  audit_status: AuditStatus
  audit_remark?: string | null   // 审核意见（驳回原因，发布者可见）
  status: ServiceStatus
  acceptor_id?: number | null
  acceptor_name?: string | null
  accepted_at?: string | null
  completed_at?: string | null
  settled_amount?: number | null
  created_at?: string
  order_count?: number
  orders?: ServiceOrder[]
}

/** 资源预约时段状态 */
export type SlotStatus = 'free' | 'occupied' | 'past'

export interface Slot {
  start: string
  end: string
  status: SlotStatus
}

export interface Resource {
  id: number
  name: string
  category: string
  description?: string | null
  location?: string | null
  price_per_slot: number
  image?: string | null
  status: number
  publisher_id?: number | null
  is_favorite: boolean
}

export interface ResourceCategory {
  name: string
  emoji: string
  description: string
  count: number
}

export interface ResourceCategoryList {
  total: number
  categories: ResourceCategory[]
}

/** 管理端资源列表项 */
export interface AdminResource extends Resource {
  audit_status: number
  publisher_name?: string | null
  booking_count: number
  created_at?: string
}

export interface AdminResourcePayload {
  name: string
  category: string
  description?: string
  location?: string
  image?: string
  price_per_slot: number
  status: number
  audit_status: number
}

export interface AdminResourceList {
  total: number
  summary: { total: number; online: number; pending: number; offline: number }
  items: AdminResource[]
}

export interface ResourceBooking {
  id: number
  resource_id: number
  resource_name?: string
  resource_category?: string | null
  resource_image?: string | null
  resource_location?: string | null
  booking_date: string
  start_time: string
  end_time: string
  cost: number
  status: 'booked' | 'returned' | 'finished' | 'cancelled'
  returned_at?: string | null
  return_photo?: string | null
  return_note?: string | null
  return_condition?: 'good' | 'damaged' | null
  return_review_note?: string | null
  return_reviewed_at?: string | null
  overdue: boolean
  late_return: boolean
  created_at?: string
}

export interface AdminResourceBooking {
  id: number
  resource_id: number
  resource_name?: string | null
  resource_category?: string | null
  user_id: number
  user_name?: string | null
  username?: string | null
  booking_date: string
  start_time: string
  end_time: string
  cost: number
  status: string
  returned_at?: string | null
  return_photo?: string | null
  return_note?: string | null
  return_condition?: 'good' | 'damaged' | null
  return_review_note?: string | null
  return_reviewed_at?: string | null
  overdue: boolean
}

export interface ResourceWaitlistItem {
  id: number
  resource_id: number
  resource_name?: string | null
  resource_category?: string | null
  resource_image?: string | null
  booking_date: string
  start_time: string
  status: 'waiting' | 'notified' | 'converted' | 'cancelled' | 'expired'
  created_at?: string
  notified_at?: string | null
}

/** 时间分流水类型 */
export type TransactionType =
  | 'earn_service'    // 服务所得
  | 'spend_resource'  // 资源消耗
  | 'exchange'        // 兑换
  | 'refund'          // 退款
  | 'admin_adjust'    // 管理员调整

export interface TimeTransaction {
  id: number
  amount: number
  balance_after: number
  type: TransactionType
  remark?: string | null
  created_at?: string
}

// ---------- 时间分商城 ----------
export interface MallCategory {
  id: number
  name: string
  sort: number
  status: number
}

export interface MallItem {
  id: number
  name: string
  price: number
  stock: number
  description?: string | null
  attributes?: string | null   // 规格参数（每行：名称：值）
  image?: string | null
  status: number
  category_id?: number | null
  category_name?: string | null
  unit?: string | null
  emoji?: string | null
  sales: number
  sort: number
}

export interface PickupPoint {
  id: number
  name: string
  address: string
  lng?: number | null
  lat?: number | null
  open_hours?: string | null
  phone?: string | null
  status: number
  creator_id?: number | null   // 居民地图选点添加的创建人
}

export interface PickupPointData {
  items: PickupPoint[]
  home: { lng?: number | null; lat?: number | null; address?: string | null }
}

/** 天地图周边 POI（如“多多买菜”自提点） */
export interface MallPoi {
  name: string
  address: string
  lng: number
  lat: number
  distance: number
}

export interface CartLine {
  id: number
  item_id: number
  name: string
  price: number
  stock: number
  unit?: string | null
  emoji?: string | null
  category_name?: string | null
  quantity: number
  subtotal: number
  status: number
}

export interface CartData {
  items: CartLine[]
  goods_amount: number
  count: number
}

export interface MallOrderItem {
  id: number
  item_id: number
  item_name: string
  price: number
  quantity: number
  subtotal: number
}

export interface MallOrder {
  id: number
  order_no: string
  user_id: number
  user_name?: string | null
  user_phone?: string | null
  fulfillment: 'pickup' | 'delivery'
  pickup_point_id?: number | null
  pickup_point_name?: string | null
  pickup_point_address?: string | null
  pickup_code?: string | null
  pickup_date?: string | null
  delivery_address?: string | null
  goods_amount: number
  delivery_fee: number
  total_amount: number
  status: 'pending_pickup' | 'pending_delivery' | 'delivering' | 'completed' | 'cancelled'
  courier_id?: number | null
  courier_name?: string | null
  courier_fee: number
  remark?: string | null
  created_at?: string
  completed_at?: string | null
  cancelled_at?: string | null
  items: MallOrderItem[]
  item_count: number
}

export interface DeliveryTasks {
  pending: MallOrder[]
  mine: MallOrder[]
  delivery_fee: number
}

export interface MallStats {
  total_orders: number
  pending_pickup: number
  pending_delivery: number
  delivering: number
  completed: number
  cancelled: number
  today_orders: number
  gmv: number
  mall_balance: number
  item_count: number
  pickup_count: number
}

export interface PageResult<T> {
  total: number
  items: T[]
}

// ---------- 好友与消息 ----------
export interface FriendItem {
  id: number
  username: string
  real_name: string
  role: string
  avatar?: string | null
  unread: number
  last_message?: string | null
  last_time?: string | null
  became_friend_at?: string
}

export interface FriendSearchItem {
  id: number
  username: string
  real_name: string
  role: string
  avatar?: string | null
  relation: 'friend' | 'incoming' | 'outgoing' | 'none'
}

export interface FriendRequestItem {
  id: number
  message?: string | null
  created_at?: string
  from_id?: number
  from_username?: string
  from_name?: string
  from_role?: string
  from_avatar?: string | null
}

export interface ChatMessage {
  id: number
  from_id: number | null
  content: string
  is_system: number
  created_at?: string
}

// ---------- 亲情时间分月供 ----------
export interface FamilySupportItem {
  id: number
  payer_id: number
  payer_name?: string | null
  payer_avatar?: string | null
  receiver_id: number
  receiver_name?: string | null
  receiver_avatar?: string | null
  relation: string
  monthly_amount: number
  status: 'pending' | 'active' | 'paused' | 'closed'
  last_transfer_month?: string | null
  total_amount: number
  current_month_transferred: boolean
  created_at?: string
}

export interface FamilySupportOverview {
  as_receiver: FamilySupportItem[]
  as_payer: FamilySupportItem[]
  current_month: string
  low_threshold: number
}

// ---------- 个人互助年度报告 ----------
export interface YearlySummary {
  earned: number
  spent: number
  net: number
  balance: number
  volunteer_service_count: number
  volunteer_hours: number
  helped_people: number
  received_service_count: number
  received_help_people: number
  activity_count: number
  resource_booking_count: number
  mall_order_count: number
  donation_points: number
  donation_count: number
  new_friends: number
}

export interface MonthlyFlow {
  month: number
  earned: number
  spent: number
}

export interface CategoryStat {
  name: string
  count: number
  hours: number
}

export interface YearlyBadge {
  label: string
  description: string
}

export interface YearlyReport {
  year: number
  user_name: string
  role: string
  available_years: number[]
  generated_at: string
  summary: YearlySummary
  monthly_flow: MonthlyFlow[]
  service_categories: CategoryStat[]
  activity_categories: CategoryStat[]
  badges: YearlyBadge[]
  narrative: string
}

// ---------- 时间分借条 ----------
export interface LoanItem {
  id: number
  borrower_id: number
  borrower_name?: string | null
  lender_id: number
  lender_name?: string | null
  amount: number
  purpose?: string | null
  repay_date: string
  repay_method: 'coin' | 'other'
  repay_note?: string | null
  status: 'pending' | 'active' | 'repaid' | 'rejected'
  overdue: boolean
  role: 'borrower' | 'lender'
  created_at?: string
  repaid_at?: string | null
}

// ---------- 独居关怀打卡 ----------
export interface CareStatus {
  enabled: boolean
  warn_days: number
  checked_today: boolean
  checkin_streak: number
  total_checkins: number
  last_checkin_at?: string | null
  silent_days: number
  at_risk: boolean
}

export interface CareWarningItem {
  id: number
  user_id: number
  user_name?: string | null
  username?: string | null
  phone?: string | null
  silent_days: number
  warn_time?: string
  status: 'pending' | 'handled'
  handle_note?: string | null
  handler_name?: string | null
  handled_at?: string | null
  living_alone?: boolean
  key_focus?: boolean
}

export interface CareElderItem {
  user_id: number
  real_name?: string | null
  username?: string | null
  phone?: string | null
  last_checkin_at?: string | null
  silent_days: number
  warn_days: number
  checkin_streak: number
  total_checkins: number
  at_risk: boolean
  living_alone?: boolean
  key_focus?: boolean
}

// ---------- 社区公共互助蓄水池 ----------
export interface PoolOverview {
  balance: number          // 池子当前余额
  total_donated: number    // 累计捐赠
  total_granted: number    // 累计补助
  donor_count: number      // 捐赠人数
  aided_count: number      // 受助人数
  my_donated: number       // 我累计捐赠
}

export interface PoolRecord {
  id: number
  type: 'pool_donate' | 'pool_grant'
  type_text: string
  user_id: number
  user_name?: string | null
  amount: number
  remark?: string | null
  created_at?: string
}

// ---------- 智能匹配与接单邀请 ----------
export interface MatchItem {
  volunteer_id: number
  volunteer_name: string
  credit_score: number          // 信用分
  review_count: number          // 收到的评价数
  recent_done: number           // 近30天完成单数
  same_category: boolean        // 是否有同类服务评价
  praise_rate: number           // 好评率（0-1）
  score: number                 // 匹配分（0-100）
  tags: string[]                // 推荐理由标签
}

export interface InviteItem {
  id: number
  request_id: number
  volunteer_id: number
  source: 'manual' | 'auto'     // manual发布者邀请 / auto系统超时派单
  source_text: string
  match_score?: number | null
  reason?: string | null
  status: 'pending' | 'accepted' | 'ignored' | 'expired'
  created_at?: string
  handled_at?: string | null
  title?: string | null
  category?: string | null
  address?: string | null
  service_time?: string | null
  estimated_hours?: number | null
  publisher_name?: string | null
}

// ---------- 紧急呼救 ----------
export interface EmergencyInfo {
  real_name?: string
  phone?: string | null
  address?: string | null
  emergency_contact?: string | null
  medical_note?: string | null
}

export type EmergencyStatus = 'triggered' | 'responding' | 'handled' | 'cancelled'

export interface EmergencyCall {
  id: number
  elder_id: number
  elder_name?: string | null
  elder_phone?: string | null
  reason?: string | null
  address?: string | null
  emergency_contact?: string | null
  medical_note?: string | null
  status: EmergencyStatus
  responder_id?: number | null
  responder_name?: string | null
  responded_at?: string | null
  handler_name?: string | null
  handle_note?: string | null
  reward_amount?: number | null
  handled_at?: string | null
  created_at?: string
}

// ---------- 社区活动与接龙报名 ----------
export type ActivityStatus = 'signup' | 'ongoing' | 'finished' | 'cancelled'

export interface ActivitySignupItem {
  id: number
  seq?: number | null            // 接龙序号（1、2、3…）
  activity_id: number
  user_id: number
  user_name?: string | null
  username?: string | null
  is_volunteer: boolean          // 是否认领志愿岗位
  remark?: string | null         // 接龙备注（如：带老伴一起去）
  attended: boolean              // 是否到场（结束结算时确认）
  rewarded: boolean              // 志愿补助是否已发放
  created_at?: string
}

export interface ActivityPhotoItem {
  id: number
  path: string
  uploader_name?: string | null
  created_at?: string
}

// ---------- AI 智能助手 ----------
export interface AiConversation {
  id: number
  title: string
  created_at?: string
  updated_at?: string
}

export interface AiMessage {
  id: number
  role: 'user' | 'assistant'
  content: string
  created_at?: string
}

/** 管理端：AI 会话记录（含用户信息） */
export interface AdminAiConversation {
  id: number
  user_id: number
  username?: string | null
  real_name?: string | null
  role?: string | null
  avatar?: string | null
  title: string
  message_count: number
  created_at?: string
  updated_at?: string
}

export interface ActivityItem {
  id: number
  organizer_id: number
  organizer_name?: string | null
  title: string
  category: string
  description?: string | null
  location: string
  start_time: string
  capacity: number               // 人数上限（0=不限）
  signup_count: number
  volunteer_count: number
  need_volunteer: boolean
  allow_elder_volunteer: boolean   // 允许银龄志愿者参与（低风险活动）
  volunteer_slots: number
  volunteer_reward: number       // 每位志愿者补助（时间分，蓄水池发放）
  volunteer_desc?: string | null
  audit_status: 0 | 1 | 2
  audit_remark?: string | null
  status: ActivityStatus
  settled_at?: string | null
  created_at?: string
  is_organizer: boolean
  my_signup?: ActivitySignupItem | null
  signups?: ActivitySignupItem[]
  photos?: ActivityPhotoItem[]
}

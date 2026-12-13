/**
 * 业务 API 定义（按模块分组，与后端路由一一对应）
 */
import http from './index'
import type {
  ActivityItem, AdminAiConversation, AdminResource, AdminResourceBooking,
  AdminResourceList, AdminResourcePayload,
  AdminSilverQualification, AiConversation, AiMessage,
  CartData, CareElderItem, CareStatus, CareWarningItem,
  ChatMessage, DeliveryTasks, EmergencyCall, EmergencyInfo, FamilySupportItem,
  FamilySupportOverview, FriendItem, FriendRequestItem, FriendSearchItem,
  InviteItem, LoanItem, MallCategory, MallItem, MallOrder, MallPoi, MallStats, MatchItem,
  PageResult, PickupPoint, PickupPointData, PoolOverview, PoolRecord,
  RequestReviewState, Resource, ResourceBooking, ResourceCategoryList, ResourceWaitlistItem,
  ReviewItem, ServiceRequest, SilverMine, SilverQualification, Slot, TimeTransaction,
  User, UserProfile, YearlyReport,
} from './types'

// ---------- 认证与用户 ----------
export const authApi = {
  login: (data: { username: string; password: string }) =>
    http.post<unknown, { access_token: string; user: User }>('/auth/login', data),
  register: (data: { username: string; password: string; real_name: string; phone?: string; role: string }) =>
    http.post<unknown, User>('/auth/register', data),
  me: () => http.get<unknown, User>('/users/me'),
}

// ---------- 银龄志愿者资格 ----------
export const volunteerApi = {
  mine: () => http.get<unknown, SilverMine>('/volunteer-qualification/mine'),
  apply: (data: { answers: Record<string, number>; exclusions: string[]; consent: boolean }) =>
    http.post<unknown, { message: string; qualification: SilverQualification }>(
      '/volunteer-qualification/apply', data),
}

// ---------- 个人资料 / 头像 / 显示偏好 ----------
export const userApi = {
  profile: () => http.get<unknown, UserProfile>('/users/me/profile'),
  updateProfile: (data: {
    phone?: string; gender?: string; age?: number | null; education?: string;
    health_status?: string; illness_note?: string; medication_note?: string;
    living_alone: boolean; id_card?: string; family_info?: string; address?: string;
    emergency_contact_name: string; emergency_contact_phone: string;
    emergency_contact_relation?: string; emergency_contact_workplace?: string
  }) => http.put<unknown, { message: string; profile: UserProfile }>('/users/me/profile', data),
  savePreferences: (data: { font_scale: number; theme: string }) =>
    http.put<unknown, { font_scale: number; theme: string }>('/users/me/preferences', data),
  uploadAvatar: (fd: FormData) => http.post<unknown, { avatar: string }>('/users/me/avatar', fd),
  deleteAvatar: () => http.delete<unknown, { avatar: null }>('/users/me/avatar'),
}

// ---------- 服务互助 ----------
export const serviceApi = {
  list: (params?: { status?: string; category?: string; keyword?: string }) =>
    http.get<unknown, ServiceRequest[]>('/services', { params }),
  mine: () => http.get<unknown, ServiceRequest[]>('/services/mine'),
  applied: () => http.get<unknown, ServiceRequest[]>('/services/applied'),
  detail: (id: number) => http.get<unknown, ServiceRequest>(`/services/${id}`),
  create: (data: {
    title: string; description?: string; category: string;
    service_time: string; address: string; estimated_hours: number
  }) => http.post<unknown, ServiceRequest>('/services', data),
  apply: (id: number) => http.post<unknown, ServiceRequest>(`/services/${id}/apply`),
  accept: (id: number, volunteer_id: number) =>
    http.post<unknown, ServiceRequest>(`/services/${id}/accept`, { volunteer_id }),
  complete: (id: number) => http.post<unknown, ServiceRequest>(`/services/${id}/complete`),
  confirm: (id: number) => http.post<unknown, ServiceRequest>(`/services/${id}/confirm`),
  cancel: (id: number) => http.post<unknown, ServiceRequest>(`/services/${id}/cancel`),
  // 智能匹配：发布者侧推荐 Top5 + 手动邀请
  recommend: (id: number) =>
    http.get<unknown, { items: MatchItem[]; applied_count: number; total_volunteers: number; message?: string }>(
      `/services/${id}/recommend`),
  invite: (id: number, volunteer_id: number) =>
    http.post<unknown, { invite_id: number; message: string }>(`/services/${id}/invite`, { volunteer_id }),
  // 接单邀请（志愿者视角）
  myInvites: () => http.get<unknown, InviteItem[]>('/services/invites/mine'),
  acceptInvite: (inviteId: number) =>
    http.post<unknown, { message: string }>(`/services/invites/${inviteId}/accept`),
  ignoreInvite: (inviteId: number) =>
    http.post<unknown, { status: string }>(`/services/invites/${inviteId}/ignore`),
}

// ---------- 时间银行 ----------
export const accountApi = {
  info: () => http.get<unknown, { user_id: number; balance: number; version: number }>('/account'),
  transactions: (params?: { type?: string; page?: number; size?: number }) =>
    http.get<unknown, PageResult<TimeTransaction>>('/transactions', { params }),
  stats: () => http.get<unknown, { type: string; count: number; amount: number }[]>('/transactions/stats'),
}

// ---------- 个人互助年度报告 ----------
export const reportApi = {
  yearly: (year?: number) =>
    http.get<unknown, YearlyReport>('/reports/yearly', { params: { year } }),
}

// ---------- 亲情时间分月供 ----------
export const familyApi = {
  mine: () => http.get<unknown, FamilySupportOverview>('/family-support/mine'),
  create: (data: { receiver_id: number; relation: string; monthly_amount: number }) =>
    http.post<unknown, FamilySupportItem>('/family-support', data),
  respond: (id: number, accept: boolean) =>
    http.post<unknown, FamilySupportItem>(`/family-support/${id}/respond`, { accept }),
  update: (id: number, data: { monthly_amount?: number; relation?: string; status?: string }) =>
    http.put<unknown, FamilySupportItem>(`/family-support/${id}`, data),
  transfer: (id: number) =>
    http.post<unknown, FamilySupportItem>(`/family-support/${id}/transfer`),
}

// ---------- 资源预约 ----------
export const resourceApi = {
  list: (params?: { category?: string; keyword?: string }) =>
    http.get<unknown, Resource[]>('/resources', { params }),
  categories: () => http.get<unknown, ResourceCategoryList>('/resources/categories'),
  detail: (id: number) => http.get<unknown, Resource>(`/resources/${id}`),
  share: (data: {
    name: string; category: string; description?: string; location?: string;
    image?: string; price_per_slot: number
  }) => http.post<unknown, Resource>('/resources', data),
  slots: (id: number, date: string) =>
    http.get<unknown, { date: string; price_per_slot: number; slots: Slot[] }>(
      `/resources/${id}/slots`, { params: { date } }),
  book: (id: number, data: { date: string; start_time: string }) =>
    http.post<unknown, ResourceBooking>(`/resources/${id}/book`, data),
  myBookings: () => http.get<unknown, ResourceBooking[]>('/bookings/mine'),
  cancelBooking: (id: number) => http.post<unknown, ResourceBooking>(`/bookings/${id}/cancel`),
  returnBooking: (id: number, data: FormData) =>
    http.post<unknown, ResourceBooking>(`/bookings/${id}/return`, data),
  addFavorite: (id: number) => http.post(`/resources/${id}/favorite`),
  removeFavorite: (id: number) => http.delete(`/resources/${id}/favorite`),
  joinWaitlist: (id: number, data: { date: string; start_time: string }) =>
    http.post<unknown, { id: number; status: string; message: string }>(`/resources/${id}/waitlist`, data),
  myWaitlist: () => http.get<unknown, ResourceWaitlistItem[]>('/bookings/waitlist/mine'),
  cancelWaitlist: (id: number) => http.delete(`/bookings/waitlist/${id}`),
}

// ---------- 时间分商城 ----------
export const mallApi = {
  categories: () => http.get<unknown, MallCategory[]>('/mall/categories'),
  items: (params?: { category_id?: number; keyword?: string }) =>
    http.get<unknown, MallItem[]>('/mall/items', { params }),
  item: (id: number) => http.get<unknown, MallItem>(`/mall/items/${id}`),
  pickupPoints: () => http.get<unknown, PickupPointData>('/mall/pickup-points'),
  createPickupPoint: (data: {
    name: string; address: string; lng: number; lat: number;
    open_hours?: string; phone?: string; status?: number
  }) => http.post<unknown, PickupPoint>('/mall/pickup-points', { ...data, status: 1 }),
  geocode: (address: string) =>
    http.get<unknown, { lng: number | null; lat: number | null }>('/mall/geocode', { params: { address } }),
  poi: (lng: number, lat: number, keyword = '多多买菜', radius_km = 8) =>
    http.get<unknown, { items: MallPoi[]; message: string }>('/mall/poi', {
      params: { lng, lat, keyword, radius_km },
    }),
  cart: () => http.get<unknown, CartData>('/mall/cart'),
  addCart: (item_id: number, quantity = 1) =>
    http.post<unknown, CartData>('/mall/cart', { item_id, quantity }),
  updateCart: (itemId: number, quantity: number) =>
    http.put<unknown, CartData>(`/mall/cart/${itemId}`, { quantity }),
  removeCart: (itemId: number) => http.delete<unknown, CartData>(`/mall/cart/${itemId}`),
  clearCart: () => http.delete<unknown, CartData>('/mall/cart'),
  createOrder: (data: { fulfillment: 'pickup' | 'delivery'; pickup_point_id?: number; remark?: string }) =>
    http.post<unknown, MallOrder>('/mall/orders', data),
  myOrders: (params?: { status?: string }) =>
    http.get<unknown, MallOrder[]>('/mall/orders/mine', { params }),
  cancelOrder: (id: number) => http.post<unknown, MallOrder>(`/mall/orders/${id}/cancel`),
  deliveryTasks: () => http.get<unknown, DeliveryTasks>('/mall/delivery-tasks'),
  claimDelivery: (id: number) =>
    http.post<unknown, { message: string; order: MallOrder }>(`/mall/delivery-tasks/${id}/claim`),
  completeDelivery: (id: number) =>
    http.post<unknown, { message: string; order: MallOrder }>(`/mall/delivery-tasks/${id}/complete`),
}

// ---------- 好友与消息 ----------
export const friendApi = {
  search: (keyword: string) =>
    http.get<unknown, FriendSearchItem[]>('/friends/search', { params: { keyword } }),
  sendRequest: (to_user_id: number, message?: string) =>
    http.post<unknown, { id: number }>('/friends/requests', { to_user_id, message }),
  requests: () => http.get<unknown, FriendRequestItem[]>('/friends/requests'),
  requestsCount: () => http.get<unknown, { requests: number; messages: number; loans: number; invites: number }>('/friends/requests/count'),
  accept: (id: number, context?: string) =>
    http.post<unknown, { friend_id: number }>(`/friends/requests/${id}/accept`, { context }),
  reject: (id: number) => http.post(`/friends/requests/${id}/reject`),
  friends: () => http.get<unknown, FriendItem[]>('/friends'),
  send: (to_user_id: number, content: string) =>
    http.post<unknown, ChatMessage>('/messages', { to_user_id, content }),
  conversation: (friendId: number) => http.get<unknown, ChatMessage[]>(`/messages/${friendId}`),
  unreadCount: () => http.get<unknown, { count: number }>('/messages/unread-count'),
}

// ---------- 社区公共互助蓄水池 ----------
export const poolApi = {
  overview: () => http.get<unknown, PoolOverview>('/pool/overview'),
  records: (params?: { page?: number; size?: number }) =>
    http.get<unknown, PageResult<PoolRecord>>('/pool/records', { params }),
  donate: (amount: number, remark?: string) => http.post('/pool/donate', { amount, remark }),
}

// ---------- 独居关怀打卡 ----------
export const careApi = {
  status: () => http.get<unknown, CareStatus>('/care/status'),
  checkin: () => http.post<unknown, CareStatus & { ok: boolean; message: string }>('/care/checkin'),
  settings: (data: { enabled: boolean; warn_days: number }) =>
    http.post<unknown, CareStatus>('/care/settings', data),
}

// ---------- 紧急呼救 ----------
export const emergencyApi = {
  info: () => http.get<unknown, EmergencyInfo>('/emergency/info'),
  saveInfo: (data: { address?: string; emergency_contact?: string; medical_note?: string }) =>
    http.post<unknown, { message: string }>('/emergency/info', data),
  call: (reason?: string) =>
    http.post<unknown, { call: EmergencyCall; is_active: boolean; message: string }>('/emergency/call', { reason }),
  detail: (id: number) => http.get<unknown, EmergencyCall>(`/emergency/${id}`),
  mine: () => http.get<unknown, EmergencyCall[]>('/emergency/mine'),
  respond: (id: number) =>
    http.post<unknown, { call: EmergencyCall; message: string }>(`/emergency/${id}/respond`),
  cancel: (id: number) =>
    http.post<unknown, { call: EmergencyCall; message: string }>(`/emergency/${id}/cancel`),
}

// ---------- AI 智能助手 ----------
export const aiApi = {
  conversations: () => http.get<unknown, AiConversation[]>('/ai/conversations'),
  create: () => http.post<unknown, AiConversation>('/ai/conversations'),
  messages: (id: number) => http.get<unknown, AiMessage[]>(`/ai/conversations/${id}/messages`),
  rename: (id: number, title: string) =>
    http.patch<unknown, AiConversation>(`/ai/conversations/${id}`, { title }),
  remove: (id: number) => http.delete<unknown, { message: string }>(`/ai/conversations/${id}`),
}

// ---------- 社区活动与接龙报名 ----------
export const activityApi = {
  list: (params?: { category?: string; status?: string; keyword?: string }) =>
    http.get<unknown, ActivityItem[]>('/activities', { params }),
  mine: () => http.get<unknown, { organized: ActivityItem[]; joined: ActivityItem[] }>('/activities/mine'),
  categories: () => http.get<unknown, string[]>('/activities/categories'),
  detail: (id: number) => http.get<unknown, ActivityItem>(`/activities/${id}`),
  create: (data: {
    title: string; category: string; description?: string; location: string; start_time: string;
    capacity: number; need_volunteer: boolean; allow_elder_volunteer: boolean;
    volunteer_slots: number; volunteer_reward: number; volunteer_desc?: string
  }) => http.post<unknown, { id: number; audit_status: number; message: string }>('/activities', data),
  signup: (id: number, data: { is_volunteer: boolean; remark?: string }) =>
    http.post<unknown, { message: string }>(`/activities/${id}/signup`, data),
  leave: (id: number) => http.post<unknown, { message: string }>(`/activities/${id}/leave`),
  finish: (id: number, volunteer_ids: number[]) =>
    http.post<unknown, { message: string; rewarded_count: number; total_reward: number }>(
      `/activities/${id}/finish`, { volunteer_ids }),
  cancel: (id: number) => http.post<unknown, { message: string }>(`/activities/${id}/cancel`),
  uploadPhotos: (id: number, data: FormData) =>
    http.post<unknown, { message: string }>(`/activities/${id}/photos`, data),
}

// ---------- 评价与信用分 ----------
export const reviewApi = {
  submit: (data: { request_id: number; score: number; tags?: string[]; content?: string }) =>
    http.post<unknown, ReviewItem>('/reviews', data),
  forRequest: (requestId: number) =>
    http.get<unknown, RequestReviewState>(`/reviews/request/${requestId}`),
  forUser: (userId: number, params?: { page?: number; size?: number }) =>
    http.get<unknown, {
      user_id: number; real_name: string; role: string;
      credit_score: number; review_count: number;
      distribution: Record<string, number>; total: number; items: ReviewItem[]
    }>(`/reviews/user/${userId}`, { params }),
}

// ---------- 时间分借条 ----------
export const loanApi = {
  create: (data: {
    lender_id: number; amount: number; purpose?: string;
    repay_date: string; repay_method: string; repay_note?: string
  }) => http.post<unknown, LoanItem>('/loans', data),
  mine: () => http.get<unknown, { borrowed: LoanItem[]; lent: LoanItem[] }>('/loans/mine'),
  accept: (id: number) => http.post<unknown, LoanItem>(`/loans/${id}/accept`),
  reject: (id: number) => http.post<unknown, LoanItem>(`/loans/${id}/reject`),
  repay: (id: number) => http.post<unknown, LoanItem>(`/loans/${id}/repay`),
}

// ---------- 管理后台 ----------
export const adminApi = {
  pendingServices: () => http.get<unknown, any[]>('/admin/services/pending'),
  auditService: (id: number, approve: boolean, remark?: string) =>
    http.post(`/admin/services/${id}/audit`, { approve, remark }),
  pendingResources: () => http.get<unknown, any[]>('/admin/resources/pending'),
  auditResource: (id: number, approve: boolean, remark?: string) =>
    http.post(`/admin/resources/${id}/audit`, { approve, remark }),
  resources: (params?: { keyword?: string; category?: string; status?: number; audit_status?: number }) =>
    http.get<unknown, AdminResourceList>('/admin/resources', { params }),
  createResource: (data: AdminResourcePayload) =>
    http.post<unknown, AdminResource>('/admin/resources', data),
  updateResource: (id: number, data: AdminResourcePayload) =>
    http.put<unknown, AdminResource>(`/admin/resources/${id}`, data),
  deleteResource: (id: number) =>
    http.delete<unknown, { message: string }>(`/admin/resources/${id}`),
  resourceBookings: (params?: { keyword?: string; status?: string; review?: string }) =>
    http.get<unknown, AdminResourceBooking[]>('/admin/resource-bookings', { params }),
  reviewResourceBooking: (id: number, condition: 'good' | 'damaged', note?: string) =>
    http.post<unknown, AdminResourceBooking>(`/admin/resource-bookings/${id}/review`, { condition, note }),
  checkOverdueBookings: () =>
    http.post<unknown, { reminded: number }>('/admin/resource-bookings/check-overdue'),
  users: (params?: { keyword?: string; key_focus?: boolean; page?: number; size?: number }) =>
    http.get<unknown, { total: number; key_focus_total: number; items: User[] }>('/admin/users', { params }),
  setUserStatus: (id: number, status: number) =>
    http.put(`/admin/users/${id}/status`, { status }),
  adjust: (id: number, amount: number, remark: string) =>
    http.post(`/admin/users/${id}/adjust`, { amount, remark }),
  // 蓄水池补助
  poolGrant: (data: { user_id: number; amount: number; reason: string }) =>
    http.post<unknown, { message: string; pool_balance: number }>('/admin/pool/grant', data),
  // 智能派单（演示：指定需求立即派单）
  dispatch: (requestId?: number, hours?: number) =>
    http.post<unknown, { created: number; invites: { volunteer_name: string; score: number; reason: string }[] }>(
      '/admin/services/dispatch', null, { params: { request_id: requestId, hours } }),
  // 紧急呼救管理
  emergencyCalls: (params?: { status?: string }) =>
    http.get<unknown, EmergencyCall[]>('/admin/emergency/calls', { params }),
  handleEmergency: (id: number, note: string, reward_amount = 0) =>
    http.post<unknown, { call: EmergencyCall; message: string }>(`/admin/emergency/${id}/handle`, { note, reward_amount }),
  // 活动管理
  pendingActivities: () => http.get<unknown, ActivityItem[]>('/admin/activities/pending'),
  auditActivity: (id: number, approve: boolean, remark?: string) =>
    http.post(`/admin/activities/${id}/audit`, { approve, remark }),
  advanceActivities: () => http.post<unknown, { advanced: number; message: string }>('/admin/activities/advance'),
  // 【演示用】立即开始某场活动
  startActivity: (id: number) =>
    http.post<unknown, { message: string }>(`/admin/activities/${id}/start`),
  // 商城管理
  mallStats: () => http.get<unknown, MallStats>('/admin/mall/stats'),
  mallCategories: () => http.get<unknown, MallCategory[]>('/admin/mall/categories'),
  createMallCategory: (data: { name: string; sort: number; status: number }) =>
    http.post<unknown, MallCategory>('/admin/mall/categories', data),
  updateMallCategory: (id: number, data: { name: string; sort: number; status: number }) =>
    http.put<unknown, MallCategory>(`/admin/mall/categories/${id}`, data),
  mallItems: (params?: { keyword?: string; category_id?: number; status?: number }) =>
    http.get<unknown, MallItem[]>('/admin/mall/items', { params }),
  createMallItem: (data: {
    name: string; price: number; stock: number; category_id?: number | null;
    unit?: string; emoji?: string; image?: string; attributes?: string;
    description?: string; status: number; sort: number
  }) => http.post<unknown, MallItem>('/admin/mall/items', data),
  updateMallItem: (id: number, data: {
    name: string; price: number; stock: number; category_id?: number | null;
    unit?: string; emoji?: string; image?: string; attributes?: string;
    description?: string; status: number; sort: number
  }) => http.put<unknown, MallItem>(`/admin/mall/items/${id}`, data),
  mallPickupPoints: () => http.get<unknown, PickupPoint[]>('/admin/mall/pickup-points'),
  createMallPickupPoint: (data: {
    name: string; address: string; lng?: number | null; lat?: number | null;
    open_hours?: string; phone?: string; status: number
  }) => http.post<unknown, PickupPoint>('/admin/mall/pickup-points', data),
  updateMallPickupPoint: (id: number, data: {
    name: string; address: string; lng?: number | null; lat?: number | null;
    open_hours?: string; phone?: string; status: number
  }) => http.put<unknown, PickupPoint>(`/admin/mall/pickup-points/${id}`, data),
  mallOrders: (params?: { status?: string; keyword?: string; page?: number; size?: number }) =>
    http.get<unknown, { total: number; items: MallOrder[] }>('/admin/mall/orders', { params }),
  mallVerify: (code: string) =>
    http.post<unknown, { message: string; order: MallOrder }>('/admin/mall/verify', { code }),
  // 银龄志愿者资格
  volunteerQualifications: (params?: { status?: string; keyword?: string }) =>
    http.get<unknown, AdminSilverQualification[]>('/admin/volunteer-qualifications', { params }),
  reviewQualification: (id: number, data: {
    approve: boolean; level?: string; valid_months?: number; note?: string
  }) => http.post<unknown, { message: string; qualification: AdminSilverQualification }>(
    `/admin/volunteer-qualifications/${id}/review`, data),
  suspendQualification: (id: number, reason: string) =>
    http.post<unknown, { message: string }>(`/admin/volunteer-qualifications/${id}/suspend`, { reason }),
  resumeQualification: (id: number) =>
    http.post<unknown, { message: string }>(`/admin/volunteer-qualifications/${id}/resume`),
  // AI 使用记录
  aiStats: () => http.get<unknown, {
    user_count: number; conversation_count: number; message_count: number
    today_user_count: number; today_message_count: number
  }>('/admin/ai/stats'),
  aiConversations: (params?: { keyword?: string; role?: string; page?: number; size?: number }) =>
    http.get<unknown, { total: number; items: AdminAiConversation[] }>('/admin/ai/conversations', { params }),
  aiConversationMessages: (id: number) =>
    http.get<unknown, { conversation: AdminAiConversation; messages: AiMessage[] }>(
      `/admin/ai/conversations/${id}/messages`),
  // 独居关怀预警
  careWarnings: (params?: { status?: string }) =>
    http.get<unknown, CareWarningItem[]>('/admin/care/warnings', { params }),
  handleCareWarning: (id: number, note: string) =>
    http.post(`/admin/care/warnings/${id}/handle`, { note }),
  scanCare: () => http.post<unknown, { created: number; users: { user_id: number; silent_days: number }[] }>(
    '/admin/care/check'),
  careElders: () => http.get<unknown, CareElderItem[]>('/admin/care/elders'),
  simulateSilence: (userId: number, days = 3) =>
    http.post(`/admin/care/simulate/${userId}`, null, { params: { days } }),
  overview: () => http.get<unknown, any>('/admin/stats/overview'),
  credit: () => http.get<unknown, {
    distribution: { range: string; count: number }[]
    low_credit_users: { id: number; username: string; real_name: string; role: string; credit_score: number; review_count: number }[]
  }>('/admin/stats/credit'),
  coinFlow: () => http.get<unknown, { date: string; inflow: number; outflow: number }[]>('/admin/stats/time-coin-flow'),
}

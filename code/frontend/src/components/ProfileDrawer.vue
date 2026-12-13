<template>
  <el-drawer v-model="visible" direction="rtl" :size="drawerSize" :with-header="false"
    class="profile-drawer" :close-on-click-modal="true">
    <div class="pd-body">
      <!-- 头部：头像 + 姓名 -->
      <div class="pd-head">
        <div class="avatar-wrap" title="点击上传头像" @click="pickAvatar">
          <UserAvatar :user="avatarUser" :size="64" />
          <div class="avatar-mask">📷</div>
        </div>
        <div class="pd-name">
          <div class="nm">
            {{ profile?.real_name || userStore.user?.real_name }}
            <el-tag v-if="profile?.key_focus" type="danger" effect="dark" size="small" class="focus-tag">重点关注</el-tag>
          </div>
          <div class="un">@{{ profile?.username || userStore.user?.username }} · {{ roleText }}</div>
          <el-button v-if="profile?.avatar" text size="small" @click="removeAvatar">恢复默认头像</el-button>
        </div>
        <el-button class="close-btn" text @click="visible = false">✕</el-button>
        <input ref="fileInput" type="file" accept="image/jpeg,image/png,image/webp"
          class="hidden-file" @change="onAvatarFile" />
      </div>

      <el-scrollbar class="pd-scroll">
        <el-alert v-if="profile && (!profile.emergency_contact_name || !profile.emergency_contact_phone)"
          type="warning" :closable="false" show-icon class="tip"
          title="请先设置紧急联系人" description="一键呼救时，社区需要联系您的家人或紧急联系人。" />

        <!-- 个人资料 -->
        <div class="section">
          <div class="section-title">个人资料</div>
          <el-form label-position="top" class="pd-form">
            <div class="grid2">
              <el-form-item label="手机号">
                <el-input v-model="form.phone" maxlength="20" placeholder="请输入手机号" />
              </el-form-item>
              <el-form-item label="性别">
                <el-select v-model="form.gender" placeholder="请选择" clearable style="width: 100%">
                  <el-option v-for="g in ['男', '女', '其他']" :key="g" :label="g" :value="g" />
                </el-select>
              </el-form-item>
              <el-form-item label="年龄">
                <el-input-number v-model="form.age" :min="1" :max="120" :precision="0"
                  style="width: 100%" />
              </el-form-item>
              <el-form-item label="文化程度">
                <el-select v-model="form.education" placeholder="请选择" clearable style="width: 100%">
                  <el-option v-for="e in educationOptions" :key="e" :label="e" :value="e" />
                </el-select>
              </el-form-item>
              <el-form-item label="身体状况">
                <el-select v-model="form.health_status" placeholder="请选择" clearable filterable
                  allow-create default-first-option style="width: 100%">
                  <el-option v-for="h in healthOptions" :key="h" :label="h" :value="h" />
                </el-select>
              </el-form-item>
              <el-form-item label="是否独居">
                <el-switch v-model="form.living_alone" active-text="独居" inactive-text="与家人同住" />
                <div class="switch-hint">独居且年龄满 60 岁，将列入社区重点关注老人</div>
              </el-form-item>
            </div>
            <el-alert v-if="form.living_alone" :type="isKeyFocusPreview ? 'warning' : 'info'"
              :closable="false" show-icon class="inline-tip"
              :title="isKeyFocusPreview ? '已登记为独居老人，将列入社区重点关注对象' : livingAloneTitle"
              :description="isKeyFocusPreview ? '' : livingAloneDesc" />
            <el-form-item label="身份证号">
              <el-input v-model="form.id_card" maxlength="18" placeholder="请输入身份证号（选填）" />
            </el-form-item>
            <el-form-item label="家庭住址">
              <el-input v-model="form.address" maxlength="255" placeholder="如：阳光社区3栋102" />
            </el-form-item>
            <el-form-item label="患病状况">
              <el-input v-model="form.illness_note" type="textarea" :rows="2" maxlength="500"
                show-word-limit placeholder="如：高血压、糖尿病（选填）" />
            </el-form-item>
            <el-form-item label="用药状况">
              <el-input v-model="form.medication_note" type="textarea" :rows="2" maxlength="500"
                show-word-limit placeholder="如：每天早上一片降压药（选填）" />
            </el-form-item>
            <el-form-item label="家庭成员信息">
              <el-input v-model="form.family_info" type="textarea" :rows="2" maxlength="500"
                show-word-limit placeholder="如：老伴 王秀英（65岁）；儿子 张伟（38岁，在外地工作）" />
            </el-form-item>
          </el-form>
        </div>

        <!-- 紧急联系人 -->
        <div class="section">
          <div class="section-title">紧急联系人 <span class="required">必填</span></div>
          <div class="section-desc">一键呼救时，您的住址、患病/用药情况与联系人信息会自动发送给赶来救助的志愿者。</div>
          <el-form label-position="top" class="pd-form">
            <div class="grid2">
              <el-form-item label="姓名" required>
                <el-input v-model="form.emergency_contact_name" maxlength="50" placeholder="联系人姓名" />
              </el-form-item>
              <el-form-item label="电话" required>
                <el-input v-model="form.emergency_contact_phone" maxlength="20" placeholder="联系人电话" />
              </el-form-item>
              <el-form-item label="与本人关系">
                <el-select v-model="form.emergency_contact_relation" placeholder="请选择" clearable
                  filterable allow-create style="width: 100%">
                  <el-option v-for="r in relationOptions" :key="r" :label="r" :value="r" />
                </el-select>
              </el-form-item>
              <el-form-item label="工作地点">
                <el-input v-model="form.emergency_contact_workplace" maxlength="100" placeholder="选填" />
              </el-form-item>
            </div>
          </el-form>
          <el-button type="primary" :loading="saving" class="save-btn" @click="saveProfile">
            保存个人资料
          </el-button>
        </div>

        <!-- 银龄志愿者资格（老人接单准入） -->
        <div v-if="silver && silver.role === 'elder'" class="section">
          <div class="section-title">银龄志愿者资格</div>
          <div class="section-desc">
            符合年龄与能力标准的老人可获得接单资格；未获得资格时仍可发布需求、参加社区活动。
          </div>
          <div class="silver-row">
            <el-tag v-if="silverQual" :type="silverTagType(silverQual.status)">
              {{ silverStatusText(silverQual.status) }}
            </el-tag>
            <span v-if="silverQual && silverQual.status === 'approved'" class="silver-info">
              {{ silverQual.level }} 级 · 有效期至 {{ silverQual.valid_until }}
            </span>
            <span v-else-if="silver.apply_reason" class="silver-info">{{ silver.apply_reason }}</span>
            <el-button type="primary" plain size="small" class="silver-btn" @click="openSilver">
              {{ silverQual ? '查看资格详情' : '申请银龄志愿者资格' }}
            </el-button>
          </div>
          <div v-if="silverQual && silverQual.status === 'approved'" class="silver-allowed">
            可接服务：{{ silverQual.allowed_categories.join('、') }}
          </div>
        </div>

        <!-- 字体大小 -->
        <div class="section">
          <div class="section-title">字体大小</div>
          <div class="section-desc">调整后请点击「应用字体大小」，整个系统的文字都会变大或变小。</div>
          <div class="font-row">
            <span class="font-a small">A</span>
            <el-slider v-model="fontScale" :min="80" :max="130" :step="5" class="font-slider" />
            <span class="font-a big">A</span>
            <span class="pct">{{ fontScale }}%</span>
          </div>
          <div class="preview" :style="{ fontSize: Math.round(15 * fontScale / 100) + 'px' }">
            字体大小预览：阳光社区今天的活动很热闹，欢迎大家来参加。
          </div>
          <el-button type="primary" plain class="apply-btn" @click="applyFont">应用字体大小</el-button>
        </div>

        <!-- 主题 -->
        <div class="section">
          <div class="section-title">系统主题</div>
          <div class="section-desc">选择喜欢的颜色，点击「应用主题」后按钮、标签和页面底色全站生效。</div>
          <div class="theme-grid">
            <div v-for="t in THEMES" :key="t.key" class="theme-card"
              :class="{ active: themeKey === t.key }" @click="themeKey = t.key">
              <div class="theme-swatch" :style="{ background: t.primary }">
                <span class="theme-bg" :style="{ background: t.bg }"></span>
              </div>
              <div class="theme-name">{{ t.name }}</div>
              <div v-if="themeKey === t.key" class="theme-check">✓</div>
            </div>
          </div>
          <el-button type="primary" plain class="apply-btn" @click="applyThemeSel">应用主题</el-button>
        </div>
      </el-scrollbar>
    </div>
  </el-drawer>
</template>

<script setup lang="ts">
/**
 * 个人资料侧边栏（点击右上角头像打开）
 * - 个人档案与紧急联系人（必填）；保存后自动同步到一键呼救信息
 * - 头像上传（默认头像 = 圆底纯色 + 姓名首字）
 * - 字体大小调节（实时预览 + 应用整站生效）
 * - 系统主题（主色 + 页面底色，5 套，应用后整站生效）
 */
import { computed, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { userApi, volunteerApi } from '@/api/modules'
import type { SilverMine, User, UserProfile } from '@/api/types'
import UserAvatar from '@/components/UserAvatar.vue'
import { useIsMobile } from '@/composables/useIsMobile'
import { useUserStore } from '@/stores/user'
import { THEMES, applyFontScale, applyTheme } from '@/utils/preferences'

const props = defineProps<{ modelValue: boolean }>()
const emit = defineEmits<{ (e: 'update:modelValue', v: boolean): void }>()
const visible = computed({
  get: () => props.modelValue,
  set: (v: boolean) => emit('update:modelValue', v),
})

const userStore = useUserStore()
const isMobile = useIsMobile()
const drawerSize = computed(() => (isMobile.value ? '92%' : '420px'))

const educationOptions = ['文盲', '小学', '初中', '高中', '大专', '本科', '研究生', '博士']
const healthOptions = ['健康', '良好', '一般', '体弱', '失能需照护']
const relationOptions = ['子女', '配偶', '兄弟姐妹', '其他亲属', '朋友', '邻居']

const roleText = computed(() => {
  switch (profile.value?.role) {
    case 'admin': return '管理员'
    case 'volunteer': return '志愿者'
    default: return '老人'
  }
})

const profile = ref<UserProfile | null>(null)
const avatarUser = computed<User | null>(() => profile.value as User | null)

// 银龄志愿者资格
const silver = ref<SilverMine | null>(null)
const silverQual = computed(() => silver.value?.qualification || null)

function silverStatusText(s: string) {
  return { pending: '审核中', approved: '已通过', rejected: '已驳回', suspended: '已暂停', expired: '已过期' }[s] || s
}
function silverTagType(s: string) {
  return ({ pending: 'warning', approved: 'success', rejected: 'danger', suspended: 'danger', expired: 'info' } as Record<string, any>)[s] || 'info'
}
async function loadSilver() {
  try { silver.value = await volunteerApi.mine() } catch { /* 忽略 */ }
}
function openSilver() {
  window.dispatchEvent(new CustomEvent('tb-open-silver'))
}

// 重点关注老人 = 独居 + 年龄 ≥ 60 + 非管理员（与后端规则一致）
const isKeyFocusPreview = computed(() =>
  form.living_alone && (form.age || 0) >= 60 && profile.value?.role !== 'admin')

const livingAloneTitle = computed(() => {
  if (profile.value?.role === 'admin') return '已登记独居（管理员不列入重点关注）'
  if (!form.age) return '已登记独居，请补充年龄'
  return '已登记独居，暂不列入重点关注'
})
const livingAloneDesc = computed(() => {
  if (profile.value?.role === 'admin') return '管理员属于社区工作人员，不列入重点关注老人。'
  if (!form.age) return '独居且年龄满 60 岁才会列入社区重点关注老人，请填写年龄。'
  return `当前年龄 ${form.age} 岁，未满 60 岁，暂不列入重点关注老人。`
})

const form = reactive({
  phone: '', gender: '', age: null as number | null, education: '',
  health_status: '', illness_note: '', medication_note: '', living_alone: false,
  id_card: '', family_info: '', address: '',
  emergency_contact_name: '', emergency_contact_phone: '',
  emergency_contact_relation: '', emergency_contact_workplace: '',
})

function fillForm(p: UserProfile) {
  form.phone = p.phone || ''
  form.gender = p.gender || ''
  form.age = p.age ?? null
  form.education = p.education || ''
  form.health_status = p.health_status || ''
  form.illness_note = p.illness_note || ''
  form.medication_note = p.medication_note || ''
  form.living_alone = !!p.living_alone
  form.id_card = p.id_card || ''
  form.family_info = p.family_info || ''
  form.address = p.address || ''
  form.emergency_contact_name = p.emergency_contact_name || ''
  form.emergency_contact_phone = p.emergency_contact_phone || ''
  form.emergency_contact_relation = p.emergency_contact_relation || ''
  form.emergency_contact_workplace = p.emergency_contact_workplace || ''
}

async function loadProfile() {
  profile.value = await userApi.profile()
  fillForm(profile.value)
  fontScale.value = profile.value.font_scale || 100
  appliedFont.value = fontScale.value
  themeKey.value = profile.value.theme || 'blue'
  appliedTheme.value = themeKey.value
}

watch(() => props.modelValue, (v) => {
  if (v) {
    loadProfile()
    loadSilver()
  }
})

// ---------- 资料保存 ----------
const saving = ref(false)

async function saveProfile() {
  if (!form.emergency_contact_name.trim() || !form.emergency_contact_phone.trim()) {
    ElMessage.warning('请填写紧急联系人姓名和电话（一键呼救必须使用）')
    return
  }
  saving.value = true
  try {
    const res = await userApi.updateProfile({ ...form })
    profile.value = res.profile
    fillForm(res.profile)
    await userStore.refresh()
    await loadSilver()
    ElMessage.success(res.message)
  } finally {
    saving.value = false
  }
}

// ---------- 头像 ----------
const fileInput = ref<HTMLInputElement>()

function pickAvatar() {
  fileInput.value?.click()
}

async function onAvatarFile(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  if (!/^image\/(jpeg|png|webp)$/.test(file.type)) {
    ElMessage.warning('请选择 jpg/png/webp 格式的图片')
    return
  }
  if (file.size > 2 * 1024 * 1024) {
    ElMessage.warning('头像大小不能超过 2MB')
    return
  }
  const fd = new FormData()
  fd.append('file', file)
  const res = await userApi.uploadAvatar(fd)
  if (profile.value) profile.value.avatar = res.avatar
  await userStore.refresh()
  ElMessage.success('头像已更新')
}

async function removeAvatar() {
  await userApi.deleteAvatar()
  if (profile.value) profile.value.avatar = null
  await userStore.refresh()
  ElMessage.info('已恢复默认头像')
}

// ---------- 字体大小 ----------
const fontScale = ref(100)
const appliedFont = ref(100)

async function applyFont() {
  appliedFont.value = fontScale.value
  applyFontScale(appliedFont.value)
  await userApi.savePreferences({ font_scale: appliedFont.value, theme: appliedTheme.value })
  if (userStore.user) userStore.user.font_scale = appliedFont.value
  ElMessage.success(`已应用字体大小 ${appliedFont.value}%`)
}

// ---------- 主题 ----------
const themeKey = ref('blue')
const appliedTheme = ref('blue')

async function applyThemeSel() {
  appliedTheme.value = themeKey.value
  applyTheme(appliedTheme.value)
  await userApi.savePreferences({ font_scale: appliedFont.value, theme: appliedTheme.value })
  if (userStore.user) userStore.user.theme = appliedTheme.value
  ElMessage.success('主题已应用')
}
</script>

<style scoped>
.pd-body { height: 100%; display: flex; flex-direction: column; }
.pd-head {
  display: flex; align-items: center; gap: 14px; padding: 20px 18px 16px;
  border-bottom: 1px solid #f0f2f5;
}
.avatar-wrap { position: relative; cursor: pointer; border-radius: 50%; }
.avatar-mask {
  position: absolute; inset: 0; border-radius: 50%; background: rgba(0, 0, 0, .35);
  color: #fff; font-size: 20px; display: flex; align-items: center; justify-content: center;
  opacity: 0; transition: opacity .15s;
}
.avatar-wrap:hover .avatar-mask { opacity: 1; }
.pd-name { flex: 1; min-width: 0; }
.nm { font-size: 19px; font-weight: 800; color: #1f2d3d; display: flex; align-items: center; gap: 6px; }
.focus-tag { font-weight: 600; }
.switch-hint { font-size: 12px; color: #909399; margin-top: 4px; line-height: 1.4; }
.silver-row { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.silver-info { color: #606266; font-size: 13px; }
.silver-btn { margin-left: auto; }
.silver-allowed { color: #909399; font-size: 12px; margin-top: 6px; line-height: 1.6; }
.un { font-size: 13px; color: #909399; margin-top: 2px; }
.close-btn { align-self: flex-start; color: #909399; font-size: 16px; }
.hidden-file { display: none; }
.pd-scroll { flex: 1; padding: 0 18px 24px; }
.tip { margin-top: 12px; }
.section { padding: 16px 0; border-bottom: 1px solid #f0f2f5; }
.section:last-child { border-bottom: none; }
.section-title { font-size: 16px; font-weight: 800; color: #303133; margin-bottom: 6px; }
.section-desc { font-size: 12.5px; color: #909399; line-height: 1.6; margin-bottom: 10px; }
.required { color: #f56c6c; font-size: 12px; font-weight: 400; margin-left: 4px; }
.pd-form :deep(.el-form-item) { margin-bottom: 12px; }
.grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 0 10px; }
.inline-tip { margin: -4px 0 10px; }
.save-btn { width: 100%; margin-top: 4px; }
.font-row { display: flex; align-items: center; gap: 10px; margin: 12px 0 8px; }
.font-slider { flex: 1; }
.font-a { color: #909399; font-weight: 700; }
.font-a.small { font-size: 12px; }
.font-a.big { font-size: 22px; }
.pct { color: #606266; font-size: 13px; width: 44px; text-align: right; }
.preview {
  background: #f7f9fc; border: 1px dashed #dcdfe6; border-radius: 10px;
  padding: 14px 16px; color: #303133; line-height: 1.7; margin-bottom: 12px;
}
.apply-btn { width: 100%; }
.theme-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin: 12px 0; }
.theme-card {
  position: relative; border: 2px solid #ebeef5; border-radius: 10px; padding: 8px;
  cursor: pointer; transition: all .15s; text-align: center;
}
.theme-card:hover { border-color: #c0c4cc; }
.theme-card.active { border-color: var(--el-color-primary); box-shadow: 0 0 0 2px var(--el-color-primary-light-7); }
.theme-swatch {
  height: 42px; border-radius: 7px; display: flex; align-items: flex-end; justify-content: flex-end;
  padding: 6px;
}
.theme-bg { width: 16px; height: 16px; border-radius: 50%; border: 2px solid #fff; }
.theme-name { font-size: 12.5px; color: #606266; margin-top: 6px; }
.theme-check {
  position: absolute; top: 4px; right: 6px; color: #fff; font-size: 12px; font-weight: 700;
  text-shadow: 0 1px 3px rgba(0, 0, 0, .35);
}
</style>

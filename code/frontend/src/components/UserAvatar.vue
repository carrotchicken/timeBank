<template>
  <el-avatar :size="size" :src="user?.avatar || undefined" class="user-avatar"
    :style="user?.avatar ? undefined : { background: bgColor }">
    <span v-if="!user?.avatar" :style="{ fontSize: size * 0.42 + 'px' }">{{ text }}</span>
  </el-avatar>
</template>

<script setup lang="ts">
/** 用户头像：有上传头像用图片；否则默认「圆底纯色 + 姓名首字」（颜色按账号固定） */
import { computed } from 'vue'
import { avatarColor, avatarText } from '@/utils/preferences'

/** 只依赖头像相关字段，好友列表等轻量对象也可直接传入 */
interface AvatarUser {
  username?: string | null
  real_name?: string | null
  avatar?: string | null
}

const props = withDefaults(defineProps<{ user?: AvatarUser | null; size?: number }>(), {
  user: null,
  size: 36,
})

const bgColor = computed(() => avatarColor(props.user?.username || props.user?.real_name))
const text = computed(() => avatarText(props.user?.real_name, props.user?.username))
</script>

<style scoped>
.user-avatar { flex-shrink: 0; color: #fff; font-weight: 700; }
</style>

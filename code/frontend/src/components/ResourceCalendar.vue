<template>
  <div class="calendar">
    <!-- 日期选择：本周7天滚动 -->
    <div class="dates">
      <button v-for="d in weekDates" :key="d.iso" class="date-cell" :class="{ active: d.iso === selectedDate }"
        @click="selectDate(d.iso)">
        <span class="week">{{ d.week }}</span>
        <span class="day">{{ d.day }}</span>
      </button>
    </div>

    <!-- 时段槽：按后端 slots 接口渲染，occupied 置灰，past 禁用 -->
    <div class="slots">
      <button v-for="slot in slots" :key="slot.start" class="slot-cell"
        :class="{ occupied: slot.status === 'occupied', past: slot.status === 'past', selected: slot.start === selectedSlot, waitable: slot.status === 'occupied' && allowWaitlist }"
        :disabled="slot.status === 'past' || (slot.status === 'occupied' && !allowWaitlist)"
        @click="onSlotClick(slot)">
        <span class="time">{{ slot.start }}-{{ slot.end }}</span>
        <span class="price">
          {{ slot.status === 'free' ? priceText
            : slot.status === 'occupied' && allowWaitlist ? '已约满 · 点此候补'
            : statusText(slot.status) }}
        </span>
      </button>
      <div v-if="!slots.length" class="empty">请选择日期查看可用时段</div>
    </div>
  </div>
</template>

<script setup lang="ts">
/**
 * 可复用日历预约组件（答辩技术点）
 * - 数据源：后端 /resources/{id}/slots?date= 接口（数据库冲突检测后的真实状态）
 * - 交互：7 天滚动日期栏 + 时段槽点选，仅 free 时段可选中
 * - 提交后由后端事务 + 唯一索引做最终冲突校验，前端展示与后端权威一致
 */
import { computed, ref, watch } from 'vue'
import type { Slot } from '@/api/types'

const props = defineProps<{
  pricePerSlot: number
  slots: Slot[]
  selectedDate: string
  allowWaitlist?: boolean
}>()
const emit = defineEmits<{
  (e: 'date-change', date: string): void
  (e: 'slot-change', slot: string): void
  (e: 'waitlist', slot: string): void
}>()

const selectedSlot = ref('')
const selectedDate = ref(props.selectedDate)

/** 本周 7 天（从周一开始） */
const weekDates = computed(() => {
  const today = new Date()
  const monday = new Date(today)
  const offset = (today.getDay() + 6) % 7 // 周一=0
  monday.setDate(today.getDate() - offset)
  const weeks = ['一', '二', '三', '四', '五', '六', '日']
  return Array.from({ length: 7 }, (_, i) => {
    const d = new Date(monday)
    d.setDate(monday.getDate() + i)
    const iso = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
    return { iso, week: i === 0 ? '本周一' : `周${weeks[i]}`, day: d.getDate() }
  })
})

const priceText = computed(() => `${props.pricePerSlot}分/档`)

function statusText(s: string) {
  return { occupied: '已约满', past: '已过期' }[s] || s
}

function selectDate(iso: string) {
  selectedDate.value = iso
  selectedSlot.value = ''
  emit('date-change', iso)
  emit('slot-change', '')
}

function selectSlot(start: string) {
  selectedSlot.value = start
  emit('slot-change', start)
}

function onSlotClick(slot: Slot) {
  if (slot.status === 'free') {
    selectSlot(slot.start)
  } else if (slot.status === 'occupied' && props.allowWaitlist) {
    emit('waitlist', slot.start)
  }
}

// 父组件切换资源时重置选择
watch(() => props.selectedDate, (v) => { selectedDate.value = v })
</script>

<style scoped>
.dates { display: flex; gap: 8px; margin-bottom: 16px; }
.date-cell {
  flex: 1; border: 1px solid #dcdfe6; border-radius: 8px; background: #fff;
  padding: 10px 0; cursor: pointer; display: flex; flex-direction: column; gap: 4px;
  transition: all .2s;
}
.date-cell:hover { border-color: var(--el-color-primary); }
.date-cell.active { background: var(--el-color-primary); border-color: var(--el-color-primary); color: #fff; }
.date-cell .week { font-size: 12px; opacity: .85; }
.date-cell .day { font-size: 22px; font-weight: 700; }
.slots { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
.slot-cell {
  border: 1px solid #dcdfe6; border-radius: 8px; background: #fff; padding: 12px;
  cursor: pointer; display: flex; flex-direction: column; gap: 4px; align-items: center;
  transition: all .2s;
}
.slot-cell:not(:disabled):hover { border-color: #67c23a; background: #f0f9eb; }
.slot-cell.selected { border-color: #67c23a; background: #67c23a; color: #fff; }
.slot-cell.occupied { background: #f5f7fa; color: #c0c4cc; cursor: not-allowed; }
.slot-cell.occupied.waitable { cursor: pointer; }
.slot-cell.occupied.waitable:hover { border-color: #e6a23c; background: #fdf6ec; color: #b88230; }
.slot-cell.past { background: #f5f7fa; color: #dcdfe6; cursor: not-allowed; }
.slot-cell .time { font-size: 15px; font-weight: 600; }
.slot-cell .price { font-size: 12px; opacity: .8; }
.empty { grid-column: 1 / -1; text-align: center; color: #909399; padding: 30px; }
</style>

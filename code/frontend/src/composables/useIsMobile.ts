/**
 * 响应式工具：判断当前是否为手机屏幕（默认断点 768px）
 * 用于需要切换布局结构（而非仅靠 CSS）的场景，如描述列表由两列变一列。
 */
import { onMounted, onUnmounted, ref } from 'vue'

export function useIsMobile(breakpoint = 768) {
  const isMobile = ref(typeof window !== 'undefined' && window.innerWidth <= breakpoint)
  const onResize = () => {
    isMobile.value = window.innerWidth <= breakpoint
  }
  onMounted(() => window.addEventListener('resize', onResize))
  onUnmounted(() => window.removeEventListener('resize', onResize))
  return isMobile
}

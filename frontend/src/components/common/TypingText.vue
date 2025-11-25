<template>
  <div
    class="text-left whitespace-pre-wrap word-break-break-word"
    v-html="formattedDisplayedText"
    @click="handleMoveClick"
  ></div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from "vue";

// Props定义
const props = defineProps<{
  text: string;
  speed?: number;
}>();
const emit = defineEmits<{
  complete: [];
  move: [direction: string];
  update: [];
}>();
// 组件状态
const displayedText = ref("");
const isComplete = ref(false);
const isClean = ref(false);
let typeInterval: number | null = null;

// 格式化文本以确保HTML中正确显示换行符和空格，并美化move标签
const formattedDisplayedText = computed(() => {
  if (!displayedText.value) return "";

  // 首先替换换行符为<br>
  let text = displayedText.value.replace(/\n/g, "<br>");

  // 移除isClean逻辑，保留所有标签
  return text;
});

// 处理move标签点击事件
const handleMoveClick = (event: MouseEvent) => {
  const target = event.target as HTMLElement;
  if (target.classList.contains("move-tag")) {
    const direction = target.getAttribute("data-target");

    if (direction) {
      emit("move", direction);
    }
  }
};

// 打字机效果实现 - 改进版本，支持HTML标签
const startTyping = () => {
  if (!props.text) return;
  isClean.value = false;
  let currentIndex = 0;
  const speed = props.speed || 30; // 默认打字速度
  const text = props.text;

  // 解析文本，识别HTML标签
    const parseText = () => {
      // 如果到达文本末尾，完成打字效果
      if (currentIndex >= text.length) {
        isComplete.value = true;
        stopTyping();
        return;
      }

      // 检查当前位置是否是HTML标签的开始
      if (text[currentIndex] === '<') {
        // 查找标签的结束位置
        const endIndex = text.indexOf('>', currentIndex);
        if (endIndex !== -1) {
          // 完整显示整个标签
          currentIndex = endIndex + 1;
          displayedText.value = text.substring(0, currentIndex);
        } else {
          // 如果没有找到结束标签，则正常逐字符添加
          currentIndex++;
          displayedText.value = text.substring(0, currentIndex);
        }
      } else {
        // 非标签内容，正常逐字符添加
        currentIndex++;
        displayedText.value = text.substring(0, currentIndex);
      }
      
      // 每次更新后发出更新事件，用于实时滚动
      emit('update');
    };

  typeInterval = window.setInterval(parseText, speed);
};

// 停止打字效果
const stopTyping = () => {
  if (typeInterval !== null) {
    clearInterval(typeInterval);
    typeInterval = null;
    emit("complete");
  }
};

// 生命周期钩子
onMounted(() => {
  startTyping();
});

onUnmounted(() => {
  stopTyping();
});

// 提供手动控制方法
defineExpose({
  startTyping,
  stopTyping,
  get isComplete() {
    return isComplete.value;
  },
});
</script>
<style scoped>
/* 确保文本格式正确显示 */
:deep(.text-left) {
  white-space: pre-wrap;
  word-break: break-word;
  line-height: 1.5;
}

/* move标签样式美化 */
:deep(.move-tag) {
  display: inline-block;
  padding: 2px 8px;
  margin: 0 4px;
  background-color: transparent;
  color: var(--color-primary);
  border: none;
  border-radius: 2px;
  cursor: pointer;
  font-weight: 500;
  transition: all 0.2s ease;
  text-decoration: underline;
  text-underline-offset: 3px;
  text-decoration-thickness: 2px;
  user-select: none;
}

:deep(.move-tag:hover) {
  background-color: var(--color-primary-light);
  color: var(--color-primary-dark);
  transform: translateY(-1px);
  text-decoration-color: var(--color-primary-dark);
}

:deep(.move-tag:active) {
  transform: translateY(0);
}
</style>

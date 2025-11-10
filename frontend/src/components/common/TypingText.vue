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

  // 美化move标签，添加样式类
  text = text.replace(
    /<move dir="([^"]+)">([^<]+)<\/move>/g,
    '<span class="move-tag" data-direction="$1">$2</span>'
  );

  if (isClean.value) {
    text = text.replace(/<span[^>]*>(.*?)<\/span>/gs, "$1");
  }
  return text;
});

// 处理move标签点击事件
const handleMoveClick = (event: MouseEvent) => {
  const target = event.target as HTMLElement;
  if (target.classList.contains("move-tag")) {
    const direction = target.getAttribute("data-direction");

    if (direction) {
      isClean.value = true;
      emit("move", direction);
    }
  }
};

// 打字机效果实现
const startTyping = () => {
  if (!props.text) return;
  isClean.value = false;
  let index = 0;
  const speed = props.speed || 30; // 默认打字速度

  typeInterval = window.setInterval(() => {
    if (index < props.text.length) {
      displayedText.value = props.text.substring(0, index + 1);
      index++;
    } else {
      isComplete.value = true;
      stopTyping();
    }
  }, speed);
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

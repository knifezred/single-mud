<template>
  <div
    class="text-left whitespace-pre-wrap word-break-break-word"
    v-html="formattedDisplayedText"
  ></div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from "vue";

// Props定义
const props = defineProps<{
  text: string;
  speed?: number;
}>();
const emit = defineEmits<{ complete: [] }>();
// 组件状态
const displayedText = ref("");
const isComplete = ref(false);
let typeInterval: number | null = null;

// 格式化文本以确保HTML中正确显示换行符和空格
const formattedDisplayedText = computed(() => {
  if (!displayedText.value) return '';
  
  // 只替换换行符为<br>，保持空格格式通过CSS的white-space: pre-wrap控制
  // 这种方式更好，因为CSS已经设置了pre-wrap，不需要将所有空格替换为&nbsp;
  return displayedText.value
    .replace(/\n/g, '<br>');
});

// 打字机效果实现
const startTyping = () => {
  if (!props.text) return;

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
</style>

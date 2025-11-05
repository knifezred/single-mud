<template>
  <div
    class="text-left whitespace-pre-wrap word-break-break-word"
    v-html="displayedText"
  ></div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted } from "vue";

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
<style scoped></style>

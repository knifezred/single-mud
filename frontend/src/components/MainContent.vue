<script setup lang="ts">
import { ref, nextTick, watch } from "vue";
import TypingText from "./common/TypingText.vue";

// 定义组件的props
const props = defineProps<{
  messages: Game.MessageItem[];
  actions: string[];
}>();

// 定义组件的事件
const emit = defineEmits<{
  (e: "typing-complete", messageId: number): void;
  (e: "optional-action", action: string): void;
}>();

// 内容区域的引用，用于自动滚动
const contentAreaRef = ref<HTMLElement | null>(null);

// 自动滚动到底部的函数
const scrollToBottom = () => {
  if (contentAreaRef.value) {
    // 检查是否可以滚动（内容超出可视区域）
    const { scrollHeight, clientHeight } = contentAreaRef.value;

    // 只有当内容超出可视区域时才滚动
    if (scrollHeight > clientHeight) {
      // 使用平滑滚动，避免突兀跳转
      contentAreaRef.value.scrollTo({
        top: scrollHeight,
        behavior: "smooth",
      });
    }
  }
};

// 处理消息打印完成事件
const handleTypingComplete = (messageId: number) => {
  // 发出事件给父组件处理
  emit("typing-complete", messageId);

  // 消息完成后滚动到底部
  nextTick(() => {
    scrollToBottom();
  });
};

const handleAction = (action: string) => {
  emit("optional-action", action);
};

// 监听消息列表变化，当有新消息时滚动到底部
watch(
  () => props.messages,
  () => {
    nextTick(() => {
      scrollToBottom();
    });
  },
  { deep: true }
);
</script>

<template>
  <!-- 文字内容区域 - 类似小说阅读排版 -->
  <div class="rounded-lg p-6 w-full">
    <div
      class="font-serif text-content text-text-primary space-y-4"
      ref="contentAreaRef"
    >
      <template v-if="messages && messages.length > 0">
        <div v-for="message in messages" :key="message.id">
          <TypingText
            :text="message.text"
            v-if="message.isVisible"
            @complete="handleTypingComplete(message.id)"
          />
        </div>
      </template>
      <template v-else>
        <!-- 可以添加一个空状态提示 -->
        <div class="text-text-secondary text-center py-4">暂无消息</div>
      </template>
    </div>
    <!-- 可交互选项区域 -->
    <div class="mt-8 space-y-3">
      <template v-if="actions && actions.length > 0">
        <button
          v-for="action in actions"
          :key="action"
          class="btn-secondary"
          @click="handleAction(action)"
        >
          {{ action }}
        </button>
      </template>
    </div>
  </div>
</template>

<style scoped></style>

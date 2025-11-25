<script setup lang="ts">
import { ref, nextTick, watch } from "vue";
import TypingText from "./common/TypingText.vue";

// 定义组件的props
const props = defineProps<{
  messages: Game.MessageItem[];
  actions: Game.OptionalActionItem[];
}>();

// 定义组件的事件
const emit = defineEmits<{
  (e: "typing-complete", messageId: number): void;
  (e: "optional-action", action: Game.ClientMessage): void;
  (e: "command", command: string): void;
}>();

// 内容区域的引用，用于自动滚动
const contentAreaRef = ref<HTMLElement | null>(null);

// 简单直接的滚动到底部函数 - 实时跟随最新内容
const scrollToBottom = () => {
  if (!contentAreaRef.value) return;

  nextTick(() => {
    const container = contentAreaRef.value;
    if (container) {
      // 直接滚动到底部
      container.scrollTop = container.scrollHeight;
    }
  });
};

// 处理消息打印完成事件
const handleTypingComplete = (messageId: number) => {
  emit("typing-complete", messageId);
  scrollToBottom();
};

// 处理打字机实时更新事件 - 现在需要实时滚动
const handleTypingUpdate = () => {
  scrollToBottom();
};

// 处理move标签点击事件
const handleMoveCommand = (direction: string) => {
  emit("optional-action", { command: "move", params: [direction] });
};

const handleAction = (action: Game.ClientMessage) => {
  emit("optional-action", action);
};

// 监听消息列表变化
watch(
  () => props.messages,
  (newMessages) => {
    if (newMessages && newMessages.length > 0) {
      scrollToBottom();
    }
  },
  { deep: true, immediate: true }
);
</script>

<template>
  <!-- 文字内容区域 - 类似小说阅读排版 -->
  <div class="rounded-lg p-6 font-serif text-content text-text-primary space-y-1" ref="contentAreaRef"
    style="overflow-y: auto; max-height: calc(100vh - 200px); scroll-behavior: smooth;">
    <!-- 消息从顶部开始展示 -->
    <template v-if="messages && messages.length > 0">
      <div v-for="message in messages" :key="message.id" class="p-1">
        <TypingText :text="message.text" v-if="message.isVisible" @complete="handleTypingComplete(message.id)"
          @update="handleTypingUpdate" @move="handleMoveCommand" />
      </div>
    </template>
    <!-- 底部空间，确保最后一条消息不会被底部操作栏完全遮挡 -->
    <div style="height: 50px; visibility: hidden;"></div>
  </div>
</template>

<style scoped></style>
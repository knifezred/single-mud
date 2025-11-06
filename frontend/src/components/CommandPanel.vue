<script setup lang="ts">
import { ref } from "vue";
import { useWebSocketStore } from "../store/modules/websocket";

const wsStore = useWebSocketStore();
// 控制命令输入框的显示状态
const isCommandOpen = ref(false);
const commandInput = ref("");

// 切换命令面板显示状态
const toggleCommandPanel = () => {
  isCommandOpen.value = !isCommandOpen.value;
  // 切换打开时清空输入框
  if (!isCommandOpen.value) {
    commandInput.value = "";
  }
};

// 提交命令
const submitCommand = () => {
  const trimmedInput = commandInput.value.trim();
  if (!trimmedInput) return;

  // 命令格式：command [target] [params...]
  const parts = trimmedInput.split(" ");
  const cmd = parts[0] as Game.ClientCommand;
  const target = parts.length > 1 ? parts[1] : undefined;
  const params = parts.slice(2);
  // 发送命令到服务器
  wsStore.sendMessage({
    command: cmd,
    target,
    params,
  });

  // 命令发送后清空输入框，提升用户体验
  commandInput.value = "";
};

const handleOptionalAction = (action: Game.ClientMessage) => {
  // 使用WebSocket store发送玩家动作
  wsStore.sendMessage(action);
};

// 处理输入框回车事件
const handleKeyDown = (event: KeyboardEvent) => {
  if (event.key === "Enter") {
    submitCommand();
  }
};
</script>
<template>
  <div class="pt-4 flex flex-col gap-3 h-full">
    <!-- 命令输入框，点击按钮后在上方展开 -->
    <transition name="slide">
      <div v-if="isCommandOpen" class="flex gap-2">
        <input
          v-model="commandInput"
          @keydown="handleKeyDown"
          type="text"
          placeholder="输入命令.../help"
          class="flex-1 p-2 border border-gray-300 rounded bg-gray-800 text-white focus:outline-none focus:ring-2 focus:ring-blue-500"
          autocomplete="off"
        />
        <button
          @click="submitCommand"
          class="btn-primary whitespace-nowrap"
          :disabled="!commandInput.trim()"
        >
          提交
        </button>
      </div>
    </transition>

    <!-- 底部按钮区域 -->
    <div class="flex gap-3 mt-auto mb-4">
      <button
        class="btn-secondary"
        @click="handleOptionalAction({ command: 'look' })"
      >
        <span class="text-xs">
          <i class="i-fluent-emoji-flat:eyes pr-1"></i>查看
        </span>
      </button>
      <button
        class="btn-secondary"
        @click="handleOptionalAction({ command: 'fight' })"
      >
        <span class="text-xs">战斗</span>
      </button>
      <button
        class="btn-secondary"
        @click="handleOptionalAction({ command: 'skill' })"
      >
        <span class="text-xs">技能</span>
      </button>
      <button
        class="btn-secondary"
        @click="handleOptionalAction({ command: 'bag' })"
      >
        <span class="text-xs">背包</span>
      </button>
      <button class="btn-secondary" @click="toggleCommandPanel">
        <span class="text-xs">命令</span>
      </button>
    </div>
  </div>
</template>

<style scoped>
.slide-enter-active,
.slide-leave-active {
  transition: all 0.3s ease-out;
  max-height: 50px;
  overflow: hidden;
}

.slide-enter-from,
.slide-leave-to {
  opacity: 0;
  max-height: 0;
  transform: translateY(10px);
}
</style>

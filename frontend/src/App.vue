<script setup lang="ts">
import { onMounted, onUnmounted } from "vue";
import { useAuthStore } from "./store/modules/auth";
import { useMainContentStore } from "./store/modules/main-content";
import { useWebSocketStore } from "./store/modules/websocket";
import CommandPanel from "./components/CommandPanel.vue";
import MainContent from "./components/MainContent.vue";

const authStore = useAuthStore();
const mainContentStore = useMainContentStore();
const wsStore = useWebSocketStore();

const handleOptionalAction = (cmd: Game.ClientMessage) => {
  // 使用WebSocket store发送玩家动作
  wsStore.sendMessage(cmd);
};

const handleTypingComplete = (messageId: number) => {
  mainContentStore.handleTypingComplete(messageId);
};

const logout = () => {
  wsStore.sendMessage({
    command: "logout",
  });
};

onMounted(() => {
  wsStore.initializeWebSocket();
});
onUnmounted(() => {
  // 组件卸载时清理WebSocket
  // 注意：如果是单页应用，可能不需要在这里关闭连接
  // 可以根据具体需求决定是否调用wsStore.closeConnection();
});
</script>

<template>
  <!-- 整体flex容器 - 100vh高度 -->
  <div class="flex flex-col min-h-screen max-h-screen overflow-hidden w-100vw">
    <!-- 顶部信息栏 - 固定高度64px -->
    <header
      class="h-16 bg-dark text-text-primary flex items-center justify-between px-4 border-b border-surface-700 shadow-md fixed top-0 left-0 right-0 z-50 py-2"
    >
      <div class="container mx-auto flex justify-between items-center">
        <!-- 角色信息 -->
        <div id="character-info" class="flex items-center space-x-2">
          <div class="w-8 h-8 rounded-full bg-gray-600 overflow-hidden">
            <img
              id="character-avatar"
              :src="authStore.playerInfo.avatar ?? '/imgs/avatar/default.png'"
              :alt="authStore.playerInfo.name"
              class="w-full h-full object-cover"
              onerror="this.onerror=null; this.src='/imgs/avatar/default2.png';"
            />
          </div>
          <div class="">
            <div class="text-xs font-semibold">
              {{ authStore.playerInfo.name }}
            </div>
            <div class="text-xs text-text-secondary">
              境界: {{ authStore.playerInfo.level }}
            </div>
          </div>
        </div>
        <!-- 角色状态小面板 -->
        <div>
          <div class="text-xs text-text-secondary mb-1">气血</div>
          <div class="text-sm font-semibold" id="health-value">
            {{ authStore.playerInfo.health }}/{{
              authStore.playerInfo.max_health
            }}
          </div>
        </div>
        <div>
          <div class="text-xs text-text-secondary mb-1">灵力</div>
          <div class="text-sm font-semibold" id="mana-value">
            {{ authStore.playerInfo.mana }}/{{ authStore.playerInfo.max_mana }}
          </div>
        </div>
        <div class="flex items-center space-x-4">
          <!-- 退出按钮 -->
          <button
            class="i-solar:login-3-bold size-6"
            title="退出游戏"
            @click="logout()"
          ></button>
        </div>
      </div>
    </header>

    <!-- 主内容区 - 文字显示区域-->
    <main
      class="flex-1 pt-20 pb-36 bg-bg text-text-primary container mx-auto overflow-y-auto"
      id="game-content-area"
    >
      <MainContent
        :messages="mainContentStore.messages"
        :actions="mainContentStore.optionalActions"
        @typing-complete="handleTypingComplete"
        @optional-action="handleOptionalAction"
      />
    </main>

    <!-- 底部区域-->
    <footer class="h-24 bg-dark fixed bottom-0 left-0 right-0 z-40 pa-2">
      <CommandPanel />
    </footer>
  </div>
</template>

<style scoped></style>

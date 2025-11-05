<script setup lang="ts">
import { onMounted, onUnmounted, ref } from "vue";
import { useAuthStore } from "./store/modules/auth";
import CommandPanel from "./components/CommandPanel.vue";
import TypingText from "./components/common/TypingText.vue";

let websocket: WebSocket | null = null;
const authStore = useAuthStore();

const handlePlayerAction = (action: string) => {
  if (websocket) {
    websocket.send(JSON.stringify({ type: "player_action", action }));
  }
};

const authLogin = () => {
  if (!authStore.isLogin) {
    handlePlayerAction("login");
  }
};

// 定义消息对象接口
interface MessageItem {
  id: number;
  text: string;
  isVisible: boolean;
  isComplete: boolean;
}

// 存储消息列表
const messages = ref<MessageItem[]>([]);
let messageId = 0;

// 添加消息的函数
const addTypedMessage = (text: string) => {
  const newMessage: MessageItem = {
    id: messageId++,
    text,
    isVisible: false,
    isComplete: false,
  };

  if (messages.value) {
    // 如果是第一条消息，直接显示
    if (messages.value.length === 0) {
      newMessage.isVisible = true;
    }
    messages.value.push(newMessage);
  }
};
// 处理消息打印完成事件
const handleTypingComplete = (messageId: number) => {
  if (messages.value) {
    const messageIndex = messages.value.findIndex(
      (msg) => msg.id === messageId
    );
    const nextMessageIndex = messageIndex + 1;
    if (messages.value.length > nextMessageIndex) {
      const nextMsg = messages.value[nextMessageIndex];
      if (nextMsg) {
        nextMsg.isVisible = true;
      }
    }
  }
};

onMounted(() => {
  // 当组件挂载时，连接 WebSocket 服务器
  websocket = new WebSocket("ws://localhost:8765");
  websocket.onopen = () => {
    console.log("WebSocket连接已建立");
    authLogin();
  };
  websocket.onmessage = (event) => {
    console.log("收到服务器消息:", event.data);
    try {
      const data: Game.ServerMessage = JSON.parse(event.data);
      addTypedMessage(data.message);
      if (data.type === "player_info") {
        console.log("收到服务器玩家信息:", data);
        authStore.setPlayerInfo(data.data);
      }
      if (data.type === "player_action") {
        console.log("收到服务器玩家操作:", data);
      }
      if (data.type === "message") {
        console.log("收到服务器消息:", data.message);
      }
      if (data.type === "player_death") {
        console.log("收到服务器玩家死亡:", data);
        authStore.setPlayerInfo({
          id: 0,
          name: "神秘人",
          sect: "未知",
          hp: 0,
          maxHp: 100,
          mp: 0,
          maxMp: 100,
          exp: 0,
          level: 1,
          money: 0,
          avatar: "/imgs/avatar/default2.png",
        });
      }
      if (data.type === "player_respawn") {
        console.log("收到服务器玩家复活:", data);
        authStore.setPlayerInfo(data.data);
      }
    } catch (error) {
      console.error("解析服务器消息失败:", error);
    }
  };
});
onUnmounted(() => {
  // 当组件卸载时，关闭 WebSocket 连接
  if (websocket) {
    websocket.close();
  }
});
</script>

<template>
  <!-- 整体flex容器 - 100vh高度 -->
  <div class="flex flex-col min-h-screen max-h-screen overflow-hidden">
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
              :src="authStore.playerInfo.avatar"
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
            {{ authStore.playerInfo.hp }}/{{ authStore.playerInfo.maxHp }}
          </div>
        </div>
        <div>
          <div class="text-xs text-text-secondary mb-1">灵力</div>
          <div class="text-sm font-semibold" id="mana-value">
            {{ authStore.playerInfo.mp }}/{{ authStore.playerInfo.maxMp }}
          </div>
        </div>
        <div class="flex items-center space-x-4">
          <!-- 退出按钮 -->
          <button
            class="i-solar:login-3-bold size-6"
            title="退出游戏"
            @click="handlePlayerAction('logout')"
          ></button>
        </div>
      </div>
    </header>

    <!-- 主内容区 - 文字显示区域 - 填充剩余空间并可滚动 -->
    <main
      class="flex-1 pt-20 pb-36 bg-bg text-text-primary container mx-auto overflow-y-auto"
      id="game-content-area"
    >
      <!-- 文字内容区域 - 类似小说阅读排版 -->
      <div class="rounded-lg p-6 mud-panel">
        <div class="font-serif text-content text-text-primary space-y-4">
          <template v-if="messages && messages.length > 0">
            <div
              v-for="message in messages"
              :key="message.id"
              class="typing-message-wrapper"
            >
              <TypingText
                :text="message.text"
                v-if="message.isVisible"
                @complete="handleTypingComplete(message.id)"
              />
            </div>
          </template>
        </div>
        <!-- 可交互选项区域 -->
        <div class="mt-8 space-y-3">
          <button
            class="w-full bg-surface-800 hover:bg-surface-700 text-text-primary py-3 px-4 rounded-lg transition-colors text-left border border-surface-600"
            onclick="handlePlayerAction('探索草屋')"
          >
            <i class="fa fa-search mr-2"></i>探索草屋，寻找可用的物品
          </button>
          <button
            class="w-full bg-surface-700 hover:bg-surface-600 text-text-primary py-3 px-4 rounded-lg transition-colors text-left border border-surface-600"
            onclick="handlePlayerAction('前往青牛山')"
          >
            <i class="fa fa-mountain mr-2"></i>前往青牛山山顶，寻找那位老者
          </button>
          <button
            class="w-full bg-surface-700 hover:bg-surface-600 text-text-primary py-3 px-4 rounded-lg transition-colors text-left border border-surface-600"
            onclick="handlePlayerAction('出门看看')"
          >
            <i class="fa fa-door-open mr-2"></i>出门看看，了解周围环境
          </button>
        </div>
      </div>
    </main>

    <!-- 底部区域-->
    <footer class="h-24 bg-dark fixed bottom-0 left-0 right-0 z-40 pa-2">
      <CommandPanel />
    </footer>
  </div>
</template>

<style scoped></style>

import { defineStore } from "pinia";
import { ref, onUnmounted } from "vue";
import { useAuthStore } from "./auth";
import { useMainContentStore } from "./main-content";
import { generateUUID } from "../../utils/common";

/**
 * WebSocket状态管理Store
 * 负责管理WebSocket连接、消息发送和接收、消息队列等
 */
export const useWebSocketStore = defineStore("app-websocket", () => {
  const authStore = useAuthStore();

  // WebSocket实例
  const websocket = ref<WebSocket | null>(null);
  // 连接状态
  const isConnected = ref(false);
  // 连接URL
  const wsUrl = ref("ws://localhost:8765");

  /**
   * 初始化WebSocket连接
   */
  const initializeWebSocket = () => {
    // 避免重复连接
    if (websocket.value && websocket.value.readyState === 1) {
      return;
    }

    try {
      let token = authStore.token || generateUUID();
      authStore.setToken(token);
      websocket.value = new WebSocket(`${wsUrl.value}?token=${token}`);
      websocket.value.onopen = () => {
        console.log("WebSocket连接已建立");
        isConnected.value = true;
        // 连接成功后自动登录
        if (authStore.isLogin) {
          sendMessage({
            command: "login",
            target: authStore.token || "NULL",
          });
        }
      };

      websocket.value.onmessage = (event) => {
        handleIncomingMessage(event.data);
      };

      websocket.value.onclose = () => {
        console.log("WebSocket连接已关闭");
        isConnected.value = false;
        websocket.value = null;
      };

      websocket.value.onerror = (error) => {
        console.error("WebSocket错误:", error);
        isConnected.value = false;
      };
    } catch (error) {
      console.error("WebSocket连接失败:", error);
    }
  };

  const mainContentStore = useMainContentStore();
  /**
   * 处理接收到的服务器消息
   */
  const handleIncomingMessage = (messageData: string) => {
    try {
      const data = JSON.parse(messageData);
      console.log("收到服务器消息:", data);

      // 添加消息到主页面
      if (data.message) {
        mainContentStore.addTypedMessage(data.message);
      }

      switch (data.type) {
        case "login":
          if (data.data) {
            // 登录成功，更新玩家信息
            authStore.setToken(data.data.token);
            authStore.setPlayerInfo(data.data.player);
            mainContentStore.clearOptionalActions();
          }
          break;
        case "welcome":
          // 欢迎消息，直接显示
          mainContentStore.addOptionalAction({
            text: "开始游戏",
            command: "start",
          });
          mainContentStore.addOptionalAction({
            text: "读取存档",
            command: "load",
          });
          mainContentStore.addOptionalAction({
            text: "帮助",
            command: "help",
          });
          break;
        default:
          // 其他类型消息，直接显示
          break;
      }

      // 处理玩家信息更新
      if (data.type === "player_info") {
        authStore.setPlayerInfo(data.data);
      }

      // 处理玩家死亡
      if (data.type === "player_death") {
        authStore.setPlayerInfo({
          id: 0,
          name: "神秘人",
          sect: "未知",
          hp: 0,
          max_health: 100,
          mp: 0,
          max_mana: 100,
          exp: 0,
          level: 1,
          money: 0,
          avatar: "/imgs/avatar/default2.png",
        });
      }

      // 处理玩家复活
      if (data.type === "player_respawn") {
        authStore.setPlayerInfo(data.data);
      }
    } catch (error) {
      console.error("解析服务器消息失败:", error);
    }
  };

  /**
   * 发送消息到服务器
   */
  const sendMessage = (data: Game.ClientMessage) => {
    if (websocket.value && websocket.value.readyState === 1) {
      try {
        const messageStr = JSON.stringify(data);
        websocket.value.send(messageStr);
        console.log("发送消息到服务器:", messageStr);
        return true;
      } catch (error) {
        console.error("发送消息失败:", error);
        return false;
      }
    } else {
      console.warn("WebSocket未连接，无法发送消息");
      return false;
    }
  };

  /**
   * 关闭WebSocket连接
   */
  const closeConnection = () => {
    if (websocket.value) {
      websocket.value.close();
      websocket.value = null;
      isConnected.value = false;
    }
  };

  /**
   * 清理资源
   */
  const cleanup = () => {
    closeConnection();
  };

  // 在组件卸载时自动清理
  onUnmounted(() => {
    cleanup();
  });

  return {
    websocket,
    isConnected,
    initializeWebSocket,
    sendMessage,
    closeConnection,
    cleanup,
  };
});

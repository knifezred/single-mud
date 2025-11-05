import { defineStore } from "pinia";

import { ref } from "vue";

export const useMainContentStore = defineStore("app-main-content", () => {
  // 消息列表
  const messages = ref<Game.MessageItem[]>([]);
  // 消息ID计数器
  let messageId = 0;

  /**
   * 添加消息到消息列表
   */
  const addTypedMessage = (text: string) => {
    const newMessage: Game.MessageItem = {
      id: messageId++,
      text,
      isVisible: false,
      isComplete: false,
    };

    // 如果是第一条消息，直接显示
    if (messages.value.length === 0) {
      newMessage.isVisible = true;
    }

    messages.value.push(newMessage);
  };
  /**
   * 处理消息打印完成事件
   */
  const handleTypingComplete = (messageId: number) => {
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
  };

  // 可选操作列表
  const optionalActions = ref<string[]>([]);
  /**
   * 添加可选操作到可选操作列表
   */
  const addOptionalAction = (action: string) => {
    optionalActions.value.push(action);
  };
  /**
   * 清空可选操作列表
   */
  const clearOptionalActions = () => {
    optionalActions.value = [];
  };
  return {
    messages,
    addTypedMessage,
    handleTypingComplete,
    optionalActions,
    addOptionalAction,
    clearOptionalActions,
  };
});

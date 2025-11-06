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
    } else {
      const lastMsg = messages.value[messages.value.length - 1];
      if (lastMsg && lastMsg.isComplete) {
        newMessage.isVisible = true;
      }
    }
    messages.value.push(newMessage);
  };
  /**
   * 处理消息打印完成事件
   */
  const handleTypingComplete = (messageId: number) => {
    // 找到当前消息的索引
    const messageIndex = completeMessage(messageId);
    if (messageIndex !== -1) {
      const nextMessageIndex = messageIndex + 1;
      if (nextMessageIndex < messages.value.length) {
        // 激活下一条消息
        let nextMsg = messages.value[nextMessageIndex];
        if (nextMsg) {
          nextMsg.isVisible = true;
        }
      }
    }
  };

  /**
   * 完成指定消息
   * @param messageId 消息ID
   * @returns 消息索引
   */
  const completeMessage = (messageId: number) => {
    // 找到当前消息的索引
    const messageIndex = messages.value.findIndex(
      (msg) => msg.id === messageId
    );
    // 优化：如果找到了消息
    if (messageIndex !== -1) {
      // 设置当前消息为已完成
      let msg = messages.value[messageIndex];
      if (msg) {
        msg.isComplete = true;
      }
    }
    return messageIndex;
  };
  // 可选操作列表
  const optionalActions = ref<Game.OptionalActionItem[]>([]);
  /**
   * 添加可选操作到可选操作列表
   */
  const addOptionalAction = (action: Game.OptionalActionItem) => {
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

declare namespace Game {
  /** Player info */
  interface PlayerInfo {
    /** Player id */
    id: number;
    /** Player name */
    name: string;
    /** Player avatar */
    avatar: string;
    /** Player sect */
    sect: string;
    /** Player hp */
    hp: number;
    /** Player max hp */
    maxHp: number;
    /** Player mp */
    mp: number;
    /** Player max mp */
    maxMp: number;
    /** Player exp */
    exp: number;
    /** Player level */
    level: number;
    /** Player money */
    money: number;
  }

  /**
   * 客户端可执行的命令
   */
  type ClientCommand =
    | "start"
    | "load"
    | "help"
    | "look"
    | "go"
    | "fight"
    | "skill"
    | "bag"
    | "status"
    | "save"
    | "login"
    | "logout";
  /**
   * 客户端发送的消息接口
   */
  interface ClientMessage {
    /**
     * 命令内容
     */
    command: ClientCommand;

    /** 可选的目标信息 */
    target?: string;

    /** 可选的参数信息 */
    params?: Record<string, any>;
  }

  interface ServerMessage {
    type:
      | "message"
      | "chat"
      | "player_death"
      | "player_login"
      | "player_info"
      | "player_action"
      | "player_respawn";
    message: string;
    data: any;
    actions: PlayerAction[];
    timestamp: number;
  }

  /** Player action */
  interface PlayerAction {
    type: "move" | "attack" | "use" | "chat";
    target: string;
  }

  interface MessageItem {
    id: number;
    text: string;
    isVisible: boolean;
    isComplete: boolean;
  }

  interface OptionalActionItem {
    text: string;
    command: ClientCommand;
    params?: Record<string, any>;
    customClass?: string;
  }
}

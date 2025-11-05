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
    action: PlayerAction[];
    timestamp: number;
  }

  /** Player action */
  interface PlayerAction {
    type: "move" | "attack" | "use_item" | "chat";
    target: string;
  }
}

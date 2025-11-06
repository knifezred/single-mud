from typing import Dict, List, Optional, Callable
import uuid
from models.player import Player
from core.events import subscribe_event, unsubscribe_event, publish_event, EVENTS
from config import cfg


# 玩家管理器类
class PlayerManager:
    """
    玩家管理器
    管理玩家的属性、技能、状态和行为，以及玩家与WebSocket连接的映射关系
    """

    def __init__(
        self,
        message_callback: Callable = None,
        event_system=None,
    ):
        # 直接从全局配置获取默认属性值
        self.default_health = getattr(cfg.player, "DEFAULT_HEALTH", 100)
        self.default_mana = getattr(cfg.player, "DEFAULT_MANA", 50)
        self.default_attack = getattr(cfg.player, "DEFAULT_ATTACK", 10)
        self.default_defense = getattr(cfg.player, "DEFAULT_DEFENSE", 5)
        self.max_bag_size = getattr(cfg.player, "MAX_BAG_SIZE", 20)

        # 玩家字典，键为玩家ID，值为Player对象
        self.players: Dict[str, Player] = {}
        # 消息回调，用于通知客户端
        self.message_callback = message_callback
        
        # 连接映射 - 新增
        self.connection_to_player: Dict[str, str] = {}  # 连接ID -> 玩家ID
        self.player_to_connection: Dict[str, str] = {}  # 玩家ID -> 连接ID

        # 注册事件处理器
        self._subscribe_events()

    def add_player(self, player: Player) -> bool:
        """添加玩家"""
        if player.player_id in self.players:
            return False  # 玩家已存在

        # 设置玩家的消息回调
        player.set_message_callback(self._player_message_handler)

        self.players[player.player_id] = player

        return True

    def add_player_by_credentials(self, username: str, password: str = None) -> Player:
        """通过用户名和密码添加玩家（兼容旧接口）"""
        # 生成唯一ID
        player_id = str(uuid.uuid4())
        # 创建玩家对象 - 注入配置和回调
        player = Player(
            player_id=player_id,
            name=username,
            password=password,
            message_callback=self._player_message_handler,
        )
        # 添加到管理器
        self.players[player_id] = player

        return player

    def remove_player(self, player_id: str) -> bool:
        """移除玩家"""
        if player_id not in self.players:
            return False

        player = self.players[player_id]
        
        # 清理连接映射
        self.remove_player_connection(player_id)

        # 发布玩家离线事件
        publish_event(
            EVENTS["player:removed"],
            player_id=player_id,
            player_name=player.name,
            room_id=getattr(player, "current_room_id", None),
        )

        # 设置玩家状态为离线
        player.is_online = False

        del self.players[player_id]
        return True

    def get_players(self) -> List[Player]:
        """获取所有玩家"""
        return list(self.players.values())

    def get_player(self, player_id: str) -> Optional[Player]:
        """获取玩家"""
        return self.players.get(player_id)

    def get_player_by_id(self, player_id: str) -> Optional[Player]:
        """通过ID获取玩家"""
        return self.get_player(player_id)

    def get_player_by_name(self, name: str) -> Optional[Player]:
        """通过名称获取玩家"""
        for player in self.players.values():
            if player.name.lower() == name.lower():
                return player
        return None

    def get_online_players(self) -> List[Player]:
        """获取所有在线玩家"""
        return [player for player in self.players.values() if player.is_online]

    def get_players_in_room(self, room_id: str) -> List[Player]:
        """获取在指定房间内的所有玩家"""
        return [
            player
            for player in self.players.values()
            if player.is_online and getattr(player, "current_room_id", None) == room_id
        ]

    def set_message_callback(self, callback: Callable):
        """设置消息回调函数"""
        self.message_callback = callback
        # 更新所有玩家的回调函数
        for player in self.players.values():
            if hasattr(player, "set_message_callback"):
                player.set_message_callback(self._player_message_handler)

    def broadcast_message(self, message: str, exclude_player_id: Optional[str] = None):
        """广播消息给所有玩家"""
        for player in self.players.values():
            if player.is_online and player.player_id != exclude_player_id:
                player.send_message(message)

    def broadcast_to_room(
        self, room_id: str, message: str, exclude_player_id: Optional[str] = None
    ):
        """向指定房间内的所有玩家广播消息"""
        for player in self.get_players_in_room(room_id):
            if player.player_id != exclude_player_id:
                player.send_message(message)
    
    # 连接管理方法 - 新增
    def associate_connection_with_player(self, connection_id: str, player_id: str):
        """关联连接ID与玩家ID"""
        # 先清理旧的关联
        if connection_id in self.connection_to_player:
            old_player_id = self.connection_to_player[connection_id]
            if old_player_id in self.player_to_connection:
                del self.player_to_connection[old_player_id]
        
        if player_id in self.player_to_connection:
            old_connection_id = self.player_to_connection[player_id]
            if old_connection_id in self.connection_to_player:
                del self.connection_to_player[old_connection_id]
        
        # 建立新的关联
        self.connection_to_player[connection_id] = player_id
        self.player_to_connection[player_id] = connection_id
        
        # 设置玩家为在线状态
        if player_id in self.players:
            self.players[player_id].is_online = True
    
    def get_player_id_by_connection(self, connection_id: str) -> Optional[str]:
        """通过连接ID获取玩家ID"""
        return self.connection_to_player.get(connection_id)
    
    def get_connection_id_by_player(self, player_id: str) -> Optional[str]:
        """通过玩家ID获取连接ID"""
        return self.player_to_connection.get(player_id)
    
    def remove_player_connection(self, player_id: str):
        """移除玩家的连接关联"""
        if player_id in self.player_to_connection:
            connection_id = self.player_to_connection[player_id]
            del self.player_to_connection[player_id]
            if connection_id in self.connection_to_player:
                del self.connection_to_player[connection_id]
        
        # 设置玩家为离线状态
        if player_id in self.players:
            self.players[player_id].is_online = False

    def _player_message_handler(self, player_id: str, message: str):
        """玩家消息处理中间层，用于统一处理玩家消息发送"""
        if self.message_callback:
            try:
                # 获取玩家对应的连接ID
                connection_id = self.get_connection_id_by_player(player_id)
                if connection_id:
                    # 使用WebSocketServer的send_to_player方法发送消息
                    self.message_callback(connection_id, message)
                else:
                    print(f"玩家 {player_id} 没有关联的连接")
            except Exception as e:
                print(f"消息回调执行失败: {e}")

    def _subscribe_events(self):
        """订阅事件"""
        # 订阅玩家相关事件
        subscribe_event(EVENTS["player:die"], self._on_player_die)
        subscribe_event(EVENTS["player:respawn"], self._on_player_respawn)
        subscribe_event(EVENTS["player:level_up"], self._on_player_level_up)

        # 订阅房间相关事件
        subscribe_event(EVENTS["room:enter"], self._on_player_enter_room)
        subscribe_event(EVENTS["room:exit"], self._on_player_exit_room)

    def _unsubscribe_events(self):
        """取消订阅事件"""
        unsubscribe_event(EVENTS["player:die"], self._on_player_die)
        unsubscribe_event(EVENTS["player:respawn"], self._on_player_respawn)
        unsubscribe_event(EVENTS["player:level_up"], self._on_player_level_up)
        unsubscribe_event(EVENTS["room:enter"], self._on_player_enter_room)
        unsubscribe_event(EVENTS["room:exit"], self._on_player_exit_room)

    def _on_player_die(self, event_data):
        """处理玩家死亡事件"""
        player_id = event_data.get("player_id")
        player = self.get_player_by_id(player_id)
        if player and hasattr(player, "current_room_id"):
            # 通知房间内其他玩家有玩家死亡
            self.broadcast_to_room(
                player.current_room_id,
                f"{player.name} 死亡了！",
                exclude_player_id=player_id,
            )

    def _on_player_respawn(self, event_data):
        """处理玩家复活事件"""
        player_id = event_data.get("player_id")
        player = self.get_player_by_id(player_id)
        if player:
            player.send_message("你复活了！")

    def _on_player_level_up(self, event_data):
        """处理玩家升级事件"""
        player_id = event_data.get("player_id")
        new_level = event_data.get("new_level")
        player = self.get_player_by_id(player_id)
        if player:
            player.send_message(f"恭喜你升级了！你现在是 {new_level} 级。")

    def _on_player_enter_room(self, event_data):
        """处理玩家进入房间事件"""
        player_id = event_data.get("player_id")
        room_id = event_data.get("room_id")
        player = self.get_player_by_id(player_id)
        if player:
            # 通知房间内其他玩家有新玩家进入
            self.broadcast_to_room(
                room_id, f"{player.name} 进入了房间。", exclude_player_id=player_id
            )

    def _on_player_exit_room(self, event_data):
        """处理玩家离开房间事件"""
        player_id = event_data.get("player_id")
        room_id = event_data.get("room_id")
        player = self.get_player_by_id(player_id)
        if player:
            # 通知房间内其他玩家有玩家离开
            self.broadcast_to_room(
                room_id, f"{player.name} 离开了房间。", exclude_player_id=player_id
            )

    def __del__(self):
        """析构函数，确保取消订阅所有事件"""
        try:
            self._unsubscribe_events()
        except Exception:
            pass  # 避免析构函数中出现异常

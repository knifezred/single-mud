import logging
from typing import Dict, List, Optional
import uuid
import time
import threading
from concurrent.futures import ThreadPoolExecutor
from models.player import Player
from core.events import subscribe_event, unsubscribe_event, publish_event, EVENTS
from config import cfg

# 尝试导入存档管理器
_HAS_ARCHIVE_MANAGER = False
try:
    from managers.archive_manager import get_archive_manager
    _HAS_ARCHIVE_MANAGER = True
except ImportError:
    print("ArchiveManager not available, player persistence disabled")


# 玩家管理器类
class PlayerManager:
    """管理玩家及其连接的核心组件"""

    def __init__(self, db_manager=None):
        # 直接从全局配置获取默认属性值
        self.default_health = getattr(cfg.player, "DEFAULT_HEALTH", 100)
        self.default_mana = getattr(cfg.player, "DEFAULT_MANA", 50)
        self.default_attack = getattr(cfg.player, "DEFAULT_ATTACK", 10)
        self.default_defense = getattr(cfg.player, "DEFAULT_DEFENSE", 5)
        self.max_bag_size = getattr(cfg.player, "MAX_BAG_SIZE", 20)

        # 玩家字典，键为玩家ID，值为Player对象
        self.players: Dict[str, Player] = {}

        # 连接映射 - 新增
        self.connection_to_player: Dict[str, str] = {}  # 连接ID -> 玩家ID
        self.player_to_connection: Dict[str, str] = {}  # 玩家ID -> 连接ID
        
        # 数据库管理器
        self.db_manager = db_manager
        
        # 存档管理器实例
        self.archive_manager = None
        if _HAS_ARCHIVE_MANAGER:
            try:
                self.archive_manager = get_archive_manager(db_manager)
                print("Player persistence initialized with ArchiveManager")
            except Exception as e:
                print(f"Failed to initialize ArchiveManager: {e}")
        
        # 日志配置
        self.logger = logging.getLogger("PlayerManager")
        
        # 保存相关配置
        self.auto_save_interval = 60  # 自动保存间隔（秒）
        self.last_auto_save_time = time.time()
        
        # 线程安全锁
        self.player_lock = threading.RLock()
        
        # 注册事件处理器
        self._subscribe_events()
        
        # 启动自动保存
        if _HAS_ARCHIVE_MANAGER:
            self._start_auto_save()

    def add_player(self, player: Player) -> bool:
        """添加玩家到管理器"""
        with self.player_lock:
            if player.player_id in self.players:
                return False  # 玩家已存在

            self.players[player.player_id] = player
            self.logger.info(f"玩家 {player.player_id} ({player.name}) 已添加")
            return True
    
    def _start_auto_save(self):
        """启动自动保存线程"""
        def auto_save_loop():
            while True:
                try:
                    current_time = time.time()
                    if current_time - self.last_auto_save_time >= self.auto_save_interval:
                        self._auto_save_players()
                        self.last_auto_save_time = current_time
                except Exception as e:
                    self.logger.error(f"自动保存线程出错: {e}")
                time.sleep(10)  # 每10秒检查一次
        
        # 启动自动保存线程
        auto_save_thread = threading.Thread(target=auto_save_loop, daemon=True)
        auto_save_thread.start()
        self.logger.info("自动保存系统已启动")
        
    def _auto_save_players(self):
        """自动保存所有玩家数据
        
        这个方法在独立的线程中运行，定期保存玩家数据
        """
        # 检查是否有玩家需要保存
        # 防止空线程池调用max_workers导致错误
        while not hasattr(self, '_auto_save_stop_event') or not self._auto_save_stop_event.is_set():
            try:
                # 等待保存间隔时间
                if hasattr(self, '_auto_save_stop_event') and hasattr(self, '_auto_save_interval'):
                    self._auto_save_stop_event.wait(self._auto_save_interval)
                else:
                    time.sleep(60)  # 默认等待60秒
                
                # 检查是否应该停止
                if hasattr(self, '_auto_save_stop_event') and self._auto_save_stop_event.is_set():
                    break
                
                # 使用线程池进行保存操作，避免阻塞
                saved_count = self._save_modified_players()
                if saved_count > 0:
                    self.logger.debug(f"自动保存完成，保存了 {saved_count} 个玩家")
                    
            except Exception as e:
                self.logger.error(f"自动保存线程发生异常: {e}")
                # 短暂休眠避免异常风暴
                time.sleep(1)
    
    def _save_modified_players(self):
        """智能保存已修改的玩家数据
        
        只保存那些可能有变化的玩家，如在线玩家或近期有活动的玩家
        优化数据存储效率，减少不必要的保存操作
        
        Returns:
            int: 成功保存的玩家数量
        """
        if not self.archive_manager:
            return 0
            
        current_time = time.time()
        saved_count = 0
        
        # 优先保存在线玩家和最近有活动的玩家
        for player_id, player in self.players.items():
            # 保存条件：在线玩家 或 最后活动时间在5分钟内
            if (player.is_online or 
                (hasattr(player, 'last_activity_time') and 
                 current_time - player.last_activity_time < 300)):
                if self.save_player(player):
                    saved_count += 1
        
        return saved_count
            
    async def initialize(self):
        """初始化玩家管理器
        
        在服务启动时自动加载所有已保存的玩家数据
        这是对game_service.py中调用的initialize方法的实现
        """
        if not self.archive_manager:
            self.logger.warning("存档管理器不可用，跳过玩家数据加载")
            return
            
        try:
            # 列出所有存档
            all_saves = self.archive_manager.list_saves()
            loaded_count = 0
            
            # 加载所有玩家存档
            for save_info in all_saves:
                if save_info.get("save_name", "").startswith("player_"):
                    try:
                        # 加载玩家数据
                        save_data = self.archive_manager.load_game(save_id=save_info["save_id"])
                        if save_data and save_data.get("type") == "player":
                            player_dict = save_data.get("player_data")
                            if player_dict:
                                player_id = player_dict["player_id"]
                                # 创建玩家对象
                                player = Player.from_dict(player_dict, player_id)
                                # 添加到玩家管理器
                                self.players[player_id] = player
                                player.is_online = False  # 确保初始状态为离线
                                loaded_count += 1
                    except Exception as e:
                        self.logger.error(f"加载玩家存档失败 (ID: {save_info.get('save_id')}): {e}")
            
            self.logger.info(f"成功加载 {loaded_count} 个玩家存档")
            
        except Exception as e:
            self.logger.error(f"初始化玩家管理器失败: {e}")
    
    def shutdown(self):
        """关闭玩家管理器
        
        清理所有资源，包括停止自动保存线程和关闭存档管理器
        """
        # 取消事件订阅
        self._unsubscribe_events()
        
        # 停止自动保存
        if hasattr(self, '_auto_save_stop_event'):
            self._auto_save_stop_event.set()
        if hasattr(self, '_auto_save_thread') and self._auto_save_thread and self._auto_save_thread.is_alive():
            self._auto_save_thread.join(timeout=2.0)
            if self._auto_save_thread.is_alive():
                print("自动保存线程无法正常关闭")
        
        # 保存所有玩家数据
        self.save_all_players()
        
        # 关闭线程池
        if hasattr(self, '_executor') and self._executor:
            self._executor.shutdown(wait=True)
        
        # 清理玩家数据
        self.players.clear()
        self.connection_to_player.clear()
        self.player_to_connection.clear()

    def add_player_by_credentials(self, username: str, password: str = None) -> Player:
        """根据用户名和密码添加新玩家
        
        Args:
            username: 用户名
            password: 密码（可选）
            
        Returns:
            Player: 新创建的玩家对象
        """
        # 检查用户名是否已存在
        existing_player = self.get_player_by_name(username)
        if existing_player:
            return existing_player
            
        # 创建新玩家
        player_id = str(uuid.uuid4())
        player = Player(
            player_id=player_id,
            name=username,
            password=password,
        )
        
        # 添加元数据
        player.creation_time = time.time()
        player.last_activity_time = player.creation_time
        
        # 添加到管理器
        self.add_player(player)
        
        # 保存新玩家
        if _HAS_ARCHIVE_MANAGER and self.archive_manager:
            self.save_player(player)
            
        return player

    def remove_player(self, player_id: str) -> bool:
        """从管理器中移除玩家"""
        with self.player_lock:
            if player_id not in self.players:
                return False

            player = self.players[player_id]
            
            # 保存玩家数据
            if _HAS_ARCHIVE_MANAGER and self.archive_manager:
                try:
                    self.save_player(player)
                    self.logger.info(f"玩家 {player_id} 已保存并移除")
                except Exception as e:
                    self.logger.error(f"保存玩家 {player_id} 失败: {e}")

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
        """获取指定ID的玩家"""
        return self.players.get(player_id)

    def get_player_by_id(self, player_id: str) -> Optional[Player]:
        """获取指定ID的玩家"""
        return self.get_player(player_id)

    def get_player_by_name(self, name: str) -> Optional[Player]:
        """获取指定名称的玩家"""
        for player in self.players.values():
            if player.name.lower() == name.lower():
                return player
        return None

    def get_online_players(self) -> List[Player]:
        """获取所有在线玩家列表"""
        return [player for player in self.players.values() if player.is_online]

    def get_players_in_room(self, room_id: str) -> List[Player]:
        """获取指定房间内的玩家列表"""
        return [
            player
            for player in self.players.values()
            if player.is_online and getattr(player, "current_room_id", None) == room_id
        ]

    def broadcast_message(self, message: str, exclude_player_id: Optional[str] = None):
        """向所有在线玩家广播消息"""
        for player in self.players.values():
            if player.is_online and player.player_id != exclude_player_id:
                player.send_message(message)

    def broadcast_to_room(
        self, room_id: str, message: str, exclude_player_id: Optional[str] = None
    ):
        """向指定房间内玩家广播消息"""
        for player in self.get_players_in_room(room_id):
            if player.player_id != exclude_player_id:
                player.send_message(message)

    def associate_connection_with_player(self, connection_id: str, player_id: str):
        """关联连接ID与玩家ID"""
        # 清理旧关联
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
        """根据连接ID获取玩家ID"""
        return self.connection_to_player.get(connection_id)

    def get_connection_id_by_player(self, player_id: str) -> Optional[str]:
        """根据玩家ID获取连接ID"""
        return self.player_to_connection.get(player_id)

    def remove_player_connection(self, player_id: str):
        """移除玩家与连接的关联
        
        Args:
            player_id: 玩家ID
        """
        if player_id in self.player_to_connection:
            connection_id = self.player_to_connection[player_id]
            del self.player_to_connection[player_id]
            if connection_id in self.connection_to_player:
                del self.connection_to_player[connection_id]

        # 设置玩家为离线状态并自动保存
        if player_id in self.players:
            player = self.players[player_id]
            player.is_online = False
            player.last_activity_time = time.time()
            # 玩家离线时自动保存
            self.save_player(player)

    def _subscribe_events(self):
        """订阅必要的事件"""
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
        """处理玩家死亡事件的回调"""
        with self.player_lock:
            player_id = event_data.get("player_id")
            player = self.get_player_by_id(player_id)
            if player and hasattr(player, "current_room_id"):
                # 保存死亡前状态
                if _HAS_ARCHIVE_MANAGER and self.archive_manager:
                    try:
                        self.save_player(player)
                    except Exception as e:
                        self.logger.error(f"保存死亡玩家 {player_id} 状态失败: {e}")
                
                # 通知房间内其他玩家有玩家死亡
                self.broadcast_to_room(
                    player.current_room_id,
                    f"{player.name} 死亡了！",
                    exclude_player_id=player_id,
                )

    def _on_player_respawn(self, event_data):
        """处理玩家复活事件的回调"""
        with self.player_lock:
            player_id = event_data.get("player_id")
            player = self.get_player_by_id(player_id)
            if player:
                player.send_message("你复活了！")
                # 保存复活后状态
                if _HAS_ARCHIVE_MANAGER and self.archive_manager:
                    try:
                        self.save_player(player)
                    except Exception as e:
                        self.logger.error(f"保存复活玩家 {player_id} 状态失败: {e}")
    
    def save_player(self, player: Player) -> bool:
        """保存玩家数据到存档系统
        
        Args:
            player: 要保存的玩家对象
            
        Returns:
            bool: 是否保存成功
        """
        if not self.archive_manager:
            return False
        
        try:
            # 创建玩家存档数据
            player_save_data = {
                "type": "player",
                "version": "1.0",
                "timestamp": time.time(),
                "player_data": player.to_dict()
            }
            
            # 记录最后保存时间
            player.last_save_time = player_save_data["timestamp"]
            
            # 使用完整玩家ID作为存档ID确保唯一性，但文件名使用前8位以保持兼容性
            save_name = f"player_{player.player_id[:8]}"
            
            # 保存到存档系统
            save_info = self.archive_manager.save_game(
                game_data=player_save_data, 
                save_name=save_name,
                save_id=player.player_id  # 传递完整player_id作为save_id
            )
            
            return save_info is not None
            
        except Exception as e:
            self.logger.error(f"保存玩家 {player.player_id} 失败: {e}")
            return False
    
    def load_player(self, player_id: str) -> Optional[Player]:
        """从存档系统加载玩家数据
        
        Args:
            player_id: 玩家ID
            
        Returns:
            Player or None: 加载的玩家对象，如果加载失败则返回None
        """
        if not self.archive_manager:
            return None
        
        try:
            # 直接使用player_id查找，这比使用保存名更可靠
            # 首先尝试通过ID查找
            save_data = self.archive_manager.load_game(save_id=player_id)
            
            # 如果通过ID查找失败，尝试通过保存名查找
            if save_data is None:
                save_name = f"player_{player_id[:8]}"
                save_data = self.archive_manager.load_game(save_name=save_name)
            
            if save_data and save_data.get("type") == "player":
                player_dict = save_data.get("player_data")
                if player_dict:
                    # 使用Player.from_dict创建玩家对象
                    player = Player.from_dict(player_dict, player_id)
                    # 添加到玩家管理器
                    self.players[player_id] = player
                    return player
            
        except Exception as e:
            print(f"Failed to load player {player_id}: {e}")
            
        return None
    
    def save_all_players(self) -> Dict[str, bool]:
        """保存所有玩家数据
        
        Returns:
            Dict[str, bool]: 玩家ID到保存结果的映射
        """
        results = {}
        for player_id, player in self.players.items():
            results[player_id] = self.save_player(player)
        return results
    
    def load_player_by_name(self, name: str) -> Optional[Player]:
        """根据名称加载玩家
        
        先查找内存中是否存在，如果不存在则尝试从存档加载
        
        Args:
            name: 玩家名称
            
        Returns:
            Player or None: 玩家对象，如果不存在则返回None
        """
        # 先检查内存中是否有该玩家
        player = self.get_player_by_name(name)
        if player:
            return player
        
        # 如果内存中没有，尝试从存档中查找所有玩家存档
        if not self.archive_manager:
            return None
        
        try:
            # 列出所有存档
            all_saves = self.archive_manager.list_saves()
            
            # 查找玩家存档
            for save_info in all_saves:
                if save_info.get("save_name", "").startswith("player_"):
                    # 加载并检查玩家名称
                    save_data = self.archive_manager.load_game(save_id=save_info["save_id"])
                    if save_data and save_data.get("type") == "player":
                        player_data = save_data.get("player_data", {})
                        if player_data.get("name", "").lower() == name.lower():
                            player_id = player_data["player_id"]
                            return self.load_player(player_id)
                            
        except Exception as e:
            print(f"Failed to search player by name {name}: {e}")
            
        return None

    def _on_player_level_up(self, event_data):
        """处理玩家升级事件的回调"""
        player_id = event_data.get("player_id")
        new_level = event_data.get("new_level")
        player = self.get_player_by_id(player_id)
        if player:
            player.send_message(f"恭喜你升级了！你现在是 {new_level} 级。")

    def _on_player_enter_room(self, event_data):
        """处理玩家进入房间事件的回调"""
        player_id = event_data.get("player_id")
        room_id = event_data.get("room_id")
        player = self.get_player_by_id(player_id)
        if player:
            # 通知房间内其他玩家有新玩家进入
            self.broadcast_to_room(
                room_id, f"{player.name} 进入了房间。", exclude_player_id=player_id
            )

    def _on_player_exit_room(self, event_data):
        """处理玩家离开房间事件的回调"""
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

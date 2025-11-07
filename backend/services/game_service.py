"""
游戏服务模块
游戏初始化、服务整合与注册启动的核心模块
- 负责所有游戏子系统的初始化
- 提供统一的启动接口
- 管理服务生命周期
- 负责系统间依赖注入
"""

import asyncio
import logging
from typing import Optional
from managers.player_manager import PlayerManager
from npc import NPCManager
from world import World
from core.websocket import WebSocketServer
from core.message_processor import create_message_processor
from game.game_command import GameCommandSystem
from services.auth_service import AuthService
from core.events import publish_event, subscribe_event, EVENTS
from middlewares.auth_middleware import AuthMiddleware
from config import cfg


class GameService:
    """
    游戏服务类
    作为游戏的核心整合模块，负责初始化和启动所有游戏服务
    """

    def __init__(
        self,
        player_manager: Optional[PlayerManager] = None,
    ):
        # 服务组件
        # 使用全局日志配置
        self.logger = logging.getLogger(__name__)

        # 核心组件
        self.player_manager = player_manager

        # 将在initialize中初始化的组件
        self.npc_manager: Optional[NPCManager] = None
        self.world: Optional[World] = None
        self.auth_service: Optional[AuthService] = None
        self.command_system: Optional[GameCommandSystem] = None
        self.auth_middleware: Optional[AuthMiddleware] = None
        self.websocket_server: Optional[WebSocketServer] = None

        # 从配置中获取服务器参数
        self.host = getattr(cfg.websocket, "HOST", "0.0.0.0")
        self.port = getattr(cfg.websocket, "PORT", 8000)
        self.heartbeat_interval = getattr(cfg.websocket, "HEARTBEAT_INTERVAL", 30)

    def initialize(self):
        """初始化游戏服务组件"""
        self.logger.info("开始初始化游戏服务...")

        # 1. 初始化核心数据结构
        if not self.player_manager:
            self.player_manager = PlayerManager()
        self.npc_manager = NPCManager()
        self.world = World()

        # 初始化认证中间件
        self.auth_middleware = AuthMiddleware(self.player_manager)

        # 2. 初始化游戏内容
        self.world.initialize_default_world()
        self.logger.info("世界初始化完成，已创建基础地图结构")

        # 添加默认NPC到世界中
        self._add_default_npcs(self.npc_manager, self.world)
        self.logger.info("默认NPC已添加到世界中")

        # 3. 初始化业务服务
        self.auth_service = AuthService(self.player_manager)
        self.command_system = GameCommandSystem(self.world, self.player_manager)

        # 4. 初始化通信层
        self.websocket_server = WebSocketServer()
        self.message_processor = create_message_processor(
            player_manager=self.player_manager,
            message_sender=self.websocket_server.send_message,
            world=self.world,
        )

        # 初始化WebSocket服务器，传递所有必要的依赖
        self.websocket_server.initialize(
            message_handler=self.message_processor.process_message,
            login_handler=self.message_processor.handle_login,
            disconnect_handler=self.message_processor.handle_disconnect,
            player_manager=self.player_manager,  # 传入player_manager
        )
        self.logger.info("WebSocket服务器初始化完成，已注入player_manager")

        # 注册系统级事件处理
        self._register_system_events()

        self.logger.info("游戏服务初始化完成")

    async def start(self, host: Optional[str] = None, port: Optional[int] = None):
        """
        启动游戏服务

        Args:
            host: 服务器主机地址
            port: 服务器端口

        这个方法设计为可在main中直接调用，启动所有游戏服务
        """
        # 使用传入的参数或默认配置
        actual_host = host or self.host
        actual_port = port or self.port

        self.logger.info(f"启动游戏服务... host={actual_host}, port={actual_port}")

        # 如果还未初始化，先执行初始化
        if not self.websocket_server:
            self.initialize()
            if hasattr(self.player_manager, "initialize"):
                await self.player_manager.initialize()
            self.logger.info("玩家管理器初始化完成")

        try:
            # 启动WebSocket服务器
            await self.websocket_server.start()
            # 启动游戏循环任务
            self.game_loop_task = asyncio.create_task(self._game_loop())

        except Exception as e:
            self.logger.error(f"游戏服务启动失败: {str(e)}")
            if hasattr(self, "game_loop_task") and self.game_loop_task:
                self.game_loop_task.cancel()
            raise

    def shutdown(self):
        """关闭游戏服务"""
        self.logger.info("关闭游戏服务...")

        # 取消游戏循环任务
        if hasattr(self, "game_loop_task") and self.game_loop_task:
            self.game_loop_task.cancel()

        # 关闭WebSocket服务器
        if self.websocket_server:
            self.websocket_server.shutdown()

        # 关闭玩家管理器
        if self.player_manager:
            # 清理所有玩家连接
            for player in self.player_manager.get_online_players():
                self.player_manager.remove_player_connection(player.player_id)
            # 可以在这里添加玩家数据保存逻辑
            pass

        self.logger.info("游戏服务已关闭")

    def get_service_status(self):
        """
        获取服务状态

        Returns:
            包含服务状态的字典
        """
        return {
            "initialized": self.player_manager is not None,
            "player_count": (
                len(self.player_manager.get_online_players())
                if self.player_manager
                else 0
            ),
            "world_loaded": (
                hasattr(self.world, "rooms") and self.world.rooms
                if self.world
                else False
            ),
            "websocket_running": (
                self.websocket_server is not None
                and hasattr(self.websocket_server, "is_running")
                and self.websocket_server.is_running
                if self.websocket_server
                else False
            ),
            "host": self.host,
            "port": self.port,
        }

    def _register_system_events(self):
        """注册系统级事件处理"""
        # 玩家相关事件
        subscribe_event(EVENTS["player:login_success"], self._on_player_login_success)
        subscribe_event(EVENTS["player:disconnect"], self._on_player_disconnect)
        # 消息发送事件
        subscribe_event(EVENTS["player:message"], self._on_player_message)

    async def _on_player_login_success(self, **kwargs):
        """处理玩家登录成功事件"""
        player_id = kwargs.get("player_id")
        player = self.player_manager.get_player(player_id)
        if player:
            self.logger.info(f"玩家 {player.name} (ID: {player_id}) 登录成功")

    async def _on_player_disconnect(self, **kwargs):
        """处理玩家断开连接事件"""
        player_id = kwargs.get("player_id")
        if player_id:
            player = self.player_manager.get_player(player_id)
            if player:
                self.logger.info(f"玩家 {player.name} (ID: {player_id}) 断开连接")

    async def _on_player_message(self, **kwargs):
        """处理玩家消息事件，将消息发送到客户端"""
        import traceback

        # 从kwargs中获取参数，兼容直接传参和字典传参两种方式
        player_id = kwargs.get("player_id")
        message = kwargs.get("message")

        self.logger.info(
            f"[消息处理器] 开始处理player:message事件，接收到的事件数据: {kwargs}"
        )

        self.logger.info(
            f"[消息处理器] 准备发送消息给玩家 {player_id}，消息内容: {message}"
        )

        # 检查必要参数
        if not player_id:
            self.logger.error(f"[消息处理器] 错误：缺少player_id参数")
            return

        if not message:
            self.logger.error(f"[消息处理器] 错误：缺少message参数")
            return

        if not self.websocket_server:
            self.logger.error(f"[消息处理器] 错误：websocket_server未初始化")
            return

        try:
            self.logger.info(
                f"[消息处理器] 调用websocket_server.send_to_player发送消息"
            )
            await self.websocket_server.send_to_player(
                player_id, {"type": "msg", "message": message}
            )
            self.logger.info(f"[消息处理器] 消息发送成功给玩家 {player_id}")
        except Exception as e:
            self.logger.error(f"[消息处理器] 发送消息给玩家 {player_id} 失败: {e}")
            self.logger.error(f"[消息处理器] 错误堆栈: {traceback.format_exc()}")

        self.logger.info(f"[消息处理器] player:message事件处理完成")

    async def _game_loop(self):
        """游戏主循环"""
        game_tick = 0
        tick_interval = getattr(cfg.game, "GAME_TICK_INTERVAL", 0.3)

        while True:
            try:
                # 更新游戏状态
                game_tick += 1

                # 每10个tick更新一次游戏时间
                if game_tick % 10 == 0:
                    self.world.update_time()

                # 更新NPC状态和AI行为
                self.npc_manager.update_all_npcs(self.world)

                # 处理玩家状态效果
                self._update_player_status_effects()

                # 游戏循环休眠时间
                await asyncio.sleep(tick_interval)

            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"游戏循环错误: {e}")
                await asyncio.sleep(1)  # 错误后短暂暂停

    def _update_player_status_effects(self):
        """更新玩家状态效果"""
        for player in self.player_manager.get_players():
            if hasattr(player, "update_status_effects"):
                try:
                    player.update_status_effects()
                except Exception as e:
                    self.logger.error(
                        f"更新玩家 {player.player_id} 状态效果时出错: {e}"
                    )

    def _add_default_npcs(self, npc_manager: NPCManager, world: World):
        """添加默认NPC到世界中"""
        # 在起始房间添加一个商人NPC
        merchant = npc_manager.create_npc(
            name="老商人",
            npc_type="merchant",
            description="一位看起来很友善的老商人，总是带着微笑。",
            current_room_id="room_start",
        )
        merchant.set_property("dialogue", "欢迎来到我的小店！我这里有各种各家的物品。")

        # 在森林中添加一个敌人NPC
        goblin = npc_manager.create_npc(
            name="地精",
            npc_type="enemy",
            description="一个丑陋的地精，手持生锈的小刀。",
            current_room_id="room_forest",
        )
        goblin.strength = 5
        goblin.agility = 8
        goblin.vitality = 20
        goblin.experience = 100

        # 在洞穴中添加一个神秘NPC
        mage = npc_manager.create_npc(
            name="神秘法师",
            npc_type="quest_giver",
            description="一位穿着华丽长袍的神秘法师，正在研究洞穴中的魔法。",
            current_room_id="room_cave",
        )
        mage.set_property(
            "dialogue", "啊，冒险者！我正在寻找一种稀有材料，你能帮我吗？"
        )

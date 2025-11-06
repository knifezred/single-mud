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
import json
import websockets
from typing import Optional
from core.player import PlayerManager
from core.npc import NPCManager
from core.world import World
from core.websocket_server import WebSocketServer
from game.game_command import GameCommandSystem
from services.auth_service import AuthService
import config as cfg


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
        self.config = cfg
        self.player_manager = player_manager
        self.npc_manager: Optional[NPCManager] = None
        self.world: Optional[World] = None
        self.auth_service: Optional[AuthService] = None
        self.command_system: Optional[GameCommandSystem] = None
        self.websocket_server: Optional[WebSocketServer] = None

        # 配置信息
        self.host = cfg.WS_HOST if cfg else "0.0.0.0"
        self.port = cfg.WS_PORT if cfg else 8000
        self.heartbeat_interval = cfg.WS_HEARTBEAT_INTERVAL if cfg else 30
        self.active_connections = {}

    def initialize(self):
        """初始化游戏服务组件"""
        self.logger.info("开始初始化游戏服务...")

        # 1. 初始化核心数据结构
        if not self.player_manager:
            self.player_manager = PlayerManager()
        self.npc_manager = NPCManager()
        self.world = World()

        # 2. 初始化游戏内容
        self.world.initialize_default_world()
        self.logger.info("世界初始化完成，已创建基础地图结构")

        # 添加默认NPC到世界中
        self._add_default_npcs(self.npc_manager, self.world)
        self.logger.info("默认NPC已添加到世界中")

        # 3. 初始化业务服务
        self.auth_service = AuthService(self.player_manager, self.world)
        self.command_system = GameCommandSystem(self.world, self.player_manager)

        # 4. 初始化通信层
        self.websocket_server = WebSocketServer()

        self.websocket_server.initialize(
            self.player_manager, self.npc_manager, self.world
        )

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
            await self.player_manager.initialize()
            self.logger.info("玩家管理器初始化完成")

        try:
            # 启动WebSocket服务器
            await self.websocket_server.start()
        except Exception as e:
            self.logger.error(f"游戏服务启动失败: {str(e)}")
            raise

    def shutdown(self):
        """关闭游戏服务"""
        self.logger.info("关闭游戏服务...")

        # 可以在这里添加资源清理逻辑
        # 如保存玩家数据、关闭连接等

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

    def _add_default_npcs(self, npc_manager: NPCManager, world: World):
        """添加默认NPC到世界中"""
        # 在起始房间添加一个商人NPC
        merchant = npc_manager.create_npc(
            name="老商人",
            npc_type="merchant",
            description="一位看起来很友善的老商人，总是带着微笑。",
            current_room_id="room_start",
        )
        merchant.set_property("dialogue", "欢迎来到我的小店！我这里有各种各样的物品。")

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

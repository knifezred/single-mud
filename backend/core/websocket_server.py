"""
WebSocket通信模块
专注处理WebSocket协议相关功能
- 客户端连接的建立与断开管理
- 消息的接收与发送实现
- 客户端注册与身份标识管理
- 消息队列的维护与处理
- 网络异常处理与连接恢复机制
"""

import asyncio
import json
import logging
import uuid
from typing import Dict, List, Set, Optional, Callable
import websockets
from websockets.server import WebSocketServerProtocol

from core.player import PlayerManager
from core.npc import NPCManager
from core.world import World
from services.auth_service import AuthService
from game.game_command import GameCommandSystem
import config as cfg


class WebSocketServer:
    def __init__(self):

        if hasattr(cfg, "WS_HOST"):
            self.host = cfg.WS_HOST
        elif hasattr(cfg, "host"):
            self.host = cfg.host
        else:
            self.host = "0.0.0.0"

        if hasattr(cfg, "WS_PORT"):
            self.port = cfg.WS_PORT
        elif hasattr(cfg, "port"):
            self.port = cfg.port
        else:
            self.port = 8000

        # 添加默认心跳间隔
        self.heartbeat_interval = getattr(cfg, "WS_HEARTBEAT_INTERVAL", 30)  # 30秒

        # 核心游戏系统
        self.player_manager = None  # 将在初始化时设置
        self.npc_manager = None  # 将在初始化时设置
        self.world = None  # 将在初始化时设置
        self.auth_service = None  # 将在初始化时设置

        # 活动连接
        self.active_connections: Dict[str, WebSocketServerProtocol] = {}

        # 消息队列
        self.message_queue: asyncio.Queue = asyncio.Queue()

        # 使用全局日志配置
        self.logger = logging.getLogger("WebSocketServer")

    def initialize(
        self, player_manager: PlayerManager, npc_manager: NPCManager, world: World
    ):
        """初始化服务器组件"""
        self.player_manager = player_manager
        self.npc_manager = npc_manager
        self.world = world

        # 初始化认证服务，传递world实例
        self.auth_service = AuthService(self.player_manager, self.world)

        # 初始化游戏命令系统
        self.command_system = GameCommandSystem(self.world, self.player_manager)

        # 将玩家管理器的回调函数设置为向客户端发送消息
        self.player_manager.message_callback = self.send_to_player

    async def start(self, host=None, port=None):
        """启动WebSocket服务器"""
        handler = self.handle_connection

        # 使用传入的主机和端口，如果没有则使用实例的属性
        host = host or self.host
        port = port or self.port

        # 使用默认值或配置文件中的值
        max_message_size = getattr(cfg, "WS_MAX_MESSAGE_SIZE", 1024 * 1024)  # 默认1MB

        async with websockets.serve(
            handler,
            host,
            port,
            ping_interval=self.heartbeat_interval,
            max_size=max_message_size,
        ):
            self.logger.info(f"WebSocket服务器启动在 ws://{host}:{port}")

            # 启动消息处理任务
            message_task = asyncio.create_task(self.process_messages())

            # 启动游戏循环任务
            game_loop_task = asyncio.create_task(self.game_loop())

            try:
                # 保持服务器运行
                await asyncio.gather(message_task, game_loop_task)
            except asyncio.CancelledError:
                # 取消任务
                message_task.cancel()
                game_loop_task.cancel()
                self.logger.info("WebSocket服务器停止")
                raise

    async def register_connection(self, websocket: WebSocketServerProtocol) -> str:
        """注册活动连接并返回连接ID"""
        # 生成唯一的连接ID
        connection_id = str(uuid.uuid4())
        self.active_connections[connection_id] = websocket
        return connection_id

    async def handle_connection(self, websocket: WebSocketServerProtocol):
        """处理新的WebSocket连接"""
        connection_id = str(id(websocket))
        player_id = None

        try:
            # 注册连接
            self.active_connections[connection_id] = websocket
            self.logger.info(f"新连接建立: {connection_id}")

            # 发送欢迎消息
            await self.send_message(
                websocket, {"type": "welcome", "message": "欢迎来到单人称MUD游戏..."}
            )
            # 白名单命令由GameCommandSystem管理
            # 处理消息
            async for message in websocket:
                try:
                    # 解析消息
                    data = json.loads(message)
                    command = data.get("command", "").strip().lower()

                    # 处理登录命令
                    if command == "login":
                        player_id = await self.handle_login(
                            connection_id, websocket, data
                        )
                    # 处理白名单命令
                    elif (
                        command in cfg.WHITE_LIST_COMMANDS
                        and not player_id
                    ):
                        await self._handle_whitelist_command(
                            connection_id, websocket, command
                        )
                    # 处理已登录玩家的命令
                    elif player_id:
                        await self._handle_command(player_id, command)
                    else:
                        await self.send_message(
                            websocket,
                            {
                                "type": "error",
                                "message": "尚未登录，请使用 login username password 命令登录。",
                            },
                        )
                except json.JSONDecodeError:
                    await self.send_message(
                        websocket, {"type": "error", "message": "无效的JSON格式。"}
                    )
                except Exception as e:
                    self.logger.error(f"处理消息时出错: {e}")
                    await self.send_message(
                        websocket,
                        {"type": "error", "message": f"处理消息时发生错误: {str(e)}"},
                    )

        except websockets.exceptions.ConnectionClosedError:
            self.logger.info(f"连接关闭: {connection_id}")
        except Exception as e:
            self.logger.error(f"连接处理错误: {e}")
        finally:
            # 清理连接
            if connection_id in self.active_connections:
                del self.active_connections[connection_id]

            # 如果有玩家已登录，清理玩家状态
            if player_id:
                await self.handle_disconnection(player_id)

    async def handle_login(
        self, connection_id: str, websocket: WebSocketServerProtocol, data: Dict
    ) -> str:
        """处理登录请求 - 完全委托给AuthService处理"""
        username = data.get("target")
        password = data.get("params")[0]

        # 调用认证服务处理完整的登录流程
        player_id, response_data, error = self.auth_service.handle_player_login(
            username, password, connection_id
        )

        if error:
            # 发送错误消息
            await self.send_message(websocket, {"type": "error", "message": error})
            return None

        # 发送登录成功消息
        await self.send_message(
            websocket,
            {
                "type": "msg",
                "message": response_data["message"],
                "player_id": player_id,
            },
        )
        return player_id

    async def handle_disconnection(self, player_id: str):
        """处理玩家断开连接"""
        player = self.player_manager.get_player(player_id)
        if player:
            # 更新玩家状态
            player.is_online = False
            player.connection_id = None

            # 如果玩家在战斗中，结束战斗
            if player.is_in_combat:
                # 这里可以实现战斗结束逻辑
                player.is_in_combat = False
                player.combat_target = None

            self.logger.info(f"玩家 {player.username} 断开连接")

    async def _handle_command(self, player_id: str, command: str):
        """处理已登录玩家的命令"""
        # 调用命令系统执行命令
        result = self.command_system.execute_command(player_id, command)

        # 处理命令结果
        if result:
            await self._process_command_result(player_id, result)
        else:
            await self.send_to_player(
                player_id, {"type": "error", "message": "命令执行失败"}
            )

    async def _handle_whitelist_command(
        self, connection_id: str, websocket: WebSocketServerProtocol, command: str
    ):
        """处理无需登录的白名单命令"""
        # 对于help命令的特殊处理
        if command == "help" or command == "h":
            help_text = """
                        可用命令：
                        - login - 登录游戏
                        - help/h - 查看帮助
                        - look/l - 查看当前房间
                        - move/go - 移动到指定方向
                        - bag/b - 查看背包
                        - stats/status - 查看状态
                        - exit/logout - 退出游戏"""
            await self.send_message(
                websocket, {"type": "msg", "message": help_text.strip()}
            )

    async def _process_command_result(self, player_id: str, result: Dict):
        """处理命令执行结果"""
        if result.get("type") == "say":
            # 广播消息给房间内的所有玩家
            room_id = result.get("room_id")
            player_name = result.get("player")
            message = result.get("message")

            # 广播给房间内的其他玩家
            await self.broadcast_to_room(
                room_id,
                {"type": "say", "player": player_name, "message": message},
                exclude_player_id=player_id,
            )

            # 给当前玩家发送确认消息
            await self.send_to_player(
                player_id, {"type": "say_self", "message": message}
            )
        elif result.get("type") == "logout":
            # 处理退出游戏
            await self.send_to_player(player_id, result)
            await self.handle_disconnection(player_id)
        else:
            # 发送结果给当前玩家
            await self.send_to_player(player_id, result)

    # 移除handle_game_white_command方法，已由_handle_whitelist_command替代

    async def send_message(self, websocket: WebSocketServerProtocol, message: Dict):
        """向特定WebSocket连接发送消息"""
        try:
            await websocket.send(json.dumps(message))
        except Exception as e:
            self.logger.error(f"发送消息失败: {e}")

    async def send_to_player(self, player_id: str, message: Dict):
        """向特定玩家发送消息"""
        player = self.player_manager.get_player(player_id)
        if (
            player
            and player.connection_id
            and player.connection_id in self.active_connections
        ):
            websocket = self.active_connections[player.connection_id]
            await self.send_message(websocket, message)

    async def broadcast_to_room(
        self, room_id: str, message: Dict, exclude_player_id: str = None
    ):
        """向房间内所有玩家广播消息"""
        players_in_room = self.player_manager.get_players_in_room(room_id)
        for player in players_in_room:
            if player.player_id != exclude_player_id:
                await self.send_to_player(player.player_id, message)

    async def broadcast_to_all(self, message: Dict, exclude_player_id: str = None):
        """向所有在线玩家广播消息"""
        online_players = self.player_manager.get_online_players()
        for player in online_players:
            if player.player_id != exclude_player_id:
                await self.send_to_player(player.player_id, message)

    async def enqueue_message(self, player_id: str, message: Dict):
        """将消息加入队列"""
        await self.message_queue.put((player_id, message))

    async def process_messages(self):
        """处理消息队列"""
        while True:
            try:
                player_id, message = await self.message_queue.get()
                await self.send_to_player(player_id, message)
                self.message_queue.task_done()
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"处理消息队列时出错: {e}")
                # 确保任务完成即使出错
                self.message_queue.task_done()

    def stop(self):
        """停止WebSocket服务器"""
        self.logger.info("正在关闭WebSocket服务器...")
        # 服务器会在gather被取消时自动清理

    async def game_loop(self):
        """游戏主循环"""
        game_tick = 0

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
                self.update_player_status_effects()

                # 游戏循环休眠时间
                game_tick_interval = getattr(
                    cfg, "GAME_TICK_INTERVAL", 0.3
                )  # 默认0.3秒
                await asyncio.sleep(game_tick_interval)

            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"游戏循环错误: {e}")
                await asyncio.sleep(1)  # 错误后短暂暂停

    def update_player_status_effects(self):
        """更新玩家状态效果"""
        for player in self.player_manager.get_players():
            player.update_status_effects()

    def shutdown(self):
        """关闭服务器"""
        self.logger.info("正在关闭WebSocket服务器...")
        # 这里可以添加清理逻辑

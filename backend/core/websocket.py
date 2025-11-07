"""
WebSocket通信模块
专注处理WebSocket协议相关功能
- 客户端连接的建立与断开管理
- 消息的接收与发送实现
- 客户端注册与身份标识管理
- 消息队列的维护与处理
- 提供清晰的消息推送接口
"""

import asyncio
import json
import logging
import uuid
from typing import Dict, List, Set, Optional, Callable, Any
from models.player import Player
import websockets
from websockets.server import WebSocketServerProtocol

from core.events import EventSystem, EVENTS, publish_event
from config import cfg


class WebSocketServer:
    def __init__(self):
        self.host = cfg.websocket.HOST
        self.port = cfg.websocket.PORT
        self.heartbeat_interval = cfg.websocket.HEARTBEAT_INTERVAL  # 30秒
        self.max_message_size = cfg.websocket.MAX_MESSAGE_SIZE  # 默认1MB

        # 消息处理回调函数
        self.message_handler = None  # 处理接收到的消息的回调
        self.login_handler = None  # 处理登录的回调
        self.disconnect_handler = None  # 处理断开连接的回调

        # 活动连接映射
        self.active_connections: Dict[str, WebSocketServerProtocol] = {}
        self.connection_to_player: Dict[str, str] = {}  # 连接ID -> 玩家ID
        self.player_to_connection: Dict[str, str] = {}  # 玩家ID -> 连接ID

        # 使用全局日志配置
        self.logger = logging.getLogger("WebSocketServer")

    def initialize(
        self,
        message_handler: Optional[Callable] = None,
        login_handler: Optional[Callable] = None,
        disconnect_handler: Optional[Callable] = None,
        player_manager: Optional[Any] = None,
    ):
        """初始化WebSocket服务器，注入必要的依赖"""
        self.message_handler = message_handler
        self.login_handler = login_handler
        self.disconnect_handler = disconnect_handler
        self.player_manager = player_manager  # 保存玩家管理器引用

        # 注册连接和断开连接事件的发布
        self._setup_event_publishing()
        self.logger.info(
            f"[WebSocket] 初始化完成，player_manager: {player_manager is not None}"
        )

    async def start(self, host=None, port=None):
        """启动WebSocket服务器"""
        handler = self.handle_connection

        # 使用传入的主机和端口，如果没有则使用实例的属性
        host = host or self.host
        port = port or self.port

        async with websockets.serve(
            handler,
            host,
            port,
            ping_interval=self.heartbeat_interval,
            max_size=self.max_message_size,
        ):
            self.logger.info(f"WebSocket服务器启动在 ws://{host}:{port}")

            # 保持服务器运行直到被取消
            try:
                await asyncio.Future()  # 永远等待，直到被取消
            except asyncio.CancelledError:
                self.logger.info("WebSocket服务器停止")
                raise

    async def register_connection(self, websocket: WebSocketServerProtocol) -> str:
        """异步注册活动连接并返回连接ID"""
        # 尝试从路径获取token，如果失败则生成UUID
        try:
            # 使用WebSocketServerProtocol的path属性获取查询参数
            if "?token=" in websocket.path:
                token = websocket.path.split("?token=")[1]
                # 移除可能的额外查询参数
                if "&" in token:
                    token = token.split("&")[0]
            else:
                # 如果没有token，回退到UUID生成
                token = str(uuid.uuid4())
        except Exception:
            # 任何错误都回退到UUID
            token = str(uuid.uuid4())

        if token in self.active_connections:
            self.logger.warning(f"连接ID {token} 已存在，拒绝新连接")
            return token
        else:
            self.active_connections[token] = websocket
            self.logger.info(f"建立新连接: {token}")
            return token

    async def handle_connection(self, websocket: WebSocketServerProtocol):
        """
        处理单个WebSocket连接的生命周期
        - 注册新连接
        - 接收和转发消息
        - 处理连接关闭
        """
        connection_id = await self.register_connection(websocket)
        try:
            self.logger.info(f"新连接建立: {connection_id}")

            # 发送欢迎消息给新连接
            await self.send_message(
                connection_id, {"type": "welcome", "message": "欢迎来到single mud！"}
            )

            # 发布连接建立事件
            self.publish_connection_event(
                EVENTS["websocket:connect"],
                connection_id=connection_id,
                websocket=websocket,
            )

            # 消息处理循环
            async for message in websocket:
                # 直接委托消息处理给回调函数
                if self.message_handler:
                    try:
                        await self.message_handler(connection_id, message)
                    except Exception as e:
                        self.logger.error(
                            f"消息处理器处理连接 {connection_id} 的消息时出错: {e}"
                        )
                        # 发送错误响应
                        await self.send_message(
                            websocket, {"type": "error", "message": "消息处理失败"}
                        )
                else:
                    self.logger.warning(
                        f"收到连接 {connection_id} 的消息但没有消息处理器"
                    )

        except websockets.exceptions.ConnectionClosed as e:
            self.logger.warning(f"连接 {connection_id} 关闭: {e}")
        except Exception as e:
            self.logger.error(f"处理连接 {connection_id} 时发生错误: {e}")
        finally:
            # 获取可能关联的玩家ID
            player_id = None
            if connection_id in self.connection_to_player:
                player_id = self.connection_to_player[connection_id]

            # 调用断开连接处理器
            if self.disconnect_handler:
                try:
                    await self.disconnect_handler(connection_id, player_id)
                except Exception as e:
                    self.logger.error(
                        f"断开连接处理器处理连接 {connection_id} 时出错: {e}"
                    )

            # 清理连接映射
            self._cleanup_connection(connection_id)

            # 发布连接断开事件
            self.publish_connection_event(
                EVENTS["websocket:disconnect"],
                connection_id=connection_id,
                player_id=player_id,
                reason="disconnect",
            )

            self.logger.info(f"连接 {connection_id} 已清理")

    def _cleanup_connection(self, connection_id: str):
        """清理连接相关的所有映射和资源"""
        # 移除连接
        if connection_id in self.active_connections:
            del self.active_connections[connection_id]

        # 清理玩家映射关系
        if connection_id in self.connection_to_player:
            player_id = self.connection_to_player[connection_id]
            del self.connection_to_player[connection_id]
            if player_id in self.player_to_connection:
                del self.player_to_connection[player_id]

    async def handle_disconnection(self, player_id: str):
        """处理玩家断开连接"""
        player: Player = self.player_manager.get_player(player_id)
        if player:
            # 更新玩家状态
            player.is_online = False
            player.connection_id = None

            # 如果玩家在战斗中，结束战斗
            if player.is_in_combat:
                player.is_in_combat = False
                player.combat_target = None

            self.logger.info(f"玩家 {player.name} 断开连接")

            # 发布玩家断开连接事件
            publish_event(EVENTS["player:logout"], player_id=player_id, player=player)

    async def send_message(self, connection_id, message: Dict[str, Any]):
        """
        公共消息推送接口 - 根据连接ID发送消息
        这是外部模块调用的标准接口
        """
        self.logger.info(
            f"[WebSocket] 开始send_message，连接ID: {connection_id}, 消息内容: {message}"
        )

        if not connection_id:
            self.logger.error(f"[WebSocket] 错误：connection_id为空")
            return

        if not message:
            self.logger.error(f"[WebSocket] 错误：message为空")
            return

        if connection_id in self.active_connections:
            try:
                self.logger.info(f"[WebSocket] 连接 {connection_id} 存在，准备发送消息")
                await self.active_connections[connection_id].send(json.dumps(message))
                self.logger.info(f"[WebSocket] 消息发送成功到连接 {connection_id}")
            except Exception as e:
                self.logger.error(
                    f"[WebSocket] 向连接 {connection_id} 发送消息失败: {e}"
                )
                import traceback

                self.logger.error(f"[WebSocket] 错误堆栈: {traceback.format_exc()}")
        else:
            self.logger.warning(
                f"[WebSocket] 尝试向不存在的连接 {connection_id} 发送消息"
            )
            # 打印所有活跃连接，用于调试
            self.logger.info(
                f"[WebSocket] 当前活跃连接: {list(self.active_connections.keys())}"
            )

        self.logger.info(f"[WebSocket] send_message 方法执行完成")

    async def send_to_player(self, player_id: str, message: Dict[str, Any]):
        """根据玩家ID发送消息"""
        self.logger.info(
            f"[WebSocket] 开始send_to_player，玩家ID: {player_id}, 消息内容: {message}"
        )

        if not player_id:
            self.logger.error(f"[WebSocket] 错误：player_id为空")
            return

        if not message:
            self.logger.error(f"[WebSocket] 错误：message为空")
            return

        # 使用player_manager获取连接ID，避免维护两套映射
        connection_id = None
        if hasattr(self, "player_manager") and self.player_manager:
            connection_id = self.player_manager.get_connection_id_by_player(player_id)
            self.logger.info(
                f"[WebSocket] 从player_manager获取连接ID: {connection_id}"
            )

        if connection_id:
            await self.send_message(connection_id, message)
        else:
            self.logger.warning(
                f"[WebSocket] 尝试向离线玩家 {player_id} 发送消息 - 未找到对应连接"
            )
            # 检查玩家是否确实在线
            if hasattr(self, "player_manager") and self.player_manager:
                player = self.player_manager.get_player(player_id)
                if player and player.is_online:
                    self.logger.warning(
                        f"[WebSocket] 警告：玩家 {player_id} 标记为在线，但没有WebSocket连接"
                    )

        self.logger.info(f"[WebSocket] send_to_player 方法执行完成")

    def stop(self):
        """停止WebSocket服务器"""
        self.logger.info("正在关闭WebSocket服务器...")
        # 服务器会在gather被取消时自动清理

    def _setup_event_publishing(self):
        """设置事件发布机制，专注于WebSocket连接生命周期事件"""
        # 事件发布在handle_connection和close_connection中直接处理
        pass

    def publish_connection_event(self, event_type, **kwargs):
        """发布WebSocket连接相关事件"""
        try:
            publish_event(event_type, **kwargs)
        except Exception as e:
            self.logger.error(f"发布事件 {event_type} 失败: {e}")

    def shutdown(self):
        """关闭服务器"""
        self.logger.info("正在关闭WebSocket服务器...")
        # 清理连接和映射
        self.active_connections.clear()
        self.connection_to_player.clear()

        # 可以在这里添加更多清理逻辑

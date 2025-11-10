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

    async def register_connection(self, websocket: WebSocketServerProtocol) -> tuple[str, Optional[str]]:
        """异步注册活动连接并返回(连接ID, token)"""
        # 生成唯一的连接ID
        connection_id = str(uuid.uuid4())
        
        # 尝试从路径获取token
        token = None
        try:
            # 使用urllib.parse正确解析URL查询参数
            from urllib.parse import parse_qs
            
            # 使用websockets库提供的API获取URI
            # 不同版本的websockets库可能有不同的属性名
            uri = websocket.request.path if hasattr(websocket, 'request') else None
            if not uri and hasattr(websocket, 'path'):
                uri = websocket.path
                
            if uri:
                # 提取查询字符串部分（问号后面的部分）
                if '?' in uri:
                    query_string = uri.split('?', 1)[1]
                    # 解析查询参数
                    query_params = parse_qs(query_string)
                    # 如果存在token参数，取第一个值
                    if 'token' in query_params:
                        token = query_params['token'][0]
        except Exception as e:
            self.logger.warning(f"解析URL参数时出错: {e}")
            # 任何错误都忽略，token保持为None
            pass

        if connection_id in self.active_connections:
            self.logger.warning(f"连接ID {connection_id} 已存在，生成新的")
            connection_id = str(uuid.uuid4())
            
        self.active_connections[connection_id] = websocket
        return connection_id, token

    async def handle_connection(self, websocket: WebSocketServerProtocol):
        """
        处理单个WebSocket连接的生命周期
        - 注册新连接
        - 接收和转发消息
        - 处理连接关闭
        """
        self.logger.debug(f"新的WebSocket连接请求")
        
        # 直接从websocket的request对象获取URL信息
        token = None
        try:
            # 尝试从请求头中获取完整URL信息
            if hasattr(websocket, 'request') and websocket.request:
                # 对于websockets库，URL在request.path中
                url_path = websocket.request.path
                self.logger.debug(f"从请求中获取URL路径: {url_path}")
                
                # 直接解析查询参数
                from urllib.parse import parse_qs
                if '?' in url_path:
                    query_string = url_path.split('?', 1)[1]
                    query_params = parse_qs(query_string)
                    if 'token' in query_params:
                        token = query_params['token'][0]
                        self.logger.debug(f"成功从URL解析token: {token[:10]}...")
        except Exception as e:
            self.logger.warning(f"获取URL参数时出错: {e}")
        
        # 生成连接ID
        connection_id = str(uuid.uuid4())
        self.logger.debug(f"为连接生成ID: {connection_id}")
        
        # 添加到活跃连接列表
        self.active_connections[connection_id] = websocket
        
        try:
            # 发送欢迎消息给新连接
            await self.send_message(
                connection_id, {"type": "welcome", "message": "欢迎来到single mud！"}
            )

            # 发布连接建立事件
            self.publish_connection_event(
                EVENTS["websocket:connect"],
                connection_id=connection_id,
                websocket=websocket,
                token=token,
            )
            
            # 如果有token，尝试使用token自动重连
            if token and self.player_manager:
                self.logger.info(f"检测到token，尝试自动重连，连接ID: {connection_id}")
                try:
                    # 导入auth_service用于验证token
                    from services.auth_service import AuthService
                    auth_service = AuthService(self.player_manager)
                    
                    # 验证token获取player_id
                    player_id = auth_service.verify_jwt_token(token)
                    self.logger.debug(f"Token验证结果: player_id={player_id}")
                    
                    if player_id:
                        # 首先检查内存中的玩家
                        player = self.player_manager.get_player(player_id)
                        
                        # 如果内存中找不到，尝试从存档加载
                        if not player:
                            self.logger.info(f"内存中找不到玩家，尝试从存档加载: player_id={player_id}")
                            player = self.player_manager.load_player(player_id)
                        
                        if player:
                            # 设置玩家在线状态并关联连接
                            player.is_online = True
                            player.connection_id = connection_id
                            
                            # 建立连接和玩家的映射
                            self.connection_to_player[connection_id] = player_id
                            self.player_to_connection[player_id] = connection_id
                            
                            # 发送重连成功消息
                            await self.send_message(
                                connection_id,
                                {"type": "reconnect_success", "message": "使用token自动重连成功", "player_id": player_id}
                            )
                            self.logger.info(f"玩家 {player_id} 通过token成功重连")
                        else:
                            self.logger.warning(f"Token验证成功但玩家不存在且无法从存档加载: player_id={player_id}")
                    else:
                        self.logger.warning(f"Token验证失败: 无效或已过期")
                except Exception as e:
                    self.logger.warning(f"自动重连失败: {e}")

            # 消息处理循环
            async for message in websocket:
                # 直接委托消息处理给回调函数
                if self.message_handler:
                    try:
                        # 传递connection_id, message和token给消息处理器
                        await self.message_handler(connection_id, message, token)
                    except Exception as e:
                        self.logger.error(f"处理连接 {connection_id} 的消息时出错: {e}")
                        # 发送错误响应
                        await self.send_message(
                            connection_id, {"type": "error", "message": "消息处理失败"}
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
        if not connection_id:
            self.logger.error("connection_id为空")
            return

        if not message:
            self.logger.error("message为空")
            return

        if connection_id in self.active_connections:
            try:
                await self.active_connections[connection_id].send(json.dumps(message))
            except Exception as e:
                self.logger.error(f"向连接 {connection_id} 发送消息失败: {e}")
                import traceback
                self.logger.error(traceback.format_exc())
        else:
            self.logger.warning(f"尝试向不存在的连接 {connection_id} 发送消息")

    async def send_to_player(self, player_id: str, message: Dict[str, Any]):
        """根据玩家ID发送消息"""
        if not player_id:
            self.logger.error("player_id为空")
            return

        if not message:
            self.logger.error("message为空")
            return

        # 使用player_manager获取连接ID，避免维护两套映射
        connection_id = None
        if hasattr(self, "player_manager") and self.player_manager:
            connection_id = self.player_manager.get_connection_id_by_player(player_id)

        if connection_id:
            await self.send_message(connection_id, message)
        else:
            # 只在发现状态不一致时记录警告
            if hasattr(self, "player_manager") and self.player_manager:
                player = self.player_manager.get_player(player_id)
                if player and player.is_online:
                    self.logger.warning(f"玩家 {player_id} 标记为在线，但没有WebSocket连接")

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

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
import time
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
        
        # 重连相关配置
        self.reconnection_timeout = getattr(cfg.websocket, "RECONNECTION_TIMEOUT", 120)  # 重连窗口（秒）
        self.recent_disconnections: Dict[str, Dict[str, Any]] = {}  # 最近断开的连接记录
        self.cleanup_task = None  # 定期清理任务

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
        
        # 启动定期清理任务
        self.cleanup_task = asyncio.create_task(self._cleanup_expired_disconnections())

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
                # 取消清理任务
                if self.cleanup_task:
                    self.cleanup_task.cancel()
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

    async def _cleanup_expired_disconnections(self):
        """定期清理过期的断开连接记录"""
        while True:
            try:
                current_time = time.time()
                # 找出所有过期的断开连接
                expired_players = [
                    player_id for player_id, info in self.recent_disconnections.items()
                    if current_time - info["disconnected_at"] > self.reconnection_timeout
                ]
                
                # 清理过期记录
                for player_id in expired_players:
                    del self.recent_disconnections[player_id]
                    self.logger.debug(f"清理过期的重连记录: {player_id}")
                
                # 等待一段时间后再次清理
                await asyncio.sleep(30)
            except asyncio.CancelledError:
                self.logger.info("重连记录清理任务已取消")
                break
            except Exception as e:
                self.logger.error(f"清理过期断开连接时出错: {e}")
                await asyncio.sleep(10)
    
    async def _perform_reconnection(self, connection_id: str, player_id: str, token: str, websocket: WebSocketServerProtocol) -> bool:
        """执行重连逻辑
        
        Args:
            connection_id: 新连接ID
            player_id: 玩家ID
            token: 认证令牌
            websocket: WebSocket连接对象
            
        Returns:
            bool: 是否重连成功
        """
        try:
            # 验证玩家是否在重连窗口内
            is_in_reconnect_window = player_id in self.recent_disconnections
            
            # 确保玩家数据已加载
            player = self.player_manager.get_player(player_id)
            if not player:
                self.logger.info(f"内存中找不到玩家，尝试从存档加载: player_id={player_id}")
                player = self.player_manager.load_player(player_id)
            
            if player:
                # 移除旧的连接关联（如果有）
                if player_id in self.player_to_connection:
                    old_connection_id = self.player_to_connection[player_id]
                    if old_connection_id in self.connection_to_player:
                        del self.connection_to_player[old_connection_id]
                    del self.player_to_connection[player_id]
                
                # 更新玩家状态
                player.is_online = True
                player.connection_id = connection_id
                player.last_activity_time = time.time()  # 更新活动时间
                
                # 建立新的连接映射
                self.connection_to_player[connection_id] = player_id
                self.player_to_connection[player_id] = connection_id
                
                # 发送重连成功消息
                await self.send_message(
                    connection_id,
                    {
                        "type": "reconnect_success", 
                        "message": "自动重连成功" if is_in_reconnect_window else "会话恢复成功", 
                        "player_id": player_id,
                        "player_name": player.name
                    }
                )
                
                reconnect_type = "重连窗口内" if is_in_reconnect_window else "会话恢复"
                self.logger.info(f"玩家 {player.name} (ID: {player_id}) {reconnect_type}成功")
                
                # 发布重连事件
                publish_event(
                    EVENTS["player:reconnect"] if is_in_reconnect_window else EVENTS["player:login"], 
                    player_id=player_id, 
                    player=player,
                    connection_id=connection_id
                )
                
                # 从重连缓存中移除
                if player_id in self.recent_disconnections:
                    del self.recent_disconnections[player_id]
                
                return True
            else:
                self.logger.warning(f"Token验证成功但玩家不存在且无法从存档加载: player_id={player_id}")
        except Exception as e:
            self.logger.error(f"执行重连时出错: {e}")
        
        return False
    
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
        player_id = None
        is_reconnecting = False
        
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
                        # 执行重连逻辑
                        is_reconnecting = await self._perform_reconnection(connection_id, player_id, token, websocket)
                except Exception as e:
                    self.logger.warning(f"自动重连失败: {e}")
            
            # 如果不是重连，发送普通欢迎消息
            if not is_reconnecting:
                await self.send_message(
                    connection_id, {"type": "welcome", "message": "欢迎来到single mud！"}
                )

            # 消息处理循环
            async for message in websocket:
                # 直接委托消息处理给回调函数
                if self.message_handler:
                    try:
                        # 处理显式的重连消息
                        try:
                            message_data = json.loads(message)
                            if message_data.get("type") == "reconnect" and "token" in message_data:
                                self.logger.debug(f"收到显式重连请求: {connection_id}")
                                
                                # 验证token
                                reconnect_token = message_data["token"]
                                from services.auth_service import AuthService
                                auth_service = AuthService(self.player_manager)
                                reconnect_player_id = auth_service.verify_jwt_token(reconnect_token)
                                
                                if reconnect_player_id:
                                    # 执行重连
                                    await self._perform_reconnection(connection_id, reconnect_player_id, reconnect_token, websocket)
                                    continue
                        except json.JSONDecodeError:
                            pass  # 不是JSON消息，继续正常处理
                        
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
        except websockets.exceptions.ConnectionClosed as e:
            self.logger.warning(f"连接 {connection_id} 关闭: {e}")
        except Exception as e:
            self.logger.error(f"处理连接 {connection_id} 时发生错误: {e}")
        finally:
            # 获取可能关联的玩家ID
            player_id = None
            if connection_id in self.connection_to_player:
                player_id = self.connection_to_player[connection_id]
                
                # 记录断开连接信息（用于重连）
                self.recent_disconnections[player_id] = {
                    "disconnected_at": time.time(),
                    "connection_id": connection_id
                }
                self.logger.debug(f"记录玩家断开连接: {player_id}, 重连窗口已打开")

            # 调用断开连接处理器
            if self.disconnect_handler and player_id:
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
        # 取消清理任务
        if self.cleanup_task:
            self.cleanup_task.cancel()
        # 服务器会在gather被取消时自动清理

    def _setup_event_publishing(self):
        """设置事件发布机制，专注于WebSocket连接生命周期事件"""
        # 事件发布在handle_connection和close_connection中直接处理
        pass
    
    def get_player_connection(self, player_id: str) -> Optional[str]:
        """获取玩家的当前连接ID
        
        Args:
            player_id: 玩家ID
            
        Returns:
            str or None: 连接ID
        """
        return self.player_to_connection.get(player_id)
    
    def is_in_reconnect_window(self, player_id: str) -> bool:
        """检查玩家是否在重连窗口内
        
        Args:
            player_id: 玩家ID
            
        Returns:
            bool: 是否在重连窗口内
        """
        if player_id not in self.recent_disconnections:
            return False
        
        disconnection_info = self.recent_disconnections[player_id]
        return time.time() - disconnection_info["disconnected_at"] <= self.reconnection_timeout

    def publish_connection_event(self, event_type, **kwargs):
        """发布WebSocket连接相关事件"""
        try:
            publish_event(event_type, **kwargs)
        except Exception as e:
            self.logger.error(f"发布事件 {event_type} 失败: {e}")

    def shutdown(self):
        """关闭服务器"""
        self.logger.info("正在关闭WebSocket服务器...")
        
        # 取消清理任务
        if self.cleanup_task:
            self.cleanup_task.cancel()
        
        # 清理连接和映射
        self.active_connections.clear()
        self.connection_to_player.clear()
        self.player_to_connection.clear()
        self.recent_disconnections.clear()

        # 可以在这里添加更多清理逻辑

"""
消息处理器模块
专注处理WebSocket接收到的消息，包括：
- 消息解析与验证
- 用户认证处理
- 命令路由与执行
- 权限验证
"""

import json
import logging
from typing import Dict, List, Optional, Callable, Any

from managers.player_manager import PlayerManager
from services.auth_service import AuthService
from game.game_command import GameCommandSystem
from core.events import EventSystem, EVENTS
from middlewares.auth_middleware import AuthMiddleware
from config import cfg


class MessageProcessor:
    """消息处理器，负责处理WebSocket接收到的消息"""

    def __init__(
        self,
        player_manager: PlayerManager,
        auth_middleware: AuthMiddleware,
        auth_service: AuthService,
        command_system: GameCommandSystem,
        event_system: EventSystem,
        message_sender: Callable,
    ):
        """初始化消息处理器"""
        self.player_manager = player_manager
        self.auth_middleware = auth_middleware
        self.auth_service = auth_service
        self.command_system = command_system
        self.event_system = event_system
        self.message_sender = message_sender  # 用于发送消息的回调函数
        self.logger = logging.getLogger("MessageProcessor")

        # 不需要在这里维护白名单，直接使用auth_middleware中的白名单机制

    async def process_message(self, connection_id: str, raw_message: str):
        """处理接收到的消息，适配前端ClientMessage格式"""
        try:
            # 解析JSON消息
            message = json.loads(raw_message)

            # 验证消息格式
            if not isinstance(message, dict) or "command" not in message:
                await self.send_error_message(
                    connection_id, "无效的消息格式：缺少command字段"
                )
                return

            # 提取命令内容
            command = str(message["command"]).strip()

            # 提取可选字段
            target = message.get("target", None)
            params = message.get("params", {})

            # 验证命令不为空
            if not command:
                await self.send_error_message(connection_id, "命令不能为空")
                return

            # 将params转换为列表格式，保持与原有handle_command方法兼容
            # 首先添加target（如果存在），然后添加params对象中的值
            command_params = []
            if target:
                command_params.append(target)

            # 将params对象转换为命令参数列表
            # 如果params已经是列表，直接使用
            if isinstance(params, list):
                command_params.extend(params)
            # 如果params是字典，将其键值对转换为字符串格式添加到参数列表
            elif isinstance(params, dict):
                for key, value in params.items():
                    # 对于登录等特殊命令，保持原有格式
                    if command.lower() == "login" and key in ["username", "password"]:
                        command_params.append(value)
                    else:
                        # 其他命令将params转换为字符串格式
                        command_params.append(f"{key}={value}")
            # 如果params是单个值，直接添加
            elif params is not None:
                command_params.append(params)

            # 调用命令处理逻辑
            await self.handle_command(connection_id, command, command_params)

        except json.JSONDecodeError:
            await self.send_error_message(connection_id, "无效的JSON格式")
        except Exception as e:
            self.logger.error(f"处理消息时发生错误: {e}")
            await self.send_error_message(connection_id, "处理消息时发生错误")

    async def handle_command(self, connection_id: str, command: str, params: list):
        """处理命令 - 统一的命令处理入口，包含访问权限验证"""
        # 统一使用认证中间件验证命令访问权限
        auth_result = await self.auth_middleware.verify_command_access(
            connection_id, command
        )

        # 检查是否允许执行命令
        if not auth_result["allowed"]:
            # 拦截请求并返回标准化错误消息
            await self.send_error_message(connection_id, auth_result["reason"])
            return

        # 先从auth_result中提取玩家信息，这样后面所有地方都可以使用
        player_id = auth_result["player_id"]
        player = auth_result["player"]

        # 处理白名单命令
        cmd_lower = command.lower()
        if cmd_lower in cfg.command.WHITE_LIST_COMMANDS:
            await self.handle_whitelist_command(connection_id, command, params, player)
            return

        # 处理已认证用户命令
        if player_id and player:
            await self.handle_authenticated_command(
                connection_id, player_id, command, params
            )

    async def handle_whitelist_command(
        self, connection_id: str, command: str, params: list, player=None
    ):
        """处理白名单命令（登录和帮助），返回是否是白名单命令"""
        # 处理登录命令
        if command == "login":
            await self.handle_login(connection_id, command, params)

        # 处理帮助命令
        if command in ["help", "h"]:
            try:
                # 创建临时的命令系统实例用于help命令
                from game.game_command import HelpCommandHandler

                help_handler = HelpCommandHandler()

                # 直接使用help处理器，传递player对象（可能为None）
                result = help_handler.execute(player, params)

                # 构建响应
                response_message = {
                    "type": "msg",
                    "message": result.get("message", ""),
                }

                # 发送命令结果
                await self.message_sender(connection_id, response_message)
            except Exception as e:
                self.logger.error(f"处理帮助命令时发生错误: {e}")
                await self.send_error_message(connection_id, "获取帮助信息失败")

    async def handle_login(self, connection_id: str, command: str, params: list):
        """处理登录命令，支持多种参数格式"""
        try:
            # 智能处理登录参数
            username = None
            password = None
            self.logger.info(f"处理登录命令，参数: {params}")
            if len(params) >= 2:
                # 情况1：params是 [username, password] 格式
                username = params[0]
                password = params[1]
            elif (
                isinstance(params, list)
                and len(params) > 0
                and isinstance(params[0], dict)
            ):
                # 情况2：params[0] 是 {username, password} 对象
                login_data = params[0]
                if "username" in login_data and "password" in login_data:
                    username = login_data["username"]
                    password = login_data["password"]
                else:
                    await self.send_error_message(
                        connection_id, "登录参数不完整：缺少用户名或密码"
                    )
                    return
            else:
                await self.send_error_message(connection_id, "登录参数格式错误")
                return

            # 使用认证服务验证登录
            player, response_data, error_msg = self.auth_service.authenticate_player(
                username, password
            )

            if error_msg:
                await self.send_error_message(connection_id, error_msg)
                return

            if player:
                # 检查是否已有相同玩家ID的连接
                existing_connection_id = (
                    self.player_manager.get_connection_id_by_player(player.player_id)
                )
                if existing_connection_id:
                    # 通知旧连接被断开
                    await self.send_error_message(
                        existing_connection_id, "您的账号在其他地方登录"
                    )

                # 建立连接和玩家的映射
                self.player_manager.associate_connection_with_player(
                    connection_id, player.player_id
                )

                # 发送登录成功消息
                await self.message_sender(
                    connection_id,
                    response_data,
                )

            else:
                # 登录失败
                await self.send_error_message(connection_id, "用户名或密码错误")
        except Exception as e:
            self.logger.error(f"处理登录时发生错误: {e}")
            await self.send_error_message(connection_id, "登录过程中发生错误")

    async def handle_authenticated_command(
        self, connection_id: str, player_id: str, command: str, params: list
    ):
        """处理已认证用户的命令"""

        self.event_system.publish(
            EVENTS["player:command"],
            player_id=player_id,
            connection_id=connection_id,
            command=command,
            params=params,
        )
        try:
            command_str = command
            if params:
                command_str = f"{command} {' '.join(str(p) for p in params)}"

            self.command_system.execute_command(player_id, command_str)
        except Exception as e:
            self.logger.error(f"执行命令 '{command}' 时发生错误: {e}")
            await self.send_error_message(
                connection_id, f"执行命令时发生错误: {str(e)}"
            )

    async def send_error_message(self, connection_id: str, message: str):
        """发送错误消息的辅助方法，减少重复代码"""
        await self.message_sender(connection_id, {"type": "error", "message": message})

    async def handle_disconnect(self, connection_id: str, player_id: Optional[str]):
        """处理断开连接"""
        if player_id:
            # 清理玩家连接关联
            self.player_manager.remove_player_connection(player_id)

            # 发布玩家断开连接事件
            self.event_system.publish(
                EVENTS["player:disconnect"],
                player_id=player_id,
                connection_id=connection_id,
            )

            self.logger.info(f"玩家 {player_id} 断开连接")


# 工厂函数创建消息处理器
def create_message_processor(
    player_manager: PlayerManager,
    event_system: EventSystem,
    message_sender: Callable,
    world=None,
) -> MessageProcessor:
    """创建消息处理器实例"""
    # 创建依赖组件
    auth_middleware = AuthMiddleware(player_manager)
    auth_service = AuthService(player_manager)
    command_system = GameCommandSystem(world, player_manager)

    return MessageProcessor(
        player_manager=player_manager,
        auth_middleware=auth_middleware,
        auth_service=auth_service,
        command_system=command_system,
        event_system=event_system,
        message_sender=message_sender,
    )

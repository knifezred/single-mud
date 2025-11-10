"""
认证中间件模块
处理玩家身份验证和权限检查
"""

import logging
from typing import Optional, Dict, Any, List

from config import cfg

logger = logging.getLogger(__name__)


class AuthMiddleware:
    """认证中间件类 - 专注于认证验证和权限检查"""

    def __init__(self, player_manager, unauthenticated_commands: Optional[List[str]] = None):
        self.player_manager = player_manager
        # 优先使用构造函数参数，其次使用配置文件中的白名单
        self._unauthenticated_commands = unauthenticated_commands or getattr(
            cfg.command, "WHITE_LIST_COMMANDS", ["help", "h", "login"]
        )

    def authenticate(self, event_name: str, **kwargs) -> Optional[Dict[str, Any]]:
        """认证中间件处理函数"""
        if event_name == "command:execute":
            command = kwargs.get("command", "").lower()
            player_id = kwargs.get("player_id")

            # 白名单命令不需要认证
            if command in self._unauthenticated_commands:
                return kwargs

            # 检查玩家是否已登录
            if not player_id:
                return False

            # 检查玩家是否存在且在线
            player = self.player_manager.get_player(player_id)
            if not player or not player.is_online:
                return False

            # 将player对象添加到参数中
            kwargs["player"] = player
            return kwargs

        # 其他事件类型的认证检查可以在这里添加
        elif event_name.startswith("player:"):
            player_id = kwargs.get("player_id")
            if player_id:
                player = self.player_manager.get_player(player_id)
                if player:
                    kwargs["player"] = player
                    return kwargs

        return kwargs

    def _check_permission(self, player, command: str) -> bool:
        """检查玩家是否有权限执行特定命令"""
        return player.is_online

    def can_execute_unauthenticated(self, command: str) -> bool:
        """检查命令是否无需认证执行
        """
        return command.lower() in self._unauthenticated_commands
        
    async def verify_command_access(self, connection_id: str, command: str) -> Dict[str, Any]:
        """验证玩家是否有权限执行命令"""
        normalized_command = command.lower()
        
        # 检查是否为白名单命令
        if self.can_execute_unauthenticated(normalized_command):
            return {
                'allowed': True,
                'player_id': None,
                'player': None,
                'reason': None
            }
        
        # 尝试获取玩家ID
        player_id = None
        try:
            player_id = self.player_manager.get_player_id_by_connection(connection_id)
        except Exception as e:
            return {
                'allowed': False,
                'player_id': None,
                'player': None,
                'reason': "认证检查失败"
            }
        
        # 检查是否已登录
        if not player_id:
            return {
                'allowed': False,
                'player_id': None,
                'player': None,
                'reason': "请先登录"
            }
        
        # 检查玩家是否存在且在线
        player = self.player_manager.get_player(player_id)
        if not player or not player.is_online:
            return {
                'allowed': False,
                'player_id': player_id,
                'player': None,
                'reason': "玩家未登录或已离线"
            }
        
        # 检查玩家权限
        if not self._check_permission(player, normalized_command):
            return {
                'allowed': False,
                'player_id': player_id,
                'player': player,
                'reason': "您没有权限执行此命令"
            }
        
        # 验证通过
        return {
            'allowed': True,
            'player_id': player_id,
            'player': player,
            'reason': None
        }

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
        
        Args:
            command: 要检查的命令字符串
            
        Returns:
            如果命令在白名单中无需认证则返回True，否则返回False
        """
        return command.lower() in self._unauthenticated_commands
        
    async def verify_command_access(self, connection_id: str, command: str, token: Optional[str] = None) -> Dict[str, Any]:
        """验证玩家是否有权限执行命令
        
        Args:
            connection_id: WebSocket连接ID
            command: 要执行的命令
            token: JWT令牌（可选），用于支持页面刷新后的重连
            
        Returns:
            包含验证结果的字典
        """
        # 详细日志记录，便于调试
        logger.debug(f"验证命令访问: connection_id={connection_id}, command={command}, token_provided={bool(token)}")
        
        normalized_command = command.lower()
        
        # 检查是否为白名单命令
        if self.can_execute_unauthenticated(normalized_command):
            logger.debug(f"命令 {normalized_command} 在白名单中，允许未认证访问")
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
            logger.debug(f"通过连接ID获取玩家ID结果: connection_id={connection_id}, player_id={player_id}")
            
            # Token重连机制：如果连接ID找不到对应的玩家，但有token参数
            if not player_id and token:
                logger.debug(f"连接ID未找到玩家，尝试使用token重连: connection_id={connection_id}")
                # 尝试导入AuthService以验证token
                try:
                    from services.auth_service import AuthService
                    # 创建临时AuthService实例或从依赖注入获取
                    auth_service = AuthService(self.player_manager)
                    # 验证token并获取player_id
                    verified_player_id = auth_service.verify_jwt_token(token)
                    logger.debug(f"Token验证结果: verified_player_id={verified_player_id}")
                    
                    if verified_player_id:
                        # 检查玩家是否存在且在线
                        player = self.player_manager.get_player(verified_player_id)
                        logger.debug(f"Token验证成功，玩家查询结果: player={player}")
                        
                        if player and player.is_online:
                            # 建立新的连接关联
                            self.player_manager.associate_connection_with_player(connection_id, verified_player_id)
                            player_id = verified_player_id
                            logger.info(f"玩家 {player_id} 使用token成功重连，连接ID: {connection_id}")
                        else:
                            logger.warning(f"Token验证成功但玩家不存在或离线: player_id={verified_player_id}")
                    else:
                        logger.warning(f"Token验证失败: connection_id={connection_id}")
                except ImportError:
                    # AuthService不可用，跳过token验证
                    logger.debug("AuthService不可用，跳过token验证")
                except Exception as e:
                    logger.warning(f"Token验证异常: connection_id={connection_id}, 错误: {e}")
        except Exception as e:
            logger.error(f"获取玩家ID异常: connection_id={connection_id}, 错误: {e}")
            return {
                'allowed': False,
                'player_id': None,
                'player': None,
                'reason': "认证检查失败"
            }
        
        # 检查是否已登录
        if not player_id:
            logger.debug(f"命令 {normalized_command} 未通过认证，连接ID: {connection_id}，未找到玩家ID")
            return {
                'allowed': False,
                'player_id': None,
                'player': None,
                'reason': "请先登录"
            }
        
        # 检查玩家是否存在且在线
        player = self.player_manager.get_player(player_id)
        if not player or not player.is_online:
            logger.debug(f"玩家验证失败: player_id={player_id}, player_exists={bool(player)}, is_online={player.is_online if player else False}")
            return {
                'allowed': False,
                'player_id': player_id,
                'player': None,
                'reason': "玩家未登录或已离线"
            }
        
        # 检查玩家权限
        if not self._check_permission(player, normalized_command):
            logger.debug(f"玩家权限检查失败: player_id={player_id}, command={normalized_command}")
            return {
                'allowed': False,
                'player_id': player_id,
                'player': player,
                'reason': "您没有权限执行此命令"
            }
        
        # 验证通过
        logger.debug(f"命令验证通过: player_id={player_id}, command={normalized_command}")
        return {
            'allowed': True,
            'player_id': player_id,
            'player': player,
            'reason': None
        }

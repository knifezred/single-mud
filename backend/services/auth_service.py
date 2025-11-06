from typing import Dict, Optional, Tuple
from models.player import Player
from managers.player_manager import PlayerManager


class AuthService:
    def __init__(self, player_manager: PlayerManager):
        self.player_manager = player_manager

    def register_player(self, player_id: str, name: str, password: str) -> bool:
        """注册玩家"""
        if self.player_manager.get_player(
            player_id
        ) or self.player_manager.get_player_by_name(name):
            return False
        player = Player(player_id, name, password)
        self.player_manager.add_player(player)
        return True

    def login_player(self, player_id: str, password: str) -> bool:
        """登录玩家"""
        player = self.player_manager.get_player(player_id)
        if not player or player.password != password:
            return False
        player.is_online = True
        return True

    def logout_player(self, player_id: str) -> bool:
        """退出玩家"""
        player = self.player_manager.get_player(player_id)
        if not player or not player.is_online:
            return False
        player.is_online = False
        return True

    def authenticate_player(
        self, username: str, password: str
    ) -> [Optional[Player], Optional[Dict], Optional[str]]:
        """验证玩家登录凭据

        Args:
            username: 用户名
            password: 密码

        Returns:
            验证成功的Player对象，或None表示验证失败
            包含登录成功或创建角色成功的响应数据
            错误消息（如果有）
        """
        if not username or not password:
            return None, None, "用户名和密码不能为空。"
        # 检查玩家是否已存在
        player = self.player_manager.get_player_by_name(username)

        if not player:
            player = self.player_manager.add_player_by_credentials(username, password)
            player.is_online = True

            # 设置起始位置
            player.current_room_id = "room_start"

            # 准备响应数据
            response_data = {"message": f"角色 {username} 创建成功！欢迎来到游戏世界。"}
        else:
            # 验证密码
            if player.password != password:
                return None, None, "密码错误。"
            else:
                # 准备响应数据
                response_data = {"message": f"欢迎回来，{username}！"}
            player.is_online = True

        return player, response_data, None

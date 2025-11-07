from typing import Dict, Optional, Tuple
import jwt
from datetime import datetime, timedelta
from models.player import Player
from managers.player_manager import PlayerManager
from config import cfg  # 导入配置管理器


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
    
    def _create_login_response(self, player: Player, message: str) -> Dict:
        """创建标准化的登录响应数据
        
        Args:
            player: 玩家对象
            message: 登录响应消息
            
        Returns:
            标准化的登录响应数据字典
        """
        return {
            "type": "login",
            "message": message,
            "data": {
                "player": player.to_dict(),
                "token": self.generate_jwt_token(player.player_id),
            },
        }

    def generate_jwt_token(self, player_id: str) -> str:
        """生成JWT token

        Args:
            player_id: 玩家ID

        Returns:
            生成的JWT token字符串
        """
        # 从配置中获取JWT设置
        expiration_hours = cfg.auth.JWT_EXPIRATION_HOURS
        secret_key = cfg.auth.JWT_SECRET_KEY
        algorithm = cfg.auth.JWT_ALGORITHM

        # 设置token过期时间
        expiration = datetime.now() + timedelta(hours=expiration_hours)

        # 创建payload
        payload = {
            "player_id": player_id,
            "exp": expiration,
            "iat": datetime.now(),  # 签发时间
        }

        # 生成JWT token
        token = jwt.encode(payload, secret_key, algorithm=algorithm)

        return token

    def verify_jwt_token(self, token: str) -> Optional[str]:
        """验证JWT token

        Args:
            token: JWT token字符串

        Returns:
            验证成功返回player_id，失败返回None
        """
        try:
            # 从配置中获取JWT设置
            secret_key = cfg.auth.JWT_SECRET_KEY
            algorithm = cfg.auth.JWT_ALGORITHM

            # 解码token
            payload = jwt.decode(token, secret_key, algorithms=[algorithm])
            return payload.get("player_id")
        except jwt.ExpiredSignatureError:
            # token已过期
            return None
        except jwt.InvalidTokenError:
            # token无效
            return None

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
            response_data = self._create_login_response(
                player, 
                f"角色 {username} 创建成功！欢迎来到游戏世界。"
            )
        else:
            # 验证密码
            if player.password != password:
                return None, None, "密码错误。"
            else:
                # 准备响应数据
                response_data = self._create_login_response(
                    player, 
                    f"欢迎回来，{username}！"
                )
            player.is_online = True

        return player, response_data, None

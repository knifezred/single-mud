from typing import Dict, Optional, Tuple
import jwt
from datetime import datetime, timedelta
from models.player import Player
from managers.player_manager import PlayerManager
from config import cfg
import logging

class AuthService:
    def __init__(self, player_manager: PlayerManager):
        self.player_manager = player_manager
        self.logger = logging.getLogger(__name__)

    def register_player(self, player_id: str, name: str, password: str) -> bool:
        """注册新玩家账号"""
        if self.player_manager.get_player(
            player_id
        ) or self.player_manager.get_player_by_name(name):
            return False
        player = Player(player_id, name, password)
        self.player_manager.add_player(player)
        return True

    def login_player(self, player_id: str, password: str) -> bool:
        """验证玩家登录凭据"""
        player = self.player_manager.get_player(player_id)
        if not player or player.password != password:
            return False
        player.is_online = True
        return True

    def logout_player(self, player_id: str) -> bool:
        """玩家登出"""
        player = self.player_manager.get_player(player_id)
        if not player or not player.is_online:
            return False
        player.is_online = False
        return True
    
    def _create_login_response(self, player: Player, message: str) -> Dict:
        """生成登录响应数据"""
        return {
            "type": "login",
            "message": message,
            "data": {
                "player": player.to_dict(),
                "token": self.generate_jwt_token(player.player_id),
            },
        }

    def generate_jwt_token(self, player_id: str) -> str:
        """生成玩家JWT令牌"""
        expiration_hours = cfg.auth.JWT_EXPIRATION_HOURS
        secret_key = cfg.auth.JWT_SECRET_KEY
        algorithm = cfg.auth.JWT_ALGORITHM
        
        expiration = datetime.now() + timedelta(hours=expiration_hours)
        
        payload = {
            "player_id": player_id,
            "exp": expiration,
            "iat": datetime.now(),  # 签发时间
        }

        # 生成JWT token
        token = jwt.encode(payload, secret_key, algorithm=algorithm)

        return token

    def verify_jwt_token(self, token: str) -> Optional[str]:
        """验证JWT令牌并提取玩家ID"""
        try:
            secret_key = cfg.auth.JWT_SECRET_KEY
            algorithm = cfg.auth.JWT_ALGORITHM
            payload = jwt.decode(token, secret_key, algorithms=[algorithm])
            self.logger.info(f"JWT 有效载荷: {payload}")
            return payload.get("player_id")
        except jwt.ExpiredSignatureError:
            return None
        except jwt.InvalidTokenError:
            return None

    def authenticate_player(
        self, username: str, password: str
    ) -> [Optional[Player], Optional[Dict], Optional[str]]:
        """玩家身份验证与角色创建"""
        if not username or not password:
            return None, None, "用户名和密码不能为空。"
            
        player = self.player_manager.get_player_by_name(username)

        if not player:
            player = self.player_manager.add_player_by_credentials(username, password)
            player.is_online = True
            player.current_room_id = "village_entrance"
            
            response_data = self._create_login_response(
                player, 
                f"角色 {username} 创建成功！欢迎来到游戏世界。"
            )
        else:
            # 验证现有玩家
            if player.password != password:
                return None, None, "密码错误。"
                
            response_data = self._create_login_response(
                player, 
                f"欢迎回来，{username}！"
            )
            player.is_online = True

        return player, response_data, None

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
            
            # 先不验证过期时间，仅解码来查看内容
            payload_unverified = jwt.decode(token, options={"verify_signature": False})
            self.logger.debug(f"JWT 未验证载荷: {payload_unverified}")
            
            # 检查过期时间
            if "exp" in payload_unverified:
                exp_timestamp = payload_unverified["exp"]
                exp_time = datetime.fromtimestamp(exp_timestamp)
                now = datetime.now()
                time_left = exp_time - now
                self.logger.debug(f"Token过期时间: {exp_time}, 当前时间: {now}, 剩余时间: {time_left}")
                
                if now > exp_time:
                    self.logger.warning(f"Token已过期，过期时间: {exp_time}")
            
            # 正式验证token，忽略iat检查以避免时间同步问题
            payload = jwt.decode(
                token, 
                secret_key, 
                algorithms=[algorithm],
                options={
                    'verify_iat': False,  # 忽略签发时间验证
                    'verify_exp': True    # 但仍然验证过期时间
                }
            )
            self.logger.debug(f"JWT 验证成功，玩家ID: {payload.get('player_id')}")
            return payload.get("player_id")
        except jwt.ExpiredSignatureError:
            self.logger.warning("Token已过期")
            return None
        except jwt.InvalidTokenError as e:
            self.logger.warning(f"Token验证错误: {str(e)}")
            return None
        except Exception as e:
            self.logger.error(f"Token验证过程发生异常: {str(e)}")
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

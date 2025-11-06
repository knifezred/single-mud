from typing import Dict, Optional, Tuple
from core.player import Player, PlayerManager
from core.world import World

class AuthService:
    def __init__(self, player_manager: PlayerManager, world=None):
        self.player_manager = player_manager
        self.world = world
    
    def register_player(self, player_id: str, name: str, password: str) -> bool:
        """注册玩家"""
        if self.player_manager.get_player(player_id) or self.player_manager.get_player_by_name(name):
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
    
    def handle_player_login(self, username: str, password: str, connection_id: str) -> Tuple[Optional[str], Optional[Dict], Optional[str]]:
        """处理玩家登录/注册的完整流程
        
        Args:
            username: 用户名
            password: 密码
            connection_id: 连接ID
            
        Returns:
            Tuple[player_id, response_data, error_message]
            如果成功，player_id为玩家ID，response_data包含消息和房间描述，error_message为None
            如果失败，player_id为None，response_data为None，error_message为错误信息
        """
        # 验证输入
        if not username or not password:
            return None, None, "用户名和密码不能为空。"
        
        # 检查玩家是否已存在
        player = self.player_manager.get_player_by_name(username)
        
        if not player:
            # 创建新玩家（使用兼容方法）
            player = self.player_manager.add_player_by_credentials(username, password)
            player.connection_id = connection_id
            player.is_online = True
            
            # 设置起始位置
            player.current_room_id = "room_start"
            
            # 准备响应数据
            response_data = {"message": f"角色 {username} 创建成功！欢迎来到游戏世界。"}
        else:
            # 验证密码
            if player.password != password:
                return None, None, "密码错误。"
            
            # 更新连接ID和在线状态
            player.connection_id = connection_id
            player.is_online = True
            
            # 准备响应数据
            response_data = {"message": f"欢迎回来，{username}！"}
        
        # 如果有world实例，获取房间描述
        if self.world and player.current_room_id:
            room_description = self.world.get_room_description(player.current_room_id)
            if room_description:
                response_data["room_description"] = room_description
        
        return player.player_id, response_data, None
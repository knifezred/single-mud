"""
玩家类模块
管理玩家的属性、技能、状态和行为
"""
from typing import Dict, List, Optional
import json
import config as cfg


class Player:
    def __init__(self, player_id: str, name: str, password: str = None):
        # 基本信息
        self.player_id = player_id
        self.name = name
        self.password = password
        self.is_online = True
        
        # 核心属性
        self.health = cfg.DEFAULT_PLAYER_HEALTH
        self.max_health = cfg.DEFAULT_PLAYER_HEALTH
        self.mana = cfg.DEFAULT_PLAYER_MANA
        self.max_mana = cfg.DEFAULT_PLAYER_MANA
        self.attack = cfg.DEFAULT_PLAYER_ATTACK
        self.defense = cfg.DEFAULT_PLAYER_DEFENSE
        self.level = 1
        self.experience = 0
        self.experience_to_next_level = 100
        
        # 状态信息
        self.current_room_id: Optional[str] = None
        self.status_effects: Dict[str, Dict] = {}  # {效果名称: {持续时间, 参数}}
        self.skills: Dict[str, int] = {}  # {技能名称: 等级}
        
        # 战斗相关
        self.is_in_combat = False
        self.combat_target: Optional[str] = None
        
        # 背包（暂时使用简单的物品ID列表，后续会引用Bag类）
        self.bag: List[str] = []  # 物品ID列表
        
        # WebSocket连接（暂时为None，连接建立后设置）
        self.connection = None
    
    def take_damage(self, amount: int) -> int:
        """受到伤害"""
        # 计算实际伤害（防御减免）
        actual_damage = max(1, amount - self.defense // 2)
        self.health = max(0, self.health - actual_damage)
        
        # 检查是否死亡
        if self.health == 0:
            self.die()
            
        return actual_damage
    
    def heal(self, amount: int) -> int:
        """恢复生命值"""
        previous_health = self.health
        self.health = min(self.max_health, self.health + amount)
        return self.health - previous_health
    
    def use_mana(self, amount: int) -> bool:
        """使用魔法值"""
        if self.mana >= amount:
            self.mana -= amount
            return True
        return False
    
    def regen_mana(self, amount: int) -> int:
        """恢复魔法值"""
        previous_mana = self.mana
        self.mana = min(self.max_mana, self.mana + amount)
        return self.mana - previous_mana
    
    def gain_experience(self, amount: int) -> bool:
        """获得经验值，返回是否升级"""
        self.experience += amount
        leveled_up = False
        
        while self.experience >= self.experience_to_next_level:
            self.level_up()
            leveled_up = True
        
        return leveled_up
    
    def level_up(self):
        """升级处理"""
        self.level += 1
        self.experience -= self.experience_to_next_level
        
        # 更新属性
        self.max_health += 20
        self.health = self.max_health
        self.max_mana += 10
        self.mana = self.max_mana
        self.attack += 2
        self.defense += 1
        
        # 更新升级所需经验
        self.experience_to_next_level = int(self.experience_to_next_level * 1.5)
    
    def die(self):
        """玩家死亡处理"""
        self.is_in_combat = False
        self.combat_target = None
        # 可以添加死亡惩罚逻辑
    
    def respawn(self):
        """玩家复活"""
        self.health = self.max_health // 2  # 复活时恢复一半生命值
        self.mana = self.max_mana // 2
        # 可以实现复活在特定位置的逻辑
    
    def add_item_to_bag(self, item_id: str) -> bool:
        """添加物品到背包"""
        if len(self.bag) < cfg.MAX_BAG_SIZE:
            self.bag.append(item_id)
            return True
        return False
    
    def remove_item_from_bag(self, item_id: str) -> bool:
        """从背包移除物品"""
        if item_id in self.bag:
            self.bag.remove(item_id)
            return True
        return False
    
    def add_status_effect(self, effect_name: str, duration: int, params: Dict = None):
        """添加状态效果"""
        if params is None:
            params = {}
        self.status_effects[effect_name] = {
            "duration": duration,
            "params": params
        }
    
    def remove_status_effect(self, effect_name: str):
        """移除状态效果"""
        if effect_name in self.status_effects:
            del self.status_effects[effect_name]
    
    def update_status_effects(self):
        """更新状态效果持续时间"""
        to_remove = []
        for effect_name, effect_data in self.status_effects.items():
            effect_data["duration"] -= 1
            if effect_data["duration"] <= 0:
                to_remove.append(effect_name)
        
        # 移除过期效果
        for effect_name in to_remove:
            self.remove_status_effect(effect_name)
    
    def to_dict(self) -> Dict:
        """转换为字典格式，用于存档"""
        return {
            "player_id": self.player_id,
            "name": self.name,
            "level": self.level,
            "experience": self.experience,
            "experience_to_next_level": self.experience_to_next_level,
            "health": self.health,
            "max_health": self.max_health,
            "mana": self.mana,
            "max_mana": self.max_mana,
            "attack": self.attack,
            "defense": self.defense,
            "current_room_id": self.current_room_id,
            "bag": self.bag,
            "skills": self.skills,
            "status_effects": self.status_effects
        }
    
    @classmethod
    def from_dict(cls, player_data: Dict, player_id: str) -> 'Player':
        """从字典创建玩家对象，用于读档"""
        player = cls(player_id, player_data["name"])
        player.level = player_data["level"]
        player.experience = player_data["experience"]
        player.experience_to_next_level = player_data["experience_to_next_level"]
        player.health = player_data["health"]
        player.max_health = player_data["max_health"]
        player.mana = player_data["mana"]
        player.max_mana = player_data["max_mana"]
        player.attack = player_data["attack"]
        player.defense = player_data["defense"]
        player.current_room_id = player_data["current_room_id"]
        player.bag = player_data["bag"]
        player.skills = player_data["skills"]
        player.status_effects = player_data["status_effects"]
        return player
    
    def send_message(self, message: str):
        """发送消息给玩家（通过WebSocket）"""
        if self.connection and self.is_online:
            try:
                # 这里将在WebSocket模块中实现具体的发送逻辑
                pass
            except Exception as e:
                print(f"发送消息给玩家 {self.name} 失败: {e}")


# 玩家管理器类
class PlayerManager:
    def __init__(self):
        self.players: Dict[str, Player] = {}
        self.message_callback = None  # 消息回调函数，将在WebSocketServer中设置
    
    def add_player(self, player: Player):
        """添加玩家"""
        self.players[player.player_id] = player
        return player
    
    def add_player_by_credentials(self, username: str, password: str):
        """通过用户名和密码添加玩家（兼容旧接口）"""
        player = Player(player_id=username, name=username, password=password)
        return self.add_player(player)
    
    def remove_player(self, player_id: str) -> bool:
        """移除玩家"""
        if player_id in self.players:
            del self.players[player_id]
            return True
        return False

    def get_players(self) -> List[Player]:
        """获取所有玩家"""
        return list(self.players.values())
    
    def get_player(self, player_id: str) -> Optional[Player]:
        """获取玩家"""
        return self.players.get(player_id)
    
    def get_player_by_name(self, name: str) -> Optional[Player]:
        """通过名称获取玩家"""
        for player in self.players.values():
            if player.name == name:
                return player
        return None
    
    def get_online_players(self) -> List[Player]:
        """获取所有在线玩家"""
        return [player for player in self.players.values() if player.is_online]
    
    def broadcast_message(self, message: str, exclude_player_id: Optional[str] = None):
        """广播消息给所有玩家"""
        for player_id, player in self.players.items():
            if player_id != exclude_player_id and player.is_online:
                player.send_message(message)
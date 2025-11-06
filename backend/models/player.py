
import json
from typing import Dict, List, Optional, Callable
from core.events import publish_event, EVENTS
from config import cfg


class Player:
    """玩家类"""
    def __init__(self, player_id: str, name: str, password: str = None,
                 initial_experience: int = 0,
                 message_callback: Callable = None):
        # 从全局配置获取默认属性值
        default_health = getattr(cfg.player, "DEFAULT_HEALTH", 100)
        default_mana = getattr(cfg.player, "DEFAULT_MANA", 50)
        default_attack = getattr(cfg.player, "DEFAULT_ATTACK", 10)
        default_defense = getattr(cfg.player, "DEFAULT_DEFENSE", 5)
        # 基本信息
        self.player_id = player_id
        self.name = name
        self.password = password
        self.is_online = True
        self.message_callback = message_callback

        # 核心属性 - 使用传入的默认值而非硬编码配置
        self.health = default_health
        self.max_health = default_health
        self.mana = default_mana
        self.max_mana = default_mana
        self.attack = default_attack
        self.defense = default_defense
        self.level = 1
        self.experience = initial_experience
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

    def take_damage(self, amount: int, source=None) -> int:
        """受到伤害"""
        # 计算实际伤害（防御减免）
        actual_damage = max(1, amount - self.defense // 2)
        self.health = max(0, self.health - actual_damage)

        # 发布伤害事件
        publish_event(EVENTS['player:damage'], 
                     player_id=self.player_id, 
                     amount=actual_damage,
                     source=source)

        # 检查是否死亡
        if self.health == 0:
            self.die(source=source)

        return actual_damage

    def heal(self, amount: int, source=None) -> int:
        """恢复生命值"""
        previous_health = self.health
        self.health = min(self.max_health, self.health + amount)
        actual_heal = self.health - previous_health
        
        # 发布治疗事件
        if actual_heal > 0:
            publish_event(EVENTS['player:heal'], 
                         player_id=self.player_id, 
                         amount=actual_heal,
                         source=source)
        
        return actual_heal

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
        
        # 发布升级事件
        publish_event(EVENTS['player:level_up'], 
                     player_id=self.player_id, 
                     new_level=self.level,
                     max_health=self.max_health,
                     max_mana=self.max_mana,
                     attack=self.attack,
                     defense=self.defense)

    def die(self, source=None):
        """玩家死亡处理"""
        self.is_in_combat = False
        self.combat_target = None
        
        # 发布死亡事件
        publish_event(EVENTS['player:die'], 
                     player_id=self.player_id,
                     source=source)
        
        # 可以添加死亡惩罚逻辑

    def respawn(self, room_id=None):
        """玩家复活"""
        self.health = self.max_health // 2  # 复活时恢复一半生命值
        self.mana = self.max_mana // 2
        
        # 如果提供了新的房间ID，则移动玩家
        if room_id:
            self.current_room_id = room_id
        
        # 发布复活事件
        publish_event(EVENTS['player:respawn'], 
                     player_id=self.player_id,
                     room_id=self.current_room_id)
        
        # 可以实现复活在特定位置的逻辑

    def add_item_to_bag(self, item_id: str) -> bool:
        max_bag_size = getattr(cfg.player, "MAX_BAG_SIZE", 20)
        """添加物品到背包"""
        if len(self.bag) < max_bag_size:
            self.bag.append(item_id)
            # 发布拾取物品事件
            publish_event(EVENTS['item:pickup'], 
                         player_id=self.player_id,
                         item_id=item_id)
            return True
        return False

    def remove_item_from_bag(self, item_id: str) -> bool:
        """从背包移除物品"""
        if item_id in self.bag:
            self.bag.remove(item_id)
            # 发布丢弃物品事件
            publish_event(EVENTS['item:drop'], 
                         player_id=self.player_id,
                         item_id=item_id)
            return True
        return False

    def add_status_effect(self, effect_name: str, duration: int, params: Dict = None):
        """添加状态效果"""
        if params is None:
            params = {}
        self.status_effects[effect_name] = {"duration": duration, "params": params}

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
            "status_effects": self.status_effects,
        }

    @classmethod
    def from_dict(cls, player_data: Dict, player_id: str, message_callback: Callable = None) -> "Player":
        """从字典创建玩家对象，用于读档"""
        player = cls(player_id, player_data["name"], message_callback=message_callback)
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
        """发送消息给玩家（通过回调或事件系统）"""
        if not self.is_online:
            return
            
        try:
            # 优先使用回调函数
            if self.message_callback:
                self.message_callback(self.player_id, message)
            else:
                # 回退到事件系统
                publish_event('message:send', 
                             player_id=self.player_id,
                             message=message)
        except Exception as e:
            print(f"发送消息给玩家 {self.name} 失败: {e}")
    
    def set_message_callback(self, callback: Callable):
        """设置消息发送回调函数"""
        self.message_callback = callback
    
    def move_to_room(self, room_id: str):
        """移动到指定房间"""
        old_room_id = self.current_room_id
        self.current_room_id = room_id
        
        # 发布离开旧房间事件
        if old_room_id:
            publish_event(EVENTS['room:exit'], 
                         player_id=self.player_id,
                         room_id=old_room_id)
        
        # 发布进入新房间事件
        publish_event(EVENTS['room:enter'], 
                     player_id=self.player_id,
                     room_id=room_id)
        
        # 发布玩家移动事件
        publish_event(EVENTS['player:move'], 
                     player_id=self.player_id,
                     from_room=old_room_id,
                     to_room=room_id)

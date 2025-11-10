
import json
import time
from typing import Dict, List, Optional, Any
from core.events import publish_event, EVENTS
from config import cfg
import logging

# 尝试导入存档管理器
_HAS_ARCHIVE_MANAGER = False
try:
    from managers.archive_manager import get_archive_manager
    _HAS_ARCHIVE_MANAGER = True
except ImportError:
    pass


class Player:
    """玩家类"""
    def __init__(self, player_id: str, name: str, password: str = None,
                 initial_experience: int = 0):
        self.logger = logging.getLogger("Player")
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

        # 核心属性 - 使用传入的默认值而非硬编码配置
        self.health = default_health
        self.max_health = default_health
        self.mana = default_mana
        self.max_mana = default_mana
        self.attack = default_attack
        self.defense = default_defense
        self.level = 1
        self.experience = initial_experience
        self.experience_to_next_level = getattr(cfg.player, "EXP_TO_NEXT_LEVEL", 100)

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
        
        # 存档相关标记
        self.last_save_time = 0
        self.unsaved_changes = False

    def take_damage(self, amount: int, source=None) -> int:
        """处理玩家受伤"""
        # 计算实际伤害（防御减免）
        actual_damage = max(1, amount - self.defense // 2)
        self.health = max(0, self.health - actual_damage)
        self.unsaved_changes = True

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
        """恢复玩家生命值"""
        previous_health = self.health
        self.health = min(self.max_health, self.health + amount)
        actual_heal = self.health - previous_health
        self.unsaved_changes = True
        
        # 发布治疗事件
        if actual_heal > 0:
            publish_event(EVENTS['player:heal'], 
                         player_id=self.player_id, 
                         amount=actual_heal,
                         source=source)
        
        return actual_heal

    def use_mana(self, amount: int) -> bool:
        """消耗魔法值"""
        if self.mana >= amount:
            self.mana -= amount
            self.unsaved_changes = True
            return True
        return False

    def regen_mana(self, amount: int) -> int:
        """恢复玩家魔法值"""
        previous_mana = self.mana
        self.mana = min(self.max_mana, self.mana + amount)
        self.unsaved_changes = True
        return self.mana - previous_mana

    def gain_experience(self, amount: int) -> bool:
        """增加经验值并检查升级"""
        self.experience += amount
        self.unsaved_changes = True
        leveled_up = False

        while self.experience >= self.experience_to_next_level:
            self.level_up()
            leveled_up = True

        return leveled_up

    def level_up(self):
        """执行玩家升级"""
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
        
        # 标记需要保存
        self.unsaved_changes = True
        
        # 发布升级事件
        publish_event(EVENTS['player:level_up'], 
                     player_id=self.player_id, 
                     new_level=self.level,
                     max_health=self.max_health,
                     max_mana=self.max_mana,
                     attack=self.attack,
                     defense=self.defense)

    def die(self, source=None):
        """处理玩家死亡"""
        self.is_in_combat = False
        self.combat_target = None
        
        # 发布死亡事件
        publish_event(EVENTS['player:die'], 
                     player_id=self.player_id,
                     source=source)
        
        # 可以添加死亡惩罚逻辑

    def respawn(self, room_id=None):
        """复活玩家"""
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
        """添加物品到背包"""
        max_bag_size = getattr(cfg.player, "MAX_BAG_SIZE", 20)
        if len(self.bag) < max_bag_size:
            self.bag.append(item_id)
            self.unsaved_changes = True
            # 发布拾取物品事件
            publish_event(EVENTS['item:pickup'], 
                         player_id=self.player_id,
                         item_id=item_id)
            return True
        return False

    def remove_item_from_bag(self, item_id: str) -> bool:
        """从背包中移除物品"""
        if item_id in self.bag:
            self.bag.remove(item_id)
            self.unsaved_changes = True
            # 发布丢弃物品事件
            publish_event(EVENTS['item:drop'], 
                         player_id=self.player_id,
                         item_id=item_id)
            return True
        return False

    def add_status_effect(self, effect_name: str, duration: int, params: Dict = None):
        """添加状态效果到玩家"""
        if params is None:
            params = {}
        self.status_effects[effect_name] = {"duration": duration, "params": params}
        self.unsaved_changes = True

    def remove_status_effect(self, effect_name: str):
        """移除玩家的状态效果"""
        if effect_name in self.status_effects:
            del self.status_effects[effect_name]
            self.unsaved_changes = True

    def update_status_effects(self):
        """更新所有状态效果的持续时间"""
        to_remove = []
        has_changes = False
        for effect_name, effect_data in self.status_effects.items():
            if effect_data["duration"] > 0:
                effect_data["duration"] -= 1
                has_changes = True
            if effect_data["duration"] <= 0:
                to_remove.append(effect_name)

        # 移除过期效果
        for effect_name in to_remove:
            self.remove_status_effect(effect_name)
            has_changes = True
            
        if has_changes:
            self.unsaved_changes = True

    def to_dict(self) -> Dict[str, Any]:
        """将玩家数据序列化为字典，适用于持久化存储"""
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
            "is_in_combat": self.is_in_combat,
            "combat_target": self.combat_target,
            "last_save_time": self.last_save_time,
            "version": "1.0"  # 数据版本，用于未来兼容性
        }

    @classmethod
    def from_dict(cls, player_data: Dict[str, Any], player_id: str) -> "Player":
        """从字典数据创建玩家对象，支持从持久化存储加载"""
        # 创建基础玩家对象
        player = cls(player_id, player_data["name"])
        
        # 核心属性
        player.level = player_data.get("level", 1)
        player.experience = player_data.get("experience", 0)
        player.experience_to_next_level = player_data.get("experience_to_next_level", 100)
        player.health = player_data.get("health", player.max_health)
        player.max_health = player_data.get("max_health", player.max_health)
        player.mana = player_data.get("mana", player.max_mana)
        player.max_mana = player_data.get("max_mana", player.max_mana)
        player.attack = player_data.get("attack", player.attack)
        player.defense = player_data.get("defense", player.defense)
        
        # 状态信息
        player.current_room_id = player_data.get("current_room_id", None)
        player.bag = player_data.get("bag", [])
        player.skills = player_data.get("skills", {})
        player.status_effects = player_data.get("status_effects", {})
        
        # 战斗相关
        player.is_in_combat = player_data.get("is_in_combat", False)
        player.combat_target = player_data.get("combat_target", None)
        
        # 存档相关
        player.last_save_time = player_data.get("last_save_time", 0)
        player.unsaved_changes = False  # 加载后标记为已保存
        
        # 设置为离线状态，等待连接时更新
        player.is_online = False
        
        return player

    def send_message(self, message: str):
        """发送消息给玩家"""
        if not self.is_online:
            return
            
        try:
            publish_event(EVENTS['player:message'], 
                         player_id=self.player_id,
                         message=message)
        except Exception as e:
            self.logger.error(f"发送消息失败: {e}")
    
    def save(self) -> bool:
        """直接保存玩家数据到存档系统
        
        这是一个便捷方法，允许玩家对象直接调用存档功能
        
        Returns:
            bool: 是否保存成功
        """
        if not _HAS_ARCHIVE_MANAGER:
            return False
        
        try:
            archive_manager = get_archive_manager()
            if not archive_manager:
                return False
            
            # 创建玩家存档数据
            player_save_data = {
                "type": "player",
                "version": "1.0",
                "timestamp": time.time(),
                "player_data": self.to_dict()
            }
            
            # 使用玩家ID作为存档名称
            save_name = f"player_{self.player_id[:8]}"
            
            # 保存到存档系统
            save_info = archive_manager.save_game(player_save_data, save_name)
            
            if save_info:
                # 更新保存时间和状态
                self.last_save_time = time.time()
                self.unsaved_changes = False
                return True
                
        except Exception as e:
            self.logger.error(f"玩家 {self.player_id} 保存失败: {e}")
            
        return False
    
    def move_to_room(self, room_id: str):
        """移动玩家到指定房间"""
        old_room_id = self.current_room_id
        self.current_room_id = room_id
        self.unsaved_changes = True
        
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

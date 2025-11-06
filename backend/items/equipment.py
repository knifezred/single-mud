"""
装备类模块
定义可装备物品（武器、防具等）
"""
from enum import Enum
from typing import Dict, List, Optional, Any
from items.item import Item, EquipmentType
import config


class EquipmentSlot(Enum):
    """装备槽位枚举"""
    HEAD = "head"           # 头部
    CHEST = "chest"         # 胸部
    HANDS = "hands"         # 手部
    LEGS = "legs"           # 腿部
    FEET = "feet"           # 脚部
    MAIN_HAND = "main_hand" # 主手
    OFF_HAND = "off_hand"   # 副手
    RING = "ring"           # 戒指（可以有多个）
    NECK = "neck"           # 颈部


class Equipment(Item):
    """装备基类"""
    
    def __init__(self, 
                 slot: Optional[EquipmentSlot] = None,
                 stats: Optional[Dict[str, int]] = None,
                 requirements: Optional[Dict[str, int]] = None,
                 **kwargs):
        super().__init__(item_type=EquipmentType(), **kwargs)
        
        self.slot = slot
        # 装备属性加成
        self.stats = stats or {}
        # 使用配置中的默认需求
        self.requirements = requirements or getattr(config, 'DEFAULT_EQUIPMENT_REQUIREMENTS', {})
        
        # 装备状态
        self.is_equipped = False
        # 装备等级要求
        self.required_level = self.requirements.get('level', 1)
        
    def use(self, user) -> bool:
        """使用装备（装备/卸下）"""
        # 检查玩家等级要求
        if hasattr(user, 'level') and user.level < self.required_level:
            if hasattr(user, 'send_message'):
                user.send_message(f"你需要达到{self.required_level}级才能装备{item.name}。")
            return False
        
        # 检查其他需求
        for stat, value in self.requirements.items():
            if stat != 'level' and hasattr(user, stat) and getattr(user, stat) < value:
                if hasattr(user, 'send_message'):
                    user.send_message(f"你的{stat}不足以装备{item.name}。需要{value}点。")
                return False
        
        # 如果已装备，则卸下
        if self.is_equipped:
            return self.unequip(user)
        
        # 否则装备
        return self.equip(user)
    
    def can_equip(self, user) -> bool:
        """检查是否可以装备"""
        # 检查等级要求
        if hasattr(user, 'level') and user.level < self.required_level:
            return False
        
        # 检查其他需求
        for stat, value in self.requirements.items():
            if stat != 'level' and hasattr(user, stat) and getattr(user, stat) < value:
                return False
        
        # 检查装备槽是否被占用
        if self.slot and hasattr(user, 'equipment'):
            # 对于戒指等可以有多个的槽位，需要特殊处理
            if self.slot == EquipmentSlot.RING:
                # 计算已装备的戒指数量
                ring_count = sum(1 for item in user.equipment.values() 
                               if item and isinstance(item, Equipment) and 
                               item.slot == EquipmentSlot.RING)
                max_rings = getattr(config, 'MAX_RINGS', 2)
                return ring_count < max_rings
            else:
                # 其他槽位只能装备一个
                return user.equipment.get(self.slot.value) is None
        
        return True
    
    def equip(self, user) -> bool:
        """装备物品"""
        if not self.can_equip(user):
            return False
        
        # 检查是否有装备管理器
        if not hasattr(user, 'equipment'):
            user.equipment = {}
        
        # 对于可装备多个的槽位，使用列表存储
        if self.slot == EquipmentSlot.RING:
            if self.slot.value not in user.equipment:
                user.equipment[self.slot.value] = []
            user.equipment[self.slot.value].append(self)
        else:
            # 保存原装备（如果有）
            old_equipment = user.equipment.get(self.slot.value)
            if old_equipment:
                old_equipment.unequip(user)
            
            # 装备新物品
            user.equipment[self.slot.value] = self
        
        # 更新状态
        self.is_equipped = True
        
        # 应用属性加成
        self.apply_stats(user)
        
        # 通知用户
        if hasattr(user, 'send_message'):
            user.send_message(f"你装备了{self.name}。")
        
        return True
    
    def unequip(self, user) -> bool:
        """卸下装备"""
        if not self.is_equipped or not hasattr(user, 'equipment'):
            return False
        
        # 移除属性加成
        self.remove_stats(user)
        
        # 从装备栏移除
        if self.slot == EquipmentSlot.RING:
            if self.slot.value in user.equipment and self in user.equipment[self.slot.value]:
                user.equipment[self.slot.value].remove(self)
                # 如果戒指列表为空，删除该键
                if not user.equipment[self.slot.value]:
                    del user.equipment[self.slot.value]
        else:
            if self.slot.value in user.equipment and user.equipment[self.slot.value] == self:
                del user.equipment[self.slot.value]
        
        # 更新状态
        self.is_equipped = False
        
        # 通知用户
        if hasattr(user, 'send_message'):
            user.send_message(f"你卸下了{self.name}。")
        
        return True
    
    def apply_stats(self, user) -> None:
        """应用装备属性加成"""
        for stat, value in self.stats.items():
            if hasattr(user, stat):
                # 保存原始值以便稍后移除加成
                if not hasattr(self, '_applied_stats'):
                    self._applied_stats = {}
                
                # 保存原始属性值（如果还没有保存）
                if stat not in self._applied_stats:
                    self._applied_stats[stat] = getattr(user, stat)
                
                # 应用加成
                setattr(user, stat, getattr(user, stat) + value)
    
    def remove_stats(self, user) -> None:
        """移除装备属性加成"""
        if hasattr(self, '_applied_stats'):
            for stat, original_value in self._applied_stats.items():
                if hasattr(user, stat):
                    setattr(user, stat, original_value)
            
            # 清理已应用的属性记录
            delattr(self, '_applied_stats')
    
    def get_full_description(self) -> str:
        """获取装备的完整描述，包括属性和需求"""
        description = super().get_full_description()
        
        # 添加装备槽位信息
        if self.slot:
            description += f"装备槽位: {self.slot.value}\n"
        
        # 添加属性加成信息
        if self.stats:
            description += "属性加成: "
            stat_descriptions = []
            for stat, value in self.stats.items():
                if value > 0:
                    stat_descriptions.append(f"{stat} +{value}")
                else:
                    stat_descriptions.append(f"{stat} {value}")
            description += ", ".join(stat_descriptions) + "\n"
        
        # 添加需求信息
        if self.requirements:
            description += "需求: "
            req_descriptions = []
            for req, value in self.requirements.items():
                req_descriptions.append(f"{req}: {value}")
            description += ", ".join(req_descriptions) + "\n"
        
        # 添加装备状态
        if self.is_equipped:
            description += "✅ 已装备\n"
        
        return description
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式，用于存档"""
        data = super().to_dict()
        data.update({
            "slot": self.slot.value if self.slot else None,
            "stats": self.stats,
            "requirements": self.requirements,
            "is_equipped": self.is_equipped,
            "required_level": self.required_level
        })
        return data
    
    @classmethod
    def from_dict(cls, item_data: Dict[str, Any]) -> 'Equipment':
        """从字典创建装备对象，用于读档"""
        # 处理装备槽位
        slot = None
        if item_data.get("slot"):
            try:
                slot = EquipmentSlot(item_data["slot"])
            except ValueError:
                pass
        
        # 创建装备实例
        equipment = cls(
            slot=slot,
            stats=item_data["stats"],
            requirements=item_data["requirements"]
        )
        
        # 设置继承的属性
        equipment.item_id = item_data["item_id"]
        equipment.name = item_data["name"]
        equipment.description = item_data["description"]
        equipment.value = item_data["value"]
        equipment.weight = item_data["weight"]
        equipment.properties = item_data["properties"]
        equipment.max_stack = item_data["max_stack"]
        equipment.current_stack = item_data["current_stack"]
        equipment.is_identified = item_data["is_identified"]
        equipment.is_cursed = item_data["is_cursed"]
        equipment.is_equipped = item_data["is_equipped"]
        equipment.required_level = item_data["required_level"]
        
        return equipment


class Weapon(Equipment):
    """武器类"""
    
    def __init__(self, 
                 damage_range: tuple = (1, 5),
                 weapon_type: str = "melee",  # melee, ranged, magic
                 attack_speed: float = 1.0,
                 **kwargs):
        # 武器默认装备在主手
        if 'slot' not in kwargs:
            kwargs['slot'] = EquipmentSlot.MAIN_HAND
        
        super().__init__(**kwargs)
        
        # 使用配置中的默认伤害范围或传入的值
        default_damage = getattr(config, 'DEFAULT_WEAPON_DAMAGE', (1, 5))
        self.damage_range = damage_range or default_damage
        
        self.weapon_type = weapon_type
        self.attack_speed = attack_speed
        
        # 将伤害范围添加到属性中
        self.properties['damage'] = f"{damage_range[0]}-{damage_range[1]}"
        self.properties['weapon_type'] = weapon_type
        self.properties['attack_speed'] = attack_speed
    
    def get_damage(self) -> int:
        """获取武器伤害值（这里简化处理，实际应该考虑暴击等因素）"""
        import random
        return random.randint(self.damage_range[0], self.damage_range[1])
    
    def get_full_description(self) -> str:
        """获取武器的完整描述"""
        description = super().get_full_description()
        description += f"伤害: {self.damage_range[0]}-{self.damage_range[1]}\n"
        description += f"武器类型: {self.weapon_type}\n"
        description += f"攻击速度: {self.attack_speed}\n"
        return description
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式，用于存档"""
        data = super().to_dict()
        data.update({
            "damage_range": self.damage_range,
            "weapon_type": self.weapon_type,
            "attack_speed": self.attack_speed
        })
        return data


class Armor(Equipment):
    """防具类"""
    
    def __init__(self, 
                 armor_value: int = 1,
                 resistance: Optional[Dict[str, int]] = None,
                 **kwargs):
        super().__init__(**kwargs)
        
        # 使用配置中的默认护甲值
        default_armor = getattr(config, 'DEFAULT_ARMOR_VALUE', 1)
        self.armor_value = armor_value or default_armor
        self.resistance = resistance or {}
        
        # 将护甲值和抗性添加到属性中
        self.properties['armor'] = armor_value
        if resistance:
            self.properties['resistance'] = resistance
        
        # 将护甲值添加到防御属性中
        if 'defense' not in self.stats:
            self.stats['defense'] = 0
        self.stats['defense'] += armor_value
    
    def get_full_description(self) -> str:
        """获取防具的完整描述"""
        description = super().get_full_description()
        description += f"护甲值: {self.armor_value}\n"
        
        if self.resistance:
            description += "抗性: "
            res_descriptions = []
            for damage_type, value in self.resistance.items():
                res_descriptions.append(f"{damage_type} {value}%")
            description += ", ".join(res_descriptions) + "\n"
        
        return description
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式，用于存档"""
        data = super().to_dict()
        data.update({
            "armor_value": self.armor_value,
            "resistance": self.resistance
        })
        return data
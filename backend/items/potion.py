"""
药水类模块
定义消耗品物品（药水、卷轴等）
"""
from enum import Enum
from typing import Dict, Optional, Any, List
from items.item import Item, ConsumableType
import config


class PotionEffectType(Enum):
    """药水效果类型枚举"""
    HEAL = "heal"                       # 治疗效果
    MANA_RESTORE = "mana_restore"       # 魔法恢复
    BUFF = "buff"                       # 增益效果
    DEBUFF = "debuff"                   # 减益效果
    POISON = "poison"                   # 中毒效果
    CURE = "cure"                       # 治愈效果
    TELEPORT = "teleport"               # 传送效果
    OTHER = "other"                     # 其他效果


class StatusEffect:
    """状态效果类"""
    
    def __init__(self, 
                 effect_id: str,
                 name: str,
                 effect_type: PotionEffectType,
                 duration: int,  # 持续时间（回合数或秒数）
                 value: Any,     # 效果值
                 is_stackable: bool = True,
                 description: str = ""):
        self.effect_id = effect_id
        self.name = name
        self.effect_type = effect_type
        self.duration = duration
        self.max_duration = duration  # 最大持续时间，用于显示
        self.value = value
        self.is_stackable = is_stackable
        self.description = description
        self.is_active = True
    
    def apply(self, target) -> bool:
        """应用效果到目标"""
        # 添加到目标的状态效果列表
        if hasattr(target, 'status_effects'):
            # 检查是否已存在相同效果
            for existing_effect in target.status_effects:
                if existing_effect.effect_id == self.effect_id:
                    if self.is_stackable:
                        # 可堆叠的效果，增加持续时间或效果强度
                        existing_effect.duration += self.duration
                        # 确保不超过最大持续时间
                        max_duration = getattr(config, 'MAX_EFFECT_DURATION', 100)
                        existing_effect.duration = min(existing_effect.duration, max_duration)
                        return True
                    else:
                        # 不可堆叠的效果，刷新持续时间
                        existing_effect.duration = self.duration
                        return True
            
            # 如果是新效果，添加到列表
            target.status_effects.append(self)
        else:
            # 如果目标没有状态效果列表，创建一个
            target.status_effects = [self]
        
        return True
    
    def update(self) -> bool:
        """更新效果持续时间，返回是否仍有效"""
        self.duration -= 1
        if self.duration <= 0:
            self.is_active = False
            return False
        return True
    
    def remove(self, target) -> bool:
        """从目标移除效果"""
        if hasattr(target, 'status_effects'):
            for i, effect in enumerate(target.status_effects):
                if effect.effect_id == self.effect_id:
                    target.status_effects.pop(i)
                    return True
        return False
    
    def get_description(self) -> str:
        """获取效果描述"""
        return f"{self.name} ({self.duration}/{self.max_duration}回合): {self.description}"
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式，用于存档"""
        return {
            "effect_id": self.effect_id,
            "name": self.name,
            "effect_type": self.effect_type.value,
            "duration": self.duration,
            "max_duration": self.max_duration,
            "value": self.value,
            "is_stackable": self.is_stackable,
            "description": self.description,
            "is_active": self.is_active
        }
    
    @classmethod
    def from_dict(cls, effect_data: Dict[str, Any]) -> 'StatusEffect':
        """从字典创建状态效果对象，用于读档"""
        effect_type = PotionEffectType(effect_data["effect_type"])
        return cls(
            effect_id=effect_data["effect_id"],
            name=effect_data["name"],
            effect_type=effect_type,
            duration=effect_data["duration"],
            max_duration=effect_data["max_duration"],
            value=effect_data["value"],
            is_stackable=effect_data["is_stackable"],
            description=effect_data["description"]
        )


class Potion(Item):
    """药水类（消耗品基类）"""
    
    def __init__(self, 
                 effect_type: PotionEffectType = PotionEffectType.HEAL,
                 effect_value: Any = 10,
                 status_effects: Optional[List[StatusEffect]] = None,
                 **kwargs):
        super().__init__(item_type=ConsumableType(), **kwargs)
        
        self.effect_type = effect_type
        self.effect_value = effect_value
        self.status_effects = status_effects or []
        
        # 消耗品默认可以堆叠
        if 'max_stack' not in kwargs:
            self.max_stack = getattr(config, 'DEFAULT_POTION_MAX_STACK', 10)
        
        # 将效果信息添加到属性中
        self.properties['effect_type'] = effect_type.value
        self.properties['effect_value'] = effect_value
    
    def use(self, user) -> bool:
        """使用药水"""
        # 应用基础效果
        if not self._apply_basic_effect(user):
            return False
        
        # 应用状态效果
        for effect in self.status_effects:
            effect.apply(user)
        
        # 消耗一个药水
        self.current_stack -= 1
        
        # 通知用户
        if hasattr(user, 'send_message'):
            user.send_message(f"你使用了{self.name}。")
            
            # 发送效果描述
            self._send_effect_description(user)
        
        return True
    
    def _apply_basic_effect(self, user) -> bool:
        """应用基础效果"""
        # 根据效果类型应用不同效果
        if self.effect_type == PotionEffectType.HEAL:
            return self._apply_heal_effect(user)
        elif self.effect_type == PotionEffectType.MANA_RESTORE:
            return self._apply_mana_restore_effect(user)
        elif self.effect_type == PotionEffectType.CURE:
            return self._apply_cure_effect(user)
        elif self.effect_type == PotionEffectType.TELEPORT:
            return self._apply_teleport_effect(user)
        
        return True  # 其他效果类型暂时返回成功
    
    def _apply_heal_effect(self, user) -> bool:
        """应用治疗效果"""
        if not hasattr(user, 'health') or not hasattr(user, 'max_health'):
            return False
        
        # 计算实际治疗量
        heal_amount = min(self.effect_value, user.max_health - user.health)
        
        # 应用治疗
        user.health += heal_amount
        
        # 确保生命值不超过最大值
        user.health = min(user.health, user.max_health)
        
        return True
    
    def _apply_mana_restore_effect(self, user) -> bool:
        """应用魔法恢复效果"""
        if not hasattr(user, 'mana') or not hasattr(user, 'max_mana'):
            return False
        
        # 计算实际恢复量
        mana_amount = min(self.effect_value, user.max_mana - user.mana)
        
        # 应用恢复
        user.mana += mana_amount
        
        # 确保魔法值不超过最大值
        user.mana = min(user.mana, user.max_mana)
        
        return True
    
    def _apply_cure_effect(self, user) -> bool:
        """应用治愈效果（解除负面状态）"""
        if not hasattr(user, 'status_effects'):
            return True
        
        # 要移除的效果
        effects_to_remove = []
        
        for effect in user.status_effects:
            # 移除负面效果
            if effect.effect_type in [PotionEffectType.POISON, PotionEffectType.DEBUFF]:
                effects_to_remove.append(effect)
        
        # 移除效果
        for effect in effects_to_remove:
            effect.remove(user)
        
        return True
    
    def _apply_teleport_effect(self, user) -> bool:
        """应用传送效果"""
        # 简单实现：随机传送
        if hasattr(user, 'current_room_id') and hasattr(user, 'world'):
            import random
            
            # 获取所有房间ID
            room_ids = list(user.world.rooms.keys())
            if room_ids:
                # 随机选择一个房间
                new_room_id = random.choice(room_ids)
                
                # 更新玩家位置
                user.current_room_id = new_room_id
                
                # 获取房间描述
                if hasattr(user.world, 'get_room_description'):
                    description = user.world.get_room_description(new_room_id, user)
                    if hasattr(user, 'send_message'):
                        user.send_message(f"你被传送到了一个新地方！\n{description}")
                
                return True
        
        return False
    
    def _send_effect_description(self, user) -> None:
        """发送效果描述给用户"""
        # 发送基础效果描述
        if self.effect_type == PotionEffectType.HEAL:
            user.send_message(f"你恢复了{self.effect_value}点生命值。")
        elif self.effect_type == PotionEffectType.MANA_RESTORE:
            user.send_message(f"你恢复了{self.effect_value}点魔法值。")
        elif self.effect_type == PotionEffectType.CURE:
            user.send_message("你感觉好多了，一些负面状态被解除了。")
        elif self.effect_type == PotionEffectType.TELEPORT:
            # 传送效果已经在应用时发送了消息
            pass
        
        # 发送状态效果描述
        for effect in self.status_effects:
            user.send_message(f"获得效果：{effect.name} - {effect.description}")
    
    def get_full_description(self) -> str:
        """获取药水的完整描述"""
        description = super().get_full_description()
        
        # 添加效果类型和值
        description += f"效果类型: {self.effect_type.value}\n"
        description += f"效果值: {self.effect_value}\n"
        
        # 添加状态效果描述
        if self.status_effects:
            description += "附加效果: "
            effect_descriptions = [effect.name for effect in self.status_effects]
            description += ", ".join(effect_descriptions) + "\n"
        
        return description
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式，用于存档"""
        data = super().to_dict()
        data.update({
            "effect_type": self.effect_type.value,
            "effect_value": self.effect_value,
            "status_effects": [effect.to_dict() for effect in self.status_effects]
        })
        return data
    
    @classmethod
    def from_dict(cls, item_data: Dict[str, Any]) -> 'Potion':
        """从字典创建药水对象，用于读档"""
        # 处理效果类型
        effect_type = PotionEffectType(item_data["effect_type"])
        
        # 处理状态效果
        status_effects = []
        for effect_data in item_data.get("status_effects", []):
            status_effects.append(StatusEffect.from_dict(effect_data))
        
        # 创建药水实例
        potion = cls(
            effect_type=effect_type,
            effect_value=item_data["effect_value"],
            status_effects=status_effects
        )
        
        # 设置继承的属性
        potion.item_id = item_data["item_id"]
        potion.name = item_data["name"]
        potion.description = item_data["description"]
        potion.value = item_data["value"]
        potion.weight = item_data["weight"]
        potion.properties = item_data["properties"]
        potion.max_stack = item_data["max_stack"]
        potion.current_stack = item_data["current_stack"]
        potion.is_identified = item_data["is_identified"]
        potion.is_cursed = item_data["is_cursed"]
        
        return potion


class HealthPotion(Potion):
    """生命药水类"""
    
    def __init__(self, heal_amount: int = 20, **kwargs):
        if 'effect_value' not in kwargs:
            kwargs['effect_value'] = heal_amount
        
        if 'effect_type' not in kwargs:
            kwargs['effect_type'] = PotionEffectType.HEAL
        
        # 默认名称和描述
        if 'name' not in kwargs:
            kwargs['name'] = f"生命药水"
        
        if 'description' not in kwargs:
            kwargs['description'] = f"恢复{heal_amount}点生命值的药水。"
        
        # 默认价值（基于治疗量）
        if 'value' not in kwargs:
            kwargs['value'] = heal_amount * 2
        
        super().__init__(**kwargs)


class ManaPotion(Potion):
    """魔法药水类"""
    
    def __init__(self, mana_amount: int = 20, **kwargs):
        if 'effect_value' not in kwargs:
            kwargs['effect_value'] = mana_amount
        
        if 'effect_type' not in kwargs:
            kwargs['effect_type'] = PotionEffectType.MANA_RESTORE
        
        # 默认名称和描述
        if 'name' not in kwargs:
            kwargs['name'] = f"魔法药水"
        
        if 'description' not in kwargs:
            kwargs['description'] = f"恢复{mana_amount}点魔法值的药水。"
        
        # 默认价值（基于恢复量）
        if 'value' not in kwargs:
            kwargs['value'] = mana_amount * 2
        
        super().__init__(**kwargs)


class HealingPotionFactory:
    """药水工厂类，用于创建不同强度的药水"""
    
    @staticmethod
    def create_minor_health_potion() -> HealthPotion:
        """创建小型生命药水"""
        heal_amount = getattr(config, 'MINOR_HEALTH_POTION_AMOUNT', 10)
        return HealthPotion(
            name="小型生命药水",
            description=f"恢复{heal_amount}点生命值的小型药水。",
            heal_amount=heal_amount,
            value=heal_amount * 2,
            weight=0.5
        )
    
    @staticmethod
    def create_medium_health_potion() -> HealthPotion:
        """创建中型生命药水"""
        heal_amount = getattr(config, 'MEDIUM_HEALTH_POTION_AMOUNT', 30)
        return HealthPotion(
            name="中型生命药水",
            description=f"恢复{heal_amount}点生命值的中型药水。",
            heal_amount=heal_amount,
            value=heal_amount * 2,
            weight=0.8
        )
    
    @staticmethod
    def create_major_health_potion() -> HealthPotion:
        """创建大型生命药水"""
        heal_amount = getattr(config, 'MAJOR_HEALTH_POTION_AMOUNT', 60)
        return HealthPotion(
            name="大型生命药水",
            description=f"恢复{heal_amount}点生命值的强效药水。",
            heal_amount=heal_amount,
            value=heal_amount * 2,
            weight=1.0
        )
    
    @staticmethod
    def create_minor_mana_potion() -> ManaPotion:
        """创建小型魔法药水"""
        mana_amount = getattr(config, 'MINOR_MANA_POTION_AMOUNT', 10)
        return ManaPotion(
            name="小型魔法药水",
            description=f"恢复{mana_amount}点魔法值的小型药水。",
            mana_amount=mana_amount,
            value=mana_amount * 2,
            weight=0.5
        )
    
    @staticmethod
    def create_medium_mana_potion() -> ManaPotion:
        """创建中型魔法药水"""
        mana_amount = getattr(config, 'MEDIUM_MANA_POTION_AMOUNT', 30)
        return ManaPotion(
            name="中型魔法药水",
            description=f"恢复{mana_amount}点魔法值的中型药水。",
            mana_amount=mana_amount,
            value=mana_amount * 2,
            weight=0.8
        )
    
    @staticmethod
    def create_major_mana_potion() -> ManaPotion:
        """创建大型魔法药水"""
        mana_amount = getattr(config, 'MAJOR_MANA_POTION_AMOUNT', 60)
        return ManaPotion(
            name="大型魔法药水",
            description=f"恢复{mana_amount}点魔法值的强效药水。",
            mana_amount=mana_amount,
            value=mana_amount * 2,
            weight=1.0
        )
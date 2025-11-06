"""
物品基础类模块
定义所有物品的基本属性和方法
"""
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any, List
import uuid
from config import cfg


class ItemType(ABC):
    """物品类型抽象基类"""
    pass


class ConsumableType(ItemType):
    """消耗品类型"""
    pass


class EquipmentType(ItemType):
    """装备类型"""
    pass


class QuestItemType(ItemType):
    """任务物品类型"""
    pass


class Item(ABC):
    """物品抽象基类"""
    
    def __init__(self, 
                 item_id: Optional[str] = None, 
                 name: str = "未命名物品",
                 description: str = "没有描述",
                 value: int = 0,
                 weight: float = 1.0,
                 item_type: Optional[ItemType] = None,
                 properties: Optional[Dict[str, Any]] = None):
        # 如果没有提供ID，生成一个新的UUID
        self.item_id = item_id or str(uuid.uuid4())
        self.name = name
        self.description = description
        self.value = value
        self.weight = weight
        self.item_type = item_type
        self.properties = properties or {}
        
        # 从配置获取默认堆叠数量
        self.max_stack = getattr(cfg.item, 'DEFAULT_MAX_STACK', 1)
        self.current_stack = 1
        
        # 物品状态
        self.is_identified = True  # 默认已鉴定
        self.is_cursed = False     # 默认未诅咒
        
    @abstractmethod
    def use(self, user) -> bool:
        """使用物品的抽象方法，必须由子类实现"""
        pass
    
    def can_stack(self, other_item: 'Item') -> bool:
        """判断物品是否可以堆叠"""
        # 同类物品可以堆叠（除了唯一物品）
        if self.__class__ != other_item.__class__:
            return False
        
        # 检查是否是唯一物品
        if self.properties.get('unique', False) or other_item.properties.get('unique', False):
            return False
        
        # 检查其他属性是否相同（可以根据需要调整）
        for key, value in self.properties.items():
            if key != 'stack_count' and other_item.properties.get(key) != value:
                return False
        
        return True
    
    def stack(self, other_item: 'Item') -> int:
        """堆叠物品，返回实际堆叠的数量"""
        if not self.can_stack(other_item):
            return 0
        
        available_space = self.max_stack - self.current_stack
        stack_amount = min(available_space, other_item.current_stack)
        
        self.current_stack += stack_amount
        other_item.current_stack -= stack_amount
        
        return stack_amount
    
    def split(self, amount: int) -> Optional['Item']:
        """拆分物品堆，返回新的物品实例"""
        if amount <= 0 or amount >= self.current_stack:
            return None
        
        # 创建一个新的物品实例
        new_item = self.__class__(
            name=self.name,
            description=self.description,
            value=self.value,
            weight=self.weight,
            item_type=self.item_type,
            properties=self.properties.copy()
        )
        
        # 设置堆叠数量
        new_item.current_stack = amount
        self.current_stack -= amount
        
        return new_item
    
    def get_full_description(self) -> str:
        """获取物品的完整描述"""
        description = f"{self.name}\n{self.description}\n"
        description += f"价值: {self.value}金币\n"
        description += f"重量: {self.weight}\n"
        
        if self.current_stack > 1:
            description += f"数量: {self.current_stack}/{self.max_stack}\n"
        
        # 添加物品属性描述
        if self.properties:
            description += "物品属性: " + ", ".join([f"{k}: {v}" for k, v in self.properties.items()]) + "\n"
        
        if self.is_cursed:
            description += "⚠️ 已诅咒\n"
        
        if not self.is_identified:
            description += "❓ 未鉴定\n"
        
        return description
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式，用于存档"""
        return {
            "item_id": self.item_id,
            "class_name": self.__class__.__name__,
            "name": self.name,
            "description": self.description,
            "value": self.value,
            "weight": self.weight,
            "item_type": self.item_type.__class__.__name__ if self.item_type else None,
            "properties": self.properties,
            "max_stack": self.max_stack,
            "current_stack": self.current_stack,
            "is_identified": self.is_identified,
            "is_cursed": self.is_cursed
        }
    
    @classmethod
    def from_dict(cls, item_data: Dict[str, Any]) -> 'Item':
        """从字典创建物品对象，用于读档"""
        # 这里需要一个注册表来根据class_name创建正确的子类实例
        # 这里简化处理，实际应该使用工厂模式或注册表
        from equipment import Equipment
        from potion import Potion
        
        item_classes = {
            "Equipment": Equipment,
            "Potion": Potion,
            "Item": Item  # 默认回退到基类
        }
        
        class_name = item_data.get("class_name", "Item")
        item_class = item_classes.get(class_name, Item)
        
        # 处理物品类型
        item_type_class = None
        if item_data.get("item_type") == "ConsumableType":
            item_type_class = ConsumableType()
        elif item_data.get("item_type") == "EquipmentType":
            item_type_class = EquipmentType()
        elif item_data.get("item_type") == "QuestItemType":
            item_type_class = QuestItemType()
        
        # 创建物品实例
        item = item_class(
            item_id=item_data["item_id"],
            name=item_data["name"],
            description=item_data["description"],
            value=item_data["value"],
            weight=item_data["weight"],
            item_type=item_type_class,
            properties=item_data["properties"]
        )
        
        # 设置其他属性
        item.max_stack = item_data["max_stack"]
        item.current_stack = item_data["current_stack"]
        item.is_identified = item_data["is_identified"]
        item.is_cursed = item_data["is_cursed"]
        
        return item


class BasicItem(Item):
    """基础物品类，不能被使用，只能交易或丢弃"""
    
    def use(self, user) -> bool:
        """基础物品不能使用"""
        if hasattr(user, 'send_message'):
            user.send_message(f"你不能使用{item.name}。")
        return False


class QuestItem(BasicItem):
    """任务物品类"""
    
    def __init__(self, quest_id: str = "", **kwargs):
        super().__init__(**kwargs)
        self.quest_id = quest_id
        self.item_type = QuestItemType()
        # 任务物品通常是唯一的且不可堆叠
        self.max_stack = 1
        self.properties['unique'] = True
        self.properties['quest_id'] = quest_id


# 物品工厂函数
def create_item(item_class, **kwargs) -> Item:
    """创建物品的工厂函数"""
    return item_class(**kwargs)
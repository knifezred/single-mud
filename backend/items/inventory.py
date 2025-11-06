"""
背包管理模块
管理物品的存储、容量限制和物品操作
"""
from typing import List, Optional, Dict, Any
from items.item import Item
import config


class Inventory:
    """背包类，管理角色的物品"""
    
    def __init__(self, 
                 owner=None,
                 capacity: int = None,
                 weight_limit: float = None):
        # 背包所有者
        self.owner = owner
        
        # 使用配置文件中的默认容量或传入的值
        default_capacity = getattr(config, 'DEFAULT_INVENTORY_CAPACITY', 20)
        self.capacity = capacity if capacity is not None else default_capacity
        
        # 使用配置文件中的默认重量限制或传入的值
        default_weight_limit = getattr(config, 'DEFAULT_INVENTORY_WEIGHT_LIMIT', 100.0)
        self.weight_limit = weight_limit if weight_limit is not None else default_weight_limit
        
        # 物品列表
        self.items: List[Item] = []
    
    def add_item(self, item: Item) -> bool:
        """添加物品到背包
        
        Args:
            item: 要添加的物品
            
        Returns:
            bool: 是否添加成功
        """
        # 检查背包容量
        if len(self) >= self.capacity:
            return False
        
        # 检查重量限制
        if self._calculate_total_weight() + item.weight > self.weight_limit:
            return False
        
        # 尝试堆叠物品
        stacked = False
        if item.max_stack > 1:
            for existing_item in self.items:
                if existing_item.can_stack(item):
                    amount = existing_item.stack(item)
                    if amount > 0:
                        stacked = True
                        # 如果物品全部堆叠，返回成功
                        if item.current_stack <= 0:
                            return True
        
        # 如果没有完全堆叠，将剩余部分添加到背包
        if item.current_stack > 0:
            # 再次检查容量
            if len(self) >= self.capacity:
                # 如果之前有部分堆叠，我们已经成功堆叠了一些，所以返回True
                return stacked
            
            # 添加物品到背包
            self.items.append(item)
            
            # 通知所有者
            self._notify_item_added(item)
        
        return True
    
    def remove_item(self, item_id: str, amount: int = 1) -> Optional[Item]:
        """从背包中移除物品
        
        Args:
            item_id: 物品ID
            amount: 要移除的数量
            
        Returns:
            Item or None: 移除的物品，如果数量大于1且可堆叠，返回拆分后的物品，否则返回None
        """
        # 查找物品
        for i, item in enumerate(self.items):
            if item.item_id == item_id:
                # 如果要移除的数量等于当前堆叠数量，直接移除
                if amount >= item.current_stack:
                    removed_item = self.items.pop(i)
                    self._notify_item_removed(removed_item)
                    return removed_item
                else:
                    # 否则拆分物品
                    split_item = item.split(amount)
                    if split_item:
                        self._notify_item_split(item, split_item)
                        return split_item
                break
        
        return None
    
    def get_item(self, item_id: str) -> Optional[Item]:
        """获取指定ID的物品
        
        Args:
            item_id: 物品ID
            
        Returns:
            Item or None: 找到的物品，没找到返回None
        """
        for item in self.items:
            if item.item_id == item_id:
                return item
        return None
    
    def get_items_by_type(self, item_class) -> List[Item]:
        """获取指定类型的所有物品
        
        Args:
            item_class: 物品类
            
        Returns:
            List[Item]: 物品列表
        """
        return [item for item in self.items if isinstance(item, item_class)]
    
    def use_item(self, item_id: str) -> bool:
        """使用物品
        
        Args:
            item_id: 物品ID
            
        Returns:
            bool: 是否使用成功
        """
        item = self.get_item(item_id)
        if not item:
            return False
        
        # 使用物品
        success = item.use(self.owner)
        
        # 如果物品被使用后数量为0，从背包中移除
        if success and item.current_stack <= 0:
            self.remove_item(item_id)
        
        return success
    
    def drop_item(self, item_id: str, amount: int = 1) -> Optional[Item]:
        """丢弃物品
        
        Args:
            item_id: 物品ID
            amount: 要丢弃的数量
            
        Returns:
            Item or None: 丢弃的物品
        """
        # 移除物品
        item = self.remove_item(item_id, amount)
        if item:
            # 通知所有者
            if hasattr(self.owner, 'send_message'):
                self.owner.send_message(f"你丢弃了{item.name}。")
            
            # 如果所有者有当前房间信息，可以将物品添加到房间
            if hasattr(self.owner, 'current_room_id') and hasattr(self.owner, 'world'):
                room = self.owner.world.get_room(self.owner.current_room_id)
                if room and hasattr(room, 'add_item'):
                    room.add_item(item.item_id)
                    # 将物品与房间关联的代码应该在游戏逻辑中实现
        
        return item
    
    def sort_items(self, by: str = 'name') -> None:
        """排序物品
        
        Args:
            by: 排序依据 (name, value, weight, type)
        """
        if by == 'name':
            self.items.sort(key=lambda item: item.name.lower())
        elif by == 'value':
            self.items.sort(key=lambda item: item.value, reverse=True)
        elif by == 'weight':
            self.items.sort(key=lambda item: item.weight)
        elif by == 'type':
            self.items.sort(key=lambda item: item.__class__.__name__)
    
    def get_total_weight(self) -> float:
        """获取背包总重量
        
        Returns:
            float: 总重量
        """
        return self._calculate_total_weight()
    
    def has_space(self, additional_weight: float = 0) -> bool:
        """检查背包是否有空间
        
        Args:
            additional_weight: 额外重量
            
        Returns:
            bool: 是否有空间
        """
        return len(self) < self.capacity and \
               self._calculate_total_weight() + additional_weight <= self.weight_limit
    
    def find_item_by_name(self, name: str) -> List[Item]:
        """通过名称查找物品
        
        Args:
            name: 物品名称（支持部分匹配）
            
        Returns:
            List[Item]: 找到的物品列表
        """
        name = name.lower()
        return [item for item in self.items if name in item.name.lower()]
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式，用于存档
        
        Returns:
            Dict[str, Any]: 背包数据
        """
        return {
            "capacity": self.capacity,
            "weight_limit": self.weight_limit,
            "items": [item.to_dict() for item in self.items]
        }
    
    @classmethod
    def from_dict(cls, inventory_data: Dict[str, Any], owner=None) -> 'Inventory':
        """从字典创建背包对象，用于读档
        
        Args:
            inventory_data: 背包数据
            owner: 背包所有者
            
        Returns:
            Inventory: 背包对象
        """
        # 创建背包
        inventory = cls(
            owner=owner,
            capacity=inventory_data["capacity"],
            weight_limit=inventory_data["weight_limit"]
        )
        
        # 加载物品
        for item_data in inventory_data["items"]:
            # 使用物品的from_dict方法创建物品
            # 这里需要知道物品的具体类型
            # 简化处理，假设物品类已经正确实现了from_dict
            item_class = cls._get_item_class(item_data.get("class_name"))
            if item_class:
                item = item_class.from_dict(item_data)
                inventory.items.append(item)
        
        return inventory
    
    def _calculate_total_weight(self) -> float:
        """计算背包总重量
        
        Returns:
            float: 总重量
        """
        total_weight = 0.0
        for item in self.items:
            total_weight += item.weight * item.current_stack
        return total_weight
    
    def _notify_item_added(self, item: Item) -> None:
        """通知物品添加
        
        Args:
            item: 添加的物品
        """
        if hasattr(self.owner, 'send_message'):
            self.owner.send_message(f"你获得了{item.name}。")
    
    def _notify_item_removed(self, item: Item) -> None:
        """通知物品移除
        
        Args:
            item: 移除的物品
        """
        # 通常不需要通知，因为移除操作通常是由使用或丢弃触发的
        pass
    
    def _notify_item_split(self, original_item: Item, split_item: Item) -> None:
        """通知物品拆分
        
        Args:
            original_item: 原始物品
            split_item: 拆分出的物品
        """
        # 通常不需要通知，因为拆分通常是内部操作
        pass
    
    @staticmethod
    def _get_item_class(class_name: str):
        """根据类名获取物品类
        
        Args:
            class_name: 类名
            
        Returns:
            class: 物品类
        """
        # 导入所有物品类
        from items.item import Item, BasicItem, QuestItem
        from items.equipment import Equipment, Weapon, Armor
        from items.potion import Potion, HealthPotion, ManaPotion
        
        item_classes = {
            "Item": Item,
            "BasicItem": BasicItem,
            "QuestItem": QuestItem,
            "Equipment": Equipment,
            "Weapon": Weapon,
            "Armor": Armor,
            "Potion": Potion,
            "HealthPotion": HealthPotion,
            "ManaPotion": ManaPotion
        }
        
        return item_classes.get(class_name)
    
    def __len__(self) -> int:
        """获取背包中的物品数量（按堆叠算）
        
        Returns:
            int: 物品数量
        """
        return len(self.items)
    
    def __iter__(self):
        """迭代器，用于遍历背包中的物品
        
        Returns:
            iterator: 物品迭代器
        """
        return iter(self.items)
    
    def get_inventory_summary(self) -> str:
        """获取背包摘要
        
        Returns:
            str: 背包摘要
        """
        summary = f"背包: {len(self)}/{self.capacity} 物品, 重量: {self._calculate_total_weight():.1f}/{self.weight_limit}\n"
        
        if not self.items:
            summary += "背包是空的。"
            return summary
        
        # 按类型分组显示物品
        by_type = {}
        for item in self.items:
            item_type = item.__class__.__name__
            if item_type not in by_type:
                by_type[item_type] = []
            by_type[item_type].append(item)
        
        # 显示每种类型的物品
        for item_type, items in by_type.items():
            summary += f"\n{item_type}:\n"
            for item in items:
                if item.current_stack > 1:
                    summary += f"  - {item.name} x{item.current_stack} (价值: {item.value}金币, 重量: {item.weight})\n"
                else:
                    summary += f"  - {item.name} (价值: {item.value}金币, 重量: {item.weight})\n"
        
        return summary


class EquipmentManager:
    """装备管理器，管理角色的装备"""
    
    def __init__(self, owner=None):
        self.owner = owner
        # 装备字典 {槽位: 装备}
        self.equipment: Dict[str, Any] = {}
    
    def equip(self, equipment) -> bool:
        """装备物品
        
        Args:
            equipment: 要装备的物品
            
        Returns:
            bool: 是否装备成功
        """
        # 检查物品是否可装备
        if not hasattr(equipment, 'equip'):
            return False
        
        # 调用物品的equip方法
        return equipment.equip(self.owner)
    
    def unequip(self, slot: str) -> bool:
        """卸下装备
        
        Args:
            slot: 装备槽位
            
        Returns:
            bool: 是否卸下成功
        """
        # 获取装备
        equipment = self.get_equipment_in_slot(slot)
        if not equipment:
            return False
        
        # 调用物品的unequip方法
        return equipment.unequip(self.owner)
    
    def get_equipment_in_slot(self, slot: str) -> Optional[Item]:
        """获取指定槽位的装备
        
        Args:
            slot: 装备槽位
            
        Returns:
            Item or None: 装备物品
        """
        return self.equipment.get(slot)
    
    def get_all_equipment(self) -> List[Item]:
        """获取所有装备
        
        Returns:
            List[Item]: 装备列表
        """
        equipment_list = []
        for item in self.equipment.values():
            if isinstance(item, list):
                # 处理可以装备多个的槽位（如戒指）
                equipment_list.extend(item)
            else:
                equipment_list.append(item)
        return equipment_list
    
    def calculate_bonuses(self) -> Dict[str, int]:
        """计算装备提供的总属性加成
        
        Returns:
            Dict[str, int]: 属性加成字典
        """
        bonuses = {}
        
        for equipment in self.get_all_equipment():
            if hasattr(equipment, 'stats'):
                for stat, value in equipment.stats.items():
                    if stat not in bonuses:
                        bonuses[stat] = 0
                    bonuses[stat] += value
        
        return bonuses
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式，用于存档
        
        Returns:
            Dict[str, Any]: 装备数据
        """
        equipment_data = {}
        
        for slot, item in self.equipment.items():
            if isinstance(item, list):
                # 处理多个物品的槽位
                equipment_data[slot] = [i.to_dict() for i in item]
            else:
                equipment_data[slot] = item.to_dict()
        
        return equipment_data
    
    def get_equipment_summary(self) -> str:
        """获取装备摘要
        
        Returns:
            str: 装备摘要
        """
        summary = "已装备物品:\n"
        
        # 按槽位分组显示
        slots = {
            "head": "头部",
            "chest": "胸部",
            "hands": "手部",
            "legs": "腿部",
            "feet": "脚部",
            "main_hand": "主手",
            "off_hand": "副手",
            "ring": "戒指",
            "neck": "颈部"
        }
        
        # 显示每种槽位的装备
        for slot, slot_name in slots.items():
            equipment = self.get_equipment_in_slot(slot)
            if equipment:
                if isinstance(equipment, list):
                    # 多个戒指
                    summary += f"{slot_name}: {', '.join([e.name for e in equipment])}\n"
                else:
                    summary += f"{slot_name}: {equipment.name}\n"
            else:
                summary += f"{slot_name}: 空\n"
        
        # 添加属性加成
        bonuses = self.calculate_bonuses()
        if bonuses:
            summary += "\n装备加成:\n"
            for stat, value in bonuses.items():
                if value > 0:
                    summary += f"  {stat}: +{value}\n"
                else:
                    summary += f"  {stat}: {value}\n"
        
        return summary
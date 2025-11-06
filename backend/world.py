"""
世界地图管理模块
管理房间、区域、传送逻辑和世界状态
"""
from typing import Dict, List, Optional, Tuple
import json
import random
from enum import Enum
import config


class Direction(Enum):
    """方向枚举"""
    NORTH = "north"
    SOUTH = "south"
    EAST = "east"
    WEST = "west"
    UP = "up"
    DOWN = "down"


class Room:
    def __init__(self, room_id: str, name: str, description: str):
        self.room_id = room_id
        self.name = name
        self.description = description
        
        # 房间出口 {方向: 目标房间ID}
        self.exits: Dict[str, str] = {}
        
        # 房间中的物品列表
        self.items: List[str] = []
        
        # 房间特殊属性
        self.properties: Dict[str, any] = {}
        
        # 区域ID
        self.area_id: Optional[str] = None
    
    def add_exit(self, direction: str, target_room_id: str):
        """添加房间出口"""
        self.exits[direction] = target_room_id
    
    def remove_exit(self, direction: str) -> bool:
        """移除房间出口"""
        if direction in self.exits:
            del self.exits[direction]
            return True
        return False
    
    def add_item(self, item_id: str):
        """添加物品到房间"""
        if item_id not in self.items:
            self.items.append(item_id)
    
    def remove_item(self, item_id: str) -> bool:
        """从房间移除物品"""
        if item_id in self.items:
            self.items.remove(item_id)
            return True
        return False
    
    def set_property(self, key: str, value: any):
        """设置房间属性"""
        self.properties[key] = value
    
    def get_property(self, key: str, default: any = None) -> any:
        """获取房间属性"""
        return self.properties.get(key, default)
    
    def to_dict(self) -> Dict:
        """转换为字典格式，用于存档"""
        return {
            "room_id": self.room_id,
            "name": self.name,
            "description": self.description,
            "exits": self.exits,
            "items": self.items,
            "properties": self.properties,
            "area_id": self.area_id
        }
    
    @classmethod
    def from_dict(cls, room_data: Dict) -> 'Room':
        """从字典创建房间对象，用于读档"""
        room = cls(room_data["room_id"], room_data["name"], room_data["description"])
        room.exits = room_data["exits"]
        room.items = room_data["items"]
        room.properties = room_data["properties"]
        room.area_id = room_data["area_id"]
        return room


class Area:
    def __init__(self, area_id: str, name: str, description: str):
        self.area_id = area_id
        self.name = name
        self.description = description
        
        # 区域内的房间ID列表
        self.room_ids: List[str] = []
        
        # 区域属性
        self.properties: Dict[str, any] = {}
    
    def add_room(self, room_id: str):
        """添加房间到区域"""
        if room_id not in self.room_ids:
            self.room_ids.append(room_id)
    
    def remove_room(self, room_id: str) -> bool:
        """从区域移除房间"""
        if room_id in self.room_ids:
            self.room_ids.remove(room_id)
            return True
        return False
    
    def set_property(self, key: str, value: any):
        """设置区域属性"""
        self.properties[key] = value
    
    def get_property(self, key: str, default: any = None) -> any:
        """获取区域属性"""
        return self.properties.get(key, default)
    
    def to_dict(self) -> Dict:
        """转换为字典格式，用于存档"""
        return {
            "area_id": self.area_id,
            "name": self.name,
            "description": self.description,
            "room_ids": self.room_ids,
            "properties": self.properties
        }
    
    @classmethod
    def from_dict(cls, area_data: Dict) -> 'Area':
        """从字典创建区域对象，用于读档"""
        area = cls(area_data["area_id"], area_data["name"], area_data["description"])
        area.room_ids = area_data["room_ids"]
        area.properties = area_data["properties"]
        return area


class World:
    def __init__(self):
        # 房间字典 {房间ID: 房间对象}
        self.rooms: Dict[str, Room] = {}
        
        # 区域字典 {区域ID: 区域对象}
        self.areas: Dict[str, Area] = {}
        
        # 传送点 {传送点ID: (房间ID, 目标传送点ID)}
        self.teleporters: Dict[str, Tuple[str, str]] = {}
        
        # 世界状态 - 使用配置文件中的默认值
        self.time_of_day = getattr(config, 'WORLD_DEFAULT_TIME_OF_DAY', "morning")
        self.day_cycle = getattr(config, 'WORLD_STARTING_DAY_CYCLE', 0)
        # 世界属性
        self.properties: Dict[str, any] = {}
        
        # 设置随机种子（如果配置了）
        world_seed = getattr(config, 'WORLD_SEED', None)
        if world_seed is not None:
            random.seed(world_seed)
    
    def add_room(self, room: Room):
        """添加房间"""
        self.rooms[room.room_id] = room
        
        # 如果房间有区域ID，将其添加到对应区域
        if room.area_id and room.area_id in self.areas:
            self.areas[room.area_id].add_room(room.room_id)
    
    def remove_room(self, room_id: str) -> bool:
        """移除房间"""
        if room_id in self.rooms:
            room = self.rooms[room_id]
            
            # 从区域中移除
            if room.area_id and room.area_id in self.areas:
                self.areas[room.area_id].remove_room(room_id)
            
            del self.rooms[room_id]
            return True
        return False
    
    def get_room(self, room_id: str) -> Optional[Room]:
        """获取房间"""
        return self.rooms.get(room_id)
    
    def add_area(self, area: Area):
        """添加区域"""
        self.areas[area.area_id] = area
    
    def remove_area(self, area_id: str) -> bool:
        """移除区域"""
        if area_id in self.areas:
            # 移除区域内所有房间的区域ID
            for room_id in self.areas[area_id].room_ids:
                if room_id in self.rooms:
                    self.rooms[room_id].area_id = None
            
            del self.areas[area_id]
            return True
        return False
    
    def get_area(self, area_id: str) -> Optional[Area]:
        """获取区域"""
        return self.areas.get(area_id)
    
    def add_teleporter(self, teleporter_id: str, room_id: str, target_teleporter_id: str):
        """添加传送点"""
        self.teleporters[teleporter_id] = (room_id, target_teleporter_id)
    
    def use_teleporter(self, teleporter_id: str) -> Optional[str]:
        """使用传送点，返回目标房间ID"""
        if teleporter_id in self.teleporters:
            _, target_teleporter_id = self.teleporters[teleporter_id]
            # 获取目标传送点所在的房间
            if target_teleporter_id in self.teleporters:
                target_room_id, _ = self.teleporters[target_teleporter_id]
                return target_room_id
        return None
    
    def move_player(self, player, direction: str) -> Tuple[bool, str]:
        """移动玩家"""
        if not player.current_room_id:
            return False, "你不在任何房间中。"
        
        current_room = self.get_room(player.current_room_id)
        if not current_room:
            return False, "你所在的房间不存在。"
        
        if direction not in current_room.exits:
            return False, f"那个方向没有出口。"
        
        # 检查是否可以移动（例如，是否有锁、特殊条件等）
        # 这里可以添加更复杂的移动限制逻辑
        
        # 移动到新房间
        new_room_id = current_room.exits[direction]
        new_room = self.get_room(new_room_id)
        
        if not new_room:
            return False, "目标房间不存在。"
        
        # 更新玩家位置
        player.current_room_id = new_room_id
        
        return True, f"你向{direction}走去。\n{new_room.name}\n{new_room.description}"
    
    def move_npc(self, npc, direction: str) -> bool:
        """移动NPC"""
        if not npc.current_room_id:
            return False
        
        current_room = self.get_room(npc.current_room_id)
        if not current_room or direction not in current_room.exits:
            return False
        
        # 移动到新房间
        new_room_id = current_room.exits[direction]
        new_room = self.get_room(new_room_id)
        
        if not new_room:
            return False
        
        # 更新NPC位置
        npc.current_room_id = new_room_id
        npc.action_cooldown = 3  # 设置动作冷却
        
        return True
    
    def start_combat(self, attacker, defender):
        """开始战斗"""
        attacker.is_in_combat = True
        defender.is_in_combat = True
        attacker.combat_target = defender.player_id if hasattr(defender, 'player_id') else defender.npc_id
        defender.combat_target = attacker.player_id if hasattr(attacker, 'player_id') else attacker.npc_id
        
        # 这里可以实现更复杂的战斗系统逻辑
        # 简单示例：直接造成伤害
        damage = attacker.attack_target(defender)
        defender.take_damage(damage)
        
        return damage
    
    def update_time(self):
        """更新游戏内时间"""
        # 使用配置文件中的周期设置
        cycle_duration = getattr(config, 'WORLD_DAY_CYCLE_DURATION', 100)
        self.day_cycle += 1
        
        # 使用配置文件中的时间阈值
        cycle_thresholds = getattr(config, 'WORLD_TIME_CYCLE_THRESHOLDS', {
            0: "morning",
            int(cycle_duration * 0.25): "afternoon",
            int(cycle_duration * 0.5): "evening",
            int(cycle_duration * 0.75): "night"
        })
        
        if self.day_cycle >= cycle_duration:
            self.day_cycle = 0
        
        # 更新时间
        for threshold, time_period in sorted(cycle_thresholds.items()):
            if self.day_cycle >= threshold:
                self.time_of_day = time_period
    
    def get_room_description(self, room_id: str, player=None) -> str:
        """获取房间描述，可以根据玩家状态进行调整"""
        room = self.get_room(room_id)
        if not room:
            return "你不在任何房间中。"
        
        description = f"{room.name}\n{room.description}\n\n"
        
        # 添加出口信息
        if room.exits:
            directions = ", ".join(room.exits.keys())
            description += f"出口: {directions}\n"
        
        # 可以根据玩家属性（如感知）添加更多描述
        
        return description
    
    def set_property(self, key: str, value: any):
        """设置世界属性"""
        self.properties[key] = value
    
    def get_property(self, key: str, default: any = None) -> any:
        """获取世界属性"""
        return self.properties.get(key, default)
    
    def initialize_default_world(self):
        """初始化默认世界（创建一些基础房间）"""
        # 从配置文件加载默认世界数据
        # 使用新的结构化配置
        default_areas = getattr(config.cfg.world, 'DEFAULT_AREAS', [
            {"area_id": "main", "name": "主区域", "description": "游戏的主要区域"}
        ])
        
        default_rooms = getattr(config.cfg.world, 'DEFAULT_ROOMS', [
            {
                "room_id": "room_start",
                "name": "起始大厅",
                "description": "一个宽敞的大厅，墙壁上挂着古老的火把。这里是你的冒险开始的地方。",
                "area_id": "main"
            },
            {
                "room_id": "room_forest",
                "name": "幽暗森林",
                "description": "茂密的树林遮挡了大部分阳光，周围传来各种奇怪的声音。",
                "area_id": "main"
            },
            {
                "room_id": "room_cave",
                "name": "神秘洞穴",
                "description": "一个黑暗潮湿的洞穴，地面上有奇怪的足迹。",
                "area_id": "main"
            }
        ])
        
        default_connections = getattr(config.cfg.world, 'DEFAULT_ROOM_CONNECTIONS', [
            {"from_room": "room_start", "direction": Direction.NORTH.value, "to_room": "room_forest"},
            {"from_room": "room_forest", "direction": Direction.SOUTH.value, "to_room": "room_start"},
            {"from_room": "room_forest", "direction": Direction.EAST.value, "to_room": "room_cave"},
            {"from_room": "room_cave", "direction": Direction.WEST.value, "to_room": "room_forest"}
        ])
        
        # 创建区域
        for area_data in default_areas:
            area = Area(area_data["area_id"], area_data["name"], area_data["description"])
            self.add_area(area)
        
        # 创建房间
        for room_data in default_rooms:
            room = Room(room_data["room_id"], room_data["name"], room_data["description"])
            room.area_id = room_data.get("area_id")
            self.add_room(room)
        
        # 连接房间
        for connection in default_connections:
            room = self.get_room(connection["from_room"])
            if room:
                room.add_exit(connection["direction"], connection["to_room"])
    
    def to_dict(self) -> Dict:
        """转换为字典格式，用于存档"""
        return {
            "rooms": {room_id: room.to_dict() for room_id, room in self.rooms.items()},
            "areas": {area_id: area.to_dict() for area_id, area in self.areas.items()},
            "teleporters": self.teleporters,
            "time_of_day": self.time_of_day,
            "day_cycle": self.day_cycle,
            "properties": self.properties
        }
    
    @classmethod
    def from_dict(cls, world_data: Dict) -> 'World':
        """从字典创建世界对象，用于读档"""
        world = cls()
        
        # 加载区域
        for area_id, area_data in world_data["areas"].items():
            area = Area.from_dict(area_data)
            world.add_area(area)
        
        # 加载房间
        for room_id, room_data in world_data["rooms"].items():
            room = Room.from_dict(room_data)
            world.add_room(room)
        
        # 加载其他数据
        world.teleporters = world_data["teleporters"]
        world.time_of_day = world_data["time_of_day"]
        world.day_cycle = world_data["day_cycle"]
        world.properties = world_data["properties"]
        
        return world
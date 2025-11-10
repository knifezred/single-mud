"""
世界地图管理模块
管理房间、区域、传送逻辑和世界状态
"""
from typing import Dict, List, Optional, Tuple, Any
import json
import random
from enum import Enum
import config
import os
import logging

# 获取模块日志器
logger = logging.getLogger(__name__)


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
        self.properties: Dict[str, Any] = {}
        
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
    
    def set_property(self, key: str, value: Any):
        """设置房间属性"""
        self.properties[key] = value
    
    def get_property(self, key: str, default: Any = None) -> Any:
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
        self.properties: Dict[str, Any] = {}
    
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
    
    def set_property(self, key: str, value: Any):
        """设置区域属性"""
        self.properties[key] = value
    
    def get_property(self, key: str, default: Any = None) -> Any:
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
    
    def set_property(self, key: str, value: Any):
        """设置世界属性"""
        self.properties[key] = value
    
    def get_property(self, key: str, default: Any = None) -> Any:
        """获取世界属性"""
        return self.properties.get(key, default)
    
    def load_map_from_json(self, map_file_path: str) -> bool:
        """
        从JSON文件加载地图数据
        支持start.json格式的地图数据结构
        
        Args:
            map_file_path: JSON地图文件的路径
            
        Returns:
            bool: 加载是否成功
        """
        # 验证文件路径
        if not os.path.exists(map_file_path):
            logger.error(f"地图文件不存在: {map_file_path}")
            return False
            
        try:
            # 读取并解析地图文件
            with open(map_file_path, 'r', encoding='utf-8') as f:
                map_data = json.load(f)
            
            # 验证基本数据结构
            if not isinstance(map_data, dict) or 'id' not in map_data:
                logger.error(f"地图文件结构无效: 缺少必需的'id'字段")
                return False
                
            main_map_id = map_data.get('id')
            logger.info(f"开始加载地图: {main_map_id}")
            
            # 验证区域数据
            regions = map_data.get('regions', [])
            if not isinstance(regions, list):
                logger.error(f"地图文件结构无效: 'regions'必须是数组")
                return False
                
            loaded_areas = 0
            loaded_rooms = 0
            
            # 处理每个区域
            for region in regions:
                # 区域数据验证
                if not isinstance(region, dict) or 'id' not in region:
                    logger.warning(f"跳过无效区域数据: 缺少'id'字段")
                    continue
                    
                area_id = region.get('id')
                area_name = region.get('name', '未命名区域')
                
                # 创建区域对象
                area = Area(area_id, area_name, f"{area_name}区域")
                self.add_area(area)
                loaded_areas += 1
                
                # 验证房间数据
                rooms = region.get('rooms', [])
                if not isinstance(rooms, list):
                    logger.warning(f"区域 '{area_id}' 的房间数据无效，跳过")
                    continue
                    
                # 处理区域内的房间
                for room_data in rooms:
                    # 房间数据验证
                    if not isinstance(room_data, dict) or 'id' not in room_data:
                        logger.warning(f"区域 '{area_id}' 中跳过无效房间数据: 缺少'id'字段")
                        continue
                        
                    room_id = room_data.get('id')
                    room_name = room_data.get('name', '未命名房间')
                    room_desc = room_data.get('desc', '这个房间没有描述。')
                    
                    # 创建房间对象
                    room = Room(room_id, room_name, room_desc)
                    room.area_id = area_id
                    
                    # 添加房间属性
                    if 'properties' in room_data and isinstance(room_data['properties'], dict):
                        room.properties = room_data['properties']
                    
                    # 添加房间出口
                    if 'exits' in room_data and isinstance(room_data['exits'], dict):
                        exits = room_data['exits']
                        for direction, target_room_id in exits.items():
                            if isinstance(direction, str) and isinstance(target_room_id, str):
                                room.add_exit(direction, target_room_id)
                    
                    # 添加房间物品
                    if 'objects' in room_data and isinstance(room_data['objects'], list):
                        for obj_id in room_data['objects']:
                            if isinstance(obj_id, str):
                                room.add_item(obj_id)
                    
                    # 将房间添加到世界
                    self.add_room(room)
                    loaded_rooms += 1
            
            logger.info(f"地图加载完成: {loaded_areas} 个区域, {loaded_rooms} 个房间")
            return loaded_rooms > 0  # 确保至少加载了一个房间
            
        except json.JSONDecodeError as e:
            logger.error(f"地图文件解析错误: {e}")
            return False
        except PermissionError as e:
            logger.error(f"无权限读取地图文件: {e}")
            return False
        except Exception as e:
            logger.error(f"加载地图文件时发生未知错误: {e}")
            return False
    
    def initialize_default_world(self):
        """初始化默认世界（创建一些基础房间）"""
        # 优先尝试从默认地图文件加载
        default_map_path = os.path.join('backend', 'data', 'maps', 'start.json')
        if os.path.exists(default_map_path) and self.load_map_from_json(default_map_path):
            logger.info(f"从 {default_map_path} 加载地图成功")
            return
    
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
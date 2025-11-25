"""
世界地图管理模块
管理房间、区域、传送逻辑和世界状态
"""

from typing import Dict, List, Optional, Tuple, Any, Union, TypedDict, Set
import json
import random
from enum import Enum
import config
import os
import logging
from pathlib import Path
import time
from datetime import datetime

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


# 地图数据类型定义
class ExitData(TypedDict):
    """出口数据类型"""

    direction: str
    room: str
    desc: str


class RoomData(TypedDict):
    """房间数据类型"""

    id: str
    name: str
    desc: str
    exits: List[ExitData]
    objects: List[str]
    npcs: List[str]
    properties: Dict[str, Any]


class AreaData(TypedDict):
    """
    区域数据类型
    """

    id: str
    name: str
    desc: str
    rooms: List[RoomData]


class MapData(TypedDict):
    """
    地图数据类型
    """

    id: str
    name: str
    desc: str
    areas: List[AreaData]


class MapValidator:
    """
    地图数据验证器
    负责验证地图数据的完整性和有效性
    """

    @staticmethod
    def validate_map_structure(map_data: Any) -> Tuple[bool, str]:
        """
        验证地图结构

        Args:
            map_data: 地图数据

        Returns:
            (是否有效, 错误信息)
        """
        if not isinstance(map_data, dict):
            return False, "地图数据必须是字典格式"

        required_fields = ["id", "name", "areas"]
        for field in required_fields:
            if field not in map_data:
                return False, f"缺少必需的地图字段: {field}"

        if not isinstance(map_data["areas"], list):
            return False, "areas 字段必须是数组格式"

        return True, ""

    @staticmethod
    def validate_area(area: Any) -> Tuple[bool, str]:
        """
        验证区域数据

        Args:
            area: 区域数据

        Returns:
            (是否有效, 错误信息)
        """
        if not isinstance(area, dict):
            return False, "区域数据必须是字典格式"

        required_fields = ["id", "name", "rooms"]
        for field in required_fields:
            if field not in area:
                return False, f"缺少必需的区域字段: {field}"

        if not isinstance(area["rooms"], list):
            return False, "rooms 字段必须是数组格式"

        return True, ""

    @staticmethod
    def validate_room(room: Any) -> Tuple[bool, str]:
        """
        验证房间数据

        Args:
            room: 房间数据

        Returns:
            (是否有效, 错误信息)
        """
        if not isinstance(room, dict):
            return False, "房间数据必须是字典格式"

        required_fields = ["id", "name", "desc", "exits"]
        for field in required_fields:
            if field not in room:
                return False, f"缺少必需的房间字段: {field}"

        if not isinstance(room["exits"], list):
            return False, "exits 字段必须是数组格式"

        # 验证出口格式
        for exit_data in room["exits"]:
            if not isinstance(exit_data, dict):
                return False, "出口数据必须是字典格式"
            if "direction" not in exit_data or "room" not in exit_data:
                return False, "出口缺少必需的direction或room字段"

        # 确保objects、npcs和properties存在且类型正确
        if "objects" in room and not isinstance(room["objects"], list):
            return False, "objects 字段必须是数组格式"

        if "npcs" in room and not isinstance(room["npcs"], list):
            return False, "npcs 字段必须是数组格式"

        if "properties" in room and not isinstance(room["properties"], dict):
            return False, "properties 字段必须是字典格式"

        return True, ""

    @staticmethod
    def validate_room_connections(rooms: List[RoomData]) -> Tuple[bool, str]:
        """
        验证房间之间的连接是否有效

        Args:
            rooms: 房间列表

        Returns:
            (是否有效, 错误信息)
        """
        # 收集所有房间ID
        room_ids = {room["id"] for room in rooms}

        # 检查每个出口是否指向有效的房间
        for room in rooms:
            for exit_data in room["exits"]:
                target_room = exit_data["room"]
                if target_room not in room_ids:
                    return (
                        False,
                        f"房间 '{room['id']}' 的出口 '{exit_data['direction']}' 指向不存在的房间 '{target_room}'",
                    )

        return True, ""


class MapLoaderError(Exception):
    """地图加载错误的基类"""

    pass


class MapFileNotFoundError(MapLoaderError):
    """地图文件未找到错误"""

    pass


class MapFormatError(MapLoaderError):
    """地图格式错误"""

    pass


class MapValidationError(MapLoaderError):
    """地图验证错误"""

    pass


class MapLoadTimeoutError(MapLoaderError):
    """地图加载超时错误"""

    pass


class MapLoader:
    """
    地图加载器
    负责从文件加载地图数据并进行初步处理
    """

    @staticmethod
    def load_map_file(map_file_path: str, timeout: int = 30) -> MapData:
        """
        从文件加载地图数据

        Args:
            map_file_path: 地图文件路径
            timeout: 加载超时时间（秒）

        Returns:
            解析后的地图数据

        Raises:
            MapFileNotFoundError: 地图文件不存在
            MapFormatError: 地图文件格式错误
            MapLoadTimeoutError: 地图加载超时
        """
        # 记录开始时间
        start_time = time.time()

        # 验证文件路径
        map_path = Path(map_file_path)
        if not map_path.exists():
            raise MapFileNotFoundError(f"地图文件不存在: {map_file_path}")

        if not map_path.is_file():
            raise MapFileNotFoundError(f"路径不是文件: {map_file_path}")

        # 检查文件大小（防止过大的文件）
        try:
            file_size = map_path.stat().st_size
            # 限制文件大小为10MB
            if file_size > 10 * 1024 * 1024:
                raise MapFormatError(f"地图文件过大: {file_size} 字节")
        except (OSError, IOError) as e:
            raise MapFormatError(f"无法读取文件信息: {e}")

        # 读取并解析地图文件
        try:
            with open(map_file_path, "r", encoding="utf-8") as f:
                map_data = json.load(f)

            # 记录加载时间
            load_time = time.time() - start_time
            logger.info(
                f"地图文件 {os.path.basename(map_file_path)} 加载成功，大小: {file_size/1024:.2f}KB, 耗时: {load_time*1000:.2f}ms"
            )

            # 转换为正确的类型提示
            return map_data

        except json.JSONDecodeError as e:
            raise MapFormatError(f"地图文件解析错误: {e}")
        except PermissionError as e:
            raise MapFormatError(f"无权限读取地图文件: {e}")
        except UnicodeDecodeError as e:
            raise MapFormatError(f"地图文件编码错误: {e}")
        except TimeoutError:
            raise MapLoadTimeoutError(f"地图加载超时（{timeout}秒）")
        except Exception as e:
            raise MapFormatError(f"加载地图文件时发生未知错误: {e}")

    @staticmethod
    def process_map_data(map_data: MapData) -> Tuple[List[AreaData], List[RoomData]]:
        """
        处理地图数据，提取区域和房间信息

        Args:
            map_data: 地图数据

        Returns:
            (区域列表, 房间列表)
        """
        # 记录开始时间
        start_time = time.time()

        all_areas = []
        all_rooms = []

        # 规范化房间ID，确保唯一性
        MapLoader._normalize_room_ids(map_data)

        for area_data in map_data.get("areas", []):
            all_areas.append(area_data)

            for room_data in area_data.get("rooms", []):
                # 确保必要字段存在
                if "objects" not in room_data:
                    room_data["objects"] = []
                if "npcs" not in room_data:
                    room_data["npcs"] = []
                if "properties" not in room_data:
                    room_data["properties"] = {}

                all_rooms.append(room_data)

        # 记录处理时间
        process_time = time.time() - start_time
        logger.info(
            f"地图数据处理完成，区域数: {len(all_areas)}, 房间数: {len(all_rooms)}, 耗时: {process_time*1000:.2f}ms"
        )

        return all_areas, all_rooms

    @staticmethod
    def _normalize_room_ids(map_data: MapData) -> None:
        """
        规范化房间ID，确保在整个地图中唯一

        Args:
            map_data: 地图数据
        """
        # 检查房间ID唯一性
        room_ids = set()

        for area in map_data.get("areas", []):
            for room in area.get("rooms", []):
                # 生成带区域前缀的房间ID，避免冲突
                if "id" in room:
                    if room["id"] in room_ids:
                        # 如果ID重复，添加时间戳后缀
                        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
                        room["id"] = f"{room['id']}_{timestamp}"
                        logger.warning(f"发现重复房间ID，已自动修正: {room['id']}")
                    room_ids.add(room["id"])


class MapFactory:
    """
    地图对象工厂
    负责创建World、Area和Room对象
    """

    @staticmethod
    def create_area(area_data: AreaData) -> "Area":
        """
        从区域数据创建Area对象

        Args:
            area_data: 区域数据

        Returns:
            Area对象
        """
        area = Area(
            area_id=area_data["id"],
            name=area_data["name"],
            description=area_data.get("desc", ""),
        )
        return area

    @staticmethod
    def create_room(room_data: RoomData, area_id: str) -> "Room":
        """
        从房间数据创建Room对象

        Args:
            room_data: 房间数据
            area_id: 所属区域ID

        Returns:
            Room对象
        """
        room = Room(
            room_id=room_data["id"],
            name=room_data["name"],
            description=room_data["desc"],
        )
        room.area_id = area_id

        # 设置房间属性
        if "properties" in room_data:
            room.properties = room_data["properties"]

        # 处理出口数据（转换为字典格式）
        for exit_data in room_data.get("exits", []):
            direction = exit_data["direction"]
            target_room_id = exit_data["room"]
            room.add_exit(direction, target_room_id)

        # 添加物品
        for obj_id in room_data.get("objects", []):
            room.add_item(obj_id)

        return room


class Room:
    def __init__(self, room_id: str, name: str, description: str):
        self.room_id = room_id
        self.name = name
        self.description = description

        # 房间出口 {方向: 目标房间ID}
        self.exits: Dict[str, str] = {}

        # 房间中的物品列表 {物品ID: 物品对象}
        self.items: Dict[str, Any] = {}

        # 房间中的NPC列表 {NPC ID: NPC对象}
        self.npcs: Dict[str, Any] = {}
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

    def add_item(self, item_id: str, item_obj: Any = None):
        """添加物品到房间"""
        # 如果提供了物品对象，则存储对象；否则存储None作为占位符
        self.items[item_id] = item_obj

    def remove_item(self, item_id: str) -> bool:
        """从房间移除物品"""
        if item_id in self.items:
            del self.items[item_id]
            return True
        return False

    def add_npc(self, npc_id: str, npc_obj: Any = None):
        """添加NPC到房间"""
        # 如果提供了NPC对象，则存储对象；否则存储None作为占位符
        self.npcs[npc_id] = npc_obj

    def remove_npc(self, npc_id: str) -> bool:
        """从房间移除NPC"""
        if npc_id in self.npcs:
            del self.npcs[npc_id]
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
            "area_id": self.area_id,
        }

    @classmethod
    def from_dict(cls, room_data: Dict) -> "Room":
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
            "properties": self.properties,
        }

    @classmethod
    def from_dict(cls, area_data: Dict) -> "Area":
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

        # 方向映射字典 - 将英文方向映射为中文
        self.direction_map = {
            "north": "北",
            "south": "南",
            "east": "东",
            "west": "西",
            "up": "上",
            "down": "下",
        }

        # 世界状态 - 使用配置文件中的默认值
        self.time_of_day = getattr(config, "WORLD_DEFAULT_TIME_OF_DAY", "morning")
        self.day_cycle = getattr(config, "WORLD_STARTING_DAY_CYCLE", 0)
        # 世界属性
        self.properties: Dict[str, any] = {}

        # 设置随机种子（如果配置了）
        world_seed = getattr(config, "WORLD_SEED", None)
        if world_seed is not None:
            random.seed(world_seed)

        # 初始化地图缓存
        self._map_cache = World.MapCache()

    def add_room(self, room: Room) -> bool:
        """
        添加房间到世界中

        Args:
            room: 要添加的房间对象

        Returns:
            添加是否成功
        """
        if room.room_id in self.rooms:
            logger.warning(f"房间ID已存在: {room.room_id}")
            return False

        self.rooms[room.room_id] = room

        # 如果房间有区域ID，将其添加到对应区域
        if room.area_id and room.area_id in self.areas:
            self.areas[room.area_id].add_room(room.room_id)

        return True

    def get_world_statistics(self) -> Dict:
        """
        获取世界统计信息

        Returns:
            包含区域数、房间数、房间连接数等统计信息的字典
        """
        stats = {
            "total_areas": len(self.areas),
            "total_rooms": len(self.rooms),
            "total_exits": 0,
            "rooms_with_connections": 0,
            "rooms_without_connections": 0,
            "rooms_by_area": {},
        }

        # 统计每个区域的房间数量
        for area_id, area in self.areas.items():
            stats["rooms_by_area"][area_id] = len(area.rooms)

        # 统计出口和连接信息
        for room_id, room in self.rooms.items():
            exits_count = len(room.exits)
            stats["total_exits"] += exits_count

            if exits_count > 0:
                stats["rooms_with_connections"] += 1
            else:
                stats["rooms_without_connections"] += 1

        return stats

    def find_room_by_name(self, name: str, partial_match: bool = True) -> List["Room"]:
        """
        通过名称查找房间

        Args:
            name: 要查找的房间名称
            partial_match: 是否允许部分匹配

        Returns:
            匹配的房间列表
        """
        matches = []

        for room in self.rooms.values():
            if partial_match:
                if name.lower() in room.name.lower():
                    matches.append(room)
            else:
                if name.lower() == room.name.lower():
                    matches.append(room)

        return matches

    def validate_world_integrity(self) -> Dict:
        """
        验证世界完整性，检查连接关系等

        Returns:
            包含验证结果和错误信息的字典
        """
        result = {"is_valid": True, "errors": [], "warnings": []}

        # 检查房间连接的有效性 - 降级为警告，允许逐步构建地图
        for room_id, room in self.rooms.items():
            for direction, target_room_id in room.exits.items():
                if target_room_id not in self.rooms:
                    warning_msg = f"房间 {room_id} 的出口 {direction} 指向不存在的房间 {target_room_id}"
                    result["warnings"].append(warning_msg)
                    # 不设置is_valid=False，允许地图逐步扩展

        # 检查孤立房间（没有出口的房间）
        for room_id, room in self.rooms.items():
            if len(room.exits) == 0:
                warning_msg = f"房间 {room_id} ({room.name}) 是孤立的，没有任何出口"
                result["warnings"].append(warning_msg)

        # 检查区域引用的房间是否存在
        for area_id, area in self.areas.items():
            for room_id in area.room_ids:
                if room_id not in self.rooms:
                    error_msg = f"区域 {area_id} 引用了不存在的房间 {room_id}"
                    result["errors"].append(error_msg)
                    result["is_valid"] = False

        # 检查房间引用的区域是否存在
        for room_id, room in self.rooms.items():
            if room.area_id and room.area_id not in self.areas:
                error_msg = f"房间 {room_id} 引用了不存在的区域 {room.area_id}"
                result["errors"].append(error_msg)
                result["is_valid"] = False

        return result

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

    def add_teleporter(
        self, teleporter_id: str, room_id: str, target_teleporter_id: str
    ):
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
        logger.info(f"玩家 {player.player_id} 尝试向 {direction} 移动")
        current_room = self.get_room(player.current_room_id)

        if not current_room:
            return False, "你所在的房间不存在。"
        logger.info(f"可用出口：{current_room.exits}")
        if direction not in current_room.exits:
            return False, f"那个方向没有出口。"

        # 检查是否可以移动（例如，是否有锁、特殊条件等）
        # 这里可以添加更复杂的移动限制逻辑

        # 移动到新房间
        new_room_id = current_room.exits[direction]
        new_room = self.get_room(new_room_id)

        if not new_room:
            return False, "前面的区域以后再来探索吧"

        # 更新玩家位置
        player.current_room_id = new_room_id
        chinese_direction = self.direction_map.get(direction.lower(), direction.upper())
        return (
            True,
            f"你向{chinese_direction}走去，来到了【{new_room.name}】\n{self.get_room_description(new_room.room_id,player,False)}",
        )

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
        attacker.combat_target = (
            defender.player_id if hasattr(defender, "player_id") else defender.npc_id
        )
        defender.combat_target = (
            attacker.player_id if hasattr(attacker, "player_id") else attacker.npc_id
        )

        # 这里可以实现更复杂的战斗系统逻辑
        # 简单示例：直接造成伤害
        damage = attacker.attack_target(defender)
        defender.take_damage(damage)

        return damage

    def update_time(self):
        """更新游戏内时间"""
        # 使用配置文件中的周期设置
        cycle_duration = getattr(config, "WORLD_DAY_CYCLE_DURATION", 100)
        self.day_cycle += 1

        # 使用配置文件中的时间阈值
        cycle_thresholds = getattr(
            config,
            "WORLD_TIME_CYCLE_THRESHOLDS",
            {
                0: "morning",
                int(cycle_duration * 0.25): "afternoon",
                int(cycle_duration * 0.5): "evening",
                int(cycle_duration * 0.75): "night",
            },
        )

        if self.day_cycle >= cycle_duration:
            self.day_cycle = 0

        # 更新时间
        for threshold, time_period in sorted(cycle_thresholds.items()):
            if self.day_cycle >= threshold:
                self.time_of_day = time_period

    def get_room_description(self, room_id: str, player=None, show_title=True) -> str:
        """获取房间描述，可以根据玩家状态进行调整"""
        room = self.get_room(room_id)
        if not room:
            return "【前面的区域以后再来探索吧】"

        description = (
            f"你位于【{room.name}】\n{room.description}\n\n"
            if show_title
            else f"{room.description}\n\n"
        )

        # 添加NPC信息
        if room.npcs:
            description += "这里有: "
            npc_tags = []
            for npc in room.npcs:
                npc_tag = f'<span class="npc-tag" data-target="{npc.npc_id}">{npc.name}</span>'
                npc_tags.append(npc_tag)
            description += " | ".join(npc_tags) + "\n"
        
        # 添加物品信息
        if room.items:
            description += "这里有: "
            item_tags = []
            for item in room.items:
                item_tag = f'<span class="item-tag" data-target="{item}">{item}</span>'
                item_tags.append(item_tag)
            description += " | ".join(item_tags) + "\n"

        # 添加出口信息
        if room.exits:
            description += "可前往: "
            exit_tags = []
            for direction, target_room_id in room.exits.items():
                # 获取目标房间名称
                target_room = self.get_room(target_room_id)
                target_name = target_room.name if target_room else "未知地点"
                chinese_direction = self.direction_map.get(
                    direction.lower(), direction.upper()
                )
                exit_tag = f'<span class="move-tag" data-target="{direction}">{chinese_direction} - {target_name}</span>'
                exit_tags.append(exit_tag)
            # 用|符号连接所有出口标签，提高可读性
            description += " | ".join(exit_tags) + "\n"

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
        logger.info(f"尝试加载地图文件: {map_file_path}")

        # 记录整体加载开始时间
        total_start_time = time.time()
        stats = {
            "file_loading": 0,
            "validation": 0,
            "area_creation": 0,
            "room_creation": 0,
            "total_areas": 0,
            "total_rooms": 0,
            "cache_hit": False,
        }

        # 初始化加载统计
        loaded_areas = 0
        loaded_rooms = 0
        errors = []

        try:
            # 检查缓存
            cached_data = self._map_cache.get(map_file_path)
            if cached_data:
                stats["cache_hit"] = True
                all_areas, all_rooms = cached_data
                logger.info(f"从缓存加载地图数据: {map_file_path}")
            else:
                # 1. 加载地图文件
                file_start_time = time.time()
                map_data = MapLoader.load_map_file(map_file_path)
                stats["file_loading"] = time.time() - file_start_time
                logger.info(f"成功读取地图文件，开始验证数据结构")

                # 2. 验证地图基本结构
                is_valid, error_msg = MapValidator.validate_map_structure(map_data)
                if not is_valid:
                    raise MapValidationError(f"地图结构验证失败: {error_msg}")

                main_map_id = map_data.get("id")
                logger.info(f"开始处理地图: {main_map_id}")

                # 3. 处理地图数据
                all_areas, all_rooms = MapLoader.process_map_data(map_data)

                # 加入缓存
                self._map_cache.set(map_file_path, (all_areas, all_rooms))

            # 4. 跳过房间连接验证，允许未实现的房间连接
            # 这让地图可以逐步扩展，而不会因为引用未实现的房间而加载失败
            stats["validation"] = 0  # 重置验证时间统计

            # 记录已存在的房间和区域，以便在加载失败时回滚
            existing_rooms = set(self.rooms.keys())
            existing_areas = set(self.areas.keys())

            stats["total_areas"] = len(all_areas)
            stats["total_rooms"] = len(all_rooms)

            try:
                # 5. 创建区域和房间对象
                area_start_time = time.time()
                for area_data in all_areas:
                    # 验证区域数据
                    is_valid, error_msg = MapValidator.validate_area(area_data)
                    if not is_valid:
                        errors.append(f"区域验证失败: {error_msg}")
                        continue

                    # 创建区域
                    area = MapFactory.create_area(area_data)
                    self.add_area(area)
                    loaded_areas += 1
                stats["area_creation"] = time.time() - area_start_time

                room_start_time = time.time()
                for room_data in all_rooms:
                    # 验证房间数据
                    is_valid, error_msg = MapValidator.validate_room(room_data)
                    if not is_valid:
                        errors.append(
                            f"房间 '{room_data.get('id', 'unknown')}' 验证失败: {error_msg}"
                        )
                        continue

                    # 创建房间 - 正确设置area_id为当前区域ID
                    room = MapFactory.create_room(room_data, area_data["id"])
                    if not self.add_room(room):
                        raise Exception(
                            f"无法添加房间: {room_data.get('id', 'unknown')}"
                        )
                    loaded_rooms += 1
                stats["room_creation"] = time.time() - room_start_time

                # 验证世界完整性
                integrity_result = self.validate_world_integrity()
                if not integrity_result["is_valid"]:
                    raise Exception(
                        f"加载的地图数据完整性验证失败: {integrity_result['errors'][0]}"
                    )

                # 6. 记录验证错误但继续处理（容错设计）
                if errors:
                    for error in errors:
                        logger.warning(f"地图加载警告: {error}")

                # 7. 验证加载结果
                if loaded_rooms == 0:
                    logger.error("地图加载失败: 没有成功加载任何房间")
                    return False

                # 记录完成时间和统计信息
                total_time = time.time() - total_start_time
                logger.info(
                    f"地图加载完成: {loaded_areas} 个区域, {loaded_rooms} 个房间"
                )
                logger.info(
                    f"统计: 区域={stats['total_areas']}, 房间={stats['total_rooms']}"
                )
                logger.info(f"性能: 总耗时={total_time*1000:.2f}ms")
                logger.info(f"      文件加载={stats['file_loading']*1000:.2f}ms")
                logger.info(f"      验证={stats['validation']*1000:.2f}ms")
                logger.info(f"      区域创建={stats['area_creation']*1000:.2f}ms")
                logger.info(f"      房间创建={stats['room_creation']*1000:.2f}ms")
                logger.info(f"      缓存命中={stats['cache_hit']}")
                return True

            except Exception as e:
                # 发生错误时回滚更改
                logger.error(f"创建地图对象时发生错误: {str(e)}")
                self._rollback_loaded_map(existing_rooms, existing_areas)
                return False

        except MapFileNotFoundError as e:
            logger.error(f"地图文件错误: {e}")
            return False
        except MapFormatError as e:
            logger.error(f"地图格式错误: {e}")
            return False
        except MapValidationError as e:
            logger.error(f"地图验证错误: {e}")
            return False
        except MapLoadTimeoutError as e:
            logger.error(f"地图加载超时: {e}")
            return False
        except Exception as e:
            logger.error(f"地图加载时发生未预期的错误: {e}", exc_info=True)
            return False

    def _rollback_loaded_map(self, existing_rooms: Set[str], existing_areas: Set[str]):
        """
        回滚地图加载过程中添加的房间和区域

        Args:
            existing_rooms: 加载前已存在的房间ID集合
            existing_areas: 加载前已存在的区域ID集合
        """
        # 移除新添加的房间
        for room_id in list(self.rooms.keys()):
            if room_id not in existing_rooms:
                self.remove_room(room_id)

        # 移除新添加的区域
        for area_id in list(self.areas.keys()):
            if area_id not in existing_areas:
                del self.areas[area_id]

        logger.info("地图加载回滚完成")

    def initialize_default_world(self):
        """
        初始化默认世界（创建一些基础房间）
        首先尝试从默认地图文件加载，如果失败则创建基本房间
        """
        # 使用基于项目根目录的绝对路径来避免工作目录问题
        # 获取当前文件所在目录的父目录（假设 world.py 在 backend/game/ 下）
        current_dir = os.path.dirname(os.path.abspath(__file__))
        # 构建到 backend/data/maps/start.json 的绝对路径
        default_map_path = os.path.join(current_dir, "..", "data", "maps", "start.json")
        # 规范化路径，移除 .. 等相对路径部分
        default_map_path = os.path.normpath(default_map_path)

        # 尝试加载默认地图文件
        if self.load_map_from_json(default_map_path):
            logger.info(f"从 {default_map_path} 加载地图成功")
            return

        # 如果加载失败，记录警告并创建最小化的默认世界结构
        logger.warning(f"无法从 {default_map_path} 加载地图，创建最小默认世界")
        self._create_minimal_default_world()

    def _create_minimal_default_world(self):
        """
        创建最小化的默认世界结构
        当无法加载地图文件时作为备选方案
        """
        # 创建一个默认区域
        default_area = Area(
            area_id="default_area", name="起始区域", description="一个基本的起始区域"
        )
        self.add_area(default_area)

        # 创建起始房间
        start_room = Room(
            room_id="start_room",
            name="起始房间",
            description="你站在一个简陋的房间里。这是游戏的起点。",
        )
        start_room.area_id = "default_area"
        start_room.set_property("safe", True)
        start_room.set_property("canRest", True)

        # 创建第二个房间
        second_room = Room(
            room_id="second_room",
            name="相邻房间",
            description="这是另一个房间，与起始房间相连。",
        )
        second_room.area_id = "default_area"
        second_room.set_property("safe", True)
        second_room.set_property("canRest", True)

        # 设置房间连接
        start_room.add_exit("east", "second_room")
        second_room.add_exit("west", "start_room")

        # 添加房间到世界
        self.add_room(start_room)
        self.add_room(second_room)

        logger.info("创建最小默认世界完成: 1个区域, 2个房间")

    def to_dict(self) -> Dict:
        """
        将世界数据转换为字典格式

        Returns:
            世界数据的字典表示
        """
        result = {
            "rooms": {room_id: room.to_dict() for room_id, room in self.rooms.items()},
            "areas": {area_id: area.to_dict() for area_id, area in self.areas.items()},
            "teleporters": self.teleporters,
            "time_of_day": self.time_of_day,
            "day_cycle": self.day_cycle,
            "properties": self.properties,
            "statistics": self.get_world_statistics(),
            "last_updated": datetime.now().isoformat(),
        }
        return result

    def save_world_to_file(self, file_path: str) -> bool:
        """
        将世界状态保存到JSON文件

        Args:
            file_path: 保存文件路径

        Returns:
            保存是否成功
        """
        try:
            # 构建地图数据结构
            world_data = {
                "id": "saved_world",
                "name": "保存的世界",
                "desc": f"世界状态保存于 {datetime.now().isoformat()}",
                "areas": [],
            }

            # 将区域和房间数据转换为地图格式
            for area_id, area in self.areas.items():
                area_data = {
                    "id": area_id,
                    "name": area.name,
                    "desc": area.description,
                    "rooms": [],
                }

                # 添加区域内的所有房间
                for room_id in area.rooms:
                    if room_id in self.rooms:
                        room = self.rooms[room_id]
                        room_data = {
                            "id": room.room_id,
                            "name": room.name,
                            "desc": room.description,
                            "exits": room.exits.copy(),
                            "objects": [],  # 简化版本只保存结构
                            "npcs": [],
                            "properties": room.properties.copy(),
                        }
                        area_data["rooms"].append(room_data)

                world_data["areas"].append(area_data)

            # 保存到文件
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(world_data, f, ensure_ascii=False, indent=2)

            logger.info(f"世界状态已保存到: {file_path}")
            return True
        except Exception as e:
            logger.error(f"保存世界状态失败: {str(e)}")
            return False

    class MapCache:
        """地图数据缓存类，用于优化频繁加载的地图数据"""

        def __init__(self):
            self._cache = {}
            self._cache_size = 0
            self._max_size = 5  # 最大缓存5个地图文件
            self._last_accessed = {}

        def get(self, file_path: str) -> Optional[Dict]:
            """
            从缓存获取地图数据

            Args:
                file_path: 地图文件路径

            Returns:
                缓存的地图数据，如果不存在则返回None
            """
            if file_path in self._cache:
                # 更新最后访问时间
                self._last_accessed[file_path] = time.time()
                logger.debug(f"从缓存加载地图: {file_path}")
                return self._cache[file_path]
            return None

        def set(self, file_path: str, map_data: Dict) -> None:
            """
            将地图数据加入缓存

            Args:
                file_path: 地图文件路径
                map_data: 地图数据
            """
            # 如果缓存已满，移除最久未使用的项
            if self._cache_size >= self._max_size and file_path not in self._cache:
                oldest_key = min(self._last_accessed.items(), key=lambda x: x[1])[0]
                self._remove(oldest_key)

            # 添加到缓存
            if file_path not in self._cache:
                self._cache_size += 1

            self._cache[file_path] = map_data
            self._last_accessed[file_path] = time.time()
            logger.debug(
                f"地图已加入缓存: {file_path}, 当前缓存大小: {self._cache_size}/{self._max_size}"
            )

        def _remove(self, file_path: str) -> None:
            """
            从缓存中移除地图数据

            Args:
                file_path: 地图文件路径
            """
            if file_path in self._cache:
                del self._cache[file_path]
                del self._last_accessed[file_path]
                self._cache_size -= 1
                logger.debug(f"地图已从缓存移除: {file_path}")

        def clear(self) -> None:
            """清空缓存"""
            self._cache.clear()
            self._last_accessed.clear()
            self._cache_size = 0
            logger.debug("地图缓存已清空")

    def get_room_info(self, room_id: str) -> Dict:
        """
        获取房间的详细信息，包括连接情况

        Args:
            room_id: 房间ID

        Returns:
            房间详细信息字典
        """
        if room_id not in self.rooms:
            return {"error": "【前面的区域以后再来探索吧】"}

        room = self.rooms[room_id]
        info = room.to_dict()

        # 添加连接状态信息
        connections = {}
        for direction, target_id in room.exits.items():
            connections[direction] = {
                "target_id": target_id,
                "exists": target_id in self.rooms,
                "target_name": (
                    self.rooms[target_id].name
                    if target_id in self.rooms
                    else "未知房间"
                ),
            }

        info["connections"] = connections

        # 添加区域信息
        if room.area_id and room.area_id in self.areas:
            info["area"] = {"id": room.area_id, "name": self.areas[room.area_id].name}

        return info

    @classmethod
    def from_dict(cls, world_data: Dict) -> "World":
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

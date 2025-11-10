"""
NPC类模块
管理NPC的属性、AI行为、对话系统
"""
from typing import Dict, List, Optional, Tuple, Callable
import random
from enum import Enum
from config import cfg


class NPCType(Enum):
    """NPC类型枚举"""
    REGULAR = "regular"      # 普通NPC
    MERCHANT = "merchant"    # 商人
    QUEST_GIVER = "quest_giver"  # 任务发布者
    ENEMY = "enemy"          # 敌人
    TRAINER = "trainer"      # 训练师


class NPC:
    def __init__(self, npc_id: str, name: str, npc_type: NPCType = NPCType.REGULAR):
        # 基本信息
        self.npc_id = npc_id
        self.name = name
        self.type = npc_type
        
        # 核心属性（敌人类型需要，其他类型可选）
        self.health = getattr(cfg.npc, "DEFAULT_HEALTH", 100)
        self.max_health = getattr(cfg.npc, "DEFAULT_HEALTH", 100)
        self.attack = getattr(cfg.npc, "DEFAULT_ATTACK", 10)
        self.defense = getattr(cfg.npc, "DEFAULT_DEFENSE", 5)
        self.level = getattr(cfg.npc, "DEFAULT_LEVEL", 1)
        
        # 位置信息
        self.current_room_id: Optional[str] = None
        
        # 战斗相关
        self.is_in_combat = False
        self.combat_target: Optional[str] = None
        
        # AI行为
        self.aggro_range = cfg.npc.AGGRO_RADIUS  # 仇恨范围（房间数）
        self.is_hostile = npc_type == NPCType.ENEMY
        self.behavior_pattern = getattr(cfg.npc, "DEFAULT_BEHAVIOR", "wander")  # wander, guard, patrol
        
        # 对话系统
        self.dialogues: Dict[str, List[str]] = {}
        self.quests: List[str] = []  # 任务ID列表
        
        # 商人特有
        self.bag: Dict[str, Tuple[str, int, int]] = {}  # {物品ID: (名称, 价格, 数量)}
        
        # 冷却时间（用于AI决策）
        self.action_cooldown = 0
        
        # 死亡状态
        self.is_dead = False
        self.respawn_timer = 0
        self.respawn_time = getattr(cfg.npc, "RESPAWN_TIME", 60)  # 从配置获取复活时间
    
    def take_damage(self, amount: int) -> int:
        """受到伤害"""
        # 计算实际伤害（防御减免）
        actual_damage = max(1, amount - self.defense // 2)
        self.health = max(0, self.health - actual_damage)
        
        # 检查是否死亡
        if self.health == 0:
            self.die()
            
        return actual_damage
    
    def attack_target(self, target) -> int:
        """攻击目标"""
        # 简单的攻击逻辑，后续可以扩展为更复杂的战斗系统
        damage = max(1, self.attack - target.defense // 3)
        return damage
    
    def die(self):
        """NPC死亡处理"""
        self.is_dead = True
        self.is_in_combat = False
        self.combat_target = None
        self.respawn_timer = self.respawn_time
    
    def respawn(self):
        """NPC复活"""
        self.is_dead = False
        self.health = self.max_health
        self.respawn_timer = 0
    
    def update(self):
        """更新NPC状态"""
        if self.is_dead:
            self.respawn_timer -= 1
            if self.respawn_timer <= 0:
                self.respawn()
            return
        
        # 更新冷却时间
        if self.action_cooldown > 0:
            self.action_cooldown -= 1
        
        # AI决策将在World类中调用时实现
    
    def add_dialogue(self, topic: str, responses: List[str]):
        """添加对话内容"""
        self.dialogues[topic] = responses
    
    def set_property(self, property_name: str, value: any):
        """设置NPC属性"""
        # 根据属性名设置不同的属性
        if property_name == "dialogue":
            self.add_dialogue("greeting", [value])
        elif hasattr(self, property_name):
            setattr(self, property_name, value)
    
    def get_dialogue(self, topic: str = "greeting") -> str:
        """获取对话内容，如果没有指定话题则返回问候语"""
        if topic in self.dialogues and self.dialogues[topic]:
            return random.choice(self.dialogues[topic])
        return f"{self.name} 没有回应。"
    
    def add_item_to_bag(self, item_id: str, name: str, price: int, quantity: int = 1):
        """添加物品到NPC库存（商人用）"""
        if item_id in self.bag:
            # 更新数量
            current_name, current_price, current_quantity = self.bag[item_id]
            self.bag[item_id] = (name, price, current_quantity + quantity)
        else:
            self.bag[item_id] = (name, price, quantity)
    
    def remove_item_from_bag(self, item_id: str, quantity: int = 1) -> bool:
        """从NPC库存移除物品"""
        if item_id in self.bag:
            name, price, current_quantity = self.bag[item_id]
            if current_quantity <= quantity:
                del self.bag[item_id]
            else:
                self.bag[item_id] = (name, price, current_quantity - quantity)
            return True
        return False
    
    def get_trade_items(self) -> List[Dict[str, any]]:
        """获取可交易物品列表"""
        if self.type != NPCType.MERCHANT:
            return []
        
        items = []
        for item_id, (name, price, quantity) in self.bag.items():
            items.append({
                "item_id": item_id,
                "name": name,
                "price": price,
                "quantity": quantity
            })
        return items
    
    def make_decision(self, world, player_manager) -> Optional[Callable]:
        """NPC AI决策，返回要执行的动作"""
        if self.is_dead or self.action_cooldown > 0:
            return None
        
        # 根据行为模式做决策
        if self.behavior_pattern == "wander":
            return self._decide_wander(world)
        elif self.behavior_pattern == "guard":
            return self._decide_guard(world, player_manager)
        elif self.behavior_pattern == "patrol":
            return self._decide_patrol(world)
        
        return None
    
    def _decide_wander(self, world) -> Optional[Callable]:
        """随机漫游决策"""
        # 有一定概率移动
        if random.random() < 0.3:  # 30%概率移动
            current_room = world.get_room(self.current_room_id)
            if current_room:
                exits = list(current_room.exits.keys())
                if exits:
                    direction = random.choice(exits)
                    return lambda: world.move_npc(self, direction)
        return None
    
    def _decide_guard(self, world, player_manager) -> Optional[Callable]:
        """守卫决策"""
        # 检查视野范围内是否有玩家
        current_room = world.get_room(self.current_room_id)
        if current_room and self.is_hostile:
            # 简化的检查：只检查当前房间
            for player in player_manager.get_online_players():
                if player.current_room_id == self.current_room_id and not player.is_in_combat:
                    self.combat_target = player.player_id
                    self.is_in_combat = True
                    return lambda: world.start_combat(self, player)
        return None
    
    def _decide_patrol(self, world) -> Optional[Callable]:
        """巡逻决策"""
        # 简单的巡逻逻辑：按固定路线移动
        # 这里可以根据需要实现更复杂的巡逻路径
        current_room = world.get_room(self.current_room_id)
        if current_room:
            exits = list(current_room.exits.keys())
            if exits:
                direction = exits[0]  # 简单实现，总是选择第一个出口
                return lambda: world.move_npc(self, direction)
        return None
    
    def to_dict(self) -> Dict:
        """转换为字典格式，用于存档"""
        return {
            "npc_id": self.npc_id,
            "name": self.name,
            "type": self.type.value,
            "health": self.health,
            "max_health": self.max_health,
            "attack": self.attack,
            "defense": self.defense,
            "level": self.level,
            "current_room_id": self.current_room_id,
            "is_hostile": self.is_hostile,
            "behavior_pattern": self.behavior_pattern,
            "dialogues": self.dialogues,
            "quests": self.quests,
            "bag": self.bag,
            "aggro_range": self.aggro_range
        }
    
    @classmethod
    def from_dict(cls, npc_data: Dict) -> 'NPC':
        """从字典创建NPC对象，用于读档"""
        npc_type = NPCType(npc_data["type"])
        npc = cls(npc_data["npc_id"], npc_data["name"], npc_type)
        npc.health = npc_data["health"]
        npc.max_health = npc_data["max_health"]
        npc.attack = npc_data["attack"]
        npc.defense = npc_data["defense"]
        npc.level = npc_data["level"]
        npc.current_room_id = npc_data["current_room_id"]
        npc.is_hostile = npc_data["is_hostile"]
        npc.behavior_pattern = npc_data["behavior_pattern"]
        npc.dialogues = npc_data["dialogues"]
        npc.quests = npc_data["quests"]
        npc.bag = npc_data["bag"]
        npc.aggro_range = npc_data["aggro_range"]
        return npc


# NPC管理器类
class NPCManager:
    def __init__(self):
        self.npcs: Dict[str, NPC] = {}
    
    def add_npc(self, npc: NPC):
        """添加NPC"""
        self.npcs[npc.npc_id] = npc
    
    def remove_npc(self, npc_id: str) -> bool:
        """移除NPC"""
        if npc_id in self.npcs:
            del self.npcs[npc_id]
            return True
        return False
    
    def get_npc(self, npc_id: str) -> Optional[NPC]:
        """获取NPC"""
        return self.npcs.get(npc_id)
    
    def get_npcs_by_room(self, room_id: str) -> List[NPC]:
        """获取房间中的所有NPC"""
        return [npc for npc in self.npcs.values() 
                if npc.current_room_id == room_id and not npc.is_dead]
    
    def get_enemies_in_room(self, room_id: str) -> List[NPC]:
        """获取房间中的所有敌人"""
        return [npc for npc in self.npcs.values() 
                if npc.current_room_id == room_id 
                and npc.type == NPCType.ENEMY 
                and not npc.is_dead]
    
    def update_all(self):
        """更新所有NPC状态"""
        for npc in self.npcs.values():
            npc.update()
    
    def to_dict(self) -> Dict[str, Dict]:
        """转换所有NPC为字典格式，用于存档"""
        return {npc_id: npc.to_dict() for npc_id, npc in self.npcs.items()}
    
    @classmethod
    def from_dict(cls, npcs_data: Dict[str, Dict]) -> 'NPCManager':
        """从字典创建NPC管理器，用于读档"""
        manager = cls()
        for npc_id, npc_data in npcs_data.items():
            npc = NPC.from_dict(npc_data)
            manager.add_npc(npc)
        return manager
    
    def create_npc(self, name: str, npc_type: str, description: str, current_room_id: str) -> NPC:
        """创建新NPC并添加到管理器"""
        # 生成NPC ID
        import uuid
        npc_id = f"npc_{uuid.uuid4().hex[:8]}"
        
        # 转换类型字符串为枚举
        type_enum = NPCType(npc_type)
        
        # 创建NPC
        npc = NPC(npc_id, name, type_enum)
        npc.current_room_id = current_room_id
        
        # 添加到管理器
        self.add_npc(npc)
        
        # 添加描述作为默认对话
        if description:
            npc.add_dialogue("greeting", [description])
        
        return npc
    
    def get_npcs(self) -> List[NPC]:
        """获取所有NPC列表"""
        return list(self.npcs.values())
    
    def update_all_npcs(self, world):
        """更新所有NPC状态并执行AI决策"""
        # 这里可以实现更复杂的NPC管理逻辑
        self.update_all()
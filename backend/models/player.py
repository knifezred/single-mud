
import json
import time
from typing import Dict, List, Optional, Any, Tuple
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
    """玩家类 - 修仙主题增强版"""
    
    # 修仙境界列表
    CULTIVATION_REALMS = [
        "凡人", "练气", "筑基", "金丹", "元婴", "化神", 
        "炼虚", "合体", "大乘", "渡劫", "真仙", "金仙", "道祖"
    ]
    
    # 灵根类型
    SPIRITUAL_ROOTS = ["金", "木", "水", "火", "土", "雷", "风"]
    
    # 道途类型
    DAO_PATHS = ["正道", "魔道", "妖道", "佛道", "鬼道", "剑修"]
    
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
        
        # 创建时间和最后活动时间
        self.creation_time = time.time()
        self.last_activity_time = time.time()

        # 核心属性 - 使用传入的默认值而非硬编码配置
        self.health = default_health
        self.max_health = default_health
        self.mana = default_mana  # 可复用为法力/真元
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
        
        # ======== 修仙主题属性 ========
        
        # 境界与修为
        self.cultivation_level = 0  # 对应CULTIVATION_REALMS的索引
        self.cultivation_progress = 0  # 当前境界的修为进度
        self.cultivation_needed = 1000  # 当前境界升级所需修为
        
        # 灵气/真元系统
        self.qi = 0  # 灵气储量
        self.max_qi = 100  # 最大灵气储量
        self.qi_regen_rate = 5  # 每秒灵气恢复速度
        
        # 灵根系统
        self.spiritual_roots = {}  # 灵根类型: 资质值 {"金": 80, "木": 60}
        self.spiritual_root_purity = 0  # 灵根纯净度 (0-100)
        self.main_element = None  # 主灵根元素
        
        # 道途选择
        self.dao_path = None  # 道途方向
        self.dao_understanding = 0  # 道途领悟度
        
        # 功法系统
        self.cultivation_methods = {}  # {功法名称: {等级, 熟练度, 效果}}
        self.spells = {}  # {法术名称: {等级, 消耗, 冷却}}
        self.special_abilities = {}  # 特殊能力
        
        # 修仙资源
        self.spirit_stones = 0  # 灵石
        self.herbs = {}  # 草药 {名称: 数量}
        self.materials = {}  # 材料 {名称: 数量}
        self.artifacts = []  # 法宝列表
        
        # 仙缘与气运
        self.fortune = 50  # 气运值 (影响各种概率)
        self.karma = 0  # 因果业力 (影响机缘和天劫强度)
        self.fate_encounters = []  # 机缘记录
        
        # 修仙副业
        self.alchemy_level = 0  # 炼丹等级
        self.refining_level = 0  # 炼器等级
        self.talismans_level = 0  # 制符等级
        self.formation_level = 0  # 阵法等级
        
        # 储物系统
        self.interspatial_bag = {  # 储物袋
            "items": [],  # 物品列表
            "capacity": 100,  # 容量
            "quality": 1  # 品质等级，影响容量和稳固度
        }
        
        # 修炼状态
        self.is_meditating = False  # 是否在打坐
        self.meditation_start_time = None
        self.current_cultivation_method = None  # 当前主修功法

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
    
    # ======== 修仙主题方法 ========
    
    def get_cultivation_realm(self) -> str:
        """获取当前修仙境界名称"""
        idx = min(self.cultivation_level, len(self.CULTIVATION_REALMS) - 1)
        return self.CULTIVATION_REALMS[idx]
    
    def cultivate(self, amount: float, method_bonus: float = 1.0) -> float:
        """进行修炼，增加修为
        
        Args:
            amount: 基础增加的修为
            method_bonus: 功法加成倍数
            
        Returns:
            float: 实际增加的修为
        """
        # 计算实际增加的修为
        actual_cultivation = amount * method_bonus * (1 + self.fortune / 1000)
        
        # 更新修为进度
        self.cultivation_progress += actual_cultivation
        self.unsaved_changes = True
        
        # 检查是否突破境界
        breakthrough = False
        while self.cultivation_progress >= self.cultivation_needed and self.cultivation_level < len(self.CULTIVATION_REALMS) - 1:
            self.cultivation_progress -= self.cultivation_needed
            breakthrough = self.breakthrough_realm()
        
        return actual_cultivation
    
    def breakthrough_realm(self) -> bool:
        """突破当前境界
        
        Returns:
            bool: 是否突破成功
        """
        if self.cultivation_level >= len(self.CULTIVATION_REALMS) - 1:
            return False
        
        # 计算突破成功率 (基础成功率 + 气运加成)
        base_success_rate = 0.6
        fortune_bonus = self.fortune / 1000
        success_rate = min(base_success_rate + fortune_bonus, 0.95)
        
        # 检查是否成功突破
        import random
        if random.random() < success_rate:
            self.cultivation_level += 1
            
            # 境界提升带来的属性增强
            enhancement_factor = 1.5 + (self.cultivation_level * 0.1)
            self.max_health = int(self.max_health * enhancement_factor)
            self.health = self.max_health
            self.max_mana = int(self.max_mana * enhancement_factor)
            self.mana = self.max_mana
            self.max_qi = int(self.max_qi * enhancement_factor)
            self.qi = self.max_qi
            
            # 更新下一级所需修为
            self.cultivation_needed = int(self.cultivation_needed * 2.5)
            
            # 发布突破事件
            publish_event(
                EVENTS['player:realm_breakthrough'],
                player_id=self.player_id,
                new_realm=self.get_cultivation_realm(),
                old_level=self.cultivation_level - 1,
                new_level=self.cultivation_level
            )
            
            return True
        else:
            # 突破失败，消耗部分修为和气运
            self.cultivation_progress = int(self.cultivation_progress * 0.5)
            self.fortune = max(0, self.fortune - 5)
            
            # 发布突破失败事件
            publish_event(
                EVENTS['player:realm_breakthrough_failed'],
                player_id=self.player_id,
                current_realm=self.get_cultivation_realm()
            )
            
            return False
    
    def start_meditation(self, method: str = None) -> bool:
        """开始打坐修炼
        
        Args:
            method: 使用的修炼功法
            
        Returns:
            bool: 是否开始成功
        """
        if self.is_meditating:
            return False
        
        self.is_meditating = True
        self.meditation_start_time = time.time()
        self.current_cultivation_method = method
        
        # 发布打坐开始事件
        publish_event(
            EVENTS['player:meditation_start'],
            player_id=self.player_id,
            method=method
        )
        
        return True
    
    def stop_meditation(self) -> Tuple[float, float]:
        """停止打坐修炼
        
        Returns:
            Tuple[float, float]: (打坐持续时间, 获得的修为)
        """
        if not self.is_meditating or not self.meditation_start_time:
            return 0, 0
        
        # 计算打坐时间
        meditate_time = time.time() - self.meditation_start_time
        
        # 计算获得的修为
        base_cultivation = meditate_time * 2  # 基础每秒2点修为
        
        # 功法加成
        method_bonus = 1.0
        if self.current_cultivation_method and self.current_cultivation_method in self.cultivation_methods:
            method_level = self.cultivation_methods[self.current_cultivation_method].get('level', 1)
            method_bonus = 1.0 + (method_level * 0.1)
        
        # 灵根加成
        if self.main_element:
            method_bonus *= 1.1
        
        # 计算实际获得的修为
        gained_cultivation = self.cultivate(base_cultivation, method_bonus)
        
        # 重置修炼状态
        self.is_meditating = False
        self.meditation_start_time = None
        
        # 发布打坐结束事件
        publish_event(
            EVENTS['player:meditation_stop'],
            player_id=self.player_id,
            duration=meditate_time,
            cultivation_gained=gained_cultivation
        )
        
        return meditate_time, gained_cultivation
    
    def add_spiritual_root(self, element: str, quality: int):
        """添加或提升灵根资质
        
        Args:
            element: 灵根元素
            quality: 灵根资质值
        """
        if element not in self.SPIRITUAL_ROOTS:
            return
        
        self.spiritual_roots[element] = quality
        self.unsaved_changes = True
        
        # 更新主灵根
        if not self.main_element or quality > self.spiritual_roots.get(self.main_element, 0):
            self.main_element = element
    
    def choose_dao_path(self, dao_path: str) -> bool:
        """选择道途
        
        Args:
            dao_path: 道途类型
            
        Returns:
            bool: 是否选择成功
        """
        if dao_path not in self.DAO_PATHS or self.dao_path:
            return False
        
        self.dao_path = dao_path
        self.dao_understanding = 0
        self.unsaved_changes = True
        
        # 根据道途获得初始加成
        if dao_path == "剑修":
            self.attack += 5
        elif dao_path == "佛道":
            self.defense += 5
        elif dao_path == "魔道":
            self.mana += 20
        
        return True
    
    def add_cultivation_method(self, method_name: str, base_info: Dict[str, Any]):
        """学习修炼功法
        
        Args:
            method_name: 功法名称
            base_info: 功法基础信息
        """
        self.cultivation_methods[method_name] = {
            "level": 1,
            "proficiency": 0,
            "max_proficiency": 1000,
            "effects": base_info.get("effects", {})
        }
        self.unsaved_changes = True
    
    def learn_spell(self, spell_name: str, spell_info: Dict[str, Any]):
        """学习法术
        
        Args:
            spell_name: 法术名称
            spell_info: 法术信息
        """
        self.spells[spell_name] = {
            "level": 1,
            "cost": spell_info.get("cost", 10),
            "cooldown": spell_info.get("cooldown", 5),
            "last_used": 0,
            "effects": spell_info.get("effects", {})
        }
        self.unsaved_changes = True
    
    def use_spell(self, spell_name: str, target=None) -> bool:
        """使用法术
        
        Args:
            spell_name: 法术名称
            target: 目标
            
        Returns:
            bool: 是否释放成功
        """
        if spell_name not in self.spells:
            return False
        
        spell = self.spells[spell_name]
        current_time = time.time()
        
        # 检查冷却
        if current_time - spell["last_used"] < spell["cooldown"]:
            return False
        
        # 检查灵气/法力消耗
        if self.mana < spell["cost"]:
            return False
        
        # 消耗法力
        self.use_mana(spell["cost"])
        
        # 更新使用时间
        spell["last_used"] = current_time
        
        # 增加熟练度
        spell["level"] = min(spell["level"] + 0.01, 10)  # 上限10级
        
        # 发布法术释放事件
        publish_event(
            EVENTS['player:cast_spell'],
            player_id=self.player_id,
            spell_name=spell_name,
            target=target
        )
        
        return True
    
    def add_artifact(self, artifact_info: Dict[str, Any]):
        """获得法宝
        
        Args:
            artifact_info: 法宝信息
        """
        self.artifacts.append(artifact_info)
        self.unsaved_changes = True
    
    def refine_artifact(self, artifact_index: int, materials: Dict[str, int]) -> bool:
        """炼器
        
        Args:
            artifact_index: 要炼制的法宝索引
            materials: 所需材料
            
        Returns:
            bool: 是否炼制成功
        """
        # 检查材料是否足够
        for material, required_amount in materials.items():
            if self.materials.get(material, 0) < required_amount:
                return False
        
        # 扣除材料
        for material, required_amount in materials.items():
            self.materials[material] -= required_amount
        
        # 计算成功率
        base_success = 0.7 + (self.refining_level * 0.03)
        fortune_bonus = self.fortune / 1000
        success_rate = min(base_success + fortune_bonus, 0.95)
        
        import random
        if random.random() < success_rate:
            # 炼制成功
            if artifact_index < len(self.artifacts):
                # 提升现有法宝品质
                self.artifacts[artifact_index]["quality"] = min(
                    self.artifacts[artifact_index].get("quality", 1) + 1,
                    10
                )
                
                # 提升炼器等级
                self.refining_level = min(self.refining_level + 0.5, 10)
                
                return True
        
        return False
    
    def refine_pill(self, pill_type: str, ingredients: Dict[str, int]) -> bool:
        """炼丹
        
        Args:
            pill_type: 丹药类型
            ingredients: 所需材料
            
        Returns:
            bool: 是否炼制成功
        """
        # 检查材料是否足够
        for herb, required_amount in ingredients.items():
            if self.herbs.get(herb, 0) < required_amount:
                return False
        
        # 扣除材料
        for herb, required_amount in ingredients.items():
            self.herbs[herb] -= required_amount
        
        # 计算成功率
        base_success = 0.6 + (self.alchemy_level * 0.04)
        fortune_bonus = self.fortune / 1000
        success_rate = min(base_success + fortune_bonus, 0.95)
        
        import random
        if random.random() < success_rate:
            # 炼丹成功
            pill_quality = random.randint(1, 10)
            
            # 提升炼丹等级
            self.alchemy_level = min(self.alchemy_level + 0.8, 10)
            
            # 添加丹药到储物袋
            self.interspatial_bag["items"].append({
                "type": "pill",
                "name": pill_type,
                "quality": pill_quality
            })
            
            return True
        
        return False
    
    def increase_fortune(self, amount: int):
        """增加气运值
        
        Args:
            amount: 增加的气运值
        """
        self.fortune = min(self.fortune + amount, 100)
        self.unsaved_changes = True
    
    def increase_karma(self, amount: int):
        """增加因果业力
        
        Args:
            amount: 增加的业力值
        """
        self.karma += amount
        self.unsaved_changes = True
    
    def update_activity_time(self):
        """更新最后活动时间"""
        self.last_activity_time = time.time()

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
            "version": "1.1",  # 数据版本，用于未来兼容性
            # 修仙主题属性
            "creation_time": self.creation_time,
            "last_activity_time": self.last_activity_time,
            "cultivation_level": self.cultivation_level,
            "cultivation_progress": self.cultivation_progress,
            "cultivation_needed": self.cultivation_needed,
            "qi": self.qi,
            "max_qi": self.max_qi,
            "qi_regen_rate": self.qi_regen_rate,
            "spiritual_roots": self.spiritual_roots,
            "spiritual_root_purity": self.spiritual_root_purity,
            "main_element": self.main_element,
            "dao_path": self.dao_path,
            "dao_understanding": self.dao_understanding,
            "cultivation_methods": self.cultivation_methods,
            "spells": self.spells,
            "special_abilities": self.special_abilities,
            "spirit_stones": self.spirit_stones,
            "herbs": self.herbs,
            "materials": self.materials,
            "artifacts": self.artifacts,
            "fortune": self.fortune,
            "karma": self.karma,
            "alchemy_level": self.alchemy_level,
            "refining_level": self.refining_level,
            "talismans_level": self.talismans_level,
            "formation_level": self.formation_level,
            "interspatial_bag": self.interspatial_bag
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
        
        # 加载修仙主题属性（版本兼容处理）
        if player_data.get("version", "1.0") >= "1.1" or "cultivation_level" in player_data:
            player.creation_time = player_data.get("creation_time", time.time())
            player.last_activity_time = player_data.get("last_activity_time", time.time())
            player.cultivation_level = player_data.get("cultivation_level", 0)
            player.cultivation_progress = player_data.get("cultivation_progress", 0)
            player.cultivation_needed = player_data.get("cultivation_needed", 1000)
            player.qi = player_data.get("qi", 0)
            player.max_qi = player_data.get("max_qi", 100)
            player.qi_regen_rate = player_data.get("qi_regen_rate", 5)
            player.spiritual_roots = player_data.get("spiritual_roots", {})
            player.spiritual_root_purity = player_data.get("spiritual_root_purity", 0)
            player.main_element = player_data.get("main_element", None)
            player.dao_path = player_data.get("dao_path", None)
            player.dao_understanding = player_data.get("dao_understanding", 0)
            player.cultivation_methods = player_data.get("cultivation_methods", {})
            player.spells = player_data.get("spells", {})
            player.special_abilities = player_data.get("special_abilities", {})
            player.spirit_stones = player_data.get("spirit_stones", 0)
            player.herbs = player_data.get("herbs", {})
            player.materials = player_data.get("materials", {})
            player.artifacts = player_data.get("artifacts", [])
            player.fortune = player_data.get("fortune", 50)
            player.karma = player_data.get("karma", 0)
            player.alchemy_level = player_data.get("alchemy_level", 0)
            player.refining_level = player_data.get("refining_level", 0)
            player.talismans_level = player_data.get("talismans_level", 0)
            player.formation_level = player_data.get("formation_level", 0)
            player.interspatial_bag = player_data.get("interspatial_bag", {
                "items": [],
                "capacity": 100,
                "quality": 1
            })
        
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

"""
随机数工具模块
提供游戏中使用的随机数生成、概率计算等功能
"""
import random
import math
import logging
from typing import List, Tuple, Optional, Dict, Any, TypeVar, Callable
import config

# 获取模块日志器
logger = logging.getLogger(__name__)

T = TypeVar('T')


class RandomUtils:
    """随机数工具类"""
    
    @classmethod
    def initialize_seed(cls, seed: Optional[int] = None) -> int:
        """初始化随机种子
        
        Args:
            seed: 随机种子，如果为None则使用系统随机种子
            
        Returns:
            int: 实际使用的种子
        """
        # 使用配置文件中的默认种子或传入的值
        if seed is None:
            seed = getattr(config.cfg.game, 'DEFAULT_RANDOM_SEED', None)
        
        # 如果仍然为None，则使用系统随机种子
        if seed is None:
            seed = random.randrange(0, 2**32)
        
        # 设置种子
        random.seed(seed)
        
        return seed
    
    @classmethod
    def roll_dice(cls, dice_str: str) -> int:
        """掷骰子（支持D&D风格的骰子表示法）
        
        Args:
            dice_str: 骰子表达式，如 "1d6", "2d8+4", "3d10-2"
            
        Returns:
            int: 掷骰子的结果
        """
        try:
            # 解析骰子表达式
            # 支持的格式：XdY+Z, XdY-Z, XdY
            parts = dice_str.lower().split('+')
            if len(parts) == 2:
                dice_part, modifier = parts
                modifier = int(modifier)
            else:
                parts = dice_str.lower().split('-')
                if len(parts) == 2:
                    dice_part, modifier = parts
                    modifier = -int(modifier)
                else:
                    dice_part = parts[0]
                    modifier = 0
            
            # 解析骰子数量和面数
            num_dice, num_sides = map(int, dice_part.split('d'))
            
            # 掷骰子
            result = 0
            for _ in range(num_dice):
                result += random.randint(1, num_sides)
            
            # 添加修正值
            result += modifier
            
            return result
            
        except (ValueError, IndexError):
            # 如果解析失败，返回0
            return 0
    
    @classmethod
    def random_range(cls, min_val: float, max_val: float) -> float:
        """生成指定范围内的随机浮点数
        
        Args:
            min_val: 最小值
            max_val: 最大值
            
        Returns:
            float: 随机浮点数
        """
        return random.uniform(min_val, max_val)
    
    @classmethod
    def random_int(cls, min_val: int, max_val: int) -> int:
        """生成指定范围内的随机整数
        
        Args:
            min_val: 最小值（包含）
            max_val: 最大值（包含）
            
        Returns:
            int: 随机整数
        """
        return random.randint(min_val, max_val)
    
    @classmethod
    def weighted_random_choice(cls, choices: List[Tuple[T, float]]) -> T:
        """根据权重随机选择
        
        Args:
            choices: (选项, 权重) 元组列表
            
        Returns:
            T: 选中的选项
        """
        # 计算所有权重的总和
        total_weight = sum(weight for _, weight in choices)
        
        # 如果所有权重都是0，使用均匀分布
        if total_weight == 0:
            return random.choice([choice for choice, _ in choices])
        
        # 生成随机值
        random_value = random.uniform(0, total_weight)
        
        # 选择选项
        current_weight = 0
        for choice, weight in choices:
            current_weight += weight
            if random_value <= current_weight:
                return choice
        
        # 以防万一，返回最后一个选项
        return choices[-1][0]
    
    @classmethod
    def calculate_drop_probability(cls, base_chance: float, 
                                 player_luck: float = 0, 
                                 monster_level: int = 1, 
                                 player_level: int = 1) -> float:
        """计算物品掉落概率
        
        Args:
            base_chance: 基础掉落概率（0.0-1.0）
            player_luck: 玩家运气值
            monster_level: 怪物等级
            player_level: 玩家等级
            
        Returns:
            float: 最终掉落概率
        """
        # 从配置中获取参数
        luck_factor = getattr(config, 'LUCK_FACTOR', 0.01)  # 运气影响系数
        level_scaling = getattr(config, 'DROP_LEVEL_SCALING', 0.05)  # 等级差影响系数
        
        # 计算等级差影响
        level_diff = player_level - monster_level
        level_bonus = level_diff * level_scaling
        
        # 计算运气影响
        luck_bonus = player_luck * luck_factor
        
        # 计算最终概率
        final_chance = base_chance + luck_bonus + level_bonus
        
        # 限制在合理范围内
        final_chance = max(0.0, min(1.0, final_chance))
        
        return final_chance
    
    @classmethod
    def check_probability(cls, probability: float) -> bool:
        """检查事件是否发生
        
        Args:
            probability: 事件发生的概率（0.0-1.0）
            
        Returns:
            bool: 事件是否发生
        """
        # 限制概率在合理范围内
        probability = max(0.0, min(1.0, probability))
        return random.random() < probability
    
    @classmethod
    def shuffle_list(cls, items: List[T]) -> List[T]:
        """随机打乱列表
        
        Args:
            items: 要打乱的列表
            
        Returns:
            List[T]: 打乱后的列表（注意：原列表也会被修改）
        """
        # 创建副本以避免修改原列表
        shuffled = items.copy()
        random.shuffle(shuffled)
        return shuffled
    
    @classmethod
    def sample_without_replacement(cls, items: List[T], k: int) -> List[T]:
        """从列表中随机抽取k个元素（无放回）
        
        Args:
            items: 源列表
            k: 抽取数量
            
        Returns:
            List[T]: 抽取的元素列表
        """
        # 确保k不超过列表长度
        k = min(k, len(items))
        return random.sample(items, k)
    
    @classmethod
    def generate_gaussian(cls, mean: float, std_dev: float) -> float:
        """生成高斯分布的随机数
        
        Args:
            mean: 均值
            std_dev: 标准差
            
        Returns:
            float: 随机数
        """
        return random.gauss(mean, std_dev)
    
    @classmethod
    def generate_exponential(cls, lambd: float = 1.0) -> float:
        """生成指数分布的随机数
        
        Args:
            lambd: 率参数（1/均值）
            
        Returns:
            float: 随机数
        """
        return random.expovariate(lambd)
    
    @classmethod
    def generate_poisson(cls, lambd: float = 1.0) -> int:
        """生成泊松分布的随机数
        
        Args:
            lambd: 均值
            
        Returns:
            int: 随机数
        """
        # 简单的泊松分布生成算法
        if lambd < 0:
            raise ValueError("lambd must be non-negative")
        
        k = 0
        p = 1.0
        L = math.exp(-lambd)
        
        while p > L:
            k += 1
            p *= random.random()
        
        return k - 1
    
    @classmethod
    def generate_random_name(cls, syllables: int = 2, 
                           consonants: str = None, 
                           vowels: str = None) -> str:
        """生成随机名称
        
        Args:
            syllables: 音节数量
            consonants: 辅音字符集
            vowels: 元音字符集
            
        Returns:
            str: 随机名称
        """
        # 使用默认字符集
        if consonants is None:
            consonants = 'bcdfghjklmnpqrstvwxyz'
        if vowels is None:
            vowels = 'aeiou'
        
        # 生成名称
        name = ''
        for i in range(syllables):
            # 添加辅音
            name += random.choice(consonants)
            # 添加元音
            name += random.choice(vowels)
            # 可能添加第二个辅音（除了最后一个音节）
            if i < syllables - 1 and random.random() < 0.7:
                name += random.choice(consonants)
        
        # 首字母大写
        return name.capitalize()
    
    @classmethod
    def calculate_critical_hit_chance(cls, base_chance: float, 
                                    dexterity: float = 0, 
                                    luck: float = 0) -> float:
        """计算暴击概率
        
        Args:
            base_chance: 基础暴击概率（0.0-1.0）
            dexterity: 敏捷属性
            luck: 运气属性
            
        Returns:
            float: 最终暴击概率
        """
        # 从配置中获取参数
        dex_factor = getattr(config, 'DEX_CRIT_FACTOR', 0.01)  # 敏捷影响系数
        luck_factor = getattr(config, 'LUCK_CRIT_FACTOR', 0.02)  # 运气影响系数
        max_crit_chance = getattr(config, 'MAX_CRIT_CHANCE', 0.5)  # 最大暴击概率
        
        # 计算属性加成
        dex_bonus = dexterity * dex_factor
        luck_bonus = luck * luck_factor
        
        # 计算最终概率
        final_chance = base_chance + dex_bonus + luck_bonus
        
        # 限制在合理范围内
        final_chance = max(0.0, min(max_crit_chance, final_chance))
        
        return final_chance
    
    @classmethod
    def generate_random_direction(cls, directions: List[str] = None) -> str:
        """生成随机方向
        
        Args:
            directions: 可选方向列表
            
        Returns:
            str: 随机方向
        """
        # 使用默认方向
        if directions is None:
            directions = ['north', 'south', 'east', 'west', 'up', 'down']
        
        return random.choice(directions)
    
    @classmethod
    def calculate_success_rate(cls, skill_level: int, 
                             difficulty: int, 
                             luck: float = 0) -> float:
        """计算技能成功率
        
        Args:
            skill_level: 技能等级
            difficulty: 难度等级
            luck: 运气值
            
        Returns:
            float: 成功概率
        """
        # 基础计算：技能等级与难度的比率
        ratio = skill_level / max(1, difficulty)  # 避免除零
        
        # 转换为概率（Sigmoid函数）
        base_probability = 1 / (1 + math.exp(-3 * (ratio - 0.8)))
        
        # 运气加成
        luck_bonus = luck * 0.01
        
        # 最终概率
        final_probability = base_probability + luck_bonus
        
        # 限制在合理范围内
        final_probability = max(0.05, min(0.95, final_probability))
        
        return final_probability
    
    @classmethod
    def generate_random_encounter(cls, encounter_table: List[Tuple[Any, float, int, int]],
                                player_level: int) -> Optional[Any]:
        """生成随机遭遇
        
        Args:
            encounter_table: (遭遇对象, 基础概率, 最低等级, 最高等级) 元组列表
            player_level: 玩家等级
            
        Returns:
            Any or None: 遭遇对象
        """
        # 过滤出适合玩家等级的遭遇
        available_encounters = []
        for encounter, probability, min_level, max_level in encounter_table:
            if min_level <= player_level <= max_level:
                # 根据玩家等级调整概率
                level_factor = 1.0
                if max_level > min_level:
                    # 在等级范围内线性调整概率
                    relative_level = (player_level - min_level) / (max_level - min_level)
                    # 稍微偏向于接近玩家等级的遭遇
                    level_factor = 0.5 + 0.5 * relative_level
                
                adjusted_probability = probability * level_factor
                available_encounters.append((encounter, adjusted_probability))
        
        # 如果没有可用的遭遇，返回None
        if not available_encounters:
            return None
        
        # 根据调整后的概率选择遭遇
        return cls.weighted_random_choice(available_encounters)


# 随机事件系统
class RandomEventSystem:
    """随机事件系统"""
    
    def __init__(self, seed: Optional[int] = None):
        # 初始化随机种子
        self.seed = RandomUtils.initialize_seed(seed)
        
        # 事件注册
        self.events: Dict[str, List[Tuple[Callable, float]]] = {}
        
        # 事件历史
        self.event_history = []
    
    def register_event(self, event_type: str, callback: Callable, probability: float) -> None:
        """注册随机事件
        
        Args:
            event_type: 事件类型
            callback: 事件回调函数
            probability: 事件概率
        """
        # 如果事件类型不存在，创建它
        if event_type not in self.events:
            self.events[event_type] = []
        
        # 添加事件
        self.events[event_type].append((callback, probability))
    
    def trigger_random_event(self, event_type: str, *args, **kwargs) -> Optional[Any]:
        """触发随机事件
        
        Args:
            event_type: 事件类型
            *args: 传递给回调的位置参数
            **kwargs: 传递给回调的关键字参数
            
        Returns:
            Any or None: 事件回调的返回值
        """
        # 检查是否有该类型的事件
        if event_type not in self.events or not self.events[event_type]:
            return None
        
        # 遍历所有事件，检查是否触发
        for callback, probability in self.events[event_type]:
            if RandomUtils.check_probability(probability):
                # 执行事件
                result = callback(*args, **kwargs)
                
                # 记录事件
                self.event_history.append({
                    'type': event_type,
                    'callback': callback.__name__,  # 只记录函数名
                    'result': str(result)[:100]  # 只记录结果的前100个字符
                })
                
                # 限制历史记录长度
                max_history = getattr(config, 'MAX_EVENT_HISTORY', 100)
                if len(self.event_history) > max_history:
                    self.event_history = self.event_history[-max_history:]
                
                return result
        
        return None
    
    def get_event_history(self, limit: int = None) -> List[Dict[str, str]]:
        """获取事件历史
        
        Args:
            limit: 返回的历史记录数量限制
            
        Returns:
            List[Dict[str, str]]: 事件历史记录
        """
        if limit is not None:
            return self.event_history[-limit:]
        return self.event_history
    
    def clear_event_history(self) -> None:
        """清除事件历史"""
        self.event_history = []


# 全局随机事件系统实例
_random_event_system = None

def get_random_event_system() -> RandomEventSystem:
    """获取随机事件系统实例
    
    Returns:
        RandomEventSystem: 随机事件系统
    """
    global _random_event_system
    
    if _random_event_system is None:
        _random_event_system = RandomEventSystem()
    
    return _random_event_system


# 快捷函数
def roll_chance(probability: float) -> bool:
    """快捷函数：检查概率
    
    Args:
        probability: 概率（0.0-1.0）
        
    Returns:
        bool: 是否成功
    """
    return RandomUtils.check_probability(probability)


def roll_d(dice: str) -> int:
    """快捷函数：掷骰子
    
    Args:
        dice: 骰子表达式，如 "1d6"
        
    Returns:
        int: 结果
    """
    return RandomUtils.roll_dice(dice)


def random_choice(items: List[T], weights: List[float] = None) -> T:
    """带权重的随机选择
    
    Args:
        items: 选项列表
        weights: 权重列表
        
    Returns:
        T: 选中的选项
    """
    if weights is None:
        return random.choice(items)
    
    # 创建 (选项, 权重) 元组列表
    choices = list(zip(items, weights))
    return RandomUtils.weighted_random_choice(choices)


# 测试示例
if __name__ == "__main__":
    # 初始化随机种子
    logger.debug("=== 随机数工具测试 ===")
    seed = RandomUtils.initialize_seed(12345)
    logger.debug(f"初始化随机种子: {seed}")
    
    # 测试掷骰子
    logger.debug("\n=== 掷骰子测试 ===")
    logger.debug(f"1d6 = {RandomUtils.roll_dice('1d6')}")
    logger.debug(f"2d8+4 = {RandomUtils.roll_dice('2d8+4')}")
    logger.debug(f"3d10-2 = {RandomUtils.roll_dice('3d10-2')}")
    
    # 测试权重随机选择
    logger.debug("\n=== 权重随机选择测试 ===")
    choices = [('普通物品', 0.7), ('稀有物品', 0.2), ('传说物品', 0.1)]
    results = {}
    
    # 模拟1000次选择
    for _ in range(1000):
        item = RandomUtils.weighted_random_choice(choices)
        results[item] = results.get(item, 0) + 1
    
    logger.debug("模拟1000次选择的结果:")
    for item, count in results.items():
        logger.debug(f"{item}: {count}次 ({count/10:.1f}%)")
    
    # 测试随机名称生成
    logger.debug("\n=== 随机名称生成测试 ===")
    for i in range(5):
        logger.debug(RandomUtils.generate_random_name(syllables=RandomUtils.random_int(2, 3)))
    
    # 测试随机事件系统
    logger.debug("\n=== 随机事件系统测试 ===")
    event_system = RandomEventSystem()
    
    # 定义一些测试事件
    def find_treasure(): return "你发现了一个宝箱！"
    def encounter_monster(): return "你遭遇了一只怪物！"
    def find_herb(): return "你找到了一株草药。"
    
    # 注册事件
    event_system.register_event('exploration', find_treasure, 0.1)
    event_system.register_event('exploration', encounter_monster, 0.15)
    event_system.register_event('exploration', find_herb, 0.25)
    
    # 测试触发事件
    print("模拟10次探索:")
    for i in range(10):
        result = event_system.trigger_random_event('exploration')
        print(f"探索 {i+1}: {result if result else '什么都没发生'}")
    
    # 显示事件历史
    print("\n事件历史:")
    for event in event_system.get_event_history():
        print(f"类型: {event['type']}, 事件: {event['callback']}, 结果: {event['result']}")
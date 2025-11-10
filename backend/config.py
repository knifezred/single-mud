"""
游戏全局配置模块
使用结构化配置类替代分散的全局变量
保持向后兼容，同时提高代码组织性和可维护性
"""


class ConfigSection:
    """配置节基类"""

    pass


class WebSocketConfig(ConfigSection):
    """WebSocket服务器配置"""

    def __init__(self):
        self.HOST = "0.0.0.0"
        self.PORT = 8765
        self.BUFFER_SIZE = 1024 * 16  # 16KB缓冲区
        self.HEARTBEAT_INTERVAL = 30  # 心跳间隔(秒)
        self.MAX_MESSAGE_SIZE = 1024 * 1024  # 1MB最大消息大小


class GameConfig(ConfigSection):
    """游戏基础设置"""

    def __init__(self):
        self.NAME = "SingleMUD"
        self.VERSION = "0.1.0"
        self.MAX_PLAYERS = 100
        self.DEFAULT_RANDOM_SEED = None  # 默认随机种子（None表示使用系统随机种子）


class WorldConfig(ConfigSection):
    """地图和世界配置"""

    def __init__(self):
        self.MAX_ROOMS = 1000  # 最大房间数量
        self.DEFAULT_ROOM_SIZE = 10  # 默认房间大小
        self.WORLD_SEED = 42  # 世界生成种子
        self.DEFAULT_TIME_OF_DAY = "morning"  # 默认一天中的时间
        self.STARTING_DAY_CYCLE = 0  # 起始天数

class CombatConfig(ConfigSection):
    """战斗系统配置"""

    def __init__(self):
        self.BASE_DAMAGE = 10
        self.CRITICAL_HIT_MULTIPLIER = 2.0
        self.CRITICAL_HIT_CHANCE = 0.1  # 10%暴击几率
        self.MAX_COMBAT_TURNS = 50  # 每场战斗最大回合数
        self.COMBAT_TIMEOUT = 30  # 战斗操作超时时间(秒)


class PlayerConfig(ConfigSection):
    """玩家相关配置"""

    def __init__(self):
        self.DEFAULT_HEALTH = 100
        self.DEFAULT_MANA = 50
        self.DEFAULT_ATTACK = 10
        self.DEFAULT_DEFENSE = 5
        self.MAX_BAG_SIZE = 20  # 最大背包容量
        self.EXP_TO_NEXT_LEVEL = 100  # 升级所需经验值


class AuthConfig(ConfigSection):
    """认证相关配置"""

    def __init__(self):
        # JWT配置
        self.JWT_SECRET_KEY = "7Z9x$qR3#pL2!vB5*kF8&sT1@wG4^mN6%jH7(dZ3)rY0"  # 生产环境中应使用强密钥并从环境变量读取
        self.JWT_ALGORITHM = "HS256"
        self.JWT_EXPIRATION_HOURS = 720  # token有效期(小时)


class NPCConfig(ConfigSection):
    """NPC相关配置"""

    def __init__(self):
        self.MAX_COUNT = 50  # 同时存在的最大NPC数量
        self.AGGRO_RADIUS = 3  # NPC仇恨半径(房间数)
        self.RESPAWN_TIME = 60  # NPC复活时间(秒)
        self.DEFAULT_BEHAVIOR = "wander"  # 默认AI行为模式
        # 基础NPC属性
        self.DEFAULT_HEALTH = 100
        self.DEFAULT_ATTACK = 10
        self.DEFAULT_DEFENSE = 5
        self.DEFAULT_LEVEL = 1
        # 敌人NPC默认属性
        self.DEFAULT_ENEMY_STRENGTH = 5
        self.DEFAULT_ENEMY_AGILITY = 8
        self.DEFAULT_ENEMY_VITALITY = 20
        self.DEFAULT_ENEMY_EXPERIENCE = 100


class ItemConfig(ConfigSection):
    """物品相关配置"""

    def __init__(self):
        self.MAX_COUNT = 200  # 同时存在的最大物品数量
        self.SPAWN_CHANCE = 0.3  # 物品生成概率
        self.DEFAULT_MAX_STACK = 1  # 默认物品堆叠数量
        self.DEFAULT_EQUIPMENT_REQUIREMENTS = {}  # 默认装备需求
        self.DEFAULT_ARMOR_VALUE = 1  # 默认护甲值


class SaveConfig(ConfigSection):
    """存档相关配置"""

    def __init__(self):
        self.DIR = "./saves"
        self.INTERVAL = 300  # 自动存档间隔(秒)
        self.MAX_SAVE_SLOTS = 10


class CommandConfig(ConfigSection):
    """命令相关配置"""

    def __init__(self):
        self.WHITE_LIST_COMMANDS = ["login", "help", "h", "exit", "logout"]


class LogConfig(ConfigSection):
    """日志相关配置"""

    def __init__(self):
        self.LEVEL = "DEBUG"
        self.FILE = "./game.log"


class ConfigManager:
    """配置管理器，聚合所有配置节"""

    def __init__(self):
        self.websocket = WebSocketConfig()
        self.game = GameConfig()
        self.world = WorldConfig()
        self.combat = CombatConfig()
        self.player = PlayerConfig()
        self.auth = AuthConfig()
        self.npc = NPCConfig()
        self.item = ItemConfig()
        self.save = SaveConfig()
        self.command = CommandConfig()
        self.log = LogConfig()


# 创建全局配置管理器实例
cfg = ConfigManager()

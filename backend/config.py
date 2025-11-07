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

        # 默认区域配置
        self.DEFAULT_AREAS = [
            {"area_id": "main", "name": "主区域", "description": "游戏的主要区域"}
        ]

        # 默认房间配置
        self.DEFAULT_ROOMS = [
            {
                "room_id": "room_start",
                "name": "起始大厅",
                "description": "一个宽敞的大厅，墙壁上挂着古老的火把。这里是你的冒险开始的地方。",
                "area_id": "main",
            },
            {
                "room_id": "room_forest",
                "name": "幽暗森林",
                "description": "茂密的树林遮挡了大部分阳光，周围传来各种奇怪的声音。",
                "area_id": "main",
            },
            {
                "room_id": "room_cave",
                "name": "神秘洞穴",
                "description": "一个黑暗潮湿的洞穴，地面上有奇怪的足迹。",
                "area_id": "main",
            },
        ]

        # 默认房间连接配置
        self.DEFAULT_ROOM_CONNECTIONS = [
            {"from_room": "room_start", "direction": "north", "to_room": "room_forest"},
            {"from_room": "room_forest", "direction": "south", "to_room": "room_start"},
            {"from_room": "room_forest", "direction": "north", "to_room": "room_cave"},
            {"from_room": "room_cave", "direction": "south", "to_room": "room_forest"},
        ]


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
        self.LEVEL = "INFO"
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

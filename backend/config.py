"""
游戏全局配置文件
包含地图大小、战斗参数、WebSocket设置等配置项
"""

# WebSocket服务器配置
WS_HOST = "0.0.0.0"
WS_PORT = 8765
WS_BUFFER_SIZE = 1024 * 16  # 16KB缓冲区
WS_HEARTBEAT_INTERVAL = 30  # 心跳间隔(秒)

# 游戏设置
GAME_NAME = "SingleMUD"
GAME_VERSION = "0.1.0"
MAX_PLAYERS = 100

# 地图配置
MAX_ROOMS = 1000  # 最大房间数量
DEFAULT_ROOM_SIZE = 10  # 默认房间大小
WORLD_SEED = 42  # 世界生成种子

# 战斗系统配置
BASE_DAMAGE = 10
CRITICAL_HIT_MULTIPLIER = 2.0
CRITICAL_HIT_CHANCE = 0.1  # 10%暴击几率
MAX_COMBAT_TURNS = 50  # 每场战斗最大回合数
COMBAT_TIMEOUT = 30  # 战斗操作超时时间(秒)

# 玩家配置
DEFAULT_PLAYER_HEALTH = 100
DEFAULT_PLAYER_MANA = 50
DEFAULT_PLAYER_ATTACK = 10
DEFAULT_PLAYER_DEFENSE = 5
MAX_BAG_SIZE = 20  # 最大背包容量

# NPC配置
MAX_NPC_COUNT = 50  # 同时存在的最大NPC数量
NPC_AGGRO_RADIUS = 3  # NPC仇恨半径(房间数)

# 物品配置
MAX_ITEM_COUNT = 200  # 同时存在的最大物品数量
ITEM_SPAWN_CHANCE = 0.3  # 物品生成概率

# 存档配置
SAVE_DIR = "./saves"
SAVE_INTERVAL = 300  # 自动存档间隔(秒)
MAX_SAVE_SLOTS = 10

# 白名单命令
WHITE_LIST_COMMANDS = ["login", "help", "h", "exit", "logout"]

# 日志配置
LOG_LEVEL = "INFO"
LOG_FILE = "./game.log"

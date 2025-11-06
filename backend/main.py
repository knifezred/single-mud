"""
单人称MUD游戏后端主程序
程序入口，负责启动游戏、初始化核心模块和WebSocket服务器
"""
import asyncio
import logging
import sys
import signal

# 添加当前目录到Python路径
sys.path.append('.')

import config
from core.player import PlayerManager
from core.npc import NPCManager
from core.world import World
from core.websocket_server import WebSocketServer


# 设置全局日志配置
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler()
    ]
)

logger = logging.getLogger("Main")


async def main():
    """主程序入口"""
    logger.info("正在启动单人称MUD游戏后端...")
    
    # 加载配置
    logger.info(f"配置加载完成: WebSocket服务器将在 {config.WS_HOST}:{config.WS_PORT} 启动")
    
    # 创建核心游戏对象
    world = World()
    player_manager = PlayerManager()
    npc_manager = NPCManager()
    
    # 初始化世界（创建默认房间和区域）
    world.initialize_default_world()
    logger.info("世界初始化完成，已创建基础地图结构")
    
    # 添加一些NPC到世界中
    add_default_npcs(npc_manager, world)
    logger.info("默认NPC已添加到世界中")
    
    # 创建并初始化WebSocket服务器
    ws_server = WebSocketServer(config)
    ws_server.initialize(player_manager, npc_manager, world)
    
    # 注册信号处理
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, lambda s=sig: asyncio.create_task(shutdown(ws_server, s)))
    
    try:
        # 启动WebSocket服务器
        await ws_server.start()
    except asyncio.CancelledError:
        logger.info("主程序被取消")
    finally:
        logger.info("主程序退出")


def add_default_npcs(npc_manager: NPCManager, world: World):
    """添加默认NPC到世界中"""
    # 在起始房间添加一个商人NPC
    merchant = npc_manager.create_npc(
        name="老商人",
        npc_type="merchant",
        description="一位看起来很友善的老商人，总是带着微笑。",
        current_room_id="room_start"
    )
    merchant.set_property("dialogue", "欢迎来到我的小店！我这里有各种各样的物品。")
    
    # 在森林中添加一个敌人NPC
    goblin = npc_manager.create_npc(
        name="地精",
        npc_type="enemy",
        description="一个丑陋的地精，手持生锈的小刀。",
        current_room_id="room_forest"
    )
    goblin.strength = 5
    goblin.agility = 8
    goblin.vitality = 20
    goblin.experience = 100
    
    # 在洞穴中添加一个神秘NPC
    mage = npc_manager.create_npc(
        name="神秘法师",
        npc_type="quest_giver",
        description="一位穿着华丽长袍的神秘法师，正在研究洞穴中的魔法。",
        current_room_id="room_cave"
    )
    mage.set_property("dialogue", "啊，冒险者！我正在寻找一种稀有材料，你能帮我吗？")


async def shutdown(ws_server: WebSocketServer, signal=None):
    """优雅关闭服务器"""
    sig_name = signal.Signals(signal).name if signal else "Unknown"
    logger.info(f"接收到 {sig_name} 信号，正在关闭服务器...")
    
    # 这里可以添加清理逻辑
    # 例如：保存玩家数据、关闭数据库连接等
    
    # 取消所有任务
    tasks = [t for t in asyncio.all_tasks() if t is not asyncio.current_task()]
    for task in tasks:
        task.cancel()
    
    await asyncio.gather(*tasks, return_exceptions=True)
    logger.info("服务器已关闭")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("程序被用户中断")
    except Exception as e:
        logger.error(f"程序运行出错: {e}")
        sys.exit(1)
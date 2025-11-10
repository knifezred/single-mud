"""
单人称MUD游戏后端主程序
程序入口，负责启动游戏、初始化核心模块和WebSocket服务器
"""

import asyncio
import logging
import sys
import signal

# 添加当前目录到Python路径
sys.path.append(".")

from services.game_service import GameService
from core.events import EventSystem
from managers.player_manager import PlayerManager
from config import cfg


# 设置全局日志配置
log_level = getattr(logging, cfg.log.LEVEL, logging.INFO)
logging.basicConfig(
    level=log_level,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler()],
)

logger = logging.getLogger("Main")

game_service = None


async def main():
    """主程序入口"""
    logger.info("正在启动单人称MUD游戏后端...")
    global game_service

    player_manager = PlayerManager()

    # 初始化游戏服务，注入依赖
    game_service = GameService(player_manager=player_manager)

    game_service.initialize()

    # 注册信号处理
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, lambda s=sig: asyncio.create_task(shutdown(s)))

    try:
        await game_service.start()
    except asyncio.CancelledError:
        logger.info("主程序被取消")
    finally:
        logger.info("主程序退出")


async def shutdown(signal=None):
    """优雅关闭服务器"""
    # 使用字典映射常见信号，避免直接使用枚举可能导致的问题
    signal_names = {
        signal.SIGINT: "SIGINT",
        signal.SIGTERM: "SIGTERM",
        signal.SIGHUP: "SIGHUP",
    }
    sig_name = signal_names.get(signal, "Unknown")
    logger.info(f"接收到 {sig_name} 信号，正在关闭服务器...")
    game_service.shutdown()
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

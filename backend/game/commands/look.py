"""查看命令处理器"""

import logging
from typing import Dict, List, Any
from game.commands.base import CommandHandler
from models.player import Player
# 移除不再使用的导入


class LookCommandHandler(CommandHandler):
    """查看命令处理器"""

    def __init__(self, world):
        self.world = world
        self.logger = logging.getLogger("LookCommandHandler")

    def execute(self, player: Player, args: List[str], **kwargs) -> None:
        """执行查看命令，直接发送房间描述给玩家

        Args:
            player: 玩家对象
            args: 命令参数列表
        """
        self.logger.info(f"玩家 {player.name} 执行查看命令")
        room_description = self.world.get_room_description(
            player.current_room_id, player
        )
        self.logger.info(f"房间描述: {room_description}")
        player.send_message(room_description)

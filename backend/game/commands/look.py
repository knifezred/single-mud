"""查看命令处理器"""
from typing import Dict, List, Any
from game.commands.base import CommandHandler


class LookCommandHandler(CommandHandler):
    """查看命令处理器"""
    
    def __init__(self, world):
        self.world = world
    
    def execute(self, player, args: List[str], **kwargs) -> None:
        """执行查看命令，直接发送房间描述给玩家
        
        Args:
            player: 玩家对象
            args: 命令参数列表
        """
        room_description = self.world.get_room_description(player.current_room_id, player)
        player.send_message(room_description)
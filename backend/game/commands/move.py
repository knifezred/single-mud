"""移动命令处理器"""
from typing import Dict, List, Any
from game.commands.base import CommandHandler


class MoveCommandHandler(CommandHandler):
    """移动命令处理器"""
    
    def __init__(self, world):
        self.world = world
    
    def execute(self, player, args: List[str], **kwargs) -> None:
        """执行移动命令，直接发送移动结果消息给玩家
        
        Args:
            player: 玩家对象
            args: 命令参数列表，第一个参数为移动方向
        """
        if not args:
            player.send_message("请指定移动方向。")
            return
        
        direction = args[0].lower()
        success, message = self.world.move_player(player, direction)
        player.send_message(message)
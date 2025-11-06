"""背包命令处理器"""
from typing import Dict, List, Any
from game.commands.base import CommandHandler


class BagCommandHandler(CommandHandler):
    """查看背包命令处理器"""
    
    def execute(self, player, args: List[str], **kwargs) -> None:
        """执行查看背包命令，发送背包描述给玩家
        
        Args:
            player: 玩家对象
            args: 命令参数列表
        """
        bag_description = player.get_bag_description()
        player.send_message(bag_description)
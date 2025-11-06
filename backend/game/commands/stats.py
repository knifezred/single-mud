"""角色状态命令处理器"""
from typing import Dict, List, Any
from game.commands.base import CommandHandler


class StatsCommandHandler(CommandHandler):
    """查看角色状态命令处理器"""
    
    def execute(self, player, args: List[str], **kwargs) -> None:
        """执行查看角色状态命令，发送角色状态描述给玩家
        
        Args:
            player: 玩家对象
            args: 命令参数列表
        """
        stats_description = player.get_stats_description()
        player.send_message(stats_description)
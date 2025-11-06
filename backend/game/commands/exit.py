"""退出游戏命令处理器"""
from typing import Dict, List, Any
from game.commands.base import CommandHandler


class ExitCommandHandler(CommandHandler):
    """退出游戏命令处理器"""
    
    def execute(self, player, args: List[str], **kwargs) -> None:
        """执行退出游戏命令，发送退出消息给玩家并设置离线状态
        
        Args:
            player: 玩家对象
            args: 命令参数列表
        """
        player.send_message("您已成功退出游戏。")
        player.is_online = False
"""查看在线玩家命令处理器"""
from typing import Dict, List, Any
from game.commands.base import CommandHandler


class WhoCommandHandler(CommandHandler):
    """查看在线玩家命令处理器"""
    
    def __init__(self, player_manager):
        self.player_manager = player_manager
    
    def execute(self, player, args: List[str], **kwargs) -> None:
        """执行查看在线玩家命令，发送在线玩家列表给玩家
        
        Args:
            player: 玩家对象
            args: 命令参数列表
        """
        online_players = self.player_manager.get_online_players()
        player_list = [p.name for p in online_players]
        count = len(player_list)
        
        if count == 0:
            player.send_message("当前没有其他玩家在线。")
        else:
            players_str = ", ".join(player_list)
            player.send_message(f"在线玩家 ({count}): {players_str}")
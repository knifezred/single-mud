"""说话命令处理器"""
from typing import Dict, List, Any
from game.commands.base import CommandHandler


class SayCommandHandler(CommandHandler):
    """说话命令处理器"""
    
    def execute(self, player, args: List[str], **kwargs) -> None:
        """执行说话命令，发送消息给玩家自身和同房间玩家
        
        Args:
            player: 玩家对象
            args: 命令参数列表，包含要说的内容
        """
        if not args:
            player.send_message("你想说什么？")
            return
        
        message = " ".join(args)
        # 发送给自身
        player.send_message(f"你说: {message}")
        
        # 获取world对象（从kwargs或通过其他方式）
        world = kwargs.get('world')
        if world:
            # 广播给同房间的其他玩家
            world.broadcast_to_room(player.current_room_id, f"{player.name}说: {message}", exclude_player_id=player.player_id)
"""帮助命令处理器"""
from typing import Dict, List, Any
from game.commands.base import CommandHandler


class HelpCommandHandler(CommandHandler):
    """帮助命令处理器"""
    
    def execute(self, player, args: List[str], **kwargs) -> None:
        """执行帮助命令，发送帮助信息给玩家
        
        Args:
            player: 玩家对象
            args: 命令参数列表，可选指定要查询的命令
        """
        # 定义命令帮助信息
        commands_help = {
            "look": "look - 查看当前房间",
            "move": "move [方向] - 向指定方向移动",
            "say": "say [消息] - 在房间内说话",
            "who": "who - 查看在线玩家",
            "bag": "bag - 查看背包",
            "stats": "stats - 查看角色状态",
            "exit": "exit - 退出游戏",
            "help": "help [命令] - 查看帮助信息"
        }
        
        if args:
            # 查看特定命令的帮助
            command = args[0].lower()
            if command in commands_help:
                player.send_message(commands_help[command])
            else:
                player.send_message(f"未知命令: {command}")
        else:
            # 显示所有命令帮助
            help_text = "可用命令:\n\n"
            for cmd, desc in commands_help.items():
                help_text += f"  {desc}\n"
            help_text += "\n输入 'help [命令]' 查看特定命令的详细信息"
            player.send_message(help_text)
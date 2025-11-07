"""
游戏指令处理模块
负责所有游戏指令的解析与执行
"""

from typing import Dict, List, Optional, Tuple, Callable, Any
from managers.player_manager import PlayerManager

# 从命令模块导入所有处理器
from game.commands.look import LookCommandHandler
from game.commands.move import MoveCommandHandler
from game.commands.say import SayCommandHandler
from game.commands.who import WhoCommandHandler
from game.commands.help import HelpCommandHandler
from game.commands.bag import BagCommandHandler
from game.commands.stats import StatsCommandHandler
from game.commands.exit import ExitCommandHandler


class GameCommandSystem:
    """游戏命令系统核心类"""

    def __init__(self, world, player_manager: PlayerManager):
        self.world = world
        self.player_manager = player_manager
        self.command_handlers = self._register_command_handlers()
        self.aliases = self._setup_aliases()

    def _register_command_handlers(self) -> Dict[str, any]:
        """注册所有命令处理器"""
        handlers = {
            "look": LookCommandHandler(self.world),
            "move": MoveCommandHandler(self.world),
            "say": SayCommandHandler(),
            "who": WhoCommandHandler(self.player_manager),
            "bag": BagCommandHandler(),
            "stats": StatsCommandHandler(),
            "exit": ExitCommandHandler(),
            "help": HelpCommandHandler(),
        }
        return handlers

    def _setup_aliases(self) -> Dict[str, str]:
        """设置命令别名"""
        return {
            "l": "look",
            "go": "move",
            "s": "say",
            "w": "who",
            "b": "bag",
            "i": "bag",
            "status": "stats",
            "logout": "exit",
            "h": "help",
        }

    def parse_command(self, command_str: str) -> Tuple[str, List[str]]:
        """解析命令字符串为命令和参数"""
        parts = command_str.strip().lower().split()
        if not parts:
            return "", []

        cmd = parts[0]
        args = parts[1:] if len(parts) > 1 else []

        # 处理命令别名
        if cmd in self.aliases:
            cmd = self.aliases[cmd]

        return cmd, args

    def execute_command(self, player_id: str, command_str: str, **kwargs) -> None:
        """执行指定的命令

        Args:
            player_id: 玩家ID
            command_str: 命令字符串
            **kwargs: 额外参数，会传递给命令处理器
        """
        # 获取玩家
        player = self.player_manager.get_player(player_id)
        if not player:
            return

        # 解析命令
        cmd, args = self.parse_command(command_str)

        # 检查命令是否存在
        if cmd not in self.command_handlers:
            player.send_message(f"未知命令: {cmd}")
            return

        # 确保传递world对象给需要它的命令处理器（如say命令）
        if "world" not in kwargs:
            kwargs["world"] = self.world

        # 执行命令
        try:
            handler = self.command_handlers[cmd]
            handler.execute(player, args, **kwargs)
        except Exception as e:
            player.send_message(f"执行命令时出错: {str(e)}")

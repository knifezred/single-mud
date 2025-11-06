"""
游戏指令处理模块
负责所有游戏指令的解析与执行
"""
from typing import Dict, List, Optional, Tuple
from abc import ABC, abstractmethod


class CommandHandler(ABC):
    """命令处理器抽象基类"""
    
    @abstractmethod
    def execute(self, player, args: List[str], **kwargs) -> Dict[str, any]:
        """执行命令并返回结果"""
        pass


class LookCommandHandler(CommandHandler):
    """查看命令处理器"""
    
    def __init__(self, world):
        self.world = world
    
    def execute(self, player, args: List[str], **kwargs) -> Dict[str, any]:
        room_description = self.world.get_room_description(player.current_room_id, player)
        return {
            "success": True,
            "type": "room_description",
            "description": room_description
        }


class MoveCommandHandler(CommandHandler):
    """移动命令处理器"""
    
    def __init__(self, world):
        self.world = world
    
    def execute(self, player, args: List[str], **kwargs) -> Dict[str, any]:
        if not args:
            return {
                "success": False,
                "type": "error",
                "message": "请指定移动方向。"
            }
        
        direction = args[0].lower()
        success, message = self.world.move_player(player, direction)
        return {
            "success": success,
            "type": "move_result",
            "message": message
        }


class SayCommandHandler(CommandHandler):
    """说话命令处理器"""
    
    def execute(self, player, args: List[str], **kwargs) -> Dict[str, any]:
        if not args:
            return {
                "success": False,
                "type": "error",
                "message": "你想说什么？"
            }
        
        message = " ".join(args)
        return {
            "success": True,
            "type": "say",
            "player": player.name,
            "message": message,
            "room_id": player.current_room_id
        }


class WhoCommandHandler(CommandHandler):
    """查看在线玩家命令处理器"""
    
    def __init__(self, player_manager):
        self.player_manager = player_manager
    
    def execute(self, player, args: List[str], **kwargs) -> Dict[str, any]:
        online_players = self.player_manager.get_online_players()
        player_list = [p.name for p in online_players]
        return {
            "success": True,
            "type": "who",
            "players": player_list,
            "count": len(player_list)
        }


class BagCommandHandler(CommandHandler):
    """查看背包命令处理器"""
    
    def execute(self, player, args: List[str], **kwargs) -> Dict[str, any]:
        bag_description = player.get_bag_description()
        return {
            "success": True,
            "type": "bag",
            "description": bag_description
        }


class StatsCommandHandler(CommandHandler):
    """查看状态命令处理器"""
    
    def execute(self, player, args: List[str], **kwargs) -> Dict[str, any]:
        stats = player.get_stats()
        return {
            "success": True,
            "type": "stats",
            "stats": stats
        }


class ExitCommandHandler(CommandHandler):
    """退出游戏命令处理器"""
    
    def execute(self, player, args: List[str], **kwargs) -> Dict[str, any]:
        return {
            "success": True,
            "type": "logout",
            "message": "感谢游玩，再见！",
            "logout": True
        }


class HelpCommandHandler(CommandHandler):
    """帮助命令处理器"""
    
    def execute(self, player, args: List[str], **kwargs) -> Dict[str, any]:
        help_text = """
可用命令：
- login username password - 登录游戏
- help/h - 查看帮助
- look/l - 查看当前房间
- move/go direction - 移动到指定方向
- say/s message - 说话
- who/w - 查看在线玩家
- bag/b - 查看背包
- stats/status - 查看状态
- exit/logout - 退出游戏"""
        
        return {
            "success": True,
            "type": "msg",
            "message": help_text.strip()
        }


class GameCommandSystem:
    """游戏命令系统核心类"""
    
    def __init__(self, world, player_manager):
        self.world = world
        self.player_manager = player_manager
        self.command_handlers = self._register_command_handlers()
        self.aliases = self._setup_aliases()
    
    def _register_command_handlers(self) -> Dict[str, CommandHandler]:
        """注册所有命令处理器"""
        handlers = {
            "look": LookCommandHandler(self.world),
            "move": MoveCommandHandler(self.world),
            "say": SayCommandHandler(),
            "who": WhoCommandHandler(self.player_manager),
            "bag": BagCommandHandler(),
            "stats": StatsCommandHandler(),
            "exit": ExitCommandHandler(),
            "help": HelpCommandHandler()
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
            "h": "help"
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
    
    def execute_command(self, player_id: str, command_str: str, **kwargs) -> Optional[Dict[str, any]]:
        """执行命令并返回结果"""
        # 获取玩家
        player = self.player_manager.get_player(player_id)
        if not player:
            return {
                "success": False,
                "type": "error",
                "message": "玩家不存在或未登录"
            }
        
        # 解析命令
        cmd, args = self.parse_command(command_str)
        
        # 检查命令是否存在
        if cmd not in self.command_handlers:
            return {
                "success": False,
                "type": "error",
                "message": f"未知命令: {cmd}"
            }
        
        # 执行命令
        try:
            handler = self.command_handlers[cmd]
            return handler.execute(player, args, **kwargs)
        except Exception as e:
            return {
                "success": False,
                "type": "error",
                "message": f"执行命令时出错: {str(e)}"
            }
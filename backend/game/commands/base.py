"""命令处理器基础类"""
from abc import ABC, abstractmethod
from typing import Dict, List, Any


class CommandHandler(ABC):
    """命令处理器抽象基类"""
    
    @abstractmethod
    def execute(self, player, args: List[str], **kwargs) -> None:
        """执行命令并通过player.send_message()发送消息
        
        Args:
            player: 玩家对象
            args: 命令参数列表
            **kwargs: 额外参数
        """
        pass
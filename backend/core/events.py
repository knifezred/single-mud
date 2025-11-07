"""
事件系统模块
提供发布-订阅模式的事件处理机制
用于模块间松耦合通信和游戏状态变化通知
"""
from typing import Dict, List, Callable, Any, Optional
import logging

logger = logging.getLogger(__name__)


class EventSystem:
    """事件系统类
    """
    
    def __init__(self):
        # 事件注册表 {event_name: [callbacks]}
        self._event_handlers: Dict[str, List[Callable]] = {}
        # 中间件列表 [middleware_callbacks]
        self._middlewares: List[Callable] = []
    
    def subscribe(self, event_name: str, callback: Callable) -> None:
        """
        订阅事件
        
        Args:
            event_name: 事件名称
            callback: 事件处理函数
        """
        if event_name not in self._event_handlers:
            self._event_handlers[event_name] = []
        self._event_handlers[event_name].append(callback)
    
    def unsubscribe(self, event_name: str, callback: Callable) -> bool:
        """
        取消订阅事件
        
        Args:
            event_name: 事件名称
            callback: 事件处理函数
            
        Returns:
            bool: 是否成功取消订阅
        """
        if event_name in self._event_handlers and callback in self._event_handlers[event_name]:
            self._event_handlers[event_name].remove(callback)
            return True
        return False
    
    def publish(self, event_name: str, **kwargs) -> List[Any]:
        """
        发布事件
        
        Args:
            event_name: 事件名称
            **kwargs: 事件参数
            
        Returns:
            List[Any]: 所有事件处理器的返回值列表
        """
        import asyncio
        import traceback
        
        # 检查是否有处理器
        if event_name not in self._event_handlers:
            return []
        
        # 应用中间件
        for middleware in self._middlewares:
            result = middleware(event_name, **kwargs)
            # 如果中间件返回False，表示事件被拦截
            if result is False:
                return []
            # 如果中间件返回新的参数，更新kwargs
            elif isinstance(result, dict):
                kwargs = result
        
        # 执行事件处理器
        results = []
        if event_name in self._event_handlers:
            for callback in self._event_handlers[event_name]:
                try:
                    # 处理异步回调
                    if asyncio.iscoroutinefunction(callback):
                        # 检查是否在事件循环中
                        try:
                            loop = asyncio.get_event_loop()
                            # 如果循环正在运行，使用create_task
                            if loop.is_running():
                                task = loop.create_task(callback(**kwargs))
                                results.append(task)
                            else:
                                # 如果循环没有运行，运行直到完成
                                result = loop.run_until_complete(callback(**kwargs))
                                results.append(result)
                        except RuntimeError:
                            # 如果没有事件循环，创建一个新的
                            new_loop = asyncio.new_event_loop()
                            asyncio.set_event_loop(new_loop)
                            try:
                                result = new_loop.run_until_complete(callback(**kwargs))
                                results.append(result)
                            finally:
                                # 清理新创建的循环
                                try:
                                    new_loop.run_until_complete(new_loop.shutdown_asyncgens())
                                    new_loop.close()
                                except:
                                    pass
                    else:
                        # 同步回调直接执行
                        result = callback(**kwargs)
                        results.append(result)
                except Exception as e:
                    logger.error(f"处理事件 {event_name} 时出错: {e}")
        
        return results
    
    def add_middleware(self, middleware: Callable) -> None:
        """
        添加中间件
        
        Args:
            middleware: 中间件函数，接收event_name和**kwargs，返回False表示拦截事件，返回dict表示更新参数，返回None或其他表示继续
        """
        self._middlewares.append(middleware)
    
    def remove_middleware(self, middleware: Callable) -> bool:
        """
        移除中间件
        
        Args:
            middleware: 中间件函数
            
        Returns:
            bool: 是否成功移除
        """
        if middleware in self._middlewares:
            self._middlewares.remove(middleware)
            return True
        return False


# 预定义的事件名称
EVENTS = {
    "websocket:connect": "websocket:connect",
    "websocket:disconnect": "websocket:disconnect",

    # 玩家相关事件
    'player:login': 'player:login',
    'player:login_success': 'player:login_success',
    'player:added': 'player:added',
    'player:init': 'player:init',
    'player:command': 'player:command',
    'player:disconnect': 'player:disconnect',
    'player:logout': 'player:logout',
    'player:damage': 'player:damage',
    'player:heal': 'player:heal',
    'player:level_up': 'player:level_up',
    'player:die': 'player:die',
    'player:respawn': 'player:respawn',
    'player:move': 'player:move',
    'player:message': 'player:message',
    
    # 物品相关事件
    'item:pickup': 'item:pickup',
    'item:drop': 'item:drop',
    'item:use': 'item:use',
    
    # 战斗相关事件
    'combat:start': 'combat:start',
    'combat:end': 'combat:end',
    'combat:attack': 'combat:attack',
    
    # 房间相关事件
    'room:enter': 'room:enter',
    'room:exit': 'room:exit',
}


# 创建全局事件系统实例
event_system = EventSystem()


def publish_event(event_name: str, **kwargs) -> List[Any]:
    """
    便捷函数：发布事件
    """
    return event_system.publish(event_name, **kwargs)


def subscribe_event(event_name: str, callback: Callable) -> None:
    """
    便捷函数：订阅事件
    """
    event_system.subscribe(event_name, callback)

def unsubscribe_event(event_name: str, callback: Callable) -> bool:
    """
    便捷函数：取消订阅事件
    """
    return event_system.unsubscribe(event_name, callback)


def add_middleware(middleware: Callable) -> None:
    """
    便捷函数：添加中间件
    """
    event_system.add_middleware(middleware)
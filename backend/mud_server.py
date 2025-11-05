#!/usr/bin/env python3
"""
单人MUD游戏服务端
支持WebSocket实时通信的最小实现
"""

import asyncio
import json
import logging
from typing import Dict, Any

import websockets

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class Player:
    """玩家类"""
    
    def __init__(self, websocket, name: str = "冒险者"):
        self.websocket = websocket
        self.name = name
        self.current_room = "大厅"
        self.health = 100
        self.inventory = []
    
    async def send_message(self, message: str):
        """向玩家发送消息，确保换行符和空格正确显示"""
        try:
            # 确保消息内容中的换行符和空格被保留
            # JSON序列化会自动处理转义，我们只需要确保原始格式被保留
            await self.websocket.send(json.dumps({"type": "message", "message": message}))
        except websockets.exceptions.ConnectionClosed:
            logger.warning(f"玩家 {self.name} 连接已关闭")


class GameWorld:
    """游戏世界类"""
    
    def __init__(self):
        # 简单的房间定义
        self.rooms = {
            "大厅": {
                "description": "你站在一个宽敞的大厅里。四周是石墙，墙上挂着火把。",
                "exits": {"北": "走廊", "东": "图书馆"}
            },
            "走廊": {
                "description": "一条长长的走廊，地面铺着石板。",
                "exits": {"南": "大厅", "北": "花园"}
            },
            "花园": {
                "description": "一个美丽的花园，种满了各种奇异的花草。",
                "exits": {"南": "走廊"}
            },
            "图书馆": {
                "description": "一个满是书籍的房间，书架高耸至天花板。",
                "exits": {"西": "大厅"}
            }
        }
    
    def get_room_description(self, room_name: str) -> str:
        """获取房间描述"""
        room = self.rooms.get(room_name)
        if room:
            exits = ", ".join(room["exits"].keys())
            return f"{room['description']}\n出口: {exits}"
        return "这里什么也没有..."
    
    def move_player(self, player: Player, direction: str) -> str:
        """移动玩家"""
        current_room = self.rooms.get(player.current_room)
        if not current_room:
            return "你迷路了！"
        
        if direction in current_room["exits"]:
            new_room = current_room["exits"][direction]
            player.current_room = new_room
            return f"你向{direction}走，来到了{new_room}。"
        else:
            return f"那里没有出口！"


class MUDGame:
    """MUD游戏主类"""
    
    def __init__(self):
        self.world = GameWorld()
        self.players: Dict[websockets.WebSocketServerProtocol, Player] = {}
    
    async def handle_connection(self, websocket):
        """处理WebSocket连接"""
        logger.info(f"新连接: {websocket.remote_address}")
        
        # 创建玩家
        player = Player(websocket)
        self.players[websocket] = player
        
        # 发送欢迎消息
        await player.send_message("欢迎来到单人MUD世界！")
        await player.send_message("输入 'help' 查看可用命令。")
        await self.show_room(player)
        
        try:
            async for message in websocket:
                await self.handle_message(player, message)
        except websockets.exceptions.ConnectionClosed:
            logger.info(f"连接关闭: {websocket.remote_address}")
        finally:
            # 清理玩家
            if websocket in self.players:
                del self.players[websocket]
    
    async def handle_message(self, player: Player, message: str):
        """处理玩家消息"""
        try:
            data = json.loads(message)
            command = data.get("command", "").strip().lower()
            
            if command == "help":
                await self.show_help(player)
            elif command == "look":
                await self.show_room(player)
            elif command.startswith("go "):
                direction = command[3:].strip()
                result = self.world.move_player(player, direction)
                await player.send_message(result)
                await self.show_room(player)
            elif command == "status":
                await player.send_message(f"姓名: {player.name}, 生命值: {player.health}, 位置: {player.current_room}")
            elif command == "test_format":
                await self.test_text_formatting(player)
            else:
                await player.send_message(f"未知命令: {command}")
                await self.show_help(player)
                
        except json.JSONDecodeError:
            await player.send_message("消息格式错误")
        except Exception as e:
            logger.error(f"处理消息错误: {e}")
            await player.send_message("服务器内部错误")
    
    async def show_room(self, player: Player):
        """显示当前房间信息"""
        description = self.world.get_room_description(player.current_room)
        await player.send_message(f"=== {player.current_room} ===")
        await player.send_message(description)
    
    async def show_help(self, player: Player):
        """显示帮助信息，使用格式化文本确保格式正确"""
        # 使用显式的换行符和缩进，确保格式在客户端正确显示
        help_text = ("\n可用命令:\n"
                    "       - help: 显示此帮助信息\n"
                    "       - look: 查看当前房间\n"
                    "       - go <方向>: 移动 (如: go 北, go 南)\n"
                    "       - status: 查看玩家状态\n"
                    "       - test_format: 测试文本格式显示\n") 
        await player.send_message(help_text)
        

async def main():
    """主函数"""
    game = MUDGame()
    
    # 启动WebSocket服务器
    server = await websockets.serve(
        game.handle_connection, 
        "localhost", 
        8765
    )
    
    logger.info("MUD服务器启动在 ws://localhost:8765")
    logger.info("等待玩家连接...")
    
    # 保持服务器运行
    await server.wait_closed()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("服务器已停止")
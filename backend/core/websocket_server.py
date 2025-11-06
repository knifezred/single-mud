"""
WebSocket通信模块
处理客户端连接、消息分发和游戏状态更新
"""
import asyncio
import json
import logging
from typing import Dict, List, Set
import websockets
from websockets.server import WebSocketServerProtocol

from core.player import PlayerManager
from core.npc import NPCManager
from core.world import World
from services.auth_service import AuthService


class WebSocketServer:
    def __init__(self, config_module):
        self.config = config_module
        self.host = config_module.WS_HOST
        self.port = config_module.WS_PORT
        # 添加默认心跳间隔，因为config中没有定义WS_HEARTBEAT_INTERVAL
        self.heartbeat_interval = 30  # 30秒
        
        # 核心游戏系统
        self.player_manager = None  # 将在初始化时设置
        self.npc_manager = None      # 将在初始化时设置
        self.world = None           # 将在初始化时设置
        self.auth_service = None    # 将在初始化时设置
        
        # 活动连接
        self.active_connections: Dict[str, WebSocketServerProtocol] = {}
        
        # 消息队列
        self.message_queue: asyncio.Queue = asyncio.Queue()
        
        # 设置日志
        self.logger = logging.getLogger("WebSocketServer")
        handler = logging.StreamHandler()
        formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        handler.setFormatter(formatter)
        self.logger.addHandler(handler)
        self.logger.setLevel(logging.INFO)
    
    def initialize(self, player_manager: PlayerManager, npc_manager: NPCManager, world: World):
        """初始化服务器组件"""
        self.player_manager = player_manager
        self.npc_manager = npc_manager
        self.world = world
        
        # 初始化认证服务
        self.auth_service = AuthService(self.player_manager)
        
        # 将玩家管理器的回调函数设置为向客户端发送消息
        self.player_manager.message_callback = self.send_to_player
    
    async def start(self):
        """启动WebSocket服务器"""
        # 使用默认值或配置文件中的值
        max_message_size = getattr(self.config, 'WS_MAX_MESSAGE_SIZE', 1024 * 1024)  # 默认1MB
        
        async with websockets.serve(
            self.handle_connection,
            self.host,
            self.port,
            ping_interval=self.heartbeat_interval,
            max_size=max_message_size
        ):
            self.logger.info(f"WebSocket服务器启动在 ws://{self.host}:{self.port}")
            
            # 启动消息处理任务
            message_task = asyncio.create_task(self.process_messages())
            
            # 启动游戏循环任务
            game_loop_task = asyncio.create_task(self.game_loop())
            
            try:
                # 保持服务器运行
                await asyncio.gather(message_task, game_loop_task)
            except asyncio.CancelledError:
                # 取消任务
                message_task.cancel()
                game_loop_task.cancel()
                self.logger.info("WebSocket服务器停止")
    
    async def handle_connection(self, websocket: WebSocketServerProtocol):
        """处理新的WebSocket连接"""
        connection_id = str(id(websocket))
        player_id = None
        
        try:
            # 注册连接
            self.active_connections[connection_id] = websocket
            self.logger.info(f"新连接建立: {connection_id}")
            
            # 发送欢迎消息
            await self.send_message(websocket, {
                "type": "msg",
                "message": "欢迎来到单人称MUD游戏..."
            })
            
            # 处理消息
            async for message in websocket:
                try:
                    # 解析消息
                    data = json.loads(message)
                    
                    # 如果已经登录，处理游戏命令
                    if player_id:
                        await self.handle_game_command(player_id, data)
                    # 否则处理登录请求
                    elif data.get("command") == "login":
                        player_id = await self.handle_login(connection_id, websocket, data)
                    else:
                        await self.send_message(websocket, {
                            "type": "error",
                            "message": "尚未登录，请使用 login username password 命令登录。"
                        })
                except json.JSONDecodeError:
                    await self.send_message(websocket, {
                        "type": "error",
                        "message": "无效的JSON格式。"
                    })
                except Exception as e:
                    self.logger.error(f"处理消息时出错: {e}")
                    await self.send_message(websocket, {
                        "type": "error",
                        "message": f"处理消息时发生错误: {str(e)}"
                    })
        
        except websockets.exceptions.ConnectionClosedError:
            self.logger.info(f"连接关闭: {connection_id}")
        except Exception as e:
            self.logger.error(f"连接处理错误: {e}")
        finally:
            # 清理连接
            if connection_id in self.active_connections:
                del self.active_connections[connection_id]
            
            # 如果有玩家已登录，清理玩家状态
            if player_id:
                await self.handle_disconnection(player_id)
    
    async def handle_login(self, connection_id: str, websocket: WebSocketServerProtocol, data: Dict) -> str:
        """处理登录请求 - 委托给AuthService处理核心登录逻辑"""
        username = data.get("target")
        password = data.get("params")[0]
        
        # 调用认证服务处理登录逻辑
        player_id, response_data, error = self.auth_service.handle_player_login(username, password, connection_id)
        
        if error:
            # 发送错误消息
            await self.send_message(websocket, {
                "type": "error",
                "message": error
            })
            return None
        
        # 发送登录成功消息
        await self.send_message(websocket, {
            "type": "msg",
            "message": response_data["message"],
            "player_id": player_id
        })
        
        # 发送房间描述
        if player_id:
            player = self.player_manager.get_player(player_id)
            if player:
                room_description = self.world.get_room_description(player.current_room_id)
                await self.send_message(websocket, {
                    "type": "msg",
                    "message": room_description
                })
        
        return player_id
    
    async def handle_disconnection(self, player_id: str):
        """处理玩家断开连接"""
        player = self.player_manager.get_player(player_id)
        if player:
            # 更新玩家状态
            player.is_online = False
            player.connection_id = None
            
            # 如果玩家在战斗中，结束战斗
            if player.is_in_combat:
                # 这里可以实现战斗结束逻辑
                player.is_in_combat = False
                player.combat_target = None
            
            self.logger.info(f"玩家 {player.username} 断开连接")
    
    async def handle_game_command(self, player_id: str, data: Dict):
        """处理游戏命令"""
        command = data.get("command", "").strip().lower()
        player = self.player_manager.get_player(player_id)
        
        if not player:
            return
        
        # 解析命令
        parts = command.split()
        cmd = parts[0] if parts else ""
        args = parts[1:] if len(parts) > 1 else []
        
        # 处理各种命令
        if cmd == "look" or cmd == "l":
            # 查看当前房间
            room_description = self.world.get_room_description(player.current_room_id, player)
            await self.send_to_player(player_id, {
                "type": "room_description",
                "description": room_description
            })
        
        elif cmd == "move" or cmd == "go":
            # 移动命令
            if not args:
                await self.send_to_player(player_id, {
                    "type": "error",
                    "message": "请指定移动方向。"
                })
                return
            
            direction = args[0].lower()
            success, message = self.world.move_player(player, direction)
            await self.send_to_player(player_id, {
                "type": "move_result",
                "success": success,
                "message": message
            })
        
        elif cmd == "say" or cmd == "s":
            # 说话命令
            if not args:
                await self.send_to_player(player_id, {
                    "type": "error",
                    "message": "你想说什么？"
                })
                return
            
            message = " ".join(args)
            # 向房间内所有玩家广播消息
            await self.broadcast_to_room(player.current_room_id, {
                "type": "say",
                "player": player.username,
                "message": message
            }, exclude_player_id=player_id)
            
            # 向说话的玩家发送确认
            await self.send_to_player(player_id, {
                "type": "say_self",
                "message": message
            })
        
        elif cmd == "who" or cmd == "w":
            # 查看在线玩家
            online_players = self.player_manager.get_online_players()
            player_list = [p.username for p in online_players]
            await self.send_to_player(player_id, {
                "type": "who",
                "players": player_list,
                "count": len(player_list)
            })
        
        elif cmd == "inventory" or cmd == "i":
            # 查看背包
            inventory_description = player.get_inventory_description()
            await self.send_to_player(player_id, {
                "type": "inventory",
                "description": inventory_description
            })
        
        elif cmd == "stats" or cmd == "status":
            # 查看状态
            stats = player.get_stats()
            await self.send_to_player(player_id, {
                "type": "stats",
                "stats": stats
            })
        
        elif cmd == "help" or cmd == "h":
            # 帮助命令
            help_text = """
可用命令：
- look/l - 查看当前房间
- move/go [方向] - 移动到指定方向
- say/s [消息] - 说话
- who/w - 查看在线玩家
- inventory/i - 查看背包
- stats/status - 查看角色状态
- help/h - 查看帮助
- exit/logout - 退出游戏
            """
            await self.send_to_player(player_id, {
                "type": "help",
                "message": help_text.strip()
            })
        
        elif cmd == "exit" or cmd == "logout":
            # 退出游戏
            await self.send_to_player(player_id, {
                "type": "logout",
                "message": "感谢游玩，再见！"
            })
            # 这里可以添加保存玩家数据的逻辑
        
        else:
            # 未知命令
            await self.send_to_player(player_id, {
                "type": "error",
                "message": f"未知命令: {cmd}"
            })
    
    async def send_message(self, websocket: WebSocketServerProtocol, message: Dict):
        """向特定WebSocket连接发送消息"""
        try:
            await websocket.send(json.dumps(message))
        except Exception as e:
            self.logger.error(f"发送消息失败: {e}")
    
    async def send_to_player(self, player_id: str, message: Dict):
        """向特定玩家发送消息"""
        player = self.player_manager.get_player(player_id)
        if player and player.connection_id and player.connection_id in self.active_connections:
            websocket = self.active_connections[player.connection_id]
            await self.send_message(websocket, message)
    
    async def broadcast_to_room(self, room_id: str, message: Dict, exclude_player_id: str = None):
        """向房间内所有玩家广播消息"""
        players_in_room = self.player_manager.get_players_in_room(room_id)
        for player in players_in_room:
            if player.player_id != exclude_player_id:
                await self.send_to_player(player.player_id, message)
    
    async def broadcast_to_all(self, message: Dict, exclude_player_id: str = None):
        """向所有在线玩家广播消息"""
        online_players = self.player_manager.get_online_players()
        for player in online_players:
            if player.player_id != exclude_player_id:
                await self.send_to_player(player.player_id, message)
    
    async def enqueue_message(self, player_id: str, message: Dict):
        """将消息加入队列"""
        await self.message_queue.put((player_id, message))
    
    async def process_messages(self):
        """处理消息队列"""
        while True:
            try:
                player_id, message = await self.message_queue.get()
                await self.send_to_player(player_id, message)
                self.message_queue.task_done()
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"处理消息队列时出错: {e}")
    
    async def game_loop(self):
        """游戏主循环"""
        game_tick = 0
        
        while True:
            try:
                # 更新游戏状态
                game_tick += 1
                
                # 每10个tick更新一次游戏时间
                if game_tick % 10 == 0:
                    self.world.update_time()
                
                # 更新NPC状态和AI行为
                self.npc_manager.update_all_npcs(self.world)
                
                # 检查并处理战斗状态
                self.process_combat()
                
                # 处理玩家状态效果
                self.update_player_status_effects()
                
                # 游戏循环休眠时间
                game_tick_interval = getattr(self.config, 'GAME_TICK_INTERVAL', 0.1)  # 默认0.1秒
                await asyncio.sleep(game_tick_interval)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"游戏循环错误: {e}")
                await asyncio.sleep(1)  # 错误后短暂暂停
    
    def process_combat(self):
        """处理战斗状态"""
        # 获取所有在战斗中的玩家
        for player in self.player_manager.get_players():
            if player.is_in_combat and player.combat_target:
                # 这里可以实现更复杂的战斗逻辑
                # 简单示例：每5个tick攻击一次
                if player.action_cooldown <= 0:
                    # 检查目标是否存在
                    target = None
                    
                    # 检查是否是玩家目标
                    for other_player in self.player_manager.get_players():
                        if hasattr(other_player, 'player_id') and other_player.player_id == player.combat_target:
                            target = other_player
                            break
                    
                    # 检查是否是NPC目标
                    if not target:
                        for npc in self.npc_manager.get_npcs():
                            if hasattr(npc, 'npc_id') and npc.npc_id == player.combat_target:
                                target = npc
                                break
                    
                    if target and target.is_alive and player.current_room_id == target.current_room_id:
                        # 执行攻击
                        damage = player.attack_target(target)
                        target.take_damage(damage)
                        
                        # 向玩家发送战斗消息
                        asyncio.create_task(self.send_to_player(player.player_id, {
                            "type": "combat",
                            "message": f"你攻击了 {target.name if hasattr(target, 'name') else target.username}，造成了 {damage} 点伤害！"
                        }))
                        
                        # 如果是玩家目标，向目标发送战斗消息
                        if hasattr(target, 'player_id'):
                            asyncio.create_task(self.send_to_player(target.player_id, {
                                "type": "combat",
                                "message": f"{player.username} 攻击了你，造成了 {damage} 点伤害！"
                            }))
                        
                        # 如果目标死亡，结束战斗
                        if not target.is_alive:
                            player.is_in_combat = False
                            player.combat_target = None
                            
                            # 给玩家经验值（如果是NPC）
                            if hasattr(target, 'npc_id'):
                                exp_gained = target.get_exp_reward()
                                player.add_experience(exp_gained)
                                
                                asyncio.create_task(self.send_to_player(player.player_id, {
                                    "type": "combat",
                                    "message": f"你击败了 {target.name}，获得了 {exp_gained} 点经验值！"
                                }))
                        
                        # 重置攻击冷却
                        player.action_cooldown = player.get_attack_speed()
                    else:
                        # 目标不存在或不在同一房间，结束战斗
                        player.is_in_combat = False
                        player.combat_target = None
                else:
                    # 减少冷却时间
                    player.action_cooldown -= 1
    
    def update_player_status_effects(self):
        """更新玩家状态效果"""
        for player in self.player_manager.get_players():
            player.update_status_effects()
    
    def shutdown(self):
        """关闭服务器"""
        self.logger.info("正在关闭WebSocket服务器...")
        # 这里可以添加清理逻辑
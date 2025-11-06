"""
存档管理模块
负责游戏状态的保存和加载
"""
import json
import os
import uuid
import time
from datetime import datetime
from typing import Dict, Any, Optional, List
import config

# 尝试导入加密模块，但允许它不存在
ENCRYPTION_AVAILABLE = False
try:
    from save.encryption import Encryption
    ENCRYPTION_AVAILABLE = True
except ImportError:
    pass


class SaveHandler:
    """存档处理器，负责游戏状态的保存和加载"""
    
    def __init__(self, save_dir: str = None):
        # 使用配置文件中的默认存档目录或传入的值
        default_save_dir = getattr(config, 'DEFAULT_SAVE_DIR', './saves')
        self.save_dir = save_dir if save_dir is not None else default_save_dir
        
        # 确保存档目录存在
        if not os.path.exists(self.save_dir):
            os.makedirs(self.save_dir)
        
        # 存档加密器（如果可用）
        self.encryption = Encryption() if ENCRYPTION_AVAILABLE else None
        
        # 默认使用加密（如果可用）
        self.use_encryption = getattr(config, 'DEFAULT_ENCRYPT_SAVES', ENCRYPTION_AVAILABLE)
    
    def save_game(self, game_state: Dict[str, Any], save_name: str = None) -> Dict[str, Any]:
        """保存游戏状态
        
        Args:
            game_state: 游戏状态字典
            save_name: 存档名称，如果为None则自动生成
            
        Returns:
            Dict[str, Any]: 存档信息，包含存档ID、名称、路径等
        """
        # 生成存档ID和名称
        save_id = str(uuid.uuid4())
        if not save_name:
            save_name = f"save_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        # 构建存档信息
        save_info = {
            "save_id": save_id,
            "save_name": save_name,
            "timestamp": time.time(),
            "date": datetime.now().isoformat(),
            "game_version": getattr(config, 'GAME_VERSION', "1.0.0")
        }
        
        # 合并存档信息和游戏状态
        save_data = {
            "save_info": save_info,
            "game_state": game_state
        }
        
        # 序列化数据
        json_data = json.dumps(save_data, indent=2, ensure_ascii=False)
        
        # 加密数据（如果启用）
        if self.use_encryption and self.encryption:
            data_to_write = self.encryption.encrypt(json_data)
            file_extension = ".save"  # 加密文件使用.save扩展名
        else:
            data_to_write = json_data
            file_extension = ".json"  # 未加密文件使用.json扩展名
        
        # 构建文件路径
        filename = f"{save_name}_{save_id[:8]}{file_extension}"
        save_path = os.path.join(self.save_dir, filename)
        
        # 写入文件
        with open(save_path, 'wb' if self.use_encryption and self.encryption else 'w', 
                  encoding='utf-8' if not (self.use_encryption and self.encryption) else None) as f:
            if self.use_encryption and self.encryption:
                f.write(data_to_write)
            else:
                f.write(json_data)
        
        # 更新存档信息
        save_info["file_path"] = save_path
        save_info["file_size"] = os.path.getsize(save_path)
        save_info["encrypted"] = self.use_encryption and self.encryption is not None
        
        # 创建备份（如果配置了备份）
        if getattr(config, 'ENABLE_SAVE_BACKUPS', True):
            self._create_backup(save_path)
        
        return save_info
    
    def load_game(self, save_id: str = None, save_name: str = None) -> Optional[Dict[str, Any]]:
        """加载游戏状态
        
        Args:
            save_id: 存档ID，如果为None则尝试使用save_name查找
            save_name: 存档名称，用于查找
            
        Returns:
            Dict[str, Any] or None: 游戏状态，如果找不到存档或加载失败则返回None
        """
        # 查找存档文件
        save_file = self._find_save_file(save_id, save_name)
        if not save_file:
            return None
        
        try:
            # 判断文件是否加密
            is_encrypted = save_file.endswith(".save")
            
            # 读取文件
            with open(save_file, 'rb' if is_encrypted else 'r', 
                      encoding='utf-8' if not is_encrypted else None) as f:
                if is_encrypted and self.encryption:
                    # 解密文件
                    encrypted_data = f.read()
                    json_data = self.encryption.decrypt(encrypted_data)
                else:
                    # 直接读取JSON
                    json_data = f.read() if is_encrypted else f.read()
            
            # 解析JSON
            save_data = json.loads(json_data)
            
            # 验证存档完整性
            if not self._validate_save(save_data):
                return None
            
            return save_data["game_state"]
            
        except (json.JSONDecodeError, IOError, ValueError) as e:
            # 记录错误，但不抛出异常
            print(f"加载存档失败: {e}")
            return None
    
    def list_saves(self) -> List[Dict[str, Any]]:
        """列出所有存档
        
        Returns:
            List[Dict[str, Any]]: 存档信息列表
        """
        saves = []
        
        # 检查存档目录
        if not os.path.exists(self.save_dir):
            return saves
        
        # 遍历存档目录中的文件
        for filename in os.listdir(self.save_dir):
            # 跳过备份文件
            if filename.endswith(".bak"):
                continue
                
            file_path = os.path.join(self.save_dir, filename)
            if os.path.isfile(file_path):
                # 尝试从文件名中提取信息
                save_info = self._extract_save_info(filename)
                if save_info:
                    # 补充文件信息
                    save_info["file_path"] = file_path
                    save_info["file_size"] = os.path.getsize(file_path)
                    save_info["encrypted"] = filename.endswith(".save")
                    saves.append(save_info)
        
        # 按时间戳排序
        saves.sort(key=lambda x: x.get("timestamp", 0), reverse=True)
        
        return saves
    
    def delete_save(self, save_id: str = None, save_name: str = None) -> bool:
        """删除存档
        
        Args:
            save_id: 存档ID
            save_name: 存档名称
            
        Returns:
            bool: 是否删除成功
        """
        # 查找存档文件
        save_file = self._find_save_file(save_id, save_name)
        if not save_file:
            return False
        
        try:
            # 删除文件
            os.remove(save_file)
            return True
        except OSError:
            return False
    
    def rename_save(self, new_name: str, save_id: str = None, save_name: str = None) -> bool:
        """重命名存档
        
        Args:
            new_name: 新名称
            save_id: 存档ID
            save_name: 存档名称
            
        Returns:
            bool: 是否重命名成功
        """
        # 查找存档文件
        old_file = self._find_save_file(save_id, save_name)
        if not old_file:
            return False
        
        try:
            # 提取存档ID和扩展名
            save_id_part = old_file.split('_')[-1].split('.')[0]
            file_extension = "." + old_file.split('.')[-1]
            
            # 构建新文件名
            new_filename = f"{new_name}_{save_id_part}{file_extension}"
            new_file = os.path.join(self.save_dir, new_filename)
            
            # 重命名文件
            os.rename(old_file, new_file)
            return True
        except OSError:
            return False
    
    def validate_all_saves(self) -> Dict[str, bool]:
        """验证所有存档的完整性
        
        Returns:
            Dict[str, bool]: 存档ID到验证结果的映射
        """
        results = {}
        
        # 获取所有存档
        saves = self.list_saves()
        
        # 验证每个存档
        for save_info in saves:
            save_id = save_info["save_id"]
            
            try:
                # 加载存档以验证
                save_file = save_info["file_path"]
                is_encrypted = save_file.endswith(".save")
                
                # 读取并解析存档
                with open(save_file, 'rb' if is_encrypted else 'r', 
                          encoding='utf-8' if not is_encrypted else None) as f:
                    if is_encrypted and self.encryption:
                        encrypted_data = f.read()
                        json_data = self.encryption.decrypt(encrypted_data)
                    else:
                        json_data = f.read() if is_encrypted else f.read()
                
                save_data = json.loads(json_data)
                results[save_id] = self._validate_save(save_data)
                
            except Exception:
                results[save_id] = False
        
        return results
    
    def _find_save_file(self, save_id: str = None, save_name: str = None) -> Optional[str]:
        """查找存档文件
        
        Args:
            save_id: 存档ID
            save_name: 存档名称
            
        Returns:
            str or None: 存档文件路径
        """
        # 检查存档目录
        if not os.path.exists(self.save_dir):
            return None
        
        # 遍历目录
        for filename in os.listdir(self.save_dir):
            # 跳过备份文件
            if filename.endswith(".bak"):
                continue
                
            # 尝试匹配ID或名称
            if save_id and save_id[:8] in filename:
                return os.path.join(self.save_dir, filename)
            elif save_name and filename.startswith(save_name + "_"):
                return os.path.join(self.save_dir, filename)
        
        return None
    
    def _extract_save_info(self, filename: str) -> Optional[Dict[str, Any]]:
        """从文件名提取存档信息
        
        Args:
            filename: 文件名
            
        Returns:
            Dict[str, Any] or None: 存档信息
        """
        try:
            # 分割文件名
            parts = filename.split('_')
            if len(parts) < 2:
                return None
            
            # 提取保存名称（可能包含下划线）
            save_id_part = parts[-1].split('.')[0]
            save_name_parts = parts[:-1]
            save_name = '_'.join(save_name_parts)
            
            # 创建基本存档信息
            return {
                "save_id": save_id_part,  # 只保存ID的前8位
                "save_name": save_name
            }
            
        except Exception:
            return None
    
    def _validate_save(self, save_data: Dict[str, Any]) -> bool:
        """验证存档数据的完整性
        
        Args:
            save_data: 存档数据
            
        Returns:
            bool: 是否有效
        """
        # 检查必要的键
        if "save_info" not in save_data or "game_state" not in save_data:
            return False
        
        # 检查存档信息的必要字段
        save_info = save_data["save_info"]
        required_fields = ["save_id", "save_name", "timestamp"]
        for field in required_fields:
            if field not in save_info:
                return False
        
        # 可以添加更多的验证逻辑
        
        return True
    
    def _create_backup(self, save_path: str) -> None:
        """创建存档备份
        
        Args:
            save_path: 存档文件路径
        """
        try:
            # 构建备份文件路径
            backup_path = save_path + ".bak"
            
            # 复制文件内容
            with open(save_path, 'rb') as src, open(backup_path, 'wb') as dst:
                dst.write(src.read())
                
        except Exception:
            # 备份失败不影响主存档操作
            pass


class GameStateSerializer:
    """游戏状态序列化器，用于将游戏对象转换为可保存的格式"""
    
    @staticmethod
    def serialize_world(world) -> Dict[str, Any]:
        """序列化世界状态
        
        Args:
            world: 世界对象
            
        Returns:
            Dict[str, Any]: 世界状态字典
        """
        return {
            "time_of_day": world.time_of_day,
            "day_cycle": world.day_cycle,
            "areas": [area.to_dict() for area in world.areas.values()],
            "rooms": [room.to_dict() for room in world.rooms.values()],
            "teleport_points": world.teleport_points,
            "world_seed": world.world_seed if hasattr(world, 'world_seed') else None
        }
    
    @staticmethod
    def serialize_player(player) -> Dict[str, Any]:
        """序列化玩家状态
        
        Args:
            player: 玩家对象
            
        Returns:
            Dict[str, Any]: 玩家状态字典
        """
        player_data = {
            "player_id": player.player_id,
            "name": player.name,
            "health": player.health,
            "max_health": player.max_health,
            "level": player.level,
            "experience": player.experience,
            "location": player.current_room_id,
            "status_effects": [effect.to_dict() for effect in player.status_effects.values()]
        }
        
        # 添加物品栏数据
        if hasattr(player, 'inventory'):
            player_data["inventory"] = player.inventory.to_dict()
        
        # 添加装备数据
        if hasattr(player, 'equipment'):
            player_data["equipment"] = player.equipment.to_dict()
        
        return player_data
    
    @staticmethod
    def serialize_npcs(npc_manager) -> List[Dict[str, Any]]:
        """序列化NPC状态
        
        Args:
            npc_manager: NPC管理器
            
        Returns:
            List[Dict[str, Any]]: NPC状态列表
        """
        return [npc.to_dict() for npc in npc_manager.npcs.values()]
    
    @staticmethod
    def create_game_state(world, players, npc_manager) -> Dict[str, Any]:
        """创建完整的游戏状态
        
        Args:
            world: 世界对象
            players: 玩家对象列表
            npc_manager: NPC管理器
            
        Returns:
            Dict[str, Any]: 游戏状态字典
        """
        return {
            "world": GameStateSerializer.serialize_world(world),
            "players": [GameStateSerializer.serialize_player(player) for player in players],
            "npcs": GameStateSerializer.serialize_npcs(npc_manager),
            "game_time": time.time()
        }


# 全局存档处理器实例
_save_handler_instance = None

def get_save_handler() -> SaveHandler:
    """获取存档处理器实例
    
    Returns:
        SaveHandler: 存档处理器
    """
    global _save_handler_instance
    
    if _save_handler_instance is None:
        _save_handler_instance = SaveHandler()
    
    return _save_handler_instance
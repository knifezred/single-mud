
"""
存档管理器模块
负责游戏数据的保存和加载，替代原有的SaveHandler
"""
import json
import os
import uuid
import time
from datetime import datetime
from typing import Dict, Any, Optional, List
import config

# 尝试导入新的持久化系统
_HAS_PERSISTENCE_ENGINE = False
try:
    from core.persistence import StorageEngine
    from core.persistence.adapters import SaveHandlerAdapter
    _HAS_PERSISTENCE_ENGINE = True
    print("New persistence engine available")
except ImportError:
    print("New persistence engine not available, using legacy save system")


class ArchiveManager:
    """存档管理器，负责游戏数据的保存和加载"""
    
    def __init__(self, db_manager, save_dir: str = None): 
        self.db_manager = db_manager
        
        # 使用配置文件中的默认存档目录或传入的值
        default_save_dir = getattr(config, 'DEFAULT_SAVE_DIR', './saves')
        self.save_dir = save_dir if save_dir is not None else default_save_dir
        
        # 确保存档目录存在
        if not os.path.exists(self.save_dir):
            os.makedirs(self.save_dir)
        
        # 初始化持久化引擎适配器（如果可用）
        self.use_persistence_engine = _HAS_PERSISTENCE_ENGINE
        self.adapter = None
        
        if self.use_persistence_engine:
            try:
                # 创建存储引擎实例
                storage_engine = StorageEngine(
                    storage_dir=os.path.join(self.save_dir, "data"),
                    backup_dir=os.path.join(self.save_dir, "backups"),
                    auto_backup=True,
                    backup_interval=3600
                )
                # 创建适配器
                self.adapter = SaveHandlerAdapter(storage_engine)
                print("Using new persistence engine for archive operations")
                
                # 检查是否有旧版存档需要导入
                self._check_and_import_legacy_saves()
            except Exception as e:
                print(f"Failed to initialize persistence engine: {e}")
                self.use_persistence_engine = False
                self.adapter = None
    
    def save_game(self, game_state: Dict[str, Any], save_name: str = None) -> Dict[str, Any]:
        """保存游戏状态
        
        Args:
            game_state: 游戏状态字典
            save_name: 存档名称，如果为None则自动生成
            
        Returns:
            Dict[str, Any]: 存档信息，包含存档ID、名称、路径等
        """
        # 如果使用新的持久化引擎
        if self.use_persistence_engine and self.adapter:
            save_info = self.adapter.save_game(game_state, save_name)
            # 调整存档ID格式以匹配旧系统（只使用前8位）
            if save_info and "save_id" in save_info:
                save_info["save_id"] = save_info["save_id"][:8]
            return save_info
        
        # 传统文件存储方式作为后备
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
        
        # 直接使用JSON格式存储，不加密
        file_extension = ".json"
        
        # 构建文件路径
        filename = f"{save_name}_{save_id[:8]}{file_extension}"
        save_path = os.path.join(self.save_dir, filename)
        
        # 写入文件
        with open(save_path, 'w', encoding='utf-8') as f:
            f.write(json_data)
        
        # 更新存档信息
        save_info["file_path"] = save_path
        save_info["file_size"] = os.path.getsize(save_path)
        save_info["encrypted"] = False
        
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
        # 如果使用新的持久化引擎
        if self.use_persistence_engine and self.adapter:
            result = self.adapter.load_game(save_id, save_name)
            if result is not None:
                return result
            # 如果在新系统中未找到，尝试在旧系统中查找
            print(f"Save not found in new persistence engine, checking legacy saves")
        
        # 传统文件存储方式作为后备
        # 查找存档文件 - 优先使用save_id
        save_file = None
        
        # 1. 首先尝试使用完整的save_id查找
        if save_id:
            save_file = self._find_save_file(save_id=save_id)
            
        # 2. 如果save_id查找失败或未提供，使用save_name查找
        if save_file is None and save_name:
            save_file = self._find_save_file(save_name=save_name)
            
        # 3. 如果都失败了，尝试同时使用两者查找
        if save_file is None:
            save_file = self._find_save_file(save_id=save_id, save_name=save_name)
            
        if not save_file:
            print(f"Failed to find save file for ID: {save_id}, Name: {save_name}")
            return None
        
        try:
            # 直接读取JSON文件（支持旧的.save扩展名文件，但不再加密）
            try:
                # 首先尝试以文本模式读取
                with open(save_file, 'r', encoding='utf-8') as f:
                    json_data = f.read()
            except UnicodeDecodeError:
                # 如果失败（可能是旧的加密文件），尝试以二进制读取（但不尝试解密）
                # 这里我们只尝试作为纯文本读取，解密功能已移除
                print(f"Warning: Could not read {save_file} as text. This might be an old encrypted save.")
                return None
            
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
        
        # 如果使用新的持久化引擎
        if self.use_persistence_engine and self.adapter:
            new_saves = self.adapter.list_saves()
            # 调整新系统中的存档ID格式以匹配旧系统（只使用前8位）
            for save in new_saves:
                if "save_id" in save:
                    save["save_id"] = save["save_id"][:8]
            saves.extend(new_saves)
            
            # 列出旧版存档
            legacy_saves = self._list_legacy_saves()
            
            # 合并新旧存档，避免重复（基于save_id）
            new_save_ids = {save['save_id'] for save in saves}
            for legacy_save in legacy_saves:
                if legacy_save['save_id'] not in new_save_ids:
                    saves.append(legacy_save)
        else:
            # 只列出旧版存档
            saves = self._list_legacy_saves()
        
        # 按时间戳排序
        saves.sort(key=lambda x: x.get("timestamp", 0), reverse=True)
        
        return saves
        
    def _list_legacy_saves(self) -> List[Dict[str, Any]]:
        """列出旧版存档
        
        Returns:
            List[Dict[str, Any]]: 旧版存档信息列表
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
        
        return saves
    
    def delete_save(self, save_id: str = None, save_name: str = None) -> bool:
        """删除存档
        
        Args:
            save_id: 存档ID
            save_name: 存档名称
            
        Returns:
            bool: 是否删除成功
        """
        # 首先尝试在新系统中删除
        if self.use_persistence_engine and self.adapter:
            if self.adapter.delete_save(save_id, save_name):
                return True
        
        # 然后尝试在旧系统中删除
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
        # 首先尝试在新系统中重命名
        if self.use_persistence_engine and self.adapter:
            # 查找存档
            game_state = self.adapter.load_game(save_id, save_name)
            if game_state:
                # 获取存档ID
                save_info = None
                for save in self.adapter.list_saves():
                    if (save_id and save['save_id'].startswith(save_id)) or \
                       (save_name and save['save_name'] == save_name):
                        save_info = save
                        break
                
                if save_info:
                    # 删除旧存档
                    self.adapter.delete_save(save_info['save_id'])
                    # 创建新存档
                    self.adapter.save_game(game_state, new_name)
                    return True
        
        # 然后尝试在旧系统中重命名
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
            
            # 检查是否为新系统的存档
            is_new_system = "file_path" in save_info and isinstance(save_info["file_path"], str) and save_info["file_path"].startswith("save_")
            
            if is_new_system and self.use_persistence_engine and self.adapter:
                try:
                    # 在新系统中验证
                    game_state = self.adapter.load_game(save_id=save_id)
                    results[save_id] = game_state is not None
                except Exception:
                    results[save_id] = False
            else:
                # 在旧系统中验证
                try:
                    # 加载存档以验证
                    save_file = save_info["file_path"]
                    is_encrypted = save_file.endswith(".save")
                    
                    # 读取并解析存档（不再尝试解密）
                    try:
                        with open(save_file, 'r', encoding='utf-8') as f:
                            json_data = f.read()
                    except UnicodeDecodeError:
                        print(f"Warning: Could not read {save_file} as text. This might be an old encrypted save.")
                        results[save_id] = False
                        continue
                    
                    save_data = json.loads(json_data)
                    results[save_id] = self._validate_save(save_data)
                    
                except Exception:
                    results[save_id] = False
        
        return results
        
    def _check_and_import_legacy_saves(self):
        """检查并导入旧版存档
        
        当新系统首次运行时，检查是否有旧版存档需要导入
        """
        try:
            # 检查是否已有导入标记
            import_marker = os.path.join(self.save_dir, ".imported")
            if os.path.exists(import_marker):
                print("Legacy saves already imported")
                return
            
            # 统计旧版存档数量
            legacy_count = 0
            for filename in os.listdir(self.save_dir):
                if (filename.startswith("save_") or filename.count('_') > 0) and not filename.endswith(".bak"):
                    legacy_count += 1
            
            if legacy_count == 0:
                print("No legacy saves found to import")
                return
            
            print(f"Found {legacy_count} legacy saves to import")
            
            # 导入旧版存档
            from core.persistence.adapters import LegacyImporter
            importer = LegacyImporter(self.adapter.storage_engine, self.save_dir)
            results = importer.import_all_saves()
            
            # 记录导入结果
            success_count = sum(1 for success in results.values() if success)
            print(f"Imported {success_count}/{legacy_count} legacy saves")
            
            # 创建导入标记
            with open(import_marker, 'w') as f:
                f.write(f"Imported {success_count} saves on {datetime.now().isoformat()}")
                
        except Exception as e:
            print(f"Failed to import legacy saves: {e}")
    
    def _find_save_file(self, save_id: str = None, save_name: str = None) -> Optional[str]:
        """查找存档文件
        
        Args:
            save_id: 存档ID
            save_name: 存档名称
            
        Returns:
            str or None: 存档文件路径，如果找不到则返回None
        """
        if not os.path.exists(self.save_dir):
            print(f"Saves directory does not exist: {self.save_dir}")
            return None
        
        # 遍历存档目录
        for filename in os.listdir(self.save_dir):
            # 跳过备份文件
            if filename.endswith('.bak'):
                continue
            
            # 检查玩家存档格式 player_xxxxxxxx_xxxxxxxx.json
            if filename.startswith('player_') and '.json' in filename:
                # 提取ID部分 - 去除player_前缀和.json后缀
                file_base = filename[7:].replace('.json', '')
                # 文件名可能包含下划线分隔的部分
                file_parts = file_base.split('_')
                
                # 策略1: 通过完整的save_id查找
                if save_id and save_id in file_base:
                    return os.path.join(self.save_dir, filename)
                
                # 策略2: 通过save_id的前8位精确匹配第一个分隔部分
                if save_id and len(save_id) >= 8:
                    id_prefix = save_id[:8]
                    if file_parts and file_parts[0] == id_prefix:
                        return os.path.join(self.save_dir, filename)
                
                # 策略3: 通过save_name匹配 - 适用于player_xxxxxxxx格式的保存名
                if save_name and save_name.startswith('player_') and len(save_name) == 15:
                    # save_name格式为player_xxxxxxxx，提取xxxxxxxx部分
                    name_prefix = save_name[7:]
                    if file_parts and file_parts[0] == name_prefix:
                        return os.path.join(self.save_dir, filename)
                
                # 策略4: 宽松匹配 - 文件名中包含save_name
                if save_name and save_name in filename:
                    return os.path.join(self.save_dir, filename)
        
        print(f"No matching save file found for ID: {save_id}, Name: {save_name}")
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
        if hasattr(player, 'bag'):
            player_data["bag"] = player.bag.to_dict()
        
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


# 全局存档管理器实例
_archive_manager_instance = None

def get_archive_manager(db_manager=None) -> ArchiveManager:
    """获取存档管理器实例
    
    Returns:
        ArchiveManager: 存档管理器
    """
    global _archive_manager_instance
    
    if _archive_manager_instance is None:
        _archive_manager_instance = ArchiveManager(db_manager)
    
    return _archive_manager_instance
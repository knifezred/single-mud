"""持久化工具
提供数据迁移、验证等辅助功能
"""
import json
import os
import hashlib
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable
import logging
import threading

logger = logging.getLogger(__name__)


class DataValidator:
    """数据验证器
    
    用于验证数据的完整性和有效性。
    """
    def __init__(self):
        self._validators = {}
    
    def register_validator(self, data_type: str, validator: Callable[[Dict[str, Any]], bool]):
        """注册数据验证器
        
        Args:
            data_type: 数据类型标识符
            validator: 验证函数，返回True表示验证通过
        """
        self._validators[data_type] = validator
    
    def validate(self, data: Dict[str, Any], data_type: str = None) -> bool:
        """验证数据
        
        Args:
            data: 要验证的数据
            data_type: 数据类型，如果为None则尝试从数据中获取
            
        Returns:
            是否通过验证
        """
        if not isinstance(data, dict):
            return False
        
        # 尝试从数据中获取类型
        if data_type is None:
            data_type = data.get('__type__')
            if data_type is None:
                # 如果没有类型标记，使用通用验证
                return self._validate_generic(data)
        
        # 使用注册的验证器
        if data_type in self._validators:
            try:
                return self._validators[data_type](data)
            except Exception as e:
                logger.error(f"Error validating {data_type}: {e}")
                return False
        
        # 使用通用验证
        return self._validate_generic(data)
    
    def _validate_generic(self, data: Dict[str, Any]) -> bool:
        """通用验证方法
        
        检查数据是否是有效的字典，不包含循环引用。
        """
        if not isinstance(data, dict):
            return False
        
        # 简单的字典验证
        try:
            # 尝试序列化，检查是否有循环引用
            json.dumps(data)
            return True
        except Exception:
            return False


class DataMigrator:
    """数据迁移工具
    
    用于管理数据结构版本升级和迁移。
    """
    def __init__(self):
        self._migrations = {}
    
    def register_migration(self, data_type: str, from_version: int, to_version: int, 
                          migration_func: Callable[[Dict[str, Any]], Dict[str, Any]]):
        """注册数据迁移函数
        
        Args:
            data_type: 数据类型
            from_version: 源版本
            to_version: 目标版本
            migration_func: 迁移函数，接收旧数据，返回新数据
        """
        key = (data_type, from_version, to_version)
        self._migrations[key] = migration_func
    
    def migrate(self, data: Dict[str, Any], target_version: int) -> Dict[str, Any]:
        """执行数据迁移
        
        Args:
            data: 要迁移的数据
            target_version: 目标版本
            
        Returns:
            迁移后的数据
        """
        # 确保数据包含版本信息
        if 'version' not in data:
            data['version'] = 1
        
        current_version = data['version']
        data_type = data.get('__type__', 'generic')
        
        # 版本已经是最新
        if current_version == target_version:
            return data
        
        # 版本降级不支持
        if current_version > target_version:
            logger.error(f"Cannot migrate from version {current_version} to lower version {target_version}")
            raise ValueError(f"Cannot migrate to lower version")
        
        # 执行迁移
        while current_version < target_version:
            next_version = current_version + 1
            key = (data_type, current_version, next_version)
            
            if key not in self._migrations:
                logger.error(f"No migration found for {data_type} from {current_version} to {next_version}")
                raise ValueError(f"Missing migration function")
            
            try:
                migration_func = self._migrations[key]
                data = migration_func(data)
                data['version'] = next_version
                current_version = next_version
                logger.debug(f"Migrated {data_type} from {current_version - 1} to {current_version}")
            except Exception as e:
                logger.error(f"Migration failed: {e}")
                raise ValueError(f"Migration failed: {str(e)}")
        
        return data


class IndexManager:
    """索引管理器
    
    用于创建和维护数据索引，提高查询性能。
    """
    def __init__(self, index_dir: str):
        self.index_dir = Path(index_dir)
        self.index_dir.mkdir(parents=True, exist_ok=True)
        self.indices = {}
        self.lock = threading.RLock()
        
        # 加载现有索引
        self._load_indices()
    
    def _load_indices(self):
        """加载已有的索引"""
        for index_file in self.index_dir.glob('*.idx'):
            try:
                index_name = index_file.stem
                with open(index_file, 'r', encoding='utf-8') as f:
                    self.indices[index_name] = json.load(f)
            except Exception as e:
                logger.error(f"Failed to load index {index_file.name}: {e}")
    
    def create_index(self, index_name: str, key_extractor: Callable[[Dict[str, Any]], List[str]]):
        """创建索引
        
        Args:
            index_name: 索引名称
            key_extractor: 从数据中提取索引键的函数
        """
        self.indices[index_name] = {'type': 'custom', 'key_extractor': key_extractor, 'data': {}}
        logger.info(f"Created index: {index_name}")
    
    def update_index(self, index_name: str, data_id: str, data: Dict[str, Any]):
        """更新索引
        
        Args:
            index_name: 索引名称
            data_id: 数据ID
            data: 数据内容
        """
        with self.lock:
            if index_name not in self.indices:
                logger.warning(f"Index {index_name} does not exist")
                return
            
            index = self.indices[index_name]
            
            # 清除旧索引项
            self._remove_from_index(index_name, data_id)
            
            # 添加新索引项
            try:
                keys = index['key_extractor'](data)
                for key in keys:
                    if key not in index['data']:
                        index['data'][key] = []
                    if data_id not in index['data'][key]:
                        index['data'][key].append(data_id)
            except Exception as e:
                logger.error(f"Failed to update index {index_name}: {e}")
    
    def _remove_from_index(self, index_name: str, data_id: str):
        """从索引中移除数据ID"""
        index = self.indices[index_name]
        for key, ids in list(index['data'].items()):
            if data_id in ids:
                ids.remove(data_id)
                if not ids:
                    del index['data'][key]
    
    def search_index(self, index_name: str, key: str) -> List[str]:
        """搜索索引
        
        Args:
            index_name: 索引名称
            key: 搜索键
            
        Returns:
            匹配的数据ID列表
        """
        if index_name not in self.indices:
            logger.warning(f"Index {index_name} does not exist")
            return []
        
        index = self.indices[index_name]
        return index['data'].get(key, [])
    
    def delete_index(self, index_name: str):
        """删除索引
        
        Args:
            index_name: 索引名称
        """
        with self.lock:
            if index_name in self.indices:
                del self.indices[index_name]
                
                # 删除索引文件
                index_file = self.index_dir / f"{index_name}.idx"
                if index_file.exists():
                    try:
                        index_file.unlink()
                    except Exception as e:
                        logger.error(f"Failed to delete index file {index_file.name}: {e}")
                
                logger.info(f"Deleted index: {index_name}")
    
    def save_indices(self):
        """保存所有索引到文件"""
        with self.lock:
            for name, index in self.indices.items():
                # 只保存数据部分，不保存函数
                index_data = {'type': index['type'], 'data': index['data']}
                index_file = self.index_dir / f"{name}.idx"
                try:
                    with open(index_file, 'w', encoding='utf-8') as f:
                        json.dump(index_data, f, indent=2, ensure_ascii=False)
                except Exception as e:
                    logger.error(f"Failed to save index {name}: {e}")


class DataIntegrityChecker:
    """数据完整性检查器
    
    用于验证数据的完整性，检测损坏或不一致的数据。
    """
    @staticmethod
    def calculate_hash(data: Dict[str, Any]) -> str:
        """计算数据的哈希值
        
        Args:
            data: 要计算哈希的数据
            
        Returns:
            哈希值
        """
        # 将数据序列化为JSON字符串
        json_str = json.dumps(data, sort_keys=True, ensure_ascii=False)
        # 计算SHA-256哈希
        return hashlib.sha256(json_str.encode('utf-8')).hexdigest()
    
    @staticmethod
    def verify_hash(data: Dict[str, Any], expected_hash: str) -> bool:
        """验证数据的哈希值
        
        Args:
            data: 要验证的数据
            expected_hash: 期望的哈希值
            
        Returns:
            是否匹配
        """
        actual_hash = DataIntegrityChecker.calculate_hash(data)
        return actual_hash == expected_hash
    
    @staticmethod
    def find_corrupted_files(directory: str) -> List[str]:
        """查找损坏的JSON文件
        
        Args:
            directory: 要检查的目录
            
        Returns:
            损坏的文件路径列表
        """
        corrupted_files = []
        dir_path = Path(directory)
        
        for file_path in dir_path.glob('*.json'):
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    json.load(f)
            except (json.JSONDecodeError, IOError):
                corrupted_files.append(str(file_path))
        
        return corrupted_files


# 创建全局实例
data_validator = DataValidator()
data_migrator = DataMigrator()
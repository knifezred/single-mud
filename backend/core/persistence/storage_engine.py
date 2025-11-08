"""存储引擎
提供统一的数据存取接口和事务支持
"""

import os
import json
import threading
import shutil
from pathlib import Path
from typing import Dict, Any, Optional, Union, List
import logging

logger = logging.getLogger(__name__)


class StorageError(Exception):
    """存储操作异常基类"""

    pass


class TransactionError(StorageError):
    """事务操作异常"""

    pass


class StorageBackend:
    """存储后端抽象基类"""

    def read(self, key: str) -> Optional[Dict[str, Any]]:
        """读取数据"""
        raise NotImplementedError

    def write(self, key: str, data: Dict[str, Any]) -> bool:
        """写入数据"""
        raise NotImplementedError

    def delete(self, key: str) -> bool:
        """删除数据"""
        raise NotImplementedError

    def list_keys(self) -> List[str]:
        """列出所有键"""
        raise NotImplementedError


class FileStorageBackend(StorageBackend):
    """文件存储后端实现"""

    def __init__(self, base_dir: str):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()

    def _get_file_path(self, key: str) -> Path:
        """获取键对应的文件路径"""
        # 简单的键到文件名映射，实际应用中可能需要更复杂的映射逻辑
        # 避免文件名冲突和路径遍历攻击
        safe_key = key.replace("/", "_").replace("\\", "_").replace("..", "")
        return self.base_dir / f"{safe_key}.json"

    def read(self, key: str) -> Optional[Dict[str, Any]]:
        file_path = self._get_file_path(key)
        with self.lock:
            if not file_path.exists():
                return None
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError) as e:
                logger.error(f"Failed to read data for key {key}: {e}")
                return None

    def write(self, key: str, data: Dict[str, Any]) -> bool:
        file_path = self._get_file_path(key)
        temp_path = file_path.with_suffix(".tmp")

        with self.lock:
            try:
                # 先写入临时文件
                with open(temp_path, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)

                # 原子性地替换文件
                os.replace(temp_path, file_path)
                return True
            except IOError as e:
                logger.error(f"Failed to write data for key {key}: {e}")
                # 清理临时文件
                if temp_path.exists():
                    try:
                        temp_path.unlink()
                    except:
                        pass
                return False

    def delete(self, key: str) -> bool:
        file_path = self._get_file_path(key)
        with self.lock:
            if file_path.exists():
                try:
                    file_path.unlink()
                    return True
                except IOError as e:
                    logger.error(f"Failed to delete data for key {key}: {e}")
            return False

    def list_keys(self) -> List[str]:
        keys = []
        with self.lock:
            try:
                for file_path in self.base_dir.glob("*.json"):
                    # 移除.json后缀获取键名
                    key = file_path.stem
                    # 还原可能的替换字符
                    keys.append(key)
            except IOError as e:
                logger.error(f"Failed to list keys: {e}")
        return keys


class StorageEngine:
    """持久化存储引擎

    提供统一的CRUD操作接口，支持事务处理和数据一致性保证。
    """

    _instance = None
    _lock = threading.RLock()

    def __new__(cls, *args, **kwargs):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(StorageEngine, cls).__new__(cls)
        return cls._instance

    def __init__(self, storage_dir: str = None):
        with self._lock:
            # 避免重复初始化
            if hasattr(self, "_initialized") and self._initialized:
                return

            # 默认存储目录
            if storage_dir is None:
                from config import DATA_DIR

                storage_dir = os.path.join(DATA_DIR, "storage")

            self.backend = FileStorageBackend(storage_dir)
            self._initialized = True
            logger.info(f"Storage engine initialized with directory: {storage_dir}")

    def get(self, key: str) -> Optional[Dict[str, Any]]:
        """获取指定键的数据

        Args:
            key: 数据键名

        Returns:
            数据字典，如果不存在则返回None
        """
        return self.backend.read(key)

    def set(self, key: str, data: Dict[str, Any]) -> bool:
        """设置指定键的数据

        Args:
            key: 数据键名
            data: 要存储的数据字典

        Returns:
            是否成功
        """
        return self.backend.write(key, data)

    def delete(self, key: str) -> bool:
        """删除指定键的数据

        Args:
            key: 数据键名

        Returns:
            是否成功
        """
        return self.backend.delete(key)

    def exists(self, key: str) -> bool:
        """检查键是否存在

        Args:
            key: 数据键名

        Returns:
            是否存在
        """
        return self.get(key) is not None

    def list_keys(self) -> List[str]:
        """列出所有可用的键

        Returns:
            键名列表
        """
        return self.backend.list_keys()

    def transaction(self) -> "Transaction":
        """创建一个新的事务

        Returns:
            事务对象
        """
        return Transaction(self)

    # 批量操作方法
    def bulk_get(self, keys: List[str]) -> Dict[str, Optional[Dict[str, Any]]]:
        """批量获取多个键的数据

        Args:
            keys: 键名列表

        Returns:
            键到数据的映射
        """
        results = {}
        for key in keys:
            results[key] = self.get(key)
        return results

    def bulk_set(self, data_map: Dict[str, Dict[str, Any]]) -> Dict[str, bool]:
        """批量设置多个键的数据

        Args:
            data_map: 键到数据的映射

        Returns:
            键到操作结果的映射
        """
        results = {}
        for key, data in data_map.items():
            results[key] = self.set(key, data)
        return results

    def bulk_delete(self, keys: List[str]) -> Dict[str, bool]:
        """批量删除多个键的数据

        Args:
            keys: 键名列表

        Returns:
            键到操作结果的映射
        """
        results = {}
        for key in keys:
            results[key] = self.delete(key)
        return results

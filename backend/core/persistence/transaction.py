"""事务管理
提供原子性的数据操作保证
"""
from typing import Dict, Any, Optional, List
import logging
from contextlib import contextmanager

logger = logging.getLogger(__name__)


class Transaction:
    """事务类
    
    提供原子性的数据操作，确保多个操作要么全部成功，要么全部失败。
    支持嵌套事务。
    """
    def __init__(self, storage_engine):
        self.storage_engine = storage_engine
        self.operations = []  # 记录操作
        self.read_cache = {}   # 读缓存
        self.nested_level = 0  # 嵌套层级
        self.active = True
        logger.debug("Transaction created")
    
    def begin(self) -> 'Transaction':
        """开始事务（支持嵌套）
        
        Returns:
            事务对象自身
        """
        self.nested_level += 1
        logger.debug(f"Transaction began (level: {self.nested_level})")
        return self
    
    def commit(self) -> bool:
        """提交事务
        
        Returns:
            是否成功提交
        """
        if not self.active:
            raise TransactionError("Transaction is not active")
        
        self.nested_level -= 1
        
        # 只有最外层事务才真正提交
        if self.nested_level == 0:
            logger.debug("Committing transaction")
            try:
                # 执行所有操作
                for op_type, key, data in self.operations:
                    if op_type == 'set':
                        if not self.storage_engine.set(key, data):
                            raise TransactionError(f"Failed to set key: {key}")
                    elif op_type == 'delete':
                        if not self.storage_engine.delete(key):
                            raise TransactionError(f"Failed to delete key: {key}")
                
                self.active = False
                self.operations = []
                self.read_cache = {}
                logger.debug("Transaction committed successfully")
                return True
            except Exception as e:
                logger.error(f"Failed to commit transaction: {e}")
                # 清理
                self.active = False
                self.operations = []
                self.read_cache = {}
                raise TransactionError(f"Commit failed: {str(e)}")
        
        # 嵌套事务仅返回成功
        logger.debug(f"Nested transaction committed (remaining level: {self.nested_level})")
        return True
    
    def rollback(self) -> bool:
        """回滚事务
        
        Returns:
            是否成功回滚
        """
        if not self.active:
            raise TransactionError("Transaction is not active")
        
        logger.debug(f"Rolling back transaction (level: {self.nested_level})")
        
        # 回滚所有层级
        self.nested_level = 0
        self.active = False
        self.operations = []
        self.read_cache = {}
        
        logger.debug("Transaction rolled back successfully")
        return True
    
    def get(self, key: str) -> Optional[Dict[str, Any]]:
        """在事务中获取数据
        
        Args:
            key: 数据键名
            
        Returns:
            数据字典，如果不存在则返回None
        """
        if not self.active:
            raise TransactionError("Transaction is not active")
        
        # 检查操作缓存，看是否有未提交的修改
        for i in range(len(self.operations) - 1, -1, -1):
            op_type, op_key, op_data = self.operations[i]
            if op_key == key:
                if op_type == 'set':
                    return op_data.copy()
                elif op_type == 'delete':
                    return None
        
        # 检查读缓存
        if key in self.read_cache:
            return self.read_cache[key]
        
        # 从存储引擎读取
        data = self.storage_engine.get(key)
        self.read_cache[key] = data
        return data
    
    def set(self, key: str, data: Dict[str, Any]) -> 'Transaction':
        """在事务中设置数据
        
        Args:
            key: 数据键名
            data: 要存储的数据
            
        Returns:
            事务对象自身，支持链式调用
        """
        if not self.active:
            raise TransactionError("Transaction is not active")
        
        # 记录操作
        self.operations.append(('set', key, data))
        # 更新读缓存
        self.read_cache[key] = data
        
        return self
    
    def delete(self, key: str) -> 'Transaction':
        """在事务中删除数据
        
        Args:
            key: 数据键名
            
        Returns:
            事务对象自身，支持链式调用
        """
        if not self.active:
            raise TransactionError("Transaction is not active")
        
        # 记录操作
        self.operations.append(('delete', key, None))
        # 更新读缓存
        if key in self.read_cache:
            del self.read_cache[key]
        
        return self
    
    def exists(self, key: str) -> bool:
        """在事务中检查键是否存在
        
        Args:
            key: 数据键名
            
        Returns:
            是否存在
        """
        return self.get(key) is not None
    
    @contextmanager
    def atomic(self):
        """事务上下文管理器
        
        示例用法:
            with storage_engine.transaction().atomic():
                storage_engine.set('key1', data1)
                storage_engine.set('key2', data2)
        """
        self.begin()
        try:
            yield self
            self.commit()
        except Exception:
            self.rollback()
            raise
    
    # 批量操作
    def bulk_get(self, keys: List[str]) -> Dict[str, Optional[Dict[str, Any]]]:
        """在事务中批量获取数据
        
        Args:
            keys: 键名列表
            
        Returns:
            键到数据的映射
        """
        results = {}
        for key in keys:
            results[key] = self.get(key)
        return results
    
    def bulk_set(self, data_map: Dict[str, Dict[str, Any]]) -> 'Transaction':
        """在事务中批量设置数据
        
        Args:
            data_map: 键到数据的映射
            
        Returns:
            事务对象自身，支持链式调用
        """
        for key, data in data_map.items():
            self.set(key, data)
        return self
    
    def bulk_delete(self, keys: List[str]) -> 'Transaction':
        """在事务中批量删除数据
        
        Args:
            keys: 键名列表
            
        Returns:
            事务对象自身，支持链式调用
        """
        for key in keys:
            self.delete(key)
        return self
"""序列化器
处理对象与可存储格式之间的转换
"""
import json
from typing import Dict, Any, List, Type, Optional
import logging
from datetime import datetime, timedelta
import uuid

logger = logging.getLogger(__name__)


class SerializationError(Exception):
    """序列化异常"""
    pass


class Serializer:
    """通用序列化器
    
    提供对象序列化和反序列化功能，支持自定义类型的处理。
    """
    def __init__(self):
        self._serializers = {
            dict: self._serialize_dict,
            list: self._serialize_list,
            tuple: self._serialize_list,
            str: lambda x: x,
            int: lambda x: x,
            float: lambda x: x,
            bool: lambda x: x,
            type(None): lambda x: None,
            datetime: self._serialize_datetime,
            timedelta: self._serialize_timedelta,
            uuid.UUID: self._serialize_uuid,
        }
        
        self._deserializers = {
            '__datetime__': self._deserialize_datetime,
            '__timedelta__': self._deserialize_timedelta,
            '__uuid__': self._deserialize_uuid,
        }
    
    def register_type(self, cls: Type, serializer, deserializer):
        """注册自定义类型的序列化器和反序列化器
        
        Args:
            cls: 要注册的类型
            serializer: 将对象转换为可序列化格式的函数
            deserializer: 将可序列化格式转换回对象的函数
        """
        self._serializers[cls] = serializer
        # 为反序列化器注册类型标识符
        type_id = f'__{cls.__name__}__'
        self._deserializers[type_id] = deserializer
        return type_id
    
    def serialize(self, obj: Any) -> Any:
        """将对象序列化为可存储格式
        
        Args:
            obj: 要序列化的对象
            
        Returns:
            可JSON序列化的数据
        """
        # 获取对象类型
        obj_type = type(obj)
        
        # 检查是否有直接的序列化器
        if obj_type in self._serializers:
            return self._serializers[obj_type](obj)
        
        # 检查是否有to_dict方法
        if hasattr(obj, 'to_dict'):
            try:
                data = obj.to_dict()
                # 添加类型标记
                data['__type__'] = f'__{obj_type.__name__}__'
                return self.serialize(data)
            except Exception as e:
                logger.error(f"Failed to serialize object using to_dict: {e}")
        
        # 尝试字典化
        try:
            # 对于简单对象，尝试直接转换属性
            data = {}
            # 避免序列化私有属性和方法
            for attr in dir(obj):
                if not attr.startswith('_') and not callable(getattr(obj, attr)):
                    try:
                        value = getattr(obj, attr)
                        # 避免循环引用
                        if id(value) != id(obj):
                            data[attr] = self.serialize(value)
                    except Exception:
                        pass
            
            # 添加类型标记
            data['__type__'] = f'__{obj_type.__name__}__'
            return data
        except Exception as e:
            logger.error(f"Failed to serialize object: {e}")
            raise SerializationError(f"Cannot serialize object of type {obj_type}")
    
    def deserialize(self, data: Any, cls: Type = None) -> Any:
        """将数据反序列化为对象
        
        Args:
            data: 要反序列化的数据
            cls: 可选的目标类型
            
        Returns:
            反序列化后的对象
        """
        if data is None:
            return None
        
        # 如果是字典，检查是否有类型标记
        if isinstance(data, dict):
            type_id = data.get('__type__')
            if type_id and type_id in self._deserializers:
                # 移除类型标记
                data_copy = data.copy()
                del data_copy['__type__']
                # 使用注册的反序列化器
                return self._deserializers[type_id](data_copy)
            
            # 如果指定了类型，尝试使用from_dict方法
            if cls and hasattr(cls, 'from_dict'):
                try:
                    return cls.from_dict(data)
                except Exception as e:
                    logger.error(f"Failed to deserialize using from_dict: {e}")
            
            # 递归反序列化字典
            return {k: self.deserialize(v) for k, v in data.items()}
        
        # 递归反序列化列表
        elif isinstance(data, list):
            return [self.deserialize(item) for item in data]
        
        # 基本类型直接返回
        elif isinstance(data, (str, int, float, bool, type(None))):
            return data
        
        raise SerializationError(f"Cannot deserialize data: {data}")
    
    def _serialize_dict(self, obj: dict) -> dict:
        """序列化字典"""
        return {self.serialize(k): self.serialize(v) for k, v in obj.items()}
    
    def _serialize_list(self, obj: list) -> list:
        """序列化列表或元组"""
        return [self.serialize(item) for item in obj]
    
    def _serialize_datetime(self, obj: datetime) -> dict:
        """序列化datetime对象"""
        return {
            '__type__': '__datetime__',
            'isoformat': obj.isoformat()
        }
    
    def _deserialize_datetime(self, data: dict) -> datetime:
        """反序列化datetime对象"""
        return datetime.fromisoformat(data['isoformat'])
    
    def _serialize_timedelta(self, obj: timedelta) -> dict:
        """序列化timedelta对象"""
        return {
            '__type__': '__timedelta__',
            'total_seconds': obj.total_seconds()
        }
    
    def _deserialize_timedelta(self, data: dict) -> timedelta:
        """反序列化timedelta对象"""
        return timedelta(seconds=data['total_seconds'])
    
    def _serialize_uuid(self, obj: uuid.UUID) -> dict:
        """序列化UUID对象"""
        return {
            '__type__': '__uuid__',
            'hex': obj.hex
        }
    
    def _deserialize_uuid(self, data: dict) -> uuid.UUID:
        """反序列化UUID对象"""
        return uuid.UUID(hex=data['hex'])
    
    def to_json(self, obj: Any, **kwargs) -> str:
        """将对象转换为JSON字符串
        
        Args:
            obj: 要转换的对象
            **kwargs: 传递给json.dumps的参数
            
        Returns:
            JSON字符串
        """
        serialized = self.serialize(obj)
        return json.dumps(serialized, **kwargs)
    
    def from_json(self, json_str: str, cls: Type = None) -> Any:
        """从JSON字符串解析对象
        
        Args:
            json_str: JSON字符串
            cls: 可选的目标类型
            
        Returns:
            解析后的对象
        """
        data = json.loads(json_str)
        return self.deserialize(data, cls)


# 创建全局序列化器实例
global_serializer = Serializer()


def serialize(obj: Any) -> Any:
    """便捷序列化函数"""
    return global_serializer.serialize(obj)


def deserialize(data: Any, cls: Type = None) -> Any:
    """便捷反序列化函数"""
    return global_serializer.deserialize(data, cls)


def to_json(obj: Any, **kwargs) -> str:
    """便捷JSON转换函数"""
    return global_serializer.to_json(obj, **kwargs)


def from_json(json_str: str, cls: Type = None) -> Any:
    """便捷JSON解析函数"""
    return global_serializer.from_json(json_str, cls)
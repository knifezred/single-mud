"""持久化适配器
提供与现有系统的兼容层
"""

import os
from typing import Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)


class SaveHandlerAdapter:
    """SaveHandler适配器

    使新的持久化引擎能够与现有的SaveHandler接口兼容。
    """

    def __init__(self, storage_engine):
        self.storage_engine = storage_engine
        self.serializer = (
            storage_engine._serializer
            if hasattr(storage_engine, "_serializer")
            else None
        )

    def save_game(
        self, game_state: Dict[str, Any], save_name: str = None
    ) -> Dict[str, Any]:
        """兼容旧版save_game方法

        Args:
            game_state: 游戏状态字典
            save_name: 存档名称

        Returns:
            存档信息
        """
        import uuid
        import time
        from datetime import datetime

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
            "game_version": "1.0.0",  # 默认版本
        }

        # 合并存档信息和游戏状态
        save_data = {"save_info": save_info, "game_state": game_state}

        # 使用新引擎保存
        key = f"save_{save_id}"
        success = self.storage_engine.set(key, save_data)

        if success:
            # 更新存档信息
            save_info["file_path"] = key  # 在新系统中，键就是路径的概念
            save_info["file_size"] = len(str(save_data))  # 估算大小

            logger.info(f"Game saved: {save_name} ({save_id})")
            return save_info
        else:
            logger.error(f"Failed to save game: {save_name}")
            raise Exception("Save failed")

    def load_game(
        self, save_id: str = None, save_name: str = None
    ) -> Optional[Dict[str, Any]]:
        """兼容旧版load_game方法

        Args:
            save_id: 存档ID
            save_name: 存档名称

        Returns:
            游戏状态
        """
        if save_id:
            # 通过ID查找
            key = f"save_{save_id}"
            save_data = self.storage_engine.get(key)
            if save_data:
                return save_data.get("game_state")

        # 通过名称查找（需要遍历）
        if save_name:
            for key in self.storage_engine.list_keys():
                if key.startswith("save_"):
                    save_data = self.storage_engine.get(key)
                    if (
                        save_data
                        and save_data.get("save_info", {}).get("save_name") == save_name
                    ):
                        return save_data.get("game_state")

        logger.warning(f"Save not found: id={save_id}, name={save_name}")
        return None

    def list_saves(self) -> list:
        """兼容旧版list_saves方法

        Returns:
            存档信息列表
        """
        saves = []

        for key in self.storage_engine.list_keys():
            if key.startswith("save_"):
                save_data = self.storage_engine.get(key)
                if save_data:
                    save_info = save_data.get("save_info", {})
                    # 补充缺失的信息
                    save_info["file_path"] = key
                    save_info["file_size"] = len(str(save_data))
                    saves.append(save_info)

        # 按时间戳排序
        saves.sort(key=lambda x: x.get("timestamp", 0), reverse=True)

        return saves

    def delete_save(self, save_id: str = None, save_name: str = None) -> bool:
        """兼容旧版delete_save方法

        Args:
            save_id: 存档ID
            save_name: 存档名称

        Returns:
            是否删除成功
        """
        if save_id:
            key = f"save_{save_id}"
            if self.storage_engine.exists(key):
                return self.storage_engine.delete(key)

        if save_name:
            for key in self.storage_engine.list_keys():
                if key.startswith("save_"):
                    save_data = self.storage_engine.get(key)
                    if (
                        save_data
                        and save_data.get("save_info", {}).get("save_name") == save_name
                    ):
                        return self.storage_engine.delete(key)

        return False


class LegacyImporter:
    """旧版数据导入器

    用于将旧版存档数据导入到新的持久化系统中。
    """

    def __init__(self, storage_engine, legacy_save_dir: str):
        self.storage_engine = storage_engine
        self.legacy_save_dir = legacy_save_dir

    def import_all_saves(self) -> Dict[str, bool]:
        """导入所有旧版存档

        Returns:
            存档名称到导入结果的映射
        """
        import os
        import json

        results = {}

        # 遍历旧存档目录
        for filename in os.listdir(self.legacy_save_dir):
            file_path = os.path.join(self.legacy_save_dir, filename)

            # 跳过备份文件
            if filename.endswith(".bak") or not os.path.isfile(file_path):
                continue

            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    json_data = f.read()

                # 解析数据
                save_data = json.loads(json_data)

                # 提取存档ID
                save_id = save_data.get("save_info", {}).get("save_id")
                if not save_id:
                    # 如果没有ID，从文件名提取
                    parts = filename.split("_")
                    if len(parts) >= 2:
                        save_id = parts[-1].split(".")[0]
                    else:
                        save_id = os.path.splitext(filename)[0]

                # 保存到新系统
                key = f"save_{save_id}"
                success = self.storage_engine.set(key, save_data)
                results[filename] = success

                if success:
                    logger.info(f"Imported legacy save: {filename}")
                else:
                    logger.error(f"Failed to import legacy save: {filename}")

            except Exception as e:
                logger.error(f"Error importing {filename}: {e}")
                results[filename] = False

        return results

    def verify_import(self) -> Dict[str, bool]:
        """验证导入结果

        Returns:
            存档名称到验证结果的映射
        """
        results = {}

        # 验证每个导入的存档
        for key in self.storage_engine.list_keys():
            if key.startswith("save_"):
                save_data = self.storage_engine.get(key)
                # 简单验证：检查是否包含必要的结构
                is_valid = (
                    isinstance(save_data, dict)
                    and "save_info" in save_data
                    and "game_state" in save_data
                )
                results[key] = is_valid

        return results


class MigrationAssistant:
    """数据迁移助手

    提供数据迁移的高级功能，帮助用户从旧系统迁移到新系统。
    """

    def __init__(self, storage_engine):
        self.storage_engine = storage_engine

    def setup_backward_compatibility(self):
        """设置向后兼容性

        确保旧代码可以无缝使用新的存储系统。
        """
        # 创建适配器实例
        adapter = SaveHandlerAdapter(self.storage_engine)

        logger.info("Backward compatibility set up")
        return adapter

    def migrate_and_cleanup(self, legacy_save_dir: str, keep_legacy: bool = False):
        """迁移数据并清理旧文件

        Args:
            legacy_save_dir: 旧存档目录
            keep_legacy: 是否保留旧文件

        Returns:
            迁移结果
        """
        # 导入数据
        importer = LegacyImporter(self.storage_engine, legacy_save_dir)
        import_results = importer.import_all_saves()

        # 验证导入
        verify_results = importer.verify_import()

        # 清理旧文件（如果需要）
        if not keep_legacy:
            import os
            import shutil

            # 只删除成功导入的文件
            for filename, success in import_results.items():
                if success:
                    file_path = os.path.join(legacy_save_dir, filename)
                    if os.path.exists(file_path):
                        try:
                            os.remove(file_path)
                            logger.info(f"Removed legacy file: {filename}")
                        except Exception as e:
                            logger.error(f"Failed to remove {filename}: {e}")

        return {
            "import": import_results,
            "verify": verify_results,
            "summary": {
                "total": len(import_results),
                "success": sum(1 for success in import_results.values() if success),
                "failed": sum(1 for success in import_results.values() if not success),
            },
        }

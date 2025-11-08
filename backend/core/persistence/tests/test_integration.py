"""持久化模块集成测试
"""
import os
import sys
import unittest
import shutil
import tempfile
from datetime import datetime, timedelta
import uuid

# 确保可以导入模块
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))

from core.persistence import StorageEngine, Transaction, Serializer, BackupManager
from core.persistence.adapters import SaveHandlerAdapter, LegacyImporter, MigrationAssistant


class TestPersistenceIntegration(unittest.TestCase):
    """持久化模块集成测试"""
    
    def setUp(self):
        """设置测试环境"""
        self.test_dir = tempfile.mkdtemp()
        self.backup_dir = os.path.join(self.test_dir, "backups")
        self.legacy_dir = os.path.join(self.test_dir, "legacy_saves")
        
        # 创建必要的目录
        os.makedirs(self.backup_dir)
        os.makedirs(self.legacy_dir)
        
        # 创建存储引擎
        self.engine = StorageEngine(
            storage_dir=self.test_dir,
            backup_dir=self.backup_dir,
            auto_backup=True,
            backup_interval=3600
        )
        
        # 准备测试数据
        self.test_data = {
            "player": {
                "id": str(uuid.uuid4()),
                "name": "TestPlayer",
                "level": 10,
                "inventory": ["sword", "shield", "potion"],
                "created_at": datetime.now().isoformat(),
                "stats": {
                    "strength": 15,
                    "intelligence": 8,
                    "agility": 12
                }
            },
            "world": {
                "current_area": "forest",
                "day": 42,
                "weather": "sunny",
                "events": ["quest_started"]
            }
        }
    
    def tearDown(self):
        """清理测试环境"""
        shutil.rmtree(self.test_dir)
    
    def test_crud_operations(self):
        """测试基本的CRUD操作"""
        # 创建
        key = "test:player:1"
        success = self.engine.set(key, self.test_data)
        self.assertTrue(success, "Failed to set data")
        
        # 读取
        retrieved = self.engine.get(key)
        self.assertIsNotNone(retrieved, "Failed to get data")
        self.assertEqual(retrieved["player"]["name"], "TestPlayer", "Data mismatch")
        
        # 更新
        updated_data = self.test_data.copy()
        updated_data["player"]["level"] = 11
        success = self.engine.set(key, updated_data)
        self.assertTrue(success, "Failed to update data")
        
        # 验证更新
        updated = self.engine.get(key)
        self.assertEqual(updated["player"]["level"], 11, "Update failed")
        
        # 删除
        success = self.engine.delete(key)
        self.assertTrue(success, "Failed to delete data")
        
        # 验证删除
        deleted = self.engine.get(key)
        self.assertIsNone(deleted, "Delete failed")
    
    def test_transaction_support(self):
        """测试事务支持"""
        # 准备数据
        key1 = "test:item:1"
        key2 = "test:item:2"
        
        # 开始事务
        with Transaction(self.engine) as tx:
            tx.set(key1, {"name": "Sword", "power": 10})
            tx.set(key2, {"name": "Shield", "defense": 5})
            
            # 事务中可以读取到未提交的数据
            temp_data = tx.get(key1)
            self.assertEqual(temp_data["name"], "Sword")
        
        # 事务提交后应该能读取到数据
        saved1 = self.engine.get(key1)
        saved2 = self.engine.get(key2)
        
        self.assertIsNotNone(saved1)
        self.assertIsNotNone(saved2)
        self.assertEqual(saved1["name"], "Sword")
        self.assertEqual(saved2["name"], "Shield")
        
        # 测试回滚
        try:
            with Transaction(self.engine) as tx:
                tx.set(key1, {"name": "Axe", "power": 15})
                tx.delete(key2)
                # 人为抛出异常触发回滚
                raise ValueError("Simulated error")
        except ValueError:
            pass
        
        # 验证数据没有改变
        after_rollback1 = self.engine.get(key1)
        after_rollback2 = self.engine.get(key2)
        
        self.assertEqual(after_rollback1["name"], "Sword", "Rollback failed for key1")
        self.assertIsNotNone(after_rollback2, "Rollback failed for key2")
    
    def test_backup_restore(self):
        """测试备份和恢复功能"""
        # 保存一些测试数据
        keys = [f"test:backup:{i}" for i in range(5)]
        for i, key in enumerate(keys):
            self.engine.set(key, {"value": i})
        
        # 创建手动备份
        backup_manager = BackupManager(self.engine)
        backup_id = backup_manager.create_backup()
        
        # 修改数据
        for i, key in enumerate(keys):
            self.engine.set(key, {"value": i * 10})
        
        # 恢复备份
        success = backup_manager.restore_backup(backup_id)
        self.assertTrue(success, "Failed to restore backup")
        
        # 验证数据已恢复
        for i, key in enumerate(keys):
            data = self.engine.get(key)
            self.assertEqual(data["value"], i, f"Restore failed for key {key}")
    
    def test_batch_operations(self):
        """测试批量操作"""
        # 准备批量数据
        batch_data = {
            f"test:batch:{i}": {"value": i}
            for i in range(10)
        }
        
        # 批量设置
        success = self.engine.set_batch(batch_data)
        self.assertTrue(success, "Batch set failed")
        
        # 批量获取
        keys = list(batch_data.keys())
        results = self.engine.get_batch(keys)
        
        # 验证结果
        self.assertEqual(len(results), len(keys), "Batch get returned incorrect number of items")
        for i, key in enumerate(keys):
            self.assertEqual(results[key]["value"], i, f"Batch get data mismatch for {key}")
        
        # 批量删除
        success = self.engine.delete_batch(keys[:5])
        self.assertTrue(success, "Batch delete failed")
        
        # 验证删除
        for i, key in enumerate(keys):
            data = self.engine.get(key)
            if i < 5:
                self.assertIsNone(data, f"Failed to delete {key}")
            else:
                self.assertEqual(data["value"], i, f"Unexpected data change for {key}")
    
    def test_legacy_import(self):
        """测试旧版数据导入"""
        # 创建一个模拟的旧版存档文件
        import json
        
        legacy_save = {
            "save_info": {
                "save_id": "legacy-123",
                "save_name": "LegacySave",
                "timestamp": 1234567890,
                "game_version": "0.9.0"
            },
            "game_state": {
                "player": {"name": "OldPlayer", "level": 10}
            }
        }
        
        # 写入文件
        legacy_file = os.path.join(self.legacy_dir, "save_legacy-123.json")
        with open(legacy_file, 'w') as f:
            json.dump(legacy_save, f)
        
        # 导入旧版存档
        importer = LegacyImporter(self.engine, self.legacy_dir)
        results = importer.import_all_saves()
        
        # 验证导入
        self.assertTrue(results["save_legacy-123.json"], "Import failed")
        
        # 检查数据是否正确导入
        imported_data = self.engine.get("save_legacy-123")
        self.assertIsNotNone(imported_data)
        self.assertEqual(imported_data["game_state"]["player"]["name"], "OldPlayer")
    
    def test_data_serialization(self):
        """测试数据序列化"""
        serializer = Serializer()
        
        # 准备包含复杂类型的数据
        complex_data = {
            "datetime": datetime.now(),
            "timedelta": timedelta(days=1, hours=2),
            "uuid": uuid.uuid4(),
            "custom": {
                "_type": "special_object",
                "data": [1, 2, 3]
            }
        }
        
        # 序列化
        serialized = serializer.serialize(complex_data)
        
        # 反序列化
        deserialized = serializer.deserialize(serialized)
        
        # 验证结果
        self.assertIsInstance(deserialized["datetime"], datetime)
        self.assertIsInstance(deserialized["timedelta"], timedelta)
        self.assertIsInstance(deserialized["uuid"], uuid.UUID)
        self.assertEqual(deserialized["custom"]["data"], [1, 2, 3])
    
    def test_migration_assistant(self):
        """测试迁移助手"""
        # 创建一些旧版存档
        import json
        
        for i in range(3):
            legacy_save = {
                "save_info": {
                    "save_id": f"migrate-{i}",
                    "save_name": f"MigrateSave{i}",
                    "timestamp": 1234567890 + i
                },
                "game_state": {
                    "player": {"name": f"MigratePlayer{i}"}
                }
            }
            
            legacy_file = os.path.join(self.legacy_dir, f"save_migrate-{i}.json")
            with open(legacy_file, 'w') as f:
                json.dump(legacy_save, f)
        
        # 使用迁移助手
        assistant = MigrationAssistant(self.engine)
        results = assistant.migrate_and_cleanup(self.legacy_dir, keep_legacy=True)
        
        # 验证迁移结果
        self.assertEqual(results["summary"]["total"], 3)
        self.assertEqual(results["summary"]["success"], 3)
        
        # 检查迁移后的数据
        adapter = SaveHandlerAdapter(self.engine)
        saves = adapter.list_saves()
        self.assertEqual(len(saves), 3)
    
    def test_integrity_check(self):
        """测试数据完整性检查"""
        from core.persistence.utilities import DataIntegrityChecker
        
        # 保存一些有效数据
        self.engine.set("valid:data", {"id": 1, "name": "Valid"})
        
        # 手动创建一个损坏的文件
        invalid_file = os.path.join(self.test_dir, "corrupt.data")
        with open(invalid_file, 'w') as f:
            f.write("this is not valid JSON")
        
        # 运行完整性检查
        checker = DataIntegrityChecker(self.test_dir)
        results = checker.check_integrity()
        
        # 验证检查结果
        self.assertTrue("valid:data" in results["valid"])
        self.assertTrue("corrupt.data" in results["corrupt"])


if __name__ == "__main__":
    unittest.main()
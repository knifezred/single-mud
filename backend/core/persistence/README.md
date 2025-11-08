# 数据持久化模块

## 概述

本模块提供了一个可靠、高效的数据持久化系统，用于管理应用程序数据的长期存储与读取。它支持文件存储、事务处理、自动备份和数据迁移等核心功能。

## 特性

- **统一的存储接口** - 提供标准化的CRUD操作
- **事务支持** - 确保数据操作的原子性与一致性
- **自动备份** - 定期创建数据备份，防止数据丢失
- **数据序列化** - 支持Python对象到可存储格式的转换
- **兼容性** - 提供与现有存档系统的无缝集成
- **线程安全** - 支持多线程环境下的并发访问

## 核心组件

### StorageEngine

存储引擎是整个系统的核心，管理数据的存储和检索。

```python
from core.persistence import StorageEngine

# 创建存储引擎实例
engine = StorageEngine(
    storage_dir="./data",         # 数据存储目录
    backup_dir="./backups",      # 备份存储目录
    auto_backup=True,             # 启用自动备份
    backup_interval=3600          # 备份间隔（秒）
)

# 存储数据
engine.store("key1", {"name": "value"})

# 读取数据
data = engine.retrieve("key1")

# 更新数据
engine.update("key1", {"name": "new_value"})

# 删除数据
engine.delete("key1")

# 批量操作
results = engine.batch_store([("key2", value2), ("key3", value3)])
```

### Transaction

事务管理确保数据操作的原子性。

```python
from core.persistence import StorageEngine

engine = StorageEngine(...)  

# 开始事务
with engine.begin_transaction() as tx:
    try:
        tx.store("key1", value1)
        tx.store("key2", value2)
        # 提交事务（自动）
    except Exception:
        # 异常时自动回滚
        pass
```

### Serializer

序列化器处理数据格式转换。

```python
from core.persistence import Serializer

serializer = Serializer()

# 序列化对象
json_str = serializer.to_json(complex_object)

# 反序列化对象
data = serializer.from_json(json_str)
```

### BackupManager

备份管理器处理数据备份和恢复。

```python
from core.persistence import StorageEngine

engine = StorageEngine(...)  

# 创建备份
backup_id = engine.backup_manager.create_backup()

# 列出所有备份
backups = engine.backup_manager.list_backups()

# 恢复备份
engine.backup_manager.restore_backup(backup_id)

# 删除备份
engine.backup_manager.delete_backup(backup_id)
```

## 数据迁移

使用 `DataMigrator` 类可以执行数据结构的迁移：

```python
from core.persistence.utilities import DataMigrator

migrator = DataMigrator(engine)

# 注册迁移函数
def migrate_v1_to_v2(data):
    # 执行数据迁移逻辑
    return migrated_data

# 执行迁移
migrator.register_migration("v1", "v2", migrate_v1_to_v2)
migrator.run_migration("v1", "v2")
```

## 数据验证

使用 `DataValidator` 确保数据符合预期格式：

```python
from core.persistence.utilities import DataValidator

validator = DataValidator()

# 定义验证规则
rules = {
    "name": {"required": True, "type": str},
    "age": {"required": True, "type": int, "min": 0}
}

# 验证数据
is_valid, errors = validator.validate(data, rules)
```

## 索引管理

使用 `IndexManager` 加速数据检索：

```python
from core.persistence.utilities import IndexManager

index_manager = IndexManager(engine)

# 创建索引
index_manager.create_index("name")

# 使用索引检索
results = index_manager.search("name", "John")
```

## 完整性检查

使用 `DataIntegrityChecker` 验证数据完整性：

```python
from core.persistence.utilities import DataIntegrityChecker

checker = DataIntegrityChecker(engine)

# 检查完整性
issues = checker.check_integrity()

# 修复问题
fixed = checker.fix_issues(issues)
```

## 配置选项

可以通过环境变量或配置文件调整系统行为：

- `PERSISTENCE_STORAGE_DIR` - 数据存储目录
- `PERSISTENCE_BACKUP_DIR` - 备份存储目录
- `PERSISTENCE_AUTO_BACKUP` - 是否启用自动备份
- `PERSISTENCE_BACKUP_INTERVAL` - 备份间隔（秒）
- `PERSISTENCE_MAX_BACKUPS` - 保留的最大备份数量

## 性能考虑

- 对于大型数据集，考虑使用索引加速查询
- 批量操作比单独操作更高效
- 定期清理不再需要的备份以节省存储空间

## 故障排除

### 常见问题

1. **无法创建存储目录** - 确保应用程序有适当的文件系统权限
2. **备份失败** - 检查磁盘空间和权限
3. **事务回滚** - 查看日志以获取具体错误信息
4. **导入旧版存档失败** - 检查存档文件格式是否正确

### 日志

系统记录所有关键操作和错误到标准输出和日志文件中。检查这些日志以获取诊断信息。
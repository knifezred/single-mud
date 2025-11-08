"""备份管理器
提供数据备份和恢复功能
"""
import os
import shutil
import time
import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional
import logging
import threading

logger = logging.getLogger(__name__)


class BackupError(Exception):
    """备份相关异常"""
    pass


class BackupManager:
    """备份管理器
    
    提供数据备份和恢复功能，支持自动备份和手动备份。
    """
    def __init__(self, storage_dir: str, backup_dir: str = None, max_backups: int = 10):
        self.storage_dir = Path(storage_dir)
        
        # 备份目录，默认在存储目录下的backups子目录
        if backup_dir is None:
            self.backup_dir = self.storage_dir / 'backups'
        else:
            self.backup_dir = Path(backup_dir)
        
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self.max_backups = max_backups
        self.lock = threading.RLock()
        
        # 上次备份时间
        self.last_backup_time = 0
        
        logger.info(f"Backup manager initialized: storage={storage_dir}, backup={self.backup_dir}")
    
    def create_backup(self, name: str = None) -> str:
        """创建备份
        
        Args:
            name: 备份名称，如果为None则自动生成
            
        Returns:
            备份目录路径
        """
        with self.lock:
            # 生成备份名称
            if name is None:
                timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
                backup_name = f"backup_{timestamp}"
            else:
                backup_name = name
            
            backup_path = self.backup_dir / backup_name
            
            # 检查备份是否已存在
            if backup_path.exists():
                raise BackupError(f"Backup with name '{backup_name}' already exists")
            
            try:
                # 创建备份目录
                backup_path.mkdir(parents=True)
                
                # 复制所有存储文件
                files_copied = 0
                for file_path in self.storage_dir.glob('*.json'):
                    if file_path.is_file() and file_path.parent == self.storage_dir:
                        backup_file_path = backup_path / file_path.name
                        shutil.copy2(file_path, backup_file_path)
                        files_copied += 1
                
                # 创建备份元数据
                metadata = {
                    'name': backup_name,
                    'timestamp': time.time(),
                    'files_count': files_copied,
                    'size': self._get_dir_size(backup_path),
                }
                
                metadata_path = backup_path / 'metadata.json'
                with open(metadata_path, 'w', encoding='utf-8') as f:
                    import json
                    json.dump(metadata, f, indent=2, ensure_ascii=False)
                
                self.last_backup_time = time.time()
                logger.info(f"Created backup: {backup_name}, files: {files_copied}")
                
                # 清理旧备份
                self._cleanup_old_backups()
                
                return str(backup_path)
            except Exception as e:
                # 清理失败的备份
                if backup_path.exists():
                    shutil.rmtree(backup_path)
                logger.error(f"Failed to create backup: {e}")
                raise BackupError(f"Failed to create backup: {str(e)}")
    
    def restore_backup(self, backup_name: str, target_dir: str = None) -> bool:
        """恢复备份
        
        Args:
            backup_name: 备份名称
            target_dir: 恢复目标目录，如果为None则恢复到存储目录
            
        Returns:
            是否成功恢复
        """
        with self.lock:
            backup_path = self.backup_dir / backup_name
            
            # 检查备份是否存在
            if not backup_path.exists():
                raise BackupError(f"Backup '{backup_name}' not found")
            
            # 检查元数据
            metadata_path = backup_path / 'metadata.json'
            if not metadata_path.exists():
                raise BackupError(f"Invalid backup '{backup_name}': missing metadata")
            
            # 确定恢复目标
            if target_dir is None:
                restore_dir = self.storage_dir
            else:
                restore_dir = Path(target_dir)
                restore_dir.mkdir(parents=True, exist_ok=True)
            
            try:
                # 读取元数据
                import json
                with open(metadata_path, 'r', encoding='utf-8') as f:
                    metadata = json.load(f)
                
                logger.info(f"Restoring backup: {backup_name}, files: {metadata.get('files_count', 0)}")
                
                # 复制文件到目标目录
                files_restored = 0
                for file_path in backup_path.glob('*.json'):
                    if file_path.name != 'metadata.json':  # 跳过元数据文件
                        restore_file_path = restore_dir / file_path.name
                        shutil.copy2(file_path, restore_file_path)
                        files_restored += 1
                
                logger.info(f"Backup restored successfully: {backup_name}, files: {files_restored}")
                return True
            except Exception as e:
                logger.error(f"Failed to restore backup: {e}")
                raise BackupError(f"Failed to restore backup: {str(e)}")
    
    def list_backups(self) -> List[Dict[str, Any]]:
        """列出所有备份
        
        Returns:
            备份信息列表，按时间倒序排列
        """
        backups = []
        
        with self.lock:
            for backup_dir in self.backup_dir.iterdir():
                if backup_dir.is_dir():
                    metadata_path = backup_dir / 'metadata.json'
                    if metadata_path.exists():
                        try:
                            import json
                            with open(metadata_path, 'r', encoding='utf-8') as f:
                                metadata = json.load(f)
                            
                            # 添加备份路径信息
                            metadata['path'] = str(backup_dir)
                            metadata['name'] = backup_dir.name
                            
                            backups.append(metadata)
                        except Exception as e:
                            logger.warning(f"Failed to read metadata for backup {backup_dir.name}: {e}")
            
            # 按时间倒序排列
            backups.sort(key=lambda x: x.get('timestamp', 0), reverse=True)
        
        return backups
    
    def delete_backup(self, backup_name: str) -> bool:
        """删除备份
        
        Args:
            backup_name: 备份名称
            
        Returns:
            是否成功删除
        """
        with self.lock:
            backup_path = self.backup_dir / backup_name
            
            if not backup_path.exists():
                logger.warning(f"Backup '{backup_name}' not found for deletion")
                return False
            
            try:
                shutil.rmtree(backup_path)
                logger.info(f"Backup deleted: {backup_name}")
                return True
            except Exception as e:
                logger.error(f"Failed to delete backup {backup_name}: {e}")
                return False
    
    def _cleanup_old_backups(self):
        """清理旧备份，保持最大备份数量"""
        backups = self.list_backups()
        
        if len(backups) <= self.max_backups:
            return
        
        # 删除最旧的备份
        backups_to_delete = backups[self.max_backups:]
        for backup in backups_to_delete:
            self.delete_backup(backup['name'])
    
    def _get_dir_size(self, directory: Path) -> int:
        """获取目录大小
        
        Args:
            directory: 目录路径
            
        Returns:
            字节数
        """
        total_size = 0
        for file_path in directory.rglob('*'):
            if file_path.is_file():
                total_size += file_path.stat().st_size
        return total_size
    
    def schedule_auto_backup(self, interval_seconds: int, name_prefix: str = 'auto'):
        """安排自动备份
        
        Args:
            interval_seconds: 备份间隔（秒）
            name_prefix: 自动备份名称前缀
        """
        def backup_task():
            while True:
                time.sleep(interval_seconds)
                try:
                    timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
                    backup_name = f"{name_prefix}_{timestamp}"
                    self.create_backup(backup_name)
                except Exception as e:
                    logger.error(f"Auto backup failed: {e}")
        
        # 创建并启动备份线程
        backup_thread = threading.Thread(target=backup_task, daemon=True)
        backup_thread.start()
        logger.info(f"Auto backup scheduled with interval: {interval_seconds} seconds")
    
    def get_backup_info(self, backup_name: str) -> Optional[Dict[str, Any]]:
        """获取备份详情
        
        Args:
            backup_name: 备份名称
            
        Returns:
            备份信息字典，如果不存在则返回None
        """
        backup_path = self.backup_dir / backup_name
        metadata_path = backup_path / 'metadata.json'
        
        if not metadata_path.exists():
            return None
        
        try:
            import json
            with open(metadata_path, 'r', encoding='utf-8') as f:
                metadata = json.load(f)
            
            # 添加备份路径信息
            metadata['path'] = str(backup_path)
            metadata['name'] = backup_name
            
            # 获取文件列表
            metadata['files'] = [f.name for f in backup_path.glob('*.json') if f.name != 'metadata.json']
            
            return metadata
        except Exception as e:
            logger.error(f"Failed to get backup info for {backup_name}: {e}")
            return None
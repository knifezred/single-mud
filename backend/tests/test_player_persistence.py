#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
测试玩家数据持久化功能

这个测试文件验证Player类与存档系统的集成功能，确保玩家数据可以正确保存和加载。
"""

import unittest
import uuid
import os
import sys
from pathlib import Path

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.models.player import Player
from backend.managers.archive_manager import get_archive_manager


class TestPlayerPersistence(unittest.TestCase):
    """测试玩家数据持久化功能"""
    
    def setUp(self):
        """设置测试环境"""
        self.player_id = str(uuid.uuid4())
        self.player_name = "TestPlayer"
        
        # 创建一个测试玩家
        self.player = Player(self.player_id, self.player_name)
        
        # 初始化存档管理器
        self.archive_manager = get_archive_manager()
        
        # 确保有存档管理器
        if not self.archive_manager:
            self.skipTest("存档管理器不可用")
    
    def tearDown(self):
        """清理测试环境"""
        # 删除测试创建的存档
        try:
            save_name = f"player_{self.player_id[:8]}"
            self.archive_manager.delete_save(save_name)
        except Exception:
            pass
    
    def test_player_save_direct(self):
        """测试玩家直接保存功能"""
        # 修改玩家数据
        self.player.gain_experience(50)
        self.player.add_item_to_bag("item_123")
        self.player.move_to_room("room_456")
        
        # 使用Player类的save方法直接保存
        save_result = self.player.save()
        
        # 验证保存成功
        self.assertTrue(save_result, "玩家直接保存失败")
        self.assertFalse(self.player.unsaved_changes, "保存后应该标记为无未保存更改")
        self.assertNotEqual(self.player.last_save_time, 0, "保存时间应该被更新")
    
    def test_player_save_load_cycle(self):
        """测试玩家数据保存和加载循环"""
        # 原始数据
        original_data = {
            "experience": 75,
            "items": ["sword_1", "shield_2"],
            "room": "village_square",
            "health": 80
        }
        
        # 修改玩家数据
        self.player.experience = original_data["experience"]
        for item in original_data["items"]:
            self.player.add_item_to_bag(item)
        self.player.move_to_room(original_data["room"])
        self.player.health = original_data["health"]
        
        # 保存玩家
        self.player.save()
        
        # 加载玩家数据
        save_name = f"player_{self.player_id[:8]}"
        loaded_data = self.archive_manager.load_game(save_name)
        
        # 验证加载的数据
        self.assertIsNotNone(loaded_data, "无法加载保存的玩家数据")
        self.assertEqual(loaded_data.get("type"), "player", "存档类型应该是player")
        
        # 创建新玩家对象
        player_data = loaded_data.get("player_data", {})
        loaded_player = Player.from_dict(player_data, self.player_id)
        
        # 验证核心数据一致
        self.assertEqual(loaded_player.name, self.player_name, "玩家名称不匹配")
        self.assertEqual(loaded_player.experience, original_data["experience"], "经验值不匹配")
        self.assertEqual(loaded_player.bag, original_data["items"], "物品列表不匹配")
        self.assertEqual(loaded_player.current_room_id, original_data["room"], "房间ID不匹配")
        self.assertEqual(loaded_player.health, original_data["health"], "生命值不匹配")
    
    def test_player_data_versioning(self):
        """测试玩家数据版本控制"""
        # 保存玩家
        self.player.save()
        
        # 加载并检查版本
        save_name = f"player_{self.player_id[:8]}"
        loaded_data = self.archive_manager.load_game(save_name)
        
        # 验证版本字段存在
        self.assertIn("version", loaded_data, "存档数据中应该包含版本信息")
        self.assertEqual(loaded_data["version"], "1.0", "存档版本应该是1.0")
        
        player_data = loaded_data.get("player_data", {})
        self.assertIn("version", player_data, "玩家数据中应该包含版本信息")
        self.assertEqual(player_data["version"], "1.0", "玩家数据版本应该是1.0")


if __name__ == "__main__":
    import sys
    unittest.main()
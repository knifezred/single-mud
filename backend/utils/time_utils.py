"""
时间工具模块
提供游戏中使用的时间计算、转换和管理功能
"""
import time
import datetime
from typing import Dict, Any, Optional, Callable, List, Tuple
import config


class TimeUtils:
    """时间工具类"""
    
    # 游戏时间单位常量
    TICKS_PER_SECOND = 10  # 每秒的游戏刻度数
    
    # 游戏内时间与现实时间的转换比例
    @classmethod
    def get_time_ratio(cls) -> float:
        """获取游戏时间与现实时间的比例
        
        Returns:
            float: 时间比例（游戏时间流逝速度/现实时间流逝速度）
        """
        return getattr(config, 'GAME_TIME_RATIO', 60.0)
    
    @classmethod
    def real_time_to_game_time(cls, real_seconds: float) -> float:
        """将现实时间转换为游戏时间
        
        Args:
            real_seconds: 现实世界的秒数
            
        Returns:
            float: 游戏世界的秒数
        """
        return real_seconds * cls.get_time_ratio()
    
    @classmethod
    def game_time_to_real_time(cls, game_seconds: float) -> float:
        """将游戏时间转换为现实时间
        
        Args:
            game_seconds: 游戏世界的秒数
            
        Returns:
            float: 现实世界的秒数
        """
        return game_seconds / cls.get_time_ratio()
    
    @classmethod
    def calculate_game_time(cls, initial_time: float, elapsed_real_seconds: float) -> float:
        """计算游戏中的当前时间
        
        Args:
            initial_time: 初始游戏时间（秒）
            elapsed_real_seconds: 经过的现实时间（秒）
            
        Returns:
            float: 当前游戏时间（秒）
        """
        return initial_time + cls.real_time_to_game_time(elapsed_real_seconds)
    
    @classmethod
    def seconds_to_game_time_str(cls, seconds: float) -> str:
        """将游戏秒数转换为可读的时间字符串
        
        Args:
            seconds: 游戏中的秒数
            
        Returns:
            str: 格式化的时间字符串（天:小时:分钟:秒）
        """
        # 获取游戏中的时间单位配置
        seconds_per_minute = getattr(config, 'GAME_SECONDS_PER_MINUTE', 60)
        minutes_per_hour = getattr(config, 'GAME_MINUTES_PER_HOUR', 60)
        hours_per_day = getattr(config, 'GAME_HOURS_PER_DAY', 24)
        
        # 计算各时间单位
        days = int(seconds // (seconds_per_minute * minutes_per_hour * hours_per_day))
        seconds %= seconds_per_minute * minutes_per_hour * hours_per_day
        
        hours = int(seconds // (seconds_per_minute * minutes_per_hour))
        seconds %= seconds_per_minute * minutes_per_hour
        
        minutes = int(seconds // seconds_per_minute)
        secs = int(seconds % seconds_per_minute)
        
        # 格式化输出
        if days > 0:
            return f"{days:02d}:{hours:02d}:{minutes:02d}:{secs:02d}"
        elif hours > 0:
            return f"{hours:02d}:{minutes:02d}:{secs:02d}"
        elif minutes > 0:
            return f"{minutes:02d}:{secs:02d}"
        else:
            return f"{secs:02d}秒"
    
    @classmethod
    def get_time_of_day(cls, game_time_seconds: float) -> str:
        """根据游戏时间获取一天中的时间段
        
        Args:
            game_time_seconds: 游戏中的总秒数
            
        Returns:
            str: 时间段描述（黎明、早晨、中午、下午、黄昏、夜晚等）
        """
        # 获取游戏中的时间单位配置
        seconds_per_minute = getattr(config, 'GAME_SECONDS_PER_MINUTE', 60)
        minutes_per_hour = getattr(config, 'GAME_MINUTES_PER_HOUR', 60)
        hours_per_day = getattr(config, 'GAME_HOURS_PER_DAY', 24)
        
        # 计算一天中的秒数
        daily_seconds = game_time_seconds % (seconds_per_minute * minutes_per_hour * hours_per_day)
        
        # 计算小时数
        hours = daily_seconds / (seconds_per_minute * minutes_per_hour)
        
        # 获取时间段配置
        time_of_day_config = getattr(config, 'TIME_OF_DAY_CONFIG', {
            'dawn': (5, 6),      # 黎明
            'morning': (6, 12),   # 早晨
            'noon': (12, 14),     # 中午
            'afternoon': (14, 18), # 下午
            'dusk': (18, 19),     # 黄昏
            'night': (19, 23),    # 夜晚
            'midnight': (23, 5)   # 午夜 (跨天)
        })
        
        # 判断时间段
        for period, (start, end) in time_of_day_config.items():
            if start < end:
                # 正常时间段
                if start <= hours < end:
                    return period
            else:
                # 跨天的时间段
                if hours >= start or hours < end:
                    return period
        
        # 默认返回
        return 'unknown'
    
    @classmethod
    def get_time_of_day_description(cls, time_of_day: str) -> str:
        """获取时间段的描述文本
        
        Args:
            time_of_day: 时间段标识符
            
        Returns:
            str: 描述文本
        """
        descriptions = {
            'dawn': '黎明时分，东方泛起鱼肚白',
            'morning': '早晨，阳光明媚',
            'noon': '正午时分，阳光强烈',
            'afternoon': '下午，阳光温暖',
            'dusk': '黄昏，夕阳西下',
            'night': '夜晚，星光闪烁',
            'midnight': '午夜，万籁俱寂',
            'unknown': '未知的时间'
        }
        
        return descriptions.get(time_of_day, descriptions['unknown'])
    
    @classmethod
    def format_timestamp(cls, timestamp: float = None) -> str:
        """格式化时间戳
        
        Args:
            timestamp: 时间戳，如果为None则使用当前时间
            
        Returns:
            str: 格式化的时间字符串
        """
        if timestamp is None:
            timestamp = time.time()
        
        return datetime.datetime.fromtimestamp(timestamp).strftime('%Y-%m-%d %H:%M:%S')
    
    @classmethod
    def get_current_timestamp(cls) -> float:
        """获取当前时间戳
        
        Returns:
            float: 当前时间戳
        """
        return time.time()


class GameTimer:
    """游戏计时器"""
    
    def __init__(self, duration: float, callback: Optional[Callable] = None, 
                 repeat: bool = False, timer_id: Optional[str] = None):
        """初始化计时器
        
        Args:
            duration: 计时持续时间（秒，游戏时间）
            callback: 计时结束时的回调函数
            repeat: 是否重复执行
            timer_id: 计时器ID
        """
        self.duration = duration  # 游戏时间的持续时间
        self.callback = callback
        self.repeat = repeat
        self.timer_id = timer_id or f"timer_{time.time()}_{id(self)}"
        
        # 初始化计时状态
        self.reset()
    
    def reset(self) -> None:
        """重置计时器"""
        self.start_time = None  # 现实世界的开始时间
        self.paused_time = None  # 暂停时的时间
        self.elapsed_time = 0.0  # 已经经过的游戏时间
        self.is_paused = False
        self.is_completed = False
    
    def start(self) -> None:
        """开始计时"""
        if not self.is_paused:
            # 首次开始
            self.start_time = TimeUtils.get_current_timestamp()
        else:
            # 从暂停状态恢复
            pause_duration = TimeUtils.get_current_timestamp() - self.paused_time
            # 更新开始时间，补偿暂停的时间
            self.start_time = TimeUtils.get_current_timestamp() - pause_duration
            self.is_paused = False
    
    def pause(self) -> None:
        """暂停计时"""
        if not self.is_paused and self.start_time is not None:
            # 计算已经经过的游戏时间
            self.update()
            # 记录暂停时间
            self.paused_time = TimeUtils.get_current_timestamp()
            self.is_paused = True
    
    def resume(self) -> None:
        """恢复计时"""
        self.start()
    
    def stop(self) -> None:
        """停止计时并重置"""
        self.reset()
    
    def update(self) -> bool:
        """更新计时器状态
        
        Returns:
            bool: 计时是否结束
        """
        if self.is_paused or self.start_time is None:
            return self.is_completed
        
        # 计算经过的现实时间
        current_time = TimeUtils.get_current_timestamp()
        elapsed_real_time = current_time - self.start_time
        
        # 转换为游戏时间
        elapsed_game_time = TimeUtils.real_time_to_game_time(elapsed_real_time)
        total_elapsed = self.elapsed_time + elapsed_game_time
        
        # 检查是否完成
        if total_elapsed >= self.duration:
            if self.repeat:
                # 重复模式：重新开始计时
                remaining_time = total_elapsed - self.duration
                self.elapsed_time = 0.0
                self.start_time = current_time - TimeUtils.game_time_to_real_time(remaining_time)
                
                # 执行回调
                if self.callback:
                    self.callback()
                
                return False  # 重复模式永不完成
            else:
                # 单次模式：完成计时
                self.elapsed_time = self.duration
                self.is_completed = True
                self.is_paused = True  # 自动暂停
                
                # 执行回调
                if self.callback:
                    self.callback()
                
                return True
        else:
            # 计时未完成
            self.elapsed_time = total_elapsed
            return False
    
    def get_remaining_time(self) -> float:
        """获取剩余时间
        
        Returns:
            float: 剩余的游戏时间（秒）
        """
        self.update()
        return max(0.0, self.duration - self.elapsed_time)
    
    def get_progress(self) -> float:
        """获取计时进度
        
        Returns:
            float: 进度比例（0.0-1.0）
        """
        self.update()
        return min(1.0, self.elapsed_time / self.duration)
    
    def to_dict(self) -> Dict[str, Any]:
        """将计时器状态转换为字典（用于保存）
        
        Returns:
            Dict[str, Any]: 计时器状态字典
        """
        self.update()
        
        return {
            'timer_id': self.timer_id,
            'duration': self.duration,
            'elapsed_time': self.elapsed_time,
            'repeat': self.repeat,
            'is_paused': self.is_paused,
            'is_completed': self.is_completed,
            'callback_info': self.callback.__name__ if self.callback else None  # 只能保存函数名
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any], callback_map: Optional[Dict[str, Callable]] = None) -> 'GameTimer':
        """从字典创建计时器（用于加载）
        
        Args:
            data: 计时器状态字典
            callback_map: 回调函数映射表
            
        Returns:
            GameTimer: 计时器实例
        """
        # 获取回调函数
        callback = None
        if data.get('callback_info') and callback_map:
            callback = callback_map.get(data['callback_info'])
        
        # 创建计时器
        timer = cls(
            duration=data['duration'],
            callback=callback,
            repeat=data['repeat'],
            timer_id=data['timer_id']
        )
        
        # 恢复状态
        timer.elapsed_time = data['elapsed_time']
        timer.is_paused = data['is_paused']
        timer.is_completed = data['is_completed']
        
        return timer


class TimerManager:
    """计时器管理器"""
    
    def __init__(self):
        """初始化计时器管理器"""
        self.timers: Dict[str, GameTimer] = {}
        self.callback_registry: Dict[str, Callable] = {}
    
    def add_timer(self, timer: GameTimer) -> None:
        """添加计时器
        
        Args:
            timer: 要添加的计时器
        """
        self.timers[timer.timer_id] = timer
    
    def create_timer(self, duration: float, callback: Optional[Callable] = None,
                    repeat: bool = False, timer_id: Optional[str] = None) -> GameTimer:
        """创建并添加计时器
        
        Args:
            duration: 计时持续时间
            callback: 回调函数
            repeat: 是否重复
            timer_id: 计时器ID
            
        Returns:
            GameTimer: 创建的计时器
        """
        # 如果提供了回调，注册它
        if callback and callback.__name__ not in self.callback_registry:
            self.callback_registry[callback.__name__] = callback
        
        # 创建计时器
        timer = GameTimer(duration, callback, repeat, timer_id)
        self.add_timer(timer)
        
        return timer
    
    def remove_timer(self, timer_id: str) -> bool:
        """移除计时器
        
        Args:
            timer_id: 计时器ID
            
        Returns:
            bool: 是否成功移除
        """
        if timer_id in self.timers:
            del self.timers[timer_id]
            return True
        return False
    
    def get_timer(self, timer_id: str) -> Optional[GameTimer]:
        """获取计时器
        
        Args:
            timer_id: 计时器ID
            
        Returns:
            GameTimer or None: 计时器实例
        """
        return self.timers.get(timer_id)
    
    def update_all(self) -> List[str]:
        """更新所有计时器
        
        Returns:
            List[str]: 完成的计时器ID列表
        """
        completed_timers = []
        
        # 使用列表复制以避免在迭代时修改字典
        timer_ids = list(self.timers.keys())
        
        for timer_id in timer_ids:
            timer = self.timers[timer_id]
            if timer.update() and not timer.repeat:
                completed_timers.append(timer_id)
        
        # 移除已完成的单次计时器
        for timer_id in completed_timers:
            if timer_id in self.timers and not self.timers[timer_id].repeat:
                del self.timers[timer_id]
        
        return completed_timers
    
    def start_all(self) -> None:
        """开始所有计时器"""
        for timer in self.timers.values():
            timer.start()
    
    def pause_all(self) -> None:
        """暂停所有计时器"""
        for timer in self.timers.values():
            timer.pause()
    
    def resume_all(self) -> None:
        """恢复所有计时器"""
        for timer in self.timers.values():
            timer.resume()
    
    def stop_all(self) -> None:
        """停止所有计时器"""
        for timer in self.timers.values():
            timer.stop()
    
    def clear_all(self) -> None:
        """清空所有计时器"""
        self.timers.clear()
    
    def get_all_timers(self) -> List[GameTimer]:
        """获取所有计时器
        
        Returns:
            List[GameTimer]: 计时器列表
        """
        return list(self.timers.values())
    
    def register_callback(self, name: str, callback: Callable) -> None:
        """注册回调函数
        
        Args:
            name: 回调函数名称
            callback: 回调函数
        """
        self.callback_registry[name] = callback
    
    def to_dict(self) -> Dict[str, Dict[str, Any]]:
        """将所有计时器状态转换为字典（用于保存）
        
        Returns:
            Dict[str, Dict[str, Any]]: 所有计时器的状态字典
        """
        return {
            timer_id: timer.to_dict()
            for timer_id, timer in self.timers.items()
        }
    
    def from_dict(self, data: Dict[str, Dict[str, Any]]) -> None:
        """从字典恢复所有计时器（用于加载）
        
        Args:
            data: 所有计时器的状态字典
        """
        self.timers.clear()
        
        for timer_id, timer_data in data.items():
            timer = GameTimer.from_dict(timer_data, self.callback_registry)
            self.timers[timer_id] = timer


class TimeEffect:
    """时间效果类"""
    
    def __init__(self, effect_id: str, name: str, description: str,
                 duration: float, targets: Dict[str, Any],
                 tick_interval: float = 1.0, tick_effect: Optional[Callable] = None):
        """初始化时间效果
        
        Args:
            effect_id: 效果ID
            name: 效果名称
            description: 效果描述
            duration: 持续时间（游戏时间秒数）
            targets: 效果目标和属性变化
            tick_interval: 效果生效间隔（游戏时间秒数）
            tick_effect: 每次间隔执行的效果函数
        """
        self.effect_id = effect_id
        self.name = name
        self.description = description
        self.duration = duration
        self.targets = targets  # {"target_id": {"hp": -10, "mp": 5, ...}}
        self.tick_interval = tick_interval
        self.tick_effect = tick_effect
        
        # 创建计时器
        self.timer = GameTimer(duration, repeat=False, timer_id=f"effect_{effect_id}")
        self.tick_timer = GameTimer(tick_interval, repeat=True, timer_id=f"tick_{effect_id}")
        
        # 效果状态
        self.is_applied = False
        self.applied_time = None
        self.ticks_applied = 0
    
    def apply(self) -> None:
        """应用效果"""
        if not self.is_applied:
            self.is_applied = True
            self.applied_time = TimeUtils.get_current_timestamp()
            self.timer.start()
            self.tick_timer.start()
    
    def remove(self) -> None:
        """移除效果"""
        self.is_applied = False
        self.timer.stop()
        self.tick_timer.stop()
    
    def update(self) -> bool:
        """更新效果状态
        
        Returns:
            bool: 效果是否已结束
        """
        if not self.is_applied:
            return True
        
        # 更新主计时器
        timer_completed = self.timer.update()
        
        # 更新tick计时器
        tick_completed = self.tick_timer.update()
        
        # 处理tick效果
        if tick_completed and self.tick_effect:
            self.tick_effect(self)
            self.ticks_applied += 1
        
        # 如果主计时器完成，移除效果
        if timer_completed:
            self.remove()
            return True
        
        return False
    
    def get_remaining_time(self) -> float:
        """获取效果剩余时间
        
        Returns:
            float: 剩余时间
        """
        return self.timer.get_remaining_time()
    
    def get_progress(self) -> float:
        """获取效果进度
        
        Returns:
            float: 进度比例
        """
        return self.timer.get_progress()
    
    def to_dict(self) -> Dict[str, Any]:
        """将效果转换为字典（用于保存）
        
        Returns:
            Dict[str, Any]: 效果状态字典
        """
        return {
            'effect_id': self.effect_id,
            'name': self.name,
            'description': self.description,
            'duration': self.duration,
            'targets': self.targets,
            'tick_interval': self.tick_interval,
            'is_applied': self.is_applied,
            'applied_time': self.applied_time,
            'ticks_applied': self.ticks_applied,
            'timer_data': self.timer.to_dict(),
            'tick_timer_data': self.tick_timer.to_dict()
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any], tick_effect_map: Optional[Dict[str, Callable]] = None) -> 'TimeEffect':
        """从字典创建效果（用于加载）
        
        Args:
            data: 效果状态字典
            tick_effect_map: Tick效果函数映射
            
        Returns:
            TimeEffect: 效果实例
        """
        # 获取tick效果函数
        tick_effect = None
        if tick_effect_map and data.get('effect_id'):
            tick_effect = tick_effect_map.get(data['effect_id'])
        
        # 创建效果
        effect = cls(
            effect_id=data['effect_id'],
            name=data['name'],
            description=data['description'],
            duration=data['duration'],
            targets=data['targets'],
            tick_interval=data['tick_interval'],
            tick_effect=tick_effect
        )
        
        # 恢复状态
        effect.is_applied = data['is_applied']
        effect.applied_time = data['applied_time']
        effect.ticks_applied = data['ticks_applied']
        
        # 恢复计时器状态
        effect.timer = GameTimer.from_dict(data['timer_data'])
        effect.tick_timer = GameTimer.from_dict(data['tick_timer_data'])
        
        return effect


class TimeManager:
    """游戏时间管理器"""
    
    def __init__(self, initial_game_time: float = 0.0):
        """初始化时间管理器
        
        Args:
            initial_game_time: 初始游戏时间（秒）
        """
        self.game_time = initial_game_time  # 当前游戏时间
        self.last_update_time = TimeUtils.get_current_timestamp()  # 上次更新的现实时间
        self.is_paused = False
        
        # 计时器管理器
        self.timer_manager = TimerManager()
        
        # 时间效果管理器
        self.time_effects: Dict[str, TimeEffect] = {}
    
    def update(self) -> None:
        """更新游戏时间"""
        if not self.is_paused:
            current_time = TimeUtils.get_current_timestamp()
            elapsed_real_time = current_time - self.last_update_time
            
            # 更新游戏时间
            self.game_time += TimeUtils.real_time_to_game_time(elapsed_real_time)
            
            # 更新最后更新时间
            self.last_update_time = current_time
            
            # 更新所有计时器
            self.timer_manager.update_all()
            
            # 更新所有时间效果
            completed_effects = []
            for effect_id, effect in self.time_effects.items():
                if effect.update():
                    completed_effects.append(effect_id)
            
            # 移除已完成的效果
            for effect_id in completed_effects:
                if effect_id in self.time_effects:
                    del self.time_effects[effect_id]
    
    def pause(self) -> None:
        """暂停游戏时间"""
        if not self.is_paused:
            self.is_paused = True
            self.timer_manager.pause_all()
            
            # 暂停所有效果
            for effect in self.time_effects.values():
                if effect.is_applied:
                    effect.timer.pause()
                    effect.tick_timer.pause()
    
    def resume(self) -> None:
        """恢复游戏时间"""
        if self.is_paused:
            self.is_paused = False
            self.last_update_time = TimeUtils.get_current_timestamp()  # 重置更新时间
            self.timer_manager.resume_all()
            
            # 恢复所有效果
            for effect in self.time_effects.values():
                if effect.is_applied:
                    effect.timer.resume()
                    effect.tick_timer.resume()
    
    def set_game_time(self, game_time: float) -> None:
        """设置游戏时间
        
        Args:
            game_time: 新的游戏时间
        """
        self.game_time = game_time
        self.last_update_time = TimeUtils.get_current_timestamp()  # 重置更新时间
    
    def get_game_time(self) -> float:
        """获取当前游戏时间
        
        Returns:
            float: 游戏时间（秒）
        """
        self.update()  # 确保返回最新时间
        return self.game_time
    
    def get_time_of_day(self) -> str:
        """获取当前游戏中的时间段
        
        Returns:
            str: 时间段标识符
        """
        self.update()
        return TimeUtils.get_time_of_day(self.game_time)
    
    def get_time_description(self) -> str:
        """获取当前时间的描述
        
        Returns:
            str: 时间描述
        """
        time_of_day = self.get_time_of_day()
        return TimeUtils.get_time_of_day_description(time_of_day)
    
    def add_timer(self, timer: GameTimer) -> None:
        """添加计时器
        
        Args:
            timer: 要添加的计时器
        """
        self.timer_manager.add_timer(timer)
    
    def create_timer(self, duration: float, callback: Optional[Callable] = None,
                    repeat: bool = False, timer_id: Optional[str] = None) -> GameTimer:
        """创建计时器
        
        Args:
            duration: 持续时间
            callback: 回调函数
            repeat: 是否重复
            timer_id: 计时器ID
            
        Returns:
            GameTimer: 创建的计时器
        """
        return self.timer_manager.create_timer(duration, callback, repeat, timer_id)
    
    def add_time_effect(self, effect: TimeEffect) -> None:
        """添加时间效果
        
        Args:
            effect: 要添加的效果
        """
        self.time_effects[effect.effect_id] = effect
        
        # 如果游戏时间未暂停，应用效果
        if not self.is_paused:
            effect.apply()
    
    def remove_time_effect(self, effect_id: str) -> bool:
        """移除时间效果
        
        Args:
            effect_id: 效果ID
            
        Returns:
            bool: 是否成功移除
        """
        if effect_id in self.time_effects:
            self.time_effects[effect_id].remove()
            del self.time_effects[effect_id]
            return True
        return False
    
    def get_time_effect(self, effect_id: str) -> Optional[TimeEffect]:
        """获取时间效果
        
        Args:
            effect_id: 效果ID
            
        Returns:
            TimeEffect or None: 效果实例
        """
        return self.time_effects.get(effect_id)
    
    def get_all_time_effects(self) -> List[TimeEffect]:
        """获取所有时间效果
        
        Returns:
            List[TimeEffect]: 效果列表
        """
        return list(self.time_effects.values())
    
    def to_dict(self) -> Dict[str, Any]:
        """将时间管理器状态转换为字典（用于保存）
        
        Returns:
            Dict[str, Any]: 状态字典
        """
        self.update()
        
        return {
            'game_time': self.game_time,
            'last_update_time': self.last_update_time,
            'is_paused': self.is_paused,
            'timers': self.timer_manager.to_dict(),
            'time_effects': {
                effect_id: effect.to_dict()
                for effect_id, effect in self.time_effects.items()
            }
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any], 
                 callback_map: Optional[Dict[str, Callable]] = None,
                 tick_effect_map: Optional[Dict[str, Callable]] = None) -> 'TimeManager':
        """从字典恢复时间管理器状态（用于加载）
        
        Args:
            data: 状态字典
            callback_map: 计时器回调函数映射
            tick_effect_map: 效果Tick函数映射
            
        Returns:
            TimeManager: 时间管理器实例
        """
        # 创建时间管理器
        manager = cls(initial_game_time=data['game_time'])
        
        # 恢复基本状态
        manager.last_update_time = data['last_update_time']
        manager.is_paused = data['is_paused']
        
        # 恢复计时器
        if 'timers' in data:
            manager.timer_manager.from_dict(data['timers'])
        
        # 恢复时间效果
        if 'time_effects' in data:
            for effect_id, effect_data in data['time_effects'].items():
                effect = TimeEffect.from_dict(effect_data, tick_effect_map)
                manager.time_effects[effect_id] = effect
        
        return manager


# 全局时间管理器实例
_global_time_manager = None

def get_time_manager() -> TimeManager:
    """获取全局时间管理器实例
    
    Returns:
        TimeManager: 时间管理器
    """
    global _global_time_manager
    
    if _global_time_manager is None:
        _global_time_manager = TimeManager()
    
    return _global_time_manager


# 快捷函数
def get_current_game_time() -> float:
    """获取当前游戏时间
    
    Returns:
        float: 游戏时间
    """
    return get_time_manager().get_game_time()


def format_game_time(seconds: float = None) -> str:
    """格式化游戏时间
    
    Args:
        seconds: 游戏时间秒数，如果为None则使用当前时间
        
    Returns:
        str: 格式化的时间字符串
    """
    if seconds is None:
        seconds = get_current_game_time()
    
    return TimeUtils.seconds_to_game_time_str(seconds)


def get_current_time_of_day() -> str:
    """获取当前时间段
    
    Returns:
        str: 时间段描述
    """
    return get_time_manager().get_time_of_day()


def schedule_task(delay: float, callback: Callable, repeat: bool = False) -> GameTimer:
    """安排一个任务在延迟后执行
    
    Args:
        delay: 延迟时间（游戏时间秒数）
        callback: 回调函数
        repeat: 是否重复执行
        
    Returns:
        GameTimer: 创建的计时器
    """
    return get_time_manager().create_timer(delay, callback, repeat)


# 测试示例
if __name__ == "__main__":
    print("=== 时间工具测试 ===")
    
    # 测试时间转换
    print("\n=== 时间转换测试 ===")
    real_seconds = 10.0
    game_seconds = TimeUtils.real_time_to_game_time(real_seconds)
    print(f"{real_seconds}秒现实时间 = {game_seconds}秒游戏时间")
    
    # 测试时间格式化
    print("\n=== 时间格式化测试 ===")
    test_times = [
        30,  # 30秒
        120,  # 2分钟
        3600,  # 1小时
        86400,  # 1天
        86400 + 3600 + 120 + 30  # 1天1小时2分30秒
    ]
    
    for t in test_times:
        print(f"{t}秒 = {TimeUtils.seconds_to_game_time_str(t)}")
    
    # 测试时间段
    print("\n=== 时间段测试 ===")
    # 模拟一天中的不同时间
    hours_per_day = getattr(config, 'GAME_HOURS_PER_DAY', 24)
    seconds_per_minute = getattr(config, 'GAME_SECONDS_PER_MINUTE', 60)
    minutes_per_hour = getattr(config, 'GAME_MINUTES_PER_HOUR', 60)
    
    test_hours = [0, 5, 6, 12, 14, 18, 19, 23]
    for hour in test_hours:
        game_time = hour * seconds_per_minute * minutes_per_hour
        time_of_day = TimeUtils.get_time_of_day(game_time)
        print(f"{hour}点 = {time_of_day} - {TimeUtils.get_time_of_day_description(time_of_day)}")
    
    # 测试计时器
    print("\n=== 计时器测试 ===")
    print("创建一个5秒的计时器...")
    
    def timer_callback():
        print("计时器完成！")
    
    timer = GameTimer(5, timer_callback)
    timer.start()
    
    # 模拟时间流逝（实际使用时应该在游戏主循环中更新）
    start_real_time = time.time()
    elapsed = 0
    
    while elapsed < 6:
        if timer.update():
            print(f"计时器完成，经过了 {elapsed:.2f} 秒")
            break
        
        time.sleep(0.1)
        elapsed = time.time() - start_real_time
    
    # 测试时间管理器
    print("\n=== 时间管理器测试 ===")
    time_manager = TimeManager()
    
    # 创建一个2秒的游戏时间计时器
    print("创建一个2秒游戏时间的计时器...")
    
    def game_timer_callback():
        print(f"游戏时间计时器完成！当前游戏时间: {time_manager.get_game_time():.2f}秒")
    
    game_timer = time_manager.create_timer(2, game_timer_callback)
    
    # 模拟几个帧的更新
    print("模拟游戏帧更新...")
    for i in range(10):
        time_manager.update()
        print(f"帧 {i+1}: 游戏时间 = {time_manager.get_game_time():.2f}秒")
        time.sleep(0.2)  # 模拟帧间隔
    
    print(f"\n最终游戏时间: {time_manager.get_game_time():.2f}秒")
    print(f"当前时间段: {time_manager.get_time_of_day()} - {time_manager.get_time_description()}")
"""
文本处理工具模块
提供文本格式化、颜色处理、自动换行等功能
"""
import re
import logging
from typing import List, Optional, Tuple
import config

# 获取模块日志器
logger = logging.getLogger(__name__)


class TextUtils:
    """文本处理工具类"""
    
    # ANSI 颜色代码
    COLORS = {
        'black': '\033[30m',
        'red': '\033[31m',
        'green': '\033[32m',
        'yellow': '\033[33m',
        'blue': '\033[34m',
        'magenta': '\033[35m',
        'cyan': '\033[36m',
        'white': '\033[37m',
        'bright_black': '\033[90m',
        'bright_red': '\033[91m',
        'bright_green': '\033[92m',
        'bright_yellow': '\033[93m',
        'bright_blue': '\033[94m',
        'bright_magenta': '\033[95m',
        'bright_cyan': '\033[96m',
        'bright_white': '\033[97m',
        'reset': '\033[0m'
    }
    
    # 样式代码
    STYLES = {
        'bold': '\033[1m',
        'dim': '\033[2m',
        'italic': '\033[3m',
        'underline': '\033[4m',
        'blink': '\033[5m',
        'invert': '\033[7m',
        'hidden': '\033[8m',
        'strikethrough': '\033[9m'
    }
    
    @classmethod
    def wrap_text(cls, text: str, width: int = None) -> str:
        """自动换行文本
        
        Args:
            text: 要换行的文本
            width: 每行最大宽度，如果为None则使用配置值
            
        Returns:
            str: 换行后的文本
        """
        # 使用配置文件中的默认宽度或传入的值
        if width is None:
            width = getattr(config, 'DEFAULT_TEXT_WIDTH', 80)
        
        # 移除现有的换行符
        text = text.replace('\n', ' ')
        
        # 按空格分割文本
        words = text.split()
        if not words:
            return ''
        
        lines = []
        current_line = words[0]
        
        # 构建新的行
        for word in words[1:]:
            # 检查添加新词是否会超过宽度
            if len(current_line) + 1 + len(word) <= width:
                current_line += ' ' + word
            else:
                # 换行
                lines.append(current_line)
                current_line = word
        
        # 添加最后一行
        lines.append(current_line)
        
        return '\n'.join(lines)
    
    @classmethod
    def colorize(cls, text: str, color: str, style: str = None) -> str:
        """为文本添加颜色
        
        Args:
            text: 要着色的文本
            color: 颜色名称
            style: 样式名称
            
        Returns:
            str: 着色后的文本
        """
        # 检查是否启用颜色
        if not getattr(config, 'ENABLE_COLORS', True):
            return text
        
        # 获取颜色代码
        color_code = cls.COLORS.get(color, cls.COLORS['white'])
        
        # 获取样式代码
        style_code = ''
        if style and style in cls.STYLES:
            style_code = cls.STYLES[style]
        
        # 组合代码和文本
        return f"{style_code}{color_code}{text}{cls.COLORS['reset']}"
    
    @classmethod
    def strip_colors(cls, text: str) -> str:
        """移除文本中的ANSI颜色代码
        
        Args:
            text: 包含颜色代码的文本
            
        Returns:
            str: 移除颜色代码后的文本
        """
        # ANSI颜色代码的正则表达式
        ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
        return ansi_escape.sub('', text)
    
    @classmethod
    def truncate_text(cls, text: str, max_length: int, suffix: str = '...') -> str:
        """截断文本到指定长度
        
        Args:
            text: 要截断的文本
            max_length: 最大长度
            suffix: 截断后的后缀
            
        Returns:
            str: 截断后的文本
        """
        # 移除颜色代码以正确计算长度
        plain_text = cls.strip_colors(text)
        
        # 如果文本长度小于或等于最大长度，直接返回
        if len(plain_text) <= max_length:
            return text
        
        # 计算需要保留的文本长度
        keep_length = max_length - len(suffix)
        if keep_length <= 0:
            return suffix
        
        # 截断文本（这里需要考虑颜色代码的存在）
        # 简单实现：只截断普通文本
        if text == plain_text:
            return text[:keep_length] + suffix
        else:
            # 对于带有颜色代码的文本，我们需要更复杂的处理
            # 这里使用简单方法：先截断，再添加颜色重置
            result = text[:keep_length]
            # 确保文本以颜色重置结束
            if not result.endswith(cls.COLORS['reset']):
                result += cls.COLORS['reset']
            return result + suffix
    
    @classmethod
    def center_text(cls, text: str, width: int = None) -> str:
        """居中对齐文本
        
        Args:
            text: 要居中的文本
            width: 总宽度，如果为None则使用配置值
            
        Returns:
            str: 居中后的文本
        """
        # 使用配置文件中的默认宽度或传入的值
        if width is None:
            width = getattr(config, 'DEFAULT_TEXT_WIDTH', 80)
        
        # 移除颜色代码以正确计算长度
        plain_text = cls.strip_colors(text)
        
        # 计算填充
        padding = max(0, width - len(plain_text))
        left_padding = padding // 2
        right_padding = padding - left_padding
        
        return ' ' * left_padding + text + ' ' * right_padding
    
    @classmethod
    def right_align_text(cls, text: str, width: int = None) -> str:
        """右对齐文本
        
        Args:
            text: 要右对齐的文本
            width: 总宽度，如果为None则使用配置值
            
        Returns:
            str: 右对齐后的文本
        """
        # 使用配置文件中的默认宽度或传入的值
        if width is None:
            width = getattr(config, 'DEFAULT_TEXT_WIDTH', 80)
        
        # 移除颜色代码以正确计算长度
        plain_text = cls.strip_colors(text)
        
        # 计算填充
        padding = max(0, width - len(plain_text))
        
        return ' ' * padding + text
    
    @classmethod
    def create_box(cls, text: str, title: str = None, width: int = None) -> str:
        """创建文本框
        
        Args:
            text: 框内文本
            title: 框标题
            width: 框宽度，如果为None则使用配置值
            
        Returns:
            str: 文本框
        """
        # 使用配置文件中的默认宽度或传入的值
        if width is None:
            width = getattr(config, 'DEFAULT_TEXT_WIDTH', 80)
        
        # 换行文本
        wrapped_lines = cls.wrap_text(text, width - 4).split('\n')
        
        # 创建设计元素
        top_left = '┌'
        top_right = '┐'
        bottom_left = '└'
        bottom_right = '┘'
        horizontal = '─'
        vertical = '│'
        
        # 创建标题行
        if title:
            title_line = f"{top_left}{title.center(width - 2, horizontal)}{top_right}"
        else:
            title_line = f"{top_left}{horizontal * (width - 2)}{top_right}"
        
        # 创建内容行
        content_lines = []
        for line in wrapped_lines:
            content_lines.append(f"{vertical}{line.ljust(width - 2)}{vertical}")
        
        # 创建底部行
        bottom_line = f"{bottom_left}{horizontal * (width - 2)}{bottom_right}"
        
        # 组合所有行
        box_lines = [title_line] + content_lines + [bottom_line]
        
        return '\n'.join(box_lines)
    
    @classmethod
    def split_text_into_paragraphs(cls, text: str) -> List[str]:
        """将文本分割为段落
        
        Args:
            text: 要分割的文本
            
        Returns:
            List[str]: 段落列表
        """
        # 按两个或多个换行符分割
        paragraphs = re.split(r'\n\s*\n', text)
        
        # 去除每个段落的空白
        return [p.strip() for p in paragraphs if p.strip()]
    
    @classmethod
    def format_dialogue(cls, speaker: str, dialogue: str, speaker_color: str = 'blue', 
                       dialogue_width: int = None) -> str:
        """格式化对话文本
        
        Args:
            speaker: 说话者
            dialogue: 对话内容
            speaker_color: 说话者名称颜色
            dialogue_width: 对话文本宽度
            
        Returns:
            str: 格式化的对话
        """
        # 使用配置文件中的默认宽度或传入的值
        if dialogue_width is None:
            dialogue_width = getattr(config, 'DEFAULT_TEXT_WIDTH', 80)
        
        # 为说话者着色
        colored_speaker = cls.colorize(speaker, speaker_color, 'bold')
        
        # 格式化对话内容
        wrapped_dialogue = cls.wrap_text(dialogue, dialogue_width)
        
        return f"{colored_speaker}:\n{wrapped_dialogue}"
    
    @classmethod
    def highlight_words(cls, text: str, words: List[str], color: str = 'yellow') -> str:
        """高亮文本中的特定单词
        
        Args:
            text: 原始文本
            words: 要高亮的单词列表
            color: 高亮颜色
            
        Returns:
            str: 高亮后的文本
        """
        # 转义正则特殊字符
        escaped_words = [re.escape(word) for word in words]
        
        # 创建正则表达式模式
        pattern = '|'.join(escaped_words)
        
        # 定义替换函数
        def replace_word(match):
            return cls.colorize(match.group(0), color, 'bold')
        
        # 执行替换
        return re.sub(pattern, replace_word, text, flags=re.IGNORECASE)
    
    @classmethod
    def format_table(cls, headers: List[str], rows: List[List[str]], 
                    widths: List[int] = None, align: str = 'left') -> str:
        """格式化表格
        
        Args:
            headers: 表头列表
            rows: 数据行列表
            widths: 各列宽度列表，如果为None则自动计算
            align: 对齐方式 ('left', 'center', 'right')
            
        Returns:
            str: 格式化的表格
        """
        # 计算列宽度
        if widths is None:
            widths = []
            for i in range(len(headers)):
                # 找出该列最长的字符串
                max_width = len(headers[i])
                for row in rows:
                    if i < len(row):
                        max_width = max(max_width, len(cls.strip_colors(str(row[i]))))
                widths.append(max_width + 2)  # 增加2个空格的填充
        
        # 格式化分隔线
        def format_separator():
            separator = '+'
            for width in widths:
                separator += '-' * width + '+'
            return separator
        
        # 格式化行
        def format_row(items):
            row = '|'
            for i, item in enumerate(items):
                item_str = str(item)
                if i < len(widths):
                    if align == 'left':
                        formatted_item = item_str.ljust(widths[i] - 2).center(widths[i])
                    elif align == 'right':
                        formatted_item = item_str.rjust(widths[i] - 2).center(widths[i])
                    else:  # center
                        formatted_item = item_str.center(widths[i])
                    row += formatted_item + '|'
            return row
        
        # 构建表格
        lines = []
        lines.append(format_separator())
        lines.append(format_row(headers))
        lines.append(format_separator())
        
        for row in rows:
            lines.append(format_row(row))
        
        lines.append(format_separator())
        
        return '\n'.join(lines)
    
    @classmethod
    def format_number(cls, number: int, separator: str = ',') -> str:
        """格式化数字，添加千位分隔符
        
        Args:
            number: 要格式化的数字
            separator: 千位分隔符
            
        Returns:
            str: 格式化后的数字字符串
        """
        return f"{number:,}".replace(',', separator)
    
    @classmethod
    def parse_command(cls, command_str: str) -> Tuple[str, List[str]]:
        """解析命令字符串，分离命令名和参数
        
        Args:
            command_str: 命令字符串
            
        Returns:
            Tuple[str, List[str]]: (命令名, 参数列表)
        """
        # 分割命令字符串
        parts = command_str.strip().split()
        if not parts:
            return '', []
        
        # 提取命令名和参数
        command = parts[0].lower()
        args = parts[1:]
        
        return command, args
    
    @classmethod
    def capitalize_sentences(cls, text: str) -> str:
        """将每个句子的首字母大写
        
        Args:
            text: 原始文本
            
        Returns:
            str: 处理后的文本
        """
        # 使用正则表达式将每个句子的首字母大写
        return re.sub(r'(^|[.!?]\s+)([a-z])', lambda m: m.group(1) + m.group(2).upper(), text)


# 常用文本格式化函数（便于快速使用）
def color_text(text: str, color: str, style: str = None) -> str:
    """快速为文本添加颜色
    
    Args:
        text: 要着色的文本
        color: 颜色名称
        style: 样式名称
        
    Returns:
        str: 着色后的文本
    """
    return TextUtils.colorize(text, color, style)


def wrap_text(text: str, width: int = None) -> str:
    """快速换行文本
    
    Args:
        text: 要换行的文本
        width: 每行最大宽度
        
    Returns:
        str: 换行后的文本
    """
    return TextUtils.wrap_text(text, width)


def create_dialogue(speaker: str, dialogue: str) -> str:
    """快速创建对话文本
    
    Args:
        speaker: 说话者
        dialogue: 对话内容
        
    Returns:
        str: 格式化的对话
    """
    return TextUtils.format_dialogue(speaker, dialogue)


def create_notification(message: str, type: str = 'info') -> str:
    """创建通知文本
    
    Args:
        message: 通知内容
        type: 通知类型 ('info', 'success', 'warning', 'error')
        
    Returns:
        str: 格式化的通知
    """
    # 映射类型到颜色
    color_map = {
        'info': 'blue',
        'success': 'green',
        'warning': 'yellow',
        'error': 'red'
    }
    
    # 映射类型到前缀
    prefix_map = {
        'info': '[信息]',
        'success': '[成功]',
        'warning': '[警告]',
        'error': '[错误]'
    }
    
    color = color_map.get(type, 'blue')
    prefix = prefix_map.get(type, '[信息]')
    
    # 格式化通知
    colored_prefix = color_text(prefix, color, 'bold')
    return f"{colored_prefix} {message}"


# 测试示例
if __name__ == "__main__":
    # 测试文本换行
    long_text = "这是一段非常长的文本，用于测试自动换行功能。当文本长度超过指定宽度时，应该自动分割成多行显示，确保阅读体验良好。"
    logger.debug("=== 文本换行测试 ===")
    logger.debug(wrap_text(long_text, 40))
    logger.debug("")
    
    # 测试文本颜色
    logger.debug("=== 文本颜色测试 ===")
    logger.debug(color_text("这是红色文本", "red"))
    logger.debug(color_text("这是蓝色粗体文本", "blue", "bold"))
    logger.debug("")
    
    # 测试对话格式化
    logger.debug("=== 对话格式化测试 ===")
    logger.debug(create_dialogue("NPC", "你好，冒险者！欢迎来到我们的村庄。这里有很多任务等着你去完成。"))
    logger.debug("")
    
    # 测试文本框
    logger.debug("=== 文本框测试 ===")
    logger.debug(TextUtils.create_box("这是一个文本框示例，用于显示重要信息或提示。", "示例文本框", 50))
    logger.debug("")
    
    # 测试通知
    logger.debug("=== 通知测试 ===")
    logger.debug(create_notification("这是一条信息通知", "info"))
    logger.debug(create_notification("操作成功完成", "success"))
    logger.debug(create_notification("注意：此操作不可逆", "warning"))
    logger.debug(create_notification("错误：无法连接到服务器", "error"))
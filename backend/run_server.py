#!/usr/bin/env python3
"""
MUD服务器启动脚本
"""

import subprocess
import sys
import os
import logging
from config import cfg

# 设置日志配置
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler()]
)

logger = logging.getLogger("RunServer")

def install_dependencies():
    """安装依赖"""
    logger.info("正在安装依赖...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
        logger.info("依赖安装完成！")
        return True
    except subprocess.CalledProcessError:
        logger.error("依赖安装失败，请手动运行: pip install -r requirements.txt")
        return False

def main():
    """主函数"""
    logger.info("=== 单人MUD服务器 ===")
    
    # 检查依赖
    try:
        import websockets
    except ImportError:
        logger.info("缺少依赖，开始安装...")
        if not install_dependencies():
            sys.exit(1)
    
    # 启动服务器
    logger.info("启动MUD服务器...")
    logger.info(f"服务器地址: ws://localhost:{cfg.websocket.PORT}")
    logger.info("按 Ctrl+C 停止服务器")
    logger.info("-" * 40)
    
    try:
        subprocess.run([sys.executable, "main.py"])
    except KeyboardInterrupt:
        logger.info("服务器已停止")

if __name__ == "__main__":
    main()
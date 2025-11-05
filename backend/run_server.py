#!/usr/bin/env python3
"""
MUD服务器启动脚本
"""

import subprocess
import sys
import os

def install_dependencies():
    """安装依赖"""
    print("正在安装依赖...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
        print("依赖安装完成！")
        return True
    except subprocess.CalledProcessError:
        print("依赖安装失败，请手动运行: pip install -r requirements.txt")
        return False

def main():
    """主函数"""
    print("=== 单人MUD服务器 ===")
    
    # 检查依赖
    try:
        import websockets
    except ImportError:
        print("缺少依赖，开始安装...")
        if not install_dependencies():
            sys.exit(1)
    
    # 启动服务器
    print("启动MUD服务器...")
    print("服务器地址: ws://localhost:8765")
    print("按 Ctrl+C 停止服务器")
    print("-" * 40)
    
    try:
        subprocess.run([sys.executable, "mud_server.py"])
    except KeyboardInterrupt:
        print("\n服务器已停止")

if __name__ == "__main__":
    main()
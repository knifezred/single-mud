#!/bin/bash

# MUD游戏项目启动脚本
# 功能：同时启动后端WebSocket服务器和前端开发服务器

echo "=== 单人MUD游戏启动脚本 ==="
echo "正在启动项目服务..."

# 颜色定义
GREEN="\033[0;32m"
YELLOW="\033[1;33m"
RED="\033[0;31m"
NC="\033[0m" # No Color

# 检查目录结构
if [ ! -d "backend" ] || [ ! -d "frontend" ]; then
    echo -e "${RED}错误：找不到backend或frontend目录${NC}"
    echo "请确保在正确的项目根目录下运行此脚本"
    exit 1
fi

# 创建日志目录
mkdir -p logs

# 启动后端服务的函数
start_backend() {
    echo -e "${GREEN}[后端]${NC} 开始启动后端服务..."
    cd backend || exit 1
    
    # 检查虚拟环境
    if [ ! -d "venv" ]; then
        echo -e "${YELLOW}[后端]${NC} 未找到虚拟环境，正在创建..."
        python3 -m venv venv
        if [ $? -ne 0 ]; then
            echo -e "${RED}[后端]${NC} 创建虚拟环境失败"
            exit 1
        fi
    fi
    
    # 激活虚拟环境
    echo -e "${GREEN}[后端]${NC} 激活虚拟环境..."
    source venv/bin/activate
    
    # 安装依赖
    echo -e "${GREEN}[后端]${NC} 安装依赖..."
    pip install -r requirements.txt > ../logs/backend_install.log 2>&1
    if [ $? -ne 0 ]; then
        echo -e "${RED}[后端]${NC} 依赖安装失败，请查看 logs/backend_install.log"
        exit 1
    fi
    
    # 启动后端服务
    echo -e "${GREEN}[后端]${NC} 启动WebSocket服务器..."
    echo -e "${GREEN}[后端]${NC} 服务地址: ws://localhost:8765"
    python run_server.py > ../logs/backend.log 2>&1 &
    BACKEND_PID=$!
    
    # 等待服务启动
    sleep 2
    
    # 检查服务是否启动成功
    if ! ps -p $BACKEND_PID > /dev/null; then
        echo -e "${RED}[后端]${NC} 服务启动失败，请查看 logs/backend.log"
        exit 1
    fi
    
    echo -e "${GREEN}[后端]${NC} 服务启动成功，PID: $BACKEND_PID"
    cd ..
}

# 启动前端服务的函数
start_frontend() {
    echo -e "${GREEN}[前端]${NC} 开始启动前端服务..."
    cd frontend || exit 1
    
    # 安装依赖
    echo -e "${GREEN}[前端]${NC} 安装依赖..."
    pnpm install > ../logs/frontend_install.log 2>&1
    if [ $? -ne 0 ]; then
        echo -e "${RED}[前端]${NC} 依赖安装失败，请查看 logs/frontend_install.log"
        exit 1
    fi
    
    # 启动前端服务
    echo -e "${GREEN}[前端]${NC} 启动开发服务器..."
    npm run dev > ../logs/frontend.log 2>&1 &
    FRONTEND_PID=$!
    
    # 等待服务启动
    sleep 3
    
    # 检查服务是否启动成功
    if ! ps -p $FRONTEND_PID > /dev/null; then
        echo -e "${RED}[前端]${NC} 服务启动失败，请查看 logs/frontend.log"
        exit 1
    fi
    
    echo -e "${GREEN}[前端]${NC} 服务启动成功，PID: $FRONTEND_PID"
    cd ..
}

# 清理函数
cleanup() {
    echo -e "\n${YELLOW}正在关闭所有服务...${NC}"
    
    # 1. 先尝试优雅终止直接启动的进程
    if [ ! -z "$BACKEND_PID" ] && ps -p $BACKEND_PID > /dev/null; then
        kill -TERM $BACKEND_PID 2>/dev/null
        # 等待进程自行终止
        wait $BACKEND_PID 2>/dev/null || true
        # 如果还在运行，强制终止
        if ps -p $BACKEND_PID > /dev/null; then
            kill -KILL $BACKEND_PID 2>/dev/null
        fi
        echo -e "${GREEN}[后端]${NC} 主服务已停止"
    fi
    
    if [ ! -z "$FRONTEND_PID" ] && ps -p $FRONTEND_PID > /dev/null; then
        kill -TERM $FRONTEND_PID 2>/dev/null
        # 等待进程自行终止
        wait $FRONTEND_PID 2>/dev/null || true
        # 如果还在运行，强制终止
        if ps -p $FRONTEND_PID > /dev/null; then
            kill -KILL $FRONTEND_PID 2>/dev/null
        fi
        echo -e "${GREEN}[前端]${NC} 主服务已停止"
    fi
    
    # 2. 查找并终止所有相关的子进程
    # 终止与后端相关的Python进程
    BACKEND_CHILDREN=$(ps -ef | grep -E 'python.*(run_server|mud_server)\.py' | grep -v grep | awk '{print $2}')
    if [ ! -z "$BACKEND_CHILDREN" ]; then
        kill -KILL $BACKEND_CHILDREN 2>/dev/null
        echo -e "${GREEN}[后端]${NC} 所有子进程已终止"
    fi
    
    # 终止与前端相关的Node进程
    FRONTEND_CHILDREN=$(ps -ef | grep -E 'node.*(vite|npm)' | grep -v grep | awk '{print $2}')
    if [ ! -z "$FRONTEND_CHILDREN" ]; then
        kill -KILL $FRONTEND_CHILDREN 2>/dev/null
        echo -e "${GREEN}[前端]${NC} 所有子进程已终止"
    fi
    
    echo -e "${GREEN}所有服务已关闭${NC}"
}

# 注册清理函数
trap cleanup EXIT INT TERM

# 主逻辑
start_backend
start_frontend

echo -e "\n${GREEN}=== 服务启动完成 ===${NC}"
echo -e "${GREEN}[后端]${NC} WebSocket服务: ws://localhost:8765"
echo -e "${GREEN}[前端]${NC} 开发服务器: http://localhost:5173 (默认)"
echo -e "${YELLOW}按 Ctrl+C 停止所有服务${NC}"
echo -e "${YELLOW}查看日志: logs/backend.log, logs/frontend.log${NC}"
echo ""

# 保持脚本运行，等待信号
wait
# 单人MUD游戏服务端

一个使用Python和WebSocket实现的简单单人MUD（多用户地牢）游戏服务端。

## 功能特性

- ✅ WebSocket实时通信
- ✅ 简单的游戏世界（4个房间）
- ✅ 基本命令系统（移动、查看、状态）
- ✅ 单人游戏体验
- ✅ 极简代码实现

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 启动服务器

```bash
# 方式1：使用启动脚本
python run_server.py

# 方式2：直接运行
python mud_server.py
```

服务器将启动在 `ws://localhost:8765`

### 3. 连接客户端

使用任何WebSocket客户端连接，或运行测试客户端：

```bash
python test_client.py
```

## 可用命令

- `help` - 显示帮助信息
- `look` - 查看当前房间
- `go <方向>` - 移动（北、南、东、西）
- `status` - 查看玩家状态

## 项目结构

```
single-mud/
├── mud_server.py      # 主服务器文件
├── run_server.py      # 启动脚本
├── test_client.py     # 测试客户端
├── requirements.txt   # 依赖文件
└── README.md          # 说明文档
```

## 技术架构

- **WebSocket服务器**: 使用 `websockets` 库实现实时通信
- **游戏逻辑**: 简单的房间-出口模型
- **玩家管理**: 单玩家连接处理
- **命令解析**: JSON格式的命令处理

## 扩展建议

这个实现是最小功能版本，可以扩展：

1. 添加更多房间和地图
2. 实现物品系统
3. 添加战斗机制
4. 支持多玩家
5. 添加持久化存储

## 许可证

MIT License
#!/bin/bash

# ========================================
# Price Monitor - 启动脚本
# ========================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(dirname "$SCRIPT_DIR")"
cd "$APP_DIR"

# 激活虚拟环境
if [ -d "venv" ]; then
    source venv/bin/activate
else
    echo "错误: 未找到虚拟环境，请先运行 ./deploy/install.sh"
    exit 1
fi

# 检查配置文件
if [ ! -f "config.yaml" ]; then
    echo "错误: 配置文件 config.yaml 不存在"
    echo "请运行: cp config.yaml.example config.yaml 并进行配置"
    exit 1
fi

if [ "$1" == "--daemon" ] || [ "$1" == "-d" ]; then
    echo "启动后台服务..."
    launchctl load ~/Library/LaunchAgents/com.user.price-monitor.plist 2>/dev/null || true
    launchctl start com.user.price-monitor
    echo "✓ 后台服务已启动（每小时运行一次）"
    echo "  日志: tail -f ${APP_DIR}/data/logs/launchd.out.log"
    echo "  错误: tail -f ${APP_DIR}/data/logs/launchd.err.log"
else
    echo "运行一次价格监控..."
    python3 monitor.py --once
fi

#!/bin/bash

# ========================================
# Price Monitor - 状态查看脚本
# ========================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(dirname "$SCRIPT_DIR")"
cd "$APP_DIR"

# 激活虚拟环境
if [ -d "venv" ]; then
    source venv/bin/activate
fi

echo "=========================================="
echo "  Price Monitor 服务状态"
echo "=========================================="
echo ""

# 检查后台服务状态
if launchctl list | grep -q "com.user.price-monitor"; then
    echo "后台服务: 运行中"
else
    echo "后台服务: 未运行"
fi

echo ""
echo "应用路径: $APP_DIR"
echo ""

# 显示监控状态
if [ -f "config.yaml" ]; then
    echo "配置文件: 已配置"
    python3 monitor.py --status
else
    echo "配置文件: 未找到，请先复制 config.yaml.example 为 config.yaml"
fi

echo ""
echo "最近日志:"
LOG_FILE="data/logs/monitor_$(date +%Y%m%d).log"
if [ -f "$LOG_FILE" ]; then
    tail -n 20 "$LOG_FILE"
else
    echo "  今日暂无日志"
fi

echo ""
echo "LaunchD 输出日志:"
if [ -f "data/logs/launchd.out.log" ]; then
    tail -n 10 "data/logs/launchd.out.log"
else
    echo "  暂无日志"
fi

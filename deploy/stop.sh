#!/bin/bash

# ========================================
# Price Monitor - 停止脚本
# ========================================

echo "停止后台服务..."
launchctl stop com.user.price-monitor 2>/dev/null || true
launchctl unload ~/Library/LaunchAgents/com.user.price-monitor.plist 2>/dev/null || true
echo "✓ 后台服务已停止"

#!/bin/bash
set -e

# ========================================
# Price Monitor - Mac Mini 安装脚本
# ========================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(dirname "$SCRIPT_DIR")"
APP_NAME="price-monitor"
PLIST_NAME="com.user.${APP_NAME}.plist"
LAUNCHD_DIR="$HOME/Library/LaunchAgents"

echo "=========================================="
echo "  Price Monitor - Mac 安装程序"
echo "=========================================="
echo ""
echo "安装路径: $APP_DIR"
echo ""

# 1. 检查 Python
echo "[1/6] 检查 Python 环境..."
if command -v python3 &> /dev/null; then
    PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
    echo "      ✓ Python 版本: $PYTHON_VERSION"
else
    echo "      ✗ 未找到 python3，请先安装 Python 3.8+"
    echo "        推荐: brew install python3"
    exit 1
fi

# 2. 创建虚拟环境
echo "[2/6] 创建虚拟环境..."
cd "$APP_DIR"
if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo "      ✓ 虚拟环境已创建"
else
    echo "      ✓ 虚拟环境已存在"
fi

# 3. 安装依赖
echo "[3/6] 安装 Python 依赖..."
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
echo "      ✓ 依赖安装完成"

# 4. 安装 Playwright 浏览器
echo "[4/6] 安装 Playwright Chromium..."
python3 -m playwright install chromium
echo "      ✓ 浏览器安装完成"

# 5. 初始化配置
echo "[5/6] 初始化配置..."
if [ ! -f "config.yaml" ]; then
    cp config.yaml.example config.yaml
    echo "      ✓ 已创建 config.yaml（请编辑配置商品链接）"
else
    echo "      ✓ config.yaml 已存在，保留现有配置"
fi

# 确保数据目录存在
mkdir -p data/screenshots data/logs
echo "      ✓ 数据目录已就绪"

# 6. 安装 LaunchAgent（开机自启 + 后台运行）
echo "[6/6] 配置后台服务..."
mkdir -p "$LAUNCHD_DIR"

cat > "$LAUNCHD_DIR/$PLIST_NAME" << EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.user.price-monitor</string>
    <key>ProgramArguments</key>
    <array>
        <string>${APP_DIR}/venv/bin/python</string>
        <string>${APP_DIR}/monitor.py</string>
        <string>--once</string>
    </array>
    <key>WorkingDirectory</key>
    <string>${APP_DIR}</string>
    <key>StartInterval</key>
    <integer>21600</integer>
    <key>RunAtLoad</key>
    <true/>
    <key>StandardOutPath</key>
    <string>${APP_DIR}/data/logs/launchd.out.log</string>
    <key>StandardErrorPath</key>
    <string>${APP_DIR}/data/logs/launchd.err.log</string>
    <key>EnvironmentVariables</key>
    <dict>
        <key>PATH</key>
        <string>/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string>
    </dict>
</dict>
</plist>
EOF

echo "      ✓ LaunchAgent 已安装到 $LAUNCHD_DIR/$PLIST_NAME"

echo ""
echo "=========================================="
echo "  安装完成！"
echo "=========================================="
echo ""
echo "下一步操作："
echo ""
echo "1. 运行交互式配置向导（推荐）："
echo "   ${APP_DIR}/deploy/setup.sh"
echo ""
echo "2. 或手动编辑配置文件："
echo "   open ${APP_DIR}/config.yaml"
echo ""
echo "3. 测试运行一次："
echo "   cd ${APP_DIR} && ./deploy/start.sh"
echo ""
echo "4. 查看状态："
echo "   cd ${APP_DIR} && ./deploy/status.sh"
echo ""
echo "5. 启动后台服务（每6小时自动运行）："
echo "   cd ${APP_DIR} && ./deploy/start.sh --daemon"
echo ""
echo "6. 停止后台服务："
echo "   cd ${APP_DIR} && ./deploy/stop.sh"
echo ""

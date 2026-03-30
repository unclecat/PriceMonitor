#!/bin/bash

# 价格监控启动脚本

# 获取脚本所在目录
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

# 检查虚拟环境
if [ -d "venv" ]; then
    echo "激活虚拟环境..."
    source venv/bin/activate
else
    echo "警告: 未找到虚拟环境，使用系统 Python"
fi

# 检查配置文件
if [ ! -f "config.yaml" ]; then
    echo "错误: 配置文件 config.yaml 不存在"
    echo "请复制 config.yaml.example 为 config.yaml 并进行配置"
    exit 1
fi

# 显示菜单
echo ""
echo "=========================================="
echo "       价格监控工具"
echo "=========================================="
echo ""
echo "请选择操作:"
echo "1) 启动定时监控"
echo "2) 运行一次监控"
echo "3) 查看监控状态"
echo "4) 查看价格历史"
echo "5) 测试浏览器截图"
echo "q) 退出"
echo ""
read -p "输入选项 [1-5/q]: " choice

case $choice in
    1)
        echo "启动定时监控..."
        python monitor.py
        ;;
    2)
        echo "运行一次监控..."
        python monitor.py --once
        ;;
    3)
        python monitor.py --status
        ;;
    4)
        read -p "输入产品名称: " product
        read -p "输入平台(可选，留空显示所有): " platform
        if [ -z "$platform" ]; then
            python monitor.py --history "$product"
        else
            python monitor.py --history "$product" --platform "$platform"
        fi
        ;;
    5)
        echo "运行测试..."
        python test_capture.py
        ;;
    q|Q)
        echo "退出"
        exit 0
        ;;
    *)
        echo "无效选项"
        exit 1
        ;;
esac

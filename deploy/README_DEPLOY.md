# Price Monitor - Mac Mini 部署指南

## 快速开始

```bash
# 1. 解压部署包
tar -xzf price-monitor-mac.tar.gz
cd "Price Monitor"

# 2. 运行安装脚本
./deploy/install.sh

# 3. 运行交互式配置向导（配置商品、钉钉、Cookie）
./deploy/setup.sh

# 4. 测试运行一次
./deploy/start.sh

# 5. 启动后台定时监控（每6小时自动运行）
./deploy/start.sh --daemon
```

## 目录结构

```
price-monitor/
├── browser.py           # 浏览器截图模块
├── config.yaml          # 配置文件（需手动编辑）
├── config.yaml.example  # 配置示例
├── database.py          # 数据库存储
├── deploy/              # 部署脚本
│   ├── install.sh       # 安装脚本
│   ├── start.sh         # 启动脚本
│   ├── stop.sh          # 停止脚本
│   ├── status.sh        # 状态查看
│   └── README_DEPLOY.md # 本文件
├── monitor.py           # 主程序
├── notifier.py          # 通知模块
├── ocr_engine.py        # OCR 识别
├── requirements.txt     # Python 依赖
├── run.sh               # 交互式运行脚本
├── test_capture.py      # 测试工具
├── utils.py             # 工具函数
├── data/
│   ├── prices.db        # SQLite 数据库
│   ├── screenshots/     # 截图目录
│   └── logs/            # 日志目录
└── venv/                # Python 虚拟环境
```

## 常用命令

| 命令 | 说明 |
|------|------|
| `./deploy/start.sh` | 手动运行一次监控 |
| `./deploy/setup.sh` | 交互式配置向导（商品/钉钉/Cookie） |
| `./deploy/start.sh --daemon` | 启动后台定时服务 |
| `./deploy/stop.sh` | 停止后台服务 |
| `./deploy/status.sh` | 查看运行状态和价格历史 |
| `python3 test_capture.py --screenshot` | 测试截图功能 |
| `python3 test_capture.py --ocr <图片>` | 测试 OCR 识别 |

## 配置文件说明

编辑 `config.yaml` 中的 `products` 部分：

```yaml
products:
  - name: "iPhone 15 Pro Max 256GB"
    platforms:
      - name: "jd"
        url: "https://item.jd.com/100012043978.html"
      - name: "tmall"
        url: "https://detail.tmall.com/item.htm?id=123456789"
```

## 后台服务机制

安装脚本会在 `~/Library/LaunchAgents/com.user.price-monitor.plist` 注册一个 launchd 服务：

- **运行频率**：每 **6 小时**执行一次 `monitor.py --once`
- **开机自启**：Mac 重启后自动恢复运行
- **日志位置**：
  - 应用日志：`data/logs/monitor_YYYYMMDD.log`
  - 服务输出：`data/logs/launchd.out.log`
  - 服务错误：`data/logs/launchd.err.log`

## 通知配置

默认通知方式为 `console`（仅输出到日志）。

如需邮件/Webhook/钉钉通知，修改 `config.yaml` 中的 `notification` 部分。

## 系统要求

- macOS 10.15+
- Python 3.8+
- 2GB+ 内存（PaddleOCR 需要）
- 网络连接（首次运行会自动下载 OCR 模型）

## 故障排查

### 1. 后台服务没有运行
```bash
# 检查服务状态
launchctl list | grep price-monitor

# 重新加载服务
./deploy/stop.sh
./deploy/start.sh --daemon
```

### 2. OCR 识别不准确
调整 `config.yaml` 中对应平台的 `crop_regions` 裁剪区域。

### 3. 页面加载失败或被反爬
- 将 `browser.headless` 设为 `false` 观察浏览器行为
- 增加 `browser.page_load_timeout` 超时时间
- 使用 `./deploy/setup.sh` 配置平台 Cookie（支持 EditThisCookie 导出的 JSON 格式）

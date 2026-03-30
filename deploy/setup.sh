#!/bin/bash

# ========================================
# Price Monitor - 交互式配置向导
# ========================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(dirname "$SCRIPT_DIR")"
CONFIG_FILE="$APP_DIR/config.yaml"

echo "=========================================="
echo "  Price Monitor - 交互式配置向导"
echo "=========================================="
echo ""

# 确保配置文件存在
if [ ! -f "$CONFIG_FILE" ]; then
    cp "$APP_DIR/config.yaml.example" "$CONFIG_FILE"
    echo "已创建新配置文件: $CONFIG_FILE"
    echo ""
fi

# 使用 Python 进行 YAML 读写
python3 << 'PYTHON_SCRIPT'
import yaml
import os
import sys

config_file = os.environ.get('CONFIG_FILE', 'config.yaml')

def load_config():
    with open(config_file, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f) or {}

def save_config(config):
    with open(config_file, 'w', encoding='utf-8') as f:
        yaml.dump(config, f, allow_unicode=True, sort_keys=False, default_flow_style=False)
    print(f"\n✓ 配置已保存到: {config_file}\n")

def input_with_default(prompt, default=""):
    try:
        if default:
            val = input(f"{prompt} [{default}]: ").strip()
            return val if val else default
        return input(f"{prompt}: ").strip()
    except EOFError:
        return default

def setup_products(config):
    print("\n" + "="*50)
    print("【商品配置】")
    print("="*50)
    
    products = config.get('products', [])
    
    while True:
        print(f"\n当前已配置 {len(products)} 个商品:")
        for i, p in enumerate(products, 1):
            print(f"  {i}. {p.get('name', '未命名')}")
            for plat in p.get('platforms', []):
                url = plat.get('url', '')
                status = "✓" if url else "✗"
                print(f"     [{status}] {plat.get('name', '')}: {url[:50]}{'...' if len(url) > 50 else ''}")
        
        print("\n操作选项:")
        print("  1) 添加商品")
        print("  2) 编辑商品")
        print("  3) 删除商品")
        print("  0) 返回主菜单")
        
        try:
            choice = input("\n请选择 [0-3]: ").strip()
        except EOFError:
            choice = "0"
        
        if choice == "0":
            break
        
        elif choice == "1":
            name = input_with_default("商品名称", "iPhone 15 Pro Max 256GB")
            platforms = []
            
            for plat_name, plat_label in [
                ("jd", "京东"),
                ("tmall", "天猫"),
                ("pdd", "拼多多"),
                ("douyin", "抖音")
            ]:
                url = input_with_default(f"  {plat_label} 链接（不需要留空）", "")
                if url:
                    platforms.append({"name": plat_name, "url": url, "price_selector": ""})
            
            if platforms:
                products.append({"name": name, "platforms": platforms})
                print(f"✓ 已添加商品: {name}")
            else:
                print("✗ 未配置任何平台链接，跳过添加")
        
        elif choice == "2":
            if not products:
                print("没有可编辑的商品")
                continue
            idx = input_with_default("要编辑的商品编号")
            try:
                idx = int(idx) - 1
                if 0 <= idx < len(products):
                    p = products[idx]
                    p['name'] = input_with_default("商品名称", p.get('name', ''))
                    for plat in p.get('platforms', []):
                        plat['url'] = input_with_default(f"  {plat['name']} 链接", plat.get('url', ''))
                    print("✓ 商品已更新")
                else:
                    print("✗ 无效的编号")
            except ValueError:
                print("✗ 请输入数字")
        
        elif choice == "3":
            if not products:
                print("没有可删除的商品")
                continue
            idx = input_with_default("要删除的商品编号")
            try:
                idx = int(idx) - 1
                if 0 <= idx < len(products):
                    removed = products.pop(idx)
                    print(f"✓ 已删除: {removed.get('name')}")
                else:
                    print("✗ 无效的编号")
            except ValueError:
                print("✗ 请输入数字")
    
    config['products'] = products
    return config

def setup_dingtalk(config):
    print("\n" + "="*50)
    print("【钉钉通知配置】")
    print("="*50)
    print("提示: 在钉钉群设置 -> 智能群助手 -> 添加机器人 -> 获取 Webhook")
    print("")
    
    notify = config.get('notification', {})
    dingtalk = notify.get('dingtalk', {})
    
    webhook = input_with_default("钉钉 Webhook 地址", dingtalk.get('webhook_url', ''))
    secret = input_with_default("钉钉 Secret（如设置了加签则必填）", dingtalk.get('secret', ''))
    
    notify['dingtalk'] = {
        'webhook_url': webhook,
        'secret': secret
    }
    
    if webhook:
        notify['method'] = 'dingtalk'
        print("\n✓ 钉钉通知已启用，通知方式已设为 dingtalk")
    else:
        print("\n! Webhook 为空，钉钉通知未启用")
    
    config['notification'] = notify
    return config

def setup_cookies(config):
    print("\n" + "="*50)
    print("【Cookie 配置】")
    print("="*50)
    print("提示: 使用浏览器登录后，通过 EditThisCookie 等插件导出 JSON 格式 Cookie")
    print("      将 Cookie 文件放到本机任意位置，然后填写绝对路径")
    print("")
    
    cookies = config.get('cookies', {})
    
    for plat_name, plat_label in [
        ("jd", "京东"),
        ("tmall", "天猫"),
        ("pdd", "拼多多"),
        ("douyin", "抖音")
    ]:
        key = f"{plat_name}_cookie_file"
        current = cookies.get(key, '')
        path = input_with_default(f"{plat_label} Cookie 文件路径", current)
        if path:
            if os.path.exists(path):
                cookies[key] = path
                print(f"  ✓ 文件存在")
            else:
                cookies[key] = path
                print(f"  ! 文件暂不存在，运行时若不存在将跳过")
        else:
            cookies[key] = ""
    
    config['cookies'] = cookies
    return config

def main():
    config = load_config()
    
    while True:
        print("\n" + "="*50)
        print("主菜单")
        print("="*50)
        print("  1) 配置监控商品")
        print("  2) 配置钉钉通知")
        print("  3) 配置平台 Cookie")
        print("  4) 查看当前配置")
        print("  0) 保存并退出")
        
        try:
            choice = input("\n请选择 [0-4]: ").strip()
        except EOFError:
            choice = "0"
        
        if choice == "0":
            save_config(config)
            break
        elif choice == "1":
            config = setup_products(config)
            save_config(config)
        elif choice == "2":
            config = setup_dingtalk(config)
            save_config(config)
        elif choice == "3":
            config = setup_cookies(config)
            save_config(config)
        elif choice == "4":
            print("\n" + "-"*50)
            print(yaml.dump(config, allow_unicode=True, sort_keys=False))
            print("-"*50)
        else:
            print("无效选项")

if __name__ == '__main__':
    main()
PYTHON_SCRIPT

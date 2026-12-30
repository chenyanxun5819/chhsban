#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
打包脚本：将 sync_to_kv.py 打包为独立 EXE
"""

import os
import sys
from pathlib import Path

# 检查 PyInstaller 是否已安装
try:
    import PyInstaller.__main__
except ImportError:
    print("❌ PyInstaller 未安装")
    print("   请运行: pip install pyinstaller")
    sys.exit(1)

script_dir = Path(__file__).parent
script_path = script_dir / "sync_to_kv.py"
output_dir = script_dir / "dist"
build_dir = script_dir / "build"

if not script_path.exists():
    print(f"❌ 找不到脚本: {script_path}")
    sys.exit(1)

print("🔨 开始打包 SMS 同步脚本为 EXE...")
print(f"   脚本: {script_path}")
print(f"   输出: {output_dir / 'sync_to_kv.exe'}")

# PyInstaller 参数
pyinstaller_args = [
    str(script_path),
    '--onefile',                    # 生成单个 EXE
    '--console',                    # 保留控制台窗口（显示输出）
    f'--distpath={output_dir}',    # 输出目录
    f'--buildpath={build_dir}',    # 临时构建目录
    '--name=sync_to_kv',           # EXE 名称
    '--icon=NONE',                 # 不设置图标
]

# 添加隐藏模块
hidden_modules = [
    'requests',
    'openpyxl',
    'dotenv',
]

for module in hidden_modules:
    pyinstaller_args.append(f'--hidden-import={module}')

# 执行 PyInstaller
print("\n" + "=" * 60)
try:
    PyInstaller.__main__.run(pyinstaller_args)

    exe_path = output_dir / "sync_to_kv.exe"
    if exe_path.exists():
        print("\n" + "=" * 60)
        print("✅ 打包成功！")
        print(f"   输出文件: {exe_path}")
        print(f"   文件大小: {exe_path.stat().st_size / (1024*1024):.1f} MB")
        print("\n📝 使用方法:")
        print("   1. 确保 .env 文件在同一目录")
        print("   2. 双击运行 sync_to_kv.exe")
        print("   3. 会弹出控制台窗口显示进度")
        print("   4. 同步完成或出错时会显示结果")
        print("\n💡 提示:")
        print("   - EXE 需要与 .env 文件在同一目录或父目录")
        print("   - 首次运行可能较慢（依赖库加载）")
        print("   - 可以在 Windows 任务计划表中设置定时运行")
    else:
        print("❌ 打包失败，未找到输出文件")
        sys.exit(1)

except Exception as e:
    print(f"\n❌ 打包出错: {str(e)}")
    sys.exit(1)

#!/usr/bin/env python3
"""一键启动：先运行折价评估引擎，再自动打开交互网页。

用法：
    python 启动应用.py              # 跑引擎 + 打开可分享的在线网页
    python 启动应用.py --local      # 跑引擎 + 打开本地网页（无网络时）
    python 启动应用.py --no-charts  # 其他参数原样传给引擎

脚本做两件事：
1. 调用 src.pipeline.main() 跑完整分析链路（清洗 → 估价 → 模拟 → 保存）；
2. 用系统默认浏览器打开交互网页。

默认打开云端链接（https:// 开头），别人复制该地址也能访问；
加 --local 则打开本目录下的 HTML 文件（仅本机可见，file:// 开头）。
不修改任何现有模块，不改变 config.json。
"""

from __future__ import annotations

import sys
import webbrowser
from pathlib import Path
from typing import List, Tuple

from src.pipeline import main as run_engine

# 发布到云端的交互网页地址（任何人复制都能打开）
ONLINE_URL = (
    "https://used-goods-valuation.app.workbuddy.host/"
    "?sharecode=J32N3SJ36N"
)

# 本地网页文件名（与本脚本同目录）
WEB_PAGE = "二手估价交互应用.html"


def split_args(argv: List[str]) -> Tuple[List[str], bool]:
    """把脚本自己的开关与引擎参数分开。

    Args:
        argv: 命令行参数列表（不含脚本名）。

    Returns:
        Tuple[List[str], bool]: (交给引擎的参数, 是否打开本地文件)。
    """
    engine_args = [a for a in argv if a not in ("--local", "--online")]
    use_local = "--local" in argv
    return engine_args, use_local


def open_web_page(use_local: bool = False) -> bool:
    """用默认浏览器打开交互网页。

    Args:
        use_local: True 打开本地 HTML，False 打开云端链接。

    Returns:
        bool: 是否成功发起打开动作。
    """
    if not use_local:
        print("[提示] 正在打开在线网页（可分享给他人）：")
        print("       %s" % ONLINE_URL)
        try:
            return webbrowser.open(ONLINE_URL)
        except Exception as exc:  # noqa: BLE001
            print("[提示] 自动打开失败（%s），改用本地文件。" % exc)
            use_local = True

    html_path = Path(__file__).resolve().parent / WEB_PAGE
    if not html_path.exists():
        print("[提示] 未找到本地网页文件：%s" % html_path)
        return False

    print("[提示] 正在打开本地网页（仅本机可见）：%s" % html_path.name)
    try:
        return webbrowser.open(html_path.as_uri())
    except Exception as exc:  # noqa: BLE001
        print("[提示] 自动打开浏览器失败（%s）。" % exc)
        print("       请手动双击「%s」查看。" % WEB_PAGE)
        return False


def main() -> int:
    """运行引擎并打开网页。

    Returns:
        int: 引擎退出码，0 成功，1 失败。
    """
    engine_args, use_local = split_args(sys.argv[1:])
    code = run_engine(engine_args)
    if code != 0:
        print("[提示] 引擎运行失败，未打开网页。请检查上方错误提示。")
        return code

    print()
    print("=" * 60)
    print("分析已完成，接下来打开交互式演示网页...")
    print("=" * 60)
    open_web_page(use_local)
    return 0


if __name__ == "__main__":
    sys.exit(main())

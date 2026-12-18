#!/usr/bin/env python3
"""零依赖入口：仅使用 Python 标准库。"""

from __future__ import annotations

import sys

from src.pipeline import main

if __name__ == "__main__":
    sys.exit(main())

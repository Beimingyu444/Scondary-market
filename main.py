#!/usr/bin/env python3
"""pandas 增强入口：CSV 读取改用 pandas，核心估价/模拟仍走 src。"""

from __future__ import annotations

import sys
from typing import Any, Dict, List, Mapping

from src.cleaner import clean_records, validate_schema
from src.errors import DataCleanError
from src.pipeline import main as stdlib_main


def load_csv_with_pandas(path: str, required: List[str]) -> List[Dict[str, str]]:
    """使用 pandas 读 CSV，再转回字符串行供统一清洗。

    Args:
        path: CSV 路径。
        required: 必需列。

    Returns:
        字符串字典列表。

    Raises:
        DataCleanError: pandas 不可用、文件不存在或格式损坏。
    """
    try:
        import pandas as pd
    except ImportError:
        raise DataCleanError(
            "未安装 pandas，请改用 python main_stdlib.py，或先安装 requirements.txt。"
        ) from None
    try:
        frame = pd.read_csv(path, dtype=str, keep_default_na=False)
    except FileNotFoundError:
        raise DataCleanError("数据文件不存在：%s。" % path) from None
    except Exception:
        raise DataCleanError("CSV 格式损坏，pandas 无法解析：%s。" % path) from None
    validate_schema(list(frame.columns), required)
    rows: List[Dict[str, str]] = []
    for record in frame.to_dict(orient="records"):
        rows.append(
            {str(key): "" if value is None else str(value) for key, value in record.items()}
        )
    return rows


def pandas_clean(path: str, config: Mapping[str, Any]) -> Dict[str, Any]:
    """pandas 读取 + 标准清洗。

    Args:
        path: CSV 路径。
        config: 完整配置。

    Returns:
        与 stdlib cleaner 相同结构。

    Raises:
        DataCleanError: 读取或清洗失败。
    """
    rows = load_csv_with_pandas(path, list(config["data"]["required_columns"]))
    return clean_records(rows, config)


if __name__ == "__main__":
    import src.pipeline as pipeline_mod

    def load_and_clean_pandas(path: str, config: Mapping[str, Any]) -> Dict[str, Any]:
        return pandas_clean(path, config)

    pipeline_mod.load_and_clean = load_and_clean_pandas  # type: ignore[assignment]
    sys.exit(stdlib_main())

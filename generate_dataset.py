"""用固定种子生成 240 条正常成交 + 7 条可控脏数据。"""

from __future__ import annotations

import csv
import math
import os
import random
from typing import Any, Dict, List

from src.config import load_config

OUTPUT = os.path.join("data", "sample_transactions.csv")
FIELDNAMES = [
    "transaction_id",
    "category",
    "original_price",
    "sold_price",
    "condition",
    "accessories",
    "days_used",
]
PRICE_RANGES = {
    "手机": (1999.0, 9999.0),
    "笔记本": (3999.0, 18999.0),
    "耳机": (199.0, 2999.0),
    "相机": (2499.0, 24999.0),
}


def _pick(rng: random.Random, items: List[str], weights: List[float]) -> str:
    """按权重抽样。

    Args:
        rng: 随机源。
        items: 候选项。
        weights: 权重。

    Returns:
        选中项。
    """
    return rng.choices(items, weights=weights, k=1)[0]


def generate_rows(config: Dict[str, Any]) -> List[Dict[str, Any]]:
    """生成全部样本行。

    Args:
        config: 已加载配置。

    Returns:
        247 行字典。
    """
    seed = int(config["simulation"]["random_seed"])
    rng = random.Random(seed)
    val = config["valuation"]
    conditions = list(config["data"]["condition_whitelist"])
    accessories = list(config["data"]["accessories_whitelist"])
    categories = list(val["category_coefficients"].keys())
    decay = float(val["daily_decay_rate"])

    rows: List[Dict[str, Any]] = []
    for index in range(1, 241):
        category = _pick(rng, categories, [0.40, 0.25, 0.20, 0.15])
        condition = _pick(rng, conditions, [0.08, 0.22, 0.38, 0.24, 0.08])
        accessory = _pick(rng, accessories, [0.35, 0.45, 0.20])
        low, high = PRICE_RANGES[category]
        original = round(rng.uniform(low, high), 2)
        days = int(rng.randint(7, 900))
        product = (
            float(val["condition_coefficients"][condition])
            * float(val["accessory_coefficients"][accessory])
            * float(val["category_coefficients"][category])
            * math.exp(-decay * days)
        )
        noise = rng.uniform(0.88, 1.08)
        sold = round(original * product * noise, 2)
        rows.append(
            {
                "transaction_id": "T%04d" % index,
                "category": category,
                "original_price": "%.2f" % original,
                "sold_price": "%.2f" % sold,
                "condition": condition,
                "accessories": accessory,
                "days_used": str(days),
            }
        )

    dirty = [
        {
            "transaction_id": "T0241",
            "category": "手机",
            "original_price": "5999.00",
            "sold_price": "-120.00",
            "condition": "轻微使用",
            "accessories": "部分配件",
            "days_used": "120",
        },
        {
            "transaction_id": "T0242",
            "category": "笔记本",
            "original_price": "-3999.00",
            "sold_price": "2800.00",
            "condition": "几乎全新",
            "accessories": "原装全套",
            "days_used": "60",
        },
        {
            "transaction_id": "T0243",
            "category": "耳机",
            "original_price": "899.00",
            "sold_price": "500.00",
            "condition": "未知成色",
            "accessories": "单机",
            "days_used": "90",
        },
        {
            "transaction_id": "T0244",
            "category": "相机",
            "original_price": "7999.00",
            "sold_price": "5200.00",
            "condition": "brand-new",
            "accessories": "部分配件",
            "days_used": "200",
        },
        {
            "transaction_id": "T0245",
            "category": "手机",
            "original_price": "4999.00",
            "sold_price": "39992.00",
            "condition": "全新",
            "accessories": "原装全套",
            "days_used": "30",
        },
        {
            "transaction_id": "T0246",
            "category": "笔记本",
            "original_price": "",
            "sold_price": "6500.00",
            "condition": "轻微使用",
            "accessories": "部分配件",
            "days_used": "180",
        },
        {
            "transaction_id": "T0247",
            "category": "耳机",
            "original_price": "1299.00",
            "sold_price": "700.00",
            "condition": "",
            "accessories": "单机",
            "days_used": "40",
        },
    ]
    rows.extend(dirty)
    return rows


def write_csv(rows: List[Dict[str, Any]], path: str = OUTPUT) -> str:
    """写入 CSV。

    Args:
        rows: 数据行。
        path: 输出路径。

    Returns:
        实际路径。
    """
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)
    return path


def main() -> None:
    """生成并落盘数据集。"""
    config = load_config("config.json")
    rows = generate_rows(config)
    path = write_csv(rows)
    print("已写入 %s 行到 %s（含 7 条脏数据）。" % (len(rows), path))


if __name__ == "__main__":
    main()

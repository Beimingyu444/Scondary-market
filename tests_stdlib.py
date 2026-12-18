#!/usr/bin/env python3
"""零依赖单元测试：覆盖清洗 / 估价 / 模拟 / 持久化异常分支。"""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from typing import Any, Dict, List

from src.cleaner import clean_records, load_and_clean, parse_csv_rows
from src.config import apply_env_overrides, load_config
from src.errors import DataCleanError, SimulationError, StorageError, ValuationError
from src.simulation import simulate_gbm
from src.stats import median, quantile
from src.storage import load_history, load_result, save_run
from src.valuation import evaluate_listing, factor_product


def _base_config() -> Dict[str, Any]:
    """构造可在临时目录运行的最小配置。

    Returns:
        配置字典。
    """
    return {
        "data": {
            "sample_csv": "data/sample_transactions.csv",
            "required_columns": [
                "transaction_id",
                "category",
                "original_price",
                "sold_price",
                "condition",
                "accessories",
                "days_used",
            ],
            "condition_whitelist": ["全新", "几乎全新", "轻微使用", "明显使用", "严重磨损"],
            "accessories_whitelist": ["原装全套", "部分配件", "单机"],
            "min_valid_samples": 3,
            "outlier_iqr_multiplier": 3.0,
            "dirty_ratio_threshold": 0.5,
            "price_min": 1.0,
            "price_max": 200000.0,
            "days_used_max": 3650,
        },
        "valuation": {
            "condition_coefficients": {
                "全新": 1.0,
                "几乎全新": 0.9,
                "轻微使用": 0.78,
                "明显使用": 0.62,
                "严重磨损": 0.45,
            },
            "accessory_coefficients": {"原装全套": 1.05, "部分配件": 1.0, "单机": 0.93},
            "category_coefficients": {"手机": 1.0, "笔记本": 0.95, "耳机": 0.88, "相机": 0.92},
            "daily_decay_rate": 0.0006,
            "premium_tiers": [
                {"name": "抄底好价", "max_premium": -0.12, "advice": "低"},
                {"name": "合理偏低", "max_premium": -0.03, "advice": "偏低"},
                {"name": "价格合理", "max_premium": 0.08, "advice": "合理"},
                {"name": "偏高慎入", "max_premium": 999.0, "advice": "高"},
            ],
        },
        "simulation": {
            "random_seed": 20261208,
            "n_simulations": 80,
            "forecast_days": 10,
            "volatility": 0.012,
            "max_volatility": 0.2,
            "min_n_simulations": 10,
            "max_n_simulations": 20000,
            "max_forecast_days": 365,
            "confidence_threshold": 0.9,
            "buy_zone_quantile": [0.05, 0.25],
            "path_keep": 5,
        },
        "storage": {"result_dir": "output/results", "history_filename": "history.json", "indent": 2},
        "visualization": {
            "output_dir": "output/charts",
            "dpi": 72,
            "figsize": [10, 6],
            "font_family": "sans-serif",
        },
        "logging": {"level": "INFO", "log_file": "logs/app.log", "max_bytes": 1024, "backup_count": 1},
    }


def _row(
    tid: str,
    original: str = "5000",
    sold: str = "3500",
    condition: str = "轻微使用",
    accessories: str = "部分配件",
    days: str = "100",
    category: str = "手机",
) -> Dict[str, str]:
    """构造一行 CSV 字典。"""
    return {
        "transaction_id": tid,
        "category": category,
        "original_price": original,
        "sold_price": sold,
        "condition": condition,
        "accessories": accessories,
        "days_used": days,
    }


def _valid_batch(n: int = 12) -> List[Dict[str, str]]:
    """构造一批合法行。"""
    return [_row("N%03d" % i, sold=str(3000 + i * 10)) for i in range(n)]


class CleanerTests(unittest.TestCase):
    """数据清洗功能点。"""

    def test_file_not_found(self) -> None:
        with self.assertRaises(DataCleanError) as ctx:
            parse_csv_rows("definitely_missing_file.csv")
        self.assertIn("不存在", ctx.exception.message)

    def test_broken_csv(self) -> None:
        cfg = _base_config()
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "bad.csv")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write('transaction_id,category\n"unclosed')
            with self.assertRaises(DataCleanError) as ctx:
                load_and_clean(path, cfg)
            self.assertTrue("损坏" in ctx.exception.message or "关键字段" in ctx.exception.message)

    def test_missing_schema_column(self) -> None:
        cfg = _base_config()
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "miss.csv")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("transaction_id,category\nT1,手机\n")
            with self.assertRaises(DataCleanError) as ctx:
                load_and_clean(path, cfg)
            self.assertIn("缺少关键字段", ctx.exception.message)

    def test_negative_price_and_illegal_labels(self) -> None:
        cfg = _base_config()
        rows = _valid_batch(8) + [
            _row("B1", sold="-3"),
            _row("B2", condition="火星成色"),
            _row("B3", accessories="没有这个"),
            _row("B4", days="99999"),
            _row("B5", original=""),
        ]
        result = clean_records(rows, cfg)
        reasons = result["stats"]["reasons"]
        self.assertGreater(reasons["价格为负或低于下限"], 0)
        self.assertGreater(reasons["成色标签非法"], 0)
        self.assertGreater(reasons["配件标签非法"], 0)
        self.assertGreater(reasons["使用天数越界"], 0)
        self.assertGreater(reasons["关键字段缺失"], 0)

    def test_iqr_outlier(self) -> None:
        cfg = _base_config()
        rows = _valid_batch(20)
        rows.append(_row("OUT", original="5000", sold="80000"))
        result = clean_records(rows, cfg)
        self.assertGreaterEqual(result["stats"]["reasons"]["IQR 离群脏数据"], 1)

    def test_dirty_ratio_threshold(self) -> None:
        cfg = _base_config()
        cfg["data"]["dirty_ratio_threshold"] = 0.05
        rows = _valid_batch(10) + [_row("X%d" % i, sold="-1") for i in range(8)]
        with self.assertRaises(DataCleanError) as ctx:
            clean_records(rows, cfg)
        self.assertIn("脏数据比例", ctx.exception.message)

    def test_insufficient_valid_samples(self) -> None:
        cfg = _base_config()
        cfg["data"]["min_valid_samples"] = 50
        with self.assertRaises(DataCleanError) as ctx:
            clean_records(_valid_batch(5), cfg)
        self.assertIn("有效样本", ctx.exception.message)


class ValuationTests(unittest.TestCase):
    """多因子估价功能点。"""

    def test_happy_path_scale(self) -> None:
        cfg = _base_config()
        cleaned = clean_records(_valid_batch(12), cfg)
        target = {
            "category": "手机",
            "original_price": 5000.0,
            "listed_price": 3200.0,
            "condition": "轻微使用",
            "accessories": "部分配件",
            "days_used": 100,
        }
        result = evaluate_listing(cleaned["rows"], target, cfg)
        self.assertGreater(result["reference_price"], 100)
        self.assertLess(result["reference_price"], 5000)
        self.assertIn(result["value_tier"], {"抄底好价", "合理偏低", "价格合理", "偏高慎入"})

    def test_illegal_condition(self) -> None:
        cfg = _base_config()
        with self.assertRaises(ValuationError):
            factor_product("不是成色", "部分配件", "手机", 10, cfg["valuation"])

    def test_negative_listed_price(self) -> None:
        cfg = _base_config()
        cleaned = clean_records(_valid_batch(12), cfg)
        target = {
            "category": "手机",
            "original_price": 5000.0,
            "listed_price": -1.0,
            "condition": "轻微使用",
            "accessories": "部分配件",
            "days_used": 100,
        }
        with self.assertRaises(ValuationError) as ctx:
            evaluate_listing(cleaned["rows"], target, cfg)
        self.assertIn("负", ctx.exception.message)

    def test_sample_too_small(self) -> None:
        cfg = _base_config()
        cfg["data"]["min_valid_samples"] = 100
        target = {
            "category": "手机",
            "original_price": 5000.0,
            "listed_price": 3000.0,
            "condition": "轻微使用",
            "accessories": "部分配件",
            "days_used": 10,
        }
        with self.assertRaises(ValuationError) as ctx:
            evaluate_listing([], target, cfg)
        self.assertIn("样本不足", ctx.exception.message)


class SimulationTests(unittest.TestCase):
    """蒙特卡洛功能点。"""

    def test_reproducible(self) -> None:
        cfg = _base_config()["simulation"]
        first = simulate_gbm(4000.0, 0.0006, cfg)
        second = simulate_gbm(4000.0, 0.0006, cfg)
        self.assertEqual(first["terminal_mean"], second["terminal_mean"])
        self.assertEqual(first["drop_probability"], second["drop_probability"])
        self.assertEqual(first["quantiles"], second["quantiles"])

    def test_n_sim_out_of_range(self) -> None:
        cfg = _base_config()["simulation"]
        cfg["n_simulations"] = 1
        with self.assertRaises(SimulationError) as ctx:
            simulate_gbm(4000.0, 0.0006, cfg)
        self.assertIn("模拟次数", ctx.exception.message)

    def test_forecast_days_out_of_range(self) -> None:
        cfg = _base_config()["simulation"]
        cfg["forecast_days"] = 0
        with self.assertRaises(SimulationError) as ctx:
            simulate_gbm(4000.0, 0.0006, cfg)
        self.assertIn("预测天数", ctx.exception.message)

    def test_volatility_out_of_range(self) -> None:
        cfg = _base_config()["simulation"]
        cfg["volatility"] = 9.9
        with self.assertRaises(SimulationError) as ctx:
            simulate_gbm(4000.0, 0.0006, cfg)
        self.assertIn("波动率", ctx.exception.message)

    def test_non_finite_s0(self) -> None:
        cfg = _base_config()["simulation"]
        with self.assertRaises(SimulationError) as ctx:
            simulate_gbm(float("nan"), 0.0006, cfg)
        self.assertIn("有限", ctx.exception.message)


class StorageTests(unittest.TestCase):
    """持久化与历史重建。"""

    def test_save_and_load_and_rebuild(self) -> None:
        cfg = _base_config()
        with tempfile.TemporaryDirectory() as tmp:
            cfg["storage"]["result_dir"] = tmp
            payload = {
                "created_at": "20261208_000000",
                "valuation": {"reference_price": 1234.5},
                "simulation": {"drop_probability": 0.8},
                "clean_stats": {"raw_count": 1, "valid_count": 1, "removed_count": 0},
            }
            path = save_run(payload, cfg, "20261208_000000")
            loaded = load_result(cfg, os.path.basename(path))
            self.assertEqual(loaded["valuation"]["reference_price"], 1234.5)
            hist_file = os.path.join(tmp, "history.json")
            with open(hist_file, "w", encoding="utf-8") as handle:
                handle.write("{not-json")
            rebuilt = load_history(cfg)
            self.assertGreaterEqual(len(rebuilt), 1)

    def test_load_missing_result(self) -> None:
        cfg = _base_config()
        with tempfile.TemporaryDirectory() as tmp:
            cfg["storage"]["result_dir"] = tmp
            with self.assertRaises(StorageError) as ctx:
                load_result(cfg, "no_such.json")
            self.assertIn("找不到", ctx.exception.message)


class StatsAndConfigTests(unittest.TestCase):
    """统计与配置辅助。"""

    def test_quantile_and_median(self) -> None:
        self.assertEqual(median([1, 2, 3]), 2)
        self.assertAlmostEqual(quantile([0, 10], 0.5), 5)

    def test_env_override_seed(self) -> None:
        cfg = _base_config()
        os.environ["USED_GOODS_RANDOM_SEED"] = "42"
        try:
            apply_env_overrides(cfg)
            self.assertEqual(cfg["simulation"]["random_seed"], 42)
        finally:
            del os.environ["USED_GOODS_RANDOM_SEED"]

    def test_load_real_config(self) -> None:
        cfg = load_config("config.json")
        self.assertIn("data", cfg)
        self.assertEqual(cfg["simulation"]["random_seed"], 20261208)


if __name__ == "__main__":
    unittest.main()

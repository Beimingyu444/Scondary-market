#!/usr/bin/env sh
set -e
cd "$(dirname "$0")"
echo "[1/4] 生成固定种子数据集"
python3 generate_dataset.py
echo "[2/4] 运行零依赖评估流水线"
python3 main_stdlib.py
echo "[3/4] 运行参数对比实验"
python3 main_stdlib.py --experiment
echo "[4/4] 运行零依赖单元测试"
python3 -m unittest tests_stdlib -v
echo "全部步骤成功。"

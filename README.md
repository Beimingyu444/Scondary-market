# 二手商品折价评估与蒙特卡洛价格模拟工具

## 立项说明（赛道一 · 创意赛道 · 数据可视化实验）

- **目标用户**：二手数码买家（手机 / 笔记本 / 耳机 / 相机）。
- **痛点**：成色、配件、使用天数口径不统一，缺少客观估价标准，难以判断该不该入手、什么时候入手。
- **价值**：用随仓库提交的固定历史成交数据做量化估价，再用几何布朗运动做降价蒙特卡洛模拟，减少「凭感觉砍价 / 追高」的踩坑。
- **包装方向**：不爬虫、不接在线行情。用固定数据集把「成色 / 配件 / 时间如何决定二手价格、何时入手更划算」讲清楚。评审看点是有趣、有用、真正做完、讲清设计取舍。

## 项目简介

零依赖 Python 标准库即可完整跑通：CSV 清洗 → 多因子折价估价 → 蒙特卡洛路径 → SVG 三图 → JSON 历史回看。`main.py` 为 pandas 增强读取入口，核心公式仍在 `src/` 的 Python 实现中。

## 功能清单

1. **数据清洗归一**：CSV 导入、字段与类型校验、IQR 离群剔除，输出清洗统计。
2. **多因子折价估价**：成色 × 配件 × 品类 × 时间衰减，中位数市场折扣基准，给出参考价 / 溢价率 / 性价比等级。
3. **蒙特卡洛价格模拟**：GBM 固定种子，输出降价概率、建议入手区间、置信区间与分位数。
4. **可视化**：成交价分布、天数-价格散点、模拟路径（纯 SVG，浏览器可打开）。
5. **持久化与历史**：`result_YYYYMMDD_HHMMSS.json` + `history.json`，支持回看；索引损坏自动重建。

## 快速启动（不超过五行）

```text
python generate_dataset.py
python main_stdlib.py
python main_stdlib.py --history
python -m unittest tests_stdlib -v
```

Windows 也可直接双击或运行 `run_all.bat`；Linux / macOS 使用 `sh run_all.sh`。

## 演进路线

- **v0.1 MVP**：标准库读取 CSV、剔除非法行、按公式给出一个参考价并打印到终端。
- **v0.2**：补齐全部清洗异常分支、中位数市场基准、GBM 模拟与 JSON 落盘。
- **v0.3**：SVG 三图、历史回看、参数对比实验、全局异常与分级日志、单元测试覆盖。

## 使用步骤

1. 安装 Python 3.9+（零依赖版不需要 pip 包）。可选：`pip install -r requirements.txt` 以便运行 pandas 入口与 coverage。
2. 确认 `config.json` 与 `.env.example`。需要覆盖种子或模拟次数时，复制 `.env.example` 为环境变量（不要填写任何密钥）。
3. `python generate_dataset.py` 用种子 `20261208` 生成 240 条正常数据 + 7 条可控脏数据。
4. `python main_stdlib.py` 评估默认目标（`config.json` 的 `target` 段，可被 CLI 覆盖）。
5. 用 `--history` / `--load <文件名>` 回看；用 `--experiment` 重算 `docs/参数对比实验.md`。
6. 浏览器打开 `output/charts/` 下的 SVG。

### 常用命令示例

```text
python main_stdlib.py --listed-price 3999 --condition 明显使用 --days-used 400
python main_stdlib.py --csv 不存在.csv
python main_stdlib.py --load result_20261208_000000.json
python main.py
```

失败案例会打印中文 `[错误] ...`，不向终端输出原始栈。

## 目录结构

```text
config.json                 全部业务系数与阈值（禁止硬编码）
.env.example                环境变量名与用途（无密钥）
requirements.txt            锁定可选依赖版本
main_stdlib.py              零依赖入口（首选）
main.py                     pandas 增强入口
generate_dataset.py         固定种子生成样本
tests_stdlib.py             零依赖 unittest
run_all.bat / run_all.sh    一键运行
data/sample_transactions.csv
src/                        核心模块
tests/                      pytest 用例
docs/                       设计文档、实验、AI 说明、视频脚本
output/results/             运行结果与 history.json
output/charts/              SVG 图
logs/                       滚动日志
```

## 运行环境与复现

- 语言：Python 3.9+，源码均为 Python，核心逻辑不依赖其它语言。
- 随机种子：`simulation.random_seed`（默认 20261208），同参数两次运行数值完全一致。
- 数据：禁止爬虫；样本由 `generate_dataset.py` 按种子生成并随仓库提交。
- 不使用任何需要密钥的在线服务。

## 关键公式

`sold_price = original_price × 成色系数 × 配件系数 × 品类系数 × exp(-日衰减率 × 使用天数) × noise`

参考价 = 原价基准 × 市场折扣基准（历史 noise 的中位数）× 目标因子乘积。
市场折扣是约 0.8～1.1 的比例，必须再乘原价才得到人民币参考价。

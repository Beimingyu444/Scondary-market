@echo off
setlocal
cd /d "%~dp0"
echo [1/4] 生成固定种子数据集
python generate_dataset.py
if errorlevel 1 goto :fail
echo [2/4] 运行零依赖评估流水线
python main_stdlib.py
if errorlevel 1 goto :fail
echo [3/4] 运行参数对比实验
python main_stdlib.py --experiment
if errorlevel 1 goto :fail
echo [4/4] 运行零依赖单元测试
python -m unittest tests_stdlib -v
if errorlevel 1 goto :fail
echo 全部步骤成功。
exit /b 0
:fail
echo 运行失败，请查看上方中文错误或 logs\app.log
exit /b 1

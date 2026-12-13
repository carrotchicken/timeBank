@echo off
chcp 65001 >nul
cd /d %~dp0
echo ========================================
echo 资源归还 / 年报 / 亲情月供端到端测试
echo 请先确认后端已启动（http://127.0.0.1:8000）
echo ========================================
.venv\Scripts\python.exe e2e_resource_return.py
.venv\Scripts\python.exe e2e_new_features.py
pause

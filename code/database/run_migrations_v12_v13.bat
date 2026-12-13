@echo off
chcp 65001 >nul
cd /d %~dp0
echo ========================================
echo 正在执行资源归还 / 候补 / 收藏数据库迁移
echo ========================================
..\backend\.venv\Scripts\python.exe migrate_v12.py
if errorlevel 1 goto error
..\backend\.venv\Scripts\python.exe migrate_v13.py
if errorlevel 1 goto error
..\backend\.venv\Scripts\python.exe migrate_v14.py
if errorlevel 1 goto error
echo.
echo 迁移完成，可以启动后端进行测试。
pause
exit /b 0

:error
echo.
echo 迁移失败，请检查 MySQL 是否启动、root 密码是否为 1234。
pause
exit /b 1

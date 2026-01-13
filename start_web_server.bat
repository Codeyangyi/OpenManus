@echo off
REM OpenManus Web Server启动脚本
echo 正在启动OpenManus Web服务器...
echo.

REM 激活虚拟环境并运行服务器
call venv\Scripts\activate.bat
python web_server.py


@echo off
echo 设置代理环境变量并启动Gemini测试用例生成器
echo.

REM 设置代理环境变量（Clash默认端口）
set HTTP_PROXY=http://127.0.0.1:7890
set HTTPS_PROXY=http://127.0.0.1:7890

echo 已设置代理环境变量:
echo HTTP_PROXY=%HTTP_PROXY%
echo HTTPS_PROXY=%HTTPS_PROXY%
echo.

REM 检查Clash是否运行
echo 正在检查代理连接...
curl -s --connect-timeout 3 --proxy %HTTP_PROXY% http://httpbin.org/ip >nul 2>&1
if %errorlevel% equ 0 (
    echo 代理连接正常，启动程序...
    echo.
    python gui.py
) else (
    echo 警告: 无法连接到代理服务器 %HTTP_PROXY%
    echo 请确保Clash已启动并监听7890端口
    echo.
    echo 是否仍要启动程序？(Y/N)
    set /p choice=
    if /i "%choice%"=="Y" (
        python gui.py
    ) else (
        echo 程序已取消启动
    )
)

pause


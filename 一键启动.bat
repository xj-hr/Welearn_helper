@echo off
chcp 936 >nul
cd /d "%~dp0"
set "PY="
where py >nul 2>nul
if not errorlevel 1 (
    py -3 -c "import tls_client" >nul 2>nul
    if not errorlevel 1 set "PY=py -3"
)
if not defined PY (
    where python >nul 2>nul
    if not errorlevel 1 (
        python -c "import tls_client" >nul 2>nul
        if not errorlevel 1 set "PY=python"
    )
)
if defined PY (
    %PY% -u main.py
    goto end
)
echo 未找到已安装依赖的 Python（缺少 tls_client）。
echo 请先执行：python -m pip install -r requirement.txt
echo 然后重新双击本脚本，或使用已配置依赖的 Python 3 运行 main.py。
:end
pause

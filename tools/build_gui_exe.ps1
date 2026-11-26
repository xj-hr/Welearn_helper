# 用途：在 Windows 上构建 WelearnHelper-GUI.exe（PySide6 6.12.0 + PyInstaller）
# 依赖安装在系统临时目录的 venv 中，不修改系统 Python
param(
    [string]$Python = "",
    [string]$Mirror = "https://pypi.tuna.tsinghua.edu.cn/simple"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$build = Join-Path $env:TEMP "welearn-gui-build"
$venv = Join-Path $build "venv"
$venvPy = Join-Path $venv "Scripts\python.exe"

if (-not $Python) {
    foreach ($c in @("py -3.12", "py -3.11", "py -3.10", "py -3.13", "python")) {
        try {
            $parts = $c.Split(" ")
            if ($parts.Length -gt 1) {
                $p = & $parts[0] $parts[1] -c "import sys; print(sys.executable)" 2>$null
            } else {
                $p = & $parts[0] -c "import sys; print(sys.executable)" 2>$null
            }
            if ($LASTEXITCODE -eq 0 -and $p -and (Test-Path $p)) { $Python = $p; break }
        } catch { }
    }
}
if (-not $Python) { throw "未找到可用的 Windows Python 解释器，请用 -Python 指定（需支持 PySide6 6.12.0）" }
Write-Output "python: $Python"

if (-not (Test-Path $venvPy)) {
    & $Python -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw "创建 venv 失败" }
}
& $venvPy -m pip install --disable-pip-version-check -q -i $Mirror -r (Join-Path $root "requirements-ui.txt") pyinstaller
if ($LASTEXITCODE -ne 0) {
    Write-Output "镜像安装失败，改用默认 PyPI 重试"
    & $venvPy -m pip install --disable-pip-version-check -r (Join-Path $root "requirements-ui.txt") pyinstaller
    if ($LASTEXITCODE -ne 0) { throw "安装构建依赖失败" }
}

$depsDir = Join-Path $venv "Lib\site-packages\tls_client\dependencies"
$dll = Get-ChildItem $depsDir -Filter "tls-client-*64.dll" | Select-Object -First 1
if (-not $dll) { throw "未在 $depsDir 找到 tls_client 64 位 DLL" }

$dist = Join-Path $build "dist"
$work = Join-Path $build "build"
& $venvPy -m PyInstaller --noconfirm --onefile --windowed --name WelearnHelper-GUI `
    --distpath $dist --workpath $work --specpath $build --paths $root `
    --add-data "$($dll.FullName);tls_client\dependencies" (Join-Path $root "ui\main.py")
if ($LASTEXITCODE -ne 0) { throw "PyInstaller 构建失败" }

$exe = Join-Path $dist "WelearnHelper-GUI.exe"
$fakeAppData = Join-Path $build "smoke-appdata"
New-Item -ItemType Directory -Force -Path $fakeAppData | Out-Null
$oldAppData = $env:APPDATA
$oldQt = $env:QT_QPA_PLATFORM
$proc = $null
$env:APPDATA = $fakeAppData
$env:QT_QPA_PLATFORM = "offscreen"
try {
    $proc = Start-Process $exe -PassThru
    Start-Sleep -Seconds 10
    if ($proc.HasExited) { throw "GUI 自检失败：进程提前退出（code=$($proc.ExitCode)）" }
    if (-not (Test-Path (Join-Path $fakeAppData "WelearnHelper\logs"))) {
        throw "GUI 自检失败：未创建日志目录"
    }
} finally {
    if ($proc -and -not $proc.HasExited) { Stop-Process -Id $proc.Id -Force }
    # PyInstaller 单文件会派生子进程，按路径结束并等待句柄释放
    for ($i = 0; $i -lt 10; $i++) {
        $left = Get-Process -Name "WelearnHelper-GUI" -ErrorAction SilentlyContinue |
            Where-Object { $_.Path -eq $exe }
        if (-not $left) { break }
        $left | Stop-Process -Force -ErrorAction SilentlyContinue
        Start-Sleep -Seconds 1
    }
    $env:APPDATA = $oldAppData
    $env:QT_QPA_PLATFORM = $oldQt
}

$target = Join-Path $root "WelearnHelper-GUI.exe"
for ($i = 0; $i -lt 10; $i++) {
    try {
        Copy-Item $exe $target -Force
        break
    } catch {
        if ($i -eq 9) { throw }
        Start-Sleep -Seconds 1
    }
}
$item = Get-Item (Join-Path $root "WelearnHelper-GUI.exe")
$hash = (Get-FileHash $item.FullName -Algorithm SHA256).Hash
Write-Output ("WelearnHelper-GUI.exe {0} bytes {1} sha256={2}" -f $item.Length, $item.LastWriteTime.ToString("yyyy-MM-dd HH:mm:ss"), $hash)

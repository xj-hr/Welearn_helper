# 用途：在 Windows 上重建 main.exe 与 dist/main.exe（Python 3.9 + PyInstaller）
# 依赖安装在系统临时目录的 venv 中，不修改系统 Python
param(
    [string]$Python = "",
    [string]$Mirror = "https://pypi.tuna.tsinghua.edu.cn/simple"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$build = Join-Path $env:TEMP "welearn-build"
$venv = Join-Path $build "venv"
$venvPy = Join-Path $venv "Scripts\python.exe"

if (-not $Python) {
    $candidates = @("py -3.9", "py -3.12", "python")
    foreach ($c in $candidates) {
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
if (-not $Python) { throw "未找到可用的 Windows Python 解释器，请用 -Python 指定" }
Write-Output "python: $Python"

if (-not (Test-Path $venvPy)) {
    & $Python -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw "创建 venv 失败" }
}
& $venvPy -m pip install --disable-pip-version-check -q -i $Mirror -r (Join-Path $root "requirement.txt") pyinstaller
if ($LASTEXITCODE -ne 0) { throw "安装构建依赖失败" }

$deps = Join-Path $venv "Lib\site-packages\tls_client\dependencies\tls-client-64.dll"
if (-not (Test-Path $deps)) { throw "未找到 $deps" }

$dist = Join-Path $build "dist"
$work = Join-Path $build "build"
& $venvPy -m PyInstaller --noconfirm --onefile --name main `
    --distpath $dist --workpath $work --specpath $build `
    --add-data "$deps;tls_client\dependencies" (Join-Path $root "main.py")
if ($LASTEXITCODE -ne 0) { throw "PyInstaller 构建失败" }

$exe = Join-Path $dist "main.exe"
"0" | & $exe
if ($LASTEXITCODE -ne 0) { throw "构建产物启动自检失败" }

New-Item -ItemType Directory -Force -Path (Join-Path $root "dist") | Out-Null
Copy-Item $exe (Join-Path $root "main.exe") -Force
Copy-Item $exe (Join-Path $root "dist\main.exe") -Force

foreach ($target in @("main.exe", "dist\main.exe")) {
    $item = Get-Item (Join-Path $root $target)
    $hash = (Get-FileHash $item.FullName -Algorithm SHA256).Hash
    Write-Output ("{0} {1} bytes {2} sha256={3}" -f $target, $item.Length, $item.LastWriteTime.ToString("yyyy-MM-dd HH:mm:ss"), $hash)
}

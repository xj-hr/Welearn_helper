# 用途：在 Windows 上构建根目录 WelearnHelper-GUI.exe（PySide6 6.12.0 + PyInstaller）
# 依赖安装在系统临时目录的 venv 中，不修改系统 Python；产物校验图标、版本资源与运行时 DLL。
param(
    [string]$Python = "",
    [string]$Mirror = "https://pypi.tuna.tsinghua.edu.cn/simple",
    [string]$Version = ""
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
& $venvPy -c "import PySide6, PyInstaller, tls_client" 2>$null
if ($LASTEXITCODE -ne 0) {
    & $venvPy -m pip install --disable-pip-version-check -q -i $Mirror -r (Join-Path $root "requirements-ui.txt") "pyinstaller==6.22.3"
    if ($LASTEXITCODE -ne 0) {
        Write-Output "镜像安装失败，改用默认 PyPI 重试"
        & $venvPy -m pip install --disable-pip-version-check -r (Join-Path $root "requirements-ui.txt") "pyinstaller==6.22.3"
        if ($LASTEXITCODE -ne 0) { throw "安装构建依赖失败" }
    }
}

if (-not $Version) {
    $versionFile = Join-Path $root "core\version.py"
    $hit = $null
    if (Test-Path $versionFile) {
        $hit = Select-String -Path $versionFile -Pattern 'APP_VERSION\s*=\s*"([^"]+)"' | Select-Object -First 1
    }
    if (-not $hit) {
        $hit = Select-String -Path (Join-Path $root "ui\app\pages\settings_page.py") `
            -Pattern 'APP_VERSION\s*=\s*"([^"]+)"' | Select-Object -First 1
    }
    if (-not $hit) { throw "未能从 core/version.py 或 settings_page.py 解析 APP_VERSION" }
    $Version = $hit.Matches[0].Groups[1].Value
}
Write-Output "version: $Version"

$dll = Join-Path $venv "Lib\site-packages\tls_client\dependencies\tls-client-64.dll"
if (-not (Test-Path $dll)) {
    $depsDir = Join-Path $venv "Lib\site-packages\tls_client\dependencies"
    $found = Get-ChildItem $depsDir -Filter "tls-client-*64.dll" -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $found) { throw "未在 $depsDir 找到 tls_client 64 位 DLL" }
    $dll = $found.FullName
}

$v = $Version.Split(".")
while ($v.Length -lt 4) { $v += "0" }
$verInfo = Join-Path $build "version_info.txt"
$verContent = @"
VSVersionInfo(
  ffi=FixedFileInfo(filevers=($($v[0]), $($v[1]), $($v[2]), $($v[3])), prodvers=($($v[0]), $($v[1]), $($v[2]), $($v[3])), mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[StringFileInfo([StringTable('080404b0', [
      StringStruct('CompanyName', 'WelearnHelper'),
      StringStruct('FileDescription', 'Welearn Helper GUI'),
      StringStruct('FileVersion', '$Version'),
      StringStruct('InternalName', 'WelearnHelper-GUI'),
      StringStruct('OriginalFilename', 'WelearnHelper-GUI.exe'),
      StringStruct('ProductName', 'Welearn Helper'),
      StringStruct('ProductVersion', '$Version'),
      StringStruct('LegalCopyright', 'GPLv3; upstream Avenshy')])]),
    VarFileInfo([VarStruct('Translation', [2052, 1200])])]
)
"@
New-Item -ItemType Directory -Force -Path $build | Out-Null
[System.IO.File]::WriteAllText($verInfo, $verContent, (New-Object System.Text.ASCIIEncoding))

$dist = Join-Path $build "dist"
$work = Join-Path $build "build"
$icon = Join-Path $root "assets\app.ico"
if (-not (Test-Path $icon)) { throw "缺少应用图标：$icon" }

$pyiArgs = @(
    "--noconfirm", "--clean", "--onefile", "--windowed",
    "--name", "WelearnHelper-GUI",
    "--distpath", $dist, "--workpath", $work, "--specpath", $build,
    "--paths", $root,
    "--version-file", $verInfo,
    "--add-data", "$dll;tls_client\dependencies",
    "--icon", $icon,
    "--add-data", "$icon;assets",
    (Join-Path $root "ui\main.py")
)
& $venvPy -m PyInstaller @pyiArgs
if ($LASTEXITCODE -ne 0) { throw "PyInstaller 构建失败" }

$exe = Join-Path $dist "WelearnHelper-GUI.exe"
$toc = & (Join-Path $venv "Scripts\pyi-archive_viewer.exe") -l $exe
if (-not ($toc | Select-String "tls-client-64.dll")) { throw "产物缺少 tls_client DLL" }
if (-not ($toc | Select-String "qwindows.dll")) { throw "产物缺少 Qt 平台插件" }
if (-not ($toc | Select-String "app.ico")) { throw "产物缺少应用图标资源" }
if ((Get-Item $exe).Length -lt 40MB) { throw "产物体积异常，疑似漏打包" }

$vi = (Get-Item $exe).VersionInfo
if (-not $vi.FileVersion.StartsWith($Version)) {
    throw "产物版本资源异常：$($vi.FileVersion)"
}

$fakeAppData = Join-Path $build "smoke-appdata"
Remove-Item -Recurse -Force $fakeAppData -ErrorAction SilentlyContinue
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
$item = Get-Item $target
$hash = (Get-FileHash $item.FullName -Algorithm SHA256).Hash
Write-Output ("WelearnHelper-GUI.exe {0} bytes {1} sha256={2}" -f $item.Length, $item.LastWriteTime.ToString("yyyy-MM-dd HH:mm:ss"), $hash)

# 用途：构建带图标、版本信息与 SHA256 校验的 Windows x64 GUI 发布包
# 依赖安装在系统临时目录的 venv 中，不修改系统 Python
param(
    [string]$Python = "",
    [string]$Version = "",
    [string]$Mirror = "https://pypi.tuna.tsinghua.edu.cn/simple",
    [string]$PfxPath = "",
    [string]$PfxPasswordEnv = "WELEARN_PFX_PASSWORD",
    [string]$CertThumbprint = "",
    [switch]$MachineStore,
    [string]$TimestampUrl = "http://timestamp.digicert.com"
)

$ErrorActionPreference = "Stop"

function Find-SignTool {
    $cmd = Get-Command signtool.exe -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    foreach ($root in @("C:\Program Files (x86)\Windows Kits\10\bin", "C:\Program Files\Windows Kits\10\bin")) {
        if (-not (Test-Path $root)) { continue }
        $found = Get-ChildItem $root -Recurse -Filter signtool.exe -ErrorAction SilentlyContinue |
            Where-Object { $_.FullName -match '\\x64\\' } |
            Sort-Object FullName -Descending |
            Select-Object -First 1
        if ($found) { return $found.FullName }
    }
    return ""
}

function Invoke-CodeSign {
    param([string]$FilePath)

    $signTool = Find-SignTool
    if (-not $signTool) { throw "未找到 signtool.exe，请安装 Windows SDK" }
    Write-Output "signtool: $signTool"

    if ($PfxPath) {
        if (-not (Test-Path $PfxPath)) { throw "PFX 文件不存在：$PfxPath" }
        $password = [Environment]::GetEnvironmentVariable($PfxPasswordEnv)
        if (-not $password) { throw "未设置环境变量 $PfxPasswordEnv（PFX 密码）" }
        $secure = ConvertTo-SecureString $password -AsPlainText -Force
        $cert = Import-PfxCertificate -FilePath $PfxPath `
            -CertStoreLocation Cert:\CurrentUser\My -Password $secure
        $thumbprint = $cert.Thumbprint
        try {
            & $signTool sign /sha1 $thumbprint /fd SHA256 /tr $TimestampUrl /td SHA256 $FilePath
            if ($LASTEXITCODE -ne 0) { throw "signtool 签名失败（退出码 $LASTEXITCODE）" }
        } finally {
            Remove-Item "Cert:\CurrentUser\My\$thumbprint" -Force -ErrorAction SilentlyContinue
        }
    } elseif ($CertThumbprint) {
        $storeFlag = @()
        if ($MachineStore) { $storeFlag = @("/sm") }
        & $signTool sign @storeFlag /sha1 $CertThumbprint /fd SHA256 /tr $TimestampUrl /td SHA256 $FilePath
        if ($LASTEXITCODE -ne 0) { throw "signtool 签名失败（退出码 $LASTEXITCODE）" }
    } else {
        throw "未提供签名凭据"
    }

    $sig = Get-AuthenticodeSignature -FilePath $FilePath
    if ($sig.Status -ne "Valid") {
        throw "签名验证失败：$($sig.Status) - $($sig.StatusMessage)"
    }
    Write-Output "sign: $($sig.SignerCertificate.Subject)"
}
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

if (-not (Test-Path $venvPy)) {
    & $Python -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw "创建 venv 失败" }
}
& $venvPy -m pip install --disable-pip-version-check -q -i $Mirror `
    -r (Join-Path $root "requirements-ui.txt") "pyinstaller==6.22.3"
if ($LASTEXITCODE -ne 0) {
    Write-Output "镜像安装失败，改用默认 PyPI 重试"
    & $venvPy -m pip install --disable-pip-version-check `
        -r (Join-Path $root "requirements-ui.txt") "pyinstaller==6.22.3"
    if ($LASTEXITCODE -ne 0) { throw "安装构建依赖失败" }
}

$dll = Join-Path $venv "Lib\site-packages\tls_client\dependencies\tls-client-64.dll"
if (-not (Test-Path $dll)) { throw "缺少 tls_client 64 位 DLL: $dll" }

# 生成 Windows 文件版本资源（纯 ASCII，避免 BOM 影响解析）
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
[System.IO.File]::WriteAllText($verInfo, $verContent, (New-Object System.Text.ASCIIEncoding))

$dist = Join-Path $build "dist"
$work = Join-Path $build "work"
$icon = Join-Path $root "assets\app.ico"
$pyiArgs = @(
    "--noconfirm", "--clean", "--onefile", "--windowed",
    "--name", "WelearnHelper-GUI",
    "--distpath", $dist, "--workpath", $work, "--specpath", $build,
    "--paths", $root,
    "--version-file", $verInfo,
    "--add-data", "$dll;tls_client\dependencies",
    (Join-Path $root "ui\main.py")
)
if (Test-Path $icon) {
    $pyiArgs += @("--icon", $icon, "--add-data", "$icon;assets")
}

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

if ($PfxPath -or $CertThumbprint) {
    Invoke-CodeSign $exe
} else {
    Write-Output "sign: skipped（未提供 -PfxPath 或 -CertThumbprint）"
}

# 无头启动自检：独立 APPDATA，验证日志目录创建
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
    $logDir = Join-Path $fakeAppData "WelearnHelper\logs"
    if (-not (Test-Path $logDir)) {
        throw "GUI 自检失败：未创建日志目录"
    }
    $logFile = Get-ChildItem $logDir -Filter "*.log" -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if (-not $logFile) { throw "GUI 自检失败：未生成日志文件" }
    $logText = Get-Content $logFile.FullName -Raw -Encoding UTF8
    if ($logText -notmatch "启动 version=$([regex]::Escape($Version))") {
        throw "GUI 自检失败：启动日志缺少版本标记"
    }
    if ($logText -notmatch "frozen=True") {
        throw "GUI 自检失败：启动日志未标识打包运行"
    }
    if ($logText -notmatch "tls_client=(?!unknown)") {
        throw "GUI 自检失败：启动日志缺少 tls_client 版本"
    }
} finally {
    if ($proc -and -not $proc.HasExited) { Stop-Process -Id $proc.Id -Force }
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

$release = Join-Path $root "release\WelearnHelper-GUI-$Version-win64"
New-Item -ItemType Directory -Force -Path $release | Out-Null
$target = Join-Path $release "WelearnHelper-GUI.exe"
for ($i = 0; $i -lt 10; $i++) {
    try {
        Copy-Item $exe $target -Force
        break
    } catch {
        if ($i -eq 9) { throw }
        Start-Sleep -Seconds 1
    }
}
$hash = (Get-FileHash $target -Algorithm SHA256).Hash.ToLower()
"$hash  WelearnHelper-GUI.exe" |
    Set-Content -Path (Join-Path $release "SHA256SUMS.txt") -Encoding ASCII

$item = Get-Item $target
Write-Output ("release: {0}" -f $release)
Write-Output ("WelearnHelper-GUI.exe {0} bytes {1} sha256={2}" -f `
    $item.Length, $item.LastWriteTime.ToString("yyyy-MM-dd HH:mm:ss"), $hash)

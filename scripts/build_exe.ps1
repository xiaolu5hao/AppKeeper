# 将 AppKeeper 打包为不依赖 Python 的 Windows 单文件 GUI 程序。
# 用法（项目根目录 = 成品目录）：
#   .\.venv\Scripts\python.exe -m pip install pyinstaller
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\build_exe.ps1
# 输出：build\dist\AppKeeper.exe，并复制为成品根目录 AppKeeper.exe。
param(
    [switch]$SkipIcon
)
$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$Workspace = Split-Path -Parent $Root

$Python = $null
foreach ($candidate in @((Join-Path $Root '.venv\Scripts\python.exe'), (Join-Path $Workspace '.venv\Scripts\python.exe'))) {
    if (Test-Path -LiteralPath $candidate) { $Python = $candidate; break }
}
if (-not $Python) {
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if (-not $cmd) { throw '未找到 Python。请先创建 .venv 并安装 requirements.txt 与 pyinstaller。' }
    $Python = $cmd.Source
}

& $Python -c "import PyInstaller" 2>$null
if ($LASTEXITCODE -ne 0) {
    throw '当前 Python 环境缺少 PyInstaller。请先执行：.\.venv\Scripts\python.exe -m pip install pyinstaller'
}

$Icon = Join-Path $Root 'assets\AppKeeper.ico'
if (-not (Test-Path -LiteralPath $Icon)) {
    if ($SkipIcon) {
        $Icon = $null
    } else {
        Write-Host '未找到图标，尝试重新生成 assets\AppKeeper.ico ...'
        & $Python -X utf8 (Join-Path $PSScriptRoot 'make_icon.py')
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $Icon)) { throw '生成图标失败；可先安装 Pillow 或使用 -SkipIcon。' }
    }
}

$BuildDir = Join-Path $Root 'build'
$WorkDir = Join-Path $BuildDir 'pyinstaller'
$DistDir = Join-Path $BuildDir 'dist'
New-Item -ItemType Directory -Force -Path $WorkDir, $DistDir | Out-Null

$HelperSrc = Join-Path $Root 'android_helper\helper.dex'
$AdbSrc = Join-Path $Root 'tools\platform-tools'
if (-not (Test-Path -LiteralPath $HelperSrc)) { throw "缺少 $HelperSrc" }
if (-not (Test-Path -LiteralPath (Join-Path $AdbSrc 'adb.exe'))) { throw "缺少 $AdbSrc\adb.exe" }

$PyArgs = @(
    '-m', 'PyInstaller',
    '--noconfirm', '--clean',
    '--onefile', '--windowed',
    '--name', 'AppKeeper',
    '--distpath', $DistDir,
    '--workpath', $WorkDir,
    '--specpath', $BuildDir,
    '--add-data', "$HelperSrc;android_helper",
    '--add-data', "$AdbSrc;tools\platform-tools",
    '--collect-submodules', 'app',
    '--hidden-import', 'app.ui.styles',
    '--hidden-import', 'app.root_settings'
)
if ($Icon) { $PyArgs += @('--icon', $Icon) }
$PyArgs += (Join-Path $Root 'main.pyw')

Write-Host '开始打包 AppKeeper.exe（PyInstaller onefile / windowed）...'
Push-Location $Root
try {
    & $Python @PyArgs
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller 打包失败，退出码 $LASTEXITCODE" }
} finally {
    Pop-Location
}

$Exe = Join-Path $DistDir 'AppKeeper.exe'
if (-not (Test-Path -LiteralPath $Exe)) { throw "未找到打包输出：$Exe" }
$Target = Join-Path $Root 'AppKeeper.exe'
Copy-Item -LiteralPath $Exe -Destination $Target -Force
$sizeMb = [math]::Round((Get-Item -LiteralPath $Target).Length / 1MB, 1)
Write-Host "打包完成：$Target ($sizeMb MB)"
Write-Host "同一单文件副本：$Exe"

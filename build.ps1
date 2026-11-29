param([switch]$SkipTests, [string]$OutputDirectory = 'dist', [string]$PythonPath = '')
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$python = if ($PythonPath) { $PythonPath } else { Join-Path $PSScriptRoot '.venv\Scripts\python.exe' }
if (-not (Test-Path -LiteralPath $python)) { throw 'Create .venv and install .[dev] first. See README.md.' }
$versionInfo = Join-Path $PSScriptRoot 'packaging\windows-version-info.txt'
if (-not $SkipTests) {
    & $python -m pytest -q
    if ($LASTEXITCODE -ne 0) { throw 'Tests failed.' }
    & $python -m ruff check src tests scripts
    if ($LASTEXITCODE -ne 0) { throw 'Lint failed.' }
    & $python -m ruff format --check src tests scripts
    if ($LASTEXITCODE -ne 0) { throw 'Format check failed.' }
}
& $python -m PyInstaller --noconfirm --clean --windowed --name DiaHub-RGB-Alert `
    --distpath $OutputDirectory --version-file $versionInfo `
    --paths src --hidden-import hid --hidden-import keyring.backends.Windows `
    --workpath build\pyinstaller --specpath build `
    --exclude-module tkinter --exclude-module PySide6.QtWebEngineCore `
    src/diahub_rgb/__main__.py
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed.' }
$appDirectory = Join-Path $OutputDirectory 'DiaHub-RGB-Alert'
& $python scripts\prepare_bundle.py $appDirectory
if ($LASTEXITCODE -ne 0) { throw 'Bundle documentation failed.' }
Write-Output "Built $appDirectory\DiaHub-RGB-Alert.exe. Distribute the entire folder."

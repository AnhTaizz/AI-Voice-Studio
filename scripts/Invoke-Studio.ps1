[CmdletBinding(PositionalBinding = $false)]
param(
    [string]$AssetsDir,
    [Parameter(Position = 0, ValueFromRemainingArguments = $true)][string[]]$StudioArgs
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Resolve-StudioAssets.ps1')
$env:AVS_ASSETS_DIR = Resolve-StudioAssets -AssetsDir $AssetsDir -ProjectRoot (Split-Path $PSScriptRoot -Parent)
if (-not (Test-Path Env:AVS_ENGINE_PYTHON)) { $env:AVS_ENGINE_PYTHON = Join-Path $env:AVS_ASSETS_DIR 'envs\vieneu\Scripts\python.exe' }
if (-not (Test-Path Env:AVS_PIPER_PYTHON)) { $env:AVS_PIPER_PYTHON = Join-Path $env:AVS_ASSETS_DIR 'envs\piper\Scripts\python.exe' }
$env:PYTHONUTF8 = '1'
$env:PYTHONPATH = Join-Path (Split-Path $PSScriptRoot -Parent) 'src'
& (Join-Path $env:AVS_ASSETS_DIR 'envs\app\Scripts\python.exe') -m voice_studio.cli @StudioArgs
exit $LASTEXITCODE

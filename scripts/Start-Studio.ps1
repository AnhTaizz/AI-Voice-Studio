param(
    [string]$AssetsDir,
    [int]$Port = 7860,
    [switch]$Legacy
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Resolve-StudioAssets.ps1')
$env:AVS_ASSETS_DIR = Resolve-StudioAssets -AssetsDir $AssetsDir -ProjectRoot (Split-Path $PSScriptRoot -Parent)
$env:AVS_ENGINE_PYTHON = Join-Path $env:AVS_ASSETS_DIR 'envs\vieneu\Scripts\python.exe'
$env:AVS_PIPER_PYTHON = Join-Path $env:AVS_ASSETS_DIR 'envs\piper\Scripts\python.exe'
$env:AVS_PORT = [string]$Port
$env:PYTHONUTF8 = '1'
$env:PYTHONPATH = Join-Path (Split-Path $PSScriptRoot -Parent) 'src'
$env:GRADIO_ANALYTICS_ENABLED = 'False'
$python = Join-Path $env:AVS_ASSETS_DIR 'envs\app\Scripts\python.exe'
$studioArguments=@('ui')
if ($Legacy) { $studioArguments+='--legacy' }
& $python -m voice_studio.cli @studioArguments
exit $LASTEXITCODE

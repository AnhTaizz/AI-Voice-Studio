param(
    [string]$AssetsDir,
    [int]$Port = 0,
    [switch]$Legacy
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Resolve-StudioAssets.ps1')
$env:AVS_ASSETS_DIR = Resolve-StudioAssets -AssetsDir $AssetsDir -ProjectRoot (Split-Path $PSScriptRoot -Parent)
if (-not (Test-Path Env:AVS_ENGINE_PYTHON)) { $env:AVS_ENGINE_PYTHON = Join-Path $env:AVS_ASSETS_DIR 'envs\vieneu\Scripts\python.exe' }
if (-not (Test-Path Env:AVS_PIPER_PYTHON)) { $env:AVS_PIPER_PYTHON = Join-Path $env:AVS_ASSETS_DIR 'envs\piper\Scripts\python.exe' }
if ($Port) { $env:AVS_PORT = [string]$Port }
elseif (-not (Test-Path Env:AVS_PORT)) { $env:AVS_PORT = '7860' }
$env:PYTHONUTF8 = '1'
$env:PYTHONPATH = Join-Path (Split-Path $PSScriptRoot -Parent) 'src'
$env:GRADIO_ANALYTICS_ENABLED = 'False'
$python = Join-Path $env:AVS_ASSETS_DIR 'envs\app\Scripts\python.exe'
$studioArguments=@('ui')
if ($Legacy) { $studioArguments+='--legacy' }
& $python -m voice_studio.cli @studioArguments
exit $LASTEXITCODE

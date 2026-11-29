param(
    [string]$AssetsDir,
    [string]$UvExecutable,
    [string]$PythonExecutable,
    [switch]$UsePip,
    [switch]$InstallModel,
    [switch]$InstallPiper,
    [string]$ModelId = 'vieneu-nano'
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Resolve-StudioAssets.ps1')
$repo = Split-Path $PSScriptRoot -Parent
$assets = Resolve-StudioAssets -AssetsDir $AssetsDir -ProjectRoot $repo
$resolvedRepo = [IO.Path]::GetFullPath($repo).TrimEnd('\')
if ($assets -eq $resolvedRepo -or $assets.StartsWith($resolvedRepo + '\', [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Assets must be outside the repository.'
}
New-Item -ItemType Directory -Path $assets -Force | Out-Null
function Test-InstallSpace {
    $used = (Get-ChildItem -LiteralPath $assets -File -Recurse -Force | Measure-Object Length -Sum).Sum
    $free = ([IO.DriveInfo]::new([IO.Path]::GetPathRoot($assets))).AvailableFreeSpace
    if (($used + 1536MB) -gt 25GB -or ($free - 1536MB) -lt 10GB) {
        throw 'Each environment install needs 1.5 GiB allowance within 25 GiB total and 10 GiB free reserve.'
    }
    $phaseBudget = Join-Path $assets 'state\phase2-budget.json'
    if (Test-Path -LiteralPath $phaseBudget) {
        $budget = Get-Content -LiteralPath $phaseBudget -Raw | ConvertFrom-Json
        if ($budget.additional_limit_bytes -le 0 -or $budget.additional_limit_bytes -gt 5GB -or
            ($used - $budget.baseline_assets_bytes + 1536MB) -gt $budget.additional_limit_bytes) {
            throw 'Phase 2 additional resource allowance (5 GiB) would be exceeded.'
        }
    }
}
if (-not $UvExecutable) {
    $bundledUv = Join-Path $assets 'tools\uv\bin\uv.exe'
    if (Test-Path -LiteralPath $bundledUv) { $UvExecutable = $bundledUv }
    else { $UvExecutable = (Get-Command uv -ErrorAction Stop).Source }
}
if (-not $PythonExecutable) {
    $PythonExecutable = (& py -3.11 -c 'import sys; print(sys.executable)').Trim()
    if ($LASTEXITCODE -ne 0) { throw 'Supply a Python 3.11 executable using -PythonExecutable.' }
}
$env:UV_CACHE_DIR = Join-Path $assets 'cache\uv'
$env:PIP_CACHE_DIR = Join-Path $assets 'cache\pip'
$env:TEMP = Join-Path $assets 'cache\tmp'
$env:TMP = $env:TEMP
$env:PYTHONUTF8 = '1'
New-Item -ItemType Directory -Path $env:TEMP -Force | Out-Null
$environmentSpecs = @(@('app', 'app.lock.txt'), @('vieneu', 'engine.lock.txt'))
if ($InstallPiper -or (Test-Path -LiteralPath (Join-Path $assets 'envs\piper\Scripts\python.exe'))) {
    $environmentSpecs += ,@('piper', 'piper.lock.txt')
}
foreach ($spec in $environmentSpecs) {
    $venv = Join-Path $assets ('envs\' + $spec[0])
    $venvPython = Join-Path $venv 'Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $venvPython)) {
        Test-InstallSpace
        & $UvExecutable venv --python $PythonExecutable $venv
        if ($LASTEXITCODE -ne 0) { throw 'uv venv failed.' }
    }
    $requirements = Join-Path $repo ('config\' + $spec[1])
    $inspection = & $PythonExecutable (Join-Path $repo 'src\voice_studio\environment.py') --python $venvPython --lock $requirements
    $inspectExit = $LASTEXITCODE
    if ($inspectExit -eq 0) {
        Write-Output ($spec[0] + ': READY; exact locked versions already installed; skipping installer.')
        continue
    }
    if ($inspectExit -ne 2) { throw ('Environment inspection failed: ' + $inspection) }
    Test-InstallSpace
    if ($UsePip) {
        & python -m pip --python $venvPython install --require-hashes --index-url https://pypi.org/simple --only-binary=:all: -r $requirements
    }
    else {
        & $UvExecutable pip sync --require-hashes --python $venvPython --index-url https://pypi.org/simple --only-binary=:all: $requirements
    }
    if ($LASTEXITCODE -ne 0) { throw 'Dependency install failed; for the observed uv DNS issue rerun with -UsePip.' }
}
$env:AVS_ASSETS_DIR = $assets
$env:AVS_ENGINE_PYTHON = Join-Path $assets 'envs\vieneu\Scripts\python.exe'
$env:AVS_PIPER_PYTHON = Join-Path $assets 'envs\piper\Scripts\python.exe'
$env:PYTHONPATH = Join-Path $repo 'src'
$appPython = Join-Path $assets 'envs\app\Scripts\python.exe'
& $appPython -m voice_studio.cli init
if ($LASTEXITCODE -ne 0) { throw 'Registry initialization failed.' }
if ($InstallModel) {
    & $appPython -m voice_studio.cli install-model --model $ModelId
    if ($LASTEXITCODE -ne 0) { throw 'Model installation failed.' }
}

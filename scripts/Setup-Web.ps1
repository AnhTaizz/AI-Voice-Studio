param([string]$AssetsDir)
$ErrorActionPreference='Stop'
$repo=Split-Path $PSScriptRoot -Parent
. (Join-Path $PSScriptRoot 'Resolve-StudioAssets.ps1')
$env:AVS_ASSETS_DIR=Resolve-StudioAssets -AssetsDir $AssetsDir -ProjectRoot $repo
$env:PYTHONPATH=Join-Path $repo 'src'
$env:PYTHONUTF8='1'
$frontend=Join-Path $repo 'frontend'
$dependencyRoot=Join-Path $env:AVS_ASSETS_DIR 'envs\webui'
$env:npm_config_cache=Join-Path $env:AVS_ASSETS_DIR 'cache\npm-webui'
$appPython=Join-Path $env:AVS_ASSETS_DIR 'envs\app\Scripts\python.exe'
& $appPython -c 'from voice_studio.config import Settings;from voice_studio.resources import preflight;print(preflight(Settings.from_env(),512*1024**2))'
if ($LASTEXITCODE -ne 0) { throw 'Resource guard refused frontend setup.' }
New-Item -ItemType Directory -Path $dependencyRoot -Force | Out-Null
$lock=Join-Path $frontend 'package-lock.json'
$receipt=Join-Path $dependencyRoot 'installed-lock.sha256'
$digest=(Get-FileHash -LiteralPath $lock -Algorithm SHA256).Hash
$ready=(Test-Path -LiteralPath $receipt) -and ((Get-Content -LiteralPath $receipt -Raw).Trim() -eq $digest)
if ($ready) {
    & npm.cmd ls --prefix $dependencyRoot --depth=0
    $ready=$LASTEXITCODE -eq 0
}
if (-not $ready) {
    Copy-Item -LiteralPath (Join-Path $frontend 'package.json') -Destination (Join-Path $dependencyRoot 'package.json')
    Copy-Item -LiteralPath $lock -Destination (Join-Path $dependencyRoot 'package-lock.json')
    & npm.cmd ci --prefix $dependencyRoot --prefer-offline --no-fund
    if ($LASTEXITCODE -ne 0) { throw 'Frontend dependency installation failed.' }
    [IO.File]::WriteAllText($receipt,$digest)
} else { Write-Output 'Frontend locked dependencies READY; skipping installer.' }
$link=Join-Path $frontend 'node_modules'
$target=Join-Path $dependencyRoot 'node_modules'
if (Test-Path -LiteralPath $link) {
    $entry=Get-Item -LiteralPath $link
    if ($entry.LinkType -ne 'Junction' -or [IO.Path]::GetFullPath($entry.Target[0]) -ne [IO.Path]::GetFullPath($target)) {
        throw 'Existing node_modules is not the managed external junction; preserve it and configure manually.'
    }
} else { New-Item -ItemType Junction -Path $link -Target $target | Out-Null }
Push-Location $frontend
try { & npm.cmd run build; if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' } }
finally { Pop-Location }

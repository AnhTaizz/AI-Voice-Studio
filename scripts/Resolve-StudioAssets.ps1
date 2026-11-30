function Get-StudioMainRoot {
    param([string]$ProjectRoot)
    $gitEntry=Join-Path $ProjectRoot '.git'
    if (Test-Path -LiteralPath $gitEntry -PathType Leaf) {
        $pointer=[IO.File]::ReadAllText($gitEntry).Trim()
        if ($pointer.StartsWith('gitdir: ')) {
            $gitDirectory=$pointer.Substring(8)
            if (-not [IO.Path]::IsPathRooted($gitDirectory)) { $gitDirectory=Join-Path $ProjectRoot $gitDirectory }
            $commonEntry=Join-Path $gitDirectory 'commondir'
            if (Test-Path -LiteralPath $commonEntry) {
                return Split-Path ([IO.Path]::GetFullPath((Join-Path $gitDirectory ([IO.File]::ReadAllText($commonEntry).Trim())))) -Parent
            }
        }
    }
    return $ProjectRoot
}

function Import-StudioPaths {
    param([string]$ProjectRoot)
    $envPath=$env:AVS_ENV_FILE
    if (-not $envPath) {
        $envPath=Join-Path $ProjectRoot '.env'
        if (-not (Test-Path -LiteralPath $envPath)) { $envPath=Join-Path (Get-StudioMainRoot $ProjectRoot) '.env' }
    }
    if ($env:AVS_DOTENV -eq '0' -or -not (Test-Path -LiteralPath $envPath)) { return }
    try {
        if ((Get-Item -LiteralPath $envPath).Length -gt 1MB) { return }
        foreach ($line in [IO.File]::ReadAllLines($envPath)) {
            if ($line -match '^\s*(?:export\s+)?(AVS_(?:ASSETS_DIR|ENGINE_PYTHON|PIPER_PYTHON|PORT))\s*=\s*(.*?)\s*$') {
                $name=$Matches[1]; $value=$Matches[2]
                if (Test-Path -LiteralPath ('Env:'+ $name)) { continue }
                if ($value -match '^(["''])(.*?)\1\s*(?:#.*)?$') { $value=$Matches[2] }
                else { $value=($value -split '\s+#',2)[0].Trim() }
                [Environment]::SetEnvironmentVariable($name,$value,'Process')
            }
        }
    } catch { Write-Warning 'Could not read dotenv path settings; provider credentials were not printed.' }
}

function Resolve-StudioAssets {
    param([string]$AssetsDir, [Parameter(Mandatory=$true)][string]$ProjectRoot)
    Import-StudioPaths -ProjectRoot $ProjectRoot
    if (-not $AssetsDir) { $AssetsDir=$env:AVS_ASSETS_DIR }
    if (-not $AssetsDir) {
        $AssetsDir=Join-Path (Join-Path (Split-Path (Get-StudioMainRoot $ProjectRoot) -Parent) 'AI-Assets') 'voice-studio'
    }
    $full=[IO.Path]::GetFullPath($AssetsDir)
    # The workspace exposes a junction to the existing shared assets container.
    # Keep the physical environment paths stable (bootstrap receipts and workers reuse them).
    $container=Split-Path $full -Parent
    if (Test-Path -LiteralPath $container) {
        $entry=Get-Item -LiteralPath $container
        if ($entry.LinkType -in @('Junction','SymbolicLink')) {
            $physical=$entry.Target[0]
            if (-not [IO.Path]::IsPathRooted($physical)) {
                $physical=Join-Path (Split-Path $container -Parent) $physical
            }
            $full=Join-Path $physical (Split-Path $full -Leaf)
        }
    }
    return [IO.Path]::GetFullPath($full)
}

function Resolve-StudioAssets {
    param([string]$AssetsDir, [Parameter(Mandatory=$true)][string]$ProjectRoot)
    if (-not $AssetsDir) {
        $AssetsDir=Join-Path (Join-Path (Split-Path $ProjectRoot -Parent) 'AI-Assets') 'voice-studio'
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

#Requires -RunAsAdministrator
# Phase 2: after Jellyfin has rescanned N:\.media, put the exported watch state onto the new items.
param([Parameter(Mandatory)][string]$Work)   # the repath-<timestamp> folder phase 1 printed
$ErrorActionPreference = 'Stop'
$repath = Join-Path $PSScriptRoot 'repath.py'
$jf = Join-Path $env:ProgramData 'Jellyfin\Server'
$db = Join-Path $jf 'data\jellyfin.db'
$export = Join-Path $Work 'userdata-export.json'
function Invoke-Repath { & python -I $repath @args; if ($LASTEXITCODE) { throw "repath.py $($args[0]) failed" } }

if (-not (Test-Path $export)) { throw "no export at $export" }

Write-Host 'Stopping Jellyfin...'
Stop-Service JellyfinServer
(Get-Service JellyfinServer).WaitForStatus('Stopped', '00:02:00')
try {
    $bak = Join-Path $Work 'after-scan'
    New-Item -ItemType Directory $bak -Force | Out-Null
    Copy-Item "$db*" $bak
    Write-Host 'Dry run:'
    Invoke-Repath restore $db $export
    Write-Host "'item missing' above 0 means the scan hadn't finished: answer n, let it finish, and run this again."
    if ((Read-Host 'Write the watch state into Jellyfin? (y/N)') -eq 'y') {
        Invoke-Repath restore $db $export --apply
    }
}
finally {
    Start-Service JellyfinServer
}
Write-Host "Done. The database before this step is backed up in $bak"

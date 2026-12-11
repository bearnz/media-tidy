#Requires -RunAsAdministrator
# Phase 1 of moving the library from N:\.plex to N:\.media (see repath.py for why it takes two phases).
# Stops Jellyfin and Plex, backs up Jellyfin's database and library config, exports watch state,
# renames the folder, points Jellyfin's three libraries at N:\.media and starts Jellyfin again.
$ErrorActionPreference = 'Stop'
$repath = Join-Path $PSScriptRoot 'repath.py'
$jf = Join-Path $env:ProgramData 'Jellyfin\Server'
$work = Join-Path $jf ('repath-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
function Invoke-Repath { & python -I $repath @args; if ($LASTEXITCODE) { throw "repath.py $($args[0]) failed" } }

if (-not (Test-Path 'N:\.plex')) { throw 'N:\.plex not found' }
if (Test-Path 'N:\.media') { throw 'N:\.media already exists' }

Write-Host 'Stopping Jellyfin...'
Stop-Service JellyfinServer
(Get-Service JellyfinServer).WaitForStatus('Stopped', '00:02:00')

Write-Host 'Stopping Plex, which holds files open under N:\.plex (its libraries will point at a folder that is gone)...'
Get-Process 'Plex Media Server', 'Plex Tuner Service', 'PlexScriptHost' -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Seconds 3

Write-Host "Backing up Jellyfin to $work"
New-Item -ItemType Directory $work | Out-Null
Copy-Item (Join-Path $jf 'data\jellyfin.db*') $work
Copy-Item (Join-Path $jf 'root') (Join-Path $work 'root') -Recurse
Invoke-Repath export (Join-Path $jf 'data\jellyfin.db') (Join-Path $work 'userdata-export.json')

Write-Host 'Renaming N:\.plex to N:\.media...'
try { Rename-Item 'N:\.plex' '.media' }
catch {
    Start-Service JellyfinServer
    throw "Rename failed, Jellyfin restarted unchanged. Close anything using N:\.plex and run this again. ($_)"
}

# If this fails, Jellyfin stays stopped: started with old paths it would drop every item.
Invoke-Repath config (Join-Path $jf 'root\default')

Start-Service JellyfinServer
Write-Host ''
Write-Host 'Phase 1 done. Next:'
Write-Host '  1. Jellyfin dashboard > Libraries > Scan All Libraries, and wait until the scan has finished.'
Write-Host "  2. Run as admin:  .\phase2.ps1 '$work'"

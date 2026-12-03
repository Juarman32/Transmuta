param(
    [Parameter(Mandatory=$true)][string]$DataRoot,
    [Parameter(Mandatory=$false)][string]$LegacyRoot = '',
    [switch]$IncludeLegacy
)
$ErrorActionPreference = 'Stop'
$statusPath = Join-Path $DataRoot 'watcher\status.json'
if (Test-Path -LiteralPath $statusPath) {
    $status = Get-Content -LiteralPath $statusPath -Raw | ConvertFrom-Json
    $process = Get-CimInstance Win32_Process -Filter "ProcessId=$($status.pid)" -ErrorAction SilentlyContinue
    if ($null -ne $process) {
        if (-not $process.CommandLine.Contains('--watch')) { throw 'El PID no pertenece a un watcher; no se detiene' }
        Stop-Process -Id $status.pid -Force
        Start-Sleep -Milliseconds 600
        Write-Host "STUDIO_WATCHER_STOPPED=$($status.pid)"
    }
}
if ($IncludeLegacy -and $LegacyRoot) {
    $legacyStatus = Join-Path $LegacyRoot 'watcher\status.json'
    $legacyStop = Join-Path $LegacyRoot 'watcher\Stop-Watcher.ps1'
    if ((Test-Path -LiteralPath $legacyStatus) -and (Test-Path -LiteralPath $legacyStop)) {
        & $legacyStop
    }
}

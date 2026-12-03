param([Parameter(Mandatory=$true)][string]$DataRoot)
$ErrorActionPreference = 'Stop'
$disabled = Join-Path $DataRoot 'disabled'
New-Item -ItemType Directory -Force -Path $disabled | Out-Null
foreach ($name in @('Transmuta Watcher.lnk', 'TaskbarMono Watcher.lnk')) {
    $startup = Join-Path $env:APPDATA ('Microsoft\Windows\Start Menu\Programs\Startup\' + $name)
    if (Test-Path -LiteralPath $startup -PathType Leaf) {
        Move-Item -LiteralPath $startup -Destination (Join-Path $disabled $name) -Force
    }
}
Write-Host 'STARTUP_DISABLED=1'

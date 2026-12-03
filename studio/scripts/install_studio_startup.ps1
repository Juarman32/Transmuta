param(
    [Parameter(Mandatory=$true)][string]$AppExe,
    [Parameter(Mandatory=$true)][string]$DataRoot
)
$ErrorActionPreference = 'Stop'
$startupDir = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Startup'
$startupLink = Join-Path $startupDir 'Transmuta Watcher.lnk'
# Accesos de versiones anteriores (TaskbarMono): se guardan y se quitan para no lanzar dos watchers
foreach ($old in @('TaskbarMono Watcher.lnk')) {
    $oldLink = Join-Path $startupDir $old
    if (Test-Path -LiteralPath $oldLink -PathType Leaf) {
        New-Item -ItemType Directory -Force -Path (Join-Path $DataRoot 'startup-backup') | Out-Null
        Move-Item -LiteralPath $oldLink -Destination (Join-Path (Join-Path $DataRoot 'startup-backup') $old) -Force
    }
}
New-Item -ItemType Directory -Force -Path $startupDir | Out-Null
$backupDir = Join-Path $DataRoot 'startup-backup'
New-Item -ItemType Directory -Force -Path $backupDir | Out-Null
if (Test-Path -LiteralPath $startupLink -PathType Leaf) {
    Copy-Item -LiteralPath $startupLink -Destination (Join-Path $backupDir 'Transmuta Watcher.previous.lnk') -Force
}
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($startupLink)
$shortcut.TargetPath = $AppExe
$shortcut.Arguments = '--watch'
$shortcut.WorkingDirectory = Split-Path -Parent $AppExe
$shortcut.Description = 'Transmuta: aplica el pack de iconos elegido a los nuevos anclajes'
$shortcut.WindowStyle = 7
$shortcut.Save()
$check = $shell.CreateShortcut($startupLink)
if ($check.TargetPath -ne $AppExe -or $check.Arguments -ne '--watch') { throw 'No se pudo verificar el inicio' }
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'disable_studio_startup.ps1') -Destination (Join-Path $DataRoot 'Disable-Startup.ps1') -Force
Write-Host "STARTUP_INSTALL_OK=$startupLink"

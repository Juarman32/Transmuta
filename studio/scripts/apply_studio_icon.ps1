param(
    [Parameter(Mandatory=$true)][string]$Link,
    [Parameter(Mandatory=$true)][string]$Icon,
    [Parameter(Mandatory=$true)][string]$AppExe,
    [Parameter(Mandatory=$false)][string]$AppScript = '',
    [Parameter(Mandatory=$true)][string]$DataRoot
)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
if (-not (Test-Path -LiteralPath $Link -PathType Leaf)) { throw "Falta el acceso $Link" }
if (-not (Test-Path -LiteralPath $Icon -PathType Leaf)) { throw "Falta el icono $Icon" }
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
namespace TransmutaApply {
    public static class Native {
        [DllImport("shell32.dll", CharSet=CharSet.Unicode)]
        public static extern void SHChangeNotify(int eventId, uint flags, string item1, IntPtr item2);
    }
}
'@
$base = [IO.Path]::GetFileNameWithoutExtension($Link)
$safe = ($base -replace '[^A-Za-z0-9._-]+','-').Trim('-')
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$backup = Join-Path (Join-Path $DataRoot 'backups\watcher') ($stamp + '-' + $safe)
New-Item -ItemType Directory -Force -Path $backup | Out-Null
$raw = Join-Path $backup 'original.lnk'
$candidate = Join-Path $backup 'candidate.lnk'
Copy-Item -LiteralPath $Link -Destination $raw -Force
$reg = Join-Path $backup 'Taskband.reg'
& reg.exe export 'HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Taskband' $reg /y | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'No se pudo exportar Taskband' }
$shell = New-Object -ComObject WScript.Shell
$before = $shell.CreateShortcut($Link)
$manifest = [PSCustomObject]@{
    Link = $Link
    Icon = $Icon
    OriginalIconLocation = [string]$before.IconLocation
    Target = [string]$before.TargetPath
    Arguments = [string]$before.Arguments
    WorkingDirectory = [string]$before.WorkingDirectory
    Description = [string]$before.Description
    Hotkey = [string]$before.Hotkey
    WindowStyle = [int]$before.WindowStyle
}
$manifest | ConvertTo-Json -Depth 3 | Set-Content -LiteralPath (Join-Path $backup 'manifest.json') -Encoding UTF8
if ([IO.Path]::GetFileName($AppExe) -match '^pythonw?\.exe$') {
    & $AppExe $AppScript --patch-lnk $raw $Icon $candidate
} else {
    $patchArguments = @('--patch-lnk', ('"' + $raw + '"'), ('"' + $Icon + '"'), ('"' + $candidate + '"'))
    $patchProcess = Start-Process -FilePath $AppExe -ArgumentList $patchArguments -WindowStyle Hidden -Wait -PassThru
    if ($patchProcess.ExitCode -ne 0) { throw "El parcheador devolvio codigo $($patchProcess.ExitCode)" }
}
if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $candidate -PathType Leaf)) { throw 'No se pudo crear el LNK candidato' }
function Check-Link([string]$Path) {
    $check = $shell.CreateShortcut($Path)
    if ($check.TargetPath -ne $manifest.Target) {
        $originalIconPath = ([string]$manifest.OriginalIconLocation -replace ',\s*-?\d+$','')
        $isAdvertisedIconTarget = ($check.TargetPath -eq $manifest.Icon -and $manifest.Target -eq $originalIconPath)
        if (-not $isAdvertisedIconTarget) { throw "TargetPath modificado en $Path" }
    }
    if ($check.Arguments -ne $manifest.Arguments) { throw 'Arguments modificado' }
    if ($check.WorkingDirectory -ne $manifest.WorkingDirectory) { throw 'WorkingDirectory modificado' }
    if ($check.Description -ne $manifest.Description) { throw 'Description modificado' }
    if ($check.Hotkey -ne $manifest.Hotkey) { throw 'Hotkey modificado' }
    if ([int]$check.WindowStyle -ne $manifest.WindowStyle) { throw 'WindowStyle modificado' }
    $actualIconPath = ([string]$check.IconLocation -replace ',\s*-?\d+$','')
    if ($actualIconPath -ne $manifest.Icon) { throw "IconLocation incorrecto: $($check.IconLocation)" }
}
Check-Link $candidate
$restore = @'
$ErrorActionPreference = 'Stop'
$backup = $PSScriptRoot
$data = Get-Content -LiteralPath (Join-Path $backup 'manifest.json') -Raw | ConvertFrom-Json
Copy-Item -LiteralPath (Join-Path $backup 'original.lnk') -Destination $data.Link -Force
Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public static class StudioRestoreNotify { [DllImport("shell32.dll", CharSet=CharSet.Unicode)] public static extern void SHChangeNotify(int eventId, uint flags, string item1, IntPtr item2); }'
[StudioRestoreNotify]::SHChangeNotify(0x00002000, 0x0005, [string]$data.Link, [IntPtr]::Zero)
[StudioRestoreNotify]::SHChangeNotify(0x08000000, 0, $null, [IntPtr]::Zero)
Write-Host 'STUDIO_RESTORE_OK=1'
'@
$restore | Set-Content -LiteralPath (Join-Path $backup 'Restore.ps1') -Encoding ASCII
try {
    Copy-Item -LiteralPath $candidate -Destination $Link -Force
    Check-Link $Link
    [TransmutaApply.Native]::SHChangeNotify(0x00002000, 0x0005, $Link, [IntPtr]::Zero)
    [TransmutaApply.Native]::SHChangeNotify(0x08000000, 0, $null, [IntPtr]::Zero)
    Write-Host 'APPLY_OK=1'
    Write-Host "BACKUP_DIR=$backup"
} catch {
    Copy-Item -LiteralPath $raw -Destination $Link -Force
    [TransmutaApply.Native]::SHChangeNotify(0x08000000, 0, $null, [IntPtr]::Zero)
    throw
}

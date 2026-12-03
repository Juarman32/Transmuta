param([Parameter(Mandatory=$false)][string]$OutRoot = '')
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Drawing
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class InstalledIconNative {
    [DllImport("User32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    public static extern uint PrivateExtractIcons(string file, int index, int cx, int cy, IntPtr[] icons, uint[] ids, uint count, uint flags);
    [DllImport("User32.dll", SetLastError=true)]
    public static extern bool DestroyIcon(IntPtr icon);
}
'@

$root = Split-Path -Parent $PSScriptRoot
if (-not $OutRoot) { $OutRoot = Join-Path $root 'installed-apps' }
$originalDir = Join-Path $OutRoot 'originals'
New-Item -ItemType Directory -Force -Path $originalDir | Out-Null
$shell = New-Object -ComObject WScript.Shell
$entries = New-Object System.Collections.Generic.List[object]

function Test-AppCandidate([string]$Name, [string]$Exe) {
    if ([string]::IsNullOrWhiteSpace($Name) -or [string]::IsNullOrWhiteSpace($Exe)) { return $false }
    if ($Exe -notmatch '(?i)\.exe$') { return $false }
    if (-not (Test-Path -LiteralPath $Exe -PathType Leaf)) { return $false }
    $full = [IO.Path]::GetFullPath($Exe)
    if ($full -match '(?i)\\Package Cache\\') { return $false }
    $windows = [IO.Path]::GetFullPath($env:WINDIR).TrimEnd('\') + '\'
    if ($full.StartsWith($windows, [StringComparison]::OrdinalIgnoreCase)) { return $false }
    $leaf = [IO.Path]::GetFileName($Exe)
    if ($leaf -match '(?i)^(unins|uninst|uninstall|setup|install|installer|updater|update|crashpad|crashhandler|crash_handler|bugreport|wer|service|services|helper|broker|daemon)') { return $false }
    if ($leaf -match '(?i)patcher') { return $false }
    if ($Name -match '(?i)uninstall|desinstalar|remove |quitar |setup|instalador|installation|actualizador|updater|crash|documentation|documentacion|license|licencia') { return $false }
    if ($Name -match '(?i)visual c\+\+|redistributable|redistribuible|webview2|\.net (runtime|desktop runtime|sdk)|\bruntime\b|shared framework|software development kit|windows sdk|driver package|controlador|firmware|hotfix|security update|actualizacion de seguridad|service pack|prerequisites|requisitos previos') { return $false }
    return $true
}

function Add-Candidate([string]$Name, [string]$Exe, [string]$Source, [string]$Shortcut, [string]$Publisher, [string]$Version) {
    try {
        $expanded = [Environment]::ExpandEnvironmentVariables($Exe).Trim().Trim('"')
        if (-not (Test-AppCandidate $Name $expanded)) { return }
        $full = (Resolve-Path -LiteralPath $expanded).Path
        $entries.Add([PSCustomObject]@{
            Name = $Name.Trim()
            Exe = $full
            Source = $Source
            Shortcut = $Shortcut
            Publisher = $Publisher
            Version = $Version
        })
    } catch { }
}

$shortcutDirs = @(
    @{ Path=(Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs'); Source='StartMenu-User' },
    @{ Path=(Join-Path $env:ProgramData 'Microsoft\Windows\Start Menu\Programs'); Source='StartMenu-Common' },
    @{ Path=(Join-Path $env:APPDATA 'Microsoft\Internet Explorer\Quick Launch\User Pinned\TaskBar'); Source='Taskbar' }
)
$advertisedExeMap = @{
    'Craft Anything' = 'craft-anything.exe'
    'DisplayWidget Center' = 'DisplayWidgetCenter.exe'
    'FigCraft' = 'figcraft.exe'
    'PhotoCraft' = 'photocraft.exe'
}
foreach ($dir in $shortcutDirs) {
    if (-not (Test-Path -LiteralPath $dir.Path)) { continue }
    $links = Get-ChildItem -LiteralPath $dir.Path -Filter '*.lnk' -File -Recurse -ErrorAction SilentlyContinue
    foreach ($link in $links) {
        $shortcut = $shell.CreateShortcut($link.FullName)
        if ($advertisedExeMap.ContainsKey($link.BaseName)) {
            $advertisedExe = Join-Path $shortcut.WorkingDirectory $advertisedExeMap[$link.BaseName]
            Add-Candidate $link.BaseName $advertisedExe $dir.Source $link.FullName '' ''
            continue
        }
        Add-Candidate $link.BaseName $shortcut.TargetPath $dir.Source $link.FullName '' ''
    }
}

$uninstallRoots = @(
    'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*'
)
foreach ($rootPath in $uninstallRoots) {
    $items = Get-ItemProperty -Path $rootPath -ErrorAction SilentlyContinue
    foreach ($item in $items) {
        if ($item.SystemComponent -eq 1 -or $item.ParentKeyName) { continue }
        $icon = [string]$item.DisplayIcon
        if ([string]::IsNullOrWhiteSpace($icon)) { continue }
        $icon = [Environment]::ExpandEnvironmentVariables($icon).Trim()
        $match = [regex]::Match($icon, '^"?(.*?\.exe)"?(?:,\s*-?\d+)?$', [Text.RegularExpressions.RegexOptions]::IgnoreCase)
        if (-not $match.Success) { continue }
        Add-Candidate ([string]$item.DisplayName) $match.Groups[1].Value 'Registry' '' ([string]$item.Publisher) ([string]$item.DisplayVersion)
    }
}

$launchKeys = @{}
foreach ($entry in $entries) {
    if ($entry.Source -ne 'Registry') {
        $key = $entry.Name.ToLowerInvariant() + '|' + [IO.Path]::GetFileName($entry.Exe).ToLowerInvariant()
        $launchKeys[$key] = $true
    }
}
$entries = @($entries | Where-Object {
    if ($_.Source -ne 'Registry') { return $true }
    $key = $_.Name.ToLowerInvariant() + '|' + [IO.Path]::GetFileName($_.Exe).ToLowerInvariant()
    return -not $launchKeys.ContainsKey($key)
})

$groups = $entries | Group-Object { $_.Exe.ToLowerInvariant() }
$apps = New-Object System.Collections.Generic.List[object]
$index = 0
foreach ($group in ($groups | Sort-Object { ($_.Group | Sort-Object @{Expression={if ($_.Source -eq 'Taskbar') {0} elseif ($_.Source -like 'StartMenu*') {1} else {2}}}, @{Expression={$_.Name.Length}} | Select-Object -First 1).Name })) {
    $ordered = @($group.Group | Sort-Object @{Expression={if ($_.Source -eq 'Taskbar') {0} elseif ($_.Source -like 'StartMenu*') {1} else {2}}}, @{Expression={$_.Name.Length}})
    $best = $ordered[0]
    $index++
    $safe = ($best.Name -replace '[^A-Za-z0-9._-]+','-').Trim('-')
    if ([string]::IsNullOrWhiteSpace($safe)) { $safe = 'App' }
    $id = ('{0:D3}-{1}' -f $index, $safe)
    $png = Join-Path $originalDir ($id + '.png')
    $status = 'OK'
    $handles = New-Object 'System.IntPtr[]' 1
    $ids = New-Object 'System.UInt32[]' 1
    $count = [InstalledIconNative]::PrivateExtractIcons($best.Exe, 0, 256, 256, $handles, $ids, 1, 0)
    if ($count -lt 1 -or $handles[0] -eq [IntPtr]::Zero) {
        $status = 'NO_ICON'
        $png = ''
    } else {
        try {
            $icon = [Drawing.Icon]::FromHandle($handles[0])
            $bitmap = $icon.ToBitmap()
            $bitmap.Save($png, [Drawing.Imaging.ImageFormat]::Png)
            $bitmap.Dispose()
            $icon.Dispose()
        } finally {
            [void][InstalledIconNative]::DestroyIcon($handles[0])
        }
    }
    $apps.Add([PSCustomObject]@{
        Id = $id
        Name = $best.Name
        Exe = $best.Exe
        Publisher = ($ordered | Where-Object Publisher | Select-Object -First 1).Publisher
        Version = ($ordered | Where-Object Version | Select-Object -First 1).Version
        Sources = @($group.Group.Source | Sort-Object -Unique)
        Shortcuts = @($group.Group.Shortcut | Where-Object { $_ } | Sort-Object -Unique)
        OriginalPng = $png
        IconStatus = $status
    })
}
$apps | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $OutRoot 'inventory.json') -Encoding UTF8
Write-Host "INSTALLED_APPS=$($apps.Count)"
Write-Host "ICONS_EXTRACTED=$(@($apps | Where-Object IconStatus -eq 'OK').Count)"
Write-Host "NO_ICON=$(@($apps | Where-Object IconStatus -ne 'OK').Count)"
$apps | Select-Object Id,Name,Exe,IconStatus | Format-Table -AutoSize

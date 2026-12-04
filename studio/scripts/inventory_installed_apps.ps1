param([Parameter(Mandatory=$false)][string]$OutRoot = '')
# Inventario de aplicaciones y juegos de este equipo para Transmuta.
# Fuentes: menú Inicio (.lnk y .url), escritorio, barra de tareas, apps de la Microsoft Store y Xbox
# (Get-StartApps + AppxManifest), bibliotecas de Steam, Epic Games, GOG, Ubisoft y el registro de
# programas instalados. Cada fuente va en su propio try/catch: si una falla, las demás siguen.
$ErrorActionPreference = 'Stop'
trap { Write-Host ('ERROR_LINE=' + $_.InvocationInfo.ScriptLineNumber + ' :: ' + $_.InvocationInfo.Line.Trim()); Write-Host $_.ScriptStackTrace; break }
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
$OutRoot = [IO.Path]::GetFullPath($OutRoot)
$originalDir = Join-Path $OutRoot 'originals'
New-Item -ItemType Directory -Force -Path $originalDir | Out-Null
Get-ChildItem -LiteralPath $originalDir -Filter '*.png' -File -ErrorAction SilentlyContinue | Remove-Item -Force -ErrorAction SilentlyContinue
$shell = New-Object -ComObject WScript.Shell
$entries = New-Object System.Collections.Generic.List[object]
$warnings = New-Object System.Collections.Generic.List[string]
$windows = [IO.Path]::GetFullPath($env:WINDIR).TrimEnd('\') + '\'
$explorerExe = Join-Path $env:WINDIR 'explorer.exe'
# Programas de Windows que sí tiene sentido anclar (el resto de %WINDIR% se ignora).
$windowsAllowed = '(?i)^(explorer|notepad|cmd|powershell|powershell_ise|taskmgr|regedit|mspaint|charmap|magnify|osk|snippingtool|wordpad|write|mstsc|calc|perfmon|resmon|msinfo32|dxdiag|cleanmgr|msconfig|SystemSettings|wt)\.exe$'
# Nombres que no son aplicaciones para el usuario (desinstaladores, runtimes, ayudas...).
$junkName = '(?i)uninstall|desinstalar|remove |quitar |\bsetup\b|instalador|installation|actualizador|updater|crash|documentation|documentacion|readme|l[eé]eme|license|licencia|release notes|notas de la versi|help$|ayuda$|visual c\+\+|redistributable|redistribuible|webview2|\.net (runtime|desktop runtime|sdk)|\bruntime\b|shared framework|software development kit|windows sdk|driver package|controlador|firmware|hotfix|security update|actualizacion de seguridad|service pack|prerequisites|requisitos previos|steamworks|proton |steam linux runtime|dedicated server|directx|physx|vcredist|easyanticheat|battleye|\bdriver\b|build tools|\binstaller\b|\btoolkit\b|\bjdk\b|openjdk|\bjre\b'
$junkExe = '(?i)^(unins|uninst|uninstall|setup|install|installer|updater|update|crashpad|crashhandler|crash_handler|unitycrashhandler|bugreport|wer|service|services|helper|broker|daemon|dxsetup|vcredist|vc_redist|dotnet|ue4prereq|uerequirements|easyanticheat|beservice|eac_|cefsharp|cef|notification_helper|elevation_service|maintenancetool)'
$junkExeAny = '(?i)(patcher|crashreport|crashsender|redist|prereq|_setup|-setup|uninstall|installer)'

function Clean-Path([string]$Value) {
    if ([string]::IsNullOrWhiteSpace($Value)) { return '' }
    $text = [Environment]::ExpandEnvironmentVariables($Value).Trim().Trim('"')
    return $text
}

function Test-GoodExe([string]$Exe, [string]$Source) {
    if ([string]::IsNullOrWhiteSpace($Exe)) { return $false }
    if ($Exe -notmatch '(?i)\.exe$') { return $false }
    if (-not (Test-Path -LiteralPath $Exe -PathType Leaf)) { return $false }
    $full = [IO.Path]::GetFullPath($Exe)
    if ($full -match '(?i)\\Package Cache\\|\\Installer\\\{') { return $false }
    $leaf = [IO.Path]::GetFileName($full)
    if ($full.StartsWith($windows, [StringComparison]::OrdinalIgnoreCase)) {
        if ($Source -eq 'Registry') { return $false }
        if ($leaf -notmatch $windowsAllowed) { return $false }
        return $true
    }
    if ($leaf -match $junkExe) { return $false }
    if ($leaf -match $junkExeAny) { return $false }
    return $true
}

function Add-Entry {
    param([string]$Name, [string]$Exe = '', [string]$Source, [string]$Shortcut = '', [string]$Publisher = '', [string]$Version = '',
          [string]$Icon = '', [int]$IconIndex = 0, [string]$Logo = '', [string]$Key = '', [string]$Kind = 'app', [string]$AppId = '')
    try {
        if ([string]::IsNullOrWhiteSpace($Name)) { return }
        $Name = $Name.Trim()
        if ($Name -match $junkName) { return }
        $Exe = Clean-Path $Exe
        if ($Exe) {
            if (-not (Test-GoodExe $Exe $Source)) {
                if (-not $Key) { return }  # sin .exe válido solo valen entradas con identidad propia (Store, Steam, Epic)
                $Exe = ''
            } else {
                $Exe = (Resolve-Path -LiteralPath $Exe).Path
            }
        }
        if (-not $Exe -and -not $Key) { return }
        $Icon = Clean-Path $Icon
        if ($Icon -and -not (Test-Path -LiteralPath $Icon -PathType Leaf)) { $Icon = '' }
        if (-not $Key) { $Key = 'exe:' + $Exe.ToLowerInvariant() }
        $entries.Add([PSCustomObject]@{
            Name = $Name; Exe = $Exe; Source = $Source; Shortcut = $Shortcut; Publisher = $Publisher; Version = $Version
            Icon = $Icon; IconIndex = $IconIndex; Logo = $Logo; Key = $Key; Kind = $Kind; AppId = $AppId
        })
    } catch { }
}

function Test-GuiExe([string]$Path) {
    try {
        $stream = [IO.File]::OpenRead($Path)
        try {
            $buffer = New-Object byte[] 1024
            $read = $stream.Read($buffer, 0, 1024)
            if ($read -lt 64 -or $buffer[0] -ne 0x4D -or $buffer[1] -ne 0x5A) { return $false }
            $pe = [BitConverter]::ToInt32($buffer, 0x3C)
            if ($pe -lt 0 -or $pe + 0x5E -ge $read) { return $true }  # cabecera fuera del bloque leído: se da por buena
            return [BitConverter]::ToUInt16($buffer, $pe + 0x5C) -eq 2
        } finally { $stream.Dispose() }
    } catch { return $false }
}

function Find-MainExe([string]$Folder, [string]$Hint, [switch]$NamedOnly) {
    # El .exe principal de un juego: el que más se parece al nombre o, si no, el más grande (hasta 3 niveles).
    if ([string]::IsNullOrWhiteSpace($Folder) -or -not (Test-Path -LiteralPath $Folder -PathType Container)) { return '' }
    $found = New-Object System.Collections.Generic.List[object]
    $queue = New-Object System.Collections.Generic.Queue[object]
    $queue.Enqueue(@($Folder, 0))
    $visited = 0
    while ($queue.Count -gt 0 -and $found.Count -lt 60 -and $visited -lt 400) {
        $item = $queue.Dequeue()
        $visited++
        try {
            foreach ($file in [IO.Directory]::EnumerateFiles($item[0], '*.exe')) {
                $leaf = [IO.Path]::GetFileName($file)
                if ($leaf -match $junkExe -or $leaf -match $junkExeAny) { continue }
                if (-not (Test-GuiExe $file)) { continue }  # herramientas de consola (ffmpeg, git, ninja…) fuera
                $found.Add((Get-Item -LiteralPath $file))
            }
            if ($item[1] -lt 3) {
                foreach ($dir in [IO.Directory]::EnumerateDirectories($item[0])) {
                    if ([IO.Path]::GetFileName($dir) -match '(?i)^(_commonredist|redist|redistributables|directx|vcredist|dotnet|support|tools|engine|__installer|installers|prereq|easyanticheat|battleye|crashreport|logs|saves|mods)$') { continue }
                    $queue.Enqueue(@($dir, $item[1] + 1))
                }
            }
        } catch { }
    }
    if ($found.Count -eq 0) { return '' }
    $simple = ($Hint -replace '[^A-Za-z0-9]', '').ToLowerInvariant()
    if ($simple.Length -ge 3) {
        $named = @($found | Where-Object {
            $plain = ($_.BaseName -replace '[^A-Za-z0-9]', '').ToLowerInvariant()
            ($plain.Length -ge 3) -and (($plain -like "*$simple*") -or ($simple -like "*$plain*"))
        })
        if ($named.Count -gt 0) { return ($named | Sort-Object Length -Descending | Select-Object -First 1).FullName }
    }
    if ($NamedOnly) { return '' }
    return ($found | Sort-Object Length -Descending | Select-Object -First 1).FullName
}

function Read-UrlFile([string]$Path) {
    $data = @{}
    foreach ($line in [IO.File]::ReadAllLines($Path)) {
        $match = [regex]::Match($line, '^\s*([A-Za-z]+)\s*=\s*(.*)$')
        if ($match.Success) { $data[$match.Groups[1].Value.ToLowerInvariant()] = $match.Groups[2].Value.Trim() }
    }
    return $data
}

function Is-ExplorerLink([string]$Path) {
    # El acceso «Explorador de archivos» no apunta a ningún .exe: se reconoce por su nombre en shell32 (-22579).
    try {
        $bytes = [IO.File]::ReadAllBytes($Path)
        $text = [Text.Encoding]::Unicode.GetString($bytes) + [Text.Encoding]::Unicode.GetString($bytes, 1, $bytes.Length - 1) + [Text.Encoding]::ASCII.GetString($bytes)
        return $text -match '(?i)shell32\.dll,-22579'
    } catch { return $false }
}

# ---------------------------------------------------------------- Steam
$steamExeByApp = @{}
try {
    $steamPath = ''
    try { $steamPath = (Get-ItemProperty -Path 'HKCU:\Software\Valve\Steam' -ErrorAction Stop).SteamPath } catch { }
    if (-not $steamPath) { try { $steamPath = (Get-ItemProperty -Path 'HKLM:\SOFTWARE\WOW6432Node\Valve\Steam' -ErrorAction Stop).InstallPath } catch { } }
    if ($steamPath) {
        $steamPath = $steamPath -replace '/', '\'
        $libraries = New-Object System.Collections.Generic.List[string]
        $libraries.Add($steamPath)
        $vdf = Join-Path $steamPath 'steamapps\libraryfolders.vdf'
        if (Test-Path -LiteralPath $vdf) {
            foreach ($m in [regex]::Matches([IO.File]::ReadAllText($vdf), '"path"\s+"([^"]+)"')) {
                $lib = $m.Groups[1].Value -replace '\\\\', '\'
                if (-not ($libraries -contains $lib)) { $libraries.Add($lib) }
            }
        }
        foreach ($lib in $libraries) {
            $apps = Join-Path $lib 'steamapps'
            if (-not (Test-Path -LiteralPath $apps)) { continue }
            foreach ($acf in Get-ChildItem -LiteralPath $apps -Filter 'appmanifest_*.acf' -File -ErrorAction SilentlyContinue) {
                try {
                    $text = [IO.File]::ReadAllText($acf.FullName)
                    $appid = [regex]::Match($text, '"appid"\s+"(\d+)"').Groups[1].Value
                    $name = [regex]::Match($text, '"name"\s+"([^"]+)"').Groups[1].Value
                    $dir = [regex]::Match($text, '"installdir"\s+"([^"]+)"').Groups[1].Value
                    if (-not $appid -or -not $name -or $appid -eq '228980') { continue }
                    $folder = Join-Path (Join-Path $apps 'common') $dir
                    $exe = Find-MainExe $folder $name
                    if ($exe) { $steamExeByApp[$appid] = $exe }
                    Add-Entry -Name $name -Exe $exe -Source 'Steam' -Key ('steam:' + $appid) -Kind 'game' -AppId ('steam:' + $appid) -Publisher 'Steam'
                } catch { }
            }
        }
    }
} catch { $warnings.Add('Steam: ' + $_.Exception.Message) }

# ---------------------------------------------------------------- Epic Games
$epicExeByApp = @{}
try {
    $manifests = Join-Path $env:ProgramData 'Epic\EpicGamesLauncher\Data\Manifests'
    if (Test-Path -LiteralPath $manifests) {
        foreach ($item in Get-ChildItem -LiteralPath $manifests -Filter '*.item' -File -ErrorAction SilentlyContinue) {
            try {
                $data = Get-Content -LiteralPath $item.FullName -Raw -Encoding UTF8 | ConvertFrom-Json
                if (-not $data.DisplayName -or -not $data.InstallLocation) { continue }
                $exe = ''
                if ($data.LaunchExecutable) { $exe = Join-Path $data.InstallLocation $data.LaunchExecutable }
                if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) { $exe = Find-MainExe $data.InstallLocation $data.DisplayName }
                if ($data.AppName -and $exe) { $epicExeByApp[[string]$data.AppName] = $exe }
                Add-Entry -Name $data.DisplayName -Exe $exe -Source 'Epic' -Key ('epic:' + $data.AppName) -Kind 'game' -AppId ('epic:' + $data.AppName) -Publisher 'Epic Games'
            } catch { }
        }
    }
} catch { $warnings.Add('Epic: ' + $_.Exception.Message) }

# ---------------------------------------------------------------- GOG
try {
    foreach ($key in Get-ChildItem -Path 'HKLM:\SOFTWARE\WOW6432Node\GOG.com\Games' -ErrorAction SilentlyContinue) {
        try {
            $game = Get-ItemProperty -LiteralPath $key.PSPath
            $exe = [string]$game.exe
            if (-not $exe -and $game.path -and $game.exeFile) { $exe = Join-Path $game.path $game.exeFile }
            Add-Entry -Name ([string]$game.gameName) -Exe $exe -Source 'GOG' -Kind 'game' -Publisher 'GOG'
        } catch { }
    }
} catch { $warnings.Add('GOG: ' + $_.Exception.Message) }

# ---------------------------------------------------------------- Ubisoft Connect
try {
    foreach ($key in Get-ChildItem -Path 'HKLM:\SOFTWARE\WOW6432Node\Ubisoft\Launcher\Installs' -ErrorAction SilentlyContinue) {
        try {
            $dir = [string](Get-ItemProperty -LiteralPath $key.PSPath).InstallDir
            if (-not $dir) { continue }
            $dir = $dir -replace '/', '\'
            $name = Split-Path -Leaf $dir.TrimEnd('\')
            Add-Entry -Name $name -Exe (Find-MainExe $dir $name) -Source 'Ubisoft' -Kind 'game' -Publisher 'Ubisoft'
        } catch { }
    }
} catch { $warnings.Add('Ubisoft: ' + $_.Exception.Message) }

# ---------------------------------------------------------------- Microsoft Store, Xbox y apps de Windows (Get-StartApps)
try {
    $packages = @{}
    foreach ($package in @(Get-AppxPackage -ErrorAction SilentlyContinue)) {
        if ($package.IsFramework -or $package.IsResourcePackage) { continue }
        $packages[$package.PackageFamilyName] = $package
    }
    $knownFolders = @{
        '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}' = [Environment]::GetFolderPath('System')
        '{D65231B0-B2F1-4857-A4CE-A8E7C6EA7D27}' = [Environment]::GetFolderPath('SystemX86')
        '{F38BF404-1D43-42F2-9305-67DE0B28FC23}' = $env:WINDIR
        '{6D809377-6AF0-444B-8957-A3773F02200E}' = $env:ProgramW6432
        '{7C5A40EF-A0FB-4BFC-874A-C0F2E0B9FA8E}' = ${env:ProgramFiles(x86)}
        '{905E63B6-C1BF-494E-B29C-65B732D3D21A}' = $env:ProgramFiles
    }
    foreach ($start in @(Get-StartApps -ErrorAction SilentlyContinue)) {
        try {
            $id = [string]$start.AppID
            $name = [string]$start.Name
            if ($id -eq 'Microsoft.Windows.Explorer') {
                Add-Entry -Name $name -Exe $explorerExe -Source 'StartApps' -AppId $id -Kind 'system'
                continue
            }
            if ($id -match '^(\{[0-9A-Fa-f-]+\})\\(.+\.exe)$') {
                $base = $knownFolders[$Matches[1].ToUpperInvariant()]
                if ($base) { Add-Entry -Name $name -Exe (Join-Path $base $Matches[2]) -Source 'StartApps' -AppId $id }
                continue
            }
            if ($id -match '^[A-Za-z]:\\.+\.exe$') { Add-Entry -Name $name -Exe $id -Source 'StartApps' -AppId $id; continue }
            if ($id -notmatch '^([^!]+)!(.+)$') { continue }
            $family, $appKey = $Matches[1], $Matches[2]
            $package = $packages[$family]
            if (-not $package -or -not $package.InstallLocation) { continue }
            $manifestPath = Join-Path $package.InstallLocation 'AppxManifest.xml'
            if (-not (Test-Path -LiteralPath $manifestPath)) { continue }
            [xml]$manifest = [IO.File]::ReadAllText($manifestPath)
            $application = @($manifest.Package.Applications.Application | Where-Object { $_.Id -eq $appKey }) | Select-Object -First 1
            if (-not $application) { continue }
            $visual = $application.SelectSingleNode("*[local-name()='VisualElements']")
            $logo = ''
            foreach ($attribute in 'Square44x44Logo', 'Square150x150Logo', 'Square71x71Logo') {
                if ($visual -and $visual.GetAttribute($attribute)) { $logo = $visual.GetAttribute($attribute); break }
            }
            $exe = ''
            if ($application.Executable) { $exe = Join-Path $package.InstallLocation $application.Executable }
            $logoPath = ''
            if ($logo) { $logoPath = Join-Path $package.InstallLocation $logo }
            $kind = 'store'
            if ($package.InstallLocation -match '(?i)\\XboxGames\\' -or (Test-Path -LiteralPath (Join-Path $package.InstallLocation 'MicrosoftGame.config'))) { $kind = 'game' }
            Add-Entry -Name $name -Exe $exe -Source 'Store' -Key ('appx:' + $id.ToLowerInvariant()) -Kind $kind -AppId $id `
                      -Publisher (([string]$package.Publisher -replace '^CN=("?)([^",]+).*$', '$2').Trim()) -Version ([string]$package.Version) -Logo $logoPath
        } catch { }
    }
} catch { $warnings.Add('Store: ' + $_.Exception.Message) }

# ---------------------------------------------------------------- Accesos: menú Inicio, escritorio y barra
$shortcutDirs = @(
    @{ Path=(Join-Path $env:APPDATA 'Microsoft\Internet Explorer\Quick Launch\User Pinned\TaskBar'); Source='Taskbar' },
    @{ Path=(Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs'); Source='StartMenu-User' },
    @{ Path=(Join-Path $env:ProgramData 'Microsoft\Windows\Start Menu\Programs'); Source='StartMenu-Common' },
    @{ Path=[Environment]::GetFolderPath('Desktop'); Source='Desktop' },
    @{ Path=(Join-Path $env:PUBLIC 'Desktop'); Source='Desktop' }
)
$advertisedExeMap = @{
    'Craft Anything' = 'craft-anything.exe'
    'DisplayWidget Center' = 'DisplayWidgetCenter.exe'
    'FigCraft' = 'figcraft.exe'
    'PhotoCraft' = 'photocraft.exe'
}
foreach ($dir in $shortcutDirs) {
    try {
        if (-not $dir.Path -or -not (Test-Path -LiteralPath $dir.Path)) { continue }
        $recurse = $dir.Source -ne 'Desktop'
        $files = Get-ChildItem -LiteralPath $dir.Path -File -Recurse:$recurse -ErrorAction SilentlyContinue |
                 Where-Object { $_.Extension -in '.lnk', '.url' }
        foreach ($file in $files) {
            try {
                if ($file.FullName -match '(?i)\\Start Menu\\Programs\\Startup\\') { continue }
                if ($file.Extension -eq '.url') {
                    $url = Read-UrlFile $file.FullName
                    $address = [string]$url['url']
                    $icon = [string]$url['iconfile']
                    $index = 0; [void][int]::TryParse([string]$url['iconindex'], [ref]$index)
                    if ($address -match '^steam://rungameid/(\d+)') {
                        $appid = $Matches[1]
                        Add-Entry -Name $file.BaseName -Exe ([string]$steamExeByApp[$appid]) -Source $dir.Source -Shortcut $file.FullName `
                                  -Key ('steam:' + $appid) -Kind 'game' -AppId ('steam:' + $appid) -Icon $icon -IconIndex $index -Publisher 'Steam'
                    } elseif ($address -match '^com\.epicgames\.launcher://apps/([^?]+)') {
                        $parts = [Uri]::UnescapeDataString($Matches[1]) -split ':'
                        $appName = $parts[-1]
                        Add-Entry -Name $file.BaseName -Exe ([string]$epicExeByApp[$appName]) -Source $dir.Source -Shortcut $file.FullName `
                                  -Key ('epic:' + $appName) -Kind 'game' -AppId ('epic:' + $appName) -Icon $icon -IconIndex $index -Publisher 'Epic Games'
                    } elseif ($icon -and $address -notmatch '^(?i)https?:') {
                        Add-Entry -Name $file.BaseName -Source $dir.Source -Shortcut $file.FullName -Key ('url:' + $address.ToLowerInvariant()) `
                                  -AppId $address -Icon $icon -IconIndex $index
                    }
                    continue
                }
                $shortcut = $shell.CreateShortcut($file.FullName)
                if ($advertisedExeMap.ContainsKey($file.BaseName) -and $shortcut.WorkingDirectory) {
                    Add-Entry -Name $file.BaseName -Exe (Join-Path $shortcut.WorkingDirectory $advertisedExeMap[$file.BaseName]) -Source $dir.Source -Shortcut $file.FullName
                    continue
                }
                $target = [string]$shortcut.TargetPath
                $appsFolder = [regex]::Match([string]$shortcut.Arguments, '(?i)shell:AppsFolder\\([^\s"]+)')
                $launcher = [regex]::Match([string]$shortcut.Arguments, '--open-app\s+"?([\w.\-]+![\w.\-]+)')
                if ($launcher.Success) { $appsFolder = $launcher }
                if ($appsFolder.Success -and ($launcher.Success -or [IO.Path]::GetFileName($target) -ieq 'explorer.exe')) {
                    $storeId = $appsFolder.Groups[1].Value
                    Add-Entry -Name $file.BaseName -Source $dir.Source -Shortcut $file.FullName -Key ('appx:' + $storeId.ToLowerInvariant()) -AppId $storeId -Kind 'store'
                    continue
                }
                if (-not $target -and (Is-ExplorerLink $file.FullName)) { $target = $explorerExe }
                Add-Entry -Name $file.BaseName -Exe $target -Source $dir.Source -Shortcut $file.FullName
            } catch { }
        }
    } catch { $warnings.Add($dir.Source + ': ' + $_.Exception.Message) }
}

# ---------------------------------------------------------------- Programas instalados (registro)
$uninstallRoots = @(
    'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*'
)
foreach ($rootPath in $uninstallRoots) {
    try {
        foreach ($item in @(Get-ItemProperty -Path $rootPath -ErrorAction SilentlyContinue)) {
            try {
                if ($item.SystemComponent -eq 1 -or $item.ParentKeyName -or -not $item.DisplayName) { continue }
                $name = [string]$item.DisplayName
                if ($name -match $junkName) { continue }
                $kind = 'app'
                if ($item.PSChildName -match '^Steam App (\d+)$') { continue }  # ya están por la biblioteca de Steam
                $icon = Clean-Path ([string]$item.DisplayIcon)
                $index = 0
                $match = [regex]::Match($icon, '^"?(.*?\.(?:exe|ico))"?(?:,\s*(-?\d+))?$', [Text.RegularExpressions.RegexOptions]::IgnoreCase)
                $exe = ''; $iconFile = ''
                if ($match.Success) {
                    if ($match.Groups[2].Success) { $index = [int]$match.Groups[2].Value }
                    if ($match.Groups[1].Value -match '(?i)\.exe$') { $exe = $match.Groups[1].Value } else { $iconFile = $match.Groups[1].Value }
                }
                if ((-not $exe -or $exe -match $junkExeAny -or [IO.Path]::GetFileName($exe) -match $junkExe) -and $item.InstallLocation) {
                    $exe = Find-MainExe (Clean-Path ([string]$item.InstallLocation)) $name -NamedOnly
                }
                if ($exe -and -not (Test-GuiExe $exe)) { continue }
                if (-not $exe) { continue }
                Add-Entry -Name $name -Exe $exe -Source 'Registry' -Publisher ([string]$item.Publisher) -Version ([string]$item.DisplayVersion) -Icon $iconFile -IconIndex $index
            } catch { }
        }
    } catch { $warnings.Add('Registry: ' + $_.Exception.Message) }
}

# ---------------------------------------------------------------- Unir duplicados
# Una misma app puede llegar por varias fuentes: se une por clave (Store/Steam/Epic) o por .exe.
$exeKey = @{}
foreach ($entry in $entries) {
    if ($entry.Exe -and $entry.Key -notlike 'exe:*') { $exeKey[$entry.Exe.ToLowerInvariant()] = $entry.Key }
}
foreach ($entry in $entries) {
    if ($entry.Key -like 'exe:*' -and $exeKey.ContainsKey($entry.Exe.ToLowerInvariant())) { $entry.Key = $exeKey[$entry.Exe.ToLowerInvariant()] }
}
$rank = @{ 'Taskbar' = 0; 'StartApps' = 1; 'Store' = 1; 'StartMenu-User' = 2; 'StartMenu-Common' = 2; 'Desktop' = 3; 'Steam' = 4; 'Epic' = 4; 'GOG' = 4; 'Ubisoft' = 4; 'Registry' = 5 }
function Rank($entry) { if ($rank.ContainsKey($entry.Source)) { return $rank[$entry.Source] } return 6 }

function Save-Png([System.Drawing.Image]$Image, [string]$Path) {
    $size = 256
    $bitmap = New-Object System.Drawing.Bitmap $size, $size
    $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
    $graphics.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $graphics.Clear([System.Drawing.Color]::Transparent)
    $scale = [Math]::Min($size / $Image.Width, $size / $Image.Height)
    $w = [int]($Image.Width * $scale); $h = [int]($Image.Height * $scale)
    $graphics.DrawImage($Image, [int](($size - $w) / 2), [int](($size - $h) / 2), $w, $h)
    $graphics.Dispose()
    $bitmap.Save($Path, [Drawing.Imaging.ImageFormat]::Png)
    $bitmap.Dispose()
}

function Save-FileIcon([string]$File, [int]$Index, [string]$Png) {
    if (-not $File -or -not (Test-Path -LiteralPath $File -PathType Leaf)) { return $false }
    if ($File -match '(?i)\.(png|jpg|jpeg)$') {
        $image = [System.Drawing.Image]::FromFile($File)
        try { Save-Png $image $Png } finally { $image.Dispose() }
        return $true
    }
    $handles = New-Object 'System.IntPtr[]' 1
    $ids = New-Object 'System.UInt32[]' 1
    $count = [InstalledIconNative]::PrivateExtractIcons($File, $Index, 256, 256, $handles, $ids, 1, 0)
    if ($count -lt 1 -or $handles[0] -eq [IntPtr]::Zero) { return $false }
    try {
        $icon = [Drawing.Icon]::FromHandle($handles[0])
        $bitmap = $icon.ToBitmap()
        $bitmap.Save($Png, [Drawing.Imaging.ImageFormat]::Png)
        $bitmap.Dispose()
        $icon.Dispose()
    } finally {
        [void][InstalledIconNative]::DestroyIcon($handles[0])
    }
    return $true
}

function Find-StoreLogo([string]$Logo) {
    # Los logos de la Store tienen variantes: targetsize-256_altform-unplated (sin placa) es la mejor.
    if (-not $Logo) { return '' }
    $folder = Split-Path -Parent $Logo
    $base = [IO.Path]::GetFileNameWithoutExtension($Logo)
    if (-not (Test-Path -LiteralPath $folder)) { return '' }
    $best = ''; $bestScore = -1
    foreach ($file in Get-ChildItem -LiteralPath $folder -Filter ($base + '*.png') -File -ErrorAction SilentlyContinue) {
        $score = 0
        $size = [regex]::Match($file.Name, 'targetsize-(\d+)')
        if ($size.Success) { $score = [int]$size.Groups[1].Value } else {
            $scale = [regex]::Match($file.Name, 'scale-(\d+)')
            if ($scale.Success) { $score = [int]$scale.Groups[1].Value / 100 * 44 } else { $score = 44 }
        }
        if ($file.Name -match 'altform-unplated') { $score += 1000 }
        if ($file.Name -match 'contrast-') { $score -= 2000 }
        if ($file.Name -match 'altform-lightunplated') { $score -= 500 }
        if ($score -gt $bestScore) { $bestScore = $score; $best = $file.FullName }
    }
    if ($best) { return $best }
    if (Test-Path -LiteralPath $Logo) { return $Logo }
    return ''
}

$launchNames = @{}
foreach ($entry in $entries) { if ($entry.Source -ne 'Registry') { $launchNames[$entry.Name.ToLowerInvariant()] = $entry.Key } }
foreach ($entry in $entries) {
    if ($entry.Source -eq 'Registry' -and $launchNames.ContainsKey($entry.Name.ToLowerInvariant())) { $entry.Key = $launchNames[$entry.Name.ToLowerInvariant()] }
}
$groups = $entries | Group-Object Key
$apps = New-Object System.Collections.Generic.List[object]
$ordered = $groups | ForEach-Object {
    $members = @($_.Group | Sort-Object @{Expression={Rank $_}}, @{Expression={$_.Name.Length}})
    [PSCustomObject]@{ Best = $members[0]; Members = $members }
} | Sort-Object { $_.Best.Name }
$index = 0
foreach ($group in $ordered) {
    $best = $group.Best
    $members = $group.Members
    $index++
    $safe = ($best.Name -replace '[^A-Za-z0-9._-]+','-').Trim('-')
    if ([string]::IsNullOrWhiteSpace($safe)) { $safe = 'App' }
    $id = ('{0:D3}-{1}' -f $index, $safe)
    $png = Join-Path $originalDir ($id + '.png')
    $exe = ($members | Where-Object Exe | Select-Object -First 1).Exe
    $status = 'NO_ICON'
    $tries = New-Object System.Collections.Generic.List[object]
    $logo = ($members | Where-Object Logo | Select-Object -First 1).Logo
    if ($logo) { $tries.Add(@((Find-StoreLogo $logo), 0)) }
    foreach ($member in ($members | Where-Object Icon)) { $tries.Add(@($member.Icon, $member.IconIndex)) }
    if ($exe) { $tries.Add(@($exe, 0)) }
    foreach ($try in $tries) {
        try { if (Save-FileIcon $try[0] $try[1] $png) { $status = 'OK'; break } } catch { }
    }
    if ($status -ne 'OK') { $png = '' }
    $kinds = @($members.Kind | Where-Object { $_ -ne 'app' })
    $kind = 'app'
    if ($kinds.Count -gt 0) { $kind = $kinds[0] }
    # Tipos explícitos (string y string[]): ConvertTo-Json de PowerShell 5.1 falla con algunos objetos.
    $record = New-Object 'System.Collections.Generic.Dictionary[string,object]'
    $record['Id'] = [string]$id
    $record['Name'] = [string]$best.Name
    $record['Exe'] = [string]$exe
    $record['Kind'] = [string]$kind
    $record['AppId'] = [string](($members | Where-Object AppId | Select-Object -First 1).AppId)
    $record['Publisher'] = [string](($members | Where-Object Publisher | Select-Object -First 1).Publisher)
    $record['Version'] = [string](($members | Where-Object Version | Select-Object -First 1).Version)
    $record['Sources'] = [string[]]@($members | ForEach-Object { [string]$_.Source } | Sort-Object -Unique)
    $record['Shortcuts'] = [string[]]@($members | ForEach-Object { [string]$_.Shortcut } | Where-Object { $_ } | Sort-Object -Unique)
    $record['OriginalPng'] = [string]$png
    $record['IconStatus'] = [string]$status
    $apps.Add($record)
}
Add-Type -AssemblyName System.Web.Extensions
$serializer = New-Object System.Web.Script.Serialization.JavaScriptSerializer
$serializer.MaxJsonLength = [int]::MaxValue
[IO.File]::WriteAllText((Join-Path $OutRoot 'inventory.json'), $serializer.Serialize($apps.ToArray()), (New-Object System.Text.UTF8Encoding $false))
Write-Host "INSTALLED_APPS=$($apps.Count)"
Write-Host "GAMES=$(@($apps | Where-Object { $_['Kind'] -eq 'game' }).Count)"
Write-Host "STORE=$(@($apps | Where-Object { $_['Kind'] -eq 'store' }).Count)"
Write-Host "ICONS_EXTRACTED=$(@($apps | Where-Object { $_['IconStatus'] -eq 'OK' }).Count)"
Write-Host "NO_ICON=$(@($apps | Where-Object { $_['IconStatus'] -ne 'OK' }).Count)"
foreach ($warning in $warnings) { Write-Host "WARNING=$warning" }

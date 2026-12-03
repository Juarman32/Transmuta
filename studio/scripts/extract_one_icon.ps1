param(
    [Parameter(Mandatory=$true)][string]$Exe,
    [Parameter(Mandatory=$true)][string]$Png
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class WatcherIconExtract {
    [DllImport("User32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    public static extern uint PrivateExtractIcons(string file, int index, int cx, int cy, IntPtr[] icons, uint[] ids, uint count, uint flags);
    [DllImport("User32.dll", SetLastError=true)]
    public static extern bool DestroyIcon(IntPtr icon);
}
'@
$handles = New-Object 'System.IntPtr[]' 1
$ids = New-Object 'System.UInt32[]' 1
$count = [WatcherIconExtract]::PrivateExtractIcons($Exe,0,256,256,$handles,$ids,1,0)
if ($count -lt 1 -or $handles[0] -eq [IntPtr]::Zero) { exit 2 }
try {
    $icon = [Drawing.Icon]::FromHandle($handles[0])
    $bitmap = $icon.ToBitmap()
    $bitmap.Save($Png,[Drawing.Imaging.ImageFormat]::Png)
    $bitmap.Dispose()
    $icon.Dispose()
} finally {
    [void][WatcherIconExtract]::DestroyIcon($handles[0])
}
Write-Host 'EXTRACT_OK=1'

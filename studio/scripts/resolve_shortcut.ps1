param([Parameter(Mandatory=$true)][string]$Link)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$shell = New-Object -ComObject WScript.Shell
$s = $shell.CreateShortcut($Link)
[PSCustomObject]@{
    Name = [IO.Path]::GetFileNameWithoutExtension($Link)
    Link = $Link
    Target = [string]$s.TargetPath
    Arguments = [string]$s.Arguments
    IconLocation = [string]$s.IconLocation
    WorkingDirectory = [string]$s.WorkingDirectory
    Description = [string]$s.Description
} | ConvertTo-Json -Depth 2

param(
    [Parameter(Mandatory=$true)][string]$Link,
    [Parameter(Mandatory=$true)][string]$Target,
    [Parameter(Mandatory=$true)][string]$Arguments,
    [Parameter(Mandatory=$true)][string]$Icon,
    [Parameter(Mandatory=$true)][string]$PinId,
    [Parameter(Mandatory=$false)][string]$Description = ''
)
# Crea un acceso normal que abre una app de la Microsoft Store a través de Transmuta
# (Transmuta.exe --open-app <id>), con el icono de Transmuta. No usa explorer.exe shell:AppsFolder:
# Windows 11 reconoce ese acceso como la app de la Store y ancla el paquete en su lugar.
# Lleva el AppUserModelID de la app ($PinId): así la ventana de la app abierta se agrupa bajo este
# anclaje, con su icono, en lugar de salir como un botón aparte.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
if (-not (Test-Path -LiteralPath $Icon -PathType Leaf)) { throw "Falta el icono $Icon" }
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Link) | Out-Null

$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($Link)
$shortcut.TargetPath = $Target
$shortcut.Arguments = $Arguments
$shortcut.WorkingDirectory = Split-Path -Parent $Target
$shortcut.IconLocation = $Icon + ',0'
if ($Description) { $shortcut.Description = $Description }
$shortcut.Save()

Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
namespace TransmutaPin {
    [StructLayout(LayoutKind.Sequential, Pack = 4)]
    public struct PropertyKey { public Guid FormatId; public uint PropertyId; }

    [StructLayout(LayoutKind.Explicit, Size = 24)]
    public struct PropVariant {
        [FieldOffset(0)] public ushort Type;
        [FieldOffset(8)] public IntPtr Pointer;
    }

    [ComImport, Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    public interface IPropertyStore {
        void GetCount(out uint count);
        void GetAt(uint index, out PropertyKey key);
        void GetValue(ref PropertyKey key, out PropVariant value);
        void SetValue(ref PropertyKey key, ref PropVariant value);
        void Commit();
    }

    [ComImport, Guid("0000010b-0000-0000-C000-000000000046"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    public interface IPersistFile {
        void GetClassID(out Guid classId);
        [PreserveSig] int IsDirty();
        void Load([MarshalAs(UnmanagedType.LPWStr)] string file, uint mode);
        void Save([MarshalAs(UnmanagedType.LPWStr)] string file, [MarshalAs(UnmanagedType.Bool)] bool remember);
        void SaveCompleted([MarshalAs(UnmanagedType.LPWStr)] string file);
        void GetCurFile([MarshalAs(UnmanagedType.LPWStr)] out string file);
    }

    [ComImport, Guid("00021401-0000-0000-C000-000000000046")]
    public class ShellLink { }

    public static class Tool {
        public static void SetAppId(string path, string appId) {
            object link = new ShellLink();
            IPersistFile file = (IPersistFile)link;
            file.Load(path, 2);  // STGM_READWRITE
            IPropertyStore store = (IPropertyStore)link;
            PropertyKey key = new PropertyKey { FormatId = new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"), PropertyId = 5 };
            PropVariant value = new PropVariant { Type = 31 };  // VT_LPWSTR
            value.Pointer = Marshal.StringToCoTaskMemUni(appId);
            try {
                store.SetValue(ref key, ref value);
                store.Commit();
                file.Save(path, true);
            } finally {
                Marshal.FreeCoTaskMem(value.Pointer);
                Marshal.ReleaseComObject(link);
            }
        }
    }
}
'@
[TransmutaPin.Tool]::SetAppId($Link, $PinId)

# Comprobación: el acceso abre la app y lleva su identificador
$check = $shell.CreateShortcut($Link)
$folder = (New-Object -ComObject Shell.Application).Namespace((Split-Path -Parent $Link))
$stored = $folder.ParseName((Split-Path -Leaf $Link)).ExtendedProperty('System.AppUserModel.ID')
if ($check.TargetPath -ne $Target -or $check.Arguments -ne $Arguments) { throw 'El destino del acceso no es el esperado' }
if ($stored -ne $PinId) { throw "No se pudo guardar el identificador del acceso (leido: '$stored')" }
Write-Host "STORE_PIN_OK=$Link"

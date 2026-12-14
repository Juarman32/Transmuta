"""Build de publicación de Transmuta: limpio (sin datos de ningún usuario) y autocontenido.

Genera en la carpeta de salida (por defecto D:\\Transmuta):
    Transmuta-<v>-Setup.exe      instalador por usuario (sin administrador), con desinstalador
    Transmuta-<v>-Portable.zip   carpeta portable comprimida
    Portable\\Transmuta\\         la misma carpeta portable, lista para usar
    Transmuta-<v>.exe            ejecutable único (onefile)
    LEEME.txt, SHA256SUMS.txt
    GitHub\\Transmuta\\           el código listo para publicar (README en español, inglés y chino)

Uso:  python build_release.py [carpeta_salida]
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import zipfile

STUDIO = Path(__file__).resolve().parent
WORK = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "Transmuta-build" / "release"
VERSION = re.search(r'^VERSION = "([^"]+)"', (STUDIO / "app.py").read_text(encoding="utf-8"), re.M).group(1)
ICON = STUDIO / "assets" / "studio.ico"
DATA_DIRS = ("styles", "scripts", "assets", "palettes")  # nunca data/, originals/ ni icons/ (catálogo personal)


def run(command: list) -> None:
    print(">>", " ".join(str(part) for part in command[:6]), "...", flush=True)
    result = subprocess.run([str(part) for part in command])
    if result.returncode != 0:
        raise SystemExit(f"FALLO: {command[:6]}")


def pe_subsystem(path: Path) -> int:
    data = path.read_bytes()[:4096]
    offset = struct.unpack_from("<I", data, 0x3C)[0]
    return struct.unpack_from("<H", data, offset + 24 + 68)[0]


def version_file(description: str, original: str) -> Path:
    """Recurso de versión del .exe (empresa, producto, versión…). Un ejecutable sin él es una de las
    señales que los antivirus puntúan como sospechosas."""
    from datetime import date

    numbers = [int(part) for part in re.findall(r"\d+", VERSION)[:4]]
    numbers += [0] * (4 - len(numbers))
    text = f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={tuple(numbers)}, prodvers={tuple(numbers)}, mask=0x3f, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', 'Juarman'),
      StringStruct('FileDescription', {description!r}),
      StringStruct('FileVersion', {VERSION!r}),
      StringStruct('InternalName', 'Transmuta'),
      StringStruct('LegalCopyright', 'Copyright (c) {date.today().year} Juarman'),
      StringStruct('OriginalFilename', {original!r}),
      StringStruct('ProductName', 'Transmuta'),
      StringStruct('ProductVersion', {VERSION!r}),
      StringStruct('Comments', 'https://github.com/Juarman32/Transmuta')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""
    path = WORK / f"version-{original}.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def pyinstaller(name: str, script: Path, mode: str, dist: Path, extra: list | None = None, data_dirs=DATA_DIRS,
                description: str = "Transmuta", original: str = "Transmuta.exe") -> None:
    # --noupx: un ejecutable comprimido con UPX se parece a uno empaquetado para ocultarse.
    command = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", f"--{mode}", "--noupx",
               "--version-file", version_file(description, original),
               "--name", name, "--icon", ICON, "--paths", STUDIO,
               "--exclude-module", "scipy", "--exclude-module", "matplotlib",
               "--distpath", dist, "--workpath", WORK / f"build-{name}-{mode}", "--specpath", WORK / "spec"]
    for folder in data_dirs:
        command += ["--add-data", f"{STUDIO / folder};{folder}"]
    command += (extra or []) + [script]
    run(command)


def zip_folder(folder: Path, archive: Path, root_name: str) -> None:
    archive.parent.mkdir(parents=True, exist_ok=True)
    if archive.exists():
        archive.unlink()
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as handle:
        for path in sorted(folder.rglob("*")):
            if path.is_file():
                handle.write(path, Path(root_name) / path.relative_to(folder))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


LEEME = """TRANSMUTA {version}
==================
Español · English (abajo / below) · 简体中文（见下方）

Transmuta convierte los iconos anclados en la barra de tareas de Windows en un
pack coherente: Mono, Retro 95, Synthwave, Dot Matrix, Tela, Línea, Sweet y
Metro, recoloreables con los temas de Omnia y Odysseus. En español, inglés y
chino (Opciones > Idioma; por defecto, el de Windows).

Windows 10/11 de 64 bits. No necesita Python ni nada instalado.

ELIGE UNA FORMA DE USARLO
-------------------------
1. Transmuta-{version}-Setup.exe  (recomendado)
   Instala para tu usuario, sin permisos de administrador, en
   %LOCALAPPDATA%\\Programs\\Transmuta. Crea acceso en el menú Inicio (y en el
   escritorio si quieres), puede iniciar el watcher con Windows y aparece en
   Configuración > Aplicaciones para desinstalarlo. Tus ajustes van a
   %LOCALAPPDATA%\\Transmuta.

2. Portable  (Transmuta-{version}-Portable.zip o la carpeta Portable\\Transmuta)
   Descomprime donde quieras (también un USB) y abre Transmuta.exe. Todo, incluidos
   tus ajustes, se guarda en la carpeta data\\ junto al programa. Para quitarlo
   basta con borrar la carpeta (antes, en la app, "Restaurar icono original" si
   quieres recuperar los iconos de tus anclajes).

3. Transmuta-{version}.exe  (ejecutable único)
   Un solo archivo, sin instalar. Tarda un poco más en abrir porque se
   descomprime al arrancar. Guarda los ajustes en %LOCALAPPDATA%\\Transmuta.

PRIMERA VEZ
-----------
Al abrirse por primera vez busca las aplicaciones instaladas en tu equipo (puede
tardar un minuto). Después elige un pack, una variante y, si quieres, un tema, y
pulsa "Aplicar a la barra" o "Usar … en todos". Antes de cambiar un acceso
siempre se guarda una copia para poder restaurarlo. El idioma, el inicio con
Windows, la bandeja y los avisos están en el engranaje "Opciones" (Ctrl+,).

AVISO DE WINDOWS
----------------
Los ejecutables no están firmados digitalmente, así que SmartScreen puede
mostrar "Windows protegió su PC". Pulsa "Más información" > "Ejecutar de todas
formas". Puedes comprobar los archivos con SHA256SUMS.txt.


ENGLISH
=======
Transmuta turns the apps pinned to your Windows taskbar into one consistent
icon pack. 64-bit Windows 10/11; nothing else to install.

- Transmuta-{version}-Setup.exe (recommended): installs for your user only, no
  administrator rights, in %LOCALAPPDATA%\\Programs\\Transmuta. Uninstall from
  Settings > Apps. Your settings are kept in %LOCALAPPDATA%\\Transmuta.
- Portable (zip or the Portable\\Transmuta folder): unzip anywhere and open
  Transmuta.exe. Everything is kept in data\\ next to it; delete the folder to
  remove it ("Restore original icon" first if you want your icons back).
- Transmuta-{version}.exe: a single file, nothing to install.

On first run it scans your installed apps (about a minute). Language, start
with Windows, tray icon and notifications are under the "Options" gear (Ctrl+,).
The executables aren't signed: if SmartScreen appears, click "More info" >
"Run anyway". Check the files against SHA256SUMS.txt.


简体中文
========
Transmuta 可以把固定在 Windows 任务栏上的应用图标统一成一套风格一致的图标包。
适用于 64 位 Windows 10/11，无需安装其他任何东西。

- Transmuta-{version}-Setup.exe（推荐）：仅为当前用户安装到
  %LOCALAPPDATA%\\Programs\\Transmuta，无需管理员权限，可在“设置 > 应用”中卸载。
  设置保存在 %LOCALAPPDATA%\\Transmuta。
- 便携版（zip 或 Portable\\Transmuta 文件夹）：解压到任意位置后打开 Transmuta.exe。
  所有数据都保存在旁边的 data\\ 中；删除文件夹即可移除（如需恢复图标，请先使用“恢复原始图标”）。
- Transmuta-{version}.exe：单个文件，无需安装。

首次运行时会扫描已安装的应用（约一分钟）。语言、随 Windows 启动、托盘图标和通知
都在“选项”齿轮中（Ctrl+,）。可执行文件没有数字签名：如果出现 SmartScreen，
请点击“更多信息”>“仍要运行”。可用 SHA256SUMS.txt 校验文件。


Autor / Author / 作者: Juarman · con / with / 协作：Claude (Anthropic)
"""


SOURCE_FILES = ("styles/*.json", "palettes/*.json", "scripts/*.ps1", "assets/*", "setup/*.iss")
SOURCE_SKIP = {"build.py"}  # build de desarrollo con rutas de este equipo


# En un repositorio git (ya publicado) estos archivos son del autor: no se pisan.
OWNED_BY_AUTHOR = {"README.md", "README.en.md", "README.zh-CN.md", "LICENSE"}


def _source_files() -> list[tuple[Path, Path]]:
    """(origen, ruta relativa en el repositorio) de todo lo que se publica."""
    repo = STUDIO.parent / "repo"
    files = [(path, path.relative_to(repo)) for path in sorted(repo.rglob("*"))
             if path.is_file() and "__pycache__" not in path.parts]
    for path in sorted(STUDIO.glob("*.py")):
        if path.name not in SOURCE_SKIP:
            files.append((path, Path("studio") / path.name))
    for pattern in SOURCE_FILES:
        for path in sorted(STUDIO.glob(pattern)):
            files.append((path, Path("studio") / path.relative_to(STUDIO)))
    return files


def _bump_badge(readme: Path) -> bool:
    """Solo cambia el número de versión de la insignia del README; el resto es del autor."""
    text = readme.read_text(encoding="utf-8")
    updated = re.sub(r"(img\.shields\.io/badge/[^)\s]*?-)\d+\.\d+\.\d+(-[0-9a-fA-F]{6})", rf"\g<1>{VERSION}\g<2>", text)
    if updated != text:
        readme.write_text(updated, encoding="utf-8")
        return True
    return False


def export_source(target: Path) -> None:
    """Carpeta lista para subir a GitHub: README en tres idiomas, código y recursos, sin datos personales.

    Si la carpeta ya es un repositorio git, se actualiza en su sitio: no se toca .git ni lo que haya
    añadido el autor, README/LICENSE no se sobrescriben y solo se quitan los .py/.ps1 de studio/ que
    el programa ya no usa."""
    repo = STUDIO.parent / "repo"
    if not (repo / "README.md").is_file():
        print("AVISO: no hay carpeta repo con el README; no se exporta el código", flush=True)
        return
    in_git = (target / ".git").exists()
    if target.exists() and not in_git:
        if not (target / "README.md").is_file() or not (target / "studio" / "app.py").is_file():
            raise SystemExit(f"{target} existe y no es una exportación de Transmuta: no se toca")
        shutil.rmtree(target)
    changed = []
    for source, relative in _source_files():
        destination = target / relative
        if in_git and relative.as_posix() in OWNED_BY_AUTHOR and destination.exists():
            if relative.name.startswith("README") and _bump_badge(destination):
                changed.append(relative.as_posix() + " (versión)")
            continue
        if destination.is_file() and destination.read_bytes() == source.read_bytes():
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        changed.append(relative.as_posix())
    if in_git:
        # Archivos que ya no forman parte del programa (p. ej. scripts de PowerShell sustituidos):
        # solo dentro de studio/ y solo .py y .ps1, para no tocar nada que haya añadido el autor.
        published = {relative.as_posix() for _source, relative in _source_files()}
        for stale in sorted(list((target / "studio").glob("*.py")) + list((target / "studio" / "scripts").glob("*.ps1"))):
            relative = stale.relative_to(target).as_posix()
            if relative not in published:
                stale.unlink()
                changed.append(relative + " (borrado)")
    personal = [p for p in target.rglob("*") if ".git" not in p.parts and (p.name in ("inventory.json", "config.json", "INFORME.json")
                or p.parent.name in ("originals", "icons", "data"))]
    if personal:
        raise SystemExit(f"La exportación del código contiene datos personales: {personal[:5]}")
    mode = "repositorio git actualizado en su sitio" if in_git else "listo para GitHub"
    print(f"OK {target}  ({mode}; {len(changed)} archivos cambiados)", flush=True)
    if in_git:
        for name in changed:
            print(f"   cambiado: {name}", flush=True)


# ---------------------------------------------------------------------- Inno Setup
ISCC_CANDIDATES = [
    Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 7" / "ISCC.exe",
    Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe",
    Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Inno Setup 7" / "ISCC.exe",
    Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Inno Setup 6" / "ISCC.exe",
    Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Inno Setup 7" / "ISCC.exe",
    Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Inno Setup 6" / "ISCC.exe",
]
# Inno Setup 6: traducción no oficial (rama is6). A partir de Inno Setup 7 ya viene incluida.
CHINESE_ISL_URLS = (
    "https://raw.githubusercontent.com/jrsoftware/issrc/is6/Files/Languages/Unofficial/ChineseSimplified.isl",
    "https://raw.githubusercontent.com/jrsoftware/issrc/main/Files/Languages/ChineseSimplified.isl",
)


def find_iscc() -> Path | None:
    """Compilador de Inno Setup (variable TRANSMUTA_ISCC, PATH o carpetas de instalación habituales)."""
    explicit = os.environ.get("TRANSMUTA_ISCC")
    if explicit and Path(explicit).is_file():
        return Path(explicit)
    found = shutil.which("ISCC") or shutil.which("iscc")
    if found:
        return Path(found)
    try:
        import winreg

        for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            for name in ("Inno Setup 7_is1", "Inno Setup 6_is1"):
                for view in (0, getattr(winreg, "KEY_WOW64_32KEY", 0)):
                    try:
                        with winreg.OpenKey(hive, rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\{name}", 0,
                                            winreg.KEY_READ | view) as key:
                            ISCC_CANDIDATES.insert(0, Path(winreg.QueryValueEx(key, "InstallLocation")[0]) / "ISCC.exe")
                    except OSError:
                        continue
    except ImportError:
        pass
    return next((path for path in ISCC_CANDIDATES if path.is_file()), None)


def chinese_isl(iscc: Path) -> Path | None:
    """Traducción china del instalador: la de Inno Setup si la trae (versión 7); si no, la no oficial
    de su repositorio, descargada una vez. Sin ella el instalador sale en inglés y español."""
    bundled = iscc.parent / "Languages" / "ChineseSimplified.isl"
    if bundled.is_file():
        return bundled
    cache = WORK.parent / "ChineseSimplified.isl"
    if cache.is_file():
        return cache
    import urllib.request

    problems = []
    for url in CHINESE_ISL_URLS:
        try:
            with urllib.request.urlopen(url, timeout=30) as response:
                data = response.read()
            if b"[LangOptions]" not in data:
                raise ValueError("no parece un archivo de idioma de Inno Setup")
            cache.write_bytes(data)
            return cache
        except Exception as exc:  # noqa: BLE001
            problems.append(str(exc))
    print(f"AVISO: sin traducción china del instalador ({'; '.join(problems)})", flush=True)
    return None


def inno_setup(iscc: Path, onedir: Path, test: bool = False) -> Path:
    output = WORK / "inno"
    command = [iscc, "/Q", f"/DAppVersion={VERSION}", f"/DSourceDir={onedir}", f"/DOutputDir={output}", f"/DIconFile={ICON}"]
    chinese = chinese_isl(iscc)
    if chinese:
        command.append(f"/DChineseIsl={chinese}")
    if test:
        command.append("/DTest")
    run(command + [STUDIO / "setup" / "Transmuta.iss"])
    return output / ("Transmuta-Setup-prueba.exe" if test else "Transmuta-Setup.exe")


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"D:\Transmuta")
    print(f"Transmuta {VERSION} -> {out}", flush=True)
    shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir(parents=True, exist_ok=True)

    # 1. Carpeta (base del portable y del instalador)
    pyinstaller("Transmuta", STUDIO / "app.py", "onedir", WORK / "onedir")
    onedir = WORK / "onedir" / "Transmuta"
    leaks = [p for p in onedir.rglob("*") if p.name in ("inventory.json", "INFORME.json", "config.json")
             or p.parent.name in ("originals", "icons")]
    if leaks:
        raise SystemExit(f"El build contiene datos personales: {leaks[:5]}")
    # 2. Ejecutable único
    pyinstaller("Transmuta", STUDIO / "app.py", "onefile", WORK / "onefile")
    # 3. Instalador: Inno Setup (estándar, el que menos sospechas despierta en los antivirus). Sin él,
    #    el instalador propio de antes (un exe de PyInstaller con la carpeta dentro).
    iscc = find_iscc()
    if iscc:
        print(f"Inno Setup: {iscc}", flush=True)
        setup_built = inno_setup(iscc, onedir)
        test_setup = inno_setup(iscc, onedir, test=True)
        print(f"SETUP_PRUEBA={test_setup}", flush=True)
    else:
        print("AVISO: no se encontró Inno Setup; se usa el instalador propio", flush=True)
        payload = WORK / "payload.zip"
        zip_folder(onedir, payload, "Transmuta")
        info = WORK / "payload_info.json"
        info.write_text(json.dumps({"version": VERSION}), encoding="utf-8")
        pyinstaller("Transmuta-Setup", STUDIO / "installer.py", "onefile", WORK / "setup",
                    extra=["--add-data", f"{payload};.", "--add-data", f"{info};.",
                           "--exclude-module", "PIL", "--exclude-module", "numpy"],
                    data_dirs=("assets",), description="Instalador de Transmuta", original="Transmuta-Setup.exe")
        setup_built = WORK / "setup" / "Transmuta-Setup.exe"
    print(f"SETUP_TIPO={'inno' if iscc else 'propio'}", flush=True)

    # 4. Montaje de la carpeta de publicación
    out.mkdir(parents=True, exist_ok=True)
    setup_exe = out / f"Transmuta-{VERSION}-Setup.exe"
    single_exe = out / f"Transmuta-{VERSION}.exe"
    portable_zip = out / f"Transmuta-{VERSION}-Portable.zip"
    portable_dir = out / "Portable" / "Transmuta"
    shutil.copy2(setup_built, setup_exe)
    shutil.copy2(WORK / "onefile" / "Transmuta.exe", single_exe)
    if portable_dir.exists():
        if not (portable_dir / "Transmuta.exe").is_file():
            raise SystemExit(f"{portable_dir} existe y no es un Transmuta portable: no se toca")
        shutil.rmtree(portable_dir)
    shutil.copytree(onedir, portable_dir)
    (portable_dir / "portable.flag").write_text("Modo portable: los datos se guardan en data\\ junto a Transmuta.exe\n", encoding="utf-8")
    leeme = LEEME.format(version=VERSION)
    (portable_dir / "LEEME.txt").write_text(leeme, encoding="utf-8-sig")
    zip_folder(portable_dir, portable_zip, "Transmuta")
    (out / "LEEME.txt").write_text(leeme, encoding="utf-8-sig")
    # Versiones anteriores (solo nuestros nombres exactos): así no se publica un instalador viejo por error.
    current = {setup_exe.name, single_exe.name, portable_zip.name}
    for stale in sorted(out.glob("Transmuta-*")):
        if stale.is_file() and stale.name not in current and re.fullmatch(r"Transmuta-\d[\d.]*(-Setup\.exe|-Portable\.zip|\.exe)", stale.name):
            stale.unlink()
            print(f"Quitada version anterior: {stale.name}", flush=True)
    sums = [f"{sha256(path)}  {path.name}" for path in (setup_exe, portable_zip, single_exe)]
    (out / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8")

    for path in (setup_exe, single_exe, portable_dir / "Transmuta.exe"):
        subsystem = pe_subsystem(path)
        if subsystem != 2:
            raise SystemExit(f"{path.name}: subsistema PE {subsystem}, se esperaba GUI (2)")
        print(f"OK {path}  {path.stat().st_size // 1024} KB  PE GUI")
    print(f"OK {portable_zip}  {portable_zip.stat().st_size // 1024} KB")
    export_source(out / "GitHub" / "Transmuta")
    print(f"RELEASE_OK={out}")


if __name__ == "__main__":
    main()

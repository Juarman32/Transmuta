<div align="center">

<img src="docs/img/banner.en.svg" alt="Transmuta, alchemy for your taskbar: the letters of its name, each in a different pack, all transmute into the same pack, one after another" width="100%">

**Turns the apps pinned to your Windows taskbar into one consistent icon pack.**

![Version](https://img.shields.io/badge/version-0.6.1-f10030?style=flat-square)
![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011-0078d4?style=flat-square&logo=windows&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.12%2B-3776ab?style=flat-square&logo=python&logoColor=white)
![Languages](https://img.shields.io/badge/languages-ES%20%C2%B7%20EN%20%C2%B7%20%E4%B8%AD%E6%96%87-555555?style=flat-square)
![Made with Claude](https://img.shields.io/badge/made%20with-Claude-d97757?style=flat-square)
![License](https://img.shields.io/badge/license-MIT-3fb950?style=flat-square)

[Español](README.md) · **English** · [简体中文](README.zh-CN.md)

[Download](#download) · [How it works](#how-it-works) · [Packs](#icon-packs) · [Themes](#themes-and-palettes) · [Options](#options) · [Build](#building-from-source) · [Credits](#credits)

</div>

> [!NOTE]
> **Transmuta is vibecoded:** it was built by one person talking it through
> with [Claude](https://claude.ai) (Anthropic), reviewing and testing every
> change. Its packs take inspiration from existing icon themes, and it credits
> them in [Credits](#credits). If you see something of yours here without
> credit, open an issue and we'll fix it.

---

The Windows taskbar is a jumble of logos whose colors, shapes and styles have
nothing to do with each other. Transmuta extracts the silhouette of every
pinned app and redraws it in one style: all black and white, Windows 95 pixel
art, synthwave neon or a dot matrix.

- **8 packs, 19 variants:** Mono, Retro 95, Synthwave, Dot Matrix, Tela, Line,
  Sweet and Metro.
- **24 themes** to recolor any pack: the 10 from Omnia and the 14 from
  Odysseus, in light and dark.
- **A watcher** that applies your pack to every app you pin, on its own, and
  can follow the Windows light or dark theme.
- **Nothing is lost:** a copy of every shortcut is kept before it's changed,
  and "Restore original icon" puts it back as it was.
- **Your own styles and symbols:** a style editor with live preview, SVG or
  PNG import for any app, and packs you can export as a `.zip`.
- **Self-contained:** installer, portable or a single `.exe`. No Python and no
  administrator rights needed.
- **In Spanish, English and Chinese**, following the Windows language by
  default.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/packs-dark.png">
  <img src="docs/img/packs-light.png" alt="Transmuta's eight packs drawing the same five symbols" width="100%">
</picture>

<!--
## Screenshots

<table>
  <tr>
    <td width="50%"><img src="docs/img/captura-principal.png" alt="Main window"><br><sub><b>Main window</b></sub></td>
    <td width="50%"><img src="docs/img/captura-temas.png" alt="Themes and palettes"><br><sub><b>Themes/Palettes</b></sub></td>
  </tr>
</table>
-->

## Download

[Releases](../../releases/latest) offers three ways to use it, all for 64-bit
Windows 10/11.

| File | What it's for |
|---|---|
| `Transmuta-<version>-Setup.exe` | **Recommended.** Installs for your user only, without administrator rights, in `%LOCALAPPDATA%\Programs\Transmuta`. Adds a Start menu shortcut, can start the watcher with Windows and uninstalls from *Settings → Apps*. |
| `Transmuta-<version>-Portable.zip` | Unzip it anywhere (a USB stick works too). Settings are kept in `data\` next to the program; to remove it, just delete the folder. |
| `Transmuta-<version>.exe` | A single file, nothing to install. It opens a little slower because it unpacks itself at startup. |

> [!IMPORTANT]
> The executables aren't digitally signed, so SmartScreen may show "Windows
> protected your PC". Click **More info → Run anyway**. You can check the
> files against `SHA256SUMS.txt`.

## How it works

<img src="docs/img/tutorial.en.svg" alt="How Transmuta works: pick a pack, apply it to the whole taskbar and the watcher transmutes the apps you pin later on its own" width="100%">

```
App silhouette  +  Pack  +  Variant  +  Theme  =  final icon
```

1. **On first run** it finds your installed apps and extracts their icons
   (takes about a minute).
2. **Pick an app** from the list. At the top you see the original and the
   result, and below, how it looks on a light and a dark taskbar at real size.
3. **Pick a pack, variant and theme** in the tabs. Looking changes nothing, and
   your choice stays when you move to another app, so you can see how it looks
   on all of them. The taskbar only changes when you click **Apply to taskbar**
   (that app) or **Apply this style to all** (every pinned app).
4. **The watcher** keeps an eye on the pinned folder: when you pin a new app,
   it applies the taskbar style without you doing anything. It runs separately
   from the window, so you can close it.
5. **Not convinced?** **Revert to previous state** undoes the last change to
   the taskbar (up to 15 steps back).

If the automatic silhouette doesn't read well, the **Silhouette** tab offers
other versions (no background, light, dark, outline, monogram…) or lets you
import your own SVG/PNG. Like the pack, the chosen silhouette stays when you
move to another app; each app saves it when you apply it, and the watcher uses
it too.

## Icon packs

| Pack | Variants | What it does |
|---|---|---|
| **Mono** | Dark (default), Light, Outline, Soft Gray, Accent Frame | Rounded frame and a flat symbol. The original; customize it with the style editor. |
| **Retro 95** | Color, Button, Vapor | Pixel art in each app's colors using the Windows 95 palette, with a black outline, highlights and shadow. |
| **Synthwave** | Sunset, Miami | Purple sky, neon grid and a symbol with a gradient. |
| **Dot Matrix** | Night, Day | The symbol made of dots, with one red accent dot. |
| **Tela** | App color | A flat squircle in each app's color with a long shadow. |
| **Line** | Light, Dark, Accent | Just the outline, no background, like the Windows 10 line icons. |
| **Sweet** | Pastel, Mint | Candy: a glossy circle and a symbol with a soft shadow. |
| **Metro** | App color | A flat Windows 8/10 tile in each app's color. |

## Themes and palettes

The **Themes/Palettes** tab recolors any pack, in light mode, dark mode or
matching Windows.

- **10 Omnia themes:** Something, Omnia, Glass, Neo-brutal, Terminal, Nordic,
  Papyrus, Acid, Twilight and High contrast.
- **14 Odysseus themes:** Odysseus, Midnight, Cyberpunk, Retrowave, Forest,
  Ocean, Ume, Copper, Phosphor, Organs, Lavender, Graphite, Clay and Sakura.

With **Follow Windows theme** you choose one style for dark mode and another
for light mode, and the watcher updates the taskbar when you switch themes.

## Options

The **⚙ Options** gear in the header (or <kbd>Ctrl</kbd> <kbd>,</kbd>) holds the
settings:

- **Language:** automatic (the Windows language), Spanish, English or
  Simplified Chinese.
- **Ask before** applying a style to the whole taskbar.
- **Start with Windows**, **tray icon** (open, pause, notifications and quit
  for the watcher) and **notifications** when icons are applied.
- **Data:** open the data folder and the log, and refresh Explorer's icon
  cache.
- **Updates:** the **Check for updates** button (also in the bottom-right
  corner). For now it's a placeholder: see [`studio/updates.py`](studio/updates.py).

**Shortcuts:** <kbd>Ctrl</kbd> <kbd>F</kbd> search · <kbd>Ctrl</kbd> <kbd>1</kbd>…<kbd>8</kbd>
switch pack · <kbd>Ctrl</kbd> <kbd>Enter</kbd> apply · <kbd>Ctrl</kbd> <kbd>Shift</kbd> <kbd>Enter</kbd>
apply to all · <kbd>Ctrl</kbd> <kbd>Z</kbd> revert · <kbd>Ctrl</kbd> <kbd>E</kbd>
export ICO/PNG · <kbd>F5</kbd> reload pins.

<details>
<summary><b>Where your data is kept</b></summary>

| Version | Settings, custom styles, shortcut backups |
|---|---|
| Installed or single `.exe` | `%LOCALAPPDATA%\Transmuta` |
| Portable | `data\` next to `Transmuta.exe` |

When uninstalling, Transmuta asks whether to delete that data too. If you
delete it, your pins go back to their original icons.

</details>

## Building from source

**Requirements:** Windows 10/11, Python 3.12 or later. For the installer, [Inno Setup](https://jrsoftware.org/isinfo.php) 6 or later (without it, `build_release.py` builds the custom installer from earlier versions).

```powershell
pip install -r requirements.txt
python studio\app.py              # opens the app
python studio\app.py --self-test  # renders one icon per style and checks the result
python studio\build_release.py C:\output\folder
```

`build_release.py` produces the installer, the portable build, the single
`.exe`, `LEEME.txt` and `SHA256SUMS.txt`, and refuses to finish if it finds any
personal data (inventory, extracted icons, settings) inside the build.

<details>
<summary><b>Command line</b></summary>

| Command | What it does |
|---|---|
| `Transmuta.exe` | Opens the window |
| `Transmuta.exe --watch` | Starts the watcher with no window (what start with Windows uses) |
| `Transmuta.exe --self-test` | Renders one icon per style and writes a report |
| `Transmuta.exe --generate --name App --original icon.png --style retro95-color --ico out.ico --png out.png` | Generates an icon without touching the taskbar |
| `Transmuta.exe --scan` | Scans the installed apps without opening the window |
| `Transmuta.exe --install-startup` | Makes the watcher start with Windows |
| `Transmuta-Setup.exe /VERYSILENT [/DIR=PATH] [/MERGETASKS="desktopicon,!startup"]` | Unattended install (Inno Setup) |
| `Transmuta.exe --uninstall [--silent] [--delete-data]` | Uninstalls a copy installed with the 0.5.x installer |

</details>

## How it's built

| Part | Technology |
|---|---|
| Interface | Tkinter/ttk with a custom theme, DPI-aware, with a dark title bar |
| Imaging | Pillow and NumPy: silhouette extraction, legibility scoring and a renderer per pack |
| Windows | Windows APIs through `ctypes` (`winnative.py`) for `.lnk` shortcuts, icons, processes, the tray, theme and accent color; PowerShell only to inventory installed apps |
| Packaging | PyInstaller (folder and single file) and a per-user Inno Setup installer |
| Languages | `studio/i18n.py` and `studio/translations.py`: text is written in Spanish and translated by key |

<details>
<summary><b>Project layout</b></summary>

```
Transmuta/
├── studio/
│   ├── app.py              ← Entry point and command line
│   ├── gui.py              ← Main window
│   ├── options.py          ← Options window
│   ├── style_editor.py     ← Style editor
│   ├── engine.py           ← Styles, palettes, Mono renderer and .lnk shortcuts
│   ├── renderers.py        ← Renderers for the other packs
│   ├── mask_engine.py      ← Silhouette extraction and selection
│   ├── watcher.py, tray.py ← Background watcher and tray icon
│   ├── i18n.py, translations.py
│   ├── updates.py          ← Placeholder for updates
│   ├── winnative.py        ← Shortcuts, icons and processes through the Windows APIs
│   ├── installer.py, setup_support.py, build_release.py
│   ├── setup/              ← Installer script (Inno Setup)
│   ├── styles/             ← One JSON per variant
│   ├── palettes/           ← Omnia and Odysseus themes
│   ├── scripts/            ← PowerShell (app inventory)
│   └── assets/
├── tools/                  ← Generators for the README banner, tutorial and showcase
└── docs/img/
```

</details>

## Credits

- **Omnia themes:** from the [Omnia](https://github.com/falbuixech/OMNIA)
  project by falbuixech and Juarman.
- **Odysseus themes:** palettes taken from
  [Odysseus](https://github.com/pewdiepie-archdaemon/odysseus) by PewDiePie
  (Felix Kjellberg) and contributors (AGPL-3.0). The colors were copied; the
  code that applies them is original.
- **Pack inspiration:** Sweet Paranoia (Sweet), Windows 95 Plus and the
  synthwave look (Retro 95 and Synthwave), the Windows 10 line icons (Line),
  [Tela](https://github.com/vinceliuice/Tela-icon-theme) by vinceliuice (Tela),
  Nothing's dot icons (Dot Matrix) and the Windows 8/10 Metro tiles. No pack
  copies their icons: Transmuta draws them from each app's silhouette.
- **Libraries:** [Pillow](https://python-pillow.org), [NumPy](https://numpy.org),
  [PyInstaller](https://pyinstaller.org) and [Inno Setup](https://jrsoftware.org/isinfo.php).
- The README banner, tutorial and showcase use symbols and letters from the
  DejaVu Sans font (or Segoe UI on Windows), are drawn by Transmuta's own
  engine and are generated with [`tools/`](tools).

## Authorship

A project by **Juarman**.

With **Claude** (Anthropic) as a contributor: interface design, code, packs,
translations and testing, all done in conversation and reviewed by hand.

Released under the [MIT](LICENSE) license.

<div align="center">
<sub><i>Solve et coagula.</i> — "Dissolve and coagulate", the alchemists' motto</sub>
</div>

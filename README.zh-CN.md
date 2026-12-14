<div align="center">

<img src="docs/img/banner.zh-CN.svg" alt="Transmuta，任务栏图标炼金术：名字的每个字母各用一种图标包，随后依次全部变成同一种图标包" width="100%">

**把固定在 Windows 任务栏上的应用图标，统一成一套风格一致的图标包。**

![版本](https://img.shields.io/badge/%E7%89%88%E6%9C%AC-0.6.1-f10030?style=flat-square)
![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011-0078d4?style=flat-square&logo=windows&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.12%2B-3776ab?style=flat-square&logo=python&logoColor=white)
![语言](https://img.shields.io/badge/%E8%AF%AD%E8%A8%80-ES%20%C2%B7%20EN%20%C2%B7%20%E4%B8%AD%E6%96%87-555555?style=flat-square)
![Made with Claude](https://img.shields.io/badge/made%20with-Claude-d97757?style=flat-square)
![许可证](https://img.shields.io/badge/%E8%AE%B8%E5%8F%AF%E8%AF%81-MIT-3fb950?style=flat-square)

[Español](README.md) · [English](README.en.md) · **简体中文**

[下载](#下载) · [工作原理](#工作原理) · [图标包](#图标包) · [主题](#主题与配色) · [选项](#选项) · [从源码构建](#从源码构建) · [致谢](#致谢)

</div>

> [!NOTE]
> **Transmuta 是用 *vibecoding* 方式做出来的：** 由一个人与
> [Claude](https://claude.ai)（Anthropic）对话编写，并审查和测试每一处改动。
> 各个图标包借鉴了已有的图标主题，并在[致谢](#致谢)中注明。如果你在这里看到自己的作品却没有署名，
> 请提交 issue，我们会修正。

---

Windows 任务栏上的图标五花八门，颜色、形状和风格互不相干。Transmuta 会提取每个已固定应用的剪影，
再用同一种风格重新绘制：纯黑白、Windows 95 像素风、合成波霓虹或点阵。

- **8 个图标包、19 种变体：** Mono、Retro 95、Synthwave、点阵、Tela、线条、Sweet 和 Metro。
- **24 个主题**，可为任何图标包重新着色：Omnia 的 10 个和 Odysseus 的 14 个，均有浅色和深色。
- **监视器**会自动为你新固定的每个应用应用图标包，还能跟随 Windows 的浅色或深色主题。
- **不会丢失任何东西：** 更改快捷方式之前总会保存副本，“恢复原始图标”可以把它还原。
- **自定义样式和符号：** 带实时预览的样式编辑器，可为任何应用导入 SVG 或 PNG，图标包可导出为 `.zip`。
- **开箱即用：** 安装版、便携版或单个 `.exe`。无需 Python，也无需管理员权限。
- **支持西班牙语、英语和中文**，默认跟随 Windows 语言。

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/packs-dark.png">
  <img src="docs/img/packs-light.png" alt="Transmuta 的八个图标包绘制同样的五个符号" width="100%">
</picture>

<!--
## 截图

<table>
  <tr>
    <td width="50%"><img src="docs/img/captura-principal.png" alt="主窗口"><br><sub><b>主窗口</b></sub></td>
    <td width="50%"><img src="docs/img/captura-temas.png" alt="主题与配色"><br><sub><b>主题/配色</b></sub></td>
  </tr>
</table>
-->

## 下载

在 [Releases](../../releases/latest) 中有三种使用方式，均适用于 64 位 Windows 10/11。

| 文件 | 用途 |
|---|---|
| `Transmuta-<版本>-Setup.exe` | **推荐。** 仅为当前用户安装到 `%LOCALAPPDATA%\Programs\Transmuta`，无需管理员权限。会创建开始菜单快捷方式，可随 Windows 启动监视器，并可在“设置 → 应用”中卸载。 |
| `Transmuta-<版本>-Portable.zip` | 解压到任意位置（U 盘也可以）。设置保存在程序旁的 `data\` 文件夹中；删除文件夹即可移除。 |
| `Transmuta-<版本>.exe` | 单个文件，无需安装。启动时需要先自解压，所以打开稍慢。 |

> [!IMPORTANT]
> 可执行文件没有数字签名，SmartScreen 可能会显示“Windows 已保护你的电脑”。
> 点击 **更多信息 → 仍要运行**。你可以用 `SHA256SUMS.txt` 校验文件。

## 工作原理

<img src="docs/img/tutorial.zh-CN.svg" alt="Transmuta 的工作方式：选择图标包，应用到整个任务栏，之后固定的应用由监视器自动转换" width="100%">

```
应用剪影  +  图标包  +  变体  +  主题  =  最终图标
```

1. **首次运行**时会查找已安装的应用并提取其图标（约需一分钟）。
2. **在列表中选择一个应用。** 上方显示原始图标和结果，下方显示它在浅色和深色任务栏上的实际大小效果。
3. **在各个标签页中选择图标包、变体和主题。** 只是查看不会改变任何东西；切换到其他应用时，
   你的选择会保留，方便查看在所有应用上的效果。只有点击 **应用到任务栏**（当前应用）或
   **将此样式应用到全部**（所有已固定应用）时，任务栏才会改变。
4. **监视器**会持续关注固定项文件夹：当你固定新应用时，它会自动应用任务栏样式。它独立于窗口运行，
   所以你可以关闭窗口。
5. **不满意？** **恢复到之前的状态** 会撤销任务栏上的上一次更改（最多可回退 15 步）。

如果自动生成的剪影不够清晰，**剪影** 标签页提供其他版本（无背景、浅色、深色、轮廓、字母图标……），
也可以导入你自己的 SVG/PNG。与图标包一样，切换到其他应用时会保留所选剪影；应用时每个应用都会保存它，
监视器也会使用它。

## 图标包

| 图标包 | 变体 | 效果 |
|---|---|---|
| **Mono** | 深色（默认）、浅色、轮廓、柔灰、强调色边框 | 圆角边框加扁平符号。最初的风格，可用样式编辑器自定义。 |
| **Retro 95** | 彩色、按钮、蒸汽波 | 使用 Windows 95 调色板呈现各应用颜色的像素画，带黑色轮廓、高光和阴影。 |
| **Synthwave** | 日落、迈阿密 | 紫色天空、霓虹网格，符号带渐变。 |
| **点阵** | 夜间、日间 | 由圆点组成的符号，带一个红色强调点。 |
| **Tela** | 应用颜色 | 使用各应用颜色的扁平超椭圆，带长阴影。 |
| **线条** | 浅色、深色、强调色 | 只有轮廓、没有背景，类似 Windows 10 的线条图标。 |
| **Sweet** | 粉彩、薄荷 | 糖果风：光泽圆形，符号带柔和阴影。 |
| **Metro** | 应用颜色 | Windows 8/10 风格的扁平磁贴，使用各应用的颜色。 |

## 主题与配色

**主题/配色** 标签页可以为任何图标包重新着色，支持浅色、深色或跟随 Windows。

- **10 个 Omnia 主题：** Something、Omnia、玻璃、新粗野、终端、北欧、莎草纸、酸性、暮光和高对比度。
- **14 个 Odysseus 主题：** Odysseus、午夜、赛博朋克、复古波、森林、海洋、梅、铜、磷光、器官、
  薰衣草、石墨、陶土和樱花。

开启 **跟随 Windows 主题** 后，你可以为深色模式和浅色模式分别选择样式，切换主题时监视器会自动更新任务栏。

## 选项

标题栏中的 **⚙ 选项**（或 <kbd>Ctrl</kbd> <kbd>,</kbd>）集中了所有设置：

- **语言：** 自动（跟随 Windows）、西班牙语、英语或简体中文。
- 将样式应用到整个任务栏前 **先确认**。
- **随 Windows 启动**、**托盘图标**（打开、暂停、通知和退出监视器）以及应用图标时的 **通知**。
- **数据：** 打开数据文件夹和日志，刷新资源管理器的图标缓存。
- **更新：** **检查更新** 按钮（右下角也有）。目前只是预留位置，见 [`studio/updates.py`](studio/updates.py)。

**快捷键：** <kbd>Ctrl</kbd> <kbd>F</kbd> 搜索 · <kbd>Ctrl</kbd> <kbd>1</kbd>…<kbd>8</kbd>
切换图标包 · <kbd>Ctrl</kbd> <kbd>Enter</kbd> 应用 · <kbd>Ctrl</kbd> <kbd>Shift</kbd> <kbd>Enter</kbd>
全部应用 · <kbd>Ctrl</kbd> <kbd>Z</kbd> 恢复 · <kbd>Ctrl</kbd> <kbd>E</kbd>
导出 ICO/PNG · <kbd>F5</kbd> 重新读取固定项。

<details>
<summary><b>数据保存位置</b></summary>

| 版本 | 设置、自定义样式、快捷方式备份 |
|---|---|
| 安装版或单个 `.exe` | `%LOCALAPPDATA%\Transmuta` |
| 便携版 | `Transmuta.exe` 旁的 `data\` |

卸载时，Transmuta 会询问是否一并删除这些数据。如果删除，固定项会恢复为原始图标。

</details>

## 从源码构建

**要求：** Windows 10/11，Python 3.12 或更高版本。生成安装程序需要 [Inno Setup](https://jrsoftware.org/isinfo.php) 6 或更高版本（没有它时，`build_release.py` 会生成早期版本的自制安装程序）。

```powershell
pip install -r requirements.txt
python studio\app.py              # 打开应用
python studio\app.py --self-test  # 为每种样式生成一个图标并检查结果
python studio\build_release.py C:\输出\文件夹
```

`build_release.py` 会生成安装程序、便携版、单个 `.exe`、`LEEME.txt` 和 `SHA256SUMS.txt`；
如果在构建中发现个人数据（应用清单、提取的图标、设置），它会拒绝完成。

<details>
<summary><b>命令行</b></summary>

| 命令 | 作用 |
|---|---|
| `Transmuta.exe` | 打开窗口 |
| `Transmuta.exe --watch` | 无窗口启动监视器（随 Windows 启动时使用） |
| `Transmuta.exe --self-test` | 为每种样式生成一个图标并写入报告 |
| `Transmuta.exe --generate --name App --original icon.png --style retro95-color --ico out.ico --png out.png` | 生成图标，不改动任务栏 |
| `Transmuta.exe --scan` | 不打开窗口，扫描已安装的应用 |
| `Transmuta.exe --install-startup` | 让监视器随 Windows 启动 |
| `Transmuta-Setup.exe /VERYSILENT [/DIR=路径] [/MERGETASKS="desktopicon,!startup"]` | 静默安装（Inno Setup） |
| `Transmuta.exe --uninstall [--silent] [--delete-data]` | 卸载用 0.5.x 版安装程序安装的副本 |

</details>

## 实现方式

| 部分 | 技术 |
|---|---|
| 界面 | Tkinter/ttk，自定义主题，支持 DPI 缩放和深色标题栏 |
| 图像 | Pillow 和 NumPy：剪影提取、清晰度评分以及每个图标包的渲染器 |
| Windows | 通过 `ctypes`（`winnative.py`）调用 Windows API 处理 `.lnk` 快捷方式、图标、进程、托盘、主题和强调色；PowerShell 仅用于清点已安装的应用 |
| 打包 | PyInstaller（文件夹和单文件）以及基于 Inno Setup 的按用户安装程序 |
| 语言 | `studio/i18n.py` 和 `studio/translations.py`：文本以西班牙语编写，按键翻译 |

<details>
<summary><b>项目结构</b></summary>

```
Transmuta/
├── studio/
│   ├── app.py              ← 入口和命令行
│   ├── gui.py              ← 主窗口
│   ├── options.py          ← 选项窗口
│   ├── style_editor.py     ← 样式编辑器
│   ├── engine.py           ← 样式、配色、Mono 渲染和 .lnk 快捷方式
│   ├── renderers.py        ← 其他图标包的渲染器
│   ├── mask_engine.py      ← 剪影提取与选择
│   ├── watcher.py, tray.py ← 后台监视器和托盘图标
│   ├── i18n.py, translations.py
│   ├── updates.py          ← 更新功能的预留位置
│   ├── winnative.py        ← 通过 Windows API 处理快捷方式、图标和进程
│   ├── installer.py, setup_support.py, build_release.py
│   ├── setup/              ← 安装程序脚本（Inno Setup）
│   ├── styles/             ← 每个变体一个 JSON
│   ├── palettes/           ← Omnia 和 Odysseus 主题
│   ├── scripts/            ← PowerShell（应用清单）
│   └── assets/
├── tools/                  ← README 横幅、教程和展示图的生成脚本
└── docs/img/
```

</details>

## 致谢

- **Omnia 主题：** 来自 falbuixech 和 Juarman 的 [Omnia](https://github.com/falbuixech/OMNIA) 项目。
- **Odysseus 主题：** 配色取自 PewDiePie（Felix Kjellberg）及其贡献者的
  [Odysseus](https://github.com/pewdiepie-archdaemon/odysseus)（AGPL-3.0）。只复制了颜色，应用这些颜色的代码为原创。
- **图标包灵感：** Sweet Paranoia（Sweet）、Windows 95 Plus 与合成波风格（Retro 95 和 Synthwave）、
  Windows 10 线条图标（线条）、vinceliuice 的 [Tela](https://github.com/vinceliuice/Tela-icon-theme)（Tela）、
  Nothing 的点阵图标（点阵）以及 Windows 8/10 的 Metro 磁贴。没有任何图标包复制它们的图标：
  Transmuta 根据每个应用的剪影重新绘制。
- **库：** [Pillow](https://python-pillow.org)、[NumPy](https://numpy.org)、[PyInstaller](https://pyinstaller.org) 和 [Inno Setup](https://jrsoftware.org/isinfo.php)。
- README 中的横幅、教程和展示图使用 DejaVu Sans 字体（Windows 上为 Segoe UI）中的符号和字母，由 Transmuta 自身的引擎绘制，并由 [`tools/`](tools) 生成。

## 作者

**Juarman** 的项目。

**Claude**（Anthropic）作为贡献者参与：界面设计、代码、图标包、翻译和测试，全部通过对话完成并经人工审查。

以 [MIT](LICENSE) 许可证发布。

<div align="center">
<sub><i>Solve et coagula.</i> —— “溶解与凝结”，炼金术士的箴言</sub>
</div>

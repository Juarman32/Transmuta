<div align="center">

<img src="docs/img/banner.svg" alt="Transmuta, alquimia para tu barra de tareas: las letras de su nombre, cada una en un pack distinto, se transmutan todas al mismo pack, uno tras otro" width="100%">

**Convierte los iconos anclados en tu barra de tareas de Windows en un pack coherente.**

![Versión](https://img.shields.io/badge/versi%C3%B3n-0.6.1-f10030?style=flat-square)
![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011-0078d4?style=flat-square&logo=windows&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.12%2B-3776ab?style=flat-square&logo=python&logoColor=white)
![Idiomas](https://img.shields.io/badge/idiomas-ES%20%C2%B7%20EN%20%C2%B7%20%E4%B8%AD%E6%96%87-555555?style=flat-square)
![Hecho con Claude](https://img.shields.io/badge/hecho%20con-Claude-d97757?style=flat-square)
![Licencia](https://img.shields.io/badge/licencia-MIT-3fb950?style=flat-square)

**Español** · [English](README.en.md) · [简体中文](README.zh-CN.md)

[Descargar](#descargar) · [Cómo funciona](#cómo-funciona) · [Packs](#packs-de-iconos) · [Temas](#temas-y-paletas) · [Opciones](#opciones) · [Compilar](#compilar-desde-el-código) · [Créditos](#créditos)

</div>

> [!NOTE]
> **Transmuta está hecha con *vibecoding*:** la ha programado una persona
> conversando con [Claude](https://claude.ai) (Anthropic), revisando y probando
> cada cambio. Sus packs toman inspiración de temas de iconos que ya existían, y
> lo reconoce en [Créditos](#créditos). Si ves aquí algo tuyo sin citar, abre un
> issue y lo arreglamos.

---

La barra de tareas de Windows es una mezcla de logotipos con colores, formas y
estilos que no tienen nada que ver entre sí. Transmuta extrae la silueta de cada
aplicación anclada y la vuelve a dibujar con un mismo estilo: todo en blanco y
negro, en pixel art de Windows 95, en neón synthwave o en matriz de puntos.

- **8 packs y 19 variantes:** Mono, Retro 95, Synthwave, Dot Matrix, Tela,
  Línea, Sweet y Metro.
- **24 temas** para recolorear cualquier pack: los 10 de Omnia y los 14 de
  Odysseus, en claro y oscuro.
- **Un watcher** que aplica tu pack solo a cada app que anclas, y que puede
  seguir el tema claro u oscuro de Windows.
- **Nada se pierde:** antes de cambiar un acceso siempre guarda una copia, y
  «Restaurar icono original» lo devuelve como estaba.
- **Tus propios estilos y símbolos:** editor de estilos con vista previa en vivo,
  importación de SVG o PNG para cualquier app y packs exportables en un `.zip`.
- **Autocontenida:** instalador, portable o un solo `.exe`. No necesita Python
  ni permisos de administrador.
- **En español, inglés y chino**, con el idioma de Windows por defecto.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/packs-dark.png">
  <img src="docs/img/packs-light.png" alt="Los ocho packs de Transmuta dibujando los mismos cinco símbolos" width="100%">
</picture>

<!--
## Capturas

<table>
  <tr>
    <td width="50%"><img src="docs/img/captura-principal.png" alt="Ventana principal"><br><sub><b>Ventana principal</b></sub></td>
    <td width="50%"><img src="docs/img/captura-temas.png" alt="Temas y paletas"><br><sub><b>Temas/Paletas</b></sub></td>
  </tr>
</table>
-->

## Descargar

En [Releases](../../releases/latest) hay tres formas de usarla. Todas son para
Windows 10/11 de 64 bits.

| Archivo | Para qué |
|---|---|
| `Transmuta-<versión>-Setup.exe` | **Recomendado.** Instala solo para tu usuario, sin administrador, en `%LOCALAPPDATA%\Programs\Transmuta`. Crea el acceso del menú Inicio, puede iniciar el watcher con Windows y se desinstala desde *Configuración → Aplicaciones*. |
| `Transmuta-<versión>-Portable.zip` | Descomprime donde quieras (también en un USB). Los ajustes se guardan en `data\` junto al programa; para quitarlo basta con borrar la carpeta. |
| `Transmuta-<versión>.exe` | Un solo archivo, sin instalar. Tarda un poco más en abrir porque se descomprime al arrancar. |

> [!IMPORTANT]
> Los ejecutables no están firmados digitalmente, así que SmartScreen puede
> mostrar «Windows protegió su PC». Pulsa **Más información → Ejecutar de todas
> formas**. Puedes comprobar los archivos con `SHA256SUMS.txt`.

## Cómo funciona

<img src="docs/img/tutorial.svg" alt="Cómo funciona Transmuta: eliges un pack, lo aplicas a toda la barra y el watcher transmuta solo las apps que anclas después" width="100%">

```
Silueta de la app  +  Pack  +  Variante  +  Tema  =  icono final
```

1. **La primera vez** busca las aplicaciones instaladas y extrae sus iconos
   (tarda un minuto).
2. **Elige una app** de la lista. Arriba ves el original y el resultado, y abajo
   cómo queda en una barra clara y en una oscura, a tamaño real.
3. **Elige pack, variante y tema** en las pestañas. Mirar no cambia nada, y lo
   que eliges se mantiene al pasar a otra app, para ver cómo queda en todas.
   La barra solo cambia cuando pulsas **Aplicar a la barra** (esa app) o
   **Aplicar este estilo a todos** (todas las ancladas).
4. **El watcher** se queda vigilando la carpeta de anclajes: cuando anclas una
   app nueva, le aplica el estilo de la barra sin que hagas nada. Funciona
   aparte de la ventana, así que puedes cerrarla.
5. **¿No te convence?** **Revertir al estado anterior** deshace el último
   cambio en la barra (hasta 15 pasos atrás).

Si la silueta automática no se lee bien, la pestaña **Silueta** ofrece otras
interpretaciones (sin fondo, claro, oscuro, contorno, monograma…) o importar tu
propio SVG/PNG. Como el pack, la silueta elegida se mantiene al pasar a otra
app; cada app la guarda al aplicarla y la usa también el watcher.

## Packs de iconos

| Pack | Variantes | Qué hace |
|---|---|---|
| **Mono** | Dark (por defecto), Light, Outline, Soft Gray, Accent Frame | Marco redondeado y símbolo plano. El original; se personaliza con el editor de estilos. |
| **Retro 95** | Color, Botón, Vapor | Pixel art con los colores de cada app en la paleta de Windows 95, contorno negro, luz y sombra. |
| **Synthwave** | Atardecer, Miami | Cielo morado, rejilla de neón y símbolo con degradado. |
| **Dot Matrix** | Noche, Día | El símbolo hecho de puntos, con un punto rojo de acento. |
| **Tela** | Color de la app | Superelipse plana con el color de cada app y sombra larga. |
| **Línea** | Claro, Oscuro, Con acento | Solo el contorno, sin fondo, como los iconos de línea de Windows 10. |
| **Sweet** | Pastel, Menta | Caramelo: círculo brillante y símbolo con sombra suave. |
| **Metro** | Color de la app | Mosaico plano de Windows 8/10 con el color de cada app. |

## Temas y paletas

La pestaña **Temas/Paletas** recolorea cualquier pack, en modo claro, oscuro o
según Windows.

- **10 temas de Omnia:** Something, Omnia, Cristal, Neo-brutal, Terminal,
  Nórdico, Papiro, Ácido, Crepúsculo y Alto contraste.
- **14 temas de Odysseus:** Odysseus, Medianoche, Ciberpunk, Retrowave, Bosque,
  Océano, Ume, Cobre, Fósforo, Órganos, Lavanda, Grafito, Arcilla y Sakura.

Con **Seguir el tema de Windows** eliges un estilo para el modo oscuro y otro
para el claro, y el watcher cambia la barra sola cuando cambias el tema.

## Opciones

El engranaje **⚙ Opciones** de la cabecera (o <kbd>Ctrl</kbd> <kbd>,</kbd>)
reúne los ajustes:

- **Idioma:** automático (el de Windows), español, inglés o chino simplificado.
- **Pedir confirmación** antes de aplicar un estilo a toda la barra.
- **Iniciar con Windows**, **icono en la bandeja** (abrir, pausar, avisos y
  cerrar el watcher) y **avisos** al aplicar iconos.
- **Datos:** abrir la carpeta de datos, el registro y refrescar la caché de
  iconos de Explorer.
- **Actualizaciones:** el botón **Buscar actualizaciones** (también en la
  esquina inferior derecha). De momento es un hueco preparado: ver
  [`studio/updates.py`](studio/updates.py).

**Atajos:** <kbd>Ctrl</kbd> <kbd>F</kbd> buscar · <kbd>Ctrl</kbd> <kbd>1</kbd>…<kbd>8</kbd>
cambiar de pack · <kbd>Ctrl</kbd> <kbd>Intro</kbd> aplicar · <kbd>Ctrl</kbd> <kbd>Mayús</kbd> <kbd>Intro</kbd>
aplicar a todos · <kbd>Ctrl</kbd> <kbd>Z</kbd> revertir · <kbd>Ctrl</kbd> <kbd>E</kbd>
exportar ICO/PNG · <kbd>F5</kbd> releer anclajes.

<details>
<summary><b>Dónde se guardan los datos</b></summary>

| Versión | Ajustes, estilos propios, copias de los accesos |
|---|---|
| Instalada o `.exe` único | `%LOCALAPPDATA%\Transmuta` |
| Portable | `data\` junto a `Transmuta.exe` |

Al desinstalar, Transmuta pregunta si borrar también esos datos. Si los borras,
los anclajes vuelven a su icono original.

</details>

## Compilar desde el código

**Requisitos:** Windows 10/11, Python 3.12 o superior. Para el instalador, [Inno Setup](https://jrsoftware.org/isinfo.php) 6 o superior (sin él, `build_release.py` genera el instalador propio de versiones anteriores).

```powershell
pip install -r requirements.txt
python studio\app.py              # abre la app
python studio\app.py --self-test  # genera un icono de cada estilo y comprueba el resultado
python studio\build_release.py C:\ruta\de\salida
```

`build_release.py` genera el instalador, el portable, el `.exe` único,
`LEEME.txt` y `SHA256SUMS.txt`, y se niega a terminar si encuentra datos
personales (inventario, iconos extraídos, ajustes) dentro del build.

<details>
<summary><b>Línea de comandos</b></summary>

| Comando | Qué hace |
|---|---|
| `Transmuta.exe` | Abre la ventana |
| `Transmuta.exe --watch` | Arranca el watcher sin ventana (es lo que usa el inicio con Windows) |
| `Transmuta.exe --self-test` | Genera un icono de cada estilo y escribe un informe |
| `Transmuta.exe --generate --name App --original icono.png --style retro95-color --ico salida.ico --png salida.png` | Genera un icono sin tocar la barra |
| `Transmuta.exe --scan` | Escanea las apps instaladas sin abrir la ventana |
| `Transmuta.exe --install-startup` | Hace que el watcher arranque con Windows |
| `Transmuta-Setup.exe /VERYSILENT [/DIR=RUTA] [/MERGETASKS="desktopicon,!startup"]` | Instalación desatendida (Inno Setup) |
| `Transmuta.exe --uninstall [--silent] [--delete-data]` | Desinstala una copia instalada con el instalador de las versiones 0.5.x |

</details>

## Cómo está hecho

| Componente | Tecnología |
|---|---|
| Interfaz | Tkinter/ttk con tema propio, consciente del DPI y con barra de título oscura |
| Imagen | Pillow y NumPy: extracción de siluetas, puntuación de legibilidad y renderizadores de cada pack |
| Windows | API de Windows con `ctypes` (`winnative.py`) para los accesos `.lnk`, los iconos, los procesos, la bandeja, el tema y el acento; PowerShell solo para inventariar las apps instaladas |
| Empaquetado | PyInstaller (carpeta y archivo único) e instalador por usuario con Inno Setup |
| Idiomas | `studio/i18n.py` y `studio/translations.py`: los textos se escriben en español y se traducen por clave |

<details>
<summary><b>Estructura del proyecto</b></summary>

```
Transmuta/
├── studio/
│   ├── app.py              ← Punto de entrada y línea de comandos
│   ├── gui.py              ← Ventana principal
│   ├── options.py          ← Ventana de opciones
│   ├── style_editor.py     ← Editor de estilos
│   ├── engine.py           ← Estilos, paletas, render Mono y accesos .lnk
│   ├── renderers.py        ← Renderizadores de los demás packs
│   ├── mask_engine.py      ← Extracción y elección de siluetas
│   ├── watcher.py, tray.py ← Watcher en segundo plano e icono de la bandeja
│   ├── i18n.py, translations.py
│   ├── updates.py          ← Hueco para las actualizaciones
│   ├── winnative.py        ← Accesos, iconos y procesos con las API de Windows
│   ├── installer.py, setup_support.py, build_release.py
│   ├── setup/              ← Script del instalador (Inno Setup)
│   ├── styles/             ← Un JSON por variante
│   ├── palettes/           ← Temas de Omnia y Odysseus
│   ├── scripts/            ← PowerShell (inventario de apps)
│   └── assets/
├── tools/                  ← Generadores del banner, el tutorial y el muestrario del README
└── docs/img/
```

</details>

## Créditos

- **Temas de Omnia:** del proyecto [Omnia](https://github.com/falbuixech/OMNIA),
  de falbuixech y Juarman.
- **Temas de Odysseus:** paletas tomadas de
  [Odysseus](https://github.com/pewdiepie-archdaemon/odysseus), de PewDiePie
  (Felix Kjellberg) y sus colaboradores (AGPL-3.0). Se han copiado los colores;
  el código que los aplica es propio.
- **Inspiración de los packs:** Sweet Paranoia (Sweet), Windows 95 Plus y la
  estética synthwave (Retro 95 y Synthwave), los iconos de línea de Windows 10
  (Línea), [Tela](https://github.com/vinceliuice/Tela-icon-theme) de vinceliuice
  (Tela), los iconos de puntos de Nothing (Dot Matrix) y los mosaicos Metro de
  Windows 8/10. Ningún pack copia sus iconos: Transmuta los dibuja a partir de la
  silueta de cada app.
- **Bibliotecas:** [Pillow](https://python-pillow.org), [NumPy](https://numpy.org),
  [PyInstaller](https://pyinstaller.org) e [Inno Setup](https://jrsoftware.org/isinfo.php).
- El banner, el tutorial y el muestrario del README usan símbolos y letras de la
  fuente DejaVu Sans (o Segoe UI en Windows), los dibuja el propio motor de
  Transmuta y se generan con [`tools/`](tools).

## Autoría

Proyecto de **Juarman**.

Con **Claude** (Anthropic) como contribuidor: diseño de la interfaz, código,
packs, traducciones y pruebas, todo en conversación y revisado a mano.

Publicado bajo la licencia [MIT](LICENSE).

<div align="center">
<sub><i>Solve et coagula.</i> — «Disuelve y coagula», el lema de los alquimistas</sub>
</div>

"""Traducciones de la interfaz. Clave: el texto en español tal y como está en el código.
Valor: (inglés, chino simplificado). Los marcadores {nombre} deben aparecer igual en las tres versiones.
"""
from __future__ import annotations

CATALOG: dict[str, tuple[str, str]] = {
    # ------------------------------------------------------------------ general
    "Listo": ("Ready", "就绪"),
    "Más": ("More", "更多"),
    "Idioma": ("Language", "语言"),
    "Automático (idioma de Windows)": ("Automatic (Windows language)", "自动（跟随 Windows 语言）"),
    "Transmuta se reiniciará para cambiar el idioma. ¿Reiniciar ahora?":
        ("Transmuta will restart to change the language. Restart now?", "Transmuta 将重新启动以切换语言。现在重新启动吗？"),
    "El idioma cambiará la próxima vez que abras Transmuta.":
        ("The language will change the next time you open Transmuta.", "下次打开 Transmuta 时将切换语言。"),
    "Transmuta los iconos de tu barra de tareas": ("Transmutes your taskbar icons", "转换你的任务栏图标"),
    "Transmuta {version} · {count} aplicaciones · escala {scale} %":
        ("Transmuta {version} · {count} apps · {scale} % scale", "Transmuta {version} · {count} 个应用 · 缩放 {scale} %"),
    "Ajustes importados de TaskbarMono Studio: {items}": ("Settings imported from TaskbarMono Studio: {items}", "已从 TaskbarMono Studio 导入设置：{items}"),
    "Primera ejecución: buscando las aplicaciones instaladas en este equipo…":
        ("First run: looking for the apps installed on this computer…", "首次运行：正在查找此电脑上已安装的应用…"),
    "Editor de estilos…": ("Style editor…", "样式编辑器…"),
    "Importar símbolo para esta app…": ("Import symbol for this app…", "为此应用导入符号…"),
    "Exportar pack…": ("Export pack…", "导出图标包…"),
    "Importar pack…": ("Import pack…", "导入图标包…"),
    "Abrir carpeta de datos": ("Open data folder", "打开数据文件夹"),
    "Carpeta de datos": ("Data folder", "数据文件夹"),
    "Comprobando watcher…": ("Checking watcher…", "正在检查监视器…"),
    "El watcher vigila la carpeta de anclajes y aplica el estilo de la barra a cada app que anclas.":
        ("The watcher keeps an eye on the pinned folder and applies the taskbar style to every app you pin.",
         "监视器会关注固定项文件夹，并为你固定的每个应用应用任务栏样式。"),
    "Abrir": ("Open", "打开"),
    "Cerrar": ("Close", "关闭"),
    "Hay una tarea en curso. ¿Quieres cerrar igualmente?": ("A task is in progress. Close anyway?", "有任务正在进行。仍要关闭吗？"),
    "Ya hay una tarea en curso": ("A task is already in progress", "已有任务正在进行"),
    "Trabajando…": ("Working…", "处理中…"),
    "Actividad": ("Activity", "活动"),
    "Registro": ("Log", "日志"),
    "sí": ("yes", "是"),
    "no": ("no", "否"),
    "claro": ("light", "浅色"),
    "oscuro": ("dark", "深色"),
    "Claro": ("Light", "浅色"),
    "Oscuro": ("Dark", "深色"),
    "Según Windows": ("Match Windows", "跟随 Windows"),
    "Barra": ("Taskbar", "任务栏"),
    "Cancelar": ("Cancel", "取消"),
    "Error: {message}": ("Error: {message}", "错误：{message}"),

    # ------------------------------------------------------------------ lista de aplicaciones
    "Todas": ("All", "全部"),
    "Ancladas": ("Pinned", "已固定"),
    "Pendientes": ("Pending", "待处理"),
    "Buscar aplicación…": ("Search apps…", "搜索应用…"),
    "{shown} de {total} aplicaciones": ("{shown} of {total} apps", "{shown} / {total} 个应用"),
    "{total} aplicaciones": ("{total} apps", "{total} 个应用"),
    "✓ transmutada   ○ anclada   ⊘ excluida": ("✓ transmuted   ○ pinned   ⊘ excluded", "✓ 已转换   ○ 已固定   ⊘ 已排除"),
    "Escanear aplicaciones": ("Scan apps", "扫描应用"),
    "Vuelve a inventariar las aplicaciones instaladas y extrae sus iconos (puede tardar un minuto).":
        ("Takes a fresh inventory of installed apps and extracts their icons (may take a minute).",
         "重新清点已安装的应用并提取其图标（可能需要一分钟）。"),
    "Sin aplicaciones": ("No apps", "没有应用"),
    "No anclada": ("Not pinned", "未固定"),
    "⊘ Excluida del watcher": ("⊘ Excluded from the watcher", "⊘ 已从监视器中排除"),
    "✓ Transmutada": ("✓ Transmuted", "✓ 已转换"),
    "○ Anclada, icono original": ("○ Pinned, original icon", "○ 已固定，原始图标"),
    "Escaneando aplicaciones instaladas…": ("Scanning installed apps…", "正在扫描已安装的应用…"),
    "Inventario actualizado: {count} aplicaciones": ("Inventory updated: {count} apps", "清单已更新：{count} 个应用"),

    # ------------------------------------------------------------------ vista previa y galería
    "Original": ("Original", "原始"),
    "Resultado": ("Result", "结果"),
    "Cargando…": ("Loading…", "加载中…"),
    "Vista previa": ("Preview", "预览"),
    "Sin icono original\n(se usa monograma)": ("No original icon\n(monogram used)", "没有原始图标\n（使用字母图标）"),
    "Packs de iconos": ("Icon packs", "图标包"),
    "Variantes": ("Variants", "变体"),
    "Temas/Paletas": ("Themes/Palettes", "主题/配色"),
    "Silueta": ("Silhouette", "剪影"),
    "Borrar estilo": ("Delete style", "删除样式"),
    "Borra esta variante propia. Se guarda una copia en backups\\styles.":
        ("Deletes this custom variant. A copy is kept in backups\\styles.", "删除此自定义变体。副本会保存在 backups\\styles 中。"),
    "En tu barra de tareas": ("On your taskbar", "在你的任务栏上"),
    "Tamaños lógicos a tu escala ({scale} %)": ("Logical sizes at your scale ({scale} %)", "按你的缩放显示的逻辑尺寸（{scale} %）"),
    "Ctrl+1…{count} para cambiar": ("Ctrl+1…{count} to switch", "Ctrl+1…{count} 切换"),
    "Pack {name}": ("{name} pack", "{name} 图标包"),
    "Propio": ("Custom", "自定义"),
    "Nuevo…": ("New…", "新建…"),
    "Editar…": ("Edit…", "编辑…"),
    "Personalizar…": ("Customize…", "自定义…"),
    "Del pack": ("Pack's own", "图标包自带"),
    "Se aplica a cualquier pack.": ("Works with any pack.", "适用于任何图标包。"),
    "Colores originales del pack. Elige un tema para recolorear cualquier pack.":
        ("The pack's original colors. Pick a theme to recolor any pack.", "图标包的原始颜色。选择一个主题即可为任何图标包重新着色。"),
    "Auto": ("Auto", "自动"),
    "Importar…": ("Import…", "导入…"),
    "Elige la interpretación más legible": ("Pick the most legible version", "选择最清晰的版本"),
    "Importar símbolo…": ("Import symbol…", "导入符号…"),
    "Silueta: {method}": ("Silhouette: {method}", "剪影：{method}"),
    " (elegida)": (" (chosen)", "（已选择）"),
    " · legibilidad {score}": (" · legibility {score}", " · 清晰度 {score}"),
    "Silueta de {app}: {mask}": ("Silhouette for {app}: {mask}", "{app} 的剪影：{mask}"),
    " (aplica para verla en la barra)": (" (apply it to see it on the taskbar)", "（应用后即可在任务栏上看到）"),
    "Sin fondo": ("No background", "无背景"),
    "Claro neutro": ("Neutral light", "中性浅色"),
    "Oscuro neutro": ("Neutral dark", "中性深色"),
    "Contorno": ("Outline", "轮廓"),
    "Monograma": ("Monogram", "字母图标"),

    # ------------------------------------------------------------------ panel derecho
    "Este anclaje": ("This pin", "此固定项"),
    "Aplicar a la barra": ("Apply to taskbar", "应用到任务栏"),
    "No está anclada": ("Not pinned", "未固定"),
    "Cambia el icono del acceso anclado (Ctrl+Intro). Siempre se guarda una copia del acceso.":
        ("Changes the icon of the pinned shortcut (Ctrl+Enter). A copy of the shortcut is always kept.",
         "更改已固定快捷方式的图标（Ctrl+Enter）。始终会保留快捷方式的副本。"),
    "Restaurar icono original": ("Restore original icon", "恢复原始图标"),
    "Vuelve al acceso anterior a Transmuta y excluye la app del watcher para que no lo vuelva a cambiar.":
        ("Goes back to the shortcut from before Transmuta and excludes the app from the watcher so it isn't changed again.",
         "恢复为使用 Transmuta 之前的快捷方式，并将该应用从监视器中排除，以免再次被更改。"),
    "Excluir del watcher": ("Exclude from watcher", "从监视器中排除"),
    "Exportar ICO / PNG…": ("Export ICO / PNG…", "导出 ICO / PNG…"),
    "Toda la barra": ("Whole taskbar", "整个任务栏"),
    "Seguir el tema de Windows": ("Follow Windows theme", "跟随 Windows 主题"),
    "Con tema oscuro usa un estilo y con tema claro otro. El watcher cambia la barra solo cuando cambias el tema.":
        ("Uses one style with the dark theme and another with the light theme. The watcher updates the taskbar on its own when you switch themes.",
         "深色主题和浅色主题分别使用不同的样式。切换主题时，监视器会自动更新任务栏。"),
    "Sigue el tema de Windows (ahora {now}): {dark} / {light}.":
        ("Follows the Windows theme (now {now}): {dark} / {light}.", "跟随 Windows 主题（当前为{now}）：{dark} / {light}。"),
    "Estilo actual del watcher: {style}.": ("Current watcher style: {style}.", "监视器当前样式：{style}。"),
    "{count} excluida.": ("{count} excluded.", "已排除 {count} 个。"),
    "{count} excluidas.": ("{count} excluded.", "已排除 {count} 个。"),
    "Reaplicar a todos": ("Reapply to all", "重新应用到全部"),
    "Watcher": ("Watcher", "监视器"),
    "Iniciar": ("Start", "启动"),
    "Detener": ("Stop", "停止"),
    "Refrescar iconos": ("Refresh icons", "刷新图标"),
    "Pide a Explorer que vuelva a leer los iconos (ie4uinit -show), sin reiniciarlo.":
        ("Asks Explorer to reload its icons (ie4uinit -show) without restarting it.", "让资源管理器重新读取图标（ie4uinit -show），无需重启。"),
    "Iniciar con Windows": ("Start with Windows", "随 Windows 启动"),
    "Icono en la bandeja": ("Tray icon", "托盘图标"),
    "Muestra el watcher junto al reloj: abrir Transmuta, pausar, avisos y cerrar. Reinicia el watcher para aplicarlo.":
        ("Shows the watcher next to the clock: open Transmuta, pause, notifications and quit. Restarts the watcher to apply.",
         "在时钟旁显示监视器：打开 Transmuta、暂停、通知和退出。将重启监视器以生效。"),
    "Avisos al aplicar iconos": ("Notify when icons are applied", "应用图标时通知"),

    # ------------------------------------------------------------------ estado del watcher
    "Watcher no detectado": ("Watcher not detected", "未检测到监视器"),
    "No hay estado del watcher todavía.": ("No watcher status yet.", "暂无监视器状态。"),
    "{custom}/{pinned} anclajes transmutados": ("{custom}/{pinned} pins transmuted", "已转换 {custom}/{pinned} 个固定项"),
    "{count} excluidos": ("{count} excluded", "已排除 {count} 个"),
    "Watcher en pausa": ("Watcher paused", "监视器已暂停"),
    "Watcher trabajando…": ("Watcher working…", "监视器工作中…"),
    "Watcher activo · {count} fallos": ("Watcher running · {count} failures", "监视器运行中 · {count} 个失败"),
    "Watcher activo": ("Watcher running", "监视器运行中"),
    "Watcher detenido": ("Watcher stopped", "监视器已停止"),
    "{count} con error (ver registro)": ("{count} with errors (see log)", "{count} 个出错（查看日志）"),
    "Deteniendo watcher…": ("Stopping watcher…", "正在停止监视器…"),
    "Iniciando watcher…": ("Starting watcher…", "正在启动监视器…"),
    "Watcher iniciado sin consola": ("Watcher started in the background", "监视器已在后台启动"),
    "Reiniciando watcher…": ("Restarting watcher…", "正在重启监视器…"),
    "Watcher reiniciado": ("Watcher restarted", "监视器已重启"),
    "No se pudo detener el watcher": ("Couldn't stop the watcher", "无法停止监视器"),
    "Reiniciando el watcher para mostrar el icono de la bandeja": ("Restarting the watcher to show the tray icon", "正在重启监视器以显示托盘图标"),
    "Reiniciando el watcher para quitar el icono de la bandeja": ("Restarting the watcher to remove the tray icon", "正在重启监视器以移除托盘图标"),
    "Avisos activados": ("Notifications on", "通知已开启"),
    "Avisos desactivados": ("Notifications off", "通知已关闭"),
    "Inicio con Windows": ("Start with Windows", "随 Windows 启动"),
    "Inicio con Windows activado": ("Start with Windows turned on", "已开启随 Windows 启动"),
    "Inicio con Windows desactivado": ("Start with Windows turned off", "已关闭随 Windows 启动"),
    "Configurando inicio con Windows…": ("Setting up start with Windows…", "正在设置随 Windows 启动…"),
    "Refrescando iconos de Windows…": ("Refreshing Windows icons…", "正在刷新 Windows 图标…"),
    "Caché de iconos de Explorer refrescada": ("Explorer icon cache refreshed", "资源管理器图标缓存已刷新"),

    # ------------------------------------------------------------------ estilos, temas y editor
    "Estilo guardado: {name}": ("Style saved: {name}", "样式已保存：{name}"),
    "Estilo guardado. Pulsa «Reaplicar a todos» para actualizar la barra.":
        ("Style saved. Click “Reapply to all” to update the taskbar.", "样式已保存。点击“重新应用到全部”以更新任务栏。"),
    "Estilo eliminado: {name}": ("Style deleted: {name}", "样式已删除：{name}"),
    "¿Borrar «{name}»?\n\nSe guarda una copia en backups\\styles por si quieres recuperarlo.":
        ("Delete “{name}”?\n\nA copy is kept in backups\\styles in case you want it back.", "删除“{name}”？\n\n副本会保存在 backups\\styles 中，以便需要时恢复。"),
    "El editor personaliza el pack Mono. Para recolorear este pack usa Temas/Paletas.":
        ("The editor customizes the Mono pack. To recolor this pack, use Themes/Palettes.", "编辑器用于自定义 Mono 图标包。要为此图标包重新着色，请使用“主题/配色”。"),
    "Seguir tema de Windows: {state} (ahora {mode})": ("Follow Windows theme: {state} (now {mode})", "跟随 Windows 主题：{state}（当前为{mode}）"),
    "El watcher pondrá «{name}» en la barra en unos segundos":
        ("The watcher will put “{name}” on the taskbar in a few seconds", "监视器将在几秒钟内把“{name}”应用到任务栏"),
    "Tema {mode}: {name}": ("{mode} theme: {name}", "{mode}主题：{name}"),
    "Editor de estilos": ("Style editor", "样式编辑器"),
    "Nombre": ("Name", "名称"),
    "Colores": ("Colors", "颜色"),
    "Forma": ("Shape", "形状"),
    "Relleno": ("Fill", "填充"),
    "Borde": ("Border", "边框"),
    "Símbolo": ("Symbol", "符号"),
    "Margen": ("Margin", "边距"),
    "Radio de las esquinas": ("Corner radius", "圆角半径"),
    "Grosor del borde": ("Border width", "边框粗细"),
    "Tamaño del símbolo": ("Symbol size", "符号大小"),
    "Opacidad del símbolo": ("Symbol opacity", "符号不透明度"),
    "Borde = acento de Windows": ("Border = Windows accent", "边框 = Windows 强调色"),
    "Relleno transparente": ("Transparent fill", "透明填充"),
    "«accent» usa el color de acento de Windows ({color}) y se actualiza si lo cambias.":
        ("“accent” uses the Windows accent color ({color}) and updates if you change it.", "“accent”使用 Windows 强调色（{color}），更改后会自动更新。"),
    "{name} (mío)": ("{name} (mine)", "{name}（我的）"),
    "Mi estilo": ("My style", "我的样式"),
    "Estilo propio basado en {name}.": ("Custom style based on {name}.", "基于 {name} 的自定义样式。"),
    "Elegir color": ("Choose color", "选择颜色"),
    "Eliminar": ("Delete", "删除"),
    "Eliminar estilo": ("Delete style", "删除样式"),
    "¿Eliminar «{name}»? Se guarda una copia en backups\\styles.":
        ("Delete “{name}”? A copy is kept in backups\\styles.", "删除“{name}”？副本会保存在 backups\\styles 中。"),
    "Guardar": ("Save", "保存"),
    "Guardar como nuevo": ("Save as new", "另存为新样式"),
    "Guardar estilo": ("Save style", "保存样式"),
    "No se pudo guardar": ("Couldn't save", "无法保存"),
    "No se pudo eliminar": ("Couldn't delete", "无法删除"),
    "id de estilo no válido": ("Invalid style id", "样式 ID 无效"),
    "Ese id pertenece a un estilo incluido": ("That id belongs to a built-in style", "该 ID 属于内置样式"),
    "Solo se pueden borrar estilos propios": ("Only custom styles can be deleted", "只能删除自定义样式"),
    "Color no válido: {value}": ("Invalid color: {value}", "颜色无效：{value}"),

    # ------------------------------------------------------------------ símbolos y packs
    "Símbolo para {app}": ("Symbol for {app}", "{app} 的符号"),
    "Símbolos": ("Symbols", "符号"),
    "Imágenes": ("Images", "图片"),
    "Símbolo propio para {app}: {file}": ("Custom symbol for {app}: {file}", "{app} 的自定义符号：{file}"),
    "Símbolo importado. Pulsa «Aplicar a la barra» para verlo en la barra.":
        ("Symbol imported. Click “Apply to taskbar” to see it on the taskbar.", "符号已导入。点击“应用到任务栏”即可在任务栏上看到。"),
    "Símbolo importado.": ("Symbol imported.", "符号已导入。"),
    "Importando símbolo…": ("Importing symbol…", "正在导入符号…"),
    "Exportar pack": ("Export pack", "导出图标包"),
    "Importar pack": ("Import pack", "导入图标包"),
    "Pack de Transmuta": ("Transmuta pack", "Transmuta 图标包"),
    "Exportando pack · {index}/{total} · {name}": ("Exporting pack · {index}/{total} · {name}", "正在导出图标包 · {index}/{total} · {name}"),
    "Pack exportado: {file} · {icons} iconos, {styles} estilos propios":
        ("Pack exported: {file} · {icons} icons, {styles} custom styles", "图标包已导出：{file} · {icons} 个图标，{styles} 个自定义样式"),
    "Pack exportado en {path}": ("Pack exported to {path}", "图标包已导出到 {path}"),
    "Exportando pack…": ("Exporting pack…", "正在导出图标包…"),
    "Estilo: {name}": ("Style: {name}", "样式：{name}"),
    "Estilos propios: {styles} · Símbolos: {glyphs} · Siluetas elegidas: {masks}":
        ("Custom styles: {styles} · Symbols: {glyphs} · Chosen silhouettes: {masks}", "自定义样式：{styles} · 符号：{glyphs} · 已选剪影：{masks}"),
    "Se instalarán sus estilos y símbolos.\n\n¿Quieres además aplicar su estilo a toda la barra?\n(Sí = instalar y aplicar · No = solo instalar)":
        ("Its styles and symbols will be installed.\n\nDo you also want to apply its style to the whole taskbar?\n(Yes = install and apply · No = install only)",
         "将安装其中的样式和符号。\n\n是否同时将其样式应用到整个任务栏？\n（是 = 安装并应用 · 否 = 仅安装）"),
    "Pack importado: {styles} estilos, {glyphs} símbolos, {masks} siluetas":
        ("Pack imported: {styles} styles, {glyphs} symbols, {masks} silhouettes", "图标包已导入：{styles} 个样式，{glyphs} 个符号，{masks} 个剪影"),
    "Omitido: {item}": ("Skipped: {item}", "已跳过：{item}"),
    "Importando pack…": ("Importing pack…", "正在导入图标包…"),
    "El zip no es un pack de Transmuta": ("The zip isn't a Transmuta pack", "此 zip 不是 Transmuta 图标包"),
    "El zip no es un pack de Transmuta (falta manifest.json)": ("The zip isn't a Transmuta pack (manifest.json is missing)", "此 zip 不是 Transmuta 图标包（缺少 manifest.json）"),
    "El pack es de una versión más nueva de Transmuta": ("The pack is from a newer version of Transmuta", "此图标包来自更新版本的 Transmuta"),
    "El pack es demasiado grande": ("The pack is too large", "图标包过大"),

    # ------------------------------------------------------------------ aplicar, restaurar, exportar
    "Esta aplicación no está anclada a la barra de tareas": ("This app isn't pinned to the taskbar", "此应用未固定到任务栏"),
    "Icono aplicado a {app} · {style}": ("Icon applied to {app} · {style}", "已为 {app} 应用图标 · {style}"),
    "Icono aplicado. Copia del acceso: {path}": ("Icon applied. Shortcut backup: {path}", "图标已应用。快捷方式备份：{path}"),
    "Aplicando icono a {app}…": ("Applying icon to {app}…", "正在为 {app} 应用图标…"),
    "Se restaurará el acceso original de {app}.\n\nLa app quedará excluida del watcher para que no vuelva a cambiar el icono. Puedes desmarcar la exclusión cuando quieras.\n\n¿Continuar?":
        ("The original shortcut for {app} will be restored.\n\nThe app will be excluded from the watcher so the icon isn't changed again. You can clear the exclusion at any time.\n\nContinue?",
         "将恢复 {app} 的原始快捷方式。\n\n该应用会被从监视器中排除，以免图标再次被更改。你可以随时取消排除。\n\n继续吗？"),
    "Icono original restaurado: {app} (excluida del watcher)": ("Original icon restored: {app} (excluded from the watcher)", "已恢复原始图标：{app}（已从监视器中排除）"),
    "Icono original restaurado": ("Original icon restored", "已恢复原始图标"),
    "Restaurando {app}…": ("Restoring {app}…", "正在恢复 {app}…"),
    "{app}: excluida del watcher": ("{app}: excluded from the watcher", "{app}：已从监视器中排除"),
    "{app}: incluida de nuevo en el watcher": ("{app}: back in the watcher", "{app}：已重新加入监视器"),
    "Exportar icono": ("Export icon", "导出图标"),
    "Icono de Windows (12 tamaños)": ("Windows icon (12 sizes)", "Windows 图标（12 种尺寸）"),
    "Exportado: {file}": ("Exported: {file}", "已导出：{file}"),
    "Exportado en {path}": ("Exported to {path}", "已导出到 {path}"),
    "Exportando…": ("Exporting…", "正在导出…"),
    "Aplicar a toda la barra": ("Apply to the whole taskbar", "应用到整个任务栏"),
    "Con el tema {mode} de Windows, el watcher usará «{name}» y se aplicará a los anclajes no excluidos ({count} reconocidos en el inventario, más los que no lo estén).":
        ("With the Windows {mode} theme, the watcher will use “{name}” and it will be applied to every pin that isn't excluded ({count} recognized in the inventory, plus any that aren't).",
         "在 Windows {mode}主题下，监视器将使用“{name}”，并应用到所有未排除的固定项（清单中识别到 {count} 个，以及未识别的固定项）。"),
    "El watcher usará «{name}» a partir de ahora y se aplicará a los anclajes no excluidos ({count} reconocidos en el inventario, más los que no lo estén).":
        ("From now on the watcher will use “{name}”, and it will be applied to every pin that isn't excluded ({count} recognized in the inventory, plus any that aren't).",
         "从现在起监视器将使用“{name}”，并应用到所有未排除的固定项（清单中识别到 {count} 个，以及未识别的固定项）。"),
    "Aplicando {style} · {index}/{total} · {name}": ("Applying {style} · {index}/{total} · {name}", "正在应用 {style} · {index}/{total} · {name}"),
    "{style} aplicado a {applied}/{total} anclajes": ("{style} applied to {applied}/{total} pins", "{style} 已应用到 {applied}/{total} 个固定项"),
    "Barra actualizada": ("Taskbar updated", "任务栏已更新"),
    " con {count} errores": (" with {count} errors", "，出现 {count} 个错误"),
    "Aplicando {style} a la barra…": ("Applying {style} to the taskbar…", "正在将 {style} 应用到任务栏…"),
    "No hay una copia del acceso original para este anclaje": ("There's no copy of the original shortcut for this pin", "此固定项没有原始快捷方式的副本"),

    # ------------------------------------------------------------------ bandeja y avisos del watcher
    "Abrir Transmuta": ("Open Transmuta", "打开 Transmuta"),
    "Pausar watcher": ("Pause watcher", "暂停监视器"),
    "Reanudar watcher": ("Resume watcher", "恢复监视器"),
    "Cerrar el watcher": ("Quit the watcher", "退出监视器"),
    "en pausa": ("paused", "已暂停"),
    "{custom}/{total} iconos": ("{custom}/{total} icons", "{custom}/{total} 个图标"),
    "Icono aplicado": ("Icon applied", "图标已应用"),
    "{count} iconos aplicados": ("{count} icons applied", "已应用 {count} 个图标"),
    "No se pudo aplicar el icono": ("Couldn't apply the icon", "无法应用图标"),
    "revisa el registro en Transmuta": ("check the log in Transmuta", "请在 Transmuta 中查看日志"),
    "Estilo de la barra actualizado": ("Taskbar style updated", "任务栏样式已更新"),
    "{style} · {count} iconos": ("{style} · {count} icons", "{style} · {count} 个图标"),
    "Ya se está aplicando un estilo a la barra; inténtalo en unos segundos":
        ("A style is already being applied to the taskbar; try again in a few seconds", "正在为任务栏应用样式，请几秒钟后重试"),

    # ------------------------------------------------------------------ instalador y desinstalación
    "Instalar Transmuta {version}": ("Install Transmuta {version}", "安装 Transmuta {version}"),
    "Versión {version} · transmuta los iconos de tu barra de tareas":
        ("Version {version} · transmutes your taskbar icons", "版本 {version} · 转换你的任务栏图标"),
    "Carpeta de instalación": ("Install folder", "安装文件夹"),
    "Cambiar…": ("Change…", "更改…"),
    "Acceso directo en el escritorio": ("Desktop shortcut", "桌面快捷方式"),
    "Iniciar el watcher con Windows (aplica tu pack a los nuevos anclajes)":
        ("Start the watcher with Windows (applies your pack to newly pinned apps)", "随 Windows 启动监视器（为新固定的应用应用你的图标包）"),
    "Abrir Transmuta al terminar": ("Open Transmuta when done", "完成后打开 Transmuta"),
    "Se instala solo para tu usuario y no necesita permisos de administrador. Tus ajustes se guardan en %LOCALAPPDATA%\\Transmuta.":
        ("Installs for your user only and doesn't need administrator rights. Your settings are kept in %LOCALAPPDATA%\\Transmuta.",
         "仅为当前用户安装，无需管理员权限。你的设置保存在 %LOCALAPPDATA%\\Transmuta 中。"),
    "Listo para instalar": ("Ready to install", "准备安装"),
    "Instalar": ("Install", "安装"),
    "Terminar": ("Finish", "完成"),
    "Preparando la carpeta…": ("Preparing the folder…", "正在准备文件夹…"),
    "Cerrando la versión anterior…": ("Closing the previous version…", "正在关闭旧版本…"),
    "Copiando archivos… {index}/{total}": ("Copying files… {index}/{total}", "正在复制文件… {index}/{total}"),
    "La instalación no contiene Transmuta.exe": ("The installation doesn't contain Transmuta.exe", "安装内容中缺少 Transmuta.exe"),
    "Registrando la aplicación…": ("Registering the app…", "正在注册应用…"),
    "Creando accesos directos…": ("Creating shortcuts…", "正在创建快捷方式…"),
    "Configurando el inicio con Windows…": ("Setting up start with Windows…", "正在设置随 Windows 启动…"),
    "Transmuta: aplica el pack elegido a los nuevos anclajes": ("Transmuta: applies the chosen pack to newly pinned apps", "Transmuta：为新固定的应用应用所选图标包"),
    "Instalación completada": ("Installation complete", "安装完成"),
    "Transmuta está instalado en {path}": ("Transmuta is installed in {path}", "Transmuta 已安装到 {path}"),
    "No se pudo crear el acceso {name}: {error}": ("Couldn't create the shortcut {name}: {error}", "无法创建快捷方式 {name}：{error}"),
    "Desinstalar Transmuta": ("Uninstall Transmuta", "卸载 Transmuta"),
    "¿Quieres desinstalar Transmuta?": ("Do you want to uninstall Transmuta?", "要卸载 Transmuta 吗？"),
    "¿Borrar también tus ajustes, estilos propios e iconos generados?\n\nSi los borras, los anclajes vuelven a su icono original. Si los conservas, la barra se queda como está y Transmuta los recuperará si lo vuelves a instalar.":
        ("Also delete your settings, custom styles and generated icons?\n\nIf you delete them, your pins go back to their original icons. If you keep them, the taskbar stays as it is and Transmuta will pick them up again if you reinstall it.",
         "是否同时删除你的设置、自定义样式和生成的图标？\n\n如果删除，固定项将恢复为原始图标。如果保留，任务栏将保持现状，重新安装 Transmuta 后会继续使用它们。"),
    "Esta copia de Transmuta no está instalada (es portable): basta con borrar su carpeta.":
        ("This copy of Transmuta isn't installed (it's portable): just delete its folder.", "此 Transmuta 副本未安装（是便携版）：直接删除其文件夹即可。"),
    "Transmuta se ha desinstalado.": ("Transmuta has been uninstalled.", "Transmuta 已卸载。"),
    "Tus ajustes siguen en {path}.": ("Your settings are still in {path}.", "你的设置仍保存在 {path} 中。"),

    # ------------------------------------------------------------------ packs y estilos incluidos
    "Mono": ("Mono", "Mono"),
    "Mono Dark": ("Mono Dark", "Mono 深色"),
    "Dark": ("Dark", "深色"),
    "Diseño original: negro puro, marco blanco y símbolo blanco.":
        ("The original design: pure black, white frame and white symbol.", "原始设计：纯黑底、白色边框和白色符号。"),
    "Mono Light": ("Mono Light", "Mono 浅色"),
    "Light": ("Light", "浅色"),
    "Inversión luminosa: fondo claro, marco oscuro y símbolo oscuro.":
        ("Bright inversion: light background, dark frame and dark symbol.", "明亮反转：浅色背景、深色边框和深色符号。"),
    "Outline": ("Outline", "轮廓"),
    "Contorno blanco sin relleno de tile para una apariencia más ligera.":
        ("White outline with no tile fill for a lighter look.", "白色轮廓、无图块填充，外观更轻盈。"),
    "Soft Gray": ("Soft Gray", "柔灰"),
    "Grises suaves, esquinas más redondeadas y símbolo ligeramente menor.":
        ("Soft grays, rounder corners and a slightly smaller symbol.", "柔和的灰色、更圆的边角和稍小的符号。"),
    "Accent Frame": ("Accent Frame", "强调色边框"),
    "Fondo oscuro neutro con el color de acento de Windows en el marco (se actualiza si lo cambias).":
        ("Neutral dark background with the Windows accent color on the frame (updates if you change it).",
         "中性深色背景，边框使用 Windows 强调色（更改强调色后自动更新）。"),
    "Retro 95": ("Retro 95", "Retro 95"),
    "Retro 95 Botón": ("Retro 95 Button", "Retro 95 按钮"),
    "Botón": ("Button", "按钮"),
    "El icono en pixel art dentro de un botón gris de Windows 95.": ("The icon in pixel art inside a gray Windows 95 button.", "像素风图标，置于 Windows 95 灰色按钮中。"),
    "Retro 95 Color": ("Retro 95 Color", "Retro 95 彩色"),
    "Color": ("Color", "彩色"),
    "Pixel art con los colores de cada app en paleta Windows 95, contorno negro, luz y sombra.":
        ("Pixel art in each app's colors using the Windows 95 palette, with a black outline, highlights and shadow.",
         "使用 Windows 95 调色板呈现各应用颜色的像素画，带黑色轮廓、高光和阴影。"),
    "Retro 95 Vapor": ("Retro 95 Vapor", "Retro 95 蒸汽波"),
    "Vapor": ("Vapor", "蒸汽波"),
    "Windows 95 vaporwave: el icono recoloreado en rosa, cian y morado sobre un botón rosa.":
        ("Windows 95 vaporwave: the icon recolored in pink, cyan and purple on a pink button.", "Windows 95 蒸汽波：图标以粉色、青色和紫色重新着色，置于粉色按钮上。"),
    "Synthwave": ("Synthwave", "Synthwave"),
    "Synthwave Atardecer": ("Synthwave Sunset", "Synthwave 日落"),
    "Atardecer": ("Sunset", "日落"),
    "Cielo morado, rejilla de neón y símbolo con degradado de atardecer.":
        ("Purple sky, neon grid and a symbol with a sunset gradient.", "紫色天空、霓虹网格，符号带日落渐变。"),
    "Synthwave Miami": ("Synthwave Miami", "Synthwave 迈阿密"),
    "Miami": ("Miami", "迈阿密"),
    "Turquesa y rosa sobre noche azul.": ("Turquoise and pink on a blue night.", "蓝色夜空上的青绿色与粉色。"),
    "Dot Matrix": ("Dot Matrix", "点阵"),
    "Dot Matrix Noche": ("Dot Matrix Night", "点阵 夜间"),
    "Noche": ("Night", "夜间"),
    "Matriz de puntos blancos sobre negro, con un punto rojo de acento.":
        ("A matrix of white dots on black, with one red accent dot.", "黑底白色点阵，带一个红色强调点。"),
    "Dot Matrix Día": ("Dot Matrix Day", "点阵 日间"),
    "Día": ("Day", "日间"),
    "Puntos negros sobre blanco, para barras claras.": ("Black dots on white, for light taskbars.", "白底黑点，适合浅色任务栏。"),
    "Tela": ("Tela", "Tela"),
    "Color de la app": ("App color", "应用颜色"),
    "Superelipse plana con el color de cada app y sombra larga.": ("A flat squircle in each app's color with a long shadow.", "使用各应用颜色的扁平超椭圆，带长阴影。"),
    "Línea": ("Line", "线条"),
    "Línea Claro": ("Line Light", "线条 浅色"),
    "Contorno fino sin fondo, como los iconos de línea de Windows 10.": ("A thin outline with no background, like the Windows 10 line icons.", "无背景的细轮廓，类似 Windows 10 的线条图标。"),
    "Línea Oscuro": ("Line Dark", "线条 深色"),
    "Contorno oscuro para barras claras.": ("A dark outline for light taskbars.", "深色轮廓，适合浅色任务栏。"),
    "Línea Con acento": ("Line Accent", "线条 强调色"),
    "Con acento": ("Accent", "强调色"),
    "Contorno fino con un punto de color.": ("A thin outline with a dot of color.", "带一个彩色点的细轮廓。"),
    "Sweet": ("Sweet", "Sweet"),
    "Sweet Pastel": ("Sweet Pastel", "Sweet 粉彩"),
    "Pastel": ("Pastel", "粉彩"),
    "Caramelo pastel: círculo brillante y símbolo con sombra suave.": ("Pastel candy: a glossy circle and a symbol with a soft shadow.", "粉彩糖果：光泽圆形，符号带柔和阴影。"),
    "Sweet Menta": ("Sweet Mint", "Sweet 薄荷"),
    "Menta": ("Mint", "薄荷"),
    "Menta y melocotón.": ("Mint and peach.", "薄荷与蜜桃。"),
    "Metro": ("Metro", "Metro"),
    "Mosaico plano de Windows 8/10 con el color de cada app.": ("A flat Windows 8/10 tile in each app's color.", "Windows 8/10 风格的扁平磁贴，使用各应用的颜色。"),

    # ------------------------------------------------------------------ temas y paletas
    "Something": ("Something", "Something"),
    "Monocromo, líneas de 1px y rojo de señal. El tema de la casa.": ("Monochrome, 1px lines and signal red. The house theme.", "单色、1 像素线条和信号红。本家主题。"),
    "Omnia": ("Omnia", "Omnia"),
    "Tinta profunda y aurora.": ("Deep ink and aurora.", "深邃墨色与极光。"),
    "Cristal": ("Glass", "玻璃"),
    "Vidrio esmerilado sobre luz de colores.": ("Frosted glass over colored light.", "彩色光线上的磨砂玻璃。"),
    "Neo-brutal": ("Neo-brutal", "新粗野"),
    "Bordes gruesos y sombras duras.": ("Thick borders and hard shadows.", "粗边框与硬阴影。"),
    "Terminal": ("Terminal", "终端"),
    "Fósforo verde y monoespaciada.": ("Green phosphor and monospace.", "绿色荧光与等宽字体。"),
    "Nórdico": ("Nordic", "北欧"),
    "Azules árticos, calma total.": ("Arctic blues, total calm.", "极地蓝调，宁静至极。"),
    "Papiro": ("Papyrus", "莎草纸"),
    "Pergamino, tinta y serifas latinas.": ("Parchment, ink and Latin serifs.", "羊皮纸、墨水与拉丁衬线。"),
    "Ácido": ("Acid", "酸性"),
    "Lima eléctrica y alto voltaje.": ("Electric lime and high voltage.", "电光青柠与高压能量。"),
    "Crepúsculo": ("Twilight", "暮光"),
    "Atardecer synthwave.": ("A synthwave sunset.", "合成波日落。"),
    "Alto contraste": ("High contrast", "高对比度"),
    "Máxima legibilidad (WCAG AAA).": ("Maximum legibility (WCAG AAA).", "最高可读性（WCAG AAA）。"),
    "Odysseus": ("Odysseus", "Odysseus"),
    "El tema de Odysseus: cian sobre pizarra, coral y monoespaciada.": ("The Odysseus theme: cyan on slate, coral and monospace.", "Odysseus 主题：石板底上的青色、珊瑚色与等宽字体。"),
    "Medianoche": ("Midnight", "午夜"),
    "Gris de GitHub de noche; papel crema de día.": ("GitHub gray by night; cream paper by day.", "夜间为 GitHub 灰，日间为奶油色纸张。"),
    "Ciberpunk": ("Cyberpunk", "赛博朋克"),
    "Cian neón y magenta sobre negro.": ("Neon cyan and magenta on black.", "黑底上的霓虹青与品红。"),
    "Retrowave": ("Retrowave", "复古波"),
    "Azul noche ochentero y rosa de neón.": ("Eighties night blue and neon pink.", "八十年代夜蓝与霓虹粉。"),
    "Bosque": ("Forest", "森林"),
    "Verdes de musgo y helecho.": ("Moss and fern greens.", "苔藓绿与蕨类绿。"),
    "Océano": ("Ocean", "海洋"),
    "Azul abisal con estrellas.": ("Abyssal blue with stars.", "缀满星光的深海蓝。"),
    "Ume": ("Ume", "梅"),
    "Ciruelo japonés: berenjena y flor rosa.": ("Japanese plum: aubergine and pink blossom.", "日本梅花：茄紫与粉色花朵。"),
    "Cobre": ("Copper", "铜"),
    "Madera oscura y metal pulido.": ("Dark wood and polished metal.", "深色木材与抛光金属。"),
    "Fósforo": ("Phosphor", "磷光"),
    "Verde de terminal con un flujo de partículas.": ("Terminal green with a stream of particles.", "终端绿色，伴随粒子流。"),
    "Órganos": ("Organs", "器官"),
    "Negro sangre y hueso, como un gabinete de anatomía.": ("Blood black and bone, like an anatomy cabinet.", "血黑与骨白，宛如解剖陈列柜。"),
    "Lavanda": ("Lavender", "薰衣草"),
    "Lila claro y tinta violeta.": ("Light lilac and violet ink.", "浅丁香紫与紫罗兰墨色。"),
    "Grafito": ("Graphite", "石墨"),
    "Grises neutros de chat, sin color.": ("Neutral chat grays, no color.", "中性的聊天灰，不带色彩。"),
    "Arcilla": ("Clay", "陶土"),
    "Gris cálido y terracota.": ("Warm gray and terracotta.", "暖灰与赤陶色。"),
    "Sakura": ("Sakura", "樱花"),
    "Rosa pastel con chispas.": ("Pastel pink with sparkles.", "带闪光的粉彩粉。"),

    # ------------------------------------------------------------------ opciones y actualizaciones
    "Opciones": ("Options", "选项"),
    "Opciones…": ("Options…", "选项…"),
    "Idioma, inicio con Windows, bandeja, avisos y actualizaciones":
        ("Language, start with Windows, tray, notifications and updates", "语言、随 Windows 启动、托盘、通知和更新"),
    "Inicio, bandeja y avisos…": ("Startup, tray and notifications…", "启动、托盘和通知…"),
    "General": ("General", "常规"),
    "Pedir confirmación antes de aplicar a toda la barra": ("Ask before applying to the whole taskbar", "应用到整个任务栏前先确认"),
    "El watcher arranca al iniciar sesión y aplica tu pack a las apps que anclas.":
        ("The watcher starts when you sign in and applies your pack to the apps you pin.", "登录时启动监视器，并为你固定的应用应用你的图标包。"),
    "Datos": ("Data", "数据"),
    "Abrir registro": ("Open log", "打开日志"),
    "Actualizaciones": ("Updates", "更新"),
    "Versión {version}": ("Version {version}", "版本 {version}"),
    "Buscar actualizaciones": ("Check for updates", "检查更新"),
    "Buscar actualizaciones al iniciar (próximamente)": ("Check for updates at startup (coming soon)", "启动时检查更新（即将推出）"),
    "Acerca de": ("About", "关于"),
    "Transmuta está hecha con vibecoding: programada conversando con Claude (Anthropic), revisando y probando cada cambio.":
        ("Transmuta is vibecoded: built by talking it through with Claude (Anthropic), reviewing and testing every change.",
         "Transmuta 采用 vibecoding 方式开发：与 Claude（Anthropic）对话编写，并审查和测试每一处改动。"),
    "No se pudo comprobar si hay actualizaciones: {error}": ("Couldn't check for updates: {error}", "无法检查更新：{error}"),
    "Hay una versión nueva: {version}. ¿Abrir la página de descarga?":
        ("A new version is available: {version}. Open the download page?", "有新版本可用：{version}。要打开下载页面吗？"),
    "Tienes la última versión ({version})": ("You have the latest version ({version})", "你使用的是最新版本（{version}）"),
    "Abriendo la página de versiones…": ("Opening the releases page…", "正在打开版本页面…"),
    "La búsqueda de actualizaciones llegará pronto.\n\nDe momento, descarga la última versión desde la página del proyecto. Tus ajustes se conservan al actualizar.":
        ("Update checking is coming soon.\n\nFor now, download the latest version from the project page. Your settings are kept when you update.",
         "检查更新功能即将推出。\n\n目前请从项目页面下载最新版本。更新时会保留你的设置。"),

    # ------------------------------------------------------------------ escaneo y accesos especiales
    "Juegos": ("Games", "游戏"),
    "No se reconoce el icono original de «{name}»: se deja como está":
        ("Can't tell what the original icon of “{name}” is: leaving it as it is", "无法识别“{name}”的原始图标：保持不变"),
    "Sin cambios (no se reconoce su icono original): {names}":
        ("Unchanged (original icon not recognized): {names}", "未更改（无法识别原始图标）：{names}"),

    # ------------------------------------------------------------------ apps de la Store
    "○ Anclada como app de la Store": ("○ Pinned as a Store app", "○ 已作为应用商店应用固定"),
    "Crear acceso para anclar…": ("Create shortcut to pin…", "创建用于固定的快捷方式…"),
    "Acceso para anclar creado: {path}": ("Shortcut to pin created: {path}", "已创建用于固定的快捷方式：{path}"),
    "Se abrirá la carpeta con «{name}». Haz clic derecho sobre él y elige «Anclar a la barra de tareas» (en Windows 11 puede estar dentro de «Mostrar más opciones»).":
        ("A folder with “{name}” will open. Right-click it and choose “Pin to taskbar” (on Windows 11 it may be under “Show more options”).",
         "将打开包含“{name}”的文件夹。右键单击它并选择“固定到任务栏”（在 Windows 11 中可能位于“显示更多选项”中）。"),
    "Antes, quita de la barra el anclaje que ya tienes de {app}, para no verlo dos veces.":
        ("First unpin the {app} you already have on the taskbar, so it doesn't appear twice.", "请先取消固定任务栏上已有的 {app}，以免出现两个。"),
    "Desde ese momento Transmuta la reconoce como anclada y la cambia con el resto de la barra.":
        ("From then on Transmuta recognizes it as pinned and restyles it with the rest of the taskbar.", "此后 Transmuta 会将其识别为已固定，并与任务栏上的其他图标一起更改。"),
    "Anclar {app}": ("Pin {app}", "固定 {app}"),
    "Creando acceso para {app}…": ("Creating shortcut for {app}…", "正在为 {app} 创建快捷方式…"),
    "Al abrir {app}, su ventana aparece en ese mismo botón, con el icono de Transmuta.":
        ("When you open {app}, its window appears on that same button, with the Transmuta icon.", "打开 {app} 时，其窗口会出现在同一个按钮上，并使用 Transmuta 图标。"),
    # 0.6.0: «Aplicar a todos» destacado, Revertir y silueta que se mantiene
    'No hay ningún cambio que revertir':
        ("There's no change to revert", '没有可以撤销的更改'),
    'Aplica el pack, la paleta y la silueta que estás viendo a todos los anclajes no excluidos (Ctrl+Mayús+Intro).':
        ('Applies the pack, palette and silhouette you are viewing to every pin that is not excluded (Ctrl+Shift+Enter).', '将你正在查看的图标包、配色和轮廓应用到所有未排除的固定项（Ctrl+Shift+Enter）。'),
    'Deshace el último cambio en la barra (aplicar, aplicar a todos o restaurar) (Ctrl+Z).':
        ('Undoes the last change to the taskbar (apply, apply to all or restore) (Ctrl+Z).', '撤销任务栏上的上一次更改（应用、全部应用或还原）（Ctrl+Z）。'),
    'Tema de Windows':
        ('Windows theme', 'Windows 主题'),
    'Aplicar a {app}':
        ('Apply to {app}', '应用到 {app}'),
    'Restaurar {app}':
        ('Restore {app}', '还原 {app}'),
    'Aplicar a todos':
        ('Apply to all', '全部应用'),
    'Aplicar «{name}» con tema {mode}':
        ('Apply “{name}” with {mode} theme', '在{mode}主题下应用“{name}”'),
    'Aplicar «{name}» a todos':
        ('Apply “{name}” to all', '将“{name}”应用到全部'),
    'Revertir al estado anterior':
        ('Revert to previous state', '恢复到之前的状态'),
    'La barra volverá a como estaba antes de «{what}» ({time}): iconos, estilo y siluetas.\n\n¿Continuar?':
        ('The taskbar will go back to how it was before “{what}” ({time}): icons, style and silhouettes.\n\nContinue?', '任务栏将恢复到“{what}”（{time}）之前的状态：图标、样式和轮廓。\n\n是否继续？'),
    'Barra revertida a antes de «{what}»: {count} iconos':
        ('Taskbar reverted to before “{what}”: {count} icons', '任务栏已恢复到“{what}”之前：{count} 个图标'),
    'Barra revertida':
        ('Taskbar reverted', '任务栏已恢复'),
    'Revirtiendo la barra…':
        ('Reverting the taskbar…', '正在恢复任务栏…'),
    'Aplicar este estilo a todos':
        ('Apply this style to all', '将此样式应用到全部'),
    'No se pudo guardar el estado para revertir: {error}':
        ('Could not save the state for reverting: {error}', '无法保存用于恢复的状态：{error}'),
    'Ya no están anclados (no se vuelven a anclar): {names}':
        ('No longer pinned (they are not pinned again): {names}', '已不再固定（不会重新固定）：{names}'),
    'Revertir ({what}, {time})':
        ('Revert ({what}, {time})', '恢复（{what}，{time}）'),
    'Si no te gusta, «Revertir» deja la barra como estaba. ¿Continuar?':
        ("If you don't like it, “Revert” puts the taskbar back as it was. Continue?", '如果不满意，“恢复”可将任务栏还原。是否继续？'),
    'Auto elige la silueta más legible a 32 px. Tu elección se mantiene al pasar a otro icono, para ver cómo queda en todos; cada app la guarda al aplicarla. Un SVG/PNG importado es solo de su app.':
        ('Auto picks the most legible silhouette at 32 px. Your choice stays when you move to another icon, so you can see how it looks on all of them; each app saves it when you apply it. An imported SVG/PNG belongs to its app only.', '“自动”会选择在 32 像素下最清晰的轮廓。切换到其他图标时会保留你的选择，方便查看在所有图标上的效果；应用时每个应用都会保存它。导入的 SVG/PNG 仅属于对应的应用。'),
    'La silueta «{mask}» también se usará en todos.':
        ('The “{mask}” silhouette will also be used on all of them.', '“{mask}”轮廓也将用于全部图标。'),
    'Memoria del watcher: {mb} MB (funciona aunque cierres esta ventana)':
        ('Watcher memory: {mb} MB (it keeps running if you close this window)', '监视器内存：{mb} MB（关闭此窗口后仍会运行）'),
}

# WalkSim Mobility: instalador y actualizaciones Windows x64

Descargue el .exe de [Releases](https://github.com/VanLinux/walksim-mobility/releases/latest).
Incluye Python 3.12, PySide6/Qt, Matplotlib, NumPy, fuentes Latin Modern y SUMO 1.28.0
con sus DLL, datos, herramientas, fuentes y licencias. No requiere Internet para
instalar o simular, ni privilegios de administrador, ni cambios de PATH.
No incluye LaTeX. Compile los informes en Overleaf.

## Auditoría de las publicaciones históricas

| Versión pública | Etiqueta | SHA256 del .exe |
|---|---|---|
| 3.4.2 | windows-v3.4.2 | `7e4ef489bba7a31500fe51dbcd69d53e32ccc7d89b2289a97fe8662929899398` |
| 3.5.0 | windows-v3.5.0 | `850984c0f1bb9a0e931f33527e42215911a79ec74de4a03107bda511015d4950` |

Se recuperaron los archivos de las dos etiquetas exactas: commits f0e1989 y
1da4cc1 respectivamente. Ambas usan Inno Setup 6, PyInstaller en modo carpeta,
Python 3.12 y SUMO 1.28.0. No son instaladores NSIS.
Las únicas publicaciones Windows encontradas al iniciar el cambio son esas dos.
Se conserva el AppId `{5747A1D2-BB21-43D9-A66D-B773F41F4E2A}`,
la vista 64 bits de HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall
con subclave AppId + `_is1`, el ámbito por usuario y la ruta predeterminada
`%LOCALAPPDATA%\Programs\WalkSim Mobility`.
El valor InstallLocation conserva cualquier ruta personalizada válida; DisplayName
es WalkSim Mobility (incluye SUMO) y DisplayVersion se actualiza por Inno.
Ejecutable WalkSim.exe, desinstalador unins000.exe, accesos en escritorio e Inicio
y grupo WalkSim Mobility. Se conserva el icono de 3.5.0.
Hasta 3.5.0 Python/Qt se alojaban en _internal y el motor en sumo/bin.
En 3.5.1 ambos se aíslan en _runtime_3.5.1; WalkSim.exe y los accesos siguen en
la ruta raíz histórica. Los paquetes anteriores no están firmados, ni el nuevo;
Windows puede mostrar advertencia.

## Actualización acumulativa y recuperación

Guarde y cierre WalkSim; descargue el instalador completo y ejecútelo.
Reutiliza InstallLocation, impidiendo seleccionar una segunda ruta en la
actualización. El instalador nuevo compara DisplayVersion y la versión del
ejecutable con su propia versión, también en modo silencioso.
Los instaladores históricos ya distribuidos no implementan esa protección;
no los ejecute para degradar una instalación.

El instalador consulta procesos por ruta completa de WalkSim y de su runtime
y motor. No termina procesos, tampoco Python/SUMO ajenos. Si detecta
un bloqueo pide cerrar normalmente y guardar el estudio; vuelva a ejecutarlo.
La aplicación nueva también comprueba el mutex de Inno para evitar arrancar
durante una actualización. Las versiones anteriores no conocían ese mutex;
se vuelve a comprobar la ejecución inmediatamente antes de activar el nuevo exe.

Se usa una carpeta de runtime diferente para cada versión. Inno extrae y
verifica los archivos de su paquete; antes de activar WalkSim.exe se valida
cada archivo del nuevo runtime con el manifiesto SHA256 embebido y la versión
del ejecutable. MoveFileEx con reemplazo y escritura persistente hace el cambio
final del ejecutable principal dentro del mismo volumen. Una interrupción
durante la copia de una versión superior deja el ejecutable anterior intacto.
Ejecute otra vez **el mismo instalador** para completar o reparar la actualización;
la versión en Aplicaciones instaladas puede estar temporalmente desfasada si
se interrumpe después del registro y antes de la activación. No ejecute un
instalador histórico para recuperar el programa.
La reinstalación de una versión repone sus archivos administrados y conserva
el mismo registro y ruta. No se garantiza que un fallo físico del disco pueda
repararse sin otra copia de los archivos.

No se borra ningún runtime histórico automáticamente: quedan inactivos y
registrados para la desinstalación, para no deducir propiedad de archivos por
su nombre o eliminar archivos ajenos. Esto requiere espacio adicional por versión.
Los ejemplos existentes en examples no se sobrescriben. Los archivos personales
con nombres distintos a los componentes administrados, aun en una carpeta
personalizada, quedan intactos. No guarde archivos propios sobre el nombre
de un DLL, exe u otro recurso distribuido. Se recomienda Documentos.
QSettings conserva VanLinux/WalkSim Mobility. No cambia el formato .wksim
ni su lector (esquemas 1, 3, 4, 5, 6, 7 y 8), ni la escritura atómica y respaldo.

## Actualizaciones desde Acerca de

Windows consulta la API oficial de GitHub sólo al pulsar Buscar actualizaciones.
El trabajador no bloquea Qt; hay un límite de espera. La comparación usa
versiones numéricas y exige publicación estable, URL oficial, activo subido
y nombre histórico exacto del instalador. No descarga binarios ni envía
proyectos o datos del analista. Un fallo de red no se confunde con estar al día.
La opción Ir a la descarga abre esa publicación específica. Linux conserva
la actualización manual del código y detección SUMO mediante PATH.

## Construcción reproducible y validación

Scripts: packaging/windows/prepare.py, walksim.spec e installer.iss. El workflow
windows-installer.yml construye en Windows Server 2022 x64 con Python 3.12,
Inno Setup 6, dependencias fijadas y el ZIP oficial de SUMO, verificado
por SHA256. Se incorporan las licencias, el inventario y el código fuente exacto.

En Windows con Python, Git e Inno Setup instalados:

```powershell
python -m pip install -r packaging/windows/requirements-build.txt
python -m pip install -e ".[dev]"
python packaging/windows/prepare.py
python -m PyInstaller --clean --noconfirm packaging/windows/walksim.spec
python packaging/windows/prepare.py --stage
$version = (Get-Content build/windows/build-info.json -Raw | ConvertFrom-Json).version
& "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" "/DAppVersion=$version" packaging/windows/installer.iss
```

La salida está en dist/installer. El workflow prueba instalación limpia
y ambos instaladores anteriores auténticos en una matriz Windows.
Verifica apertura de proyectos previos y tema, ruta con acentos y espacios,
bloqueos, rechazo de downgrade, reinstalación, interrupción de staging,
todos los módulos SUMO, exportación, desinstalación y archivos personales.
Los resultados se guardan en artefactos de diagnóstico de cada ejecución.
El workflow publish-windows.yml sólo publica el artefacto del mismo commit
con construcción y matriz exitosa, verifica SHA256 y adjunta SHA256SUMS.txt
junto al exe. No sustituye una etiqueta publicada.
Las pruebas automatizadas Windows Server 2022 no equivalen a validación
manual en un equipo Windows 11; ésta deberá registrarse separadamente.

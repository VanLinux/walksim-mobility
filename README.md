# WalkSim Mobility

**WalkSim Mobility** es una herramienta ligera para la simulación y el análisis de movilidad peatonal. Su objetivo es permitir que el usuario describa un problema mediante parámetros de ingeniería sencillos mientras **Eclipse SUMO** funciona como motor de microsimulación en segundo plano.

El usuario no necesita editar archivos XML, utilizar NetEdit ni programar escenarios de SUMO.

## Versión 3.5.1 — Actualizaciones acumulativas para Windows

Descargue el instalador completo desde [GitHub Releases](https://github.com/VanLinux/walksim-mobility/releases/latest).
Cierre WalkSim y guarde el estudio; ejecute el instalador sobre la versión existente.
En Windows, **Ayuda → Acerca de WalkSim Mobility → Buscar actualizaciones**
comprueba manualmente la mayor versión estable de Windows con instalador publicado.
Puede abrir la página de descarga; nunca se descarga ni ejecuta una actualización automáticamente.
El instalador incluye SUMO 1.28.0 y bibliotecas de Python/Qt. Consulte
[instalación, recuperación y pruebas de Windows](docs/WINDOWS_INSTALLER.md).

En Fedora/Ubuntu conserve su entorno virtual y SUMO actual. Desde su repositorio
(con cambios locales, revise antes de actualizar):

```bash
git status
git switch main
git pull --ff-only origin main
.venv/bin/python -m pip install -e .
.venv/bin/walksim
```

## Versión 3.5.0 — Terminales y áreas de transferencia

**Terminales** permite analizar zonas y andenes, dimensionar taquillas con fila
común y programar frecuencia, flota y posiciones de atención. El modo avanzado
combina simulación de taquillas por eventos con recorridos SUMO de un recinto
rectangular, salidas por tandas y mapas de densidad por celda.

El módulo incluye un caso demostrativo, alternativas, plantillas CSV, exportación de
indicadores y mapas, guardado `.wksim` e informe `.tex`. Consulta la
[guía de Terminales](docs/TERMINALS.md) para una práctica y los supuestos del modelo.

## Versión 3.4.3 — Inicio, espacios de trabajo e informes

**Inicio** presenta el alcance, los límites y el flujo de trabajo. En **Corredores**
se reúnen Walkway, Resultados del corredor, Corredor libre y Complementarios. Los otros
entornos conservan sus propias entradas y resultados. Una microsimulación correcta de Walkway
abre Resultados del corredor automáticamente.

Un estudio nuevo empieza sin geometría ni aforos ilustrativos. Capture sus datos,
importe un CSV o use **Proyecto → Cargar caso demostrativo**. Cargar presenta los datos;
**Simular caso demostrativo** los ejecuta después. Archivo guarda el estudio completo
en `.wksim` y exporta el informe explicativo del análisis activo en `.tex`.
Para compilar en Overleaf, suba el `.tex` y, si existe, la carpeta `*_figuras` junto a él.

Los botones azules identifican la microsimulación. Puede usar **F11** para ampliar el área
de trabajo o **Ampliar gráfica** para examinar una figura. **Ayuda** enlaza al manual y a Overleaf.

## Versión 3.4.2 — Pestañas y navegación

Todas las ventanas de trabajo, desde Walkway, muestran un resumen breve de sus cálculos y resultados.

Las pestañas conectadas están juntas: **Walkway → Resultados del corredor → Corredor libre → Complementarios**. Dos anillos enlazados identifican estas ventanas; un anillo sencillo identifica los módulos independientes (Accesos y colas, Plaza, Sendero compartido y Cruce semaforizado). La leyenda y los textos al pasar el puntero explican la relación.

- **Walkway → Calcular escenario → Ejecutar microsimulación → Resultados del corredor.** Al terminar correctamente, se abre automáticamente la vista de resultados de ese escenario Walkway, con sus tablas y gráficas existentes.
- **Corredor libre** también abre Resultados del corredor al terminar. La vista indica siempre el origen de los datos y permite volver a su formulario.
- Walkway y Corredor libre conservan datos y mediciones propios. Consultar resultados no transfiere, convierte ni recalcula datos entre ellos.
- **Complementarios** mantiene sus cálculos analíticos y puede preparar algunos casos para Corredor libre mediante su botón existente.
- Archivo → Exportar reporte .tex, desde Resultados del corredor, utiliza el origen mostrado: Walkway o Corredor libre.

Se mantienen los métodos de cálculo y el formato .wksim. [Guía de Walkway](docs/WALKWAY3.md).

## Versión 3.4.1 — Trabajo y reportes por pestaña

- Archivo → Exportar reporte .tex genera únicamente resultados actuales de la pestaña activa, con identificación y analista. En un módulo se incluyen sus alternativas calculadas; Resultados del corredor exporta la ejecución mostrada. Inicio y Proyecto no exportan resultados.
- Se elimina el menú Análisis. Los cálculos y la ejecución de sus datos se realizan con los botones de cada módulo.
- Simulación contiene únicamente **Simular ejemplo**: añade y ejecuta datos ilustrativos del módulo activo, sin reemplazar sus casos. Inicio, Proyecto y Complementarios no tienen microsimulación de ejemplo. El corredor conserva el formulario del usuario y muestra el ejemplo en Resultados del corredor.
- Se distribuye la misma tipografía Latin Modern Roman de MacroNet, con sus licencias, para mantener una presentación consistente sin requerir TeX instalado.
- Ayuda → Acerca de… muestra versión, autor, licencia y **Contacto**, con correo seleccionable, apertura de la aplicación de correo y botón para copiar la dirección. Mantiene la presentación neutral de MacroNet Transport.
- El guardado .wksim sigue conservando el estudio completo. No cambia el esquema del archivo ni las metodologías.

## Versión 3.4.0 — Fase 6: Cruce semaforizado

Un cruce peatonal aislado con ciclo fijo, dos aceras y cuatro resultados principales:
recorrido de referencia L/v, espera media, cola máxima por acera y peatones que
completaron el cruce. Caso base y una alternativa, CSV guía, guardado `.wksim` y
reporte `.tex` con analista. Las opciones de simulación se despliegan cuando se necesitan.
No asigna LOS HCM ni evalúa seguridad vial. La Fase 4 sigue pendiente.

Abra la pestaña **Cruce semaforizado** y use **Simular mis datos**.
[Ejemplo de comparación](examples/Cruce_Semaforizado_Comparacion.wksim) ·
[Metodología y guía](docs/CROSSING.md).
El formato actual es esquema 7: abre versiones anteriores y conserva copia al convertirlas.

### Fase 5: Senderos compartidos, desde 3.3

Nueva pestaña **Sendero compartido**: PLOS y BLOS por sentido, flujos o conteos de
15 min, PHF, línea central, perfiles de velocidad y bicicletas/peatones dentro de
una ejecución SUMO mixta. Incluye encuentros y rebases geométricos observados,
exposición por grupo, cohortes, tiempos, comparación, CSV, gráficas y reporte LaTeX.

**BLOS es condicionado:** requiere probabilidad de demora documentada, calculada de
intentos/demorados observados o introducida con sustento. No implementa la estimación
automática completa de bloqueo por carriles. Sin ese dato conserva los demás cálculos
y muestra BLOS N/A. [Guía, ecuaciones y límites](docs/SHARED_PATH.md).

Abra [la comparación de senderos](examples/Sendero_Compartido_Comparacion.wksim) o use
las plantillas `examples/csv/sendero_*.csv`. El proyecto esquema 6 lee versiones
anteriores y conserva respaldo al convertir un archivo 3.2. La Fase 4 de ampliación
de escaleras queda pendiente por decisión del proyecto.

### Fase 3: Plaza y flujos cruzados, desde 3.2

Nueva pestaña **Plaza y flujos cruzados** con plaza/vestíbulo rectangular, cruce +
y cruce T, de dos a cuatro accesos. Matriz OD local en peat/h, captura manual,
importación/exportación y guía CSV. Los peatones comparten una ejecución SUMO
striping; se generan mapas de densidad media/máxima, ocupación acumulada y
permanencia por celda, con resultados de viaje por OD y zonas críticas.

Incluye alternativas, exportes CSV de OD/celdas/series, mapas PNG/PDF y reporte
LaTeX con cuatro mapas por caso. El esquema .wksim 5 lee proyectos 2.1/3.0/3.1
y conserva respaldo al convertir originales. Se mantienen los módulos anteriores.

[Guía de Plaza y metodología](docs/PLAZA.md). Abra
[el estudio de comparación de plazas](examples/Plaza_Comparacion.wksim) y revise
las plantillas `examples/csv/plaza_*.csv`. Los mapas son derivados muestreados del
motor; no representan un PLOS HCM ni una evaluación de seguridad.

### Fase 2: Accesos y colas, desde 3.1

Nueva pestaña **Accesos y colas** para puertas, torniquetes, filtros y acceso libre.
Incluye llegadas uniformes, Poisson, intermitentes y descargas masivas, una plantilla
Metro de entrada/salida, comparación de alternativas, colas, esperas, P95, densidad
equivalente y pendientes. SUMO calcula los recorridos planos y un sistema FCFS por
eventos controla el servicio con capacidad explícita. Las escaleras se representan
por capacidad equivalente; no se modela aún su geometría vertical ni bloqueo por
falta de espacio. Consulte [la guía completa y los límites](docs/ACCESS_QUEUE.md).

Abra [la comparación de dos y cuatro torniquetes](examples/AccessQueue_Metro_Comparacion.wksim)
o importe una plantilla `examples/csv/access_*.csv`. **Simular mis datos** ejecuta
el caso seleccionado; **Proyecto → Cargar caso demostrativo** carga los datos de muestra.
Guarda proyectos 3.1 y lee los de 2.1/3.0, conservando copia al convertir el original.
El reporte `.tex` incluye entradas, método, resultados y gráficas de la pestaña activa.

### Walkway, disponible desde 3.0

La versión 3 estrena un espacio de trabajo de corredores con **operación, diseño de
ancho, demanda admisible y comparación de escenarios**. El formulario muestra las
entradas pertinentes y distingue demanda horaria con PHF de conteos directos.

- Cree un escenario Base y duplíquelo para evaluar alternativas.
- Calcule LOS, ancho útil, demanda/capacidad, espacio y tiempo libre.
- Diseñe un ancho para LOS A–E o calcule la demanda admisible con margen explícito.
- Ejecute la microsimulación en segundo plano, con calentamiento, observación,
  despeje, llegadas aleatorias o pelotones y semilla reproducible.
- Compare estimaciones analíticas con mediciones y estadísticos por sentido.
- Consulte acumulación, densidad, flujo, velocidad por intervalo y tiempos de viaje.
- Exporte comparación y series CSV, gráficas PNG/PDF y reporte técnico LaTeX.
- Guarde escenarios y resultados en `.wksim`; se admiten archivos de las versiones 2.1 y 3.0.

Quedan pendientes la ampliación de escaleras y la fase de cruces e intersecciones. Los análisis anteriores
siguen disponibles en **Complementarios** y en **Corredor libre**.

[Guía completa de Walkway 3, método y límites](docs/WALKWAY3.md).
Abra [el estudio de comparación](examples/Walkway3_Comparacion.wksim) para revisar
alternativas sintéticas y una microsimulación registrada. En
[examples/csv](examples/csv) se incluyen las plantillas `walkway3_*.csv`.

La exportación LaTeX de Walkway genera una carpeta `nombre_figuras` con gráficos
vectoriales: cópiela junto al `.tex` al trasladar el informe.

## Guardar y recuperar avances

- **Archivo → Guardar .wksim** (`Ctrl+S`) y **Guardar como** (`Ctrl+Shift+S`).
- **Abrir .wksim** (`Ctrl+O`) recupera identificación, borradores, casos y resultados.
- **Nuevo estudio** (`Ctrl+N`) pregunta por cambios pendientes, igual que abrir y cerrar.
- El proyecto es JSON UTF-8 validado, portable y versionado; se escribe de forma atómica.
  No incluye ejecutables ni necesita los archivos temporales originales para consultar resultados.
- Se puede guardar una captura analítica incompleta. Los resultados conservan las entradas
  usadas para calcularlos; editar un formulario no cambia retroactivamente un caso calculado.

## Análisis disponibles

1. Acera / sendero por aforo y velocidad.
2. Acera / sendero por ocupación observada.
3. Acera con pelotones, promedio de 5 min.
4. Área de espera / andén por ocupación.
5. Cruce semaforizado: demora y revisión cinemática de cruce opcional.
6. Cruce sin semáforo: demora por aceptación de brechas sin cesión de paso.
7. Escalera: flujo ascendente y reserva por contraflujo menor.

Seleccione el método en **Análisis peatonal**: se muestran solo sus datos. Pulse
**Calcular y añadir al estudio** para conservar un caso. Puede acumular casos y
eliminar uno seleccionado. La clasificación por espacio de circulación se contrastó
con el HCM 7, capítulo 24; las fuentes y límites de cada método aparecen con sus resultados.
Las categorías por demora del documento no se presentan como el PLOS completo HCM 7.

Para simular un caso de acera o pelotones con aforo, seleccione su resultado y pulse
**Preparar microsimulación del caso seleccionado**. Indique longitud y distribución
A → B; el programa transfiere ancho efectivo, demanda, velocidad y periodo al corredor.
Después pulse **Simular corredor**. SUMO conserva el cálculo microscópico con `striping`.

## Datos CSV

**Descargar plantilla CSV** exporta el ejemplo del método seleccionado. **Importar
casos CSV** valida todo el lote antes de incorporarlo. Las plantillas se incluyen
también en [examples/csv](examples/csv). Consulte [la guía de columnas](docs/CSV_GUIDE.md).
El corredor tiene su plantilla independiente; se carga un escenario y se ejecuta a petición.

Puede abrir [el estudio didáctico](examples/estudio_ejemplo.wksim) desde Archivo → Abrir.
Sus datos son ejemplos sintéticos y su analista es «Analista de ejemplo».

## Reporte completo LaTeX

**Archivo → Exportar reporte .tex** solicita el nombre del analista si aún no se
ha indicado. Incluye identificación, notas, todos los casos calculados, entradas,
ecuaciones, desarrollo, resultados, límites LOS, hipótesis y referencias. También
incluye las microsimulaciones con parámetros propios, semilla y versión exacta del motor.
Se excluyen borradores no calculados. El documento usa tamaño carta y no necesita bibliografía externa. Los análisis
históricos se exportan sin recursos gráficos externos. Para Walkway 3 se genera
una carpeta de figuras PDF que debe conservarse junto al archivo `.tex`.

Para compilar (opcional, la exportación no necesita LaTeX):

```bash
pdflatex informe_walksim.tex
pdflatex informe_walksim.tex
```

Se necesitan los paquetes LaTeX habituales (amsmath, longtable, booktabs, lmodern,
xcolor, fancyhdr e hyperref). Si está disponible, se usa babel en español;
con una instalación mínima se conserva el texto español y se usa babel en inglés.

## Interfaz

- Menú **Apariencia → Modo claro / Modo oscuro**; la elección se conserva al cerrar.
- Ventana inicial ajustada al espacio disponible de la pantalla.
- Parámetros y esquema en columnas para ventanas amplias y apilados en ventanas estrechas.
- Pestañas desplazables y contenido con desplazamiento para pantallas pequeñas.
- Tarjetas de resultados distribuidas en cuatro, dos o una columna según el ancho.
- Tabla de resultados con columnas ajustables y desplazamiento horizontal.
- La interfaz presenta el análisis peatonal sin avisos sobre el motor interno.

Eclipse SUMO sigue siendo una dependencia de ejecución. Si una simulación falla,
la interfaz presenta un aviso general; la terminal conserva el detalle técnico
para diagnóstico. Los requisitos de instalación se describen más abajo.

## Resultados de microsimulación

- peatones que completaron el recorrido;
- tiempo medio de recorrido;
- velocidad media efectiva;
- tiempo medio perdido;
- distancia media recorrida;
- resultados separados por sentido A → B y B → A;
- agentes iniciados e inconclusos, ocupación media y máxima global;
- densidad temporal y espacio equivalente global durante la demanda;
- LOS indicativo del espacio global, con límites de interpretación explícitos.

La simulación se ejecuta en un hilo de trabajo y tiene un límite de 180 s por subproceso.
Los casos analíticos usan ecuaciones en Python; sus resultados no se atribuyen a una
microsimulación de geometrías no implementadas. [Metodología y fuentes](docs/METHODOLOGY.md).

## Arquitectura

```text
Interfaz PySide6
      ↓
Modelo de escenario
      ↓
Generador SUMO
      ↓
netconvert + sumo
      ↓
personinfo.xml
      ↓
Procesador de resultados
      ↓
Indicadores WalkSim Mobility
```

Los XML se generan internamente y no forman parte del flujo de trabajo normal del usuario.

## Requisitos

- Python 3.11 o superior.
- Eclipse SUMO instalado y con los ejecutables `sumo` y `netconvert` disponibles en `PATH`.

Documentación oficial de peatones en SUMO:
https://eclipse.dev/sumo/docs/Simulation/Pedestrians.html

## Instalación de desarrollo

```bash
git clone https://github.com/VanLinux/walksim-mobility.git
cd walksim-mobility

python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

## Actualización desde la versión 2.1

Cierre la aplicación y ejecute en Linux:

```bash
cd ~/walksim-mobility
source .venv/bin/activate
git pull --ff-only
python -m pip install -e .
walksim
```

En Windows (PowerShell), dentro del repositorio, puede evitar la activación:

```powershell
git pull --ff-only
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m walksim
```

La actualización incorpora Matplotlib para gráficas; SUMO y `netconvert` continúan
siendo ejecutables externos disponibles en PATH.

## Ejecución

```bash
walksim
```

También puede iniciarse con:

```bash
python -m walksim
```

## Alcance

WalkSim Mobility no pretende sustituir a SUMO, NetEdit o SUMO-GUI. Es una capa de abstracción orientada a problemas específicos de movilidad peatonal, con escenarios parametrizados y resultados de ingeniería.

La microsimulación representa un corredor sin vehículos ni semáforos. Los módulos analíticos de espera, escaleras y cruces aplican los métodos documentados en [Metodología](docs/METHODOLOGY.md).

## Autor

Héctor Alonso Benítez García

## Licencia

GNU General Public License v3.0.


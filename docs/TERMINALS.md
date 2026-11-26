# Terminales y áreas de transferencia

Módulo de WalkSim Mobility 3.5 para prácticas de Dirección y Operación de Terminales
y Áreas de Transferencia. Se inspira en los temas de demanda, programación del
servicio, capacidad y filas descritos en los
[materiales de clase](https://vanlinux.github.io/movilidad-urbana/clases/) y en la
ubicación de la materia en el [mapa curricular de la UPIEM](https://www.ipn.mx/assets/files/ofertaEducativa/mapa-curricular/superior/escolarizado/UPIEM-Ingenieria-MU.pdf).

## Primera práctica

1. En **Proyecto → Cargar caso demostrativo**, elige **Terminales y áreas de transferencia**.
2. En **Básico · Zonas**, calcula el andén, el vestíbulo y la conexión con autobuses.
   El mapa esquemático colorea las zonas completas; cada polígono tiene un solo valor.
3. En **Básico · Taquillas**, calcula con dos servidores, 270 llegadas/h y 20 s de
   atención media. Comprueba que la oferta es 360 personas/h, la utilización es 75 %
   y la espera teórica media es aproximadamente 25.7 s.
4. En **Básico · Operación**, revisa la oferta del servicio con intervalo de 6 min.
   Con 85 plazas nominales por vehículo y un objetivo de ocupación del 85 %, admite
   72 personas por unidad y 720 por hora.
5. En **Avanzado · SUMO**, ejecuta la microsimulación. El caso combina llegadas continuas,
   una descarga por tandas y un recorrido que se libera al terminar en taquillas.
6. En **Gráficas y comparación**, revisa la densidad media y la máxima por celda.
   Duplica el caso, modifica por ejemplo el número de taquillas y repite los cálculos.
   Contrasta la cola, el número que accede al recinto y las concentraciones en el andén.

## Qué calcula

| Panel | Entradas y resultados |
|---|---|
| Zonas y andenes | Hasta ocho zonas por caso. Longitud, ancho y área excluida. Ocupación simultánea o estimada: flujo × permanencia media. Densidad, espacio por persona, área requerida, aforo y margen con objetivo configurable. Clasificación FHWA/Fruin opcional para **espera de pie**. |
| Taquillas | Fila única FCFS con uno o más servidores idénticos. Tasa o separación media de llegada; atención en segundos o personas/h por servidor. Erlang C bajo supuestos M/M/1 o M/M/c, más dimensionamiento para una espera objetivo. |
| Operación | Demanda de abordaje, intervalo o frecuencia, capacidad de diseño, déficit de oferta, flota por tiempo de ciclo y capacidad teórica de las posiciones de atención. |
| Avanzado | Fila por eventos con llegadas Poisson, uniformes o en tandas; servicio constante o exponencial. La corrida SUMO usa una zona rectangular, cuatro accesos, matriz OD, descarga opcional y conexión opcional con la fila. |

**Taquillas.** Si la demanda alcanza la oferta, no se calculan esperas estacionarias.
La simulación por eventos sí permite ver acúmulos transitorios, con el número de
personas atendidas y pendientes. Las esperas simuladas usan la cohorte que llegó
durante la observación y alcanzó a iniciar atención antes del corte. La fila media
se integra durante todo el periodo observado.

**Recinto.** La longitud simulada debe estar entre 8 y 100 m y el ancho útil entre 2 y 100 m.
Si hay área excluida, se representa mediante una franja longitudinal equivalente.
Las trayectorias SUMO se observan cada segundo y la densidad se calcula por celda:
personas·segundo acumulados divididos entre segundos observados y área de la celda.
El máximo de cada celda no necesariamente ocurre al mismo instante. La zona de fila
de taquillas no está dibujada como una cola física dentro de este plano; su ocupación
y densidad se reportan por separado. Al acoplar la fila, la celda OD de esa ruta debe
quedar en cero: recibe exclusivamente las personas cuyo servicio ya terminó.

**Operación.** Las posiciones de atención son equivalentes, independientes y paralelas.
El resultado no modela maniobras, interferencias, terminales de varios niveles ni
evacuación. Los resultados son de planeación, no certificaciones normativas.
El caso parte vacío antes del calentamiento. Anota aforos, origen y representatividad
de los datos en Proyecto.

## Archivos

Los casos y borradores se guardan con el proyecto `.wksim`. El formato 8 se utiliza
cuando hay datos de Terminales; WalkSim 3.5 sigue abriendo los proyectos anteriores.
La importación CSV acepta zonas (añade filas al caso) y matriz OD de cuatro accesos
(en orden N, S, E, W). Descarga las plantillas desde el entorno. Los indicadores, las
mallas y las series se exportan desde **Gráficas y comparación**. **Archivo → Exportar
reporte .tex** incluye los resultados vigentes de Terminales mientras estás en ese
entorno. Sube el `.tex` con su carpeta `*_figuras` para compilarlo en Overleaf.

Referencias: [colas M/M/s, MIT OCW](https://ocw.mit.edu/courses/15-072j-queues-theory-and-applications-spring-2006/pages/readings/),
[FHWA, capacidad peatonal y ciclista](https://www.fhwa.dot.gov/publications/research/safety/pedbike/98107/section3.cfm),
[SUMO, modelo peatonal](https://sumo.dlr.de/docs/Simulation/Pedestrians.html) y
[SUMO, salida FCD](https://sumo.dlr.de/docs/Simulation/Output/FCDOutput.html).

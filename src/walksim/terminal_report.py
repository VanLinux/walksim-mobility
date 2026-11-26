"""Informe de resultados vigentes del entorno de terminales."""

from pathlib import Path

from walksim.domain.terminal import name_of_route
from walksim.terminal_reading import (
    CLOCK_LABELS,
    MOVEMENT_LABELS,
    OP_LABELS,
    QUEUE_LABELS,
    QUEUE_SIM_LABELS,
    ZONE_LABELS,
    display,
    movement_context,
    rows,
)


def _paragraph(title, body):
    return r"\paragraph{" + title + "} " + body


def sections(study, assets):
    from walksim.report import _items, _table, tex_escape

    if not study:
        return ""
    parts = [
        r"""
\section{Terminales y áreas de transferencia}
Se documentan únicamente los cálculos y ejecuciones vigentes de los casos listados.
Los indicadores de zona, de taquilla y de operación tienen escalas y supuestos distintos.
El módulo apoya el dimensionamiento preliminar y ejercicios académicos; no certifica
niveles de servicio, accesibilidad ni seguridad de evacuación.
"""
    ]
    assets = assets or {}

    def table(values):
        return _table([(label, display(value)) for label, value in values])

    for case in study["cases"]:
        r, raw = case["results"], case["inputs"]
        if not r:
            continue
        parts.append(r"\subsection{" + tex_escape(case["name"]) + "}")
        if "zones" in r:
            z = r["zones"]["data"]
            parts += [
                r"\subsubsection*{Zonas, áreas útiles y ocupación}",
                r"""La superficie útil es $A_u=L B-A_{exc}$. La ocupación $N$ proviene de
un conteo simultáneo o de $N=qT/3600$, con $q$ en personas por hora y $T$ en segundos.
Se obtiene $D=N/A_u$; $A_u/N$ no tiene valor finito cuando no hay ocupantes.
Si se introduce una densidad objetivo $D_o$, se estima el área necesaria $N/D_o$
y el aforo de referencia $\lfloor A_u D_o\rfloor$. Un margen negativo indica
que la ocupación supera ese aforo de referencia. En el esquema básico el color es
uniforme dentro de cada zona porque sólo se conoce su densidad media.
Si se eligió el criterio FHWA/Fruin, la letra describe espacio por persona para
espera de pie. No se debe aplicar a una zona con ocupación de circulación.""",
                "La mayor densidad de este caso corresponde a "
                + tex_escape(z["densest"])
                + ". El color del esquema se puede contrastar con los valores de las tablas.",
            ]
            for i, result in enumerate(z["rows"], 1):
                parts += [
                    _paragraph(tex_escape(f"{i}. {result['name']}"), ""),
                    table(list(rows(result, ZONE_LABELS))),
                ]
        if "queue" in r:
            q = r["queue"]["data"]
            parts += [
                r"\subsubsection*{Taquillas: capacidad, utilización y espera}",
                r"""La tasa de cada servidor es $\mu=3600/t_s$ y la utilización nominal
es $\rho=\lambda/(c\mu)$. El cálculo M/M/1 o M/M/c aplica Erlang C con fila FCFS,
servidores idénticos, llegadas Poisson y servicio exponencial. Si $\rho\ge1$,
no existe equilibrio estacionario. Para otras distribuciones se muestra el balance
nominal y la espera se obtiene con la simulación por eventos. Donde aplica,
$W_q=3600 P(\mathrm{espera})/(c\mu-\lambda)$ y $L_q=\lambda W_q/3600$.
El P95 analítico incluye a quienes no tienen que esperar.""",
                table(list(rows(q, QUEUE_LABELS))),
            ]
        if "operation" in r:
            op = r["operation"]["data"]
            parts += [
                r"\subsubsection*{Operación: frecuencia, flota y posiciones}",
                r"""La oferta es $f\,C_d$, con $f=60/h$ si el intervalo $h$ está en minutos
y $C_d$ es el aforo por vehículo ajustado al objetivo y redondeado hacia abajo.
La frecuencia de equilibrio es $q/C_d$. Con tiempo de ciclo $T_c$ se estima
$\lceil T_c/h\rceil$ vehículos, sin incluir reserva. Las posiciones se tratan como
servidores paralelos: cada una está ocupada durante la atención y el despeje.
Su capacidad es nominal, sin interferencias ni demoras de maniobra.""",
                table(list(rows(op, OP_LABELS))),
            ]
        if "queue_run" in r:
            q = r["queue_run"]["data"]
            parts += [
                r"\subsubsection*{Taquillas: simulación por eventos}",
                """La fila empieza vacía y cada servidor atiende a una persona a la vez.
La ocupación y cola media se integran durante la observación; la espera considera
los llegados en ese periodo que empiezan su atención antes del corte final.
Se reporta por separado la cantidad que todavía no inicia.""",
                table(list(rows(q["inputs"], QUEUE_LABELS_SOURCE))),
                table(list(rows(q["period"], CLOCK_LABELS))),
                table(list(rows(q["summary"], QUEUE_SIM_LABELS))),
            ]
        if "movement" in r:
            m = r["movement"]["data"]
            x, summary = m["spatial"]["inputs"], m["spatial"]["summary"]
            parts += [
                r"\subsubsection*{Recinto: microsimulación y mapas}",
                r"""SUMO desplaza a las personas dentro de un recinto plano rectangular
con cuatro accesos. El área excluida se aproxima como una franja longitudinal,
sin representar muebles ni obstáculos puntuales. Las posiciones se muestrean cada
segundo. Para una celda de área $A_j$, su densidad media es
$\sum_t N_j(t)\Delta t/(A_j T_{obs})$; su máximo corresponde a la mayor muestra
de esa celda. Los máximos de distintas celdas pueden ocurrir en instantes diferentes.
Los mapas no incluyen la espera de la fila lógica de taquillas, que se mide aparte.""",
                table(movement_context(raw, m)),
                table([(label, x[k]) for k, label in CLOCK_LABELS.items()]),
                table(list(rows(summary, MOVEMENT_LABELS))),
                r"\paragraph{Pares origen–destino}",
                table(
                    [
                        (
                            name_of_route(f"{d['origin']}.{d['destination']}"),
                            f"{d['generated']} partidas · {d['completed']} completas · "
                            + (
                                f"tiempo medio {d['mean_trip_s']:.6g} s"
                                if d["mean_trip_s"] is not None
                                else "tiempo medio N/D"
                            ),
                        )
                        for d in m["spatial"]["od"]
                    ]
                ),
                _items(m["spatial"]["warnings"]),
            ]
            if m["queue"]:
                q = m["queue"]
                parts += [
                    _paragraph(
                        "Cola de taquilla conectada",
                        "Sólo quienes concluyen la atención antes del corte se programan "
                        "en SUMO. El tiempo de recorrido parte de esa programación. "
                        "Las personas pendientes en la fila no se cuentan como recorridos "
                        "pendientes del motor peatonal.",
                    ),
                    table(list(rows(q["inputs"], QUEUE_LABELS_SOURCE))),
                    table(list(rows(q["summary"], QUEUE_SIM_LABELS))),
                ]
        for view, caption in CAPTIONS.items():
            reference = assets.get("terminal:" + case["id"] + ":" + view)
            if reference:
                parts.append(
                    "\\begin{figure}[htbp]\\centering\n"
                    "\\includegraphics[width=\\linewidth]{\\detokenize{" + reference + "}}\n"
                    "\\caption{" + tex_escape(caption) + "}\\end{figure}"
                )
    parts.append(r"""
\subsection*{Referencias del módulo}
El balance de colas se basa en la ley de Little y el modelo M/M/c de Erlang C.
Como material docente de apoyo se puede consultar
\url{https://ocw.mit.edu/courses/15-072j-queues-theory-and-applications-spring-2006/}.
Las mediciones espaciales provienen de las salidas FCD de Eclipse SUMO:
\url{https://sumo.dlr.de/docs/Simulation/Output/FCDOutput.html}.
""")
    return "\n".join(parts)


QUEUE_LABELS_SOURCE = {
    k: QUEUE_LABELS[k]
    for k in (
        "servers",
        "arrival",
        "rate_pph",
        "batch_size",
        "batch_headway_s",
        "batch_release_s",
        "service",
        "mean_s",
        "area",
    )
}
CAPTIONS = {
    "zones": "Densidad media por zonas. Los números corresponden al orden de captura.",
    "queue": "Promedio de personas esperando por intervalo de observación.",
    "mean": "Promedio de la densidad peatonal en cada celda durante la observación.",
    "peak": "Mayor densidad instantánea de cada celda durante la observación.",
}


def write_assets(study, target):
    import hashlib

    from matplotlib.backends.backend_agg import FigureCanvasAgg

    from walksim.analysis.terminal_figures import report_plot

    assets = {}
    for case in study.get("cases", []):
        r = {k: record["data"] for k, record in case["results"].items()}
        queue = r.get("queue_run") or r.get("movement", {}).get("queue")
        movement = r.get("movement", {}).get("spatial")
        for view, data in (
            ("zones", r.get("zones")),
            ("queue", queue),
            ("mean", movement),
            ("peak", movement),
        ):
            if data is None:
                continue
            folder = target.parent / (target.stem + "_figuras")
            folder.mkdir(exist_ok=True)
            token = hashlib.sha256(case["id"].encode()).hexdigest()[:16]
            filename = f"terminal_{token}_{view}.pdf"
            figure = report_plot(view, data)
            FigureCanvasAgg(figure)
            figure.savefig(folder / filename, format="pdf", bbox_inches="tight")
            figure.clear()
            assets[f"terminal:{case['id']}:{view}"] = (Path(folder.name) / filename).as_posix()
    return assets

"""Lectura de indicadores a partir de los resultados ya calculados."""

from walksim.project import ProjectState


def _number(value, unit=""):
    if value is None:
        return "sin valor calculable"
    return f"{value:.6g}" + (f" {unit}" if unit else "")


def _walkway(a, s):
    sentences = []
    if a:
        m = a["metrics"]
        width = _number(m["Ancho efectivo evaluado (m)"], "m")
        ratio = _number(m["Relación demanda/capacidad"])
        sentences.append(
            f"Con {width} de ancho útil, el nivel de servicio operativo es {m['LOS operativo']} "
            f"y la relación demanda/capacidad es {ratio}. El ancho útil descuenta obstáculos "
            "y bordes; la relación se refiere a la capacidad nominal. La categoría combina "
            "el criterio de espacio y el límite de capacidad."
        )
        if "Ancho total propuesto (m)" in m:
            width = _number(m["Ancho total propuesto (m)"], "m")
            sentences.append(
                f"El ancho total propuesto para el nivel de servicio objetivo es {width}."
            )
        if "Demanda máxima de diseño con margen (peat/h)" in m:
            demand = _number(m["Demanda máxima de diseño con margen (peat/h)"], "peat/h")
            sentences.append(
                f"La demanda de diseño admisible con el margen elegido es {demand} efectivas "
                "del periodo crítico; consulta la tabla para su equivalente horario o contado."
            )
    if s:
        m = s["summary"]
        pending = m["unfinished"] + m["not_started"]
        sentences.append(
            f"Completaron {m['cohort_completed']} peatones de la cohorte observada. "
            f"Quedaron {pending} pendientes en total al final del despeje. "
            "Los tiempos medios corresponden a recorridos terminados de esa cohorte; "
            "la densidad se refiere a todo el tramo durante la observación."
        )
    return " ".join(sentences)


def _access(a, s):
    sentences = []
    if a:
        m = a["metrics"]
        capacity = _number(m["Capacidad de servicio (peat/h)"], "peat/h")
        ratio = m["Demanda / capacidad"]
        explanation = (
            "La demanda iguala o supera la capacidad nominal de la etapa más restrictiva."
            if ratio is not None and ratio >= 1 else
            "El promedio no indica saturación nominal; puede haber colas durante las descargas."
        )
        sentences.append(
            f"La capacidad limitante es {capacity}; demanda/capacidad: {_number(ratio)}. "
            + explanation
        )
    if s:
        m = s["summary"]
        sentences.append(
            f"La espera media antes de ser atendido es {_number(m['mean_wait_s'], 's')}. "
            f"Quedaron {m['pending']} recorridos pendientes. Las colas de cada etapa cuentan "
            "personas esperando servicio y el tiempo de recorrido incluye el desplazamiento."
        )
    return " ".join(sentences)


def _plaza(a, s):
    sentences = []
    if a:
        sentences.append(
            f"La geometría analizada tiene {_number(a['area_m2'], 'm²')} y la matriz "
            f"programa {_number(a['total_pph'], 'peat/h')}. Cada fila de la matriz "
            "corresponde a un origen y cada columna a un destino."
        )
    if s:
        m = s["summary"]
        sentences.append(
            f"La densidad media del área es {_number(m['mean_density'], 'peat/m²')}. El tiempo "
            f"medio de los recorridos completados es {_number(m['mean_trip_s'], 's')} y "
            f"quedaron {m['pending']} pendientes. Los mapas muestran cómo se reparte la "
            "ocupación por celda y permiten localizar zonas con mayor concentración."
        )
    return " ".join(sentences)


def _shared(a, s):
    sentences = []
    if a:
        for d in a["directions"]:
            direction = "A → B" if d["direction"] == "AB" else "B → A"
            pedestrian, bicycle = d["pedestrian"], d["bicycle"]
            plos = pedestrian.get("los") if pedestrian else None
            blos = bicycle.get("los") if bicycle else None
            sentences.append(
                f"Sentido {direction}: PLOS {plos or 'N/A'}, BLOS {blos or 'N/A'}."
            )
        sentences.append(
            "PLOS caracteriza el servicio peatonal; BLOS caracteriza el ciclista y depende "
            "de la probabilidad documentada de demora. N/A indica que no se solicitó la "
            "evaluación o que no están los datos para asignar una categoría."
        )
    if s:
        m = s["summary"]
        sentences.append(
            f"La simulación registró {m['meetings_pb']} encuentros peatón–bicicleta "
            f"y {m['passes_bp']} rebases de bicicletas a peatones. Son eventos "
            "geométricos observados; no miden colisiones ni validan el nivel de servicio."
        )
    return " ".join(sentences)


def _crossing(a, s):
    sentences = []
    if a:
        sentences.append(
            f"El recorrido de referencia sin espera dura {_number(a['reference_s'], 's')}: "
            "longitud del paso dividida entre la velocidad de diseño."
        )
    if s:
        m = s["summary"]
        sentences.append(
            f"Completaron el cruce {m['completed']} de {m['generated']} peatones programados. "
            f"La espera media es {_number(m['mean_wait_s'], 's')} entre quienes iniciaron "
            f"el cruce. Las colas máximas fueron {m['max_queue_ab']} en A y "
            f"{m['max_queue_ba']} en B. Pendientes incluye a quienes no llegaron a completar."
        )
    return " ".join(sentences)


def reading_notes(state: ProjectState):
    """Devuelve frases de los casos presentes en el alcance exportado."""
    from walksim.domain.access import fresh as access_fresh
    from walksim.domain.crossing import fresh as crossing_fresh
    from walksim.domain.plaza import fresh as plaza_fresh
    from walksim.domain.shared import fresh as shared_fresh
    from walksim.walkway_report import current_result

    for field, describe, fresh in (
        ("walkway", _walkway, current_result),
        ("access", _access, access_fresh),
        ("plaza", _plaza, plaza_fresh),
        ("shared", _shared, shared_fresh),
        ("crossing", _crossing, crossing_fresh),
    ):
        for case in getattr(state, field).get("cases", []):
            a = case["analytical"] if fresh(case, "analytical") else None
            s = case["simulation"] if fresh(case, "simulation") else None
            if a or s:
                yield case["name"], describe(a, s)

    for case in state.analyses:
        metrics = case["metrics"]
        values = "; ".join(
            f"{label}: {value if isinstance(value, str) else _number(value)}"
            for label, value in metrics.items()
        )
        yield case["name"], f"Criterio: {case['criterion']}. Indicadores calculados: {values}."

    for run in state.simulations:
        total = run["result"]["total"]
        n = total["completed_walks"]
        if n == 0:
            detail = "Sin recorridos completados no se pueden interpretar promedios de viaje."
        else:
            duration = _number(total["mean_duration_s"], "s")
            speed = _number(total["mean_speed_mps"], "m/s")
            loss = _number(total["mean_time_loss_s"], "s")
            detail = (
                f"El recorrido medio duró {duration}; la velocidad media individual fue {speed}. "
                f"El motor estimó {loss} de tiempo perdido medio; ese indicador corresponde a "
                "la pérdida de tiempo de recorrido, no a la espera ante un semáforo."
            )
        yield run.get("name", "Corredor libre"), f"Completaron {n} recorridos. {detail}"

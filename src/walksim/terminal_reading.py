"""Indicadores y unidades utilizados en pantalla, CSV e informe."""

from walksim.domain.terminal import name_of_route

ZONE_LABELS = {
    "kind": "Tipo",
    "basis": "Base de la ocupación",
    "length_m": "Longitud (m)",
    "width_m": "Ancho bruto (m)",
    "gross_m2": "Área bruta (m²)",
    "excluded_m2": "Área excluida (m²)",
    "useful_m2": "Área útil (m²)",
    "flow_pph": "Demanda (personas/h)",
    "dwell_s": "Permanencia media (s)",
    "people": "Ocupación simultánea (personas)",
    "density": "Densidad (personas/m²)",
    "space": "Espacio personal (m²/persona)",
    "waiting_los": "Nivel de servicio orientativo de espera (FHWA/Fruin)",
    "target": "Densidad objetivo (personas/m²)",
    "required_m2": "Área útil requerida (m²)",
    "capacity": "Ocupación admisible (personas)",
    "margin": "Margen respecto al objetivo (personas)",
}

QUEUE_LABELS = {
    "model": "Modelo analítico",
    "status": "Diagnóstico",
    "servers": "Servidores",
    "arrival": "Patrón de llegadas",
    "rate_pph": "Tasa media de llegada λ (personas/h)",
    "mean_gap_s": "Intervalo medio entre llegadas (s)",
    "batch_size": "Personas por descarga",
    "batch_headway_s": "Intervalo entre descargas (s)",
    "batch_release_s": "Duración de descarga (s)",
    "service": "Distribución del servicio",
    "mean_s": "Servicio medio por persona (s)",
    "service_pph": "Tasa de cada servidor μ (personas/h)",
    "capacity_pph": "Oferta nominal cμ (personas/h)",
    "utilization": "Utilización nominal ρ (%)",
    "p_wait": "Probabilidad de esperar (%)",
    "wait_s": "Espera media Wq (s)",
    "p95_wait_s": "P95 de espera, incluye quienes no esperan (s)",
    "total_s": "Tiempo medio en el sistema W (s)",
    "mean_queue": "Personas medias en fila Lq",
    "mean_system": "Personas medias en el sistema L",
    "area": "Área útil de fila (m²)",
    "queue_density": "Densidad media de fila (personas/m²)",
    "min_stable_servers": "Servidores para que la oferta supere la demanda",
    "goal_s": "Espera media objetivo (s)",
    "desired_servers": "Servidores mínimos para la espera objetivo (hasta 100)",
}

OP_LABELS = {
    "demand_pph": "Demanda de abordaje (personas/h)",
    "headway_min": "Intervalo programado (min)",
    "frequency_vph": "Frecuencia programada (veh/h)",
    "vehicle_capacity": "Capacidad nominal (personas/veh)",
    "load_pct": "Ocupación objetivo (%)",
    "design_capacity": "Capacidad de diseño (personas/veh)",
    "offered_pph": "Capacidad horaria ofrecida (personas/h)",
    "utilization": "Demanda/oferta (%)",
    "unsupplied_pph": "Déficit nominal (personas/h)",
    "expected_per_unit": "Demanda media por salida (personas/veh)",
    "required_vph": "Frecuencia mínima teórica (veh/h)",
    "max_headway_min": "Intervalo máximo teórico (min)",
    "cycle_min": "Tiempo de ciclo (min)",
    "scheduled_fleet": "Unidades para el intervalo programado",
    "minimum_fleet": "Unidades para la frecuencia mínima teórica",
    "berths": "Posiciones de atención",
    "berth_use_s": "Ocupación de una posición (s/veh)",
    "recovery_s": "Despeje entre vehículos (s)",
    "berth_capacity_vph": "Capacidad teórica de las posiciones (veh/h)",
    "berth_utilization": "Ocupación nominal de las posiciones (%)",
    "berths_required": "Posiciones mínimas para la programación",
}

QUEUE_SIM_LABELS = {
    "generated": "Personas llegadas durante demanda activa",
    "served": "Atendidas antes del corte final",
    "pending": "Pendientes en el corte final",
    "observation_arrivals": "Llegadas durante observación",
    "wait_sample": "Muestra de espera (iniciaron servicio)",
    "wait_censored": "Llegadas sin inicio de servicio al corte",
    "completed_sample": "Muestra con servicio completado",
    "mean_wait_s": "Espera media simulada (s)",
    "p95_wait_s": "P95 de espera simulada (s)",
    "probability_wait": "Fracción observada con espera (%)",
    "mean_total_s": "Tiempo total medio hasta fin de servicio (s)",
    "mean_queue": "Fila media (personas)",
    "max_queue": "Fila máxima (personas)",
    "utilization": "Ocupación media de servidores (%)",
    "mean_density": "Densidad media de fila (personas/m²)",
    "max_density": "Densidad máxima de fila (personas/m²)",
}

MOVEMENT_LABELS = {
    "generated": "Partidas programadas hacia SUMO",
    "started": "Recorridos iniciados en SUMO",
    "completed": "Recorridos completados al corte",
    "pending": "Recorridos pendientes al corte",
    "cohort_generated": "Partidas programadas durante observación",
    "cohort_completed": "Recorridos completos de la cohorte",
    "mean_trip_s": "Tiempo medio de viaje desde la partida programada (s)",
    "p95_trip_s": "P95 del tiempo de viaje (s)",
    "spatial_speed_mps": "Velocidad por distancia total/tiempo total (m/s)",
    "mean_occupancy": "Ocupación media del recinto (personas)",
    "max_occupancy": "Ocupación máxima simultánea (personas)",
    "mean_density": "Densidad media global (personas/m²)",
    "max_cell_density": "Mayor densidad instantánea de una celda (personas/m²)",
    "outside_samples": "Muestras fuera del contorno excluidas",
    "clearance_s": "Tiempo adicional hasta completar todos los recorridos (s)",
}

CLOCK_LABELS = {
    "warmup_s": "Calentamiento (s)",
    "duration_s": "Observación (s)",
    "clearance_s": "Despeje máximo (s)",
    "bin_s": "Intervalo de series (s)",
    "seed": "Semilla",
}
_CHOICES = {
    "count": "Ocupación simultánea introducida",
    "flow": "Flujo medio × permanencia media",
    "exponential": "Exponencial",
    "constant": "Constante",
    "poisson": "Poisson",
    "uniform": "Intervalos constantes",
    "batch": "Descargas periódicas",
    "random": "Poisson",
}


def rows(data, labels):
    for k, label in labels.items():
        v = data[k]
        if isinstance(v, str):
            v = _CHOICES.get(v, v)
        if label.endswith("(%)") and k != "load_pct" and v is not None:
            v *= 100
        yield label, v


def movement_context(inputs, result):
    from walksim.domain.terminal import selected_zone

    raw, geometry = inputs["movement"], result["spatial"]["inputs"]
    route = result["ticket_route"]
    return [
        ("Zona", selected_zone(inputs)["name"]),
        ("Longitud (m)", geometry["length_m"]),
        ("Ancho útil equivalente (m)", geometry["height_m"]),
        ("Ancho de cada acceso (m)", geometry["width_n_m"]),
        ("Longitud de cada acceso (m)", geometry["approach_m"]),
        ("Velocidad deseada (m/s)", geometry["speed_mps"]),
        ("Tamaño nominal de celda (m)", geometry["cell_m"]),
        ("Llegadas OD continuas", _CHOICES[raw["arrival"]]),
        ("Ruta de taquilla", name_of_route(route) if route != "off" else "Ninguna"),
        (
            "Ruta de descarga adicional",
            name_of_route(raw["burst_route"]) if raw["burst_route"] != "off" else "Ninguna",
        ),
        *(
            [
                ("Personas por descarga", raw["burst_size"]),
                ("Intervalo entre descargas (s)", raw["burst_headway_s"]),
                ("Duración de cada descarga (s)", raw["burst_release_s"]),
            ]
            if raw["burst_route"] != "off"
            else []
        ),
        ("Motor", result["spatial"]["engine_version"]),
    ]


def display(value):
    if value is None:
        return "N/D"
    if isinstance(value, float):
        return f"{value:.6g}"
    return str(value)

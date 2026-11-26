"""Cálculos de dimensionamiento y contrato de datos de Terminales."""

from __future__ import annotations

import copy
import hashlib
import json
import math
from uuid import uuid4

from walksim.domain.access import erlang_c
from walksim.domain.analysis import criterion_thresholds, space_los
from walksim.domain.plaza import PORTS, PlazaInput, number, validate_simulation

MAX_CASES = 8
MAX_ZONES = 8
ZONE_TYPES = ("Andén", "Vestíbulo", "Pasillo", "Sala de espera", "Conexión")
RESULTS = ("zones", "queue", "operation", "queue_run", "movement")
BASIC = ("zones", "queue", "operation")
ROUTES = [f"{p}.{q}" for p in PORTS for q in PORTS if p != q]
PORT_NAMES = {"N": "Norte", "S": "Sur", "E": "Este", "W": "Oeste"}


def name_of_route(route):
    p, q = route.split(".")
    return f"{PORT_NAMES[p]} → {PORT_NAMES[q]}"


def zone_draft(name="Andén", kind="Andén"):
    return dict(
        name=name,
        kind=kind,
        length_m="",
        width_m="",
        excluded_m2="0",
        basis="count",
        people="",
        flow_pph="",
        dwell_s="",
        target_density="",
        criterion="none",
    )


def default_inputs():
    return dict(
        zones=[zone_draft()],
        queue=dict(
            arrival="poisson",
            arrival_unit="rate",
            arrival_value="",
            batch_size="",
            batch_headway_s="",
            batch_release_s="",
            service="exponential",
            service_unit="time",
            service_value="",
            servers="",
            wait_goal_s="",
            waiting_area_m2="",
        ),
        operation=dict(
            demand_pph="",
            basis="headway",
            schedule_value="",
            vehicle_capacity="",
            load_pct="85",
            cycle_min="",
            berths="",
            berth_use_s="",
            recovery_s="",
        ),
        clock=dict(warmup_s="0", duration_s="600", clearance_s="180", bin_s="30", seed="42"),
        movement=dict(
            zone="0",
            width_m="2",
            approach_m="8",
            speed_mps="1.2",
            cell_m="1",
            arrival="uniform",
            od=[["0"] * 4 for _ in PORTS],
            burst_route="off",
            burst_size="",
            burst_headway_s="",
            burst_release_s="",
            ticket_route="off",
        ),
    )


def new_case(name="Escenario base", *, demo=False):
    inputs = default_inputs()
    if demo:
        inputs["zones"] = [
            dict(
                zone_draft("Andén línea A"),
                length_m="30",
                width_m="6",
                excluded_m2="15",
                people="150",
                target_density="1",
                criterion="waiting",
            ),
            dict(
                zone_draft("Vestíbulo", "Vestíbulo"),
                length_m="18",
                width_m="12",
                excluded_m2="20",
                basis="flow",
                flow_pph="960",
                dwell_s="45",
                target_density="1",
            ),
            dict(
                zone_draft("Conexión con autobuses", "Conexión"),
                length_m="20",
                width_m="4",
                excluded_m2="10",
                people="65",
                target_density="1",
            ),
        ]
        inputs["queue"].update(
            servers="2",
            arrival_value="270",
            service_value="20",
            wait_goal_s="40",
            waiting_area_m2="12",
        )
        inputs["operation"].update(
            demand_pph="620",
            schedule_value="6",
            vehicle_capacity="85",
            cycle_min="52",
            berths="2",
            berth_use_s="75",
            recovery_s="15",
        )
        inputs["clock"].update(duration_s="300", clearance_s="180", bin_s="15")
        inputs["movement"].update(
            od=[
                ["0", "0", "0", "0"],
                ["0", "0", "0", "0"],
                ["100", "0", "0", "200"],
                ["0", "260", "0", "0"],
            ],
            ticket_route="W.E",
            burst_route="E.W",
            burst_size="32",
            burst_headway_s="120",
            burst_release_s="15",
        )
    return dict(id=uuid4().hex, name=name, inputs=inputs, results={})


def value(raw, key, label, lo, hi, *, optional=False, integer=False):
    source = raw[key]
    if optional and isinstance(source, str) and not source.strip():
        return None
    x = number(source, label)
    if not lo <= x <= hi or (integer and x != int(x)):
        note = " entero" if integer else ""
        raise ValueError(f"{label}: capture un valor{note} entre {lo:g} y {hi:g}.")
    return int(x) if integer else x


def choice(raw, key, allowed):
    if raw[key] not in allowed:
        raise ValueError(f"Opción incorrecta: {key}.")
    return raw[key]


def zone_geometry(raw):
    length = value(raw, "length_m", "Longitud", 0.5, 1000)
    width = value(raw, "width_m", "Ancho", 0.5, 500)
    area = length * width
    excluded = value(raw, "excluded_m2", "Área excluida", 0, area)
    if excluded >= area:
        raise ValueError("El área excluida debe ser inferior al área bruta.")
    return length, width, excluded


def evaluate_zones(zones):
    rows = []
    for i, raw in enumerate(zones):
        try:
            name = raw["name"].strip()
            if not name:
                raise ValueError("Indique el nombre.")
            kind = choice(raw, "kind", ZONE_TYPES)
            length, width, excluded = zone_geometry(raw)
            basis = choice(raw, "basis", ("count", "flow"))
            flow = dwell = None
            if basis == "count":
                n = value(raw, "people", "Ocupación simultánea", 0, 50000, integer=True)
            else:
                flow = value(raw, "flow_pph", "Flujo", 0, 50000)
                dwell = value(raw, "dwell_s", "Permanencia media", 0.1, 7200)
                n = flow * dwell / 3600
            target = value(raw, "target_density", "Densidad objetivo", 0.01, 10, optional=True)
            useful = length * width - excluded
            capacity = math.floor(useful * target + 1e-10) if target is not None else None
            criterion = choice(raw, "criterion", ("none", "waiting"))
            space = useful / n if n else None
            rows.append(
                dict(
                    name=name,
                    kind=kind,
                    basis=basis,
                    length_m=length,
                    width_m=width,
                    gross_m2=length * width,
                    excluded_m2=excluded,
                    useful_m2=useful,
                    people=n,
                    flow_pph=flow,
                    dwell_s=dwell,
                    density=n / useful,
                    space=space,
                    waiting_los=space_los(space, criterion_thresholds("queue"))
                    if criterion == "waiting"
                    else None,
                    target=target,
                    capacity=capacity,
                    required_m2=n / target if target else None,
                    margin=capacity - n if capacity is not None else None,
                )
            )
        except ValueError as exc:
            raise ValueError(f"Zona {i + 1}: {exc}") from exc
    most_dense = max(rows, key=lambda row: row["density"])
    return dict(rows=rows, densest=most_dense["name"], max_density=most_dense["density"])


def parse_queue(raw):
    arrival = choice(raw, "arrival", ("poisson", "uniform", "batch"))
    service = choice(raw, "service", ("exponential", "constant"))
    c = value(raw, "servers", "Número de servidores", 1, 100, integer=True)
    unit = choice(raw, "service_unit", ("time", "rate"))
    s = value(raw, "service_value", "Servicio por servidor", 0.1, 36000)
    mean_s = s if unit == "time" else 3600 / s
    if not 0.1 <= mean_s <= 3600:
        raise ValueError("El tiempo medio de servicio por servidor debe estar entre 0.1 y 3600 s.")
    size = headway_s = release_s = None
    if arrival == "batch":
        size = value(raw, "batch_size", "Personas por descarga", 1, 5000, integer=True)
        headway_s = value(raw, "batch_headway_s", "Intervalo de descargas", 1, 7200)
        release_s = value(raw, "batch_release_s", "Duración de descarga", 0, headway_s)
        rate = size * 3600 / headway_s
    else:
        unit = choice(raw, "arrival_unit", ("rate", "gap"))
        arrival_value = value(raw, "arrival_value", "Llegadas", 0 if unit == "rate" else 0.1, 50000)
        rate = arrival_value if unit == "rate" else 3600 / arrival_value
    if rate > 50000:
        raise ValueError("La demanda media no puede superar 50 000 personas por hora.")
    return dict(
        arrival=arrival,
        service=service,
        servers=c,
        mean_s=mean_s,
        rate_pph=rate,
        batch_size=size,
        batch_headway_s=headway_s,
        batch_release_s=release_s,
        goal_s=value(raw, "wait_goal_s", "Espera media objetivo", 0.01, 7200, optional=True),
        area=value(raw, "waiting_area_m2", "Área útil de fila", 0.1, 100000, optional=True),
    )


def evaluate_queue(raw):
    x = parse_queue(raw)
    mean, rate, c = x["mean_s"], x["rate_pph"], x["servers"]
    mu = 3600 / mean
    rho = rate / (c * mu)
    mm = x["arrival"] == "poisson" and x["service"] == "exponential"
    stable = rho < 1
    if mm:
        status = "Estable en régimen estacionario" if stable else "Inestable: no existe régimen"
        model = "M/M/1" if c == 1 else "M/M/c"
    else:
        status = "Oferta nominal mayor que la demanda" if stable else "Demanda ≥ oferta nominal"
        model = "Balance nominal · use eventos para obtener esperas"
    e = erlang_c(rate, mean, c) if mm and stable else None
    result = dict(
        **x,
        utilization=rho,
        service_pph=mu,
        capacity_pph=c * mu,
        model=model,
        status=status,
        min_stable_servers=math.floor(rate / mu) + 1,
        mean_gap_s=3600 / rate if rate else None,
        p_wait=None,
        wait_s=None,
        total_s=None,
        mean_queue=None,
        mean_system=None,
        p95_wait_s=None,
        queue_density=None,
        desired_servers=None,
    )
    if e:
        p, w, lq = e["probability_wait"], e["mean_wait_s"], e["mean_queue"]
        result.update(
            p_wait=p,
            wait_s=w,
            total_s=w + mean,
            mean_queue=lq,
            mean_system=lq + rate / mu,
            p95_wait_s=math.log(p / 0.05) * mean / (c * (1 - rho)) if p > 0.05 else 0.0,
            queue_density=lq / x["area"] if x["area"] else None,
        )
    if mm and x["goal_s"] is not None:
        for n in range(result["min_stable_servers"], 101):
            candidate = erlang_c(rate, mean, n)
            if candidate and candidate["mean_wait_s"] <= x["goal_s"]:
                result["desired_servers"] = n
                break
    return result


def evaluate_operation(raw):
    q = value(raw, "demand_pph", "Demanda de abordaje", 0, 100000)
    basis = choice(raw, "basis", ("headway", "frequency"))
    schedule = value(raw, "schedule_value", "Frecuencia o intervalo", 0.01, 600)
    headway = schedule if basis == "headway" else 60 / schedule
    freq = 60 / headway
    capacity = value(raw, "vehicle_capacity", "Capacidad por unidad", 1, 3000, integer=True)
    load = value(raw, "load_pct", "Ocupación objetivo (%)", 1, 100)
    cap_design = math.floor(capacity * load / 100 + 1e-10)
    if not cap_design:
        raise ValueError("La capacidad y ocupación objetivo deben admitir al menos un pasajero.")
    cycle = value(raw, "cycle_min", "Tiempo de ciclo", 0.1, 1440, optional=True)
    berths = value(raw, "berths", "Posiciones de atención", 1, 100, optional=True, integer=True)
    use = value(raw, "berth_use_s", "Atención por vehículo", 1, 3600, optional=True)
    recovery = value(raw, "recovery_s", "Despeje entre vehículos", 0, 3600, optional=True)
    if (berths is None) != (use is None) or (recovery is not None and berths is None):
        raise ValueError("Para evaluar posiciones capture el número y el tiempo de atención.")
    slot = use + (recovery or 0) if use is not None else None
    berth_cap = berths * 3600 / slot if slot is not None else None
    f_min = q / cap_design
    return dict(
        demand_pph=q,
        headway_min=headway,
        frequency_vph=freq,
        vehicle_capacity=capacity,
        load_pct=load,
        design_capacity=cap_design,
        offered_pph=freq * cap_design,
        utilization=q / (freq * cap_design),
        unsupplied_pph=max(0, q - freq * cap_design),
        expected_per_unit=q / freq,
        required_vph=f_min,
        max_headway_min=60 / f_min if f_min else None,
        cycle_min=cycle,
        scheduled_fleet=math.ceil(cycle / headway - 1e-10) if cycle is not None else None,
        minimum_fleet=math.ceil(cycle * f_min / 60 - 1e-10) if cycle is not None else None,
        berths=berths,
        berth_use_s=use,
        recovery_s=recovery,
        berth_capacity_vph=berth_cap,
        berth_utilization=freq / berth_cap if berth_cap is not None else None,
        berths_required=math.ceil(freq * slot / 3600 - 1e-10) if slot is not None else None,
    )


def clock(raw):
    x = {
        key: value(raw, key, label, lo, hi, integer=True)
        for key, label, lo, hi in (
            ("warmup_s", "Calentamiento (s)", 0, 600),
            ("duration_s", "Observación (s)", 60, 3600),
            ("clearance_s", "Despeje (s)", 0, 1200),
            ("bin_s", "Intervalo de serie (s)", 1, 300),
            ("seed", "Semilla", 0, 2147483647),
        )
    }
    if x["bin_s"] > x["duration_s"]:
        raise ValueError("El intervalo de serie no debe superar la observación.")
    return x


def selected_zone(inputs):
    i = value(
        inputs["movement"], "zone", "Zona para simular", 0, len(inputs["zones"]) - 1, integer=True
    )
    return inputs["zones"][i]


def prepare_movement(inputs):
    raw = inputs["movement"]
    zone = selected_zone(inputs)
    if not zone["name"].strip():
        raise ValueError("Indique el nombre de la zona que desea simular.")
    length, width, excluded = zone_geometry(zone)
    net_width = width - excluded / length
    if not 8 <= length <= 100 or not 2 <= net_width <= 100:
        raise ValueError("La zona simulada debe tener 8–100 m de longitud y 2–100 m de ancho útil.")
    port = value(raw, "width_m", "Ancho de cada acceso", 0.8, min(20, net_width, length))
    rates = [
        [number(raw["od"][i][j], f"OD {p} → {q}") for j, q in enumerate(PORTS)]
        for i, p in enumerate(PORTS)
    ]
    if any(
        v < 0 or v > 20000 or (i == j and v)
        for i, row in enumerate(rates)
        for j, v in enumerate(row)
    ):
        raise ValueError("Las tasas OD deben estar entre 0 y 20 000; diagonal cero.")
    ticket_route = choice(raw, "ticket_route", ("off", *ROUTES))
    burst_route = choice(raw, "burst_route", ("off", *ROUTES))
    burst = None
    if burst_route != "off":
        count = value(raw, "burst_size", "Personas por descarga", 1, 5000, integer=True)
        gap = value(raw, "burst_headway_s", "Intervalo entre descargas", 1, 7200)
        duration = value(raw, "burst_release_s", "Duración de descarga", 0, gap)
        burst = dict(route=burst_route, size=count, headway_s=gap, release_s=duration)
    od = copy.deepcopy(rates)
    ticket = None
    if ticket_route != "off":
        i, j = route_index(ticket_route)
        if rates[i][j] or ticket_route == burst_route:
            raise ValueError(
                "La ruta conectada recibe sus llegadas de Taquillas. Deje en 0 su celda OD "
                "y use otra ruta para la descarga adicional."
            )
        ticket = parse_queue(inputs["queue"])
        od[i][j] = ticket["rate_pph"]
    if burst:
        i, j = route_index(burst_route)
        od[i][j] += burst["size"] * 3600 / burst["headway_s"]
    if not sum(map(sum, od)):
        raise ValueError("Capture demanda OD, una descarga o un flujo procedente de Taquillas.")
    plaza = PlazaInput.parse(
        dict(
            template="rectangle",
            accesses="4",
            arrival=choice(raw, "arrival", ("uniform", "random")),
            length_m=length,
            height_m=net_width,
            approach_m=value(raw, "approach_m", "Longitud de accesos", 5, 50),
            speed_mps=value(raw, "speed_mps", "Velocidad peatonal", 0.2, 3),
            cell_m=value(raw, "cell_m", "Tamaño nominal de celda", 0.5, 10),
            od=od,
            **{f"width_{p.lower()}_m": port for p in PORTS},
            **clock(inputs["clock"]),
        ),
        narrow=True,
    )
    return plaza, rates, burst, ticket_route, ticket


def route_index(route):
    return tuple(PORTS.index(p) for p in route.split("."))


def _dependency(inputs, key):
    if key in BASIC:
        return inputs[key]
    if key == "queue_run":
        return [inputs["clock"], inputs["queue"]]
    if key == "movement":
        zone = selected_zone(inputs)
        geometry = [zone[k] for k in ("name", "length_m", "width_m", "excluded_m2")]
        linked = inputs["movement"]["ticket_route"] != "off"
        return [inputs["clock"], inputs["movement"], geometry, inputs["queue"] if linked else None]
    raise ValueError("Cálculo de terminal desconocido.")


def signature(inputs, key):
    text = json.dumps(_dependency(inputs, key), sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()


def fresh(case, key):
    data = case["results"].get(key)
    if data is not None:
        try:
            if data["signature"] == signature(case["inputs"], key):
                return data["data"]
        except ValueError:
            pass
    return None


def with_current(study):
    out = copy.deepcopy(study)
    if not out:
        return {}
    for case in out["cases"]:
        case["results"] = {k: v for k, v in case["results"].items() if fresh(case, k) is not None}
    return out


def report_study(study):
    out = with_current(study)
    if not out:
        return {}
    out["cases"] = [case for case in out["cases"] if case["results"]]
    if not out["cases"]:
        return {}
    if out["selected_id"] not in {case["id"] for case in out["cases"]}:
        out["selected_id"] = out["cases"][0]["id"]
    return out


def _check_fields(data, defaults, skip=()):
    if (
        not isinstance(data, dict)
        or data.keys() != defaults.keys()
        or any(
            type(v) not in (int, float, str) or (isinstance(v, str) and len(v) > 200)
            for k, v in data.items()
            if k not in skip
        )
    ):
        raise ValueError("Campos de Terminales incorrectos.")


def validate_study(study):
    if study == {}:
        return {}
    if (
        not isinstance(study, dict)
        or not isinstance(study.get("cases"), list)
        or not 1 <= len(study["cases"]) <= MAX_CASES
    ):
        raise ValueError("Estudio de Terminales no válido.")
    defaults, ids = default_inputs(), set()
    basic = dict(zones=evaluate_zones, queue=evaluate_queue, operation=evaluate_operation)
    from walksim.sumo.terminal import simulate_queue

    for case in study["cases"]:
        ident, name, raw, results = (case[k] for k in ("id", "name", "inputs", "results"))
        if (
            not isinstance(ident, str)
            or not 1 <= len(ident) <= 100
            or ident in ids
            or not isinstance(name, str)
            or not 1 <= len(name) <= 200
            or not isinstance(raw, dict)
            or raw.keys() != defaults.keys()
            or not isinstance(results, dict)
            or results.keys() - set(RESULTS)
        ):
            raise ValueError("Escenario de Terminales no válido.")
        ids.add(ident)
        rows = raw["zones"]
        if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_ZONES:
            raise ValueError("Terminales admite de 1 a 8 zonas.")
        for row in rows:
            _check_fields(row, zone_draft())
            choice(row, "kind", ZONE_TYPES)
            choice(row, "basis", ("count", "flow"))
            choice(row, "criterion", ("none", "waiting"))
        for k in ("queue", "operation", "clock", "movement"):
            _check_fields(raw[k], defaults[k], skip=("od",))
        q, op, movement = raw["queue"], raw["operation"], raw["movement"]
        for field, allowed in (
            ("arrival", ("poisson", "uniform", "batch")),
            ("arrival_unit", ("rate", "gap")),
            ("service", ("constant", "exponential")),
            ("service_unit", ("rate", "time")),
        ):
            choice(q, field, allowed)
        choice(op, "basis", ("headway", "frequency"))
        choice(movement, "arrival", ("uniform", "random"))
        for k in ("ticket_route", "burst_route"):
            choice(movement, k, ("off", *ROUTES))
        selected_zone(raw)
        od = movement["od"]
        if (
            not isinstance(od, list)
            or len(od) != 4
            or any(not isinstance(r, list) or len(r) != 4 for r in od)
            or any(type(v) not in (int, float, str) or len(str(v)) > 80 for r in od for v in r)
        ):
            raise ValueError("La matriz OD de Terminales debe ser de 4 × 4.")
        for k, entry in results.items():
            if not isinstance(entry, dict) or fresh(case, k) is None:
                raise ValueError("Resultado de Terminales sin entradas correspondientes.")
            data = entry["data"]
            if k in basic and not _equal(data, basic[k](raw[k])):
                raise ValueError("El resultado analítico de Terminales no coincide.")
            if k == "queue_run" and not _equal(data, simulate_queue(raw)):
                raise ValueError("La simulación de colas no coincide con sus entradas.")
            if k == "movement":
                x, _rates, _burst, route, ticket = prepare_movement(raw)
                if not isinstance(data, dict) or not _equal(data["spatial"]["inputs"], x.to_dict()):
                    raise ValueError("El mapa no coincide con la geometría o demanda configuradas.")
                validate_simulation(data["spatial"], narrow=True)
                expected = simulate_queue(raw) if ticket is not None else None
                if data["ticket_route"] != route or not _equal(data["queue"], expected):
                    raise ValueError("La conexión con la taquilla no coincide.")
    if study.get("selected_id") not in ids:
        raise ValueError("Escenario seleccionado desconocido.")
    return copy.deepcopy(study)


def _equal(actual, expected):
    """Admite redondeo de coma flotante al intercambiar estudios entre plataformas."""
    if isinstance(expected, float):
        return type(actual) in (float, int) and math.isclose(
            actual, expected, rel_tol=1e-10, abs_tol=1e-9
        )
    if isinstance(expected, dict):
        return (
            isinstance(actual, dict)
            and actual.keys() == expected.keys()
            and all(_equal(actual[k], v) for k, v in expected.items())
        )
    if isinstance(expected, list):
        return (
            isinstance(actual, list)
            and len(actual) == len(expected)
            and all(_equal(a, b) for a, b in zip(actual, expected, strict=True))
        )
    return type(actual) is type(expected) and actual == expected

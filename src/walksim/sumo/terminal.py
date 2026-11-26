"""Eventos de taquilla y recorridos peatonales de una zona con Eclipse SUMO."""

from __future__ import annotations

import math
from statistics import fmean

from walksim.analysis.walkway import percentile
from walksim.domain.plaza import PORTS
from walksim.domain.terminal import clock, parse_queue, prepare_movement
from walksim.sumo.access import Integral, serve
from walksim.sumo.plaza import run_plaza_simulation
from walksim.sumo.walkway import generate_arrivals

MAX_PEOPLE = 10000


def _arrivals(kind, rate, horizon, seed, size=None, interval=None, release=None):
    if not rate:
        return []
    if kind == "batch":
        n = math.ceil(horizon / interval)
        if n * size > MAX_PEOPLE:
            raise ValueError("Reduzca descargas: máximo 10 000 personas por ejecución.")
        times = [k * interval + (i + 0.5) * release / size for k in range(n) for i in range(size)]
        return [t for t in times if t < horizon]
    expected = rate * horizon / 3600
    if expected > MAX_PEOPLE:
        raise ValueError("Reduzca el periodo o la demanda a un máximo de 10 000 personas.")
    if kind in ("poisson", "random"):
        times = generate_arrivals(rate, horizon, seed)
    else:
        gap = 3600 / rate
        times = [(i + 0.5) * gap for i in range(math.ceil(expected)) if (i + 0.5) * gap < horizon]
    if len(times) > MAX_PEOPLE:
        raise ValueError("La realización supera 10 000 personas.")
    return times


def _run_queue(q, period):
    lo = period["warmup_s"]
    stop = lo + period["duration_s"]
    final = stop + period["clearance_s"]
    times = _arrivals(
        q["arrival"],
        q["rate_pph"],
        stop,
        period["seed"],
        q["batch_size"],
        q["batch_headway_s"],
        q["batch_release_s"],
    )
    arrivals = {str(i): t for i, t in enumerate(times)}
    rows = serve(
        arrivals,
        q["servers"],
        q["mean_s"],
        period["seed"] + 101,
        exponential=q["service"] == "exponential",
    )
    queue = Integral([(arrival, start) for arrival, start, _end in rows.values()])
    busy = Integral([(start, end) for _arrival, start, end in rows.values()])
    observed = [(a, b, e) for a, b, e in rows.values() if lo <= a < stop]
    waits = [b - a for a, b, _e in observed if b < final]
    served = {ident: e for ident, (_a, _b, e) in rows.items() if e < final}
    finished = [e - a for a, _b, e in observed if e < final]
    series = []
    for t in range(lo, stop, period["bin_s"]):
        right = min(stop, t + period["bin_s"])
        series.append(
            dict(
                time_s=t - lo,
                interval_s=right - t,
                mean_queue=queue.mean(t, right),
                utilization=busy.mean(t, right) / q["servers"],
            )
        )
    mean_queue, max_queue = queue.mean(lo, stop), queue.maximum(lo, stop)
    # Include anyone whose service completes exactly at or after the cutoff as pending.
    summary = dict(
        generated=len(rows),
        served=len(served),
        pending=len(rows) - len(served),
        observation_arrivals=len(observed),
        wait_sample=len(waits),
        wait_censored=len(observed) - len(waits),
        completed_sample=len(finished),
        mean_wait_s=fmean(waits) if waits else None,
        p95_wait_s=percentile(waits, 0.95),
        probability_wait=fmean(w > 0 for w in waits) if waits else None,
        mean_total_s=fmean(finished) if finished else None,
        mean_queue=mean_queue,
        max_queue=max_queue,
        utilization=busy.mean(lo, stop) / q["servers"],
        mean_density=mean_queue / q["area"] if q["area"] else None,
        max_density=max_queue / q["area"] if q["area"] else None,
    )
    return dict(inputs=q, period=period, summary=summary, series=series), served


def simulate_queue(inputs):
    return _run_queue(parse_queue(inputs["queue"]), clock(inputs["clock"]))[0]


def run_terminal_simulation(inputs, output_dir=None):
    x, rates, burst, ticket_route, ticket = prepare_movement(inputs)
    stop = x.warmup_s + x.duration_s
    final = stop + x.clearance_s
    expected = sum(map(sum, rates)) * stop / 3600
    if burst:
        expected += math.ceil(stop / burst["headway_s"]) * burst["size"]
    if ticket:
        expected += ticket["rate_pph"] * stop / 3600
    if expected > MAX_PEOPLE or expected * final > 5_000_000:
        raise ValueError("La demanda o duración excede el tamaño de una práctica. Redúzcala.")
    schedule = []

    def append(route, label, times):
        schedule.extend((t, f"{route}.{label}{i}") for i, t in enumerate(times))

    for i, p in enumerate(PORTS):
        for j, q in enumerate(PORTS):
            if rates[i][j]:
                append(
                    f"{p}.{q}",
                    "o",
                    _arrivals(x.arrival, rates[i][j], stop, x.seed + 1 + i * 4 + j),
                )
    if burst:
        rate = burst["size"] * 3600 / burst["headway_s"]
        append(
            burst["route"],
            "d",
            _arrivals(
                "batch",
                rate,
                stop,
                x.seed,
                burst["size"],
                burst["headway_s"],
                burst["release_s"],
            ),
        )
    queue = None
    if ticket:
        queue, served = _run_queue(ticket, clock(inputs["clock"]))
        append(ticket_route, "t", served.values())
    spatial = run_plaza_simulation(
        x.to_dict(),
        output_dir,
        scheduled_entries=schedule,
        narrow=True,
    )
    return dict(spatial=spatial, queue=queue, ticket_route=ticket_route)

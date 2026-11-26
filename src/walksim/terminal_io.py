"""Importación de zonas y plantillas para el entorno Terminales."""

from walksim.domain.terminal import MAX_ZONES, evaluate_zones, new_case, zone_draft
from walksim.plaza_io import read_csv
from walksim.walkway_io import write_rows


def zones_template(path):
    write_rows(path, list(zone_draft()), new_case(demo=True)["inputs"]["zones"])


def import_zones(path):
    reader = read_csv(path)
    columns = next(reader, [])
    if len(columns) != len(set(columns)) or set(columns) != set(zone_draft()):
        raise ValueError("Encabezado incorrecto. Descargue la plantilla de zonas.")
    zones = []
    for n, line in enumerate(reader, 2):
        if len(line) != len(columns) or any(len(s) > 200 for s in line):
            raise ValueError(f"Fila {n} incorrecta.")
        zones.append(dict(zip(columns, (s.strip() for s in line), strict=True)))
        if len(zones) > MAX_ZONES:
            raise ValueError("Máximo ocho zonas.")
    if not zones:
        raise ValueError("El CSV no contiene zonas.")
    evaluate_zones(zones)
    return zones

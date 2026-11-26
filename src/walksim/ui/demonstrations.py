"""Borradores de captura y valores ilustrativos que se cargan a petición."""

from walksim.domain import access, crossing, plaza, shared, walkway
from walksim.domain.models import CorridorScenario

CORRIDOR_DEMO = CorridorScenario(analysis_time_s=120, flow_ab_pph=180, flow_ba_pph=120)
DEMO_PREFIX = "Ejemplo · "

_FACTORIES = {
    "walkway": walkway.new_case,
    "access": access.new_case,
    "plaza": plaza.new_case,
    "shared": shared.new_case,
    "crossing": crossing.new_case,
}

_SITE_DATA = {
    "walkway": (
        "length_m width_m flow_ab_pph flow_ba_pph count_ab count_ba phf speed_mps share_ab_pct"
    ),
    "access": (
        "devices service_s service_pph rate_pph passengers cycle_s release_s approach_m "
        "transfer_m exit_m width_m speed_mps waiting_length_m waiting_width_m stairs "
        "stair_pph platform_m2"
    ),
    "plaza": "length_m height_m arm_m approach_m width_n_m width_s_m width_e_m width_w_m speed_mps",
    "shared": (
        "length_m width_m phf ped_ab ped_ba bike_ab bike_ba count_ped_ab count_ped_ba "
        "count_bike_ab count_bike_ba"
    ),
    "crossing": (
        "length_m width_m ped_ab ped_ba speed_mps cycle_s walk_s clearance_s vehicles_ph"
    ),
}


def blank_case(scope):
    case = _FACTORIES[scope]()
    raw = case["inputs"]
    raw.update(dict.fromkeys(_SITE_DATA[scope].split(), ""))
    if scope == "walkway":
        raw.update(obstacles_m=0, edges_m=0)
    if scope == "plaza":
        raw["od"] = [[0] * 4 for _ in range(4)]
    return case


def is_blank_case(case, scope):
    blank = blank_case(scope)
    return all(case.get(k) == v for k, v in blank.items() if k != "id")


def example_case(scope, title):
    case = _FACTORIES[scope](DEMO_PREFIX + title)
    case["inputs"]["duration_s"] = 120
    if scope == "plaza":
        case["inputs"]["warmup_s"] = 0
    return case

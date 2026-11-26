"""Terminales: balances a mano, régimen, eventos, SUMO y reportes por entorno."""

import copy
import json
import math
import shutil

import pytest
from PySide6.QtCore import QEvent, QSettings
from PySide6.QtWidgets import QApplication

from walksim.domain import terminal
from walksim.project import ProjectState, load_project, save_project, state_from_dict
from walksim.report import build_report, write_report
from walksim.sumo.terminal import run_terminal_simulation, simulate_queue
from walksim.terminal_io import import_zones, zones_template
from walksim.ui import main_window


def test_zones_count_flow_capacity_and_waiting_criterion():
    a = dict(
        terminal.zone_draft(),
        length_m="20",
        width_m="6",
        excluded_m2="20",
        people="80",
        target_density="0.75",
        criterion="waiting",
    )
    b = dict(a, basis="flow", flow_pph="360", dwell_s="35", name="Vestíbulo", criterion="none")
    c = dict(a, people="0")
    z = terminal.evaluate_zones([a, b, c])
    first, second, third = z["rows"]
    assert first["useful_m2"] == 100 and first["density"] == pytest.approx(0.8)
    assert first["capacity"] == 75 and first["required_m2"] == pytest.approx(80 / 0.75)
    assert first["margin"] == -5 and first["waiting_los"] in "ABCDEF"
    assert second["people"] == 3.5 and second["waiting_los"] is None
    assert third["density"] == 0 and third["space"] is None
    assert z["densest"] == "Andén"
    with pytest.raises(ValueError, match="excluida"):
        terminal.evaluate_zones([dict(a, excluded_m2=120)])


def test_mm1_and_multiserver_queue_marks_nonstationary_models():
    raw = terminal.default_inputs()["queue"]
    raw.update(arrival_value="60", service_value="30", servers="1", wait_goal_s="20")
    one = terminal.evaluate_queue(raw)
    assert one["model"] == "M/M/1" and one["utilization"] == 0.5
    assert one["p_wait"] == 0.5 and one["wait_s"] == pytest.approx(30)
    assert one["total_s"] == pytest.approx(60) and one["mean_queue"] == pytest.approx(0.5)
    assert one["p95_wait_s"] == pytest.approx(60 * math.log(10))
    assert one["desired_servers"] == 2
    many = terminal.evaluate_queue(dict(raw, servers="2", arrival_unit="gap", arrival_value="60"))
    assert many["model"] == "M/M/c"
    assert many["wait_s"] == pytest.approx(2)
    saturated = terminal.evaluate_queue(dict(raw, arrival_value="120"))
    assert saturated["utilization"] == 1 and saturated["wait_s"] is None
    assert saturated["min_stable_servers"] == 2
    deterministic = terminal.evaluate_queue(dict(raw, arrival="uniform", service="constant"))
    assert deterministic["capacity_pph"] == 120 and deterministic["wait_s"] is None


def test_events_account_for_wait_and_pending_at_observation_cutoff():
    inputs = terminal.default_inputs()
    inputs["clock"].update(duration_s="60", clearance_s="0", bin_s="10")
    inputs["queue"].update(
        arrival="batch",
        batch_size="5",
        batch_headway_s="60",
        batch_release_s="0",
        service="constant",
        servers="1",
        service_value="20",
        waiting_area_m2="4",
    )
    run = simulate_queue(inputs)
    q = run["summary"]
    assert (q["generated"], q["served"], q["pending"]) == (5, 2, 3)
    assert q["mean_wait_s"] == 20 and q["wait_censored"] == 2
    assert q["max_queue"] == 4 and q["mean_queue"] == pytest.approx(3)
    assert q["max_density"] == 1.0 and q["utilization"] == 1.0
    assert sum(r["mean_queue"] * r["interval_s"] for r in run["series"]) == 180


def test_programming_fleet_berths_and_deficit():
    raw = terminal.default_inputs()["operation"]
    raw.update(
        demand_pph="800",
        basis="headway",
        schedule_value="6",
        vehicle_capacity="85",
        load_pct="85",
        cycle_min="52",
        berths="1",
        berth_use_s="350",
        recovery_s="50",
    )
    op = terminal.evaluate_operation(raw)
    assert op["frequency_vph"] == 10 and op["design_capacity"] == 72
    assert op["offered_pph"] == 720 and op["unsupplied_pph"] == 80
    assert op["scheduled_fleet"] == 9 and op["minimum_fleet"] == 10
    assert op["berth_capacity_vph"] == 9 and op["berths_required"] == 2


def test_movement_rejects_double_assignment_and_negative_matrix():
    inputs = terminal.new_case(demo=True)["inputs"]
    inputs["movement"]["od"][3][2] = "1"
    with pytest.raises(ValueError, match="celda OD"):
        terminal.prepare_movement(inputs)
    inputs["movement"]["od"][3][2] = "0"
    inputs["movement"]["od"][2][3] = "-5"
    with pytest.raises(ValueError, match="tasas OD"):
        terminal.prepare_movement(inputs)


def test_csv_zones_template_imports_and_validates(tmp_path):
    path = tmp_path / "zonas.csv"
    zones_template(path)
    zones = import_zones(path)
    assert [c["name"] for c in zones] == ["Andén línea A", "Vestíbulo", "Conexión con autobuses"]
    path.write_text(path.read_text().replace("30,6,15", "30,6,190"))
    with pytest.raises(ValueError, match="excluida"):
        import_zones(path)


def _record(case, kind, value):
    case["results"][kind] = dict(signature=terminal.signature(case["inputs"], kind), data=value)


@pytest.fixture(scope="module")
def real_case(tmp_path_factory):
    if not shutil.which("sumo") or not shutil.which("netconvert"):
        pytest.skip("SUMO no instalado")
    case = terminal.new_case("Andén y taquillas de prueba", demo=True)
    inputs = case["inputs"]
    for key, evaluate in (
        ("zones", terminal.evaluate_zones),
        ("queue", terminal.evaluate_queue),
        ("operation", terminal.evaluate_operation),
    ):
        _record(case, key, evaluate(inputs[key]))
    _record(case, "queue_run", simulate_queue(inputs))
    _record(case, "movement", run_terminal_simulation(inputs, tmp_path_factory.mktemp("terminal")))
    return case


def test_real_combined_sumo_conserves_ticket_releases_and_spatial_integral(real_case):
    m = terminal.fresh(real_case, "movement")
    spatial, q = m["spatial"], m["queue"]
    assert spatial["inputs"]["height_m"] == pytest.approx(5.5)
    assert spatial["engine_version"].startswith("Eclipse SUMO")
    assert q["summary"]["served"] == next(
        row["generated"]
        for row in spatial["od"]
        if (row["origin"], row["destination"]) == ("W", "E")
    )
    assert q["summary"]["generated"] == q["summary"]["served"] + q["summary"]["pending"]
    assert spatial["summary"]["completed"] > 0 and spatial["summary"]["max_cell_density"] > 0
    area = spatial["inputs"]["length_m"] * spatial["inputs"]["height_m"]
    integral = sum(cell["person_seconds"] for cell in spatial["cells"])
    assert integral == pytest.approx(
        area * spatial["inputs"]["duration_s"] * spatial["summary"]["mean_density"]
    )


def test_project_compatibility_terminal_report_and_freshness(real_case, tmp_path):
    case = copy.deepcopy(real_case)
    state = ProjectState(terminal={"cases": [case], "selected_id": case["id"]})
    state.project.analyst = "Héctor & equipo"
    project = save_project(state, tmp_path / "terminal")
    assert json.loads(project.read_text())["schema_version"] == 8
    loaded = load_project(project)
    assert loaded.terminal == state.terminal
    path = tmp_path / "informe.tex"
    write_report(loaded, str(path), scope="terminal")
    source = path.read_text()
    assert r"Héctor \& equipo" in source
    assert "Cola de taquilla conectada" in source and "inputenc" not in source
    assert r"\lambda" in source and "λ" not in source
    assert "N/D" in source
    assert len(list((tmp_path / "informe_figuras").glob("terminal_*.pdf"))) == 4
    edited = loaded.terminal["cases"][0]
    edited["inputs"]["operation"]["demand_pph"] = "100"
    assert terminal.fresh(edited, "operation") is None
    assert "Posiciones de atención simultáneas" not in build_report(loaded, scope="terminal")
    assert "microsimulación y mapas" in build_report(loaded, scope="terminal")
    body = state.to_dict()
    body["terminal"]["cases"][0]["results"]["queue"]["data"]["wait_s"] = 0
    with pytest.raises(ValueError, match="no coincide"):
        state_from_dict(body)
    assert state_from_dict(ProjectState().to_dict()).terminal == {}


def test_terminal_ui_demo_leaves_other_inputs_and_can_open_on_small_screen(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    settings = QSettings(str(tmp_path / "appearance.ini"), QSettings.Format.IniFormat)
    monkeypatch.setattr(main_window, "QSettings", lambda *_: settings)
    w = main_window.MainWindow()
    try:
        w.show()
        w.resize(480, 360)
        assert w._current_workspace() == "home"
        assert not w.terminal_widget.inputs["queue"]["arrival_value"]
        assert not w.collect_project().terminal
        w._show_tab("terminal")
        assert not w.simulate_action.isEnabled()
        p = w.terminal_widget
        p.fields["zones", "length_m"].setText("22")
        original = copy.deepcopy(p.current)
        w.load_demo("terminal")
        assert w.simulate_action.isEnabled() and p.cases[0] == original
        assert not p.current["results"]
        for key in ("zones", "queue", "operation"):
            assert p.calculate(key)
        p.tabs.setCurrentIndex(p.figures_page)
        app.processEvents()
        assert p.canvas.isVisible() and p._graph_data()["rows"][0]["useful_m2"] == 165
        assert w.pages["terminal"].horizontalScrollBar().maximum() == 0
    finally:
        w.setWindowModified(False)
        w.close()
        w.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)

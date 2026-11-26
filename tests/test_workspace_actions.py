"""Regresiones de alcance: reportar y simular desde la pestaña activa."""

import copy
from dataclasses import asdict
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QEvent, QSettings
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

from walksim import __version__
from walksim.domain import access, crossing, plaza, shared, terminal, walkway
from walksim.domain.analysis import calculate
from walksim.domain.models import CorridorScenario, DirectionResult, SimulationResult
from walksim.project import ProjectState, load_project
from walksim.report import build_report, tex_escape, write_report
from walksim.report_scope import SCOPE_TITLES, select_report_state
from walksim.ui import about_dialog, main_window

MODULES = {
    "walkway": (walkway.new_case, walkway.evaluate_walkway),
    "access": (access.new_case, access.evaluate_access),
    "plaza": (plaza.new_case, plaza.evaluate_plaza),
    "shared": (shared.new_case, shared.evaluate_shared),
    "crossing": (crossing.new_case, crossing.evaluate_crossing),
}


def record(length=100):
    return dict(
        scenario=asdict(CorridorScenario(length_m=length)),
        result=asdict(SimulationResult(*[DirectionResult()] * 3)),
        created_at="2026-10-31T20:00:00+00:00",
        assumptions=[],
    )


@pytest.fixture
def mixed():
    state = ProjectState()
    state.project.name = "Estudio con varias ventanas"
    state.project.analyst = "Héctor & equipo"
    for scope, (factory, evaluate) in MODULES.items():
        c = factory("SENTINEL_" + scope)
        c["analytical"] = evaluate(c["inputs"])
        setattr(state, scope, dict(cases=[c], selected_id=c["id"]))
    t = terminal.new_case("SENTINEL_terminal", demo=True)
    t["results"]["zones"] = {
        "signature": terminal.signature(t["inputs"], "zones"),
        "data": terminal.evaluate_zones(t["inputs"]["zones"]),
    }
    state.terminal = dict(cases=[t], selected_id=t["id"])
    state.analyses = [
        calculate(
            "queue", dict(area_m2=30, excluded_area_m2=3, occupants=35), "SENTINEL_analyses"
        ).to_dict()
    ]
    state.simulations = [record(90), record(110)]
    return state


@pytest.mark.parametrize("scope", list(SCOPE_TITLES))
def test_scoped_report_includes_only_its_workspace(mixed, scope):
    before = mixed.to_dict()
    text = build_report(mixed, scope=scope)
    for name in (*MODULES, "analyses", "terminal"):
        assert (tex_escape("SENTINEL_" + name) in text) == (name == scope)
    assert (r"\section{Microsimulación peatonal}" in text) == (scope == "corridor")
    assert r"Héctor \& equipo" in text
    assert "Lectura de los resultados" in text and "inputenc" not in text
    assert mixed.to_dict() == before
    if scope == "corridor":
        assert len(select_report_state(mixed, scope).simulations) == 1
    if scope == "crossing":
        assert "Para cruces semaforizados se calcula demora uniforme" not in text


def test_stale_or_empty_workspace_does_not_export_other_workspaces(mixed, tmp_path):
    mixed.crossing["cases"][0]["inputs"]["cycle_s"] += 10
    with pytest.raises(ValueError, match="resultados actuales"):
        write_report(mixed, str(tmp_path / "cruce.tex"), scope="crossing")
    assert not list(tmp_path.iterdir())
    with pytest.raises(ValueError, match="ventana de trabajo"):
        select_report_state(mixed, "project")


def test_scoped_assets_do_not_include_another_module(tmp_path):
    root = Path(__file__).resolve().parents[1]
    state = load_project(root / "examples/Cruce_Semaforizado_Comparacion.wksim")
    state.shared = load_project(root / "examples/Sendero_Compartido_Comparacion.wksim").shared
    source = copy.deepcopy(state.shared)
    write_report(state, str(tmp_path / "cruce.tex"), scope="crossing")
    files = list((tmp_path / "cruce_figuras").iterdir())
    assert len(files) == 2 and all(p.name.startswith("crossing_") for p in files)
    assert state.shared == source
    assert "Sendero compartido" not in (tmp_path / "cruce.tex").read_text()


@pytest.fixture
def window(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    settings = QSettings(str(tmp_path / "ui.ini"), QSettings.Format.IniFormat)
    monkeypatch.setattr(main_window, "QSettings", lambda *_args: settings)
    w = main_window.MainWindow()
    yield w, app
    w.setWindowModified(False)
    w.close()
    w.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def test_menus_and_demo_load_before_simulate_without_overwriting(window, monkeypatch):
    w, _app = window
    menus = {a.text(): a.menu() for a in w.menuBar().actions()}
    assert set(menus) == {"Archivo", "Proyecto", "Apariencia", "Ayuda"}
    assert [a.text() for a in menus["Proyecto"].actions()] == [
        "Cargar caso demostrativo", "Simular caso demostrativo",
    ]
    opened = []
    monkeypatch.setattr(
        main_window.QDesktopServices, "openUrl", lambda url: opened.append(url.toString())
    )
    w.manual_action.trigger()
    w.overleaf_action.trigger()
    assert opened == [main_window.MANUAL_URL, main_window.OVERLEAF_URL]
    assert w._current_workspace() == "home"
    assert not w.simulate_action.isEnabled() and not w.report_action.isEnabled()
    calls = []
    for scope, (factory, evaluate) in MODULES.items():
        panel = w._demo_panel(scope)
        panel.cases = [factory("Captura del usuario")]
        panel.selected_id = panel.cases[0]["id"]
        original = copy.deepcopy(panel.cases)
        monkeypatch.setattr(panel, "simulate", lambda scope=scope: calls.append(scope))
        w._show_tab(scope)
        assert not w.simulate_action.isEnabled()
        w.load_demo(scope)
        assert scope not in calls and not panel.current["analytical"]
        assert panel.cases[:-1] == original
        assert panel.current["name"].startswith("Ejemplo · ")
        assert not panel.current["simulation"]
        evaluate(panel.current["inputs"])
        assert w.simulate_action.isEnabled()
        w.simulate_action.trigger()
        assert w._current_workspace() == scope and calls[-1] == scope
    saved = copy.deepcopy(w.crossing_widget.cases)
    notes = []
    monkeypatch.setattr(main_window.QMessageBox, "information", lambda *args: notes.append(args))
    w.load_demo("crossing")
    assert w.crossing_widget.cases == saved and notes
    w._busy = True
    w._set_busy(True)
    assert not w.demo_action.isEnabled() and not w.simulate_action.isEnabled()
    assert not w.report_action.isEnabled()


def test_export_command_scopes_data_and_refuses_stale_corridor(
    window, mixed, monkeypatch, tmp_path
):
    w, _app = window
    w._apply_project(mixed)
    w._show_tab("crossing")
    path = tmp_path / "active.tex"
    monkeypatch.setattr(main_window.QFileDialog, "getSaveFileName", lambda *a: (str(path), ""))
    w.export_report()
    text = path.read_text()
    assert tex_escape("SENTINEL_crossing") in text
    assert tex_escape("SENTINEL_shared") not in text
    # Current corridor inputs do not match either saved run. Other modules must not leak in.
    notes = []
    monkeypatch.setattr(main_window.QMessageBox, "information", lambda *a: notes.append(a))
    w._show_tab("corridor")
    w.corridor_entries["length_m"].setText("135")
    path.unlink()
    w.export_report()
    assert not path.exists() and notes
    w._show_tab("corridor_results")
    assert w._active_report_state().simulations == mixed.simulations[-1:]
    w.export_report()
    assert "Microsimulación peatonal" in path.read_text()


def test_corridor_demo_confirms_replacement_and_results_are_labelled(
    window, monkeypatch, tmp_path
):
    import time

    w, app = window
    monkeypatch.setattr(
        main_window,
        "run_corridor_simulation",
        lambda scenario: SimpleNamespace(
            files=SimpleNamespace(workdir=tmp_path),
            result=SimulationResult(*[DirectionResult()] * 3),
        ),
    )
    w.corridor_entries["length_m"].setText("175")
    monkeypatch.setattr(
        main_window.QMessageBox,
        "question",
        lambda *a: main_window.QMessageBox.StandardButton.Cancel,
    )
    w.load_demo("corridor")
    assert w.corridor_entries["length_m"].text() == "175"
    assert not w._demo_ready("corridor")
    monkeypatch.setattr(
        main_window.QMessageBox, "question", lambda *a: main_window.QMessageBox.StandardButton.Yes
    )
    w.load_demo("corridor")
    original = asdict(w._scenario_from_ui())
    w.simulate_example()
    deadline = time.monotonic() + 5
    while w._busy and time.monotonic() < deadline:
        app.processEvents()
    assert not w._busy
    assert asdict(w._scenario_from_ui()) == original
    assert w._current_workspace() == "corridor_results"
    assert w.simulation_records[-1]["name"] == "Ejemplo · Corredor libre"
    assert "Ejemplo" in w.result_status.text()
    assert w.simulation_records[-1]["scenario"]["length_m"] == original["length_m"]


def test_about_contact_opens_mail_client_and_can_copy_without_sending(window, monkeypatch):
    w, app = window
    dialog = about_dialog.AboutDialog(w)
    assert any(__version__ in label.text() for label in dialog.findChildren(QLabel))
    contact = about_dialog.ContactDialog(dialog)
    opened = []
    monkeypatch.setattr(about_dialog.QDesktopServices, "openUrl", lambda url: opened.append(url))
    buttons = {b.text(): b for b in contact.findChildren(QPushButton)}
    buttons["Copiar correo"].click()
    assert app.clipboard().text() == about_dialog.CONTACT_EMAIL == "prof.benitezgh@gmail.com"
    buttons["Escribir sugerencia…"].click()
    assert len(opened) == 1
    assert opened[0].scheme() == "mailto"
    assert opened[0].path() == about_dialog.CONTACT_EMAIL
    assert "WalkSim" in opened[0].query()
    contact.close()
    dialog.close()

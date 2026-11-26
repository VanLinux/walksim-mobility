"""Regresiones de apariencia y acceso en pantallas pequeñas, sin ejecutar el motor."""

import os
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEvent, QSettings, Qt
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QApplication, QLabel

from walksim.domain.models import DirectionResult, SimulationResult
from walksim.ui import main_window


@pytest.fixture
def window(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    settings = QSettings(str(tmp_path / "appearance.ini"), QSettings.Format.IniFormat)
    monkeypatch.setattr(main_window, "QSettings", lambda *_args: settings)
    widget = main_window.MainWindow()
    widget.show()
    app.processEvents()
    yield widget, app
    widget.setWindowModified(False)
    widget.close()
    widget.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def test_theme_persists_without_changing_scenario(window):
    widget, app = window
    widget.corridor_entries["width_m"].setText("4.75")
    for theme in ("dark", "light", "dark"):
        widget.set_theme(theme)
        app.processEvents()
        assert widget.corridor_entries["width_m"].text() == "4.75"
        lightness = widget.preview.palette().color(QPalette.ColorRole.Text).lightness()
        assert (lightness > 128) == (theme == "dark")
        assert widget.settings.value("appearance/theme") == theme
        assert "SUMO" not in widget.scope_browser.toPlainText()
    reopened = main_window.MainWindow()
    assert reopened.theme == "dark"
    reopened.close()


@pytest.mark.parametrize("width,height,columns", [(1280, 820, 4), (800, 480, 2), (480, 360, 1)])
def test_small_screen_navigation_and_controls(window, width, height, columns):
    widget, app = window
    widget.resize(width, height)
    for index in range(6):
        widget.tabs.setCurrentIndex(index)
        app.processEvents()
    assert widget.width() == width
    assert widget.height() == height
    for index, card in enumerate(widget.metric_cards):
        position = widget.cards_layout.getItemPosition(widget.cards_layout.indexOf(card))
        assert position[:2] == (index // columns, index % columns)
    expected = Qt.Orientation.Vertical if width < 900 else Qt.Orientation.Horizontal
    assert widget.corridor_splitter.orientation() == expected
    widget._show_tab("corridor")
    app.processEvents()
    scroll = widget.pages["corridor"]
    seed = widget.corridor_entries["seed"]
    scroll.ensureWidgetVisible(seed)
    app.processEvents()
    center = seed.mapTo(scroll.viewport(), seed.rect().center())
    assert scroll.viewport().rect().contains(center)
    widget._show_tab("corridor_results")
    app.processEvents()
    if width < 1000:
        assert widget.results_table.horizontalScrollBar().maximum() > 0
    assert all(
        "SUMO" not in label.text()
        for label in widget.pages["corridor_results"].findChildren(QLabel)
    )


def test_simulation_result_still_opens_results_tab(window, monkeypatch, tmp_path):
    widget, _app = window
    result = DirectionResult()
    monkeypatch.setattr(
        main_window,
        "run_corridor_simulation",
        lambda _scenario: SimpleNamespace(
            files=SimpleNamespace(workdir=tmp_path),
            result=SimulationResult(ab=result, ba=result, total=result),
        ),
    )
    widget.load_demo("corridor")
    widget.simulate()
    import time

    deadline = time.monotonic() + 3
    while widget._busy and time.monotonic() < deadline:
        _app.processEvents()
    assert not widget._busy
    assert widget._current_workspace() == "corridor_results"
    assert widget._active_scope() == "corridor"
    assert widget.last_output_dir == tmp_path
    assert widget.results_table.item(2, 0).text() == "Total"


def test_save_open_restores_partial_forms_and_results(window, tmp_path):
    widget, app = window
    widget.project_name.setText("Estudio de prueba")
    widget.project_analyst.setText("Héctor")
    panel = widget.analysis_widget
    panel.selector.setCurrentIndex(panel.selector.findData("queue"))
    widget.load_demo("analyses")
    panel.calculate_current()
    panel.selector.setCurrentIndex(panel.selector.findData("walkway"))
    panel.inputs["width_m"].clear()
    panel.inputs["count"].setText("incompleto")
    widget.corridor_entries["width_m"].setText("3.125")
    saved = widget.save_to_path(tmp_path / "estudio.wksim")
    assert not widget.isWindowModified()
    panel.inputs["count"].setText("otro")
    widget.load_from_path(saved)
    app.processEvents()
    assert widget.project_analyst.text() == "Héctor"
    assert widget.corridor_entries["width_m"].text() == "3.125"
    assert panel.method == "walkway"
    assert panel.inputs["width_m"].text() == ""
    assert panel.inputs["count"].text() == "incompleto"
    assert len(panel.results) == 1
    assert not widget.isWindowModified()


def test_open_bad_file_leaves_study_untouched(window, tmp_path):
    widget, _app = window
    widget.project_name.setText("No perder")
    bad = tmp_path / "corrupt.wksim"
    bad.write_text("{incorrecto}")
    with pytest.raises(ValueError):
        widget.load_from_path(bad)
    assert widget.project_name.text() == "No perder"
    assert widget.isWindowModified()


def test_invalid_csv_does_not_append_partial_cases(window, tmp_path, monkeypatch):
    widget, _app = window
    path = tmp_path / "batch.csv"
    path.write_text(
        "analysis,name,area_m2,excluded_area_m2,occupants\n"
        "queue,valid,30,0,20\nqueue,invalid,0,0,20\n"
    )
    monkeypatch.setattr("walksim.ui.analysis_widget.QMessageBox.warning", lambda *_: None)
    assert not widget.analysis_widget.import_path(str(path))
    assert widget.analysis_widget.results == []


def test_cancel_close_preserves_unsaved_work(window, monkeypatch):
    widget, _app = window
    widget.project_notes.setPlainText("Pendiente")
    monkeypatch.setattr(
        main_window.QMessageBox,
        "question",
        lambda *_args: main_window.QMessageBox.StandardButton.Cancel,
    )
    assert not widget.close()
    assert widget.isWindowModified()


def test_worker_failure_preserves_cases_and_releases_controls(window, monkeypatch):
    import time

    widget, app = window
    panel = widget.analysis_widget
    widget.load_demo("analyses")
    panel.calculate_current()

    def fail(_scenario):
        raise OSError("test failure")

    monkeypatch.setattr(main_window, "run_corridor_simulation", fail)
    monkeypatch.setattr(main_window.QMessageBox, "critical", lambda *_: None)
    widget.load_demo("corridor")
    widget.simulate()
    deadline = time.monotonic() + 3
    while widget._busy and time.monotonic() < deadline:
        app.processEvents()
    assert not widget._busy
    assert widget.save_action.isEnabled()
    assert len(panel.results) == 1
    assert not widget.simulation_records


def test_analysis_to_simulation_transfer_uses_effective_width_and_explicit_share(
    window, monkeypatch
):
    from walksim.domain.analysis import calculate

    widget, _app = window
    result = calculate(
        "walkway",
        dict(width_m=3, obstacles_m=0.2, edges_m=0.3, count=450, period_min=15, speed_mps=1.2),
    ).to_dict()
    answers = iter([(150, True), (60, True)])
    monkeypatch.setattr(main_window.QInputDialog, "getDouble", lambda *_args: next(answers))
    widget.prepare_analysis_simulation(result)
    scenario = widget._scenario_from_ui()
    assert scenario.length_m == 150
    assert scenario.width_m == 2.5
    assert scenario.flow_ab_pph == 1080
    assert scenario.flow_ba_pph == 720
    assert widget._current_workspace() == "corridor"


def test_walkway_design_modes_invalidate_outputs_and_save_partial_drafts(window, tmp_path):
    from PySide6.QtTest import QTest

    widget, app = window
    widget.load_demo("walkway")
    panel = widget.walkway_widget
    panel.fields["mode"].setCurrentIndex(panel.fields["mode"].findData("design_width"))
    assert panel.calculate()
    assert panel.current["analytical"]["metrics"]["LOS operativo"] in "ABC"
    assert panel.fresh(panel.current, "analytical")
    entry = panel.fields["speed_mps"]
    entry.selectAll()
    QTest.keyClicks(entry, "1.3")
    app.processEvents()
    assert not panel.fresh(panel.current, "analytical")
    assert panel.current["origins"]["speed_mps"] == "entered"
    entry.selectAll()
    QTest.keyClick(entry, Qt.Key.Key_Backspace)
    app.processEvents()
    path = widget.save_to_path(tmp_path / "draft3.wksim")
    widget.load_from_path(path)
    assert panel.fields["speed_mps"].text() == ""
    assert panel.current["analytical"] is not None
    assert not panel.fresh(panel.current, "analytical")


def test_walkway_alternatives_are_independent_and_compared(window, monkeypatch):
    widget, _app = window
    widget.load_demo("walkway")
    panel = widget.walkway_widget
    assert panel.calculate()
    original = panel.current["id"]
    monkeypatch.setattr(
        "walksim.ui.walkway_widget.QInputDialog.getText",
        lambda *_args, **_kwargs: ("Alternativa ancha", True),
    )
    panel.duplicate_case()
    assert len(panel.cases) == 2 and panel.selected_id != original
    panel.fields["width_m"].setText("4")
    panel._edited("width_m")
    assert panel.cases[0]["inputs"]["width_m"] != panel.current["inputs"]["width_m"]
    panel.compare_all()
    assert panel.compare_table.rowCount() == 2
    assert all(panel.fresh(case, "analytical") for case in panel.cases)
    panel.fields["flow_type"].setCurrentIndex(panel.fields["flow_type"].findData("platoon"))
    assert panel.fields["demand_basis"].currentData() == "count"


def test_walkway_controls_remain_accessible_at_small_size(window):
    widget, app = window
    widget.resize(480, 360)
    widget._show_tab("walkway")
    app.processEvents()
    panel = widget.walkway_widget
    assert widget.size().toTuple() == (480, 360)
    assert panel.more_button.isVisible()
    assert panel.splitter.orientation() == Qt.Orientation.Vertical
    outer = widget.pages["walkway"]
    outer.ensureWidgetVisible(panel.splitter)
    app.processEvents()
    assert outer.verticalScrollBar().maximum() > 0


def test_access_dynamic_fields_drafts_theme_and_saved_results(window, tmp_path):
    from walksim.domain.access import fresh

    widget, app = window
    panel = widget.access_widget
    widget.load_demo("access")
    assert panel.calculate()
    assert panel.cards["capacity"].text() == "3,600 peat/h"
    panel.fields["layout"].setCurrentIndex(panel.fields["layout"].findData("metro_exit"))
    assert panel.fields["arrival"].currentData() == "batch"
    assert panel.metro_box.isVisible()
    assert not panel.fields["rate_pph"].isVisible()
    panel.fields["passengers"].setText("120")
    panel._edited("passengers")
    assert panel.calculate()
    panel.fields["service_s"].setText("")
    panel._edited("service_s")
    assert not fresh(panel.current, "analytical")
    path = widget.save_to_path(tmp_path / "access.wksim")
    widget.load_from_path(path)
    assert panel.fields["service_s"].text() == ""
    assert panel.current["analytical"] is not None
    widget.set_theme("dark")
    assert panel.dark
    widget.resize(480, 360)
    app.processEvents()
    assert panel.splitter.orientation() == Qt.Orientation.Vertical
    assert panel.more_button.isVisible()
    outer = widget.pages["access"]
    assert panel.minimumSizeHint().width() <= outer.viewport().width()


def test_access_worker_runs_without_blocking_file_and_close_guards(window, monkeypatch):
    import time

    from walksim.domain.access import evaluate_access

    widget, app = window
    panel = widget.access_widget
    result = dict(signature=evaluate_access({})["signature"])
    monkeypatch.setattr("walksim.ui.access_widget.run_access_simulation", lambda _raw: result)
    # Keep this a thread/lifecycle check; rendering is covered by the actual result tests.
    original_render = panel.render
    panel.render = lambda: None
    widget.load_demo("access")
    panel.simulate()
    assert widget._busy and not widget.save_action.isEnabled()
    deadline = time.monotonic() + 5
    while widget._busy and time.monotonic() < deadline:
        app.processEvents()
    assert not widget._busy and panel.worker is None
    assert widget.save_action.isEnabled() and panel.current["simulation"] == result
    assert widget._current_workspace() == "access"
    panel.current["simulation"] = None
    panel.render = original_render


def test_plaza_matrix_modes_partial_drafts_and_alternatives(window, tmp_path, monkeypatch):
    from walksim.domain.plaza import fresh

    widget, app = window
    p = widget.plaza_widget
    widget.load_demo("plaza")
    assert p.calculate()
    assert p.cards["area"].text() == "432.0 m²"
    p.matrix.item(0, 1).setText("850")
    assert p.current["inputs"]["od"][0][1] == "850"
    assert not fresh(p.current, "analytical")
    monkeypatch.setattr(
        "walksim.ui.plaza_widget.QInputDialog.getText", lambda *_a, **_k: ("Plaza amplia", True)
    )
    p.duplicate_case()
    p.matrix.item(0, 1).setText("")
    assert p.cases[0]["inputs"]["od"][0][1] == "850"
    p.fields["template"].setCurrentIndex(p.fields["template"].findData("tee"))
    assert not p.matrix.item(0, 1).flags() & Qt.ItemFlag.ItemIsEnabled
    p.fields["template"].setCurrentIndex(p.fields["template"].findData("rectangle"))
    assert p.matrix.item(0, 1).text() == ""
    path = widget.save_to_path(tmp_path / "plaza_draft.wksim")
    widget.load_from_path(path)
    assert p.matrix.item(0, 1).text() == "" and len(p.cases) == 2
    widget.set_theme("dark")
    widget.resize(480, 360)
    widget._show_tab("plaza")
    app.processEvents()
    assert p.dark and p.more_button.isVisible()
    assert p.splitter.orientation() == Qt.Orientation.Vertical
    outer = widget.pages["plaza"]
    assert p.minimumSizeHint().width() <= outer.viewport().width()


def test_shared_modes_probability_drafts_and_small_screen(window, tmp_path, monkeypatch):
    from walksim.domain.shared import fresh

    w, app = window
    p = w.shared_widget
    w.load_demo("shared")
    assert p.calculate()
    assert p.cards["blos_ab"].text() == "N/A"
    p.fields["attempts_ab"].setText("100")
    p._edited("attempts_ab")
    p.fields["delayed_ab"].setText("20")
    p._edited("delayed_ab")
    assert p.calculate() and p.cards["blos_ab"].text() in "ABCDEF"
    p.fields["task"].setCurrentIndex(p.fields["task"].findData("ped"))
    p.fields["basis"].setCurrentIndex(p.fields["basis"].findData("count"))
    assert not p.fields["phf"].isVisible() and not p.delay_box.isVisible()
    assert p.fields["count_bike_ab"].isVisible()
    assert p.calculate()
    monkeypatch.setattr(
        "walksim.ui.shared_widget.QInputDialog.getText", lambda *_a, **_k: ("Alternativa", True)
    )
    p.duplicate_case()
    p.fields["ped_speed"].setText("")
    p._edited("ped_speed")
    assert not fresh(p.current, "analytical")
    path = w.save_to_path(tmp_path / "shared_draft.wksim")
    w.load_from_path(path)
    assert p.fields["ped_speed"].text() == "" and len(p.cases) == 2
    w.set_theme("dark")
    w.resize(480, 360)
    app.processEvents()
    assert p.dark and p.more_button.isVisible()
    assert p.splitter.orientation() == Qt.Orientation.Vertical
    assert p.minimumSizeHint().width() <= w.pages["shared"].viewport().width()


def test_blank_start_and_new_study_require_site_data(window):
    w, _app = window
    assert w._current_workspace() == "home"
    assert "Inicio y alcance" in w.scope_browser.toPlainText()
    assert main_window.__version__ in w.scope_browser.toPlainText()
    assert f"WalkSim Mobility {main_window.__version__}" in w.windowTitle()
    assert w.scope_browser.document().defaultFont().family() == "Latin Modern Roman"
    assert not w.findChild(QLabel, "versionBadge")
    assert not w.corridor_entries["length_m"].text()
    assert not w.walkway_widget.fields["flow_ab_pph"].text()
    assert not w.access_widget.fields["rate_pph"].text()
    assert not w.shared_widget.fields["ped_ab"].text()
    assert not w.crossing_widget.fields["ped_ab"].text()
    assert all(cell == 0 for row in w.plaza_widget.current["inputs"]["od"] for cell in row)
    w.load_demo("walkway")
    assert w.walkway_widget.fields["flow_ab_pph"].text()
    w.setWindowModified(False)
    w.new_project()
    assert w._current_workspace() == "home"
    assert not w.walkway_widget.fields["flow_ab_pph"].text()


def test_wheel_scrolls_form_without_changing_combo_or_spin_box(window):
    from PySide6.QtCore import QPoint, QPointF
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtWidgets import QSpinBox

    w, app = window
    w.resize(480, 360)
    w._show_tab("analyses")
    app.processEvents()
    scroll = w.pages["analyses"]
    combo = w.analysis_widget.selector
    spin = QSpinBox(w.analysis_widget)
    spin.setValue(45)

    def wheel(target):
        point = target.rect().center()
        event = QWheelEvent(
            QPointF(point),
            QPointF(target.mapToGlobal(point)),
            QPoint(),
            QPoint(0, -120),
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
            Qt.ScrollPhase.NoScrollPhase,
            False,
        )
        QApplication.sendEvent(target, event)
        app.processEvents()

    combo.setFocus()
    start = combo.currentIndex()
    scroll.verticalScrollBar().setValue(0)
    wheel(combo)
    assert combo.currentIndex() == start
    assert scroll.verticalScrollBar().value() > 0
    scroll.verticalScrollBar().setValue(0)
    wheel(spin.lineEdit())
    assert spin.value() == 45
    assert scroll.verticalScrollBar().value() > 0


def test_popup_expands_to_its_contents_and_large_view_can_be_restored(window):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QDialog

    w, app = window
    w.resize(480, 360)
    w._show_tab("walkway")
    panel = w.walkway_widget
    combo = panel.case_selector
    combo.setMaximumWidth(175)
    long_label = "Alternativa de corredor con acceso lateral para el periodo de mayor demanda"
    combo.addItem(long_label, "alternative")
    app.processEvents()
    combo.showPopup()
    app.processEvents()
    try:
        view = combo.view()
        screen = combo.screen().availableGeometry()
        assert screen.contains(view.window().geometry())
        assert view.viewport().width() > combo.width()
        assert view.viewport().width() >= view.fontMetrics().horizontalAdvance(long_label)
        assert view.viewport().rect().contains(view.visualRect(combo.model().index(1, 0)).center())
    finally:
        combo.hidePopup()
    old_parent = panel.canvas.parentWidget()
    QTimer.singleShot(0, lambda: QApplication.activeModalWidget().accept())
    panel.canvas.open_large()
    assert panel.canvas.parentWidget() is old_parent
    assert not isinstance(panel.canvas.parentWidget(), QDialog)
    w.wide_action.trigger()
    app.processEvents()
    assert w.wide_action.isChecked() and w.isMaximized()
    w.wide_action.trigger()
    app.processEvents()
    assert (w.width(), w.height()) == (480, 360)

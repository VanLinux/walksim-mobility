"""Ventana principal de WalkSim Mobility."""

from __future__ import annotations

import logging
import math
import platform
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QThread, QUrl, Signal
from PySide6.QtGui import QAction, QActionGroup, QDesktopServices, QPainter, QPalette, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QBoxLayout,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from walksim import __version__
from walksim.csv_io import write_template
from walksim.domain.analysis import METHODS
from walksim.domain.models import CorridorScenario, DirectionResult, ProjectInfo, SimulationResult
from walksim.project import ProjectState, load_project, save_project
from walksim.report import write_report
from walksim.report_scope import SCOPE_TITLES, select_report_state
from walksim.sumo.runner import run_corridor_simulation
from walksim.ui.about_dialog import AboutDialog
from walksim.ui.access_widget import AccessWidget
from walksim.ui.analysis_widget import AnalysisWidget
from walksim.ui.controls import FullComboBox, guard_form_wheel
from walksim.ui.crossing_widget import CrossingWidget
from walksim.ui.demonstrations import CORRIDOR_DEMO, DEMO_PREFIX, example_case, is_blank_case
from walksim.ui.navigation import CORRIDOR_TABS, RELATIONSHIPS, SUMMARIES, TAB_ORDER, tab_icon
from walksim.ui.plaza_widget import PlazaWidget
from walksim.ui.shared_widget import SharedWidget
from walksim.ui.styles import apply_theme, theme_colors
from walksim.ui.terminal_widget import TerminalWidget
from walksim.ui.walkway_widget import WalkwayWidget

MANUAL_URL = (
    "https://vanlinux.github.io/movilidad-urbana/software/manuales/"
    "Manual_Usuario_WalkSim_Mobility_v3_4_2.pdf"
)
OVERLEAF_URL = "https://www.overleaf.com/project"

CORRIDOR_ENTRIES = (
    ("length_m", "Longitud (m)"),
    ("width_m", "Ancho útil (m)"),
    ("flow_ab_pph", "Flujo A → B (peat/h)"),
    ("flow_ba_pph", "Flujo B → A (peat/h)"),
    ("walking_speed_mps", "Velocidad de referencia (m/s)"),
    ("analysis_time_s", "Periodo de análisis (min)"),
    ("seed", "Semilla"),
)


class SimulationWorker(QThread):
    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(self, scenario: CorridorScenario, parent: QWidget) -> None:
        super().__init__(parent)
        self.scenario = scenario

    def run(self) -> None:
        try:
            self.succeeded.emit(run_corridor_simulation(self.scenario))
        except Exception as exc:
            logging.getLogger(__name__).exception("Error al simular el corredor")
            self.failed.emit(str(exc))


class MetricCard(QFrame):
    def __init__(self, label: str, value: str = "—", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("metricCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 12, 15, 12)
        layout.setSpacing(3)

        label_widget = QLabel(label)
        label_widget.setObjectName("metricLabel")
        label_widget.setWordWrap(True)
        self.value = QLabel(value)
        self.value.setObjectName("metricValue")
        self.detail = QLabel("")
        self.detail.setObjectName("pageSubtitle")
        self.detail.setWordWrap(True)

        layout.addWidget(label_widget)
        layout.addWidget(self.value)
        layout.addWidget(self.detail)

    def set_metric(self, value: str, detail: str = "") -> None:
        self.value.setText(value)
        self.detail.setText(detail)


class CorridorPreview(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(260)
        self.scenario: CorridorScenario | None = None

    def set_scenario(self, scenario: CorridorScenario | None) -> None:
        self.scenario = scenario
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        if self.scenario is None:
            painter.setPen(self.palette().color(QPalette.ColorRole.Text))
            painter.drawText(
                self.rect().adjusted(12, 0, -12, 0),
                Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                "Capture la geometría y la demanda para ver el esquema.",
            )
            return

        rect = self.rect().adjusted(45, 55, -45, -65)
        painter.setPen(QPen(self.palette().color(QPalette.ColorRole.Mid), 2))
        painter.setBrush(self.palette().color(QPalette.ColorRole.AlternateBase))
        painter.drawRoundedRect(rect, 8, 8)

        painter.setPen(self.palette().color(QPalette.ColorRole.Text))
        painter.drawText(rect.left(), rect.top() - 18, "A")
        painter.drawText(rect.right() - 10, rect.top() - 18, "B")

        painter.setPen(QPen(self.palette().color(QPalette.ColorRole.Text), 3))
        y1 = rect.center().y() - 28
        y2 = rect.center().y() + 28
        painter.drawLine(rect.left() + 30, y1, rect.right() - 30, y1)
        painter.drawLine(rect.right() - 30, y2, rect.left() + 30, y2)

        painter.setPen(self.palette().color(QPalette.ColorRole.Text))
        painter.drawText(
            rect,
            Qt.AlignmentFlag.AlignCenter,
            f"{self.scenario.length_m:.0f} m × {self.scenario.width_m:.2f} m",
        )
        painter.drawText(
            rect.left() + 18,
            rect.top() + 30,
            f"A → B    {self.scenario.flow_ab_pph:.0f} peat/h",
        )
        painter.drawText(
            rect.left() + 18,
            rect.bottom() - 20,
            f"B ← A    {self.scenario.flow_ba_pph:.0f} peat/h",
        )


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.last_output_dir: Path | None = None
        self.current_file: Path | None = None
        self.simulation_records: list[dict] = []
        self._loading = True
        self._busy = False
        self.worker: SimulationWorker | None = None
        self._results_source = "walkway"
        self._previous_workspace = None
        self._pending_walkway_case = None
        self._walkway_split_sizes = [365, 780]

        self.setWindowTitle(f"WalkSim Mobility {__version__}")
        self.settings = QSettings("VanLinux", "WalkSim Mobility")
        self.theme = str(self.settings.value("appearance/theme", "light"))
        if self.theme not in ("light", "dark"):
            self.theme = "light"
        apply_theme(QApplication.instance(), self.theme)
        guard_form_wheel(QApplication.instance())
        self.setMinimumSize(480, 360)
        available = self.screen().availableGeometry()
        self.resize(min(1280, available.width()), min(820, available.height()))

        self._create_actions()
        self._create_menu()
        self._build_ui()
        self._apply_responsive_layout()
        self._update_preview()
        self._connect_project_signals()
        self._loading = False
        self._set_clean()
        self._show_tab("home")
        self._update_context_actions()

    def _create_actions(self) -> None:
        self.new_action = QAction("Nuevo estudio", self)
        self.new_action.setShortcut("Ctrl+N")
        self.new_action.triggered.connect(self.new_project)
        self.open_action = QAction("Abrir .wksim…", self)
        self.open_action.setShortcut("Ctrl+O")
        self.open_action.triggered.connect(self.open_project_dialog)
        self.save_action = QAction("Guardar .wksim", self)
        self.save_action.setShortcut("Ctrl+S")
        self.save_action.triggered.connect(self.save_current)
        self.save_as_action = QAction("Guardar como…", self)
        self.save_as_action.setShortcut("Ctrl+Shift+S")
        self.save_as_action.triggered.connect(self.save_as)
        self.report_action = QAction("Exportar reporte .tex…", self)
        self.report_action.triggered.connect(self.export_report)

        self.demo_action = QAction("Cargar caso demostrativo", self)
        self.demo_action.triggered.connect(self.choose_demo)
        self.simulate_action = QAction("Simular caso demostrativo", self)
        self.simulate_action.triggered.connect(self.simulate_example)

        self.wide_action = QAction("Ampliar área de trabajo", self)
        self.wide_action.setCheckable(True)
        self.wide_action.setShortcut("F11")
        self.wide_action.toggled.connect(self.set_wide_view)

        self.manual_action = QAction("Manual", self)
        self.manual_action.triggered.connect(lambda: QDesktopServices.openUrl(QUrl(MANUAL_URL)))
        self.overleaf_action = QAction("Link Overleaf", self)
        self.overleaf_action.triggered.connect(lambda: QDesktopServices.openUrl(QUrl(OVERLEAF_URL)))
        self.method_action = QAction("Metodología Walkway", self)
        self.method_action.triggered.connect(self.show_methodology)
        self.about_action = QAction("Acerca de", self)
        self.about_action.triggered.connect(self.show_about)

        self.theme_actions = QActionGroup(self)
        self.theme_actions.setExclusive(True)
        for label, mode in (("Modo claro", "light"), ("Modo oscuro", "dark")):
            action = QAction(label, self.theme_actions)
            action.setCheckable(True)
            action.setData(mode)
            action.setChecked(mode == self.theme)
            action.triggered.connect(lambda _checked, value=mode: self.set_theme(value))

        self.quit_action = QAction("Salir", self)
        self.quit_action.setShortcut("Ctrl+Q")
        self.quit_action.triggered.connect(self.close)

    def _create_menu(self) -> None:
        file_menu = self.menuBar().addMenu("Archivo")
        file_menu.addActions(
            [self.new_action, self.open_action, self.save_action, self.save_as_action]
        )
        file_menu.addSeparator()
        file_menu.addAction(self.report_action)
        file_menu.addSeparator()
        file_menu.addAction(self.quit_action)
        project_menu = self.menuBar().addMenu("Proyecto")
        project_menu.addActions([self.demo_action, self.simulate_action])

        appearance_menu = self.menuBar().addMenu("Apariencia")
        appearance_menu.addActions(self.theme_actions.actions())
        appearance_menu.addSeparator()
        appearance_menu.addAction(self.wide_action)

        help_menu = self.menuBar().addMenu("Ayuda")
        help_menu.addActions([self.manual_action, self.overleaf_action, self.method_action])
        help_menu.addSeparator()
        help_menu.addAction(self.about_action)

    def _build_ui(self) -> None:
        central = QWidget()
        central.setAutoFillBackground(True)
        root = QVBoxLayout(central)
        self.root_layout = root
        root.setContentsMargins(22, 18, 22, 12)
        root.setSpacing(12)

        self.tabs = self._tab_widget()
        self.corridor_tabs = self._tab_widget()
        self.corridor_tabs.setObjectName("workspaceTabs")
        self.corridor_tabs.setProperty("workspace", "corridors")
        self.scope_tab = self._build_scope_tab()
        self.project_tab = self._build_project_tab()
        self.corridor_tab = self._build_corridor_tab()
        self.results_tab = self._build_corridor_results_view()
        self.analysis_widget = AnalysisWidget()
        self.analysis_widget.simulationImported.connect(self._import_corridor)
        self.analysis_widget.simulationRequested.connect(self.prepare_analysis_simulation)
        self.walkway_widget = WalkwayWidget()
        self.walkway_widget.busyChanged.connect(self._walkway_busy)
        self.walkway_widget.simulationCompleted.connect(self._walkway_simulated)
        self.walkway_widget.set_dark(self.theme == "dark")
        self.access_widget = AccessWidget()
        self.access_widget.busyChanged.connect(self._access_busy)
        self.access_widget.set_dark(self.theme == "dark")
        self.plaza_widget = PlazaWidget()
        self.plaza_widget.busyChanged.connect(self._plaza_busy)
        self.plaza_widget.set_dark(self.theme == "dark")
        self.shared_widget = SharedWidget()
        self.shared_widget.busyChanged.connect(self._shared_busy)
        self.shared_widget.set_dark(self.theme == "dark")
        self.crossing_widget = CrossingWidget()
        self.crossing_widget.busyChanged.connect(self._crossing_busy)
        self.crossing_widget.set_dark(self.theme == "dark")
        self.terminal_widget = TerminalWidget()
        self.terminal_widget.busyChanged.connect(self._terminal_busy)
        self.terminal_widget.set_dark(self.theme == "dark")
        widgets = {
            "home": self.scope_tab,
            "project": self.project_tab,
            "walkway": self.walkway_widget,
            "corridor_results": self.results_tab,
            "corridor": self.corridor_tab,
            "analyses": self.analysis_widget,
            "access": self.access_widget,
            "terminal": self.terminal_widget,
            "plaza": self.plaza_widget,
            "shared": self.shared_widget,
            "crossing": self.crossing_widget,
        }
        self.pages = {"corridors": self.corridor_tabs}
        for key, label in (*TAB_ORDER, *CORRIDOR_TABS):
            if key == "corridors":
                page = self.corridor_tabs
            else:
                page = widgets[key] if key == "home" else self._scrollable(widgets[key])
                page.setProperty("workspace", key)
                self.pages[key] = page
            tabs = self.corridor_tabs if key in dict(CORRIDOR_TABS) else self.tabs
            tabs.addTab(page, label)
        self._refresh_navigation_icons()
        self.tabs.currentChanged.connect(self._workspace_changed)
        self.corridor_tabs.currentChanged.connect(self._workspace_changed)
        root.addWidget(self.tabs, 1)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(6)
        self.progress.hide()
        root.addWidget(self.progress)

        self.setCentralWidget(central)
        self.statusBar().showMessage("WalkSim Mobility listo")

    def _build_scope_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 12, 0, 0)

        self.scope_browser = QTextBrowser()
        self.scope_browser.setOpenExternalLinks(True)
        self._refresh_scope_text()
        layout.addWidget(self.scope_browser)
        return page

    def _refresh_scope_text(self) -> None:
        colors = theme_colors(self.theme)
        font = QApplication.font()
        self.scope_browser.document().setDefaultFont(font)
        self.scope_browser.setHtml(
            f"""
            <style>
              body {{ font-family: '{font.family()}'; color: {colors["ink"]}; margin: 16px; }}
              h1 {{ color: {colors["ink"]}; font-size: 24pt; margin-bottom: 4px; }}
              h2 {{ color: {colors["ink"]}; font-size: 13pt; margin-bottom: 4px; }}
              .lead {{ color: {colors["muted"]}; font-size: 11pt; }}
              .panel {{ background: {colors["alternate"]}; }}
              td {{ border-bottom: 1px solid {colors["line"]}; padding: 5px 10px; }}
              a {{ color: {colors["ink"]}; }}
            </style>
            <h1>WalkSim Mobility</h1>
            <p class="lead"><b>Inicio y alcance · Ingeniería peatonal y ciclista</b><br>
            Herramienta libre para evaluar capacidad, operación y movilidad en instalaciones
            de transporte.</p>
            <table cellspacing="0">
              <tr><td><b>Versión</b></td><td>{__version__}</td></tr>
              <tr><td><b>Desarrollador</b></td><td>Héctor Alonso Benítez García</td></tr>
              <tr><td><b>Licencia</b></td><td>GNU General Public License v3.0</td></tr>
              <tr><td><b>Plataforma actual</b></td><td>{platform.system()}</td></tr>
              <tr><td><b>Repositorio</b></td><td>
                <a href="https://github.com/VanLinux/walksim-mobility">
                github.com/VanLinux/walksim-mobility</a></td></tr>
            </table>
            <p class="panel"><b>Pestañas:</b> dos anillos identifican vistas agrupadas;
            un anillo identifica entornos con datos y reportes propios.</p>
            <h2>Alcance implementado</h2>
            <ul>
              <li><b>Corredores:</b> nivel de servicio, ancho o demanda admisible y resultados
              de microsimulación. Complementarios cubre aceras, esperas, escaleras y cruces.</li>
              <li><b>Terminales:</b> ocupación de zonas y andenes, taquillas,
              programación del servicio y mapas de densidad. Avanzado permite combinar
              la fila de taquillas con recorridos de transferencia.</li>
              <li><b>Accesos, plazas, senderos y cruces:</b> capacidad y espera, flujos
              cruzados, convivencia peatón–bicicleta y operación de un cruce aislado.</li>
            </ul>
            <h2>Flujo de trabajo</h2>
            <ol>
              <li>Identifica el proyecto y escribe el nombre del analista.</li>
              <li>Captura datos, importa un CSV o elige
              <b>Proyecto → Cargar caso demostrativo</b>.</li>
              <li>Calcula los indicadores y simula cuando necesites revisar recorridos,
              acumulación o colas. Los botones azules identifican la microsimulación.</li>
              <li>Guarda el estudio en <b>.wksim</b> y exporta el informe del entorno activo
              en <b>.tex</b> desde Archivo.</li>
            </ol>
            <h2>Supuestos principales</h2>
            <ul>
              <li>Los aforos, velocidades y periodos deben representar el sitio analizado.</li>
              <li>Los cálculos por zona se basan en ocupaciones medias o conteos simultáneos.
              La cola estacionaria exige el patrón de llegadas y servicio del modelo elegido.</li>
              <li>La microsimulación usa geometrías simplificadas; distingue los resultados
              de la observación de los recorridos que concluyen durante el despeje.</li>
            </ul>
            <h2>No incluido todavía</h2>
            <p>Optimización de semáforos y redes de terminales, geometría multinivel,
            obstáculos detallados, evacuación ni certificación de accesibilidad o seguridad.</p>
            """,
        )

    def _build_project_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 12, 0, 0)

        banner = QLabel("Los datos de identificación documentan el estudio.")
        banner.setObjectName("infoBanner")
        banner.setWordWrap(True)
        layout.addWidget(banner)

        box = QGroupBox("Identificación del estudio")
        form = QFormLayout(box)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)

        self.project_name = QLineEdit()
        self.project_name.setPlaceholderText("Nombre del estudio")
        self.project_location = QLineEdit()
        self.project_analyst = QLineEdit()
        self.project_notes = QPlainTextEdit()
        self.project_notes.setMaximumHeight(150)
        self.project_notes.setPlaceholderText(
            "Origen de aforos, horario, supuestos, condiciones observadas…"
        )

        form.addRow("Proyecto:", self.project_name)
        form.addRow("Ubicación:", self.project_location)
        form.addRow("Analista:", self.project_analyst)
        form.addRow("Notas:", self.project_notes)
        layout.addWidget(box)
        layout.addStretch()
        return page

    def _build_corridor_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 12, 0, 0)

        summary = QLabel(SUMMARIES["corridor"])
        summary.setObjectName("pageSubtitle")
        summary.setProperty("workspaceSummary", True)
        summary.setWordWrap(True)
        layout.addWidget(summary)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.corridor_splitter = splitter
        splitter.setChildrenCollapsible(False)

        parameters = QGroupBox("Parámetros del corredor")
        form = QFormLayout(parameters)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)

        self.corridor_entries = {}
        for key, label in CORRIDOR_ENTRIES:
            entry = QLineEdit("42" if key == "seed" else "")
            if key != "seed":
                entry.setPlaceholderText("Sin capturar")
            entry.setAccessibleName(label)
            self.corridor_entries[key] = entry
            entry.textChanged.connect(self._update_preview)
            form.addRow(label + ":", entry)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.addWidget(parameters)

        model_note = QLabel("Corredor recto y bidireccional de ancho uniforme.")
        model_note.setObjectName("pageSubtitle")
        model_note.setWordWrap(True)
        left_layout.addWidget(model_note)

        simulate_button = QPushButton("Simular corredor")
        simulate_button.setObjectName("simulationButton")
        simulate_button.clicked.connect(self.simulate)
        self.simulate_button = simulate_button
        left_layout.addWidget(simulate_button)
        import_csv = QPushButton("Importar escenario CSV")
        import_csv.clicked.connect(self.analysis_widget_import_csv)
        template_csv = QPushButton("Descargar plantilla del corredor")
        template_csv.clicked.connect(self.download_corridor_template)
        left_layout.addWidget(import_csv)
        left_layout.addWidget(template_csv)
        left_layout.addStretch()

        preview_box = QGroupBox("Esquema del escenario")
        preview_layout = QVBoxLayout(preview_box)
        self.preview = CorridorPreview()
        preview_layout.addWidget(self.preview)

        preview_note = QLabel(
            "Esquema orientativo de la longitud, el ancho útil y los flujos por sentido."
        )
        preview_note.setObjectName("pageSubtitle")
        preview_note.setWordWrap(True)
        preview_layout.addWidget(preview_note)

        splitter.addWidget(left)
        splitter.addWidget(preview_box)
        splitter.setSizes([470, 650])
        layout.addWidget(splitter, 1)

        return page

    def _build_corridor_results_view(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 12, 0, 0)
        summary = QLabel(SUMMARIES["corridor_results"])
        summary.setObjectName("pageSubtitle")
        summary.setProperty("workspaceSummary", True)
        summary.setWordWrap(True)
        layout.addWidget(summary)
        top = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.shared_results_header_layout = top
        self.results_source_label = QLabel()
        self.results_source_label.setWordWrap(True)
        self.results_source_label.setTextFormat(Qt.TextFormat.PlainText)
        self.results_source_label.setObjectName("infoBanner")
        top.addWidget(self.results_source_label, 1)
        self.results_return_button = QPushButton("Volver a Walkway")
        self.results_return_button.clicked.connect(lambda: self._show_tab(self._results_source))
        top.addWidget(self.results_return_button)
        layout.addLayout(top)
        self.results_stack = QStackedWidget()
        self.walkway_results_host = QWidget()
        host_layout = QVBoxLayout(self.walkway_results_host)
        host_layout.setContentsMargins(0, 0, 0, 0)
        self.results_stack.addWidget(self.walkway_results_host)
        self.corridor_results_page = self._build_results_tab()
        self.results_stack.addWidget(self.corridor_results_page)
        layout.addWidget(self.results_stack)
        return page

    @staticmethod
    def _tab_widget() -> QTabWidget:
        tabs = QTabWidget()
        tabs.setDocumentMode(True)
        tabs.setUsesScrollButtons(True)
        tabs.tabBar().setExpanding(False)
        return tabs

    def _current_workspace(self):
        page = self.tabs.currentWidget()
        if page is self.corridor_tabs:
            page = self.corridor_tabs.currentWidget()
        return page.property("workspace") if page else None

    def _show_tab(self, key):
        page = self.pages[key]
        if self.corridor_tabs.indexOf(page) >= 0:
            if self.tabs.currentWidget() is not self.corridor_tabs:
                # Seleccionar primero la vista interna evita transiciones intermedias.
                self.corridor_tabs.blockSignals(True)
                self.corridor_tabs.setCurrentWidget(page)
                self.corridor_tabs.blockSignals(False)
                self.tabs.setCurrentWidget(self.corridor_tabs)
            else:
                self.corridor_tabs.setCurrentWidget(page)
        else:
            self.tabs.setCurrentWidget(page)

    def _refresh_navigation_icons(self):
        dark = self.theme == "dark"
        for key, label in TAB_ORDER:
            index = self.tabs.indexOf(self.pages[key])
            if key in {"home", "project"}:
                continue
            linked = key == "corridors"
            self.tabs.setTabIcon(index, tab_icon(linked, dark))
            hint = (
                "Entorno compartido: Walkway, resultados, Corredor libre y Complementarios."
                if linked else SUMMARIES[key]
            )
            self.tabs.setTabToolTip(index, hint)
            if hasattr(self.tabs.tabBar(), "setAccessibleTabName"):
                self.tabs.tabBar().setAccessibleTabName(index, label + ". " + hint)
        for key, _label in CORRIDOR_TABS:
            index = self.corridor_tabs.indexOf(self.pages[key])
            self.corridor_tabs.setTabToolTip(index, SUMMARIES[key] + "\n\n" + RELATIONSHIPS[key])

    def _workspace_changed(self, *_args):
        key = self._current_workspace()
        if key == "corridor_results" and self._previous_workspace in {"walkway", "corridor"}:
            self._results_source = self._previous_workspace
        self._previous_workspace = key
        self._sync_corridor_results()
        self._update_context_actions()

    def _sync_corridor_results(self):
        # Reuse the very same results widget, selections, tables and charts. No recalculation
        # or conversion into the different free-corridor measurement definitions takes place.
        results = self.walkway_widget.results
        in_results = self._current_workspace() == "corridor_results"
        if in_results and self._results_source == "walkway":
            if results.parentWidget() is not self.walkway_results_host:
                self._walkway_split_sizes = self.walkway_widget.splitter.sizes()
                self.walkway_results_host.layout().addWidget(results)
                results.show()
            self.results_stack.setCurrentWidget(self.walkway_results_host)
        else:
            if results.parentWidget() is self.walkway_results_host:
                self.walkway_widget.splitter.insertWidget(1, results)
                self.walkway_widget.splitter.setSizes(self._walkway_split_sizes)
                results.show()
            self.results_stack.setCurrentWidget(self.corridor_results_page)
        self._refresh_results_heading()

    def _refresh_results_heading(self):
        if self._results_source == "walkway":
            text = "Origen: Walkway · " + self.walkway_widget.current["name"]
            target = "Walkway"
        else:
            text, target = "Origen: Corredor libre", "Corredor libre"
        self.results_source_label.setText(text)
        self.results_return_button.setText("Volver a " + target)

    def _show_corridor_results(self, source):
        # A completed run keeps its own source even if another tab was opened while it ran.
        self._results_source = source
        self._previous_workspace = None
        self._show_tab("corridor_results")
        self._previous_workspace = "corridor_results"
        self._sync_corridor_results()
        self._update_context_actions()

    def _walkway_simulated(self, case_id):
        self._pending_walkway_case = case_id
        if not self._busy:
            self._open_walkway_results()

    def _open_walkway_results(self):
        case_id, self._pending_walkway_case = self._pending_walkway_case, None
        panel = self.walkway_widget
        if not any(c["id"] == case_id for c in panel.cases):
            return
        if panel.selected_id != case_id:
            panel.selected_id = case_id
            panel._refresh_selector()
            panel._load_current()
        self._show_corridor_results("walkway")

    def _build_results_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 12, 0, 0)

        top = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.results_header_layout = top
        title_box = QVBoxLayout()

        title = QLabel("Microsimulación de Corredor libre")
        title.setObjectName("sectionTitle")
        self.result_status = QLabel("Aún no se ha ejecutado una simulación.")
        self.result_status.setObjectName("pageSubtitle")
        self.result_status.setWordWrap(True)

        title_box.addWidget(title)
        title_box.addWidget(self.result_status)
        top.addLayout(title_box)
        top.addStretch()

        rerun = QPushButton("Simular nuevamente")
        rerun.setObjectName("simulationButton")
        rerun.setEnabled(False)
        rerun.clicked.connect(self.rerun_corridor)
        self.rerun_button = rerun
        top.addWidget(rerun)
        layout.addLayout(top)

        cards = QGridLayout()
        self.cards_layout = cards
        cards.setHorizontalSpacing(10)

        self.completed_card = MetricCard("RECORRIDOS COMPLETADOS")
        self.duration_card = MetricCard("TIEMPO MEDIO")
        self.speed_card = MetricCard("VELOCIDAD EFECTIVA")
        self.loss_card = MetricCard("TIEMPO PERDIDO")

        cards.addWidget(self.completed_card, 0, 0)
        cards.addWidget(self.duration_card, 0, 1)
        cards.addWidget(self.speed_card, 0, 2)
        cards.addWidget(self.loss_card, 0, 3)
        self.metric_cards = (
            self.completed_card,
            self.duration_card,
            self.speed_card,
            self.loss_card,
        )
        layout.addLayout(cards)

        self.results_table = QTableWidget(3, 6)
        self.results_table.setHorizontalHeaderLabels(
            [
                "Sentido",
                "Completados",
                "Tiempo medio (s)",
                "Velocidad (m/s)",
                "Tiempo perdido (s)",
                "Distancia media (m)",
            ]
        )
        self.results_table.verticalHeader().setVisible(False)
        self.results_table.setAlternatingRowColors(True)
        self.results_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.results_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.results_table.setMinimumHeight(180)
        self.results_table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        table_header = self.results_table.horizontalHeader()
        table_header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        table_header.setMinimumSectionSize(100)
        for column, width in enumerate((110, 130, 160, 160, 175, 180)):
            self.results_table.setColumnWidth(column, width)
        layout.addWidget(self.results_table, 1)

        self.output_label = QLabel("")
        self.output_label.setObjectName("pageSubtitle")
        self.output_label.setWordWrap(True)
        layout.addWidget(self.output_label)
        self.measurement_browser = QTextBrowser()
        self.measurement_browser.setMinimumHeight(180)
        layout.addWidget(self.measurement_browser)

        return page

    def _corridor_draft(self) -> dict[str, str]:
        return {key: entry.text() for key, entry in self.corridor_entries.items()}

    def _scenario_from_ui(self) -> CorridorScenario:
        values = {}
        for key, label in CORRIDOR_ENTRIES:
            raw = self.corridor_entries[key].text().strip()
            try:
                value = int(raw) if key == "seed" else float(raw.replace(",", "."))
                if not math.isfinite(value) or (key == "seed" and value > 2147483647):
                    raise ValueError()
            except (ValueError, OverflowError) as exc:
                raise ValueError(f"{label}: capture un valor válido.") from exc
            values[key] = value * 60 if key == "analysis_time_s" else value
        scenario = CorridorScenario(**values)
        if errors := scenario.validate():
            raise ValueError("\n".join(errors))
        return scenario

    def _update_preview(self, *_args) -> None:
        if hasattr(self, "preview"):
            try:
                self.preview.set_scenario(self._scenario_from_ui())
            except ValueError:
                self.preview.set_scenario(None)
        if hasattr(self, "pages") and not self._loading:
            self._update_context_actions()

    def set_wide_view(self, enabled: bool) -> None:
        if enabled:
            self._normal_geometry = self.saveGeometry()
            self.showMaximized()
        else:
            self.restoreGeometry(self._normal_geometry)
        self._apply_responsive_layout()

    @staticmethod
    def _scrollable(page: QWidget) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setWidget(page)
        return scroll

    def set_theme(self, mode: str) -> None:
        self.theme = mode
        self.settings.setValue("appearance/theme", mode)
        apply_theme(QApplication.instance(), mode)
        for action in self.theme_actions.actions():
            action.setChecked(action.data() == mode)
        position = self.scope_browser.verticalScrollBar().value()
        self._refresh_scope_text()
        self.scope_browser.verticalScrollBar().setValue(position)
        self.preview.update()
        self.walkway_widget.set_dark(mode == "dark")
        self.access_widget.set_dark(mode == "dark")
        self.plaza_widget.set_dark(mode == "dark")
        self.shared_widget.set_dark(mode == "dark")
        self.crossing_widget.set_dark(mode == "dark")
        self.terminal_widget.set_dark(mode == "dark")
        self._refresh_navigation_icons()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if hasattr(self, "metric_cards"):
            self._apply_responsive_layout()

    def _apply_responsive_layout(self) -> None:
        width = self.width()
        compact_window = width < 700 or self.height() < 520
        margins = (12, 8, 12, 8) if compact_window else (18, 10, 18, 10)
        self.root_layout.setContentsMargins(*margins)
        if hasattr(self, "walkway_widget"):
            self.walkway_widget.adapt(width)
            self.access_widget.adapt(width)
            self.plaza_widget.adapt(width)
            self.shared_widget.adapt(width)
            self.crossing_widget.adapt(width)
        compact = width < 900
        self.corridor_splitter.setOrientation(
            Qt.Orientation.Vertical if compact else Qt.Orientation.Horizontal
        )
        direction = (
            QBoxLayout.Direction.TopToBottom if width < 650 else QBoxLayout.Direction.LeftToRight
        )
        self.results_header_layout.setDirection(direction)
        self.shared_results_header_layout.setDirection(direction)
        columns = 1 if width < 650 else (2 if width < 1100 else 4)
        for card in self.metric_cards:
            self.cards_layout.removeWidget(card)
        for column in range(4):
            self.cards_layout.setColumnStretch(column, 0)
        for index, card in enumerate(self.metric_cards):
            self.cards_layout.addWidget(card, index // columns, index % columns)
        for column in range(columns):
            self.cards_layout.setColumnStretch(column, 1)

    def simulate(self) -> None:
        try:
            scenario = self._scenario_from_ui()
        except ValueError as exc:
            QMessageBox.warning(self, "Datos del escenario", str(exc))
            return
        self._start_corridor_simulation(scenario)

    def rerun_corridor(self) -> None:
        if self.simulation_records:
            last = self.simulation_records[-1]
            self._start_corridor_simulation(
                CorridorScenario(**last["scenario"]),
                example=last.get("name", "").startswith(DEMO_PREFIX),
            )

    def _start_corridor_simulation(self, scenario, *, example=False) -> None:
        errors = scenario.validate()

        if errors:
            QMessageBox.warning(self, "Datos del escenario", "\n".join(errors))
            return

        if self._busy:
            return
        self._busy = True
        self._set_busy(True)
        self.statusBar().showMessage("Simulando corredor… Puede guardar el estudio al terminar.")
        self.worker = SimulationWorker(scenario, self)
        self.worker.example = example
        self.worker.succeeded.connect(self._simulation_completed)
        self.worker.failed.connect(self._simulation_failed)
        self.worker.finished.connect(self._simulation_finished)
        self.worker.start()

    def _set_busy(self, busy: bool) -> None:
        self.progress.setVisible(busy)
        self.corridor_tab.setEnabled(not busy)
        self.walkway_widget.setEnabled(not busy)
        self.walkway_widget.results.setEnabled(not busy)
        self.access_widget.setEnabled(not busy)
        self.plaza_widget.setEnabled(not busy)
        self.shared_widget.setEnabled(not busy)
        self.crossing_widget.setEnabled(not busy)
        self.terminal_widget.setEnabled(not busy)
        self.rerun_button.setEnabled(not busy and bool(self.simulation_records))
        for action in (
            self.new_action,
            self.open_action,
            self.save_action,
            self.save_as_action,
        ):
            action.setEnabled(not busy)
        self._update_context_actions()

    def _simulation_failed(self, _detail: str) -> None:
        QMessageBox.critical(
            self,
            "No fue posible simular",
            "Revise los parámetros y la instalación según los requisitos del "
            "repositorio. El detalle técnico se conserva en la terminal.",
        )
        self.statusBar().showMessage("Simulación no ejecutada")

    def _simulation_finished(self) -> None:
        self._busy = False
        self._set_busy(False)
        if self.worker:
            self.worker.deleteLater()
            self.worker = None

    def _simulation_completed(self, run) -> None:
        scenario = self.worker.scenario
        self.last_output_dir = run.files.workdir
        record = {
            "scenario": asdict(scenario),
            "result": asdict(run.result),
            "created_at": datetime.now(UTC).isoformat(),
            "engine_version": getattr(run, "engine_version", "No registrada"),
            "measurements": getattr(run, "measurements", {}),
            "assumptions": [
                "La ocupación se integra durante el periodo de demanda; los tiempos medios "
                "incluyen recorridos completados hasta terminar el despeje.",
                "El espacio equivalente utiliza toda la longitud y el ancho útil del corredor. "
                "El LOS es indicativo del promedio global; no mide la zona más congestionada "
                "ni constituye una validación HCM local.",
                "El tiempo perdido simulado no es la demora de control de un cruce.",
            ],
        }
        if getattr(self.worker, "example", False):
            record["name"] = "Ejemplo · Corredor libre"
        self.simulation_records.append(record)
        self._show_simulation(record)
        self._mark_dirty()

    def _show_simulation(self, record: dict) -> None:
        self._results_source = "corridor"
        scenario = CorridorScenario(**record["scenario"])
        result = SimulationResult(
            **{key: DirectionResult(**value) for key, value in record["result"].items()}
        )
        self.completed_card.set_metric(
            str(result.total.completed_walks),
            "ambos sentidos",
        )
        self.duration_card.set_metric(
            f"{result.total.mean_duration_s:.1f} s",
            "recorridos completados",
        )
        self.speed_card.set_metric(
            f"{result.total.mean_speed_mps:.2f} m/s",
            "velocidad efectiva",
        )
        self.loss_card.set_metric(
            f"{result.total.mean_time_loss_s:.1f} s",
            "promedio por recorrido",
        )

        self._set_result_row(0, "A → B", result.ab)
        self._set_result_row(1, "B → A", result.ba)
        self._set_result_row(2, "Total", result.total)

        label = record.get("name", "Simulación completada")
        self.result_status.setText(f"{label} · semilla {scenario.seed}")
        self.output_label.setText(
            "Resultado conservado del escenario ejecutado. "
            "Archivo → Exportar reporte .tex incluye esta ejecución."
        )
        from html import escape

        from walksim.report import display

        rows = "".join(
            "<tr><td>" + escape(k) + "</td><td><b>" + escape(display(v)) + "</b></td></tr>"
            for k, v in record.get("measurements", {}).items()
        )
        self.measurement_browser.setHtml(
            "<table cellpadding='5'>"
            + rows
            + "</table><p>"
            + escape((record.get("assumptions") or [""])[0])
            + "</p><p>"
            + escape(
                "El LOS por espacio global es indicativo; no evalúa densidades locales máximas."
            )
            + "</p>"
        )

        self._show_corridor_results("corridor")
        self.statusBar().showMessage("Simulación completada")

    def _set_result_row(self, row: int, label: str, result: DirectionResult) -> None:
        values = [
            label,
            str(result.completed_walks),
            f"{result.mean_duration_s:.2f}",
            f"{result.mean_speed_mps:.3f}",
            f"{result.mean_time_loss_s:.2f}",
            f"{result.mean_route_length_m:.2f}",
        ]

        for column, value in enumerate(values):
            item = QTableWidgetItem(value)
            if column > 0:
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.results_table.setItem(row, column, item)

    def _connect_project_signals(self) -> None:
        for widget in (self.project_name, self.project_location, self.project_analyst):
            widget.textChanged.connect(self._mark_dirty)
        self.project_notes.textChanged.connect(self._mark_dirty)
        for widget in self.corridor_entries.values():
            widget.textChanged.connect(self._mark_dirty)
        self.analysis_widget.changed.connect(self._mark_dirty)
        self.walkway_widget.changed.connect(self._mark_dirty)
        self.walkway_widget.changed.connect(self._refresh_results_heading)
        self.access_widget.changed.connect(self._mark_dirty)
        self.plaza_widget.changed.connect(self._mark_dirty)
        self.shared_widget.changed.connect(self._mark_dirty)
        self.crossing_widget.changed.connect(self._mark_dirty)
        self.terminal_widget.changed.connect(self._mark_dirty)

    def _mark_dirty(self, *_args) -> None:
        if not self._loading:
            self.setWindowModified(True)
            self._update_context_actions()

    def _set_clean(self) -> None:
        title = self.current_file.name if self.current_file else "Estudio sin guardar"
        self.setWindowTitle(f"{title}[*] — WalkSim Mobility {__version__}")
        self.setWindowModified(False)

    def collect_project(self) -> ProjectState:
        self.analysis_widget._store_draft()
        try:
            corridor, draft = self._scenario_from_ui(), None
        except ValueError:
            corridor, draft = CorridorScenario(), self._corridor_draft()
        return ProjectState(
            ProjectInfo(
                self.project_name.text(),
                self.project_location.text(),
                self.project_analyst.text(),
                self.project_notes.toPlainText(),
            ),
            corridor,
            self.analysis_widget.method,
            self.analysis_widget.drafts,
            self.analysis_widget.names,
            self.analysis_widget.results,
            self.simulation_records,
            self.walkway_widget.export_state(),
            self.access_widget.export_state(),
            self.plaza_widget.export_state(),
            self.shared_widget.export_state(),
            self.crossing_widget.export_state(),
            corridor_draft=draft,
            terminal=self.terminal_widget.export_state(),
        )

    def save_to_path(self, path: str | Path) -> Path:
        saved = save_project(self.collect_project(), path)
        self.current_file = saved
        self._set_clean()
        self.statusBar().showMessage("Estudio guardado: " + saved.name)
        return saved

    def save_current(self, *_args) -> bool:
        if self._busy:
            return False
        if self.current_file is None:
            return self.save_as()
        try:
            self.save_to_path(self.current_file)
            return True
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "No fue posible guardar", str(exc))
            return False

    def save_as(self, *_args) -> bool:
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar estudio",
            str(self.current_file or "estudio.wksim"),
            "Proyecto WalkSim (*.wksim)",
        )
        if not path:
            return False
        try:
            self.save_to_path(path)
            return True
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "No fue posible guardar", str(exc))
            return False

    def _confirm_discard(self) -> bool:
        if not self.isWindowModified():
            return True
        answer = QMessageBox.question(
            self,
            "Cambios sin guardar",
            "¿Desea guardar sus avances?",
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Save,
        )
        if answer == QMessageBox.StandardButton.Cancel:
            return False
        return self.save_current() if answer == QMessageBox.StandardButton.Save else True

    def load_from_path(self, path: str | Path) -> None:
        candidate = load_project(path)
        self._apply_project(candidate)
        self.current_file = Path(path)
        self._set_clean()
        self.statusBar().showMessage("Estudio abierto: " + self.current_file.name)

    def open_project_dialog(self, *_args) -> None:
        if self._busy or not self._confirm_discard():
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "Abrir estudio", "", "Proyecto WalkSim (*.wksim)"
        )
        if path:
            try:
                self.load_from_path(path)
            except (ValueError, OSError) as exc:
                QMessageBox.warning(self, "No fue posible abrir", str(exc))

    def _apply_project(self, state: ProjectState) -> None:
        self._loading = True
        self._pending_walkway_case = None
        self._results_source = "walkway"
        self.project_name.setText(state.project.name)
        self.project_location.setText(state.project.location)
        self.project_analyst.setText(state.project.analyst)
        self.project_notes.setPlainText(state.project.notes)
        draft = state.corridor_draft
        if draft is None:
            self._set_corridor_entries(state.corridor)
        else:
            for key, raw in draft.items():
                self.corridor_entries[key].setText(raw)
        self._update_preview()
        self.analysis_widget.restore(
            state.active_method, state.drafts, state.draft_names, state.analyses
        )
        self.walkway_widget.restore(state.walkway)
        self.access_widget.restore(state.access)
        self.plaza_widget.restore(state.plaza)
        self.shared_widget.restore(state.shared)
        self.crossing_widget.restore(state.crossing)
        self.terminal_widget.restore(state.terminal)
        self.simulation_records = state.simulations
        self.last_output_dir = None
        if self.simulation_records:
            self._show_simulation(self.simulation_records[-1])
        else:
            self.results_table.clearContents()
            for card in self.metric_cards:
                card.set_metric("—")
            self.result_status.setText("Aún no se ha ejecutado una simulación.")
            self.output_label.clear()
            self.measurement_browser.clear()
        self._show_tab(
            "plaza"
            if state.plaza and any(c.get("analytical") for c in state.plaza["cases"])
            else "access"
            if state.access and any(c.get("analytical") for c in state.access["cases"])
            else "walkway"
            if state.walkway
            else "project"
        )
        if state.shared and any(c.get("analytical") for c in state.shared["cases"]):
            self._show_tab("shared")
        if state.crossing and any(c.get("analytical") for c in state.crossing["cases"]):
            self._show_tab("crossing")
        if state.terminal:
            self._show_tab("terminal")
        self._sync_corridor_results()
        self._loading = False
        self.rerun_button.setEnabled(bool(self.simulation_records))
        self._update_context_actions()

    def new_project(self, *_args) -> None:
        if self._busy or not self._confirm_discard():
            return
        self._apply_project(ProjectState(
            project=ProjectInfo(name=""),
            corridor_draft={key: "42" if key == "seed" else "" for key in self.corridor_entries},
        ))
        self._show_tab("home")
        self.current_file = None
        self._set_clean()

    def _active_scope(self):
        key = self._current_workspace()
        if key == "corridor_results":
            return self._results_source
        return key if key in SCOPE_TITLES else None

    def _update_context_actions(self, *_args):
        scope = self._active_scope()
        label = SCOPE_TITLES.get(scope, "")
        self.report_action.setEnabled(bool(scope) and not self._busy)
        self.report_action.setToolTip(
            "Exportar únicamente los resultados de " + label
            if scope
            else "Seleccione una ventana de trabajo para exportar su reporte."
        )
        self.demo_action.setEnabled(not self._busy)
        self.simulate_action.setEnabled(not self._busy and self._demo_ready(scope))
        self.simulate_action.setStatusTip(
            "Ejecuta el caso demostrativo seleccionado. Use primero Cargar caso demostrativo."
        )

    def _active_report_state(self):
        state = self.collect_project()
        if self._current_workspace() == "corridor":
            # No exportar una ejecución antigua como si correspondiera al formulario actual.
            state.simulations = (
                [r for r in state.simulations if r["scenario"] == asdict(state.corridor)]
                if state.corridor_draft is None else []
            )
        return select_report_state(state, self._active_scope())

    def export_report(self, *_args) -> None:
        if self._busy:
            return
        try:
            state = self._active_report_state()
        except ValueError as exc:
            QMessageBox.information(self, "Reporte de la ventana activa", str(exc))
            return
        if not self.project_analyst.text().strip():
            analyst, accepted = QInputDialog.getText(
                self, "Analista del estudio", "Nombre del analista:"
            )
            if not accepted or not analyst.strip():
                return
            self.project_analyst.setText(analyst.strip())
            state.project.analyst = analyst.strip()
        scope = self._active_scope()
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar reporte · " + SCOPE_TITLES[scope],
            "informe_" + scope + ".tex",
            "LaTeX (*.tex)",
        )
        if path:
            try:
                write_report(
                    state, path if path.lower().endswith(".tex") else path + ".tex", scope=scope
                )
                self.statusBar().showMessage("Reporte LaTeX exportado · " + SCOPE_TITLES[scope])
            except (ValueError, OSError) as exc:
                QMessageBox.warning(self, "No fue posible exportar", str(exc))

    def analysis_widget_import_csv(self, *_args) -> None:
        self.analysis_widget.import_csv()

    def download_corridor_template(self, *_args) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Plantilla del corredor", "plantilla_simulation.csv", "CSV (*.csv)"
        )
        if path:
            try:
                write_template(
                    path if path.lower().endswith(".csv") else path + ".csv", "simulation"
                )
            except (ValueError, OSError) as exc:
                QMessageBox.warning(self, "No fue posible exportar", str(exc))

    def prepare_analysis_simulation(self, result: dict) -> None:
        if self._busy:
            return
        length, accepted = QInputDialog.getDouble(
            self,
            "Geometría del corredor",
            "Longitud a simular (m):",
            self.preview.scenario.length_m if self.preview.scenario else 100,
            5,
            2000,
            3,
        )
        if not accepted:
            return
        share, accepted = QInputDialog.getDouble(
            self,
            "Distribución por sentido",
            "Porcentaje de la demanda que circula A → B:",
            50,
            0,
            100,
            2,
        )
        if not accepted:
            return
        x = result["inputs"]
        period = 5 if result["method"] == "platoon" else x["period_min"]
        total = x["count"] * 60 / period
        scenario = asdict(CorridorScenario())
        scenario.update(
            length_m=length,
            width_m=result["metrics"]["Ancho efectivo (m)"],
            flow_ab_pph=total * share / 100,
            flow_ba_pph=total * (1 - share / 100),
            walking_speed_mps=x["speed_mps"],
            analysis_time_s=period * 60,
        )
        candidate = CorridorScenario(**scenario)
        if candidate.validate():
            QMessageBox.warning(self, "Escenario fuera de rango", "\n".join(candidate.validate()))
            return
        self._import_corridor(scenario)
        self.statusBar().showMessage("Escenario preparado; pulse Simular corredor para ejecutarlo.")

    def _set_corridor_entries(self, scenario: CorridorScenario) -> None:
        for key, value in asdict(scenario).items():
            if key == "analysis_time_s":
                value /= 60
            self.corridor_entries[key].setText(str(value))

    def _import_corridor(self, values: dict) -> None:
        self._set_corridor_entries(CorridorScenario(**values))
        self._update_preview()
        self._show_tab("corridor")
        self._mark_dirty()

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._busy:
            QMessageBox.information(
                self, "Simulación en curso", "Espere a que termine la simulación antes de cerrar."
            )
            event.ignore()
            return
        if self._confirm_discard():
            event.accept()
        else:
            event.ignore()

    def _demo_panel(self, scope):
        return {
            "walkway": self.walkway_widget,
            "access": self.access_widget,
            "terminal": self.terminal_widget,
            "plaza": self.plaza_widget,
            "shared": self.shared_widget,
            "crossing": self.crossing_widget,
        }.get(scope)

    def _demo_ready(self, scope):
        if scope == "corridor":
            try:
                return self._scenario_from_ui() == CORRIDOR_DEMO
            except ValueError:
                return False
        panel = self._demo_panel(scope)
        return panel is not None and panel.current["name"].startswith(DEMO_PREFIX)

    def choose_demo(self, *_args):
        if self._busy:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("Cargar caso demostrativo")
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel("¿En qué entorno quieres cargar los datos de ejemplo?"))
        options = FullComboBox(dialog)
        for key, title in SCOPE_TITLES.items():
            options.addItem(title, key)
        options.setCurrentIndex(max(0, options.findData(self._active_scope())))
        layout.addWidget(options)
        buttons = QHBoxLayout()
        load = QPushButton("Cargar")
        load.setObjectName("primaryButton")
        load.setDefault(True)
        load.clicked.connect(dialog.accept)
        cancel = QPushButton("Cancelar")
        cancel.clicked.connect(dialog.reject)
        buttons.addStretch()
        buttons.addWidget(cancel)
        buttons.addWidget(load)
        layout.addLayout(buttons)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.load_demo(options.currentData())
        dialog.deleteLater()

    def load_demo(self, scope):
        if self._busy:
            return
        if scope == "corridor":
            has_data = any(
                raw.strip() and (key != "seed" or raw != "42")
                for key, raw in self._corridor_draft().items()
            )
            if has_data and not self._demo_ready(scope):
                answer = QMessageBox.question(
                    self,
                    "Cargar caso demostrativo",
                    "¿Reemplazar los datos de captura de Corredor libre por el ejemplo? "
                    "Las ejecuciones guardadas se conservan.",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                    QMessageBox.StandardButton.Cancel,
                )
                if answer != QMessageBox.StandardButton.Yes:
                    return
            self._import_corridor(asdict(CORRIDOR_DEMO))
        elif scope == "analyses":
            panel = self.analysis_widget
            if (panel.case_name.text() or any(e.text() for e in panel.inputs.values())) and (
                QMessageBox.question(
                    self,
                    "Cargar caso demostrativo",
                    "¿Reemplazar el borrador del análisis seleccionado por el ejemplo? "
                    "Los casos calculados se conservan.",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                    QMessageBox.StandardButton.Cancel,
                ) != QMessageBox.StandardButton.Yes
            ):
                return
            for field in METHODS[panel.method].fields:
                panel.inputs[field.key].setText(str(field.default))
            panel.case_name.setText(DEMO_PREFIX + METHODS[panel.method].title)
        elif scope == "terminal":
            if not self.terminal_widget.load_demo():
                return
        else:
            panel = self._demo_panel(scope)
            if panel is None:
                return
            replace_empty = is_blank_case(panel.current, scope)
            limit = 2 if scope == "crossing" else 30
            if len(panel.cases) - int(replace_empty) >= limit:
                QMessageBox.information(
                    self, "Escenarios",
                    f"Esta ventana admite {limit} escenarios. Libere un espacio para el ejemplo.",
                )
                return
            if replace_empty:
                panel.cases.remove(panel.current)
            example = example_case(scope, SCOPE_TITLES[scope])
            panel.cases.append(example)
            panel.selected_id = example["id"]
            panel._refresh_selector()
            panel._load_current()
            panel.changed.emit()
        self._show_tab(scope)
        self._mark_dirty()
        self.statusBar().showMessage("Caso demostrativo cargado · " + SCOPE_TITLES[scope])

    def simulate_example(self, *_args):
        scope = self._active_scope()
        if self._busy or not self._demo_ready(scope):
            return
        if scope == "corridor":
            self._start_corridor_simulation(CORRIDOR_DEMO, example=True)
        else:
            self._demo_panel(scope).simulate()

    def _terminal_busy(self, busy: bool) -> None:
        self._busy = busy
        self._set_busy(busy)
        self.statusBar().showMessage(
            "Simulando terminal…" if busy else "Terminal lista para revisar"
        )

    def _crossing_busy(self, busy: bool) -> None:
        self._busy = busy
        self._set_busy(busy)
        self.statusBar().showMessage("Simulando cruce…" if busy else "Cruce listo para revisar")

    def _shared_busy(self, busy: bool) -> None:
        self._busy = busy
        self._set_busy(busy)
        self.statusBar().showMessage(
            "Simulando sendero compartido…" if busy else "Sendero listo para revisar"
        )

    def _plaza_busy(self, busy: bool) -> None:
        self._busy = busy
        self._set_busy(busy)
        self.statusBar().showMessage("Simulando plaza…" if busy else "Plaza lista para revisar")

    def _access_busy(self, busy: bool) -> None:
        self._busy = busy
        self._set_busy(busy)
        self.statusBar().showMessage(
            "Simulando accesos y colas…" if busy else "Acceso listo para revisar"
        )

    def _walkway_busy(self, busy: bool) -> None:
        if busy:
            self._pending_walkway_case = None
        self._busy = busy
        self._set_busy(busy)
        self.statusBar().showMessage(
            "Ejecutando escenario Walkway…" if busy else "Escenario Walkway listo para revisar"
        )
        if not busy and self._pending_walkway_case is not None:
            self._open_walkway_results()

    def show_methodology(self) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle("Metodología Walkway")
        dialog.resize(
            min(760, self.screen().availableGeometry().width()),
            min(640, self.screen().availableGeometry().height()),
        )
        layout = QVBoxLayout(dialog)
        browser = QTextBrowser()
        browser.setHtml(
            "<h1>Walkway · método y mediciones</h1>"
            "<p>HCM 7, capítulo 24, tablas 24-1 y 24-2: LOS por espacio peatonal, "
            "con umbrales convertidos exactamente a SI.</p>"
            "<p>Qd = Qh / PHF para demanda horaria. Si se proporciona un conteo directo, "
            "se usa Qd = 60N/T sin volver a aplicar PHF. T es 15 min en flujo aleatorio "
            "y 5 min para pelotones. Un PHF de 15 min no sustituye el conteo de 5 min.</p>"
            "<p>q = Qd/(60 WE), D = q/(60 S), M = 1/D. El diseño inverso busca un ancho "
            "o demanda admisible con margen para cumplir un LOS objetivo o mejor. "
            "Depende de la velocidad introducida; no predice ni calibra esa velocidad.</p>"
            "<p>La ocupación se integra durante el periodo observado posterior al "
            "calentamiento. "
            "Los tiempos corresponden a la cohorte que entra en ese periodo y termina antes "
            "del fin del despeje. El LOS simulado es indicativo del promedio global.</p>"
            "<p>La pendiente ≤5 % se documenta con la velocidad introducida. Los obstáculos "
            "reducen el ancho útil uniforme; no se dibujan como obstáculos puntuales. "
            "El ancho calculado no sustituye mínimos normativos de accesibilidad.</p>"
        )
        layout.addWidget(browser)
        close = QPushButton("Cerrar")
        close.clicked.connect(dialog.accept)
        layout.addWidget(close)
        dialog.exec()
        dialog.deleteLater()

    def show_about(self) -> None:
        dialog = AboutDialog(self)
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

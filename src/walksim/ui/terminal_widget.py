"""Entorno docente de terminales y áreas de transferencia."""

from __future__ import annotations

import copy
import logging
from html import escape

from matplotlib.figure import Figure
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from walksim.analysis.terminal_figures import draw_terminal
from walksim.domain.plaza import PORTS
from walksim.domain.terminal import (
    MAX_CASES,
    MAX_ZONES,
    PORT_NAMES,
    ROUTES,
    ZONE_TYPES,
    default_inputs,
    evaluate_operation,
    evaluate_queue,
    evaluate_zones,
    fresh,
    name_of_route,
    new_case,
    signature,
    with_current,
    zone_draft,
)
from walksim.plaza_io import export_matrix, import_matrix
from walksim.sumo.terminal import run_terminal_simulation, simulate_queue
from walksim.terminal_io import import_zones, zones_template
from walksim.terminal_reading import (
    MOVEMENT_LABELS,
    OP_LABELS,
    QUEUE_LABELS,
    QUEUE_SIM_LABELS,
    ZONE_LABELS,
    display,
    movement_context,
    rows,
)
from walksim.ui.controls import FullComboBox
from walksim.ui.demonstrations import DEMO_PREFIX
from walksim.ui.navigation import SUMMARIES
from walksim.ui.walkway_widget import StableCanvas
from walksim.walkway_io import write_rows

VIEWS = (
    ("zones", "Densidad por zona · básica"),
    ("mean", "Densidad media por celda · SUMO"),
    ("peak", "Densidad máxima por celda · SUMO"),
    ("queue", "Evolución de fila · eventos"),
)
BASIC_CALCS = {"zones": evaluate_zones, "queue": evaluate_queue, "operation": evaluate_operation}


class TerminalWorker(QThread):
    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(self, inputs, kind, parent):
        super().__init__(parent)
        self.inputs = copy.deepcopy(inputs)
        self.kind = kind

    def run(self):
        try:
            operation = run_terminal_simulation if self.kind == "movement" else simulate_queue
            self.succeeded.emit(operation(self.inputs))
        except Exception as exc:
            logging.getLogger(__name__).exception("No fue posible simular Terminales")
            self.failed.emit(str(exc))


def _note(text):
    label = QLabel(text)
    label.setObjectName("pageSubtitle")
    label.setWordWrap(True)
    return label


def _table(values):
    return (
        "<table cellpadding='4'>"
        + "".join(
            f"<tr><td>{escape(k)}</td><td><b>{escape(display(v))}</b></td></tr>" for k, v in values
        )
        + "</table>"
    )


class TerminalWidget(QWidget):
    changed = Signal()
    busyChanged = Signal(bool)

    def __init__(self):
        super().__init__()
        self.worker = None
        self.dark = False
        self.loading = True
        self.zone_index = 0
        self.fields, self.forms, self.outputs = {}, {}, {}
        self._drawn = None
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 10, 0, 0)
        title = QLabel("Terminales y áreas de transferencia")
        title.setObjectName("workTitle")
        title.setWordWrap(True)
        root.addWidget(title)
        summary = _note(SUMMARIES["terminal"])
        summary.setProperty("workspaceSummary", True)
        root.addWidget(summary)

        self.case_selector = self._combo()
        self.case_selector.currentIndexChanged.connect(self._switch_case)
        root.addWidget(self.case_selector)
        actions = QHBoxLayout()
        for label, callback in (
            ("Nuevo caso", lambda: self._add_case()),
            ("Duplicar", lambda: self._add_case(duplicate=True)),
            ("Renombrar", self._rename_case),
            ("Eliminar", self._delete_case),
        ):
            actions.addWidget(self._button(label, callback))
        root.addLayout(actions)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.setUsesScrollButtons(True)
        self.tabs.tabBar().setExpanding(False)
        root.addWidget(self.tabs, 1)
        self._build_zones()
        self._build_queue()
        self._build_operation()
        self._build_advanced()
        self._build_graphs()
        self.tabs.currentChanged.connect(self._tab_changed)
        self.restore({})

    @property
    def current(self):
        return next(case for case in self.cases if case["id"] == self.selected_id)

    @property
    def inputs(self):
        return self.current["inputs"]

    @staticmethod
    def _combo(items=()):
        combo = FullComboBox()
        combo.setSizeAdjustPolicy(
            FullComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        combo.setMinimumContentsLength(12)
        for label, value in items:
            combo.addItem(label, value)
        return combo

    @staticmethod
    def _button(label, callback, style=""):
        button = QPushButton(label)
        button.setObjectName(style)
        button.clicked.connect(callback)
        return button

    def _buttons(self, layout, entries):
        grid = QGridLayout()
        for i, (label, callback) in enumerate(entries):
            grid.addWidget(self._button(label, callback), i // 2, i % 2)
        layout.addLayout(grid)

    def _page(self, name):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 8, 8, 0)
        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setMinimumHeight(225)
        scroll.setWidget(page)
        self.tabs.addTab(scroll, name)
        return layout

    def _group(self, layout, title, group, specifications):
        box = QGroupBox(title)
        form = QFormLayout(box)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        for key, label, *spec in specifications:
            name = _note(label)
            if spec:
                widget = self._combo(spec[0])
                widget.currentIndexChanged.connect(
                    lambda _index, s=group, k=key, w=widget: self._edit(s, k, w.currentData())
                )
            else:
                widget = QLineEdit()
                widget.setMaxLength(200)
                widget.textChanged.connect(lambda text, s=group, k=key: self._edit(s, k, text))
            widget.setAccessibleName(label)
            self.fields[group, key] = widget
            self.forms[group, key] = form
            form.addRow(name, widget)
        layout.addWidget(box)
        return box

    def _output(self, layout, key):
        browser = QTextBrowser()
        browser.setMinimumHeight(210)
        layout.addWidget(browser)
        self.outputs[key] = browser

    def _build_zones(self):
        layout = self._page("Básico · Zonas")
        layout.addWidget(
            _note(
                "Dimensiona andenes, vestíbulos y otras zonas. Usa un conteo simultáneo "
                "o estima la ocupación con el flujo y la permanencia media."
            )
        )
        self.zone_selector = self._combo()
        self.zone_selector.setAccessibleName("Zona que se edita")
        self.zone_selector.currentIndexChanged.connect(self._switch_zone)
        layout.addWidget(self.zone_selector)
        self._buttons(
            layout,
            (
                ("Añadir zona", self._add_zone),
                ("Eliminar zona", self._delete_zone),
                ("Importar zonas CSV", self._import_zones),
                ("Plantilla de zonas CSV", self._zones_template),
            ),
        )
        self._group(
            layout,
            "Geometría y ocupación",
            "zones",
            [
                ("name", "Nombre de la zona"),
                ("kind", "Tipo", [(x, x) for x in ZONE_TYPES]),
                ("length_m", "Longitud (m)"),
                ("width_m", "Ancho bruto (m)"),
                ("excluded_m2", "Área excluida: borde, obstáculos u otros (m²)"),
                (
                    "basis",
                    "Base para estimar ocupación",
                    [("Conteo simultáneo", "count"), ("Flujo y permanencia", "flow")],
                ),
                ("people", "Personas presentes simultáneamente"),
                ("flow_pph", "Demanda media de la zona (personas/h)"),
                ("dwell_s", "Permanencia media (s)"),
                ("target_density", "Densidad objetivo (personas/m²) · opcional"),
                (
                    "criterion",
                    "Clasificación de nivel de servicio",
                    [("Sin clasificación", "none"), ("Espera de pie · FHWA/Fruin", "waiting")],
                ),
            ],
        )
        layout.addWidget(
            self._button("Calcular zonas", lambda: self.calculate("zones"), "primaryButton")
        )
        self._output(layout, "zones")

    def _build_queue(self):
        layout = self._page("Básico · Taquillas")
        layout.addWidget(
            _note(
                "Evalúa una fila común con servidores idénticos. Erlang C calcula esperas "
                "para llegadas Poisson y servicio exponencial; usa Avanzado para otros patrones."
            )
        )
        self._group(
            layout,
            "Llegadas y atención",
            "queue",
            [
                (
                    "arrival",
                    "Patrón de llegadas",
                    [
                        ("Poisson · intervalos aleatorios", "poisson"),
                        ("Intervalos constantes", "uniform"),
                        ("Descargas periódicas", "batch"),
                    ],
                ),
                (
                    "arrival_unit",
                    "Forma de introducir llegadas",
                    [("Tasa (personas/h)", "rate"), ("Intervalo medio (s/persona)", "gap")],
                ),
                ("arrival_value", "Tasa o intervalo de llegada (según la opción)"),
                ("batch_size", "Personas por descarga"),
                ("batch_headway_s", "Intervalo entre descargas (s)"),
                ("batch_release_s", "Duración de descarga (s) · 0 para simultánea"),
                (
                    "service",
                    "Distribución del servicio",
                    [("Exponencial", "exponential"), ("Constante", "constant")],
                ),
                (
                    "service_unit",
                    "Forma de introducir servicio",
                    [("Tiempo medio (s/persona)", "time"), ("Capacidad (personas/h)", "rate")],
                ),
                ("service_value", "Tiempo o capacidad por servidor (según la opción)"),
                ("servers", "Taquillas o servidores simultáneos"),
                ("waiting_area_m2", "Área útil de fila (m²) · opcional"),
                ("wait_goal_s", "Espera media objetivo (s) · opcional"),
            ],
        )
        layout.addWidget(
            self._button("Calcular taquillas", lambda: self.calculate("queue"), "primaryButton")
        )
        self._output(layout, "queue")

    def _build_operation(self):
        layout = self._page("Básico · Operación")
        layout.addWidget(
            _note(
                "Balancea demanda y oferta de abordaje. Estima frecuencia, intervalo, flota "
                "y capacidad nominal de posiciones de atención."
            )
        )
        self._group(
            layout,
            "Demanda y programación",
            "operation",
            [
                ("demand_pph", "Demanda de abordaje en el periodo crítico (personas/h)"),
                (
                    "basis",
                    "Programar con",
                    [("Intervalo (min)", "headway"), ("Frecuencia (veh/h)", "frequency")],
                ),
                ("schedule_value", "Intervalo o frecuencia (según la opción)"),
                ("vehicle_capacity", "Capacidad nominal por vehículo (personas)"),
                ("load_pct", "Ocupación objetivo del vehículo (%)"),
                ("cycle_min", "Tiempo de ciclo (min) · opcional"),
                ("berths", "Posiciones de atención simultáneas · opcional"),
                ("berth_use_s", "Ocupación por vehículo (s)"),
                ("recovery_s", "Despeje entre vehículos (s) · opcional"),
            ],
        )
        layout.addWidget(
            self._button("Calcular operación", lambda: self.calculate("operation"), "primaryButton")
        )
        self._output(layout, "operation")

    def _build_advanced(self):
        layout = self._page("Avanzado · SUMO")
        layout.addWidget(
            _note(
                "Simula la fila de taquillas por eventos y el desplazamiento dentro de una zona "
                "con SUMO. Puedes unirlos: las personas entran al recinto al terminar su atención."
            )
        )
        self._group(
            layout,
            "Periodos y semilla",
            "clock",
            [
                ("warmup_s", "Calentamiento (s)"),
                ("duration_s", "Observación (s)"),
                ("clearance_s", "Despeje máximo (s)"),
                ("bin_s", "Intervalo de series (s)"),
                ("seed", "Semilla"),
            ],
        ).setObjectName("simulationOptions")
        layout.addWidget(
            self._button(
                "Simular taquillas por eventos", lambda: self._run("queue_run"), "simulationButton"
            )
        )
        self._group(
            layout,
            "Recinto y accesos",
            "movement",
            [
                ("zone", "Zona de Básico · Zonas para simular", []),
                ("width_m", "Ancho de cada acceso (m)"),
                ("approach_m", "Longitud de cada acceso (m)"),
                ("speed_mps", "Velocidad peatonal deseada (m/s)"),
                ("cell_m", "Tamaño nominal de celda (m)"),
                (
                    "arrival",
                    "Llegadas OD continuas",
                    [("Uniformes", "uniform"), ("Poisson", "random")],
                ),
                (
                    "ticket_route",
                    "Ruta alimentada por Taquillas",
                    [
                        ("Ninguna", "off"),
                        *[(name_of_route(r), r) for r in ROUTES],
                    ],
                ),
                (
                    "burst_route",
                    "Ruta de descarga adicional",
                    [
                        ("Ninguna", "off"),
                        *[(name_of_route(r), r) for r in ROUTES],
                    ],
                ),
                ("burst_size", "Personas por descarga adicional"),
                ("burst_headway_s", "Intervalo entre descargas (s)"),
                ("burst_release_s", "Duración de descarga (s) · 0 para simultánea"),
            ],
        ).setObjectName("simulationOptions")
        layout.addWidget(
            _note(
                "Filas = origen; columnas = destino, en personas/h. Deja en cero la celda "
                "conectada "
                "a taquillas: sus llegadas provienen de Básico · Taquillas. La descarga adicional "
                "se suma al OD continuo. El área excluida reduce el ancho en una franja "
                "equivalente."
            )
        )
        self.matrix = QTableWidget(4, 4)
        labels = [PORT_NAMES[p] for p in PORTS]
        self.matrix.setHorizontalHeaderLabels(labels)
        self.matrix.setVerticalHeaderLabels(labels)
        self.matrix.setMinimumHeight(174)
        for i in range(4):
            for j in range(4):
                self.matrix.setColumnWidth(j, 77)
                item = QTableWidgetItem("0")
                if i == j:
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.matrix.setItem(i, j, item)
        self.matrix.cellChanged.connect(self._matrix_changed)
        layout.addWidget(self.matrix)
        self._buttons(
            layout,
            (
                ("Importar matriz OD", self._import_od),
                ("Matriz OD guía CSV", self._od_template),
            ),
        )
        layout.addWidget(
            self._button("Microsimular recinto con SUMO", self.simulate, "simulationButton")
        )
        self._output(layout, "advanced")

    def _build_graphs(self):
        layout = self._page("Gráficas y comparación")
        self.figures_page = self.tabs.count() - 1
        layout.addWidget(
            _note(
                "Compara casos con el mismo periodo y criterios. Las escalas del mapa se ajustan "
                "a cada caso; compara valores de la escala, además del color."
            )
        )
        self.view = self._combo([(label, key) for key, label in VIEWS])
        self.view.currentIndexChanged.connect(self._plot)
        layout.addWidget(self.view)
        self.figure = Figure(figsize=(8, 4.5))
        self.canvas = StableCanvas(self.figure)
        self.canvas.setMinimumHeight(300)
        self.canvas.setMaximumHeight(390)
        actions = QHBoxLayout()
        actions.addWidget(self._button("Ampliar gráfica", self.canvas.open_large))
        export = QPushButton("Exportar…")
        menu = QMenu(export)
        for label, callback in (
            ("Guardar gráfica PNG", self._save_plot),
            ("Indicadores CSV", self._export_indicators),
            ("Celdas del mapa CSV", self._export_cells),
            ("Series temporales CSV", self._export_series),
        ):
            menu.addAction(label, callback)
        export.setMenu(menu)
        actions.addWidget(export)
        layout.addLayout(actions)
        layout.addWidget(self.canvas)
        self._output(layout, "compare")

    def _tab_changed(self):
        self._plot()
        page = self.tabs.currentWidget()
        if isinstance(page, QScrollArea):
            page.verticalScrollBar().setValue(0)
        parent = self.parentWidget()
        while parent is not None:
            if isinstance(parent, QScrollArea):
                parent.verticalScrollBar().setValue(0)
                break
            parent = parent.parentWidget()

    def _edit(self, section, key, value):
        if self.loading or value is None:
            return
        raw = self._row() if section == "zones" else self.inputs[section]
        raw[key] = value
        if section == "zones" and key == "name":
            self._fill_zone_choices()
        self._change()

    def _matrix_changed(self, i, j):
        if not self.loading:
            self.inputs["movement"]["od"][i][j] = self.matrix.item(i, j).text()
            self._change()

    def _change(self):
        self._visibility()
        self._render()
        self.changed.emit()

    def _visible(self, section, keys, active):
        for key in keys:
            self.forms[section, key].setRowVisible(self.fields[section, key], active)

    def _visibility(self):
        count = self._row()["basis"] == "count"
        self._visible("zones", ("people",), count)
        self._visible("zones", ("flow_pph", "dwell_s"), not count)
        batch = self.inputs["queue"]["arrival"] == "batch"
        self._visible("queue", ("batch_size", "batch_headway_s", "batch_release_s"), batch)
        self._visible("queue", ("arrival_unit", "arrival_value"), not batch)
        burst = self.inputs["movement"]["burst_route"] != "off"
        self._visible("movement", ("burst_size", "burst_headway_s", "burst_release_s"), burst)

    def _row(self):
        return self.inputs["zones"][self.zone_index]

    def _refresh_cases(self):
        self.case_selector.blockSignals(True)
        self.case_selector.clear()
        for c in self.cases:
            self.case_selector.addItem(c["name"], c["id"])
        self.case_selector.setCurrentIndex(self.case_selector.findData(self.selected_id))
        self.case_selector.blockSignals(False)

    def _fill_zone_choices(self):
        for widget, selected in (
            (self.zone_selector, self.zone_index),
            (self.fields["movement", "zone"], int(self.inputs["movement"]["zone"])),
        ):
            widget.blockSignals(True)
            widget.clear()
            for i, row in enumerate(self.inputs["zones"]):
                widget.addItem(f"{i + 1}. {row['name'] or 'Zona sin nombre'}", str(i))
            widget.setCurrentIndex(selected)
            widget.blockSignals(False)

    def _fill_fields(self, sections):
        was_loading, self.loading = self.loading, True
        for (section, key), widget in self.fields.items():
            if section not in sections:
                continue
            source = self._row() if section == "zones" else self.inputs[section]
            if isinstance(widget, FullComboBox):
                widget.setCurrentIndex(widget.findData(str(source[key])))
            else:
                widget.setText(str(source[key]))
        self.loading = was_loading

    def _load(self):
        self.loading = True
        self.zone_index = 0
        self._refresh_cases()
        self._fill_zone_choices()
        self._fill_fields({"zones", "queue", "operation", "clock", "movement"})
        for i, row in enumerate(self.inputs["movement"]["od"]):
            for j, value in enumerate(row):
                self.matrix.item(i, j).setText(str(value))
        self.loading = False
        self._visibility()
        self._render()

    def _switch_case(self):
        if not self.loading and self.case_selector.currentData():
            self.selected_id = self.case_selector.currentData()
            self._load()
            self.changed.emit()

    def _switch_zone(self, index):
        if not self.loading and index >= 0:
            self.zone_index = index
            self._fill_fields({"zones"})
            self._visibility()

    def _add_zone(self):
        if len(self.inputs["zones"]) >= MAX_ZONES:
            QMessageBox.information(self, "Zonas", "Puedes capturar hasta ocho zonas por caso.")
            return
        self.inputs["zones"].append(
            zone_draft(f"Zona {len(self.inputs['zones']) + 1}", "Vestíbulo")
        )
        self.zone_index = len(self.inputs["zones"]) - 1
        self._fill_zone_choices()
        self._fill_fields({"zones"})
        self._change()

    def _delete_zone(self):
        zones = self.inputs["zones"]
        if len(zones) < 2:
            return
        if (
            QMessageBox.question(self, "Eliminar zona", "¿Eliminar la zona seleccionada?")
            != QMessageBox.StandardButton.Yes
        ):
            return
        zone_run = int(self.inputs["movement"]["zone"])
        zones.pop(self.zone_index)
        if zone_run >= self.zone_index:
            self.inputs["movement"]["zone"] = str(max(0, zone_run - 1))
        self.zone_index = min(self.zone_index, len(zones) - 1)
        self._fill_zone_choices()
        self._fill_fields({"zones"})
        self._change()

    def _add_case(self, *, duplicate=False, demo=False):
        empty = (
            len(self.cases) == 1
            and self.current["inputs"] == default_inputs()
            and not self.current["results"]
            and self.current["name"] == "Escenario base"
        )
        if len(self.cases) >= MAX_CASES:
            QMessageBox.information(self, "Casos", "Puedes guardar hasta ocho casos de Terminales.")
            return False
        if demo:
            case = new_case(DEMO_PREFIX + "Terminal de intercambio", demo=True)
        else:
            name, ok = QInputDialog.getText(self, "Caso de Terminales", "Nombre del nuevo caso:")
            if not ok or not name.strip():
                return False
            case = new_case(name.strip()[:200])
            if duplicate:
                case["inputs"] = copy.deepcopy(self.inputs)
        if empty and demo:
            self.cases.clear()
        self.cases.append(case)
        self.selected_id = case["id"]
        self._load()
        self.changed.emit()
        return True

    def load_demo(self):
        if self._add_case(demo=True):
            self.tabs.setCurrentIndex(0)
            return True
        return False

    def _rename_case(self):
        name, ok = QInputDialog.getText(
            self, "Renombrar caso", "Nombre del caso:", text=self.current["name"]
        )
        if ok and name.strip():
            self.current["name"] = name.strip()[:200]
            self._refresh_cases()
            self._change()

    def _delete_case(self):
        if len(self.cases) < 2:
            return
        if (
            QMessageBox.question(self, "Eliminar caso", "¿Eliminar este caso y sus resultados?")
            == QMessageBox.StandardButton.Yes
        ):
            self.cases.remove(self.current)
            self.selected_id = self.cases[0]["id"]
            self._load()
            self.changed.emit()

    def restore(self, study):
        self.cases = copy.deepcopy(study["cases"]) if study else [new_case()]
        self.selected_id = study["selected_id"] if study else self.cases[0]["id"]
        self._load()

    def export_state(self):
        case = self.current
        if (
            len(self.cases) == 1
            and case["name"] == "Escenario base"
            and case["inputs"] == default_inputs()
            and not case["results"]
        ):
            return {}
        return with_current(dict(cases=self.cases, selected_id=self.selected_id))

    def _record(self, key, data):
        self.current["results"][key] = dict(signature=signature(self.inputs, key), data=data)
        self._change()

    def calculate(self, key):
        try:
            result = BASIC_CALCS[key](self.inputs[key])
        except ValueError as exc:
            QMessageBox.warning(self, "Revise los datos", str(exc))
            return False
        self._record(key, result)
        return True

    def simulate(self):
        self._run("movement")

    def _run(self, kind):
        if self.worker is not None:
            return
        self.worker = TerminalWorker(self.inputs, kind, self)
        self.worker.succeeded.connect(self._succeeded)
        self.worker.failed.connect(self._failed)
        self.worker.finished.connect(self._finished)
        self.busyChanged.emit(True)
        self.worker.start()

    def _succeeded(self, result):
        self._record(self.worker.kind, result)
        self.view.setCurrentIndex(
            self.view.findData("mean" if self.worker.kind == "movement" else "queue")
        )
        self.tabs.setCurrentIndex(self.figures_page)

    def _failed(self, message):
        QMessageBox.warning(self, "No se pudo simular Terminales", message)

    def _finished(self):
        self.worker.deleteLater()
        self.worker = None
        self.busyChanged.emit(False)

    def _render(self):
        z = fresh(self.current, "zones")
        if z is None:
            text = "<p>Captura la geometría y ocupación. Pulsa <b>Calcular zonas</b>.</p>"
        else:
            text = (
                f"<h3>Mayor densidad: {escape(z['densest'])} · "
                f"{display(z['max_density'])} personas/m²</h3>"
                "<p>Consulta el esquema de colores en Gráficas y comparación.</p>"
            )
            for i, data in enumerate(z["rows"], 1):
                text += f"<h4>{i}. {escape(data['name'])}</h4>" + _table(rows(data, ZONE_LABELS))
        self.outputs["zones"].setHtml(text)
        for key, labels in (("queue", QUEUE_LABELS), ("operation", OP_LABELS)):
            data = fresh(self.current, key)
            self.outputs[key].setHtml(
                _table(rows(data, labels)) if data else "<p>Captura los datos y pulsa Calcular.</p>"
            )
        text = self._advanced_html()
        self.outputs["advanced"].setHtml(text)
        self.outputs["compare"].setHtml(self._comparison_html() + text)
        self._plot()

    def _advanced_html(self):
        queue, movement = (fresh(self.current, k) for k in ("queue_run", "movement"))
        if not queue and not movement:
            return "<p>Ejecuta la fila por eventos o la microsimulación del recinto.</p>"
        text = ""
        if queue:
            text += "<h3>Taquillas · simulación por eventos</h3>" + _table(
                rows(queue["summary"], QUEUE_SIM_LABELS)
            )
        if movement:
            result = movement["spatial"]
            text += "<h3>Recinto · mediciones SUMO</h3>"
            text += _table(movement_context(self.inputs, movement))
            text += _table(rows(result["summary"], MOVEMENT_LABELS))
            text += "<h4>Recorridos por origen y destino</h4>" + _table(
                (
                    name_of_route(f"{r['origin']}.{r['destination']}"),
                    f"{r['completed']} / {r['generated']} completos · "
                    f"viaje medio: {display(r['mean_trip_s'])} s",
                )
                for r in result["od"]
            )
            if result["warnings"]:
                text += (
                    "<ul>" + "".join(f"<li>{escape(t)}</li>" for t in result["warnings"]) + "</ul>"
                )
            if movement["queue"]:
                text += "<h4>Taquilla conectada · antes del recinto</h4>"
                text += _table(rows(movement["queue"]["summary"], QUEUE_SIM_LABELS))
        return text

    def _comparison_html(self):
        text = "<h3>Comparación de casos</h3>"
        for case in self.cases:
            z, q, op, movement = (
                fresh(case, k) for k in ("zones", "queue", "operation", "movement")
            )
            table = []
            if z:
                table.append(("Densidad mayor entre zonas (personas/m²)", z["max_density"]))
            if q:
                table.append(("Espera media analítica (s)", q["wait_s"]))
            if queue := fresh(case, "queue_run"):
                table.append(
                    ("Espera media de taquillas simulada (s)", queue["summary"]["mean_wait_s"])
                )
            if op:
                table.append(("Capacidad horaria (personas/h)", op["offered_pph"]))
            if movement:
                table.append(
                    (
                        "Densidad media SUMO (personas/m²)",
                        movement["spatial"]["summary"]["mean_density"],
                    )
                )
            text += f"<h4>{escape(case['name'])}</h4>"
            text += _table(table) if table else "<p>Sin indicadores vigentes.</p>"
        return text

    def _graph_data(self):
        key = self.view.currentData()
        if key == "zones":
            return fresh(self.current, "zones")
        movement = fresh(self.current, "movement")
        if key == "queue":
            return fresh(self.current, "queue_run") or (movement and movement["queue"])
        return movement and movement["spatial"]

    def _plot(self):
        if self.tabs.currentIndex() != self.figures_page:
            return
        data = self._graph_data()
        key = self.view.currentData(), id(data), self.dark, self.selected_id
        if key != self._drawn:
            draw_terminal(self.figure, key[0], data, self.dark)
            self.canvas.draw_idle()
            self._drawn = key

    def set_dark(self, dark):
        self.dark = dark
        self._plot()

    def _save_plot(self):
        if self._graph_data() is None:
            QMessageBox.information(self, "Gráfica", "Calcula o simula para obtener esta gráfica.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Guardar gráfica", "terminal.png", "PNG (*.png)"
        )
        if path:
            try:
                self.figure.savefig(
                    path if path.lower().endswith(".png") else path + ".png", format="png", dpi=160
                )
            except OSError as exc:
                QMessageBox.warning(self, "Guardar gráfica", str(exc))

    def _save_csv(self, name, action):
        path, _ = QFileDialog.getSaveFileName(self, "Guardar CSV", name, "CSV (*.csv)")
        if path:
            try:
                action(path if path.lower().endswith(".csv") else path + ".csv")
            except (OSError, ValueError) as exc:
                QMessageBox.warning(self, "CSV", str(exc))

    def _load_csv(self, name, action):
        path, _ = QFileDialog.getOpenFileName(self, name, "", "CSV (*.csv)")
        if not path:
            return None
        try:
            return action(path)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "CSV", str(exc))
            return None

    def _zones_template(self):
        self._save_csv("terminal_zonas_guia.csv", zones_template)

    def _import_zones(self):
        zones = self._load_csv("Importar zonas", import_zones)
        if zones:
            existing = self.inputs["zones"]
            untouched = len(existing) == 1 and existing[0] == zone_draft()
            if len(zones) + (0 if untouched else len(existing)) > MAX_ZONES:
                QMessageBox.warning(self, "Importar zonas", "El total no puede superar ocho zonas.")
                return
            self.inputs["zones"] = zones if untouched else existing + zones
            self._load()
            self.changed.emit()

    def _od_template(self):
        self._save_csv(
            "terminal_od_guia.csv",
            lambda path: export_matrix(path, new_case(demo=True)["inputs"]["movement"]["od"]),
        )

    def _import_od(self):
        matrix = self._load_csv("Importar matriz OD", import_matrix)
        if matrix is not None:
            self.inputs["movement"]["od"] = matrix
            self._load()
            self.changed.emit()

    def _write_data(self, name, data):
        if data:
            self._save_csv(name, lambda path: write_rows(path, list(data[0]), data))
        else:
            QMessageBox.information(self, "CSV", "Todavía no hay datos vigentes para exportar.")

    def _export_cells(self):
        m = fresh(self.current, "movement")
        self._write_data("terminal_celdas.csv", m["spatial"]["cells"] if m else [])

    def _export_series(self):
        q, m = (fresh(self.current, k) for k in ("queue_run", "movement"))
        if self.view.currentData() == "queue":
            q = q or (m and m["queue"])
            self._write_data("terminal_serie_taquilla.csv", q["series"] if q else [])
        else:
            self._write_data("terminal_serie_recinto.csv", m["spatial"]["series"] if m else [])

    def _export_indicators(self):
        data = []

        def add(case, part, register, specs):
            data.extend(
                dict(caso=case, seccion=part, indicador=k, valor=display(v))
                for k, v in rows(register, specs)
            )

        for c in self.cases:
            name = c["name"]
            if z := fresh(c, "zones"):
                for row in z["rows"]:
                    add(name, row["name"], row, ZONE_LABELS)
            for key, part, labels in (
                ("queue", "Taquillas", QUEUE_LABELS),
                ("operation", "Operación", OP_LABELS),
            ):
                if result := fresh(c, key):
                    add(name, part, result, labels)
            if q := fresh(c, "queue_run"):
                add(name, "Eventos de taquilla", q["summary"], QUEUE_SIM_LABELS)
            if m := fresh(c, "movement"):
                add(name, "Recinto SUMO", m["spatial"]["summary"], MOVEMENT_LABELS)
                if m["queue"]:
                    add(name, "Taquilla conectada", m["queue"]["summary"], QUEUE_SIM_LABELS)
        self._write_data("terminal_indicadores.csv", data)

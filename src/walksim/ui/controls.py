"""Controles compartidos para formularios y listas desplegables."""

from PySide6.QtCore import QEvent, QObject, QPoint, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QAbstractScrollArea,
    QAbstractSlider,
    QAbstractSpinBox,
    QApplication,
    QComboBox,
    QLineEdit,
    QScrollBar,
    QStyle,
    QStyleOptionComboBox,
    QTabBar,
    QWidget,
)


class FullComboBox(QComboBox):
    """Deja leer el texto y todas las filas que caben en la pantalla."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setMaxVisibleItems(30)
        self.view().setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.view().setTextElideMode(Qt.TextElideMode.ElideNone)
        self.view().setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)

    def showPopup(self):  # noqa: N802
        if not self.count():
            return
        option = QStyleOptionComboBox()
        self.initStyleOption(option)
        screen = self.screen().availableGeometry()
        view = self.view()
        metrics = view.fontMetrics()
        text_width = max(metrics.horizontalAdvance(self.itemText(i)) for i in range(self.count()))
        text_width = max(text_width, view.sizeHintForColumn(self.modelColumn()))
        scrollbar = self.style().pixelMetric(QStyle.PixelMetric.PM_ScrollBarExtent, option, self)
        width = min(screen.width(), max(self.width(), text_width + 2 * scrollbar + 18))
        view.setMinimumWidth(width - 2)
        super().showPopup()
        popup = view.window()
        if popup is self.window():
            return
        rect = popup.geometry()
        width = min(screen.width(), max(width, rect.width()))
        height = min(screen.height(), rect.height())
        x = max(screen.left(), min(rect.x(), screen.right() - width + 1))
        y = max(screen.top(), min(rect.y(), screen.bottom() - height + 1))
        popup.setGeometry(x, y, width, height)


class FormWheelGuard(QObject):
    """La rueda sobre un campo desplaza su panel, sin editar el valor."""

    def eventFilter(self, widget, event):  # noqa: N802
        if event.type() != QEvent.Type.Wheel or not isinstance(widget, QWidget):
            return False
        field = widget
        while field is not None:
            if isinstance(field, QAbstractScrollArea) or field.isWindow():
                return False
            if isinstance(field, (QComboBox, QAbstractSpinBox, QLineEdit, QTabBar)) or (
                isinstance(field, QAbstractSlider) and not isinstance(field, QScrollBar)
            ):
                break
            field = field.parentWidget()
        else:
            return False
        parent = field.parentWidget()
        while parent is not None:
            if isinstance(parent, QAbstractScrollArea):
                bar = parent.verticalScrollBar()
                delta = event.pixelDelta().y() or event.angleDelta().y()
                can_scroll = (
                    bar.value() > bar.minimum() if delta > 0 else bar.value() < bar.maximum()
                )
                if delta and can_scroll:
                    viewport = parent.viewport()
                    redirected = QWheelEvent(
                        viewport.mapFromGlobal(event.globalPosition()),
                        event.globalPosition(),
                        QPoint(0, event.pixelDelta().y()),
                        QPoint(0, event.angleDelta().y()),
                        event.buttons(),
                        Qt.KeyboardModifier.NoModifier,
                        event.phase(),
                        event.inverted(),
                        event.source(),
                        event.pointingDevice(),
                    )
                    QApplication.sendEvent(viewport, redirected)
                    break
            parent = parent.parentWidget()
        return True


def guard_form_wheel(app: QApplication) -> None:
    if not hasattr(app, "_walksim_wheel_guard"):
        app._walksim_wheel_guard = FormWheelGuard(app)
        app.installEventFilter(app._walksim_wheel_guard)

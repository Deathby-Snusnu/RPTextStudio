"""Scrollable content for main-window workspaces, not for modal dialogs.

The host remains the original tab/stack page (including its signals and state).
Only its layout body scrolls. A wide hidden editor must not determine the
minimum size of the whole Studio; a genuinely wide form remains reachable.
"""
from PySide6.QtCore import QSize
from PySide6.QtWidgets import QFrame, QScrollArea, QSizePolicy, QStackedWidget, QTableWidget, QVBoxLayout, QWidget


class NavigationScroll(QScrollArea):
    """Sidebar width follows its labels, reserving room for vertical scrolling."""
    def sizeHint(self):
        body = self.widget()
        if body is None:
            return super().sizeHint()
        hint = body.sizeHint()
        return QSize(hint.width() + self.verticalScrollBar().sizeHint().width(), hint.height())


def scroll_body(host, *, navigation=False):
    """Return (scroll area, body, body layout) for a page with no existing layout."""
    outer = QVBoxLayout(host)
    outer.setContentsMargins(0, 0, 0, 0)
    scroll = NavigationScroll(host) if navigation else QScrollArea(host)
    scroll.setFrameShape(QFrame.NoFrame)
    scroll.setWidgetResizable(True)
    scroll.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
    body = QWidget()
    layout = QVBoxLayout(body)
    scroll.setWidget(body)
    outer.addWidget(scroll)
    return scroll, body, layout


class ActivePageStack(QStackedWidget):
    """Only the currently displayed workspace determines the preferred size.

    Keep the real page widgets and their policies; hidden pages must not
    allocate vertical space that pushes the active page's actions off-screen.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self._policies = {}
        self.currentChanged.connect(self._sync_geometry)

    def addWidget(self, widget):
        self._policies[widget] = widget.sizePolicy()
        index = super().addWidget(widget)
        self._sync_geometry()
        return index

    def _sync_geometry(self, *_):
        for widget, policy in self._policies.items():
            effective = policy if widget is self.currentWidget() else widget.sizePolicy()
            if widget is not self.currentWidget():
                effective.setVerticalPolicy(QSizePolicy.Ignored)
                effective.setHorizontalPolicy(QSizePolicy.Ignored)
            widget.setSizePolicy(effective)
        self.layout().invalidate()
        self.updateGeometry()

    def sizeHint(self):
        current = self.currentWidget()
        return current.sizeHint() if current is not None else super().sizeHint()

    def minimumSizeHint(self):
        current = self.currentWidget()
        return current.minimumSizeHint() if current is not None else super().minimumSizeHint()


class WorkspaceTable(QTableWidget):
    """A few visible rows are enough at compact sizes; expand when space permits."""
    def sizeHint(self):
        hint = super().sizeHint()
        rows = max(1, min(4, self.rowCount()))
        height = (self.horizontalHeader().sizeHint().height()
                  + rows * self.verticalHeader().defaultSectionSize()
                  + 2 * self.frameWidth()
                  + self.horizontalScrollBar().sizeHint().height())
        return QSize(hint.width(), max(height, self.minimumSizeHint().height()))


def fit_workspace_columns(table):
    """Measure full cell labels with the active font and leave style padding.

    Column resizing remains interactive; long content can still be scrolled
    horizontally and is available as a tooltip. The last column fills space.
    """
    table.resizeColumnsToContents()
    metrics = table.fontMetrics()
    for col in range(table.columnCount() - 1):
        header = table.horizontalHeaderItem(col)
        width = metrics.horizontalAdvance(header.text()) if header else 0
        # The pool lists may be large. Bound additional measurement to the
        # same order as Qt's default resize-contents sampling.
        for row in range(min(table.rowCount(), 1000)):
            item = table.item(row, col)
            if item is not None:
                width = max(width, metrics.horizontalAdvance(item.text()))
        table.setColumnWidth(col, max(table.columnWidth(col), min(width + 24, 320)))

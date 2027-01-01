"""Scrollable content for main-window workspaces, not for modal dialogs.

The host remains the original tab/stack page (including its signals and state).
Only its layout body scrolls. A wide hidden editor must not determine the
minimum size of the whole Studio; a genuinely wide form remains reachable.
"""
from PySide6.QtCore import QSize
from PySide6.QtWidgets import QFrame, QScrollArea, QSizePolicy, QVBoxLayout, QWidget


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

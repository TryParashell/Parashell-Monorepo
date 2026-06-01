from PySide6.QtCore import QUrl, Qt, QPoint
from PySide6.QtWidgets import QWidget, QVBoxLayout, QMainWindow
from PySide6.QtWebEngineWidgets import QWebEngineView


class QtWebEngineWidget(QWidget):
    def __init__(self, url="http://localhost:3000", parent=None):
        super().__init__(parent)

        self.view = QWebEngineView(self)
        self.view.setUrl(QUrl(url))
        self.view.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.view)

        self.setContentsMargins(0, 0, 0, 0)
        self.setStyleSheet("""
            QWidget {
                border: none;
                margin: 0;
                padding: 0;
                background: transparent;
            }

            QWebEngineView {
                border: none;
                margin: 0;
                padding: 0;
                background: transparent;
            }
        """)

    def load(self, url):
        self.view.setUrl(QUrl(url))

    def reload(self):
        self.view.reload()

    def back(self):
        self.view.back()

    def forward(self):
        self.view.forward()


class FramelessWebEngineWindow(QMainWindow):
    def __init__(self, url="http://localhost:3000"):
        super().__init__()

        self.edge_size = 8
        self.drag_pos = QPoint()
        self.resize_edge = None
        self.resizing = False

        self.setWindowFlags(
            Qt.WindowType.Window |
            Qt.WindowType.FramelessWindowHint
        )

        self.setAttribute(Qt.WidgetAttribute.WA_NativeWindow, True)
        self.setMouseTracking(True)
        self.setMinimumSize(480, 320)

        self.web = QtWebEngineWidget(url, self)
        self.setCentralWidget(self.web)

        self.setStyleSheet("""
            QMainWindow {
                border: none;
                margin: 0;
                padding: 0;
                background: transparent;
            }
        """)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.resize_edge = self._edge_at(event.position().toPoint())
            self.resizing = self.resize_edge is not None
            self.drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self.start_geometry = self.geometry()
            self.start_global = event.globalPosition().toPoint()
            event.accept()

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint()

        if self.resizing and self.resize_edge:
            self._resize_to(event.globalPosition().toPoint())
            event.accept()
            return

        if event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self.drag_pos)
            event.accept()
            return

        edge = self._edge_at(pos)
        self._apply_cursor(edge)

    def mouseReleaseEvent(self, event):
        self.resizing = False
        self.resize_edge = None
        self.unsetCursor()
        event.accept()

    def _edge_at(self, pos):
        rect = self.rect()
        left = pos.x() <= self.edge_size
        right = pos.x() >= rect.width() - self.edge_size
        top = pos.y() <= self.edge_size
        bottom = pos.y() >= rect.height() - self.edge_size

        if top and left:
            return "top_left"
        if top and right:
            return "top_right"
        if bottom and left:
            return "bottom_left"
        if bottom and right:
            return "bottom_right"
        if left:
            return "left"
        if right:
            return "right"
        if top:
            return "top"
        if bottom:
            return "bottom"

        return None

    def _apply_cursor(self, edge):
        if edge in {"left", "right"}:
            self.setCursor(Qt.CursorShape.SizeHorCursor)
        elif edge in {"top", "bottom"}:
            self.setCursor(Qt.CursorShape.SizeVerCursor)
        elif edge in {"top_left", "bottom_right"}:
            self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        elif edge in {"top_right", "bottom_left"}:
            self.setCursor(Qt.CursorShape.SizeBDiagCursor)
        else:
            self.unsetCursor()

    def _resize_to(self, global_pos):
        delta = global_pos - self.start_global
        geom = self.start_geometry
        new_geom = geom

        min_w = self.minimumWidth()
        min_h = self.minimumHeight()

        if "left" in self.resize_edge:
            new_left = geom.left() + delta.x()
            if geom.right() - new_left + 1 >= min_w:
                new_geom.setLeft(new_left)

        if "right" in self.resize_edge:
            new_right = geom.right() + delta.x()
            if new_right - geom.left() + 1 >= min_w:
                new_geom.setRight(new_right)

        if "top" in self.resize_edge:
            new_top = geom.top() + delta.y()
            if geom.bottom() - new_top + 1 >= min_h:
                new_geom.setTop(new_top)

        if "bottom" in self.resize_edge:
            new_bottom = geom.bottom() + delta.y()
            if new_bottom - geom.top() + 1 >= min_h:
                new_geom.setBottom(new_bottom)

        self.setGeometry(new_geom)
from PySide6.QtCore import QUrl, Qt
from PySide6.QtWidgets import QWidget, QVBoxLayout, QMainWindow, QSizePolicy
from PySide6.QtWebEngineWidgets import QWebEngineView


class QtWebEngineWidget(QWidget):
    def __init__(self, url="http://localhost:3000", parent=None):
        super().__init__(parent)

        self.view = QWebEngineView(self)
        self.view.setUrl(QUrl(url))
        self.view.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.view.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.view)

        self.setLayout(layout)
        self.setContentsMargins(0, 0, 0, 0)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding
        )

    def load(self, url):
        self.view.setUrl(QUrl(url))

    def reload(self):
        self.view.reload()

    def back(self):
        self.view.back()

    def forward(self):
        self.view.forward()


class WebEngineWindow(QMainWindow):
    def __init__(self, url="http://localhost:3000"):
        super().__init__()

        self.setWindowTitle("")
        self.setMinimumSize(480, 320)

        self.web = QtWebEngineWidget(url, self)
        self.setCentralWidget(self.web)

        self.setContentsMargins(0, 0, 0, 0)
        self.setStyleSheet("""
            QMainWindow {
                border: none;
                margin: 0;
                padding: 0;
            }

            QWidget {
                border: none;
                margin: 0;
                padding: 0;
            }

            QWebEngineView {
                border: none;
                margin: 0;
                padding: 0;
            }
        """)
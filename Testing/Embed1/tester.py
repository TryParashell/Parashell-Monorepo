import sys

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from qtwebengine_widget import WebEngineWindow
from loader import SpinnerWidget


HOLD_AFTER_READY_MS = 3000


class Launcher:
    def __init__(self, url, mcp_command, mcp_args):
        self.page_loaded = False
        self.mcp_ready = False
        self.revealed = False

        self.loader = SpinnerWidget()
        self.loader.resize(1200, 800)

        self.window = WebEngineWindow(
            url=url,
            mcp_command=mcp_command,
            mcp_args=mcp_args,
        )
        self.window.resize(1200, 800)

        self.window.web.view.loadFinished.connect(self._on_page_loaded)

        if self.window.web.mcp:
            self.window.web.mcp.ready.connect(self._on_mcp_ready)
        else:
            self.mcp_ready = True

    def start(self):
        self.loader.show()
        self.window.start()

    def _on_page_loaded(self, ok):
        self.page_loaded = True
        self._maybe_begin_hold()

    def _on_mcp_ready(self):
        self.mcp_ready = True
        self._maybe_begin_hold()

    def _maybe_begin_hold(self):
        if self.revealed:
            return
        if self.page_loaded and self.mcp_ready:
            self.revealed = True
            QTimer.singleShot(HOLD_AFTER_READY_MS, self._reveal)

    def _reveal(self):
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()
        self.loader.close()


def main():
    app = QApplication(sys.argv)

    launcher = Launcher(
        url="http://localhost:3000",
        mcp_command=r"C:\Program Files\Parashell 1.2\bin\python.exe",
        mcp_args=[
            "-c",
            "import sys; sys.path.insert(0, r'C:\\Program Files\\Parashell 1.2\\Mod\\Bridge'); import bridge; bridge.main()"
        ],
    )
    launcher.start()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()

import sys

from PySide6.QtWidgets import QApplication

from qtwebengine_widget import WebEngineWindow


def main():
    app = QApplication(sys.argv)

    window = WebEngineWindow(
        url="http://localhost:3000",
        mcp_command=r"C:\Program Files\Parashell 1.2\bin\python.exe",
        mcp_args=[
            "-c",
            "import sys; sys.path.insert(0, r'C:\\Program Files\\Parashell 1.2\\Mod\\bridge'); import bridge; bridge.main()",
        ],
    )
    window.resize(400, 800)
    window.show()
    window.start()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()

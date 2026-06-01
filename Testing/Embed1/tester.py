import sys

from PySide6.QtWidgets import QApplication
from qtwebengine_widget import FramelessWebEngineWindow


def main():
    app = QApplication(sys.argv)

    window = FramelessWebEngineWindow("http://localhost:3000")
    window.resize(1200, 800)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
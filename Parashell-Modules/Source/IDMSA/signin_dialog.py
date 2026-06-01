from PySide6 import QtCore, QtGui, QtWidgets


class SignInDialog(QtWidgets.QDialog):
    signInRequested = QtCore.Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Sign in to Parashell")
        self.setModal(True)
        self.setMinimumWidth(380)
        self.setWindowFlags(
            QtCore.Qt.WindowType.Dialog
            | QtCore.Qt.WindowType.WindowTitleHint
            | QtCore.Qt.WindowType.WindowCloseButtonHint
        )
        self._build_ui()

    def _build_ui(self):
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(28, 28, 28, 22)
        outer.setSpacing(16)

        badge = QtWidgets.QLabel()
        badge.setFixedSize(56, 56)
        badge.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        badge.setPixmap(self._build_badge_pixmap())
        outer.addWidget(badge, 0, QtCore.Qt.AlignmentFlag.AlignHCenter)

        title = QtWidgets.QLabel("You're not signed in")
        title_font = title.font()
        title_font.setPointSize(title_font.pointSize() + 3)
        title_font.setBold(True)
        title.setFont(title_font)
        title.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        outer.addWidget(title)

        message = QtWidgets.QLabel(
            "Sign in with your Parashell account to sync your plan and credits. "
            "We'll open your web browser to complete sign in securely."
        )
        message.setWordWrap(True)
        message.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        message.setStyleSheet("color: palette(mid);")
        outer.addWidget(message)

        button_row = QtWidgets.QHBoxLayout()
        button_row.setSpacing(10)

        cancel_button = QtWidgets.QPushButton("Not now")
        cancel_button.clicked.connect(self.reject)
        button_row.addWidget(cancel_button)

        button_row.addStretch(1)

        sign_in_button = QtWidgets.QPushButton("Sign in")
        sign_in_button.setDefault(True)
        sign_in_button.setStyleSheet(
            "QPushButton { color: #ffffff; background: #2f6df6; border: none;"
            " padding: 6px 18px; border-radius: 6px; font-weight: 600; }"
            " QPushButton:hover { background: #4179f7; }"
        )
        sign_in_button.clicked.connect(self._on_sign_in)
        button_row.addWidget(sign_in_button)

        outer.addLayout(button_row)

    @QtCore.Slot()
    def _on_sign_in(self):
        self.signInRequested.emit()
        self.accept()

    def _build_badge_pixmap(self):
        size = 56
        pixmap = QtGui.QPixmap(size, size)
        pixmap.fill(QtCore.Qt.GlobalColor.transparent)

        painter = QtGui.QPainter(pixmap)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        painter.setBrush(QtGui.QColor(47, 109, 246))
        painter.setPen(QtCore.Qt.PenStyle.NoPen)
        painter.drawEllipse(0, 0, size, size)

        painter.setPen(QtGui.QPen(QtGui.QColor(255, 255, 255), 2.4))
        painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
        painter.drawEllipse(20, 16, 16, 16)
        path = QtGui.QPainterPath()
        path.moveTo(14, 44)
        path.cubicTo(16, 34, 40, 34, 42, 44)
        painter.drawPath(path)
        painter.end()

        return pixmap

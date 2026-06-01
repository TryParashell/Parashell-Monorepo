import threading
import urllib.request

from PySide6 import QtCore, QtGui, QtWidgets

import idmsa


_PLAN_ACCENTS = {
    "free": "#6b7280",
    "pro": "#3b82f6",
    "power": "#8b5cf6",
    "ultra": "#f59e0b",
}


class _AvatarLoader(QtCore.QObject):
    loaded = QtCore.Signal(bytes)
    failed = QtCore.Signal()

    def fetch(self, url):
        thread = threading.Thread(target=self._worker, args=(url,), daemon=True)
        thread.start()

    def _worker(self, url):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "Parashell-IDMSA/1.0"}
            )
            context = None
            if url.lower().startswith("https"):
                import ssl

                context = ssl.create_default_context()
            with urllib.request.urlopen(req, timeout=20, context=context) as resp:
                data = resp.read()
            self.loaded.emit(data)
        except Exception:
            self.failed.emit()


class ProfileDialog(QtWidgets.QDialog):
    signOutRequested = QtCore.Signal()

    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self._controller = controller
        self._avatar_loader = _AvatarLoader(self)

        self.setWindowTitle("Parashell Account")
        self.setModal(True)
        self.setMinimumWidth(380)
        self.setWindowFlags(
            QtCore.Qt.WindowType.Dialog
            | QtCore.Qt.WindowType.WindowTitleHint
            | QtCore.Qt.WindowType.WindowCloseButtonHint
        )

        self._build_ui()
        self._connect_controller()

        account = self._controller.cached_account()
        if account:
            self._apply_account(account)
        else:
            self._set_loading_state()

        self._controller.refresh_account()

    def _build_ui(self):
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(24, 24, 24, 20)
        outer.setSpacing(18)

        header = QtWidgets.QHBoxLayout()
        header.setSpacing(16)

        self._avatar_label = QtWidgets.QLabel()
        self._avatar_label.setFixedSize(64, 64)
        self._avatar_label.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        self._avatar_label.setStyleSheet(
            "border-radius: 32px; background: rgba(127,127,127,0.18);"
        )
        self._render_initials_placeholder()
        header.addWidget(self._avatar_label, 0, QtCore.Qt.AlignmentFlag.AlignTop)

        name_box = QtWidgets.QVBoxLayout()
        name_box.setSpacing(3)

        self._name_label = QtWidgets.QLabel("\u2014")
        name_font = self._name_label.font()
        name_font.setPointSize(name_font.pointSize() + 3)
        name_font.setBold(True)
        self._name_label.setFont(name_font)
        self._name_label.setWordWrap(True)
        name_box.addWidget(self._name_label)

        self._email_label = QtWidgets.QLabel("")
        self._email_label.setStyleSheet("color: palette(mid);")
        self._email_label.setWordWrap(True)
        self._email_label.setTextInteractionFlags(
            QtCore.Qt.TextInteractionFlag.TextSelectableByMouse
        )
        name_box.addWidget(self._email_label)

        header.addLayout(name_box, 1)
        outer.addLayout(header)

        divider = QtWidgets.QFrame()
        divider.setFrameShape(QtWidgets.QFrame.Shape.HLine)
        divider.setStyleSheet("color: rgba(127,127,127,0.25);")
        outer.addWidget(divider)

        stats = QtWidgets.QHBoxLayout()
        stats.setSpacing(12)

        self._plan_value = QtWidgets.QLabel("\u2014")
        self._credits_value = QtWidgets.QLabel("\u2014")
        stats.addWidget(self._make_stat_card("Plan", self._plan_value), 1)
        stats.addWidget(
            self._make_stat_card("Credits remaining", self._credits_value), 1
        )
        outer.addLayout(stats)

        self._status_label = QtWidgets.QLabel("")
        self._status_label.setWordWrap(True)
        self._status_label.setStyleSheet("color: palette(mid); font-size: 11px;")
        self._status_label.setVisible(False)
        outer.addWidget(self._status_label)

        footer = QtWidgets.QHBoxLayout()
        footer.setSpacing(10)

        self._refresh_button = QtWidgets.QPushButton("Refresh")
        self._refresh_button.clicked.connect(self._on_refresh_clicked)
        footer.addWidget(self._refresh_button)

        footer.addStretch(1)

        self._sign_out_button = QtWidgets.QPushButton("Sign out")
        self._sign_out_button.setStyleSheet(
            "QPushButton { color: #ffffff; background: #c0392b; border: none;"
            " padding: 6px 16px; border-radius: 6px; }"
            " QPushButton:hover { background: #d24433; }"
        )
        self._sign_out_button.clicked.connect(self._on_sign_out_clicked)
        footer.addWidget(self._sign_out_button)

        outer.addLayout(footer)

    def _make_stat_card(self, title, value_label):
        frame = QtWidgets.QFrame()
        frame.setStyleSheet(
            "QFrame { background: rgba(127,127,127,0.10); border-radius: 8px; }"
        )
        layout = QtWidgets.QVBoxLayout(frame)
        layout.setContentsMargins(14, 10, 14, 12)
        layout.setSpacing(4)

        caption = QtWidgets.QLabel(title)
        caption.setStyleSheet("color: palette(mid); font-size: 11px;")
        layout.addWidget(caption)

        value_font = value_label.font()
        value_font.setPointSize(value_font.pointSize() + 2)
        value_font.setBold(True)
        value_label.setFont(value_font)
        layout.addWidget(value_label)

        return frame

    def _connect_controller(self):
        self._controller.accountLoaded.connect(self._on_account_loaded)
        self._controller.accountError.connect(self._on_account_error)
        self._controller.accountLoading.connect(self._on_account_loading)
        self._avatar_loader.loaded.connect(self._on_avatar_loaded)
        self._avatar_loader.failed.connect(self._render_initials_placeholder)

    def _set_loading_state(self):
        self._status_label.setText("Loading account details\u2026")
        self._status_label.setVisible(True)

    @QtCore.Slot()
    def _on_account_loading(self):
        self._refresh_button.setEnabled(False)
        self._set_loading_state()

    @QtCore.Slot()
    def _on_refresh_clicked(self):
        self._controller.refresh_account()

    @QtCore.Slot()
    def _on_sign_out_clicked(self):
        self.signOutRequested.emit()
        self.accept()

    @QtCore.Slot(object)
    def _on_account_loaded(self, account):
        self._refresh_button.setEnabled(True)
        self._apply_account(account)

    @QtCore.Slot(str, bool)
    def _on_account_error(self, message, expired):
        self._refresh_button.setEnabled(True)
        self._status_label.setText(message)
        self._status_label.setVisible(True)
        if expired:
            QtCore.QTimer.singleShot(50, self.accept)

    def _apply_account(self, account):
        if not isinstance(account, dict):
            return

        user = account.get("user", {}) or {}
        plan = account.get("plan", {}) or {}
        credits = account.get("credits", {}) or {}

        name = (user.get("fullName") or "").strip()
        email = (user.get("email") or "").strip()
        self._name_label.setText(name if name else (email or "Parashell user"))
        self._email_label.setText(email)
        self._email_label.setVisible(bool(email))

        plan_name = plan.get("name") or "Hobby"
        plan_slug = (plan.get("slug") or "free").lower()
        accent = _PLAN_ACCENTS.get(plan_slug, "#6b7280")
        self._plan_value.setText(plan_name)
        self._plan_value.setStyleSheet(f"color: {accent};")

        remaining = credits.get("remaining", 0)
        try:
            remaining_text = f"${float(remaining):,.2f}"
        except (TypeError, ValueError):
            remaining_text = str(remaining)
        self._credits_value.setText(remaining_text)

        status = plan.get("status")
        if status and not plan.get("isActive", False):
            self._status_label.setText(f"Subscription status: {status}")
            self._status_label.setVisible(True)
        else:
            self._status_label.setVisible(False)

        self._maybe_load_avatar(user.get("profilePictureUrl"), name or email)

    def _maybe_load_avatar(self, url, seed):
        self._initials_seed = seed
        if url and isinstance(url, str) and url.lower().startswith("http"):
            self._avatar_loader.fetch(url)
        else:
            self._render_initials_placeholder()

    @QtCore.Slot(bytes)
    def _on_avatar_loaded(self, data):
        pixmap = QtGui.QPixmap()
        if not pixmap.loadFromData(data):
            self._render_initials_placeholder()
            return
        self._set_circular_avatar(pixmap)

    def _set_circular_avatar(self, pixmap):
        size = 64
        scaled = pixmap.scaled(
            size,
            size,
            QtCore.Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            QtCore.Qt.TransformationMode.SmoothTransformation,
        )

        rounded = QtGui.QPixmap(size, size)
        rounded.fill(QtCore.Qt.GlobalColor.transparent)

        painter = QtGui.QPainter(rounded)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        path = QtGui.QPainterPath()
        path.addEllipse(0, 0, size, size)
        painter.setClipPath(path)
        x_offset = (size - scaled.width()) // 2
        y_offset = (size - scaled.height()) // 2
        painter.drawPixmap(x_offset, y_offset, scaled)
        painter.end()

        self._avatar_label.setPixmap(rounded)

    @QtCore.Slot()
    def _render_initials_placeholder(self):
        seed = getattr(self, "_initials_seed", "") or ""
        initials = self._compute_initials(seed)
        size = 64

        pixmap = QtGui.QPixmap(size, size)
        pixmap.fill(QtCore.Qt.GlobalColor.transparent)

        painter = QtGui.QPainter(pixmap)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        painter.setBrush(QtGui.QColor(90, 110, 160))
        painter.setPen(QtCore.Qt.PenStyle.NoPen)
        painter.drawEllipse(0, 0, size, size)

        painter.setPen(QtGui.QColor(255, 255, 255))
        font = painter.font()
        font.setPointSize(20)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(
            pixmap.rect(),
            QtCore.Qt.AlignmentFlag.AlignCenter,
            initials if initials else "?",
        )
        painter.end()

        self._avatar_label.setPixmap(pixmap)

    @staticmethod
    def _compute_initials(seed):
        seed = seed.strip()
        if not seed:
            return ""
        if "@" in seed and " " not in seed:
            return seed[0].upper()
        parts = [p for p in seed.split() if p]
        if not parts:
            return ""
        if len(parts) == 1:
            return parts[0][0].upper()
        return (parts[0][0] + parts[-1][0]).upper()

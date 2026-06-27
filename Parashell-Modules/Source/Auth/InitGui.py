# SPDX-License-Identifier: LicenseRef-Parashell-Proprietary

# ********************************************************************************
# *   Copyright (c) 2026 Odin Glynn-Martin <odin.glynn[at]parashell.cloud>  	    *
# *                                                                         	    *
# *   This file is part of the Parashell Mod system.                        	    *
# *                                                                         	    *
# *   PROPRIETARY // NON-CONFIDENTIAL                                           *
# *                                                                         	    *
# *   This file contains proprietary resources used by compiled       		    *
# *   Cython modules within the Parashell Mod system. It is provided in     	    *
# *   uncompiled form solely to support the runtime environment and              *
# *   must not be treated as open-source software.                          	    *
# *                                                                         	    *
# *   Unauthorised copying, distribution, modification, or use of this      	    *
# *   file, in whole or in part, is strictly prohibited without the         	    *
# *   express written permission of the copyright holder.                   	    *
# *                                                                         	    *
# *   All rights reserved.                                                  	    *
# *                                                                         	    *
# ********************************************************************************

"""
Initialise the Auth module's gui counterpart
"""

import FreeCAD
import FreeCADGui

from PySide6 import QtCore, QtGui, QtWidgets

import auth_config
import auth_core

_singleton = None


def _eye_icon(revealed):
    size = 16
    pixmap = QtGui.QPixmap(size, size)
    pixmap.fill(QtCore.Qt.GlobalColor.transparent)
    painter = QtGui.QPainter(pixmap)
    painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    pen = QtGui.QPen(QtGui.QColor(150, 150, 158), 1.4)
    pen.setCapStyle(QtCore.Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    painter.setBrush(QtCore.Qt.BrushStyle.NoBrush)
    path = QtGui.QPainterPath()
    path.moveTo(2, 8)
    path.quadTo(8, 1.5, 14, 8)
    path.quadTo(8, 14.5, 2, 8)
    painter.drawPath(path)
    painter.drawEllipse(QtCore.QRectF(6, 5.5, 5, 5))
    if not revealed:
        painter.drawLine(3, 13, 13, 3)
    painter.end()
    return QtGui.QIcon(pixmap)


class _LoginWorker(QtCore.QObject):
    open_browser = QtCore.Signal(str)
    finished = QtCore.Signal(dict)
    failed = QtCore.Signal(str)

    def __init__(self, flow):
        super().__init__()
        self._flow = flow

    @QtCore.Slot()
    def run(self):
        try:
            url = self._flow.authorize_url()
            self.open_browser.emit(url)
            code = self._flow.wait_for_code()
            session = self._flow.exchange(code)
            auth_core.store().save(session)
            self.finished.emit(session)
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            self._flow.close()


class _DetailsPopup(QtWidgets.QDialog):
    sign_out_requested = QtCore.Signal()

    def __init__(self, session, parent=None):
        super().__init__(parent)
        self._session = session
        self._revealed = False
        self._value_labels = {}
        self.setWindowFlags(
            QtCore.Qt.WindowType.Popup | QtCore.Qt.WindowType.FramelessWindowHint
        )
        self.setObjectName("ParashellAuthDetailsPopup")
        self._build()

    def _build(self):
        user = self._session.get("user", {})
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        header = QtWidgets.QHBoxLayout()
        header.setSpacing(8)
        title = QtWidgets.QLabel(user.get("name") or "Parashell account")
        title.setTextInteractionFlags(
            QtCore.Qt.TextInteractionFlag.TextSelectableByMouse
        )
        header.addWidget(title, 1)

        self._eye_button = QtWidgets.QToolButton(self)
        self._eye_button.setAutoRaise(True)
        self._eye_button.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self._eye_button.setIcon(_eye_icon(self._revealed))
        self._eye_button.setToolTip("Reveal details")
        self._eye_button.clicked.connect(self._toggle_reveal)
        header.addWidget(self._eye_button, 0)
        layout.addLayout(header)

        grid = QtWidgets.QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(8)
        rows = [
            ("Email", "email", True),
            ("User ID", "sub", True),
            ("Organization", "org_id", True),
        ]
        row_index = 0
        for caption, key, sensitive in rows:
            value = user.get(key, "")
            if not value and key == "org_id":
                continue
            name_label = QtWidgets.QLabel(caption)
            value_label = QtWidgets.QLabel(self._display_value(key, value, sensitive))
            value_label.setTextInteractionFlags(
                QtCore.Qt.TextInteractionFlag.TextSelectableByMouse
            )
            grid.addWidget(name_label, row_index, 0, QtCore.Qt.AlignmentFlag.AlignRight)
            grid.addWidget(value_label, row_index, 1)
            self._value_labels[key] = (value, sensitive)
            self._value_labels[key + "::label"] = value_label
            row_index += 1
        layout.addLayout(grid)

        sign_out = QtWidgets.QPushButton("Sign out", self)
        sign_out.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        sign_out.clicked.connect(self._on_sign_out)
        layout.addWidget(sign_out)

    def _display_value(self, key, value, sensitive):
        if not sensitive or self._revealed:
            return value
        if key == "email":
            return auth_config.mask_email(value)
        return "\u2022" * 12

    def _toggle_reveal(self):
        self._revealed = not self._revealed
        self._eye_button.setIcon(_eye_icon(self._revealed))
        self._eye_button.setToolTip(
            "Hide details" if self._revealed else "Reveal details"
        )
        for key, payload in list(self._value_labels.items()):
            if key.endswith("::label"):
                continue
            value, sensitive = payload
            label = self._value_labels.get(key + "::label")
            if label is not None:
                label.setText(self._display_value(key, value, sensitive))

    def _on_sign_out(self):
        self.sign_out_requested.emit()
        self.close()

    def show_below(self, anchor):
        self.adjustSize()
        global_pos = anchor.mapToGlobal(QtCore.QPoint(0, 0))
        x = global_pos.x() + anchor.width() - self.width()
        y = global_pos.y() - self.height() - 6
        screen = QtWidgets.QApplication.primaryScreen()
        if screen is not None:
            available = screen.availableGeometry()
            x = max(available.left() + 4, min(x, available.right() - self.width() - 4))
            if y < available.top():
                y = global_pos.y() + anchor.height() + 6
        self.move(x, y)
        self.show()
        self.raise_()
        self.setFocus(QtCore.Qt.FocusReason.PopupFocusReason)


class AuthStatusSlot(QtCore.QObject):
    def __init__(self):
        super().__init__()
        self._button = None
        self._thread = None
        self._worker = None
        self._popup = None

    def start(self):
        main_window = FreeCADGui.getMainWindow()
        if main_window is None:
            return
        status_bar = main_window.statusBar()
        existing = main_window.findChild(
            QtWidgets.QToolButton, auth_config.STATUS_OBJECT_NAME
        )
        if existing is not None:
            self._button = existing
            self._refresh()
            return
        button = QtWidgets.QToolButton(main_window)
        button.setObjectName(auth_config.STATUS_OBJECT_NAME)
        button.setAutoRaise(True)
        button.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        button.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextOnly)
        button.clicked.connect(self._on_click)
        status_bar.addPermanentWidget(button)
        self._button = button
        self._refresh()

    def _refresh(self):
        if self._button is None:
            return
        session = auth_core.current_session()
        if session is None:
            self._button.setText("Sign in")
            self._button.setToolTip("Sign in to your Parashell account")
            self._button.setEnabled(True)
            return
        email = session.get("user", {}).get("email", "")
        if email:
            self._button.setText("Signed in as " + auth_config.mask_email(email))
        else:
            self._button.setText("Signed in")
        self._button.setToolTip("View your Parashell account details")
        self._button.setEnabled(True)

    def _on_click(self):
        if self._thread is not None:
            return
        if auth_core.is_signed_in():
            self._show_details()
        else:
            self._begin_login()

    def _begin_login(self):
        if self._thread is not None:
            return
        try:
            flow = auth_core.LoginFlow()
        except Exception as exc:
            FreeCAD.Console.PrintError(
                "Parashell Auth: could not start the sign-in flow: %s\n" % exc
            )
            return
        self._button.setText("Signing in\u2026")
        self._button.setEnabled(False)
        self._button.setToolTip("Complete the sign-in in your browser")

        thread = QtCore.QThread()
        worker = _LoginWorker(flow)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.open_browser.connect(self._open_browser)
        worker.finished.connect(self._on_login_finished)
        worker.failed.connect(self._on_login_failed)
        worker.finished.connect(thread.quit)
        worker.failed.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        worker.failed.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(self._on_thread_finished)
        self._thread = thread
        self._worker = worker
        thread.start()

    @QtCore.Slot(str)
    def _open_browser(self, url):
        QtCore.QTimer.singleShot(
            0,
            lambda: QtGui.QDesktopServices.openUrl(QtCore.QUrl(url)),
        )

    @QtCore.Slot(dict)
    def _on_login_finished(self, session):
        email = session.get("user", {}).get("email", "")
        FreeCAD.Console.PrintMessage(
            "Parashell Auth: signed in%s\n" % ((" as " + email) if email else "")
        )
        self._refresh()

    @QtCore.Slot(str)
    def _on_login_failed(self, message):
        FreeCAD.Console.PrintWarning("Parashell Auth: sign-in failed: %s\n" % message)
        self._refresh()
        main_window = FreeCADGui.getMainWindow()
        if main_window is not None:
            main_window.statusBar().showMessage(
                "Parashell sign-in failed: " + message, 6000
            )

    def _on_thread_finished(self):
        self._worker = None
        self._thread = None

    def _show_details(self):
        session = auth_core.current_session()
        if session is None:
            self._refresh()
            return
        self._popup = _DetailsPopup(session, self._button)
        self._popup.sign_out_requested.connect(self._on_sign_out)
        self._popup.show_below(self._button)

    def _on_sign_out(self):
        auth_core.sign_out()
        FreeCAD.Console.PrintMessage("Parashell Auth: signed out\n")
        self._refresh()


def _start():
    global _singleton
    if _singleton is not None:
        return
    if FreeCADGui.getMainWindow() is None:
        QtCore.QTimer.singleShot(500, _start)
        return
    _singleton = AuthStatusSlot()
    _singleton.start()


QtCore.QTimer.singleShot(2000, _start)

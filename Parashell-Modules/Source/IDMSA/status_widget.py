from PySide6 import QtCore, QtGui, QtWidgets

import FreeCADGui

from profile_dialog import ProfileDialog
from signin_dialog import SignInDialog


class IdentityStatusLabel(QtWidgets.QLabel):
    clicked = QtCore.Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCursor(QtGui.QCursor(QtCore.Qt.CursorShape.PointingHandCursor))
        self.setContentsMargins(6, 0, 8, 0)

    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.MouseButton.LeftButton:
            self.clicked.emit()
            event.accept()
            return
        super().mousePressEvent(event)


class IdentityStatusController(QtCore.QObject):
    LOGGED_OUT_TEXT = "NOT LOGGED IN"

    def __init__(self, account_controller, parent=None):
        super().__init__(parent)
        self._account_controller = account_controller
        self._label = None
        self._dialog = None
        self._signing_in = False

        self._account_controller.stateChanged.connect(self._render)
        self._account_controller.loginStarted.connect(self._on_login_started)
        self._account_controller.loginFinished.connect(self._on_login_finished)

    def attach(self):
        if self._label is not None:
            return
        main_window = FreeCADGui.getMainWindow()
        if main_window is None:
            return
        status_bar = main_window.statusBar()
        self._label = IdentityStatusLabel()
        self._label.clicked.connect(self._on_clicked)
        status_bar.addPermanentWidget(self._label)
        self._render()

    @QtCore.Slot()
    def _render(self):
        if self._label is None:
            return

        if self._signing_in:
            self._label.setText("SIGNING IN\u2026")
            self._label.setToolTip("Completing sign in via your browser")
            self._label.setStyleSheet("color: palette(mid); font-weight: 600;")
            return

        if self._account_controller.is_logged_in():
            name = self._account_controller.display_name() or "Account"
            self._label.setText(name)
            self._label.setToolTip("Click to view your Parashell account")
            self._label.setStyleSheet("color: palette(text); font-weight: 600;")
        else:
            self._label.setText(self.LOGGED_OUT_TEXT)
            self._label.setToolTip("Click to sign in to Parashell")
            self._label.setStyleSheet("color: #d24433; font-weight: 600;")

    @QtCore.Slot()
    def _on_clicked(self):
        if self._signing_in:
            return
        if self._account_controller.is_logged_in():
            self._open_profile_dialog()
        else:
            self._open_signin_dialog()

    def _open_signin_dialog(self):
        if self._dialog is not None and self._dialog.isVisible():
            self._dialog.raise_()
            self._dialog.activateWindow()
            return

        parent = FreeCADGui.getMainWindow()
        self._dialog = SignInDialog(parent)
        self._dialog.signInRequested.connect(self._account_controller.start_login)
        self._dialog.finished.connect(self._on_dialog_finished)
        self._center_dialog(self._dialog, parent)
        self._dialog.show()
        self._dialog.raise_()
        self._dialog.activateWindow()

    def _open_profile_dialog(self):
        if self._dialog is not None and self._dialog.isVisible():
            self._dialog.raise_()
            self._dialog.activateWindow()
            return

        parent = FreeCADGui.getMainWindow()
        self._dialog = ProfileDialog(self._account_controller, parent)
        self._dialog.signOutRequested.connect(self._account_controller.sign_out)
        self._dialog.finished.connect(self._on_dialog_finished)
        self._center_dialog(self._dialog, parent)
        self._dialog.show()
        self._dialog.raise_()
        self._dialog.activateWindow()

    def _center_dialog(self, dialog, parent):
        dialog.adjustSize()
        if parent is None:
            return
        parent_geometry = parent.frameGeometry()
        dialog_geometry = dialog.frameGeometry()
        dialog_geometry.moveCenter(parent_geometry.center())
        dialog.move(dialog_geometry.topLeft())

    @QtCore.Slot(int)
    def _on_dialog_finished(self, _result):
        self._dialog = None

    @QtCore.Slot()
    def _on_login_started(self):
        self._signing_in = True
        self._render()

    @QtCore.Slot(bool, str)
    def _on_login_finished(self, success, message):
        self._signing_in = False
        self._render()
        if success:
            self._open_profile_dialog()
        elif message:
            self._show_login_error(message)

    def _show_login_error(self, message):
        parent = FreeCADGui.getMainWindow()
        box = QtWidgets.QMessageBox(parent)
        box.setIcon(QtWidgets.QMessageBox.Icon.Warning)
        box.setWindowTitle("Parashell Sign In")
        box.setText("Sign in did not complete.")
        box.setInformativeText(message)
        box.setStandardButtons(QtWidgets.QMessageBox.StandardButton.Ok)
        box.exec()

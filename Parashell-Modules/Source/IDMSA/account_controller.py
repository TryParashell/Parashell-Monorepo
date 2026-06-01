import threading

from PySide6 import QtCore

import idmsa
import auth_flow


class AccountController(QtCore.QObject):
    stateChanged = QtCore.Signal()
    loginStarted = QtCore.Signal()
    loginFinished = QtCore.Signal(bool, str)
    accountLoading = QtCore.Signal()
    accountLoaded = QtCore.Signal(object)
    accountError = QtCore.Signal(str, bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._store = idmsa.IdentityStore()
        self._account = None
        self._login_in_progress = False
        self._account_in_progress = False
        self._lock = threading.Lock()

    def is_logged_in(self):
        return self._store.is_logged_in()

    def display_name(self):
        return self._store.display_name()

    def cached_account(self):
        return self._account

    def is_login_in_progress(self):
        return self._login_in_progress

    @QtCore.Slot()
    def start_login(self):
        with self._lock:
            if self._login_in_progress:
                return
            self._login_in_progress = True

        self.loginStarted.emit()
        thread = threading.Thread(target=self._login_worker, daemon=True)
        thread.start()

    def _login_worker(self):
        try:
            token, account = auth_flow.run_login_flow()
            user = account.get("user", {}) if isinstance(account, dict) else {}
            self._store.save(
                token=token,
                name=user.get("fullName") or "",
                email=user.get("email") or "",
                user_id=user.get("id") or "",
                profile_picture_url=user.get("profilePictureUrl") or "",
            )
            self._account = account
            self._login_in_progress = False
            self.loginFinished.emit(True, "")
            self.stateChanged.emit()
            self.accountLoaded.emit(account)
        except idmsa.AccountError as exc:
            self._login_in_progress = False
            self.loginFinished.emit(False, str(exc))
        except Exception as exc:
            self._login_in_progress = False
            self.loginFinished.emit(False, f"Unexpected error: {exc}")

    def refresh_account(self):
        if not self._store.is_logged_in():
            self._account = None
            self.accountError.emit("Not signed in", True)
            return

        with self._lock:
            if self._account_in_progress:
                return
            self._account_in_progress = True

        self.accountLoading.emit()
        thread = threading.Thread(target=self._account_worker, daemon=True)
        thread.start()

    def _account_worker(self):
        try:
            token = self._store.token()
            account = idmsa.fetch_account(token)
            self._account = account
            self._account_in_progress = False
            self.accountLoaded.emit(account)
        except idmsa.AccountError as exc:
            self._account_in_progress = False
            if exc.expired:
                self._store.clear()
                self._account = None
                self.stateChanged.emit()
            self.accountError.emit(str(exc), exc.expired)
        except Exception as exc:
            self._account_in_progress = False
            self.accountError.emit(f"Unexpected error: {exc}", False)

    @QtCore.Slot()
    def sign_out(self):
        self._store.clear()
        self._account = None
        self.stateChanged.emit()

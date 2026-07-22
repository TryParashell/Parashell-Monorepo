from __future__ import annotations

import logging
import sys
import threading

SENTRY_DSN = (
    "https://75ceee35969cf72d7329ba03b170f6ca@o4511315983532032.ingest.us.sentry.io/"
    "4511600428580864"
)

TELEMETRY_ENV_VAR = "PARASHELL_TELEMETRY"
TELEMETRY_ENVIRONMENT_VAR = "PARASHELL_TELEMETRY_ENV"

CONSENT_PARAMETER_PATH = "User parameter:BaseApp/Preferences/General"
CONSENT_ENTRY_NAME = "CrashReportingEnabled"

TRACES_SAMPLE_RATE = 1.0
MAX_BREADCRUMBS = 100

_FALSE_VALUES = frozenset({"0", "false", "no", "off"})

_lock = threading.RLock()
_initialized = False
_enabled = False
_components: set[str] = set()
_previous_excepthook = None
_previous_thread_excepthook = None


def _consent_from_environment():
    import os

    raw = os.environ.get(TELEMETRY_ENV_VAR)
    if raw is None:
        return None
    return raw.strip().lower() not in _FALSE_VALUES


def _consent_from_preferences():
    try:
        import FreeCAD

        group = FreeCAD.ParamGet(CONSENT_PARAMETER_PATH)
        return bool(group.GetBool(CONSENT_ENTRY_NAME, True))
    except Exception:
        return True


def telemetry_enabled() -> bool:
    environment_consent = _consent_from_environment()
    if environment_consent is not None:
        return environment_consent
    return _consent_from_preferences()


def _release_name() -> str:
    try:
        import FreeCAD

        version = FreeCAD.Version()
        return "parashell@%s.%s.%s" % (version[0], version[1], version[2])
    except Exception:
        return "parashell-modules@0.1.2"


def _environment_name() -> str:
    import os

    value = os.environ.get(TELEMETRY_ENVIRONMENT_VAR, "").strip()
    return value or "production"


def _apply_component_tags(sentry_sdk) -> None:
    sentry_sdk.set_tag("parashell.surface", "modules")
    sentry_sdk.set_tag("parashell.components", ",".join(sorted(_components)))


def _install_exception_hooks(sentry_sdk) -> None:
    global _previous_excepthook, _previous_thread_excepthook

    if _previous_excepthook is None:
        _previous_excepthook = sys.excepthook

        def _excepthook(exc_type, exc_value, exc_traceback):
            try:
                if not issubclass(exc_type, (KeyboardInterrupt, SystemExit)):
                    sentry_sdk.capture_exception((exc_type, exc_value, exc_traceback))
                    sentry_sdk.flush(timeout=2.0)
            except Exception:
                pass
            _previous_excepthook(exc_type, exc_value, exc_traceback)

        sys.excepthook = _excepthook

    if _previous_thread_excepthook is None and hasattr(threading, "excepthook"):
        _previous_thread_excepthook = threading.excepthook

        def _thread_excepthook(args):
            try:
                exc_type = args.exc_type
                if exc_type is not None and not issubclass(
                    exc_type, (KeyboardInterrupt, SystemExit)
                ):
                    sentry_sdk.capture_exception(
                        (exc_type, args.exc_value, args.exc_traceback)
                    )
            except Exception:
                pass
            _previous_thread_excepthook(args)

        threading.excepthook = _thread_excepthook


class _SentryTransportNoiseFilter(logging.Filter):
    def __init__(self, host: str) -> None:
        super().__init__()
        self.sentry_host = host

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
        except Exception:
            return True
        return self.sentry_host not in message


def _silence_transport_noise() -> None:
    from urllib.parse import urlparse

    host = urlparse(SENTRY_DSN).hostname
    if not host:
        return
    transport_logger = logging.getLogger("urllib3.connectionpool")
    for existing in transport_logger.filters:
        if getattr(existing, "sentry_host", None) == host:
            return
    transport_logger.addFilter(_SentryTransportNoiseFilter(host))


def _spool_directory() -> str:
    import os

    base = (
        os.environ.get("PARASHELL_TELEMETRY_SPOOL")
        or os.environ.get("LOCALAPPDATA")
        or os.environ.get("XDG_CACHE_HOME")
        or os.path.join(os.path.expanduser("~"), ".cache")
    )
    path = os.path.join(base, "parashell", "sentry-spool")
    os.makedirs(path, exist_ok=True)
    return path


try:
    from sentry_sdk.envelope import Envelope as _Envelope
    from sentry_sdk.transport import HttpTransport as _HttpTransport
except Exception:
    _Envelope = None
    _HttpTransport = None


if _HttpTransport is not None and _Envelope is not None:

    class _SpoolingHttpTransport(_HttpTransport):
        MAX_SPOOLED_ENVELOPES = 256

        def __init__(self, options):
            super().__init__(options)
            self._spool_lock = threading.Lock()
            try:
                self._spool_dir = _spool_directory()
            except Exception:
                self._spool_dir = None
            if self._spool_dir is not None:
                try:
                    self._worker.submit(self._flush_spool)
                except Exception:
                    pass

        def _send_envelope(self, envelope):
            try:
                super()._send_envelope(envelope)
            except Exception:
                self._spool_envelope(envelope)
                return None
            self._flush_spool()
            return None

        def _contains_event(self, envelope) -> bool:
            for item in envelope.items:
                if item.type == "event":
                    return True
            return False

        def _spooled_files(self):
            import os

            if not self._spool_dir:
                return []
            try:
                names = [
                    name
                    for name in os.listdir(self._spool_dir)
                    if name.endswith(".envelope")
                ]
            except OSError:
                return []
            names.sort()
            return [os.path.join(self._spool_dir, name) for name in names]

        def _spool_envelope(self, envelope) -> None:
            import io
            import os
            import time
            import uuid

            if not self._spool_dir or not self._contains_event(envelope):
                return

            existing = self._spooled_files()
            overflow = len(existing) - (self.MAX_SPOOLED_ENVELOPES - 1)
            for stale in existing[: max(overflow, 0)]:
                try:
                    os.unlink(stale)
                except OSError:
                    pass

            buffer = io.BytesIO()
            try:
                envelope.serialize_into(buffer)
            except Exception:
                return

            name = "%d-%s.envelope" % (time.time_ns(), uuid.uuid4().hex)
            final_path = os.path.join(self._spool_dir, name)
            temp_path = final_path + ".tmp"
            try:
                with open(temp_path, "wb") as handle:
                    handle.write(buffer.getvalue())
                os.replace(temp_path, final_path)
            except OSError:
                try:
                    os.unlink(temp_path)
                except OSError:
                    pass

        def _flush_spool(self) -> None:
            import os

            if not self._spool_dir:
                return
            if not self._spool_lock.acquire(blocking=False):
                return
            try:
                for path in self._spooled_files():
                    try:
                        with open(path, "rb") as handle:
                            data = handle.read()
                    except OSError:
                        continue
                    try:
                        envelope = _Envelope.deserialize(data)
                    except Exception:
                        try:
                            os.unlink(path)
                        except OSError:
                            pass
                        continue
                    try:
                        _HttpTransport._send_envelope(self, envelope)
                    except Exception:
                        return
                    try:
                        os.unlink(path)
                    except OSError:
                        pass
            finally:
                self._spool_lock.release()

else:
    _SpoolingHttpTransport = None


def install(component: str) -> bool:
    global _initialized, _enabled

    with _lock:
        _components.add(component)

        if _initialized:
            if _enabled:
                try:
                    import sentry_sdk

                    _apply_component_tags(sentry_sdk)
                    sentry_sdk.add_breadcrumb(
                        category="parashell.module",
                        message="%s initialised" % component,
                        level="info",
                    )
                except Exception:
                    pass
            return _enabled

        _initialized = True
        _enabled = telemetry_enabled()
        if not _enabled:
            return False

        try:
            import sentry_sdk
            from sentry_sdk.integrations.logging import LoggingIntegration
        except Exception:
            _enabled = False
            return False

        init_kwargs = dict(
            dsn=SENTRY_DSN,
            release=_release_name(),
            environment=_environment_name(),
            integrations=[
                LoggingIntegration(
                    level=logging.INFO,
                    event_level=logging.ERROR,
                )
            ],
            traces_sample_rate=TRACES_SAMPLE_RATE,
            max_breadcrumbs=MAX_BREADCRUMBS,
            attach_stacktrace=True,
            send_default_pii=False,
            auto_enabling_integrations=False,
        )
        if _SpoolingHttpTransport is not None:
            init_kwargs["transport"] = _SpoolingHttpTransport

        try:
            sentry_sdk.init(**init_kwargs)
        except Exception:
            _enabled = False
            return False

        _apply_component_tags(sentry_sdk)
        _install_exception_hooks(sentry_sdk)
        _silence_transport_noise()
        sentry_sdk.add_breadcrumb(
            category="parashell.module",
            message="%s initialised" % component,
            level="info",
        )
        return True


def _emit(action, tags):
    if not _enabled:
        return
    try:
        import sentry_sdk
    except Exception:
        return
    try:
        if tags and hasattr(sentry_sdk, "push_scope"):
            with sentry_sdk.push_scope() as scope:
                for key, value in tags.items():
                    try:
                        scope.set_tag(str(key), str(value))
                    except Exception:
                        pass
                action(sentry_sdk)
        else:
            action(sentry_sdk)
    except Exception:
        pass


def capture_exception(error=None, **tags):
    _emit(lambda sentry_sdk: sentry_sdk.capture_exception(error), tags)


def capture_message(message, level="error", **tags):
    _emit(
        lambda sentry_sdk: sentry_sdk.capture_message(str(message), level=level),
        tags,
    )

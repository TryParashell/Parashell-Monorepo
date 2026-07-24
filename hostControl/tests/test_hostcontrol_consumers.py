"""Consumer compatibility tests for the HostControl P0 contract.

These tests make the HostControl suite useful beyond validating the JSON file in
isolation: they assert the checked-in clients still agree on the canonical URL,
schema version, headers, service ids, and fail-closed behavior for bad HostControl
responses. All I/O is mocked; no live HostControl request is made.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import unittest
from pathlib import Path
from types import ModuleType
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = ROOT.parent
DOCUMENT = json.loads((ROOT / "src" / "a.json").read_text(encoding="utf-8"))
CANONICAL_URL = "https://hostcontrol.parashell.cloud/a.json"
SCHEMA_VERSION = 1
DEVICE_ID_HEADER = "X-Parashell-D-ID"
PYTHON_CONSUMERS = {
    "agent": REPO_ROOT / "modules" / "src" / "agent" / "hostcontrol.py",
    "bridge": REPO_ROOT / "modules" / "src" / "bridge" / "hostcontrol.py",
    "auth": REPO_ROOT / "modules" / "src" / "auth" / "hostcontrol.py",
}
AGENT_UI_CONSUMER = REPO_ROOT / "agentUi" / "lib" / "hostcontrol.ts"
BACKEND_CONSUMERS = {
    "api": REPO_ROOT / "backend" / "API" / "custom_auth.py",
    "cortex": REPO_ROOT / "backend" / "Cortex" / "main.py",
    "ephemeral": REPO_ROOT / "backend" / "Ephemeral" / "main.py",
    "reception": REPO_ROOT / "backend" / "Reception" / "main.py",
    "hubble": REPO_ROOT / "backend" / "Hubble" / "main.py",
    "observer": REPO_ROOT / "backend" / "Observer" / "main.py",
}
MODULE_SERVICE_CALLERS = {
    "agent_config": REPO_ROOT / "modules" / "src" / "agent" / "agent_config.py",
    "bridge_discovery": REPO_ROOT / "modules" / "src" / "bridge" / "discovery.py",
    "bridge_observer": REPO_ROOT / "modules" / "src" / "bridge" / "bridge.py",
    "auth_config": REPO_ROOT / "modules" / "src" / "auth" / "auth_config.py",
    "agent_init_gui": REPO_ROOT / "modules" / "src" / "agent" / "InitGui.py",
    "bridge_gather_context": REPO_ROOT
    / "modules"
    / "src"
    / "bridge"
    / "tools"
    / "gather_context.py",
}
MODULE_POLICY_ENGINES = {
    "bridge_frozen_control": REPO_ROOT
    / "modules"
    / "src"
    / "bridge"
    / "frozen_control.py",
}
PREINIT_GATES = {
    "bridge_init": REPO_ROOT / "modules" / "src" / "bridge" / "Init.py",
    "bridge_init_gui": REPO_ROOT / "modules" / "src" / "bridge" / "InitGui.py",
    "auth_init": REPO_ROOT / "modules" / "src" / "auth" / "Init.py",
    "auth_init_gui": REPO_ROOT / "modules" / "src" / "auth" / "InitGui.py",
    "agent_init": REPO_ROOT / "modules" / "src" / "agent" / "Init.py",
}
AGENTUI_HOSTCONTROL_ROUTES = {
    "chat": REPO_ROOT / "agentUi" / "app" / "api" / "chat" / "route.ts",
    "models": REPO_ROOT / "agentUi" / "app" / "api" / "models" / "route.ts",
    "offload": REPO_ROOT / "agentUi" / "app" / "api" / "offload" / "route.ts",
    "access_token": REPO_ROOT / "agentUi" / "lib" / "auth" / "access-token.ts",
    "ephemeral_offload": REPO_ROOT / "agentUi" / "lib" / "ephemeral-offload.ts",
    "model_pricing": REPO_ROOT / "agentUi" / "lib" / "model-pricing.server.ts",
    "subagents_completions": REPO_ROOT
    / "agentUi"
    / "app"
    / "api"
    / "subagents"
    / "completions"
    / "route.ts",
}
BACKEND_SERVICE_CALLERS = {
    "billing_client": REPO_ROOT / "backend" / "API" / "billing_client.py",
}


class FakeResponse:
    def __init__(self, status: int, body: str) -> None:
        self.status = status
        self._body = body.encode("utf-8")

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def getcode(self) -> int:
        return self.status

    def read(self) -> bytes:
        return self._body


def import_consumer(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"hostcontrol_consumer_{name}", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to import {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_consumers() -> dict[str, ModuleType]:
    return {
        name: import_consumer(name, path) for name, path in PYTHON_CONSUMERS.items()
    }


class StaticConsumerContractTests(unittest.TestCase):
    def test_agentui_default_url_matches_public_hostcontrol_url(self) -> None:
        content = AGENT_UI_CONSUMER.read_text(encoding="utf-8")
        self.assertIn(f'const DEFAULT_HOSTCONTROL_URL = "{CANONICAL_URL}";', content)

    def test_agentui_schema_version_matches_document(self) -> None:
        content = AGENT_UI_CONSUMER.read_text(encoding="utf-8")
        self.assertIn(f"const HOSTCONTROL_SCHEMA = {SCHEMA_VERSION};", content)

    def test_agentui_service_ids_are_present_in_document(self) -> None:
        content = AGENT_UI_CONSUMER.read_text(encoding="utf-8")
        for service_id in ("eph", "api", "wos"):
            self.assertIn(service_id, DOCUMENT["services"])
            self.assertIn(f'= "{service_id}";', content)

    def test_agentui_openai_base_url_depends_on_api_extra_schema(self) -> None:
        content = AGENT_UI_CONSUMER.read_text(encoding="utf-8")
        self.assertIn("service.extra.schema", content)
        self.assertEqual("v1", DOCUMENT["services"]["api"]["extra_data"]["schema"])

    def test_agentui_cache_ttl_is_not_zero(self) -> None:
        content = AGENT_UI_CONSUMER.read_text(encoding="utf-8")
        self.assertIn("const CACHE_TTL_MS = 60_000;", content)

    def test_agentui_sends_device_id_header_expected_by_python_clients(self) -> None:
        content = AGENT_UI_CONSUMER.read_text(encoding="utf-8")
        self.assertIn(f'const DEVICE_ID_HEADER = "{DEVICE_ID_HEADER}";', content)

    def test_agentui_does_not_reference_uppercase_hostcontrol_hostname(self) -> None:
        self.assertNotIn(
            "hostControl.parashell.cloud", AGENT_UI_CONSUMER.read_text(encoding="utf-8")
        )

    def test_python_consumers_exist(self) -> None:
        for path in PYTHON_CONSUMERS.values():
            self.assertTrue(path.exists(), f"missing consumer {path}")

    def test_python_consumers_use_canonical_url(self) -> None:
        for path in PYTHON_CONSUMERS.values():
            content = path.read_text(encoding="utf-8")
            self.assertIn(f'HOSTCONTROL_URL = "{CANONICAL_URL}"', content)
            self.assertNotIn("hostControl.parashell.cloud", content)

    def test_python_consumers_use_current_schema_version(self) -> None:
        for path in PYTHON_CONSUMERS.values():
            self.assertIn(
                f"HOSTCONTROL_SCHEMA = {SCHEMA_VERSION}",
                path.read_text(encoding="utf-8"),
            )

    def test_python_consumers_have_timeout_guard(self) -> None:
        for path in PYTHON_CONSUMERS.values():
            self.assertIn(
                "HOSTCONTROL_TIMEOUT = 10.0", path.read_text(encoding="utf-8")
            )

    def test_python_consumers_send_json_accept_header(self) -> None:
        for path in PYTHON_CONSUMERS.values():
            self.assertIn(
                '"Accept": "application/json"', path.read_text(encoding="utf-8")
            )

    def test_python_consumers_send_device_id_header(self) -> None:
        for path in PYTHON_CONSUMERS.values():
            content = path.read_text(encoding="utf-8")
            self.assertIn(f'DEVICE_ID_HEADER = "{DEVICE_ID_HEADER}"', content)
            self.assertIn("DEVICE_ID_HEADER: device_id()", content)


class BackendConsumerStaticTests(unittest.TestCase):
    def test_backend_consumers_use_canonical_hostcontrol_url(self) -> None:
        for path in BACKEND_CONSUMERS.values():
            content = path.read_text(encoding="utf-8")
            self.assertIn(f'_DEFAULT_HOSTCONTROL_URL = "{CANONICAL_URL}"', content)
            self.assertNotIn("hostControl.parashell.cloud", content)

    def test_backend_consumers_use_current_schema_version(self) -> None:
        for path in BACKEND_CONSUMERS.values():
            self.assertIn(
                f"_HOSTCONTROL_SCHEMA = {SCHEMA_VERSION}",
                path.read_text(encoding="utf-8"),
            )

    def test_backend_consumers_send_expected_headers(self) -> None:
        for path in BACKEND_CONSUMERS.values():
            content = path.read_text(encoding="utf-8")
            self.assertIn('"Accept": "application/json"', content)
            self.assertIn(
                f'_HOSTCONTROL_DEVICE_ID_HEADER = "{DEVICE_ID_HEADER}"', content
            )
            self.assertIn(
                "_HOSTCONTROL_DEVICE_ID_HEADER: _HOSTCONTROL_DEVICE_ID", content
            )

    def test_backend_consumers_use_env_override_before_default_url(self) -> None:
        for path in BACKEND_CONSUMERS.values():
            self.assertIn(
                '_env("HOSTCONTROL_URL") or _DEFAULT_HOSTCONTROL_URL',
                path.read_text(encoding="utf-8"),
            )

    def test_backend_consumers_fail_closed_on_unavailable_or_bad_schema(self) -> None:
        for path in BACKEND_CONSUMERS.values():
            content = path.read_text(encoding="utf-8")
            self.assertIn('raise RuntimeError("HostControl is unavailable")', content)
            self.assertIn(
                'raise RuntimeError("HostControl returned an unexpected schema")',
                content,
            )

    def test_backend_consumers_resolve_workos_client_id_from_wos_extra_data(
        self,
    ) -> None:
        for path in BACKEND_CONSUMERS.values():
            content = path.read_text(encoding="utf-8")
            self.assertIn('_WOS_SERVICE_ID = "wos"', content)
            self.assertIn('_hostcontrol_extra(_WOS_SERVICE_ID, "client_id")', content)
            self.assertIn("wos", DOCUMENT["services"])
            self.assertIn("client_id", DOCUMENT["services"]["wos"]["extra_data"])


class DownstreamServiceCallerTests(unittest.TestCase):
    def test_module_service_callers_reference_existing_hostcontrol_services(
        self,
    ) -> None:
        expected = {
            "agent_config": ("elo", "app"),
            "bridge_discovery": ("ctx", "app", "rec"),
            "auth_config": ("wos", "app"),
        }
        for name, service_ids in expected.items():
            content = MODULE_SERVICE_CALLERS[name].read_text(encoding="utf-8")
            for service_id in service_ids:
                self.assertIn(service_id, DOCUMENT["services"])
                self.assertIn(f'= "{service_id}"', content)

    def test_backend_service_callers_reference_existing_hostcontrol_services(
        self,
    ) -> None:
        expected = {"billing_client": ("app",)}
        for name, service_ids in expected.items():
            content = BACKEND_SERVICE_CALLERS[name].read_text(encoding="utf-8")
            for service_id in service_ids:
                self.assertIn(service_id, DOCUMENT["services"])
                self.assertIn(f'"{service_id}"', content)

    def test_preinit_gates_call_hostcontrol_preinit(self) -> None:
        for path in PREINIT_GATES.values():
            content = path.read_text(encoding="utf-8")
            self.assertIn("import hostcontrol", content)
            self.assertIn("hostcontrol.preinit_ok()", content)

    def test_agentui_routes_resolve_services_that_exist_in_hostcontrol(self) -> None:
        checks = {
            "chat": "resolveOpenAiBaseUrl",
            "models": "resolveOpenAiBaseUrl",
            "offload": "resolveEphemeralUrl",
            "access_token": "WOS_SERVICE_ID",
            "ephemeral_offload": "resolveEphemeralUrl",
            "subagents_completions": "resolveOpenAiBaseUrl",
        }
        for name, symbol in checks.items():
            self.assertIn(
                symbol, AGENTUI_HOSTCONTROL_ROUTES[name].read_text(encoding="utf-8")
            )
        self.assertIn("api", DOCUMENT["services"])
        self.assertIn("eph", DOCUMENT["services"])
        self.assertIn("wos", DOCUMENT["services"])

    def test_every_source_hostcontrol_consumer_is_intentionally_covered(self) -> None:
        expected = {
            *(
                path.relative_to(REPO_ROOT).as_posix()
                for path in PYTHON_CONSUMERS.values()
            ),
            *(
                path.relative_to(REPO_ROOT).as_posix()
                for path in BACKEND_CONSUMERS.values()
            ),
            *(
                path.relative_to(REPO_ROOT).as_posix()
                for path in MODULE_SERVICE_CALLERS.values()
            ),
            *(
                path.relative_to(REPO_ROOT).as_posix()
                for path in BACKEND_SERVICE_CALLERS.values()
            ),
            *(
                path.relative_to(REPO_ROOT).as_posix()
                for path in AGENTUI_HOSTCONTROL_ROUTES.values()
            ),
            *(
                path.relative_to(REPO_ROOT).as_posix()
                for path in PREINIT_GATES.values()
            ),
            *(
                path.relative_to(REPO_ROOT).as_posix()
                for path in MODULE_POLICY_ENGINES.values()
            ),
            AGENT_UI_CONSUMER.relative_to(REPO_ROOT).as_posix(),
        }
        discovered: set[str] = set()
        for root_name in ("agentUi", "backend", "modules/src"):
            root = REPO_ROOT / root_name
            for path in root.rglob("*"):
                if not path.is_file() or path.suffix not in {".py", ".ts"}:
                    continue
                if "node_modules" in path.parts or path.name.endswith(".tsbuildinfo"):
                    continue
                if (
                    "tests" in path.parts
                    or "__tests__" in path.parts
                    or path.name == "conftest.py"
                    or path.name.startswith("test_")
                    or path.stem.endswith(".test")
                    or path.stem.endswith(".spec")
                ):
                    continue
                content = path.read_text(encoding="utf-8", errors="ignore")
                if (
                    "HostControl" in content
                    or "hostcontrol" in content
                    or "HOSTCONTROL" in content
                ):
                    discovered.add(path.relative_to(REPO_ROOT).as_posix())
        self.assertEqual(expected, discovered)


class PythonConsumerRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.consumers = load_consumers()

    def setUp(self) -> None:
        for module in self.consumers.values():
            module._killed = False
            module._kill_callbacks.clear()
            module._device_id = "stable-device-id"

    def fetch_with_body(self, module: ModuleType, body: str, status: int = 200):
        captured: dict[str, object] = {}

        def fake_urlopen(request, timeout=None, context=None):
            captured["request"] = request
            captured["timeout"] = timeout
            captured["context"] = context
            return FakeResponse(status, body)

        return (
            mock.patch.object(
                module.urllib.request, "urlopen", side_effect=fake_urlopen
            ),
            captured,
        )


def add_runtime_test(name: str, func) -> None:
    setattr(PythonConsumerRuntimeTests, name, func)


def make_valid_document_test(consumer_name: str):
    def test(self: PythonConsumerRuntimeTests) -> None:
        module = self.consumers[consumer_name]
        patcher, _ = self.fetch_with_body(module, json.dumps(DOCUMENT))
        with patcher, mock.patch.object(
            module, "_verifying_ssl_context", return_value=None
        ):
            self.assertEqual(DOCUMENT, module.fetch_document("unit-test-agent"))
            self.assertFalse(module.is_killed())

    return test


def make_fetch_service_test(consumer_name: str, service_id: str):
    def test(self: PythonConsumerRuntimeTests) -> None:
        module = self.consumers[consumer_name]
        patcher, _ = self.fetch_with_body(module, json.dumps(DOCUMENT))
        with patcher, mock.patch.object(
            module, "_verifying_ssl_context", return_value=None
        ):
            service = module.fetch_service(service_id, "unit-test-agent")
            self.assertEqual(DOCUMENT["services"][service_id], service)

    return test


def make_headers_test(consumer_name: str):
    def test(self: PythonConsumerRuntimeTests) -> None:
        module = self.consumers[consumer_name]
        patcher, captured = self.fetch_with_body(module, json.dumps(DOCUMENT))
        with patcher, mock.patch.object(
            module, "_verifying_ssl_context", return_value=None
        ):
            module.fetch_document("unit-test-agent")
        request = captured["request"]
        self.assertEqual(CANONICAL_URL, request.full_url)
        self.assertEqual("GET", request.get_method())
        self.assertEqual("unit-test-agent", request.get_header("User-agent"))
        self.assertEqual("application/json", request.get_header("Accept"))
        self.assertEqual("stable-device-id", request.get_header("X-parashell-d-id"))
        self.assertEqual(module.HOSTCONTROL_TIMEOUT, captured["timeout"])

    return test


def make_invalid_json_kills_test(consumer_name: str):
    def test(self: PythonConsumerRuntimeTests) -> None:
        module = self.consumers[consumer_name]
        patcher, _ = self.fetch_with_body(module, "not json")
        with patcher, mock.patch.object(
            module, "_verifying_ssl_context", return_value=None
        ):
            with self.assertRaises(module.HostControlError):
                module.fetch_document("unit-test-agent")
        self.assertTrue(module.is_killed())

    return test


def make_wrong_schema_kills_test(consumer_name: str):
    def test(self: PythonConsumerRuntimeTests) -> None:
        module = self.consumers[consumer_name]
        wrong = copy.deepcopy(DOCUMENT)
        wrong["schema"] = 999
        patcher, _ = self.fetch_with_body(module, json.dumps(wrong))
        with patcher, mock.patch.object(
            module, "_verifying_ssl_context", return_value=None
        ):
            with self.assertRaises(module.HostControlError):
                module.fetch_document("unit-test-agent")
        self.assertTrue(module.is_killed())

    return test


def make_http_error_kills_test(consumer_name: str):
    def test(self: PythonConsumerRuntimeTests) -> None:
        module = self.consumers[consumer_name]
        patcher, _ = self.fetch_with_body(module, "{}", status=503)
        with patcher, mock.patch.object(
            module, "_verifying_ssl_context", return_value=None
        ):
            with self.assertRaises(module.HostControlError):
                module.fetch_document("unit-test-agent")
        self.assertTrue(module.is_killed())

    return test


def make_missing_services_rejected_test(consumer_name: str):
    def test(self: PythonConsumerRuntimeTests) -> None:
        module = self.consumers[consumer_name]
        document = copy.deepcopy(DOCUMENT)
        del document["services"]
        patcher, _ = self.fetch_with_body(module, json.dumps(document))
        with patcher, mock.patch.object(
            module, "_verifying_ssl_context", return_value=None
        ):
            with self.assertRaises(module.HostControlError):
                module.fetch_service("api", "unit-test-agent")

    return test


def make_missing_service_rejected_test(consumer_name: str):
    def test(self: PythonConsumerRuntimeTests) -> None:
        module = self.consumers[consumer_name]
        patcher, _ = self.fetch_with_body(module, json.dumps(DOCUMENT))
        with patcher, mock.patch.object(
            module, "_verifying_ssl_context", return_value=None
        ):
            with self.assertRaises(module.HostControlError):
                module.fetch_service("missing", "unit-test-agent")

    return test


for consumer in PYTHON_CONSUMERS:
    add_runtime_test(
        f"test_{consumer}_fetch_document_accepts_current_document",
        make_valid_document_test(consumer),
    )
    add_runtime_test(
        f"test_{consumer}_request_uses_canonical_url_headers_and_timeout",
        make_headers_test(consumer),
    )
    add_runtime_test(
        f"test_{consumer}_invalid_json_kills_client",
        make_invalid_json_kills_test(consumer),
    )
    add_runtime_test(
        f"test_{consumer}_wrong_schema_kills_client",
        make_wrong_schema_kills_test(consumer),
    )
    add_runtime_test(
        f"test_{consumer}_http_error_kills_client", make_http_error_kills_test(consumer)
    )
    add_runtime_test(
        f"test_{consumer}_missing_services_rejected",
        make_missing_services_rejected_test(consumer),
    )
    add_runtime_test(
        f"test_{consumer}_missing_service_rejected",
        make_missing_service_rejected_test(consumer),
    )
    for service in ("api", "eph", "wos", "rec"):
        add_runtime_test(
            f"test_{consumer}_fetch_service_{service}_matches_document",
            make_fetch_service_test(consumer, service),
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)

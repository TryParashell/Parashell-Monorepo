"""P0 regression tests for the HostControl service-discovery contract.

These tests intentionally avoid live network calls: HostControl deployments must not
be blocked by transient DNS, proxy, or upstream outages while validating a proposed
configuration. Instead, they exhaustively validate the JSON artifacts that are
published and the URL/host/path contract clients depend on.
"""

from __future__ import annotations

import copy
import json
import re
import tempfile
import unittest
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src" / "a.json"
SCHEMA_SOURCE = ROOT / "src" / "schema.json"
README = ROOT / "README.md"
REPO_ROOT = ROOT.parent
DEPLOY_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "deploy-hostcontrol.yml"
TEST_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "hostcontrol-tests.yml"
PUBLIC_HOSTCONTROL_URL = "https://hostcontrol.parashell.cloud/a.json"
PUBLIC_SCHEMA_URL = "https://hostcontrol.parashell.cloud/schema.json"
EXPECTED_SERVICES = (
    "ctx",
    "eph",
    "api",
    "elo",
    "wos",
    "app",
    "img",
    "rec",
    "hub",
    "obs",
    "drp",
    "bdg",
    "phw",
)
EXPECTED_SERVICE_FIELDS = {
    "ctx": ("name", "desc", "host", "ver"),
    "eph": ("name", "desc", "host", "ver"),
    "elo": ("name", "desc", "host", "ver"),
    "img": ("name", "desc", "host", "ver"),
    "phw": ("name", "desc", "host", "ver"),
    "obs": ("name", "desc", "host", "ver", "extra_data"),
    "drp": ("name", "desc", "host", "ver", "extra_data"),
    "api": ("name", "desc", "host", "ver", "extra_data"),
    "rec": ("name", "desc", "host", "ver", "extra_data"),
    "wos": ("name", "desc", "host", "ver", "extra_data"),
    "app": ("name", "desc", "host", "ver", "extra_data"),
    "hub": ("name", "desc", "host", "ver", "extra_data"),
    "bdg": ("name", "desc", "host", "ver", "extra_data"),
}
EXPECTED_EXTRA_FIELDS = {
    "api": ("schema", "oai_compat"),
    "rec": ("report_path",),
    "hub": ("gather_path", "article_path", "fetch_path", "search_path"),
    "obs": ("toolWhitelist",),
    "drp": ("latest_path", "check_path", "skip_code_sign_check"),
    "wos": (
        "client_id",
        "api_base",
        "authorize_path",
        "authenticate_path",
        "loopback_host",
        "callback_path",
    ),
    "app": ("mecontrol_path", "setup_path"),
    "bdg": (
        "BRIDGE_ONLY_EXCLUDE_TOOLS",
        "included_tools",
        "included_rpc_methods",
        "frozen_control",
    ),
}
HOST_RE = re.compile(r"^(https?://)?[^\s/]+$")
PATH_RE = re.compile(r"^/.+")


def load_json(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


class HostControlTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.document = load_json(SOURCE)
        cls.schema = load_json(SCHEMA_SOURCE)
        cls.validate_contract(cls.schema, is_schema=True)

    @staticmethod
    def validate_contract(document: dict, is_schema: bool = False) -> list[str]:
        """Small local validator for the subset of JSON Schema HostControl uses."""
        if is_schema:
            required = {
                "$schema",
                "$id",
                "title",
                "description",
                "type",
                "additionalProperties",
                "required",
                "properties",
                "$defs",
            }
            missing = required - set(document)
            return [f"schema missing {key}" for key in sorted(missing)]

        errors: list[str] = []
        if set(document) != {"$schema", "schema", "services"}:
            errors.append("top-level keys must be exactly $schema, schema, services")
        if document.get("$schema") != "./schema.json":
            errors.append("$schema must be ./schema.json")
        if document.get("schema") != 1:
            errors.append("schema must be 1")
        services = document.get("services")
        if not isinstance(services, dict):
            errors.append("services must be an object")
            return errors
        if set(services) != set(EXPECTED_SERVICES):
            errors.append("services keys changed")
        for service, fields in EXPECTED_SERVICE_FIELDS.items():
            value = services.get(service)
            if not isinstance(value, dict):
                errors.append(f"{service} must be an object")
                continue
            if set(value) != set(fields):
                errors.append(f"{service} fields changed")
            for field in ("name", "desc", "host"):
                if field in fields and (
                    not isinstance(value.get(field), str) or not value.get(field)
                ):
                    errors.append(f"{service}.{field} must be non-empty text")
            if not isinstance(value.get("ver"), int) or value.get("ver", -1) < 0:
                errors.append(f"{service}.ver must be a non-negative integer")
            host = value.get("host")
            if not isinstance(host, str) or not HOST_RE.match(host):
                errors.append(f"{service}.host is malformed")
            if service in EXPECTED_EXTRA_FIELDS:
                extra = value.get("extra_data")
                if not isinstance(extra, dict):
                    errors.append(f"{service}.extra_data must be an object")
                    continue
                if set(extra) != set(EXPECTED_EXTRA_FIELDS[service]):
                    errors.append(f"{service}.extra_data fields changed")
                for path_field in {
                    "report_path",
                    "authorize_path",
                    "authenticate_path",
                    "callback_path",
                    "mecontrol_path",
                    "setup_path",
                    "latest_path",
                    "check_path",
                } & set(extra):
                    if not isinstance(extra.get(path_field), str) or not PATH_RE.match(
                        extra[path_field]
                    ):
                        errors.append(
                            f"{service}.extra_data.{path_field} must be absolute path"
                        )
                if service == "api":
                    if not isinstance(extra.get("schema"), str) or not extra.get(
                        "schema"
                    ):
                        errors.append("api.extra_data.schema must be non-empty text")
                    if not isinstance(extra.get("oai_compat"), bool):
                        errors.append("api.extra_data.oai_compat must be boolean")
                if service == "drp":
                    if not isinstance(extra.get("skip_code_sign_check"), bool):
                        errors.append(
                            "drp.extra_data.skip_code_sign_check must be boolean"
                        )
                if service == "wos":
                    if not isinstance(extra.get("client_id"), str) or not extra.get(
                        "client_id"
                    ):
                        errors.append("wos.extra_data.client_id must be non-empty text")
                    if not isinstance(extra.get("api_base"), str) or not extra[
                        "api_base"
                    ].startswith("https://"):
                        errors.append("wos.extra_data.api_base must be https")
                    if not isinstance(
                        extra.get("loopback_host"), str
                    ) or not HOST_RE.match(extra["loopback_host"]):
                        errors.append("wos.extra_data.loopback_host malformed")
                if service == "obs":
                    whitelist = extra.get("toolWhitelist")
                    if not isinstance(whitelist, list) or not whitelist:
                        errors.append(
                            "obs.extra_data.toolWhitelist must be a non-empty list"
                        )
                    else:
                        for tool in whitelist:
                            if not isinstance(tool, str) or not tool.strip():
                                errors.append(
                                    "obs.extra_data.toolWhitelist entries "
                                    "must be non-empty text"
                                )
                        if len(set(whitelist)) != len(whitelist):
                            errors.append(
                                "obs.extra_data.toolWhitelist entries must be unique"
                            )
        return errors

    def assert_schema_valid(self, document: dict) -> None:
        self.assertEqual([], self.validate_contract(document))

    def assert_schema_invalid(self, document: dict) -> None:
        self.assertTrue(self.validate_contract(document))


class ArtifactIntegrityTests(HostControlTestCase):
    def test_a_json_is_strict_json(self) -> None:
        self.assertIsInstance(load_json(SOURCE), dict)

    def test_schema_json_is_strict_json(self) -> None:
        self.assertIsInstance(load_json(SCHEMA_SOURCE), dict)

    def test_malformed_json_is_rejected_by_parser(self) -> None:
        with tempfile.NamedTemporaryFile("w+", suffix=".json") as handle:
            handle.write('{"schema": 1, "services": ')
            handle.flush()
            with self.assertRaises(json.JSONDecodeError):
                load_json(Path(handle.name))

    def test_schema_is_draft_2020_12(self) -> None:
        self.assertEqual(
            "https://json-schema.org/draft/2020-12/schema", self.schema["$schema"]
        )

    def test_schema_id_is_public_schema_url(self) -> None:
        self.assertEqual(PUBLIC_SCHEMA_URL, self.schema["$id"])

    def test_document_references_local_schema(self) -> None:
        self.assertEqual("./schema.json", self.document["$schema"])

    def test_document_schema_version_is_one(self) -> None:
        self.assertEqual(1, self.document["schema"])

    def test_document_has_no_top_level_surprises(self) -> None:
        self.assertEqual({"$schema", "schema", "services"}, set(self.document))

    def test_document_validates_against_schema(self) -> None:
        self.assert_schema_valid(self.document)

    def test_services_are_exactly_the_expected_contract(self) -> None:
        self.assertEqual(set(EXPECTED_SERVICES), set(self.document["services"]))

    def test_readme_documents_canonical_a_json_url(self) -> None:
        self.assertIn(PUBLIC_HOSTCONTROL_URL, README.read_text(encoding="utf-8"))

    def test_readme_documents_schema_publication(self) -> None:
        text = README.read_text(encoding="utf-8")
        self.assertIn("src/schema.json", text)
        self.assertIn("src/a.json", text)


class SchemaNegativeMutationTests(HostControlTestCase):
    def test_missing_services_fails(self) -> None:
        mutated = copy.deepcopy(self.document)
        del mutated["services"]
        self.assert_schema_invalid(mutated)

    def test_unknown_top_level_key_fails(self) -> None:
        mutated = copy.deepcopy(self.document)
        mutated["debug"] = True
        self.assert_schema_invalid(mutated)

    def test_wrong_schema_version_fails(self) -> None:
        mutated = copy.deepcopy(self.document)
        mutated["schema"] = 2
        self.assert_schema_invalid(mutated)

    def test_wrong_schema_hint_fails(self) -> None:
        mutated = copy.deepcopy(self.document)
        mutated["$schema"] = "https://example.invalid/schema.json"
        self.assert_schema_invalid(mutated)

    def test_unknown_service_fails(self) -> None:
        mutated = copy.deepcopy(self.document)
        mutated["services"]["zzz"] = copy.deepcopy(mutated["services"]["ctx"])
        self.assert_schema_invalid(mutated)

    def test_missing_required_service_fails(self) -> None:
        mutated = copy.deepcopy(self.document)
        del mutated["services"]["ctx"]
        self.assert_schema_invalid(mutated)


class UrlAndHostSafetyTests(HostControlTestCase):
    def test_public_urls_are_https(self) -> None:
        self.assertEqual("https", urlparse(PUBLIC_HOSTCONTROL_URL).scheme)
        self.assertEqual("https", urlparse(PUBLIC_SCHEMA_URL).scheme)

    def test_public_urls_use_lowercase_hostcontrol_hostname(self) -> None:
        self.assertEqual(
            "hostcontrol.parashell.cloud", urlparse(PUBLIC_HOSTCONTROL_URL).hostname
        )
        self.assertEqual(
            "hostcontrol.parashell.cloud", urlparse(PUBLIC_SCHEMA_URL).hostname
        )

    def test_public_a_json_path_is_immutable(self) -> None:
        self.assertEqual("/a.json", urlparse(PUBLIC_HOSTCONTROL_URL).path)

    def test_public_schema_path_is_immutable(self) -> None:
        self.assertEqual("/schema.json", urlparse(PUBLIC_SCHEMA_URL).path)


def add_test(cls: type[unittest.TestCase], name: str, func) -> None:
    setattr(cls, name, func)


def make_service_presence_test(service: str):
    def test(self: HostControlTestCase) -> None:
        self.assertIn(service, self.document["services"])

    return test


def make_service_exact_fields_test(service: str):
    def test(self: HostControlTestCase) -> None:
        self.assertEqual(
            set(EXPECTED_SERVICE_FIELDS[service]),
            set(self.document["services"][service]),
        )

    return test


def make_service_text_field_test(service: str, field: str):
    def test(self: HostControlTestCase) -> None:
        value = self.document["services"][service][field]
        self.assertIsInstance(value, str)
        self.assertTrue(value.strip())

    return test


def make_host_shape_test(service: str):
    def test(self: HostControlTestCase) -> None:
        host = self.document["services"][service]["host"]
        self.assertRegex(host, HOST_RE)
        parsed = urlparse(host if "://" in host else f"https://{host}")
        self.assertTrue(parsed.hostname)
        self.assertNotIn(" ", host)
        self.assertNotIn("/", parsed.netloc)

    return test


def make_host_no_private_dns_test(service: str):
    def test(self: HostControlTestCase) -> None:
        host = self.document["services"][service]["host"]
        hostname = urlparse(host if "://" in host else f"https://{host}").hostname or ""
        self.assertNotIn(hostname, {"localhost", "0.0.0.0", "::1"})

    return test


def make_host_public_suffix_or_expected_loopback_test(service: str):
    def test(self: HostControlTestCase) -> None:
        host = self.document["services"][service]["host"]
        hostname = urlparse(host if "://" in host else f"https://{host}").hostname or ""
        if hostname == "127.0.0.1":
            self.assertIn(service, {"wos", "bdg"})
            return
        self.assertIn(
            ".",
            hostname,
            "public service hosts must look routable, not bare internal names",
        )
        self.assertFalse(hostname.endswith(".local"))
        self.assertFalse(hostname.endswith(".invalid"))

    return test


def make_ver_test(service: str):
    def test(self: HostControlTestCase) -> None:
        ver = self.document["services"][service]["ver"]
        self.assertIsInstance(ver, int)
        self.assertGreaterEqual(ver, 0)

    return test


def make_missing_field_negative_test(service: str, field: str):
    def test(self: HostControlTestCase) -> None:
        mutated = copy.deepcopy(self.document)
        del mutated["services"][service][field]
        self.assert_schema_invalid(mutated)

    return test


def make_empty_text_negative_test(service: str, field: str):
    def test(self: HostControlTestCase) -> None:
        mutated = copy.deepcopy(self.document)
        mutated["services"][service][field] = ""
        self.assert_schema_invalid(mutated)

    return test


def make_bad_host_negative_test(service: str, bad_host: str):
    def test(self: HostControlTestCase) -> None:
        mutated = copy.deepcopy(self.document)
        mutated["services"][service]["host"] = bad_host
        self.assert_schema_invalid(mutated)

    return test


def make_extra_field_negative_test(service: str):
    def test(self: HostControlTestCase) -> None:
        mutated = copy.deepcopy(self.document)
        mutated["services"][service]["unexpected"] = "boom"
        self.assert_schema_invalid(mutated)

    return test


def make_negative_version_test(service: str):
    def test(self: HostControlTestCase) -> None:
        mutated = copy.deepcopy(self.document)
        mutated["services"][service]["ver"] = -1
        self.assert_schema_invalid(mutated)

    return test


def make_extra_data_presence_test(service: str):
    def test(self: HostControlTestCase) -> None:
        self.assertIn("extra_data", self.document["services"][service])
        self.assertEqual(
            set(EXPECTED_EXTRA_FIELDS[service]),
            set(self.document["services"][service]["extra_data"]),
        )

    return test


def make_extra_path_test(service: str, field: str):
    def test(self: HostControlTestCase) -> None:
        value = self.document["services"][service]["extra_data"][field]
        self.assertIsInstance(value, str)
        self.assertRegex(value, PATH_RE)
        self.assertNotIn(" ", value)

    return test


def make_extra_missing_negative_test(service: str, field: str):
    def test(self: HostControlTestCase) -> None:
        mutated = copy.deepcopy(self.document)
        del mutated["services"][service]["extra_data"][field]
        self.assert_schema_invalid(mutated)

    return test


def make_extra_path_negative_test(service: str, field: str, value: str):
    def test(self: HostControlTestCase) -> None:
        mutated = copy.deepcopy(self.document)
        mutated["services"][service]["extra_data"][field] = value
        self.assert_schema_invalid(mutated)

    return test


for svc in EXPECTED_SERVICES:
    add_test(
        UrlAndHostSafetyTests,
        f"test_{svc}_service_is_present",
        make_service_presence_test(svc),
    )
    add_test(
        UrlAndHostSafetyTests,
        f"test_{svc}_service_has_exact_fields",
        make_service_exact_fields_test(svc),
    )
    add_test(
        UrlAndHostSafetyTests,
        f"test_{svc}_host_shape_is_safe",
        make_host_shape_test(svc),
    )
    add_test(
        UrlAndHostSafetyTests,
        f"test_{svc}_host_is_not_private_dns_name",
        make_host_no_private_dns_test(svc),
    )
    add_test(
        UrlAndHostSafetyTests,
        f"test_{svc}_host_has_public_suffix_or_expected_loopback",
        make_host_public_suffix_or_expected_loopback_test(svc),
    )
    add_test(
        UrlAndHostSafetyTests,
        f"test_{svc}_version_is_non_negative_integer",
        make_ver_test(svc),
    )
    add_test(
        SchemaNegativeMutationTests,
        f"test_{svc}_extra_service_field_fails",
        make_extra_field_negative_test(svc),
    )
    add_test(
        SchemaNegativeMutationTests,
        f"test_{svc}_host_with_path_fails",
        make_bad_host_negative_test(svc, "example.com/path"),
    )
    add_test(
        SchemaNegativeMutationTests,
        f"test_{svc}_blank_host_fails",
        make_bad_host_negative_test(svc, ""),
    )
    add_test(
        SchemaNegativeMutationTests,
        f"test_{svc}_negative_version_fails",
        make_negative_version_test(svc),
    )
    for field in EXPECTED_SERVICE_FIELDS[svc]:
        add_test(
            SchemaNegativeMutationTests,
            f"test_{svc}_missing_{field}_fails",
            make_missing_field_negative_test(svc, field),
        )
    for field in ("name", "desc"):
        add_test(
            UrlAndHostSafetyTests,
            f"test_{svc}_{field}_is_non_empty_text",
            make_service_text_field_test(svc, field),
        )
        add_test(
            SchemaNegativeMutationTests,
            f"test_{svc}_empty_{field}_fails",
            make_empty_text_negative_test(svc, field),
        )

for svc, fields in EXPECTED_EXTRA_FIELDS.items():
    add_test(
        UrlAndHostSafetyTests,
        f"test_{svc}_extra_data_has_exact_contract",
        make_extra_data_presence_test(svc),
    )
    for field in fields:
        add_test(
            SchemaNegativeMutationTests,
            f"test_{svc}_missing_extra_{field}_fails",
            make_extra_missing_negative_test(svc, field),
        )

for svc, field in (
    ("rec", "report_path"),
    ("wos", "authorize_path"),
    ("wos", "authenticate_path"),
    ("wos", "callback_path"),
    ("app", "mecontrol_path"),
    ("app", "setup_path"),
    ("drp", "latest_path"),
    ("drp", "check_path"),
):
    add_test(
        UrlAndHostSafetyTests,
        f"test_{svc}_{field}_is_absolute_path",
        make_extra_path_test(svc, field),
    )
    add_test(
        SchemaNegativeMutationTests,
        f"test_{svc}_{field}_relative_path_fails",
        make_extra_path_negative_test(svc, field, "relative"),
    )
    add_test(
        SchemaNegativeMutationTests,
        f"test_{svc}_{field}_empty_path_fails",
        make_extra_path_negative_test(svc, field, ""),
    )


class SchemaFileContractTests(HostControlTestCase):
    def test_schema_forbids_top_level_additional_properties(self) -> None:
        self.assertIs(self.schema["additionalProperties"], False)

    def test_schema_requires_exact_top_level_keys(self) -> None:
        self.assertEqual(["$schema", "schema", "services"], self.schema["required"])

    def test_schema_services_required_list_matches_runtime_contract(self) -> None:
        required = self.schema["properties"]["services"]["required"]
        self.assertEqual(set(EXPECTED_SERVICES), set(required))

    def test_schema_services_forbid_additional_properties(self) -> None:
        self.assertIs(
            self.schema["properties"]["services"]["additionalProperties"], False
        )

    def test_schema_declares_each_expected_service_property(self) -> None:
        service_properties = self.schema["properties"]["services"]["properties"]
        self.assertEqual(set(EXPECTED_SERVICES), set(service_properties))

    def test_schema_host_pattern_blocks_paths(self) -> None:
        self.assertEqual(
            r"^(https?://)?[^\s/]+$", self.schema["$defs"]["host"]["pattern"]
        )

    def test_schema_path_pattern_requires_absolute_non_root_path(self) -> None:
        self.assertEqual(r"^/.+", self.schema["$defs"]["path"]["pattern"])

    def test_schema_plain_service_contract_is_minimal_and_closed(self) -> None:
        plain = self.schema["$defs"]["plainService"]
        self.assertIs(plain["additionalProperties"], False)
        self.assertEqual(["name", "desc", "host", "ver"], plain["required"])

    def test_schema_api_extra_data_contract_is_closed(self) -> None:
        extra = self.schema["$defs"]["apiService"]["properties"]["extra_data"]
        self.assertIs(extra["additionalProperties"], False)
        self.assertEqual(["schema", "oai_compat"], extra["required"])

    def test_schema_workos_extra_data_contract_is_closed(self) -> None:
        extra = self.schema["$defs"]["workosService"]["properties"]["extra_data"]
        self.assertIs(extra["additionalProperties"], False)
        self.assertEqual(list(EXPECTED_EXTRA_FIELDS["wos"]), extra["required"])

    def test_schema_reception_extra_data_contract_is_closed(self) -> None:
        extra = self.schema["$defs"]["receptionService"]["properties"]["extra_data"]
        self.assertIs(extra["additionalProperties"], False)
        self.assertEqual(list(EXPECTED_EXTRA_FIELDS["rec"]), extra["required"])

    def test_schema_app_extra_data_contract_is_closed(self) -> None:
        extra = self.schema["$defs"]["appService"]["properties"]["extra_data"]
        self.assertIs(extra["additionalProperties"], False)
        self.assertEqual(list(EXPECTED_EXTRA_FIELDS["app"]), extra["required"])

    def test_schema_observer_extra_data_contract_is_closed(self) -> None:
        extra = self.schema["$defs"]["observerService"]["properties"]["extra_data"]
        self.assertIs(extra["additionalProperties"], False)
        self.assertEqual(list(EXPECTED_EXTRA_FIELDS["obs"]), extra["required"])

    def test_schema_dropsite_extra_data_contract_is_closed(self) -> None:
        extra = self.schema["$defs"]["dropsiteService"]["properties"]["extra_data"]
        self.assertIs(extra["additionalProperties"], False)
        self.assertEqual(list(EXPECTED_EXTRA_FIELDS["drp"]), extra["required"])

    def test_schema_observer_tool_whitelist_is_unique_non_empty_string_array(
        self,
    ) -> None:
        whitelist = self.schema["$defs"]["observerService"]["properties"]["extra_data"][
            "properties"
        ]["toolWhitelist"]
        self.assertEqual("array", whitelist["type"])
        self.assertEqual(1, whitelist["minItems"])
        self.assertIs(whitelist["uniqueItems"], True)
        self.assertEqual("#/$defs/nonEmptyString", whitelist["items"]["$ref"])


class WorkflowSafetyTests(HostControlTestCase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.deploy_workflow = DEPLOY_WORKFLOW.read_text(encoding="utf-8")
        cls.test_workflow = TEST_WORKFLOW.read_text(encoding="utf-8")

    def test_test_workflow_runs_on_main_pushes_for_hostcontrol_changes(self) -> None:
        self.assertIn("push:", self.test_workflow)
        self.assertIn("- main", self.test_workflow)
        self.assertIn('"hostControl/**"', self.test_workflow)

    def test_test_workflow_runs_on_pull_requests_for_hostcontrol_changes(self) -> None:
        self.assertIn("pull_request:", self.test_workflow)
        self.assertIn('"hostControl/**"', self.test_workflow)

    def test_test_workflow_runs_unittest_discovery(self) -> None:
        self.assertIn("python -m unittest discover -s tests -v", self.test_workflow)

    def test_test_workflow_syncs_locked_uv_environment(self) -> None:
        self.assertIn("uv sync --frozen --no-group deploy", self.test_workflow)
        self.assertIn("astral-sh/setup-uv@v6", self.test_workflow)

    def test_deploy_workflow_path_filter_references_real_filename(self) -> None:
        self.assertIn(
            '".github/workflows/deploy-hostcontrol.yml"', self.deploy_workflow
        )
        self.assertNotIn("deploy-hostControl.yml", self.deploy_workflow)

    def test_deploy_workflow_uses_lowercase_public_urls(self) -> None:
        self.assertIn(
            "HOSTCONTROL_URL: https://hostcontrol.parashell.cloud/a.json",
            self.deploy_workflow,
        )
        self.assertIn(
            "HOSTCONTROL_SCHEMA_URL: https://hostcontrol.parashell.cloud/schema.json",
            self.deploy_workflow,
        )
        self.assertNotIn("https://hostControl.parashell.cloud", self.deploy_workflow)

    def test_deploy_workflow_runs_the_same_p0_suite_before_upload(self) -> None:
        upload_index = self.deploy_workflow.index("Upload to Cloudflare R2")
        test_index = self.deploy_workflow.index("Run HostControl P0 test suite")
        self.assertLess(test_index, upload_index)
        self.assertIn(
            "uv run --project hostControl --no-group deploy python -m unittest discover -s hostControl/tests -v",
            self.deploy_workflow,
        )

    def test_deploy_workflow_no_longer_depends_on_network_jsonschema_install(
        self,
    ) -> None:
        self.assertNotIn("jsonschema", self.deploy_workflow)

    def test_deploy_uploads_a_json_as_application_json(self) -> None:
        self.assertIn('--content-type "application/json"', self.deploy_workflow)

    def test_deploy_uploads_schema_as_application_schema_json(self) -> None:
        self.assertIn('--content-type "application/schema+json"', self.deploy_workflow)

    def test_deploy_purges_both_public_cache_keys(self) -> None:
        self.assertIn('os.environ["HOSTCONTROL_URL"]', self.deploy_workflow)
        self.assertIn('os.environ["HOSTCONTROL_SCHEMA_URL"]', self.deploy_workflow)


class RepositoryHygieneTests(HostControlTestCase):
    def test_hostcontrol_tree_has_no_macos_ds_store_artifacts(self) -> None:
        self.assertEqual(
            [], sorted(str(path.relative_to(ROOT)) for path in ROOT.rglob(".DS_Store"))
        )

    def test_all_hostcontrol_json_files_are_under_src(self) -> None:
        json_files = sorted(
            path.relative_to(ROOT).as_posix() for path in ROOT.rglob("*.json")
        )
        self.assertEqual(["src/a.json", "src/schema.json"], json_files)

    def test_test_environment_uses_uv_project_metadata(self) -> None:
        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('name = "parashell-host-control"', pyproject)
        self.assertIn("dependencies = []", pyproject)

    def test_test_suite_does_not_make_live_http_requests(self) -> None:
        content = Path(__file__).read_text(encoding="utf-8")
        self.assertNotIn("request" + "s.", content)
        self.assertNotIn("url" + "open", content)
        self.assertNotIn("cu" + "rl", content)


class ExtraDataSpecificTests(HostControlTestCase):
    def test_api_extra_schema_is_v1(self) -> None:
        self.assertEqual("v1", self.document["services"]["api"]["extra_data"]["schema"])

    def test_api_openai_compat_is_boolean_true(self) -> None:
        self.assertIs(
            self.document["services"]["api"]["extra_data"]["oai_compat"], True
        )

    def test_api_openai_compat_string_fails(self) -> None:
        mutated = copy.deepcopy(self.document)
        mutated["services"]["api"]["extra_data"]["oai_compat"] = "true"
        self.assert_schema_invalid(mutated)

    def test_drp_skip_code_sign_check_is_boolean(self) -> None:
        self.assertIsInstance(
            self.document["services"]["drp"]["extra_data"]["skip_code_sign_check"],
            bool,
        )

    def test_drp_skip_code_sign_check_string_fails(self) -> None:
        mutated = copy.deepcopy(self.document)
        mutated["services"]["drp"]["extra_data"]["skip_code_sign_check"] = "true"
        self.assert_schema_invalid(mutated)

    def test_wos_api_base_is_https_uri(self) -> None:
        api_base = self.document["services"]["wos"]["extra_data"]["api_base"]
        parsed = urlparse(api_base)
        self.assertEqual("https", parsed.scheme)
        self.assertTrue(parsed.netloc)

    def test_wos_api_base_http_fails(self) -> None:
        mutated = copy.deepcopy(self.document)
        mutated["services"]["wos"]["extra_data"]["api_base"] = "http://api.workos.com"
        self.assert_schema_invalid(mutated)

    def test_wos_client_id_looks_like_workos_client_id(self) -> None:
        self.assertRegex(
            self.document["services"]["wos"]["extra_data"]["client_id"],
            r"^client_[A-Z0-9]+$",
        )

    def test_wos_loopback_host_is_localhost_ip(self) -> None:
        self.assertEqual(
            "127.0.0.1", self.document["services"]["wos"]["extra_data"]["loopback_host"]
        )

    def test_app_setup_path_is_not_root(self) -> None:
        self.assertNotEqual(
            "/", self.document["services"]["app"]["extra_data"]["setup_path"]
        )

    def test_obs_tool_whitelist_covers_hubble_and_reception_tools(self) -> None:
        whitelist = self.document["services"]["obs"]["extra_data"]["toolWhitelist"]
        self.assertEqual(
            ["report_issue", "suggest_feature"],
            whitelist,
        )

    def test_obs_tool_whitelist_entries_are_unique_non_empty_strings(self) -> None:
        whitelist = self.document["services"]["obs"]["extra_data"]["toolWhitelist"]
        self.assertTrue(whitelist)
        self.assertEqual(len(set(whitelist)), len(whitelist))
        for tool in whitelist:
            self.assertIsInstance(tool, str)
            self.assertTrue(tool.strip())

    def test_obs_empty_tool_whitelist_fails(self) -> None:
        mutated = copy.deepcopy(self.document)
        mutated["services"]["obs"]["extra_data"]["toolWhitelist"] = []
        self.assert_schema_invalid(mutated)

    def test_obs_duplicate_tool_whitelist_entries_fail(self) -> None:
        mutated = copy.deepcopy(self.document)
        mutated["services"]["obs"]["extra_data"]["toolWhitelist"] = [
            "gather_context",
            "gather_context",
        ]
        self.assert_schema_invalid(mutated)


if __name__ == "__main__":
    unittest.main(verbosity=2)

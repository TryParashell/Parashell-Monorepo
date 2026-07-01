"""Shared paths and import helpers for Parashell module tests."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
MODULE_SOURCE = REPO_ROOT / "Parashell-Modules" / "Source"
BRIDGE_DIR = MODULE_SOURCE / "Bridge"
AUTH_DIR = MODULE_SOURCE / "Auth"
AGENT_DIR = MODULE_SOURCE / "Agent"


def load_module_from_path(name: str, path: Path):
    """Load a source file under an isolated module name for direct unit tests."""
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module

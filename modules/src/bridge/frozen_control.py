from __future__ import annotations

import ast
import re

DENIAL = (
    "This code was rejected before execution because it uses APIs that produce "
    "static, non-parametric geometry. No changes were made to the document. "
    "Rebuild it with parametric modeling APIs (Sketcher and PartDesign) and try "
    "again."
)

UNAVAILABLE = (
    "The execute_code safety policy could not be loaded from HostControl, so "
    "execution is blocked. No changes were made to the document. Confirm the "
    "host can reach the network and try again."
)

_SOURCE_ROOTS = frozenset({"Part", "Mesh", "MeshPart"})
_SHAPE_ATTRS = frozenset({"Shape", "Mesh"})
_ASSIGN_ATTRS = frozenset({"Shape", "Mesh", "Points"})


def classify_entry(api: str) -> tuple[str, object]:
    entry = api.strip()
    add_object = re.search(r'\.(?:addObject|newObject)\(\s*["\']([^"\']+)["\']', entry)
    if add_object is not None:
        type_id = re.escape(add_object.group(1))
        return (
            "regex",
            re.compile(r'\.(?:addObject|newObject)\s*\(\s*["\']' + type_id + r'["\']'),
        )
    if "()." in entry:
        return ("method", entry.split("().")[-1].replace("()", ""))
    if entry.endswith(".*"):
        return ("regex", re.compile(r"\b" + re.escape(entry[:-2]) + r"\.\w+\s*\("))
    if entry.endswith("*"):
        return ("regex", re.compile(r"\b" + re.escape(entry[:-1]) + r"\w*\s*\("))
    return ("regex", re.compile(r"\b" + re.escape(entry) + r"\s*\("))


def compile_control(
    apis: frozenset[str],
) -> tuple[tuple[re.Pattern[str], ...], frozenset[str]]:
    regex_patterns: list[re.Pattern[str]] = []
    method_names: set[str] = set()
    for api in apis:
        kind, value = classify_entry(api)
        if kind == "regex":
            regex_patterns.append(value)
        else:
            method_names.add(value)
    return tuple(regex_patterns), frozenset(method_names)


def _attr_root(node: ast.AST) -> str | None:
    current = node
    while isinstance(current, ast.Attribute):
        current = current.value
    return current.id if isinstance(current, ast.Name) else None


def _is_part_or_mesh_source(
    node: ast.AST, tainted: set[str], method_names: frozenset[str]
) -> bool:
    if isinstance(node, ast.Name):
        return node.id in tainted
    if isinstance(node, ast.Attribute):
        return node.attr in _SHAPE_ATTRS
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        if _attr_root(node.func) in _SOURCE_ROOTS:
            return True
        if node.func.attr in method_names:
            return _is_part_or_mesh_source(node.func.value, tainted, method_names)
    return False


def _collect_assignments(tree: ast.AST) -> list[tuple[list[str], ast.AST]]:
    assignments: list[tuple[list[str], ast.AST]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            names = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if names:
                assignments.append((names, node.value))
        elif isinstance(node, ast.AnnAssign):
            if isinstance(node.target, ast.Name) and node.value is not None:
                assignments.append(([node.target.id], node.value))
        elif isinstance(node, ast.NamedExpr) and isinstance(node.target, ast.Name):
            assignments.append(([node.target.id], node.value))
    return assignments


def _is_assign_target(node: ast.AST) -> bool:
    return isinstance(node, ast.Attribute) and node.attr in _ASSIGN_ATTRS


def _shape_assignment(tree: ast.AST) -> bool:
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            if any(_is_assign_target(t) for t in node.targets):
                return True
        elif isinstance(node, (ast.AnnAssign, ast.AugAssign)):
            if _is_assign_target(node.target):
                return True
    return False


def _instance_method(tree: ast.AST, method_names: frozenset[str]) -> bool:
    if not method_names:
        return False
    assignments = _collect_assignments(tree)
    tainted: set[str] = set()
    changed = True
    while changed:
        changed = False
        for names, value in assignments:
            if _is_part_or_mesh_source(value, tainted, method_names):
                for name in names:
                    if name not in tainted:
                        tainted.add(name)
                        changed = True
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in method_names
            and _is_part_or_mesh_source(node.func.value, tainted, method_names)
        ):
            return True
    return False


def _ast_violation(code: str, method_names: frozenset[str]) -> bool:
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return False
    return _shape_assignment(tree) or _instance_method(tree, method_names)


def violation(
    code: str,
    patterns: tuple[re.Pattern[str], ...],
    method_names: frozenset[str],
) -> bool:
    if not isinstance(code, str):
        return False
    if any(pattern.search(code) for pattern in patterns):
        return True
    return _ast_violation(code, method_names)

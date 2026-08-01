from __future__ import annotations

import importlib.util
import subprocess

from rpc import *


_GREP_MODES = ("ripgrep", "semgrep", "both")
_GREP_MAX_LIMIT = 200
_GREP_MAX_QUERY_CHARS = 2000
_GREP_ENGINE_TIMEOUT = 60.0
_GREP_PROBE_TIMEOUT = 30.0
_GREP_MAX_CORPUS_BYTES = 48 * 1024 * 1024
_GREP_MAX_SCAN_MATCHES = 20000
_GREP_MAX_EMIT_DEPTH = 24
_GREP_MAX_LINE_CHARS = 400
_GREP_UNSAFE_STEM = re.compile(r"[^A-Za-z0-9_.-]")
_GREP_SEMGREP_SHIM = (
    "import sys; sys.argv[0] = 'semgrep'; "
    "from semgrep.console_scripts.entrypoint import main; main()"
)
_GREP_COMMAND_CACHE: dict[str, list[str] | None] = {}


def _grep_search_roots() -> list[str]:
    bases = [sys.prefix, getattr(sys, "base_prefix", "")]
    executable = getattr(sys, "executable", "") or ""
    if executable:
        bases.append(os.path.dirname(os.path.abspath(executable)))
    try:
        bases.append(FreeCAD.getHomePath())
    except Exception:
        pass
    roots: list[str] = []
    seen: set[str] = set()
    for base in bases:
        if not base:
            continue
        for suffix in ("", "bin", "Scripts", os.path.join("Library", "bin")):
            root = os.path.join(base, suffix) if suffix else base
            key = os.path.normcase(os.path.abspath(root))
            if key in seen:
                continue
            seen.add(key)
            if os.path.isdir(root):
                roots.append(root)
    return roots


def _grep_find_executable(name: str) -> str | None:
    found = shutil.which(name)
    if found:
        return found
    extensions = (".exe", ".cmd", ".bat") if os.name == "nt" else ("",)
    for root in _grep_search_roots():
        for extension in extensions:
            candidate = os.path.join(root, name + extension)
            if os.path.isfile(candidate):
                return candidate
    return None


def _grep_popen_kwargs(cwd: str, timeout: float) -> dict[str, Any]:
    kwargs: dict[str, Any] = {
        "capture_output": True,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
        "timeout": timeout,
        "cwd": cwd,
        "shell": False,
    }
    if sys.platform == "win32":
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    return kwargs


def _grep_ripgrep_candidates() -> list[list[str]]:
    executable = _grep_find_executable("rg")
    return [[executable]] if executable else []


def _grep_semgrep_candidates() -> list[list[str]]:
    candidates: list[list[str]] = []
    try:
        spec = importlib.util.find_spec("semgrep")
    except Exception:
        spec = None
    if spec is not None:
        for name in ("python", "python3"):
            interpreter = _grep_find_executable(name)
            if interpreter:
                candidates.append([interpreter, "-c", _GREP_SEMGREP_SHIM])
                break
    executable = _grep_find_executable("semgrep")
    if executable:
        candidates.append([executable])
    return candidates


def _grep_command_works(command: list[str]) -> bool:
    try:
        completed = subprocess.run(
            command + ["--version"],
            **_grep_popen_kwargs(tempfile.gettempdir(), _GREP_PROBE_TIMEOUT),
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return completed.returncode == 0


def _grep_resolve_command(engine: str) -> list[str] | None:
    if engine in _GREP_COMMAND_CACHE:
        return _GREP_COMMAND_CACHE[engine]
    builders = {
        "ripgrep": _grep_ripgrep_candidates,
        "semgrep": _grep_semgrep_candidates,
    }
    resolved: list[str] | None = None
    for candidate in builders[engine]():
        if _grep_command_works(candidate):
            resolved = candidate
            break
    _GREP_COMMAND_CACHE[engine] = resolved
    return resolved


def _grep_resolve_engines(mode: str) -> tuple[dict[str, list[str]], list[str]]:
    wanted = ("ripgrep", "semgrep") if mode == "both" else (mode,)
    available: dict[str, list[str]] = {}
    unavailable: list[str] = []
    for engine in wanted:
        command = _grep_resolve_command(engine)
        if command is None:
            unavailable.append(engine)
        else:
            available[engine] = command
    return available, unavailable


def _grep_scalar_repr(value: Any) -> str:
    if value is None or isinstance(value, (str, bool, int, float)):
        return repr(value)
    return repr(str(value))


def _grep_emit(
    value: Any,
    path: str,
    lines: list[str],
    paths: list[str],
    pad: str,
    depth: int,
) -> None:
    if depth >= _GREP_MAX_EMIT_DEPTH or not isinstance(value, (dict, list)):
        lines.append(pad + _grep_scalar_repr(value))
        paths.append(path)
        return
    if isinstance(value, dict):
        lines.append(pad + "{")
        paths.append(path)
        for key, item in value.items():
            name = str(key)
            child = path + "." + name if path else name
            if isinstance(item, (dict, list)) and depth + 1 < _GREP_MAX_EMIT_DEPTH:
                lines.append(pad + " " + repr(name) + ":")
                paths.append(child)
                _grep_emit(item, child, lines, paths, pad + "  ", depth + 1)
                lines[-1] = lines[-1] + ","
            else:
                lines.append(
                    pad + " " + repr(name) + ": " + _grep_scalar_repr(item) + ","
                )
                paths.append(child)
        lines.append(pad + "}")
        paths.append(path)
        return
    lines.append(pad + "[")
    paths.append(path)
    for index, item in enumerate(value):
        child = path + "[" + str(index) + "]"
        if isinstance(item, (dict, list)) and depth + 1 < _GREP_MAX_EMIT_DEPTH:
            _grep_emit(item, child, lines, paths, pad + " ", depth + 1)
            lines[-1] = lines[-1] + ","
        else:
            lines.append(pad + " " + _grep_scalar_repr(item) + ",")
            paths.append(child)
    lines.append(pad + "]")
    paths.append(path)


def _grep_render_record(header: dict[str, Any], data: Any) -> tuple[str, str]:
    lines: list[str] = []
    paths: list[str] = []
    for key, value in header.items():
        lines.append(str(key) + " = " + _grep_scalar_repr(value))
        paths.append(str(key))
    lines.append("data = (")
    paths.append("data")
    _grep_emit(data, "", lines, paths, " ", 0)
    lines.append(")")
    paths.append("data")
    flattened = [path.replace("\n", " ").replace("\r", " ") for path in paths]
    return "\n".join(lines) + "\n", "\n".join(flattened) + "\n"


def _grep_unique_stem(name: str, used: set[str]) -> str:
    stem = _GREP_UNSAFE_STEM.sub("_", str(name) or "unnamed")
    if not stem.strip("."):
        stem = "unnamed"
    candidate = stem
    counter = 1
    while candidate.lower() in used:
        candidate = stem + "-" + str(counter)
        counter += 1
    used.add(candidate.lower())
    return candidate


def _grep_matches_location(doc, location: str) -> bool:
    if location == "*":
        return True
    wanted = location.strip().lower()
    if not wanted:
        return True
    names = [
        str(getattr(doc, "Name", "")).lower(),
        str(getattr(doc, "Label", "")).lower(),
    ]
    if wanted in names:
        return True
    return any(name and wanted in name for name in names)


def _grep_retrieve_hint(kind: str, doc_name: str, obj_name: str) -> str:
    if kind == "document":
        return "get_objects(doc_name=" + repr(doc_name) + ")"
    return (
        "get_object(doc_name=" + repr(doc_name) + ", obj_name=" + repr(obj_name) + ")"
    )


def _grep_retrieve_code(kind: str, doc_name: str, obj_name: str) -> str:
    if kind == "document":
        return (
            "import FreeCAD\n"
            "doc = FreeCAD.getDocument(" + repr(doc_name) + ")\n"
            "print([(o.Name, o.Label, o.TypeId) for o in doc.Objects])"
        )
    return (
        "import FreeCAD\n"
        "obj = FreeCAD.getDocument("
        + repr(doc_name)
        + ").getObject("
        + repr(obj_name)
        + ")\n"
        "print(obj.TypeId, obj.Label, obj.Placement)\n"
        "print({p: getattr(obj, p, None) for p in obj.PropertiesList})"
    )


def _grep_document_payload(doc) -> dict[str, Any]:
    return {
        "Name": str(getattr(doc, "Name", "")),
        "Label": str(getattr(doc, "Label", "")),
        "FileName": str(getattr(doc, "FileName", "") or ""),
        "ObjectCount": len(doc.Objects),
        "Objects": [
            {
                "Name": str(getattr(obj, "Name", "")),
                "Label": str(getattr(obj, "Label", "")),
                "TypeId": str(getattr(obj, "TypeId", "")),
            }
            for obj in doc.Objects
        ],
    }


def _grep_build_corpus(
    location: str, corpus_dir: str, index_dir: str
) -> dict[str, Any]:
    all_docs = list(FreeCAD.listDocuments().values())
    if not all_docs:
        return {
            "documents": [],
            "manifest": {},
            "object_count": 0,
            "corpus_bytes": 0,
            "index_truncated": False,
        }
    docs = [doc for doc in all_docs if _grep_matches_location(doc, location)]
    if not docs:
        known = ", ".join(sorted(str(getattr(d, "Name", "")) for d in all_docs))
        return {
            "error": "No open document matches location "
            + repr(location)
            + ". Open documents: "
            + (known or "none")
        }

    manifest: dict[str, dict[str, Any]] = {}
    document_names: list[str] = []
    corpus_bytes = 0
    object_count = 0
    index_truncated = False
    used_dirs: set[str] = set()

    for doc in docs:
        doc_name = str(getattr(doc, "Name", "") or "unnamed")
        doc_label = str(getattr(doc, "Label", "") or doc_name)
        doc_stem = _grep_unique_stem(doc_name, used_dirs)
        doc_corpus = os.path.join(corpus_dir, doc_stem)
        doc_index = os.path.join(index_dir, doc_stem)
        os.makedirs(doc_corpus, exist_ok=True)
        os.makedirs(doc_index, exist_ok=True)
        document_names.append(doc_name)
        used_stems: set[str] = set()

        records: list[tuple[str, dict[str, Any], dict[str, Any]]] = [
            (
                _grep_unique_stem("__document__", used_stems),
                {
                    "document": doc_name,
                    "document_label": doc_label,
                    "name": "",
                    "label": "",
                    "type_id": "",
                    "kind": "document",
                },
                _grep_document_payload(doc),
            )
        ]

        for obj in doc.Objects:
            obj_name = str(getattr(obj, "Name", "") or "unnamed")
            obj_label = str(getattr(obj, "Label", "") or obj_name)
            type_id = str(getattr(obj, "TypeId", ""))
            try:
                payload = serialize_object(
                    obj, include_sketch_detail=True, include_view_object=False
                )
            except Exception as exc:
                payload = {
                    "Name": obj_name,
                    "Label": obj_label,
                    "TypeId": type_id,
                    "error": "serialize failed: " + str(exc),
                }
            records.append(
                (
                    _grep_unique_stem(obj_name, used_stems),
                    {
                        "document": doc_name,
                        "document_label": doc_label,
                        "name": obj_name,
                        "label": obj_label,
                        "type_id": type_id,
                        "kind": "object",
                    },
                    payload,
                )
            )

        for stem, header, payload in records:
            body, index = _grep_render_record(header, payload)
            encoded = body.encode("utf-8")
            if corpus_bytes + len(encoded) > _GREP_MAX_CORPUS_BYTES:
                index_truncated = True
                break
            corpus_file = os.path.join(doc_corpus, stem + ".py")
            index_file = os.path.join(doc_index, stem + ".idx")
            with open(corpus_file, "wb") as handle:
                handle.write(encoded)
            with open(index_file, "wb") as handle:
                handle.write(index.encode("utf-8"))
            corpus_bytes += len(encoded)
            if header["kind"] != "document":
                object_count += 1
            manifest[os.path.normcase(os.path.abspath(corpus_file))] = {
                "document": header["document"],
                "document_label": header["document_label"],
                "object_name": header["name"],
                "object_label": header["label"],
                "type_id": header["type_id"],
                "kind": header["kind"],
                "corpus_file": corpus_file,
                "index_file": index_file,
            }
        if index_truncated:
            break

    return {
        "documents": document_names,
        "manifest": manifest,
        "object_count": object_count,
        "corpus_bytes": corpus_bytes,
        "index_truncated": index_truncated,
    }


def _grep_trim(text: str) -> str:
    collapsed = str(text).replace("\r", "").rstrip("\n").strip()
    if len(collapsed) > _GREP_MAX_LINE_CHARS:
        return collapsed[:_GREP_MAX_LINE_CHARS] + "..."
    return collapsed


def _grep_file_lines(cache: dict[str, list[str]], path: str) -> list[str]:
    if path not in cache:
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as handle:
                cache[path] = handle.read().splitlines()
        except OSError:
            cache[path] = []
    return cache[path]


def _grep_line_at(cache: dict[str, list[str]], path: str, line: int) -> str:
    lines = _grep_file_lines(cache, path)
    if 1 <= line <= len(lines):
        return lines[line - 1]
    return ""


def _grep_span_text(
    cache: dict[str, list[str]], path: str, start: int, end: int
) -> str:
    lines = _grep_file_lines(cache, path)
    if not lines:
        return ""
    first = max(1, start)
    last = min(len(lines), max(first, end))
    collected: list[str] = []
    length = 0
    for number in range(first, last + 1):
        piece = lines[number - 1].strip()
        if not piece:
            continue
        collected.append(piece)
        length += len(piece) + 1
        if length > _GREP_MAX_LINE_CHARS:
            break
    return " ".join(collected)


def _grep_run_ripgrep(
    command: list[str], query: str, scan_root: str
) -> tuple[list[dict[str, Any]], bool, str | None]:
    argv = command + [
        "--json",
        "--no-config",
        "--no-ignore",
        "--hidden",
        "--regexp",
        query,
        "--",
        scan_root,
    ]
    completed = subprocess.run(
        argv, **_grep_popen_kwargs(scan_root, _GREP_ENGINE_TIMEOUT)
    )
    if completed.returncode not in (0, 1):
        detail = completed.stderr.strip() or "exit code " + str(completed.returncode)
        return [], False, "ripgrep failed: " + detail
    matches: list[dict[str, Any]] = []
    capped = False
    for raw in completed.stdout.splitlines():
        stripped = raw.strip()
        if not stripped:
            continue
        try:
            event = json.loads(stripped)
        except ValueError:
            continue
        if not isinstance(event, dict) or event.get("type") != "match":
            continue
        data = event.get("data") or {}
        path_text = (data.get("path") or {}).get("text")
        line_number = data.get("line_number")
        if not path_text or not isinstance(line_number, int):
            continue
        if len(matches) >= _GREP_MAX_SCAN_MATCHES:
            capped = True
            break
        matches.append(
            {
                "engine": "ripgrep",
                "file": path_text,
                "line": line_number,
                "end_line": line_number,
                "rule": "",
            }
        )
    return matches, capped, None


def _grep_semgrep_env(work_dir: str) -> dict[str, str]:
    env = dict(os.environ)
    env["SEMGREP_SETTINGS_FILE"] = os.path.join(work_dir, "semgrep-settings.yml")
    env["SEMGREP_VERSION_CACHE_PATH"] = os.path.join(work_dir, "semgrep-version")
    env["SEMGREP_SEND_METRICS"] = "off"
    return env


def _grep_run_semgrep(
    command: list[str], query: str, scan_root: str
) -> tuple[list[dict[str, Any]], bool, str | None]:
    argv = command + [
        "scan",
        "--pattern",
        query,
        "--lang",
        "python",
        "--json",
        "--quiet",
        "--metrics=off",
        "--disable-version-check",
        "--no-git-ignore",
        "--max-target-bytes",
        "0",
        "--jobs",
        "1",
        scan_root,
    ]
    kwargs = _grep_popen_kwargs(scan_root, _GREP_ENGINE_TIMEOUT)
    kwargs["env"] = _grep_semgrep_env(os.path.dirname(scan_root))
    completed = subprocess.run(argv, **kwargs)
    if completed.returncode == 4:
        return (
            [],
            False,
            "semgrep rejected the pattern: "
            + (completed.stderr.strip() or "invalid pattern")
            + ". Patterns are semgrep python syntax, so match a mapping entry as "
            "{..., 'Radius': $X, ...} rather than 'Radius': $X.",
        )
    if completed.returncode not in (0, 1):
        detail = completed.stderr.strip() or "exit code " + str(completed.returncode)
        return [], False, "semgrep failed: " + detail
    try:
        payload = json.loads(completed.stdout or "{}")
    except ValueError:
        detail = completed.stderr.strip() or "unparseable JSON output"
        return [], False, "semgrep returned no usable results: " + detail
    matches: list[dict[str, Any]] = []
    capped = False
    for finding in payload.get("results") or []:
        if not isinstance(finding, dict):
            continue
        path_text = finding.get("path")
        line_number = (finding.get("start") or {}).get("line")
        if not path_text or not isinstance(line_number, int):
            continue
        end_line = (finding.get("end") or {}).get("line")
        if not isinstance(end_line, int) or end_line < line_number:
            end_line = line_number
        if len(matches) >= _GREP_MAX_SCAN_MATCHES:
            capped = True
            break
        matches.append(
            {
                "engine": "semgrep",
                "file": path_text,
                "line": line_number,
                "end_line": end_line,
                "rule": str(finding.get("check_id") or ""),
            }
        )
    return matches, capped, None


def _grep_keep_known(
    matches: list[dict[str, Any]],
    manifest: dict[str, dict[str, Any]],
    scan_root: str,
) -> list[dict[str, Any]]:
    kept: list[dict[str, Any]] = []
    for match in matches:
        raw_path = match["file"]
        if not os.path.isabs(raw_path):
            raw_path = os.path.join(scan_root, raw_path)
        key = os.path.normcase(os.path.abspath(raw_path))
        if key not in manifest:
            continue
        match["key"] = key
        kept.append(match)
    kept.sort(key=lambda item: (item["key"], item["line"]))
    return kept


def _grep_interleave(
    grouped: dict[str, list[dict[str, Any]]], limit: int
) -> list[dict[str, Any]]:
    buckets = {engine: list(matches) for engine, matches in grouped.items() if matches}
    order = [engine for engine in ("ripgrep", "semgrep") if engine in buckets]
    merged: list[dict[str, Any]] = []
    cursor = 0
    while len(merged) < limit and order:
        engine = order[cursor % len(order)]
        bucket = buckets[engine]
        if bucket:
            merged.append(bucket.pop(0))
            cursor += 1
        else:
            order.remove(engine)
            if order:
                cursor %= len(order)
    return merged


def _grep_present(
    matches: list[dict[str, Any]], manifest: dict[str, dict[str, Any]]
) -> list[dict[str, Any]]:
    corpus_cache: dict[str, list[str]] = {}
    index_cache: dict[str, list[str]] = {}
    results: list[dict[str, Any]] = []
    for match in matches:
        entry = manifest[match["key"]]
        line = match["line"]
        end_line = match["end_line"]
        field_path = _grep_line_at(index_cache, entry["index_file"], line)
        text = _grep_span_text(corpus_cache, entry["corpus_file"], line, end_line)
        results.append(
            {
                "engine": match["engine"],
                "document": entry["document"],
                "document_label": entry["document_label"],
                "object_name": entry["object_name"],
                "object_label": entry["object_label"],
                "type_id": entry["type_id"],
                "kind": entry["kind"],
                "field_path": field_path or "data",
                "line": line,
                "end_line": end_line,
                "match": _grep_trim(text),
                "rule": match["rule"],
                "retrieve": _grep_retrieve_hint(
                    entry["kind"], entry["document"], entry["object_name"]
                ),
                "retrieve_code": _grep_retrieve_code(
                    entry["kind"], entry["document"], entry["object_name"]
                ),
            }
        )
    return results


@rpc_method
def grep(
    self,
    query: str,
    mode: str = "both",
    location: str = "*",
    limit: int = 50,
) -> dict[str, Any]:
    started = time.perf_counter()

    if not isinstance(query, str) or not query.strip():
        return {"success": False, "error": "query must be a non-empty string"}
    if len(query) > _GREP_MAX_QUERY_CHARS:
        return {
            "success": False,
            "error": "query must be at most "
            + str(_GREP_MAX_QUERY_CHARS)
            + " characters",
        }
    normalized_mode = str(mode or "").strip().lower()
    if normalized_mode not in _GREP_MODES:
        return {
            "success": False,
            "error": "mode must be one of " + ", ".join(_GREP_MODES),
        }
    if isinstance(limit, bool) or not isinstance(limit, int):
        return {"success": False, "error": "limit must be an integer"}
    if limit < 1 or limit > _GREP_MAX_LIMIT:
        return {
            "success": False,
            "error": "limit must be between 1 and " + str(_GREP_MAX_LIMIT),
        }
    normalized_location = "*" if location is None else str(location).strip()
    if not normalized_location:
        normalized_location = "*"

    engines, unavailable = _grep_resolve_engines(normalized_mode)
    if not engines:
        return {
            "success": False,
            "error": "No search engine is available for mode "
            + repr(normalized_mode)
            + ". Missing: "
            + ", ".join(unavailable)
            + ". ripgrep ships as 'rg' and semgrep as the 'semgrep' package in the "
            "Parashell environment; repair the installation to restore them.",
        }

    work_dir = tempfile.mkdtemp(prefix="parashell-grep-")
    scan_root = os.path.join(work_dir, "corpus")
    index_dir = os.path.join(work_dir, "index")
    os.makedirs(scan_root, exist_ok=True)
    os.makedirs(index_dir, exist_ok=True)

    def task():
        try:
            return _grep_build_corpus(normalized_location, scan_root, index_dir)
        except Exception as exc:
            return {"error": "grep index error: " + str(exc)}

    try:
        index_started = time.perf_counter()
        rpc_request_queue.put(task)
        try:
            corpus = rpc_response_queue.get(timeout=self.TIMEOUT)
        except queue.Empty:
            return {
                "success": False,
                "error": "Indexing the workspace took longer than "
                + str(self.TIMEOUT)
                + "s. Set location to a single document instead of '*' and retry.",
            }
        index_ms = (time.perf_counter() - index_started) * 1000.0
        if not isinstance(corpus, dict):
            return {"success": False, "error": str(corpus)}
        if "error" in corpus:
            return {"success": False, "error": corpus["error"]}

        manifest = corpus["manifest"]
        engine_errors: dict[str, str] = {}
        grouped: dict[str, list[dict[str, Any]]] = {}
        scan_capped = False
        total_matches = 0
        search_started = time.perf_counter()

        runners = {"ripgrep": _grep_run_ripgrep, "semgrep": _grep_run_semgrep}
        if manifest:
            for engine, command in engines.items():
                try:
                    matches, capped, error = runners[engine](command, query, scan_root)
                except subprocess.TimeoutExpired:
                    engine_errors[engine] = (
                        engine
                        + " timed out after "
                        + str(int(_GREP_ENGINE_TIMEOUT))
                        + "s; narrow location or simplify the query"
                    )
                    continue
                except OSError as exc:
                    engine_errors[engine] = engine + " could not start: " + str(exc)
                    continue
                if error is not None:
                    engine_errors[engine] = error
                    continue
                scan_capped = scan_capped or capped
                known = _grep_keep_known(matches, manifest, scan_root)
                total_matches += len(known)
                grouped[engine] = known

        selected = _grep_interleave(grouped, limit)
        results = _grep_present(selected, manifest)
        search_ms = (time.perf_counter() - search_started) * 1000.0
        elapsed_ms = (time.perf_counter() - started) * 1000.0

        if not results and engine_errors and len(engine_errors) == len(engines):
            return {
                "success": False,
                "error": "; ".join(
                    engine_errors[engine] for engine in sorted(engine_errors)
                ),
            }

        return {
            "success": True,
            "query": query,
            "mode": normalized_mode,
            "location": normalized_location,
            "limit": limit,
            "engines_used": sorted(grouped),
            "engines_unavailable": unavailable,
            "engine_errors": engine_errors,
            "documents_searched": corpus["documents"],
            "objects_indexed": corpus["object_count"],
            "index_truncated": corpus["index_truncated"],
            "scan_capped": scan_capped,
            "match_count": total_matches,
            "returned_count": len(results),
            "truncated": total_matches > len(results),
            "elapsed_ms": round(elapsed_ms, 3),
            "index_ms": round(index_ms, 3),
            "search_ms": round(search_ms, 3),
            "results": results,
            "retrieval_note": (
                "Each result names the location that matched and carries "
                "'retrieve' (an MCP tool call) plus 'retrieve_code' (an "
                "execute_code snippet) that read the real object data back out "
                "of the document."
            ),
        }
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)

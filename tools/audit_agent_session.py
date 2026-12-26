#!/usr/bin/env python3
"""Read-only OpenCode v2 session audit. No transcript content in reports."""
import argparse
import ast
import collections
import hashlib
import json
import re
from pathlib import Path


def size(value):
    return len(json.dumps(value, ensure_ascii=False).encode("utf-8"))


def union_seconds(intervals):
    end = total = 0
    for a, b in sorted(intervals):
        if b >= a:
            total += max(0, b - max(a, end))
            end = max(end, b)
    return total / 1000


def category(op):
    low = op.lower()
    # Toolset-qualified discovery identifiers end with the invocation name.
    leaf = low.rsplit(".", 1)[-1]
    if leaf == "execute_python":
        return "python"
    if re.search(r"schema|symbol|capabilit|listtools|list_toolsets|describe_tool|findassets|search|read_me|^docs$", leaf):
        return "discovery"
    if re.search(r"validate|audit|test|capture|screenshot|compile", leaf):
        return "validation"
    if "save" in leaf:
        return "save"
    if re.search(r"generate|regenerate|executegraph", leaf):
        return "generation"
    if re.match(r"^(get|list|inspect|is|grep|read|find|describe|query|has|can)", leaf):
        return "inspection"
    if re.match(r"^(add|set|connect|disconnect|remove|create|update|delete|spawn|duplicate|write|edit|move|rename|replace|insert)", leaf):
        return "construction"
    return "other"


RUNTIME_FIELDS = ("native_calls", "graph_edits", "generations_completed",
                  "validations_completed", "saves_completed")
RUNTIME_PREFIX = "UE_AUDIT_V1 "
# File/skill/search tool results are documentation or source, never runtime evidence.
NON_EXECUTION_MARKER_TOOLS = {"read", "readtextfile", "grep", "glob", "search",
                              "find", "list", "skill", "skills", "webfetch", "websearch"}


def runtime_counts(payload):
    if not isinstance(payload, dict):
        return None
    counts = payload.get("counts")
    if not isinstance(counts, dict) or not all(
        type(v) is int and v >= 0 and k in RUNTIME_FIELDS for k, v in counts.items()
    ):
        return None
    return counts


def _safe_marker_field(name):
    value = str(name)
    return value[:40] if re.fullmatch(r"[A-Za-z0-9_.-]{1,40}", value) else "<other>"


def _marker_errors(payload):
    """Inspect the optional structured errors field without trusting arbitrary text."""
    if not isinstance(payload, dict) or payload.get("errors") is None:
        return {"present": False, "shape": "absent", "entries": []}
    raw = payload.get("errors")
    if isinstance(raw, list):
        return {"present": True, "shape": "list", "entries": raw}
    if isinstance(raw, dict):
        return {"present": True, "shape": "dict", "entries": list(raw.items())}
    return {"present": True, "shape": "unsupported", "entries": []}


def validate_marker_payload(payload):
    """Return (accepted counts or None, rejection reasons, rejected count fields, errors)."""
    errors = _marker_errors(payload)
    if not isinstance(payload, dict):
        return None, ["payload_not_object"], [], errors
    reasons = []
    rejected_fields = []
    counts = payload.get("counts")
    if "counts" not in payload:
        reasons.append("missing_counts")
    elif not isinstance(counts, dict):
        reasons.append("counts_not_object")
    else:
        unknown = sorted(k for k in counts if k not in RUNTIME_FIELDS)
        if unknown:
            reasons.append("unknown_count_fields")
            rejected_fields = [_safe_marker_field(k) for k in unknown]
        if any(k in RUNTIME_FIELDS and not (type(v) is int and v >= 0)
               for k, v in counts.items()):
            reasons.append("invalid_count_values")
    return (counts if not reasons else None), reasons, rejected_fields, errors


def runtime_identity(payload):
    if not isinstance(payload, dict):
        return ("invalid", json.dumps(payload, sort_keys=True, default=str))
    batch_id = payload.get("batch_id")
    if isinstance(batch_id, str) and batch_id:
        return ("batch", batch_id)
    # Legacy markers have no batch identity; identical payloads are ambiguous.
    return ("legacy", json.dumps(payload, sort_keys=True, separators=(",", ":")))


def _decoded_strings(value, depth=0):
    if isinstance(value, str):
        yield value
        if depth >= 4:
            return
        stripped = value.strip()
        if stripped[:1] not in ("{", "[", '"'):
            return
        try:
            parsed = json.loads(stripped)
        except (ValueError, TypeError):
            return
        yield from _decoded_strings(parsed, depth + 1)
    elif isinstance(value, dict):
        for item in value.values():
            yield from _decoded_strings(item, depth)
    elif isinstance(value, list):
        for item in value:
            yield from _decoded_strings(item, depth)


def runtime_marker_records(text, seen_batches=None, seen_legacy=None, malformed=None):
    """Yield deduplicated marker payload records, including rejected/malformed candidates."""
    if not isinstance(text, str) or RUNTIME_PREFIX not in text:
        return
    if seen_batches is None:
        seen_batches = set()
    if seen_legacy is None:
        seen_legacy = set()
    if malformed is None:
        malformed = set()
    decoder = json.JSONDecoder()
    for candidate in _decoded_strings(text):
        if RUNTIME_PREFIX not in candidate:
            continue
        index = 0
        while True:
            index = candidate.find(RUNTIME_PREFIX, index)
            if index < 0:
                break
            if candidate[:index].rsplit("\n", 1)[-1].strip():
                index += len(RUNTIME_PREFIX)
                continue
            start = index + len(RUNTIME_PREFIX)
            try:
                payload, end = decoder.raw_decode(candidate, start)
            except ValueError:
                snippet = candidate[index:].split("\n", 1)[0][:512]
                if snippet not in malformed:
                    malformed.add(snippet)
                    yield {"kind": "malformed", "reason": "invalid_json"}
                index = start
                continue
            identity = runtime_identity(payload)
            seen = seen_batches if identity[0] == "batch" else seen_legacy
            counts, reasons, rejected_fields, errors = validate_marker_payload(payload)
            if identity not in seen:
                seen.add(identity)
                yield {"kind": "payload", "identity": identity, "counts": counts,
                       "reasons": reasons, "rejected_fields": rejected_fields,
                       "errors": errors, "empty_counts": isinstance(payload, dict)
                       and payload.get("counts") == {}}
            index = max(end, start)


def runtime_markers(text, seen_batches=None, seen_legacy=None):
    """Yield validated runtime markers from executed tool text, including JSON-embedded results."""
    for record in runtime_marker_records(text, seen_batches, seen_legacy):
        if record["kind"] == "payload" and record["counts"] is not None:
            yield record["counts"]


def python_source(args):
    script = args.get("script", args.get("code", args.get("content")))
    if isinstance(script, dict):
        script = script.get("content", script.get("code"))
    return script if isinstance(script, str) and script.strip() else None



def observed_reference(name, inp):
    """Return sanitized skill/reference identity for an explicit, successful read only."""
    if not isinstance(inp, dict):
        return None, False
    lower = name.lower().split(".")[-1]
    if lower not in ("read", "readtextfile"):
        return None, False
    args = inp.get("arguments") if isinstance(inp.get("arguments"), dict) else inp
    if not isinstance(args, dict):
        return None, False
    path = args.get("path") or args.get("filePath")
    if not isinstance(path, str):
        return None, False
    match = re.search(
        r"(?:^|/)skills/(?:unreal/)?([a-z0-9-]+)/references/([a-z0-9_.-]+\.md)$",
        path.replace("\\\\", "/").replace("\\", "/").lower(),
    )
    if not match:
        return None, False
    # A continuation page or explicit offset isn't a redundant re-read.
    continuation = bool(args.get("continuationCursor")) or (args.get("firstLine", 1) != 1) or bool(args.get("offset"))
    return f"{match.group(1)}/references/{match.group(2)}", not continuation



def _classify_failure(value):
    """Return a coarse failure signature without disclosing private traces."""
    message = str(value).lower()[:3000]
    signatures = (
        ("dsl_unknown_node_type", r"\[?unknown-node-type\]?"),
        ("dsl_else_not_last", r"\[?else-not-last\]?"),
        ("dsl_parse_failed", r"\[?parse-failed\]?"),
        ("missing_tool_or_api", r"tool .{0,180} not found|unknown tool|attributeerror|has no attribute|cannot find.{0,50}(class|function|node)|no top-level class, function, toolset, tool, or tool struct"),
        ("signature_or_reference", r"unexpected keyword|missing.{0,80}required|invalid (argument|parameter|reference|pin|type)|unrecognized parameter|required by the function input schema|not a reference|typeerror|schema validation|no native class"),
        ("python_syntax", r"syntaxerror|indentationerror|nameerror|unboundlocalerror"),
        ("blueprint_compile_or_dsl", r"compile.{0,80}(failed|error)|fn-graph-missing|blueprint.{0,50}error|dsl.{0,50}(error|invalid)|reinst_.{0,80}pending kill|compileblueprint"),
        ("pcg_or_graph", r"pcg.{0,80}(error|failed)|graph.{0,80}(error|failed)|pin.{0,40}not found"),
        ("transport_timeout_or_contention", r"timeout|timed out|connection (refused|closed|reset)|slow task|transport error"),
        ("permission_or_filesystem", r"permission denied|access denied|filenotfounderror|path not found|no such file"),
        ("powershell", r"powershell|cmdlet|parameterbindingexception"),
    )
    for name, pattern in signatures:
        if re.search(pattern, message):
            return name
    return "unclassified"


def _recorded_error(part):
    state = part.get("state")
    if not isinstance(state, dict):
        state = {}
    if state.get("status") == "error":
        return state.get("error") or state.get("message") or state.get("content") or ""
    if part.get("status") == "error":
        return part.get("error") or ""
    return None


def _call_fingerprint(call):
    """Hash complete nested call identity, including outer tool and toolset."""
    inp = call.get("input")
    inp = inp if isinstance(inp, dict) else {}
    identity = {
        "tool": call.get("tool"),
        "toolset": call.get("toolset_name") or inp.get("toolset_name"),
        "tool_name": call.get("tool_name") or inp.get("tool_name"),
        "arguments": inp.get("arguments"),
        "input": inp,
    }
    return hashlib.sha256(
        json.dumps(identity, sort_keys=True, default=str).encode()).hexdigest()


def _part_text(state):
    content = state.get("content")
    if not isinstance(content, list):
        return ""
    return "\n".join(
        str(item.get("text") or "") for item in content
        if isinstance(item, dict) and item.get("type") == "text"
    )


def _shell_exit(state):
    """Return (exit code, source) for a completed shell tool part.

    Trust structured integer metadata first. A terminal text footer is only
    a candidate: arbitrary command output can imitate the tool's footer.
    """
    if state.get("status") != "completed":
        return None, None
    meta = state.get("metadata")
    if isinstance(meta, dict) and type(meta.get("exit")) is int:
        return meta["exit"], "metadata"
    text = _part_text(state).rstrip()
    match = re.search(r"(?:^|\n)Exit code:[ \t]*(-?\d+)$", text)
    if match:
        return int(match.group(1)), "text"
    return None, None


def _internal_error_entry(entry):
    """Return (safe operation hint, heuristic cause) without retaining the entry text."""
    hint_source = ""
    if isinstance(entry, tuple) and len(entry) == 2:
        key, value = entry
        hint_source = key
        detail = value if isinstance(value, (str, dict, list)) else key
    elif isinstance(entry, dict):
        hint_source = (entry.get("operation") or entry.get("tool") or
                       entry.get("tool_name") or entry.get("name") or "")
        detail = entry.get("error") or entry.get("message") or entry.get("detail") or entry
    else:
        detail = entry
    if isinstance(detail, str):
        text = detail
        head = str(hint_source).strip() if hint_source else detail.split(":", 1)[0].strip()
    else:
        text = json.dumps(detail, default=str, ensure_ascii=False)[:3000]
        head = str(hint_source).strip()
    hint = re.sub(r"[^A-Za-z0-9_.-]+", "_", head).strip("_")[:64]
    # Keep only PascalCase tool/action hints; arbitrary private identifiers become unknown.
    if not re.fullmatch(r"[A-Z][A-Za-z0-9_]{1,63}", hint):
        hint = "unknown"
    return hint, _classify_failure(text)


def marker_diagnostics(data):
    """Validate runtime markers and summarize self-reported internal errors.

    Markers stay self-reported evidence, never observed MCP-call counts. Payloads
    are deduplicated by batch_id (or by payload within a legacy response), and
    only structured error fields are counted, never arbitrary text matching 'error'.
    """
    runtime_counts = collections.Counter()
    runtime_records = 0
    seen_batches = set()
    payloads = conforming = nonconforming = 0
    malformed = unsupported_error_shapes = empty_counts = 0
    rejection_reasons = collections.Counter()
    rejected_fields = collections.Counter()
    with_error_payloads = error_entries = 0
    errors_conforming = errors_nonconforming = 0
    error_hints = collections.Counter()
    error_causes = collections.Counter()
    affected_parts = affected_calls = ambiguous_error_parts = 0
    python_with_marker = python_conforming = python_without_marker = 0
    ambiguous_python_parts = ambiguous_python_batches = 0
    observed_nested = observed_python = 0
    messages = data.get("messages") if isinstance(data, dict) else None
    for msg in messages if isinstance(messages, list) else []:
        if not isinstance(msg, dict) or msg.get("type") != "assistant":
            continue
        content = msg.get("content")
        for part in content if isinstance(content, list) else []:
            if not isinstance(part, dict) or part.get("type") != "tool":
                continue
            name = str(part.get("name", "?"))
            state = part.get("state")
            state = state if isinstance(state, dict) else {}
            meta = state.get("metadata")
            meta = meta if isinstance(meta, dict) else {}
            nested = meta.get("toolCalls")
            unreal_calls = [call for call in nested if isinstance(call, dict) and
                            str(call.get("tool", "")).startswith("unreal-mcp.")] if isinstance(nested, list) else []
            observed_nested += len(unreal_calls)
            python_calls = []
            for call in unreal_calls:
                inp = call.get("input")
                inp = inp if isinstance(inp, dict) else {}
                if str(inp.get("tool_name") or "").lower() == "execute_python":
                    python_calls.append(call)
            observed_python += len(python_calls)
            part_payloads = part_conforming = part_error_payloads = 0
            legacy_markers = set()
            malformed_in_part = set()
            if name.lower().split(".")[-1] not in NON_EXECUTION_MARKER_TOOLS:
                for item in state.get("content", []) if isinstance(state.get("content"), list) else []:
                    if not isinstance(item, dict) or item.get("type") != "text":
                        continue
                    for record in runtime_marker_records(
                            item.get("text", ""), seen_batches, legacy_markers, malformed_in_part):
                        if record["kind"] == "malformed":
                            malformed += 1
                            continue
                        part_payloads += 1
                        payloads += 1
                        counts = record["counts"]
                        errors = record["errors"]
                        if errors["shape"] == "unsupported":
                            unsupported_error_shapes += 1
                        if counts is not None:
                            part_conforming += 1
                            conforming += 1
                            runtime_counts.update(counts)
                            runtime_records += 1
                            if record["empty_counts"]:
                                empty_counts += 1
                        else:
                            nonconforming += 1
                            for reason in record["reasons"]:
                                rejection_reasons[reason] += 1
                            for field in record["rejected_fields"]:
                                rejected_fields[field] += 1
                        entries = errors["entries"] if errors["shape"] in ("list", "dict") else []
                        if entries:
                            part_error_payloads += 1
                            with_error_payloads += 1
                            error_entries += len(entries)
                            if counts is not None:
                                errors_conforming += len(entries)
                            else:
                                errors_nonconforming += len(entries)
                            for entry in entries:
                                hint, cause = _internal_error_entry(entry)
                                error_hints[hint] += 1
                                error_causes[cause] += 1
            if python_calls:
                if len(python_calls) > 1:
                    ambiguous_python_parts += 1
                    ambiguous_python_batches += len(python_calls)
                elif part_payloads:
                    python_with_marker += 1
                    if part_conforming:
                        python_conforming += 1
                else:
                    python_without_marker += 1
            if part_error_payloads:
                affected_parts += 1
                completed_python = [c for c in python_calls if c.get("status") == "completed"]
                if len(completed_python) == 1:
                    affected_calls += 1
                elif not python_calls and len(unreal_calls) == 1 and unreal_calls[0].get("status") == "completed":
                    affected_calls += 1
                else:
                    ambiguous_error_parts += 1
    return {
        "python_batches_observed": observed_python,
        "observed_nested_mcp_calls": observed_nested,
        "payloads_total": payloads,
        "conforming_payloads": conforming,
        "nonconforming_payloads": nonconforming,
        "rejection_reasons": dict(rejection_reasons.most_common()),
        "rejected_count_fields": dict(rejected_fields.most_common()),
        "malformed_candidates": malformed,
        "unsupported_errors_shapes": unsupported_error_shapes,
        "empty_counts_payloads": empty_counts,
        "python_batches_with_marker_payload": python_with_marker,
        "python_batches_with_conforming_marker": python_conforming,
        "python_batches_without_marker_payload": python_without_marker,
        "python_batches_ambiguous_marker_attribution": ambiguous_python_batches,
        "python_parts_ambiguous_marker_attribution": ambiguous_python_parts,
        "python_batches_partition": {
            "observed": observed_python,
            "with_marker_payload": python_with_marker,
            "without_marker_payload": python_without_marker,
            "ambiguous": ambiguous_python_batches,
            "sums_to_observed": observed_python == (
                python_with_marker + python_without_marker + ambiguous_python_batches),
        },
        "internal_errors": {
            "entries": error_entries,
            "affected_marker_payloads": with_error_payloads,
            "affected_tool_parts": affected_parts,
            "affected_observed_calls": affected_calls,
            "observed_nested_mcp_calls": observed_nested,
            "observed_python_batches": observed_python,
            "ambiguous_attribution_parts": ambiguous_error_parts,
            "entries_by_marker_conformity": {
                "conforming_marker": errors_conforming,
                "nonconforming_marker": errors_nonconforming,
            },
            "by_operation_hint": dict(error_hints.most_common()),
            "cause_categories": dict(error_causes.most_common()),
            "limitations": [
                "Internal errors are self-reported structured errors fields inside UE_AUDIT_V1 markers, not observed call failures or root-cause counts.",
                "A marker with N error entries affects one self-reported payload; affected observed calls are attributed only when a tool part has exactly one completed nested call (or one completed execute_python call).",
                "Arbitrary text containing 'error', schema examples and unrelated JSON error maps are not counted as internal errors.",
                "Counts include errors from nonconforming marker payloads, reported separately by marker conformity; malformed or unsupported error shapes are not guessed.",
            ],
        },
        "runtime_counts": dict(runtime_counts),
        "runtime_records": runtime_records,
    }


def failure_diagnostics(data):
    """Diagnose explicit errors, separating direct tool parts and nested MCP.

    Treat these as overlapping telemetry layers, not a sum of unique attempts.
    Neither raw errors nor arguments are retained in the output.
    """
    sources = {"direct": collections.Counter(), "nested_mcp": collections.Counter()}
    causes = {"direct": collections.Counter(), "nested_mcp": collections.Counter()}
    attempts = {"direct": 0, "nested_mcp": 0}
    failed_inputs = set()
    retries = collections.Counter()
    missing_metadata = 0
    messages = data.get("messages") if isinstance(data, dict) else None
    for msg in messages if isinstance(messages, list) else []:
        if not isinstance(msg, dict) or msg.get("type") != "assistant":
            continue
        content = msg.get("content")
        for part in content if isinstance(content, list) else []:
            if not isinstance(part, dict) or part.get("type") != "tool":
                continue
            state = part.get("state")
            if not isinstance(state, dict):
                state = {}
            name = str(part.get("name", "?"))[:128]
            attempts["direct"] += 1
            err = _recorded_error(part)
            if err is not None:
                sources["direct"][name] += 1
                causes["direct"][_classify_failure(err)] += 1
            meta = state.get("metadata")
            meta = meta if isinstance(meta, dict) else {}
            nested = meta.get("toolCalls")
            if name == "execute" and not isinstance(nested, list):
                missing_metadata += 1
            fallback_text = _part_text(state)
            for call in nested if isinstance(nested, list) else []:
                if not isinstance(call, dict):
                    continue
                if not str(call.get("tool", "")).startswith("unreal-mcp."):
                    continue
                attempts["nested_mcp"] += 1
                inp = call.get("input")
                inp = inp if isinstance(inp, dict) else {}
                op = str(inp.get("tool_name") or call.get("tool") or "?")[:128]
                fingerprint = _call_fingerprint(call)
                if fingerprint in failed_inputs:
                    retries[op] += 1
                    failed_inputs.remove(fingerprint)
                if call.get("status") == "error":
                    failed_inputs.add(fingerprint)
                    sources["nested_mcp"][op] += 1
                    detail = call.get("error") or call.get("message") or fallback_text
                    causes["nested_mcp"][_classify_failure(detail)] += 1
    internal = marker_diagnostics(data)["internal_errors"]
    return {
        "attempts": attempts,
        "failure_counts": {k: sum(v.values()) for k, v in sources.items()},
        "failures_by_operation": {k: dict(v.most_common()) for k, v in sources.items()},
        "failure_cause_categories": {k: dict(v.most_common()) for k, v in causes.items()},
        "identical_request_retry_candidates": dict(retries.most_common()),
        "missing_nested_metadata": missing_metadata,
        "internal_errors": internal,
        "limitations": [
            "Direct tool parts and nested Unreal MCP overlap; never add as unique invocations.",
            "A parent error can contain nested errors; counts are not root-cause counts.",
            "Nested error signatures can come from parent tool text when per-call error detail is absent; multi-call batches may share that text.",
            "Semantic errors in nominally successful responses are detected only when executed tool output contains a structured UE_AUDIT_V1 marker errors field; arbitrary text is not parsed.",
            "Classification is heuristic and requires manual verification of anonymized examples.",
            "Editor Python internal await call_tool calls are not directly observed; marker errors are self-reported.",
            "Identical failed requests can be legitimate probes or recoveries.",
            "Error messages and private script arguments are intentionally excluded.",
            "Marker errors and explicit nested errors are distinct overlapping layers; never add them as unique failures.",
        ],
    }


def audit(data):
    groups = {}
    seen = set()
    failed = set()
    static_seen = set()
    timeline = []
    marker_diag = marker_diagnostics(data)
    runtime = collections.Counter(marker_diag["runtime_counts"])
    runtime_records = marker_diag["runtime_records"]
    batch_sizes = []
    seen_references = set()
    reference_reads = collections.Counter()
    repeated_reference_reads = 0
    messages = data.get("messages") if isinstance(data, dict) else None
    for msg in messages if isinstance(messages, list) else []:
        if not isinstance(msg, dict) or msg.get("type") != "assistant":
            continue
        model = msg.get("model", {})
        key = "/".join(model.get(k, "?") for k in ("providerID", "id", "variant"))
        if key not in groups:
            groups[key] = dict(messages=0, cost=0, tokens=collections.Counter(),
                               tools=collections.Counter(), mcp=collections.Counter(),
                               errors=collections.Counter(), response_bytes=collections.Counter(), content_bytes=collections.Counter(), retries=0,
                               categories=collections.Counter(), static_repeated=collections.Counter(), python_parsed=0, python_batches=0, python_call_sites=0, python_unparsed=0,
                               repeated_reads=0, generation_calls=0, validation_call_sites=0,
                               graph_edit_calls=0, missing_nested_metadata=0, failed_contract_probes=0,
                               reference_reads=collections.Counter(), shell_nonzero_exits=0,
                               shell_nonzero_exit_candidates=0,
                               intervals=[], tool_intervals=[])
        g = groups[key]
        g["messages"] += 1
        g["cost"] += msg.get("cost") or 0
        t = msg.get("tokens") or {}
        for k in ("input", "output", "reasoning"):
            g["tokens"][k] += t.get(k, 0)
        for k in ("read", "write"):
            g["tokens"]["cache_" + k] += (t.get("cache") or {}).get(k, 0)
        tm = msg.get("time", {})
        if "created" in tm and "completed" in tm:
            g["intervals"].append((tm["created"], tm["completed"]))
        content = msg.get("content")
        for part in content if isinstance(content, list) else []:
            if not isinstance(part, dict) or part.get("type") != "tool":
                continue
            name = part.get("name", "?")
            s = part.get("state")
            if not isinstance(s, dict):
                s = {}
            # Direct OpenCode file reads: count only completed reads of named reference files.
            direct_input = s.get("input") or part.get("input") or {}
            ref_key, first_page = observed_reference(name, direct_input)
            if s.get("status") == "completed" and ref_key and first_page:
                repeated_reference_reads += ref_key in seen_references
                seen_references.add(ref_key)
                reference_reads[ref_key] += 1
                g["reference_reads"][ref_key] += 1
            g["tools"][name] += 1
            g["response_bytes"][name] += size(s.get("content", []))
            for item in s.get("content", []):
                kind = "image" if item.get("mime", "").startswith("image/") else item.get("type", "other")
                g["content_bytes"][kind] += size(item)
            if str(name).lower() in ("shell", "bash", "powershell", "pwsh"):
                code, source = _shell_exit(s)
                if code is not None and code != 0:
                    g["shell_nonzero_exits"] += 1
                    if source == "text":
                        g["shell_nonzero_exit_candidates"] += 1
            if s.get("status") == "error":
                g["errors"][name] += 1
            tm = part.get("time", {})
            if "ran" in tm and "completed" in tm:
                g["tool_intervals"].append((tm["ran"], tm["completed"]))
            meta = s.get("metadata")
            meta = meta if isinstance(meta, dict) else {}
            nested = meta.get("toolCalls")
            if name == "execute" and not isinstance(nested, list):
                g["missing_nested_metadata"] += 1
            nested = nested if isinstance(nested, list) else []
            unreal_calls = [call for call in nested if isinstance(call, dict) and str(call.get("tool", "")).startswith("unreal-mcp.")]
            if unreal_calls:
                batch_sizes.append(len(unreal_calls))
            for call in nested:
                if not isinstance(call, dict) or not str(call.get("tool", "")).startswith("unreal-mcp."):
                    continue
                inp = call.get("input")
                inp = inp if isinstance(inp, dict) else {}
                args = inp.get("arguments") if isinstance(inp.get("arguments"), dict) else {}
                ref_key, first_page = observed_reference(inp.get("tool_name", ""), args)
                if call.get("status") == "completed" and ref_key and first_page:
                    repeated_reference_reads += ref_key in seen_references
                    seen_references.add(ref_key)
                    reference_reads[ref_key] += 1
                    g["reference_reads"][ref_key] += 1
                op = inp.get("tool_name") or call["tool"]
                args = inp.get("arguments") if isinstance(inp.get("arguments"), dict) else {}
                g["mcp"][op] += 1
                fingerprint = _call_fingerprint(call)
                if fingerprint in failed:
                    g["retries"] += 1
                    failed.discard(fingerprint)
                if call.get("status") == "error":
                    failed.add(fingerprint)
                if call.get("status") == "error":
                    g["errors"]["mcp:" + op] += 1
                low = op.lower()
                cat = category(op)
                g["categories"][cat] += 1
                if call.get("status") == "error" and cat in ("discovery", "inspection"):
                    g["failed_contract_probes"] += 1
                timeline.append({"offset_seconds": (tm.get("ran", msg.get("time", {}).get("created", 0)) - data.get("info", {}).get("time", {}).get("created", 0)) / 1000, "category": cat, "operation": op, "status": call.get("status", "unknown")})
                if low in ("getnativenodeschema", "get_symbol", "getsymbol") and inp and call.get("status") == "completed":
                    if fingerprint in static_seen:
                        g["static_repeated"][op] += 1
                    static_seen.add(fingerprint)
                if re.search(r"generate|regenerate|executegraph", low):
                    g["generation_calls"] += 1
                if re.search(r"addgraphnode|addnode|addsubgraphnode|connectnodepins|disconnectnodepins|removegraphnode|setgraph|setnode|updatenode|creategraph", low):
                    g["graph_edit_calls"] += 1
                # Conservative: only known read prefixes; invalidate on any other call.
                if re.match(r"^(get|list|search|grep|inspect|is)", low):
                    digest = hashlib.sha256(json.dumps(inp, sort_keys=True).encode()).digest()
                    if digest in seen:
                        g["repeated_reads"] += 1
                    seen.add(digest)
                else:
                    seen.clear()
                if low == "execute_python":
                    g["python_batches"] += 1
                    source = python_source(args)
                    try:
                        tree = ast.parse(source)
                    except (SyntaxError, TypeError, ValueError):
                        g["python_unparsed"] += 1
                        continue
                    g["python_parsed"] += 1
                    for node in ast.walk(tree):
                        if isinstance(node, ast.Call):
                            fn = node.func
                            if isinstance(fn, ast.Attribute):
                                g["python_call_sites"] += 1
                                if re.search(r"generate|regenerate", fn.attr, re.I):
                                    g["generation_calls"] += 1
                            label = getattr(fn, "id", getattr(fn, "attr", ""))
                            if re.match(r"^(audit_|validate_|test_pie_|save_validated_)", label):
                                g["validation_call_sites"] += 1
    for g in groups.values():
        g["assistant_seconds"] = union_seconds(g.pop("intervals"))
        g["tool_seconds"] = union_seconds(g.pop("tool_intervals"))
        g["mcp_total"] = sum(g["mcp"].values())
        t = g["tokens"]
        denominator = t["input"] + t["cache_read"]
        g["cache_read_fraction"] = t["cache_read"] / denominator if denominator else None
    categories = collections.Counter()
    static_repeated = collections.Counter()
    for g in groups.values():
        categories.update(g["categories"])
        static_repeated.update(g["static_repeated"])
    marker_summary = {k: v for k, v in marker_diag.items()
                      if k not in ("runtime_counts", "runtime_records", "internal_errors")}
    return {"failure_diagnostics": failure_diagnostics(data), "optimization": {"categories": categories, "static_schema_repeat_candidates": static_repeated,
            "failed_contract_probes": sum(g["failed_contract_probes"] for g in groups.values()),
            "mcp_batch_sizes": batch_sizes, "runtime_counts": runtime, "runtime_records": runtime_records,
            "runtime_marker_diagnostics": marker_summary,
            "shell_nonzero_exits": sum(g["shell_nonzero_exits"] for g in groups.values()),
            "shell_nonzero_exit_candidates": sum(g["shell_nonzero_exit_candidates"] for g in groups.values()),
            "python_parsed": sum(g["python_parsed"] for g in groups.values()),
            "python_unparsed": sum(g["python_unparsed"] for g in groups.values()),
            "reference_reads": {
                "distinct": len(reference_reads),
                "total": sum(reference_reads.values()),
                "repeated": repeated_reference_reads,
                "by_skill": {skill: dict(sorted((path.split("/")[-1], count)
                    for path, count in reference_reads.items()
                    if path.startswith(skill + "/")))
                    for skill in sorted({p.split("/")[0] for p in reference_reads})},
            }},
        "timeline": timeline, "models": groups, "session_totals": {
        k: data.get("info", {}).get(k) for k in ("cost", "tokens", "outcome")},
        "limitations": [
            "Nested MCP counts use recorded metadata, not JavaScript source estimates.",
            "Python call sites are static counts, not executed operations; loops and branches differ.",
            "Generation counts combine named MCP calls and Python call sites; not completed cycles.",
            "Repeated reads are candidates only; any other MCP call invalidates the read cache.",
            "Response bytes are serialized content, including images, not model input tokens.",
            "Timing uses unions of recorded intervals; assistant time is not pure inference.",
            "Explicit errors count error statuses only. Structured internal errors are self-reported UE_AUDIT_V1 marker errors fields in executed tool results; they are a distinct overlapping layer, not observed call failures or roots, and arbitrary text containing 'error' or schema/JSON error maps are not counted. Completed shell parts with non-zero exit codes are counted separately, preferring integer metadata.exit; the text-only candidate subset uses a terminal Exit code footer and may contain false positives. Non-zero exits are not necessarily failures (e.g. search with no match). Historical text-only counts are not directly comparable.",
            "No per-plan-stage attribution without explicit stage markers.",
            "Timeline timestamps are parent tool timestamps, not individual MCP durations.",
            "Static schema repeats assume unchanged engine/plugin registry; runtime counts are self-reported markers validated from executed tool results, including JSON-embedded markers; identified batches deduplicate by batch_id, legacy markers without batch_id deduplicate by payload equality within one tool response so identical distinct legacy batches are indistinguishable, and cumulative re-emission can overcount.",
            "Runtime marker validation rejects nonconforming counts (unknown fields, non-object counts, invalid non-negative integer values) with reasons; rejected self-reported counts are excluded from runtime_counts while structured marker errors remain reported separately. Malformed marker candidates are counted conservatively and are not runtime events.",
            "python_batches_ambiguous_marker_attribution counts Python batches in parts with multiple execute_python calls (formerly it counted such parts; use python_parts_ambiguous_marker_attribution for the part count). The batch partition is with + without + ambiguous = observed.",
            "Read-only file/search/documentation tool results are not treated as runtime evidence; marker-shaped text inside executed tool output is still trusted as self-reported, and JSON decoding is depth-bounded.",
            "Reference counts include only explicit completed direct/MCP file reads with identifiable skill-relative paths, not implied reads or page continuations.",
            "The export does not reliably establish task triggers; no mandatory-reference compliance or missing-required-reference rate is inferred."
        ]}


def markdown(report):
    opt = report["optimization"]
    diag = report["failure_diagnostics"]
    lines = ["# Unreal MCP optimization audit", "", "## Session-wide optimization", "", *[f"- {k}: {v}" for k, v in opt["categories"].most_common()], "", f"- Failed contract probes (error status on discovery/inspection): {opt['failed_contract_probes']}", f"- Static schema repeat candidates: {sum(opt['static_schema_repeat_candidates'].values())}", f"- Completed shell parts with non-zero exit code (metadata or text heuristic): {opt['shell_nonzero_exits']} (text-only candidates: {opt['shell_nonzero_exit_candidates']})", f"- Python parsed / unparsed: {opt['python_parsed']} / {opt['python_unparsed']}", f"- Instrumented runtime records: {opt['runtime_records']}", f"- Observed distinct references: {opt['reference_reads']['distinct']}", f"- Repeated reference reads: {opt['reference_reads']['repeated']}", "", "## Model breakdown (diagnostic only)", "", "| Model | Messages | MCP | Python batches | Graph edits | Repeated reads | Retries | Tool seconds | Cost USD |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for model, g in report["models"].items():
        lines.append(f"| {model} | {g['messages']} | {g['mcp_total']} | {g['python_batches']} | {g['graph_edit_calls']} | {g['repeated_reads']} | {g['retries']} | {g['tool_seconds']:.2f} | {g['cost']:.6f} |")
    lines.extend(["", "## Explicit recorded tool failures (overlapping layers)", "",
                  f"- Direct tool parts: {diag['attempts']['direct']} attempts; {diag['failure_counts']['direct']} explicit errors",
                  f"- Nested Unreal MCP: {diag['attempts']['nested_mcp']} attempts; {diag['failure_counts']['nested_mcp']} explicit errors",
                  "- Do not add these layers or interpret unclassified errors as successful calls.", ""])
    for layer, ops in diag["failures_by_operation"].items():
        if ops:
            lines.append(f"- {layer} failures: " + ", ".join(f"{name} ({n})" for name, n in list(ops.items())[:12]))
    internal = diag.get("internal_errors", {})
    marker = opt.get("runtime_marker_diagnostics", {})
    if marker:
        lines.extend(["", "## Runtime marker validation (self-reported, not observed calls)", "",
                      f"- Observed nested MCP calls / Python batches: {marker['observed_nested_mcp_calls']} / {marker['python_batches_observed']}",
                      f"- Marker payloads: {marker['payloads_total']} (conforming {marker['conforming_payloads']}, nonconforming {marker['nonconforming_payloads']})",
                      f"- Python batches with payload / conforming / without payload: {marker['python_batches_with_marker_payload']} / {marker['python_batches_with_conforming_marker']} / {marker['python_batches_without_marker_payload']} (ambiguous batches: {marker['python_batches_ambiguous_marker_attribution']} in {marker.get('python_parts_ambiguous_marker_attribution', 0)} parts; partition sums to observed: {marker.get('python_batches_partition', {}).get('sums_to_observed')})",
                      f"- Malformed marker candidates / unsupported errors shapes / empty accepted counts: {marker['malformed_candidates']} / {marker['unsupported_errors_shapes']} / {marker['empty_counts_payloads']}"])
        if marker["rejection_reasons"]:
            lines.append("- Rejection reasons: " + ", ".join(f"{k} ({v})" for k, v in marker["rejection_reasons"].items()))
        if marker["rejected_count_fields"]:
            lines.append("- Rejected count fields: " + ", ".join(f"{k} ({v})" for k, v in marker["rejected_count_fields"].items()))
    if internal:
        lines.extend(["", "## Structured internal errors self-reported in markers (distinct from explicit errors)", "",
                      f"- Error entries / affected marker payloads: {internal['entries']} / {internal['affected_marker_payloads']}",
                      f"- Affected completed observed calls / tool parts: {internal['affected_observed_calls']} / {internal['affected_tool_parts']} (observed nested MCP calls: {internal['observed_nested_mcp_calls']}; ambiguous parts: {internal['ambiguous_attribution_parts']})",
                      f"- Entries by marker conformity: {internal['entries_by_marker_conformity']}"])
        if internal["by_operation_hint"]:
            lines.append("- Entries by operation hint: " + ", ".join(f"{k} ({v})" for k, v in list(internal["by_operation_hint"].items())[:12]))
        if internal["cause_categories"]:
            lines.append("- Entries by cause category: " + ", ".join(f"{k} ({v})" for k, v in internal["cause_categories"].items()))
    lines.extend(["", "## References explicitly read (observed only)", ""])
    for skill, refs in opt["reference_reads"]["by_skill"].items():
        lines.append(f"- {skill}: " + ", ".join(f"{name} ({count})" for name, count in refs.items()))
    if not opt["reference_reads"]["by_skill"]:
        lines.append("- No identifiable completed reference reads recorded")
    lines.extend(["", "## Details", ""])
    for model, g in report["models"].items():
        lines.extend([f"### {model}", "", f"- Text response bytes: {g['content_bytes'].get('text', 0)}", f"- Image response bytes: {g['content_bytes'].get('image', 0)}", f"- Shell non-zero exit codes (metadata or text heuristic): {g['shell_nonzero_exits']} (text-only candidates: {g['shell_nonzero_exit_candidates']})", f"- Generation call candidates: {g['generation_calls']}", f"- Validation call sites: {g['validation_call_sites']}", f"- Missing nested metadata: {g['missing_nested_metadata']}", ""])
    lines.extend(["## Timeline (consecutive operation categories)", ""])
    for cat, entries in __import__("itertools").groupby(report["timeline"], key=lambda e: e["category"]):
        events = list(entries)
        lines.append(f"- {events[0]['offset_seconds']:.1f}s: {cat}, {len(events)} calls")
    lines.extend(["## Limitations", ""] + ["- " + x for x in report["limitations"]])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    args = parser.parse_args()
    with args.session.open(encoding="utf-8-sig") as f:
        report = audit(json.load(f))
    result = markdown(report) if args.format == "markdown" else json.dumps(report, indent=2, ensure_ascii=False)
    if args.output:
        args.output.write_text(result + "\n", encoding="utf-8")
    else:
        print(result)


if __name__ == "__main__":
    main()

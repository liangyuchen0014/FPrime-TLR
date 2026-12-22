#!/usr/bin/env python3
"""
Stage 1 Automated Static Extraction & Candidate Evidence Packaging (Zero-LLM)
for FPrime-TLR (Plan C without CFDP: 20 Svc/ components, nasa/fprime v4.4.2).

Outputs under <dataset_dir>:
  - requirements.jsonl
  - design_fpp.jsonl
  - code_files/
  - code_functions.jsonl
  - metadata.json
  - stage1_artifacts/stage1_evidence.jsonl
  - stage1_artifacts/review_cards/<Component>.md
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import shutil
import sys
from collections import defaultdict, deque
from typing import Any

import tree_sitter_cpp as tscpp
from rank_bm25 import BM25Okapi
from tree_sitter import Language, Node, Parser

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import audit_fprime_quality as aq  # noqa: E402

CPP_LANGUAGE = Language(tscpp.language())
PARSER = Parser(CPP_LANGUAGE)

# Locked 20-component whitelist: Plan C without CFDP
PLAN_C_NO_CFDP_COMPONENTS: list[str] = [
    "ActiveTextLogger",
    "BufferLogger",
    "BufferManager",
    "CmdDispatcher",
    "CmdSequencer",
    "ComAggregator",
    "ComLogger",
    "ComLoggerDp",
    "ComQueue",
    "DpCatalog",
    "DpWriter",
    "EventManager",
    "FileDownlink",
    "FileUplink",
    "FileWorker",
    "FrameAccumulator",
    "Health",
    "PrmDb",
    "TlmChan",
    "TlmPacketizer",
]

TABLE1_ORIGINALS = {
    "BufferManager",
    "CmdDispatcher",
    "CmdSequencer",
    "ComQueue",
    "DpWriter",
    "EventManager",
    "FileDownlink",
    "FileUplink",
    "FrameAccumulator",
    "Health",
    "PrmDb",
    "TlmChan",
    "TlmPacketizer",
}

SPECIAL_PORT_PREFIXES = (
    "command recv port",
    "command reg port",
    "command resp port",
    "event port",
    "text event port",
    "time get port",
    "telemetry port",
    "param get port",
    "param set port",
    "product get port",
    "product send port",
    "product recv port",
    "product request port",
)


def is_excluded_rel(rel_parts: tuple[str, ...]) -> bool:
    for part in rel_parts:
        if part.lower() in {"test", "tests", "ut", "docs", "doc", "config", "top", "ref", "cmake", "os"}:
            return True
    return False


# ---------------------------------------------------------------------------
# 1. FPP / FPPI & Imported Interface Parser
# ---------------------------------------------------------------------------

def _collect_signature(lines: list[str], start_idx: int, max_lines: int = 12) -> str:
    """Collect a compact declaration signature (handling FPP line continuations and parens)."""
    buf: list[str] = []
    open_parens = 0
    for i in range(start_idx, min(len(lines), start_idx + max_lines)):
        raw = lines[i].strip()
        if not raw:
            break
        # Strip trailing @< inline doc comments for clean signature
        cleaned = re.sub(r"@<.*$", "", raw).strip()
        buf.append(cleaned)
        open_parens += cleaned.count("(") - cleaned.count(")")
        if open_parens <= 0 and not cleaned.endswith("\\") and not cleaned.endswith(","):
            break
    sig = " ".join(s.rstrip("\\").strip() for s in buf)
    sig = re.sub(r"\s+", " ", sig).strip()
    # Trim trailing opening brace
    if sig.endswith("{"):
        sig = sig[:-1].strip()
    return sig


def parse_single_fpp_file(
    fpp_path: pathlib.Path,
    repo_root: pathlib.Path,
    component: str,
    inherited_from: str | None = None,
) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    """
    Parse one .fpp/.fppi file.
    Returns (elements, include_paths, imported_interfaces).
    """
    lines = fpp_path.read_text(encoding="utf-8", errors="replace").splitlines()
    rel_src = str(fpp_path.relative_to(repo_root))

    elements: list[dict[str, Any]] = []
    includes: list[str] = []
    imports: list[str] = []

    doc_buf: list[str] = []
    in_state_machine: str | None = None
    sm_brace_depth = 0
    brace_depth = 0

    for idx, raw_line in enumerate(lines):
        stripped = raw_line.strip()
        ln = idx + 1

        # Track leading FPP doc comments (@ ...)
        if stripped.startswith("@") and not stripped.startswith("@<"):
            doc_buf.append(stripped[1:].strip())
            continue

        # Blank or hash comment
        if not stripped or stripped.startswith("#"):
            if stripped.startswith("#"):
                doc_buf.clear()
            continue

        # Handle include "..."
        m_inc = re.match(r'^include\s+"([^"]+)"', stripped)
        if m_inc:
            includes.append(m_inc.group(1))
            doc_buf.clear()
            continue

        # Handle import Svc.Interface
        m_imp = re.match(r"^import\s+([A-Za-z0-9_.]+)", stripped)
        if m_imp:
            imports.append(m_imp.group(1))
            doc_buf.clear()
            continue

        docstring = " ".join(doc_buf).strip()
        matched_elem: dict[str, Any] | None = None

        # Component declaration
        m_comp = re.match(r"^(active|passive|queued)\s+component\s+(\w+)", stripped)
        if m_comp and inherited_from is None:
            matched_elem = {
                "element_kind": "component",
                "name": m_comp.group(2),
                "qualifier": m_comp.group(1),
                "is_special_port": False,
            }

        # State machine block start
        if matched_elem is None:
            m_sm = re.match(r"^state\s+machine\s+(\w+)", stripped)
            if m_sm:
                in_state_machine = m_sm.group(1)
                sm_brace_depth = brace_depth + stripped.count("{") - stripped.count("}")
                matched_elem = {
                    "element_kind": "state_machine",
                    "name": m_sm.group(1),
                    "qualifier": None,
                    "is_special_port": False,
                }

        # Inside state machine: action / guard / signal
        if matched_elem is None and in_state_machine is not None:
            m_sm_item = re.match(r"^(action|guard|signal)\s+(\w+)", stripped)
            if m_sm_item:
                kind_map = {"action": "sm_action", "guard": "sm_guard", "signal": "sm_signal"}
                matched_elem = {
                    "element_kind": kind_map[m_sm_item.group(1)],
                    "name": m_sm_item.group(2),
                    "qualifier": in_state_machine,
                    "is_special_port": False,
                }

        # Special ports (command recv/reg/resp, event, telemetry, time, param get/set, product)
        if matched_elem is None:
            for sp in SPECIAL_PORT_PREFIXES:
                m_sp = re.match(rf"^{re.escape(sp)}\s+(\w+)", stripped)
                if m_sp:
                    matched_elem = {
                        "element_kind": "special_port",
                        "name": m_sp.group(1),
                        "qualifier": sp,
                        "is_special_port": True,
                    }
                    break

        # General input / output / internal ports
        if matched_elem is None:
            m_in = re.match(r"^(?:(async|sync|guarded)\s+)?input\s+port\s+(\w+)", stripped)
            if m_in:
                matched_elem = {
                    "element_kind": "input_port",
                    "name": m_in.group(2),
                    "qualifier": m_in.group(1) or "sync",
                    "is_special_port": False,
                }
        if matched_elem is None:
            m_out = re.match(r"^output\s+port\s+(\w+)", stripped)
            if m_out:
                matched_elem = {
                    "element_kind": "output_port",
                    "name": m_out.group(1),
                    "qualifier": None,
                    "is_special_port": False,
                }
        if matched_elem is None:
            m_int = re.match(r"^internal\s+port\s+(\w+)", stripped)
            if m_int:
                matched_elem = {
                    "element_kind": "internal_port",
                    "name": m_int.group(1),
                    "qualifier": None,
                    "is_special_port": False,
                }
        if matched_elem is None and inherited_from is None:
            m_pt = re.match(r"^port\s+(\w+)", stripped)
            if m_pt:
                matched_elem = {
                    "element_kind": "port_type",
                    "name": m_pt.group(1),
                    "qualifier": None,
                    "is_special_port": False,
                }

        # Command / Event / Telemetry / Param
        if matched_elem is None:
            m_cmd = re.match(r"^(?:(async|sync|guarded)\s+)?command\s+(\w+)", stripped)
            if m_cmd:
                matched_elem = {
                    "element_kind": "command",
                    "name": m_cmd.group(2),
                    "qualifier": m_cmd.group(1) or "sync",
                    "is_special_port": False,
                }
        if matched_elem is None:
            m_evt = re.match(r"^event\s+(\w+)", stripped)
            if m_evt:
                matched_elem = {
                    "element_kind": "event",
                    "name": m_evt.group(1),
                    "qualifier": None,
                    "is_special_port": False,
                }
        if matched_elem is None:
            m_tlm = re.match(r"^telemetry\s+(\w+)", stripped)
            if m_tlm:
                matched_elem = {
                    "element_kind": "telemetry",
                    "name": m_tlm.group(1),
                    "qualifier": None,
                    "is_special_port": False,
                }
        if matched_elem is None:
            m_prm = re.match(r"^param\s+(\w+)\s*:", stripped)
            if m_prm:
                matched_elem = {
                    "element_kind": "param",
                    "name": m_prm.group(1),
                    "qualifier": None,
                    "is_special_port": False,
                }

        if matched_elem is not None:
            sig = _collect_signature(lines, idx)
            # Extract severity for events if present
            if matched_elem["element_kind"] == "event":
                m_sev = re.search(r"\bseverity\s+(warning\s+high|warning\s+low|activity\s+high|activity\s+low|command|diagnostic|fatal)\b", sig, re.I)
                if m_sev:
                    matched_elem["qualifier"] = re.sub(r"\s+", "_", m_sev.group(1).upper())

            design_id = f"Svc/{component}::{matched_elem['element_kind']}::{matched_elem['name']}"
            elements.append(
                {
                    "design_id": design_id,
                    "component": f"Svc/{component}",
                    "source_file": rel_src,
                    "start_line": ln,
                    "element_kind": matched_elem["element_kind"],
                    "name": matched_elem["name"],
                    "qualifier": matched_elem["qualifier"],
                    "signature": sig,
                    "docstring": docstring,
                    "is_special_port": matched_elem["is_special_port"],
                    "inherited_from": inherited_from,
                }
            )
            doc_buf.clear()
        else:
            # Reset doc buffer if a non-doc statement didn't match
            if not stripped.startswith(("severity", "format", "opcode", "id ", "throttle", "update", "low ", "high ")):
                doc_buf.clear()

        # Update brace depth
        brace_depth += stripped.count("{") - stripped.count("}")
        if in_state_machine is not None and brace_depth < sm_brace_depth:
            in_state_machine = None

    return elements, includes, imports


def extract_component_fpp(comp_dir: pathlib.Path, repo_root: pathlib.Path, component: str) -> list[dict[str, Any]]:
    fpp_files = sorted(
        f
        for f in comp_dir.rglob("*.fpp")
        if not is_excluded_rel(f.relative_to(comp_dir).parts)
    )
    visited: set[pathlib.Path] = set()
    all_elements: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    imported_ifaces: list[str] = []

    def process_file(fp: pathlib.Path, inherited_from: str | None = None) -> None:
        resolved = fp.resolve()
        if resolved in visited or not fp.is_file():
            return
        visited.add(resolved)
        elems, includes, imports = parse_single_fpp_file(fp, repo_root, component, inherited_from=inherited_from)
        for el in elems:
            if el["design_id"] not in seen_ids:
                seen_ids.add(el["design_id"])
                all_elements.append(el)
        for inc in includes:
            inc_path = fp.parent / inc
            if inc_path.is_file():
                process_file(inc_path, inherited_from=inherited_from)
        for imp in imports:
            if imp not in imported_ifaces:
                imported_ifaces.append(imp)

    for fp in fpp_files:
        process_file(fp)

    # Also catch any standalone .fppi in comp_dir not already included
    for fppi in sorted(
        f
        for f in comp_dir.rglob("*.fppi")
        if not is_excluded_rel(f.relative_to(comp_dir).parts)
    ):
        process_file(fppi)

    # Resolve imported Svc.<Interface> from Svc/Interfaces/<Interface>.fpp
    for imp in imported_ifaces:
        if imp.startswith("Svc."):
            iface_name = imp.split(".", 1)[1]
            iface_path = repo_root / "Svc" / "Interfaces" / f"{iface_name}.fpp"
            if iface_path.is_file():
                process_file(iface_path, inherited_from=str(iface_path.relative_to(repo_root)))

    return all_elements


# ---------------------------------------------------------------------------
# 2. Tree-sitter C++ Function Graph, Member Variables, and FPP Binding
# ---------------------------------------------------------------------------

def extract_hpp_member_names(comp_dir: pathlib.Path) -> set[str]:
    members: set[str] = set()
    for hpp in sorted(comp_dir.rglob("*.hpp")):
        if is_excluded_rel(hpp.relative_to(comp_dir).parts) or hpp.name.endswith("Ac.hpp"):
            continue
        txt = hpp.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r"\b(m_[A-Za-z0-9_]+)\b", txt):
            members.add(m.group(1))
    return members


def extract_function_signature(func_node: Node, code_bytes: bytes) -> str:
    body = func_node.child_by_field_name("body")
    end_b = body.start_byte if body is not None else func_node.end_byte
    sig = code_bytes[func_node.start_byte : end_b].decode("utf-8", errors="replace")
    # Strip comments inside signature
    sig = re.sub(r"//[^\n]*", "", sig)
    sig = re.sub(r"/\*.*?\*/", "", sig, flags=re.S)
    sig = re.sub(r"\s+", " ", sig).strip()
    return sig


def extract_calls_and_members(
    func_node: Node,
    code_bytes: bytes,
    known_members: set[str],
) -> tuple[list[str], list[str]]:
    """Return (raw_called_names, accessed_member_vars) from AST of a function body."""
    body = func_node.child_by_field_name("body")
    if body is None:
        return [], []

    called_names: list[str] = []
    members_seen: set[str] = set()

    stack = [body]
    while stack:
        n = stack.pop()
        if n.type == "call_expression":
            fn_child = n.child_by_field_name("function")
            if fn_child is not None:
                raw_fn = code_bytes[fn_child.start_byte : fn_child.end_byte].decode("utf-8", errors="replace").strip()
                raw_fn = re.sub(r"\s+", "", raw_fn)
                called_names.append(raw_fn)
        elif n.type in {"field_identifier", "identifier"}:
            tok = code_bytes[n.start_byte : n.end_byte].decode("utf-8", errors="replace")
            if tok.startswith("m_") or tok in known_members:
                members_seen.add(tok)
        stack.extend(n.children)

    return called_names, sorted(members_seen)


def resolve_callees(
    func_record: dict[str, Any],
    raw_calls: list[str],
    comp_funcs: list[dict[str, Any]],
) -> tuple[list[str], list[str]]:
    """
    Resolve raw AST call targets to non-trivial func_ids within the same component.
    Returns (resolved_func_ids, unresolved_call_names).
    """
    by_qname: dict[str, list[str]] = defaultdict(list)
    by_sname: dict[str, list[str]] = defaultdict(list)
    for f in comp_funcs:
        by_qname[f["qualified_name"]].append(f["func_id"])
        by_sname[f["func_name"]].append(f["func_id"])

    self_id = func_record["func_id"]
    self_class = func_record["class_or_ns"].replace("Svc::", "")
    resolved: set[str] = set()
    unresolved: set[str] = set()

    for raw in raw_calls:
        # Normalize this->foo or ptr->foo or obj.foo
        cleaned = raw
        if cleaned.startswith("this->"):
            cleaned = cleaned[6:]
        # Keep tail after -> or .
        if "->" in cleaned:
            tail = cleaned.split("->")[-1]
        elif "." in cleaned:
            tail = cleaned.split(".")[-1]
        else:
            tail = cleaned

        # Strip template args if any
        tail = re.sub(r"<.*>", "", tail)
        if not tail:
            continue

        matched_ids: list[str] = []
        # 1. Exact qualified name match
        if tail in by_qname:
            matched_ids = by_qname[tail]
        # 2. Same class qualified match (e.g., self_class::method)
        elif f"{self_class}::{tail}" in by_qname:
            matched_ids = by_qname[f"{self_class}::{tail}"]
        # 3. Simple method name match within component (avoid generic OS/FW names like open/read/write/close unless called on m_file or this->)
        elif tail in by_sname:
            candidates = by_sname[tail]
            # Disambiguate common method names (open/read/write/close/init/clear/flush) by checking receiver
            generic_names = {"open", "read", "write", "close", "size", "getSize", "clear", "reset", "lock", "unLock", "flush", "init"}
            if tail in generic_names:
                # Only link if called on `this->`, bare call, or a member `m_file` / `m_sequence` / `m_log_file` / `m_warnings`
                if raw.startswith("this->") or ("." not in raw and "->" not in raw) or re.search(r"m_(?:file|sequence|log_file|warnings)\b", raw):
                    matched_ids = candidates
            else:
                matched_ids = candidates

        if matched_ids:
            for mid in matched_ids:
                if mid != self_id:
                    resolved.add(mid)
        else:
            unresolved.add(tail)

    return sorted(resolved), sorted(unresolved)


def bind_fpp_symbols_to_function(
    fn: dict[str, Any],
    source_code: str,
    comp_fpp: list[dict[str, Any]],
) -> tuple[list[str], list[str]]:
    """
    Deterministic F´ code-generation contract binding between FPP symbols and a C++ function.
    Returns (bound_symbol_names, bound_design_ids).
    """
    fname = fn["func_name"]
    bound_names: set[str] = set()
    bound_ids: set[str] = set()

    for el in comp_fpp:
        kind = el["element_kind"]
        name = el["name"]
        did = el["design_id"]
        matched = False

        if kind == "command":
            if fname == f"{name}_cmdHandler":
                matched = True
        elif kind == "input_port":
            if fname in {f"{name}_handler", f"{name}_overflowHook"}:
                matched = True
        elif kind == "internal_port":
            if fname == f"{name}_internalInterfaceHandler":
                matched = True
        elif kind == "output_port":
            if re.search(rf"\b(?:{re.escape(name)}_out|isConnected_{re.escape(name)}_OutputPort)\s*\(", source_code):
                matched = True
        elif kind == "event":
            if re.search(
                rf"\blog_(?:FATAL|WARNING_HI|WARNING_LO|COMMAND|ACTIVITY_HI|ACTIVITY_LO|DIAGNOSTIC)_{re.escape(name)}(?:_ThrottleClear)?\s*\(",
                source_code,
            ):
                matched = True
        elif kind == "telemetry":
            if re.search(rf"\btlmWrite_{re.escape(name)}\s*\(", source_code):
                matched = True
        elif kind == "param":
            if re.search(rf"\bparam(?:Get|Set)_{re.escape(name)}\s*\(", source_code):
                matched = True
        elif kind == "sm_action":
            if fname.endswith(f"_action_{name}"):
                matched = True
        elif kind == "sm_guard":
            if fname.endswith(f"_guard_{name}"):
                matched = True
        elif kind == "sm_signal":
            if re.search(rf"_sendSignal_{re.escape(name)}\s*\(", source_code):
                matched = True

        if matched:
            bound_names.add(name)
            bound_ids.add(did)

    return sorted(bound_names), sorted(bound_ids)


# ---------------------------------------------------------------------------
# 3. Unit Test Evidence Extractor (REQUIREMENT macro & GTest traces)
# ---------------------------------------------------------------------------

def normalize_req_id(raw: str) -> str:
    s = raw.strip().upper()
    s = re.sub(r"^(?:ISF-|FPRIME-|SVC-)", "", s)
    return s


def extract_component_ut_clues(
    comp_dir: pathlib.Path,
    repo_root: pathlib.Path,
    comp_reqs: list[dict[str, Any]],
    comp_fpp: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """
    Scan test/ut/**/*.cpp for:
      1) Explicit REQUIREMENT("...") macro invocations inside test functions
      2) Invoked F´ harness calls (sendCmd_*, invoke_to_*, ASSERT_EVENTS_*, ASSERT_TLM_*)
      3) Test function names for lexical matching when REQUIREMENT macro is absent
    """
    ut_dir = comp_dir / "test"
    req_by_exact: dict[str, str] = {}
    req_by_norm: dict[str, str] = {}
    req_by_num: dict[str, list[str]] = defaultdict(list)
    for r in comp_reqs:
        req_by_exact[r["req_id"].upper()] = r["req_id"]
        req_by_norm[normalize_req_id(r["req_id"])] = r["req_id"]
        src_id = r.get("source_req_id", r["req_id"])
        req_by_exact[src_id.upper()] = r["req_id"]
        req_by_norm[normalize_req_id(src_id)] = r["req_id"]
        m_num = re.search(r"(\d+)$", r["req_id"])
        if m_num:
            req_by_num[str(int(m_num.group(1)))].append(r["req_id"])
    fpp_by_name_lower = defaultdict(list)
    for el in comp_fpp:
        if not el["is_special_port"] and el["element_kind"] != "component":
            fpp_by_name_lower[el["name"].lower()].append(el)

    test_cases: list[dict[str, Any]] = []
    if ut_dir.is_dir():
        for cpp in sorted(ut_dir.rglob("*.cpp")):
            code_bytes = cpp.read_bytes()
            tree = PARSER.parse(code_bytes)
            rel_ut = str(cpp.relative_to(repo_root))

            stack = [tree.root_node]
            while stack:
                node = stack.pop()
                if node.type == "function_definition":
                    body = node.child_by_field_name("body")
                    if body is None:
                        continue
                    qname, sname = aq.extract_function_name(node, code_bytes)
                    # Check if GTest TEST(Suite, Case)
                    header_txt = extract_function_signature(node, code_bytes)
                    m_gtest = re.search(r"TEST(?:_F)?\s*\(\s*(\w+)\s*,\s*(\w+)\s*\)", header_txt)
                    if m_gtest:
                        tname = f"{m_gtest.group(1)}.{m_gtest.group(2)}"
                    else:
                        tname = qname

                    body_txt = code_bytes[body.start_byte : body.end_byte].decode("utf-8", errors="replace")
                    explicit_reqs: list[str] = []
                    for m_req in re.finditer(r'REQUIREMENT\s*\(\s*"([^"]+)"\s*\)', body_txt):
                        rid_raw = m_req.group(1).strip()
                        if rid_raw.upper() in req_by_exact:
                            explicit_reqs.append(req_by_exact[rid_raw.upper()])
                        elif normalize_req_id(rid_raw) in req_by_norm:
                            explicit_reqs.append(req_by_norm[normalize_req_id(rid_raw)])
                        else:
                            # Handle legacy prefix aliases within the same component (e.g., PDB-001 -> PRMDB-001)
                            m_num = re.search(r"-(\d+)$", rid_raw)
                            if m_num:
                                num_key = str(int(m_num.group(1)))
                                if len(req_by_num.get(num_key, [])) == 1:
                                    explicit_reqs.append(req_by_num[num_key][0])

                    # Extract invoked FPP harness symbols in test body
                    invoked_fpp_ids: set[str] = set()
                    invoked_symbols: set[str] = set()
                    patterns = [
                        r"\bsendCmd_(\w+)\s*\(",
                        r"\binvoke_to_(\w+)\s*\(",
                        r"\bASSERT_EVENTS_(\w+?)(?:_SIZE)?\s*\(",
                        r"\bASSERT_TLM_(\w+?)(?:_SIZE)?\s*\(",
                        r"\bASSERT_from_(\w+?)(?:_SIZE)?\s*\(",
                    ]
                    for pat in patterns:
                        for mm in re.finditer(pat, body_txt):
                            sym = mm.group(1)
                            invoked_symbols.add(sym)
                            for el in fpp_by_name_lower.get(sym.lower(), []):
                                invoked_fpp_ids.add(el["design_id"])

                    # Track calls to tester helper methods (e.g., tester.testFoo())
                    called_helpers = sorted(set(re.findall(r"\b(?:tester|this)\s*(?:\.|->)\s*(\w+)\s*\(", body_txt)))

                    test_cases.append(
                        {
                            "test_name": tname,
                            "simple_name": sname,
                            "file": rel_ut,
                            "start_line": node.start_point[0] + 1,
                            "explicit_reqs": sorted(set(explicit_reqs)),
                            "invoked_symbols": sorted(invoked_symbols),
                            "invoked_fpp_ids": sorted(invoked_fpp_ids),
                            "called_helpers": called_helpers,
                        }
                    )
                    continue
                stack.extend(reversed(node.children))

    # Propagate helper-method symbols into caller GTest cases (1 hop)
    helper_map = {tc["simple_name"]: tc for tc in test_cases}
    for tc in test_cases:
        extra_reqs = set(tc["explicit_reqs"])
        extra_fpp = set(tc["invoked_fpp_ids"])
        extra_sym = set(tc["invoked_symbols"])
        for h in tc["called_helpers"]:
            if h in helper_map:
                extra_reqs.update(helper_map[h]["explicit_reqs"])
                extra_fpp.update(helper_map[h]["invoked_fpp_ids"])
                extra_sym.update(helper_map[h]["invoked_symbols"])
        tc["explicit_reqs"] = sorted(extra_reqs)
        tc["invoked_fpp_ids"] = sorted(extra_fpp)
        tc["invoked_symbols"] = sorted(extra_sym)

    # Index by req_id
    req_to_ut: dict[str, dict[str, Any]] = {}
    # Prepare lexical BM25 over test names for components without explicit REQUIREMENT macros
    ut_docs = [aq.tokenize_for_bm25(f"{tc['test_name']} {' '.join(tc['invoked_symbols'])}") for tc in test_cases]
    bm25_ut = BM25Okapi(ut_docs) if ut_docs and any(ut_docs) else None

    for req in comp_reqs:
        rid = req["req_id"]
        explicit_matches = [tc for tc in test_cases if rid in tc["explicit_reqs"]]
        ut_fpp_ids: set[str] = set()
        ut_symbols: set[str] = set()
        for tc in explicit_matches:
            ut_fpp_ids.update(tc["invoked_fpp_ids"])
            ut_symbols.update(tc["invoked_symbols"])

        lexical_ut_matches: list[dict[str, Any]] = []
        if not explicit_matches and bm25_ut is not None:
            q_toks = aq.tokenize_for_bm25(req["raw_text"])
            scores = bm25_ut.get_scores(q_toks)
            ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
            for idx in ranked[:3]:
                if scores[idx] > 0:
                    tc = test_cases[idx]
                    lexical_ut_matches.append(
                        {
                            "test_name": tc["test_name"],
                            "file": tc["file"],
                            "start_line": tc["start_line"],
                            "bm25_score": round(float(scores[idx]), 3),
                            "invoked_fpp_ids": tc["invoked_fpp_ids"],
                        }
                    )

        req_to_ut[rid] = {
            "has_explicit_ut_macro": len(explicit_matches) > 0,
            "explicit_ut_tests": [
                {
                    "test_name": tc["test_name"],
                    "file": tc["file"],
                    "start_line": tc["start_line"],
                    "invoked_fpp_ids": tc["invoked_fpp_ids"],
                }
                for tc in explicit_matches
            ],
            "explicit_ut_fpp_ids": sorted(ut_fpp_ids),
            "lexical_ut_clues": lexical_ut_matches,
        }

    return req_to_ut


# ---------------------------------------------------------------------------
# 4. Candidate Evidence Package & 1-2 Hop Graph Closure
# ---------------------------------------------------------------------------

def build_evidence_for_component(
    comp_reqs: list[dict[str, Any]],
    comp_fpp: list[dict[str, Any]],
    comp_funcs: list[dict[str, Any]],
    ut_clues: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    # Non-special FPP elements for lexical matching
    domain_fpp = [el for el in comp_fpp if not el["is_special_port"] and el["element_kind"] != "component"]
    fpp_by_id = {el["design_id"]: el for el in comp_fpp}

    # Build map: design_id -> bound func_ids
    design_to_funcs: dict[str, list[str]] = defaultdict(list)
    for fn in comp_funcs:
        for did in fn["fpp_bound_design_ids"]:
            design_to_funcs[did].append(fn["func_id"])

    # Build component call graph (undirected/directed) and shared member graph
    func_by_id = {fn["func_id"]: fn for fn in comp_funcs}
    member_to_funcs: dict[str, list[str]] = defaultdict(list)
    for fn in comp_funcs:
        for mv in fn["member_reads_writes"]:
            member_to_funcs[mv].append(fn["func_id"])

    # BM25 index over domain FPP elements
    fpp_docs = [
        aq.tokenize_for_bm25(f"{el['name']} {el['element_kind']} {el['docstring']} {el['signature']}")
        for el in domain_fpp
    ]
    bm25_fpp = BM25Okapi(fpp_docs) if fpp_docs and any(fpp_docs) else None

    # BM25 index over component functions (fallback anchor when FPP matches yield no bound funcs)
    fn_docs = [
        aq.tokenize_for_bm25(f"{fn['func_name']} {fn['signature']} {' '.join(fn['fpp_bound_symbols'])}")
        for fn in comp_funcs
    ]
    bm25_fn = BM25Okapi(fn_docs) if fn_docs and any(fn_docs) else None

    evidence_list: list[dict[str, Any]] = []

    for req in comp_reqs:
        rid = req["req_id"]
        rtext = req["raw_text"]
        ut_info = ut_clues[rid]

        # A. Collect candidate FPP design anchors
        anchor_fpp: dict[str, dict[str, Any]] = {}

        # A1. From explicit UT REQUIREMENT(...) traces
        for did in ut_info["explicit_ut_fpp_ids"]:
            if did in fpp_by_id:
                anchor_fpp[did] = {
                    "design_id": did,
                    "name": fpp_by_id[did]["name"],
                    "element_kind": fpp_by_id[did]["element_kind"],
                    "source": "ut_explicit_macro",
                }

        # A2. Exact symbol mention in requirement text
        for el in domain_fpp:
            if len(el["name"]) >= 3 and re.search(rf"(?<![A-Za-z0-9_]){re.escape(el['name'])}(?![A-Za-z0-9_])", rtext, re.I):
                if el["design_id"] not in anchor_fpp:
                    anchor_fpp[el["design_id"]] = {
                        "design_id": el["design_id"],
                        "name": el["name"],
                        "element_kind": el["element_kind"],
                        "source": "req_exact_symbol_mention",
                    }

        # A3. Top-3 FPP elements by lexical BM25 on requirement text + rationale
        if bm25_fpp is not None:
            q_toks = aq.tokenize_for_bm25(f"{rtext} {req['rationale']}")
            scores = bm25_fpp.get_scores(q_toks)
            ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
            for idx in ranked[:3]:
                if scores[idx] > 0:
                    el = domain_fpp[idx]
                    if el["design_id"] not in anchor_fpp:
                        anchor_fpp[el["design_id"]] = {
                            "design_id": el["design_id"],
                            "name": el["name"],
                            "element_kind": el["element_kind"],
                            "source": "fpp_lexical_top3",
                            "bm25_score": round(float(scores[idx]), 3),
                        }

        # B. Deterministic FPP -> C++ anchor functions
        seed_funcs: dict[str, list[str]] = defaultdict(list)
        for did, info in anchor_fpp.items():
            for fid in design_to_funcs.get(did, []):
                seed_funcs[fid].append(f"{info['source']}:{info['name']}")

        # Fallback: if no FPP-bound function matched, add top-3 lexical function seeds
        if not seed_funcs and bm25_fn is not None:
            q_toks = aq.tokenize_for_bm25(f"{rtext} {req['rationale']}")
            scores = bm25_fn.get_scores(q_toks)
            ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
            for idx in ranked[:3]:
                if scores[idx] > 0:
                    seed_funcs[comp_funcs[idx]["func_id"]].append("func_lexical_fallback")

        # C. 1-2 Hop Closure Expansion over static call graph + shared member variables
        visited_hop: dict[str, int] = {}
        reasons: dict[str, list[str]] = defaultdict(list)
        q: deque[tuple[str, int]] = deque()

        for fid, rlist in seed_funcs.items():
            visited_hop[fid] = 0
            reasons[fid].extend(rlist)
            q.append((fid, 0))

        while q:
            cur_fid, hop = q.popleft()
            if hop >= 2:
                continue
            cur_fn = func_by_id[cur_fid]
            # Outgoing callees (hop + 1)
            for callee in cur_fn["direct_callees"]:
                if callee in func_by_id:
                    if callee not in visited_hop:
                        visited_hop[callee] = hop + 1
                        q.append((callee, hop + 1))
                    if visited_hop[callee] == hop + 1:
                        reasons[callee].append(f"hop{hop+1}_callee_of:{cur_fn['func_name']}")
            # Incoming callers (hop + 1)
            for caller in cur_fn["direct_callers"]:
                if caller in func_by_id:
                    if caller not in visited_hop:
                        visited_hop[caller] = hop + 1
                        q.append((caller, hop + 1))
                    if visited_hop[caller] == hop + 1:
                        reasons[caller].append(f"hop{hop+1}_caller_of:{cur_fn['func_name']}")
            # 1-hop shared member variable coupling from seed (hop 0 only, to avoid exploding on common members)
            if hop == 0:
                for mv in cur_fn["member_reads_writes"]:
                    peers = member_to_funcs[mv]
                    # Ignore ultra-common members shared by >60% of component functions (like m_setup / m_state) unless small component
                    if len(peers) <= max(6, int(0.6 * len(comp_funcs))):
                        for peer in peers:
                            if peer == cur_fid:
                                continue
                            if peer not in visited_hop:
                                visited_hop[peer] = 1
                                q.append((peer, 1))
                            if visited_hop[peer] == 1:
                                reasons[peer].append(f"shared_member:{mv}")

        candidate_funcs = []
        for fid, hop in sorted(visited_hop.items(), key=lambda kv: (kv[1], kv[0])):
            fn = func_by_id[fid]
            candidate_funcs.append(
                {
                    "func_id": fid,
                    "file_path": fn["file_path"],
                    "start_line": fn["start_line"],
                    "end_line": fn["end_line"],
                    "ncloc": fn["ncloc"],
                    "hop": hop,
                    "evidence_reasons": sorted(set(reasons[fid]))[:6],
                    "fpp_bound_symbols": fn["fpp_bound_symbols"],
                }
            )

        evidence_list.append(
            {
                "req_id": rid,
                "component": req["component"],
                "raw_text": rtext,
                "masked_text": req["masked_text"],
                "rationale": req["rationale"],
                "verification_method": req["verification_method"],
                "anchor_fpp_elements": list(anchor_fpp.values()),
                "ut_clues": ut_info,
                "seed_func_count": len(seed_funcs),
                "closure_func_count": len(candidate_funcs),
                "candidate_functions": candidate_funcs,
            }
        )

    return evidence_list


def render_component_review_card(
    component: str,
    comp_evidence: list[dict[str, Any]],
    comp_fpp: list[dict[str, Any]],
    comp_funcs: list[dict[str, Any]],
) -> str:
    lines: list[str] = []
    lines.append(f"# Stage 1 静态候选证据审阅卡：`Svc/{component}`")
    lines.append("")
    lines.append(
        f"- **统计概览**：{len(comp_evidence)} 条需求 | "
        f"{sum(1 for e in comp_fpp if not e['is_special_port'])} 个业务 FPP 设计元素 | "
        f"{len(comp_funcs)} 个非平凡手写 C++ 函数"
    )
    lines.append("- **说明**：本卡片由 Stage 1 确定性静态分析生成（零 LLM 参与），供阶段 2 人工核验或第六章 Agent 预标注参考。")
    lines.append("")

    # Function index table
    lines.append("## 组件非平凡函数索引")
    lines.append("")
    lines.append("| Func ID | 行号 | NCLOC | FPP 绑定符号 | 直接调用 (`direct_callees`) |")
    lines.append("| :--- | :---: | :---: | :--- | :--- |")
    for fn in comp_funcs:
        callees = ", ".join(c.split("::")[-1] for c in fn["direct_callees"]) or "—"
        syms = ", ".join(fn["fpp_bound_symbols"]) or "—"
        lines.append(
            f"| `{fn['func_id']}` | L{fn['start_line']}-L{fn['end_line']} | {fn['ncloc']} | {syms} | {callees} |"
        )
    lines.append("")

    # Per-requirement cards
    lines.append("## 逐条需求静态证据包")
    lines.append("")
    for ev in comp_evidence:
        lines.append(f"### `{ev['req_id']}`")
        lines.append(f"- **原始需求**：{ev['raw_text']}")
        lines.append(f"- **去泄漏视图**：{ev['masked_text']}")
        if ev["rationale"]:
            lines.append(f"- **设计依据（Rationale）**：{ev['rationale']}")
        lines.append(f"- **验证方式**：{ev['verification_method'] or 'N/A'}")

        # FPP anchors
        if ev["anchor_fpp_elements"]:
            fpp_str = ", ".join(
                f"`{a['name']}` ({a['element_kind']}, {a['source']})" for a in ev["anchor_fpp_elements"]
            )
            lines.append(f"- **候选 FPP 设计锚点**：{fpp_str}")
        else:
            lines.append("- **候选 FPP 设计锚点**：无直接匹配")

        # UT clues
        ut = ev["ut_clues"]
        if ut["has_explicit_ut_macro"]:
            tstr = ", ".join(f"`{t['test_name']}` ({t['file']}:L{t['start_line']})" for t in ut["explicit_ut_tests"])
            lines.append(f"- **单元测试 `REQUIREMENT(...)` 显式线索**：{tstr}")
        elif ut["lexical_ut_clues"]:
            tstr = ", ".join(f"`{t['test_name']}` (BM25={t['bm25_score']})" for t in ut["lexical_ut_clues"])
            lines.append(f"- **单元测试词法近似线索**：{tstr}")
        else:
            lines.append("- **单元测试线索**：无")

        lines.append(
            f"- **1–2 跳候选函数闭包**（种子 {ev['seed_func_count']} 个，总候选 {ev['closure_func_count']} / {len(comp_funcs)} 个）："
        )
        lines.append("")
        lines.append("| Hop | 候选函数 (`func_id`) | 行号 | NCLOC | 静态证据来源 |")
        lines.append("| :---: | :--- | :---: | :---: | :--- |")
        for cf in ev["candidate_functions"]:
            ev_str = "; ".join(cf["evidence_reasons"])
            lines.append(
                f"| {cf['hop']} | `{cf['func_id']}` | L{cf['start_line']}-L{cf['end_line']} | {cf['ncloc']} | {ev_str} |"
            )
        lines.append("")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 5. Main Pipeline & Built-in Automated Verification
# ---------------------------------------------------------------------------

def write_jsonl(path: pathlib.Path, records: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def run_stage1(repo_root: pathlib.Path, dataset_dir: pathlib.Path, release_tag: str, commit_sha: str) -> dict[str, Any]:
    svc_root = repo_root / "Svc"
    code_files_dir = dataset_dir / "code_files"
    stage1_dir = dataset_dir / "stage1_artifacts"
    review_cards_dir = stage1_dir / "review_cards"

    # Clean output directories before deterministic regeneration
    if code_files_dir.exists():
        shutil.rmtree(code_files_dir)
    if stage1_dir.exists():
        shutil.rmtree(stage1_dir)
    code_files_dir.mkdir(parents=True, exist_ok=True)
    review_cards_dir.mkdir(parents=True, exist_ok=True)

    all_requirements: list[dict[str, Any]] = []
    all_design_fpp: list[dict[str, Any]] = []
    all_functions: list[dict[str, Any]] = []
    all_evidence: list[dict[str, Any]] = []

    copied_cpp_files: list[str] = []
    copied_hpp_files: list[str] = []
    copied_fpp_files: list[str] = []

    per_component_stats: list[dict[str, Any]] = []
    seen_global_req_ids: set[str] = set()
    normalized_req_id_log: list[dict[str, str]] = []
    total_trivial_filtered = 0
    total_cpp_ncloc = 0

    for comp in PLAN_C_NO_CFDP_COMPONENTS:
        comp_dir = svc_root / comp
        assert comp_dir.is_dir(), f"Missing component directory: {comp_dir}"

        # 1. Requirements (with deterministic cross-component ID disambiguation)
        sdd_path = comp_dir / "docs" / "sdd.md"
        raw_reqs = aq.parse_sdd_requirements(sdd_path, repo_root, comp)
        comp_reqs: list[dict[str, Any]] = []
        for r in raw_reqs:
            if r.excluded_reason is not None:
                continue
            final_req_id = r.req_id
            if final_req_id in seen_global_req_ids:
                # e.g., ComLoggerDp sdd.md copy-pasted SVC-COMLOGGER-002..005 -> SVC-COMLOGGERDP-002..005
                m_tail = re.search(r"-(\d+)$", final_req_id)
                if m_tail:
                    final_req_id = f"SVC-{comp.upper()}-{m_tail.group(1)}"
                else:
                    final_req_id = f"{comp.upper()}-{final_req_id}"
                normalized_req_id_log.append(
                    {
                        "component": f"Svc/{comp}",
                        "source_req_id": r.req_id,
                        "normalized_req_id": final_req_id,
                        "reason": "cross_component_duplicate_id_in_upstream_sdd",
                    }
                )
            seen_global_req_ids.add(final_req_id)
            comp_reqs.append(
                {
                    "req_id": final_req_id,
                    "source_req_id": r.req_id,
                    "component": f"Svc/{comp}",
                    "source_doc": r.source_doc,
                    "raw_text": r.raw_text,
                    "masked_text": r.masked_text,
                    "rationale": r.rationale,
                    "design_context": None,
                    "verification_method": r.verification_method,
                    "word_count": r.word_count,
                    "has_condition_constraint": r.has_condition_constraint,
                }
            )
        all_requirements.extend(comp_reqs)

        # 2. FPP Design Elements
        comp_fpp = extract_component_fpp(comp_dir, repo_root, comp)
        all_design_fpp.extend(comp_fpp)

        # 3. Copy clean production snapshot into code_files/
        cpp_files = sorted(
            f
            for f in comp_dir.rglob("*.cpp")
            if not is_excluded_rel(f.relative_to(comp_dir).parts) and not f.name.endswith("Ac.cpp")
        )
        hpp_files = sorted(
            f
            for f in comp_dir.rglob("*.hpp")
            if not is_excluded_rel(f.relative_to(comp_dir).parts) and not f.name.endswith("Ac.hpp")
        )
        fpp_files = sorted(
            f
            for f in comp_dir.rglob("*.fpp*")
            if not is_excluded_rel(f.relative_to(comp_dir).parts) and f.suffix in {".fpp", ".fppi"}
        )

        for src_list, tracker in [
            (cpp_files, copied_cpp_files),
            (hpp_files, copied_hpp_files),
            (fpp_files, copied_fpp_files),
        ]:
            for src in src_list:
                rel = src.relative_to(repo_root)
                dst = code_files_dir / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
                tracker.append(str(rel))

        # 4. Parse C++ functions + AST calls/members + FPP bindings
        known_members = extract_hpp_member_names(comp_dir)
        comp_funcs: list[dict[str, Any]] = []
        raw_calls_by_fid: dict[str, list[str]] = {}
        comp_ncloc = 0
        comp_trivial = 0

        for cpp in cpp_files:
            code_bytes = cpp.read_bytes()
            tree = PARSER.parse(code_bytes)
            file_ncloc, parsed_fns = aq.parse_cpp_file(cpp, repo_root, comp)
            comp_ncloc += file_ncloc

            # Map (start_line, end_line) -> AST node for exact signature / call / member extraction
            ast_fn_nodes: dict[tuple[int, int], Node] = {}
            stack = [tree.root_node]
            while stack:
                n = stack.pop()
                if n.type == "function_definition":
                    ast_fn_nodes[(n.start_point[0] + 1, n.end_point[0] + 1)] = n
                    continue
                stack.extend(reversed(n.children))

            for pf in parsed_fns:
                if pf.is_trivial:
                    comp_trivial += 1
                    continue
                node = ast_fn_nodes[(pf.start_line, pf.end_line)]
                sig = extract_function_signature(node, code_bytes)
                raw_calls, members = extract_calls_and_members(node, code_bytes, known_members)

                # Determine class_or_ns
                if "::" in pf.qualified_name:
                    cls_part = "::".join(pf.qualified_name.split("::")[:-1])
                    class_or_ns = cls_part if cls_part.startswith("Svc::") else f"Svc::{cls_part}"
                else:
                    class_or_ns = "Svc"

                fn_rec: dict[str, Any] = {
                    "func_id": pf.func_id,
                    "component": f"Svc/{comp}",
                    "file_path": pf.file_path,
                    "class_or_ns": class_or_ns,
                    "qualified_name": pf.qualified_name,
                    "func_name": pf.func_name,
                    "signature": sig,
                    "start_line": pf.start_line,
                    "end_line": pf.end_line,
                    "ncloc": pf.ncloc,
                    "has_branch": pf.has_branch,
                    "call_count": pf.call_count,
                    "direct_callees": [],
                    "direct_callers": [],
                    "member_reads_writes": members,
                    "fpp_bound_symbols": [],
                    "fpp_bound_design_ids": [],
                }
                bound_syms, bound_dids = bind_fpp_symbols_to_function(fn_rec, pf.source_code, comp_fpp)
                fn_rec["fpp_bound_symbols"] = bound_syms
                fn_rec["fpp_bound_design_ids"] = bound_dids

                comp_funcs.append(fn_rec)
                raw_calls_by_fid[pf.func_id] = raw_calls

        # Resolve call graph edges (callees & callers) within component
        callers_map: dict[str, set[str]] = defaultdict(set)
        for fn_rec in comp_funcs:
            callees, _ = resolve_callees(fn_rec, raw_calls_by_fid[fn_rec["func_id"]], comp_funcs)
            fn_rec["direct_callees"] = callees
            for ce in callees:
                callers_map[ce].add(fn_rec["func_id"])
        for fn_rec in comp_funcs:
            fn_rec["direct_callers"] = sorted(callers_map[fn_rec["func_id"]])

        all_functions.extend(comp_funcs)
        total_cpp_ncloc += comp_ncloc
        total_trivial_filtered += comp_trivial

        # 5. UT Clues & Candidate Evidence Packages
        ut_clues = extract_component_ut_clues(comp_dir, repo_root, comp_reqs, comp_fpp)
        comp_evidence = build_evidence_for_component(comp_reqs, comp_fpp, comp_funcs, ut_clues)
        all_evidence.extend(comp_evidence)

        # Render per-component review card
        card_md = render_component_review_card(comp, comp_evidence, comp_fpp, comp_funcs)
        (review_cards_dir / f"{comp}.md").write_text(card_md, encoding="utf-8")

        # Component summary
        fpp_bound_func_cnt = sum(1 for fn in comp_funcs if fn["fpp_bound_symbols"])
        ut_macro_req_cnt = sum(1 for ev in comp_evidence if ev["ut_clues"]["has_explicit_ut_macro"])
        per_component_stats.append(
            {
                "component": f"Svc/{comp}",
                "is_table1_original": comp in TABLE1_ORIGINALS,
                "cpp_files": len(cpp_files),
                "hpp_files": len(hpp_files),
                "fpp_files": len(fpp_files),
                "cpp_ncloc": comp_ncloc,
                "substantive_reqs": len(comp_reqs),
                "design_fpp_total": len(comp_fpp),
                "design_fpp_domain": sum(1 for e in comp_fpp if not e["is_special_port"]),
                "non_trivial_funcs": len(comp_funcs),
                "trivial_funcs_filtered": comp_trivial,
                "funcs_with_fpp_binding": fpp_bound_func_cnt,
                "call_edges_intra_component": sum(len(fn["direct_callees"]) for fn in comp_funcs),
                "reqs_with_ut_macro": ut_macro_req_cnt,
                "avg_closure_candidates_per_req": round(
                    sum(ev["closure_func_count"] for ev in comp_evidence) / max(1, len(comp_evidence)), 2
                ),
            }
        )

    # Write standardized Stage 1 JSONL files
    write_jsonl(dataset_dir / "requirements.jsonl", all_requirements)
    write_jsonl(dataset_dir / "design_fpp.jsonl", all_design_fpp)
    write_jsonl(dataset_dir / "code_functions.jsonl", all_functions)
    write_jsonl(stage1_dir / "stage1_evidence.jsonl", all_evidence)

    # Aggregate statistics for metadata.json
    fpp_kind_counts: dict[str, int] = defaultdict(int)
    for el in all_design_fpp:
        fpp_kind_counts[el["element_kind"]] += 1

    wcs = sorted(r["word_count"] for r in all_requirements)
    cond_cnt = sum(1 for r in all_requirements if r["has_condition_constraint"])
    total_call_edges = sum(len(fn["direct_callees"]) for fn in all_functions)
    funcs_with_members = sum(1 for fn in all_functions if fn["member_reads_writes"])
    funcs_with_fpp = sum(1 for fn in all_functions if fn["fpp_bound_symbols"])
    reqs_with_ut_macro = sum(1 for ev in all_evidence if ev["ut_clues"]["has_explicit_ut_macro"])
    reqs_with_fpp_anchor = sum(1 for ev in all_evidence if ev["anchor_fpp_elements"])
    avg_closure = round(sum(ev["closure_func_count"] for ev in all_evidence) / max(1, len(all_evidence)), 2)

    metadata = {
        "dataset_name": "FPrime-TLR",
        "version": "0.1.0-stage1",
        "status": "stage1_completed_pending_stage2",
        "source_repository": {
            "url": "https://github.com/nasa/fprime",
            "license": "Apache-2.0",
            "release_tag": release_tag,
            "commit_sha": commit_sha,
            "compliance_statement": "100% public NASA Apache-2.0 open-source artifacts; 0 proprietary or classified content.",
        },
        "selection_protocol": {
            "variant": "Plan C without CFDP (20 core Svc/ flight-software components)",
            "components": [f"Svc/{c}" for c in PLAN_C_NO_CFDP_COMPONENTS],
            "excluded_directories": ["Subtopologies/", "Ports/", "Interfaces/ (except imported port specs)", "Types/", "test/", "ut/", "docs/", "config/", "Top/", "Ref/", "cmake/", "Os/"],
            "excluded_file_patterns": ["*Ac.cpp", "*Ac.hpp"],
            "trivial_function_filter": "NCLOC < 5 with 0 branches & 0 calls; empty-body ctor/dtor; thin pass-through wrapper (1 stmt, 1 call, 0 branches, body NCLOC <= 6)",
            "notes": [
                "Svc/EventManager (141 NCLOC) retained as a Table 1 core flight-safety component (event filtering & FATAL announce).",
                "Svc/Ccsds/CfdpManager excluded to prevent severe granularity skew (241 funcs across 13 coarse reqs = 18.5 funcs/req) and preserve inter-annotator agreement.",
            ],
        },
        "stage0_gate_summary_plan_c_no_cfdp": {
            "valid_components": 20,
            "substantive_requirements": 138,
            "req_avg_word_count": round(sum(wcs) / len(wcs), 2),
            "req_condition_ratio": round(cond_cnt / len(all_requirements), 4),
            "non_trivial_cpp_functions": len(all_functions),
            "sample16_multi_func_dispersion": 0.75,
            "sample16_bm25_masked_func_map": 0.4769,
            "sample16_bm25_masked_file_map": 0.6817,
            "sample16_bm25_raw_func_map": 0.5195,
            "verdict": "GO",
        },
        "stage1_extraction_stats": {
            "components_count": len(PLAN_C_NO_CFDP_COMPONENTS),
            "requirements_count": len(all_requirements),
            "req_word_count_stats": {
                "mean": round(sum(wcs) / len(wcs), 2),
                "median": wcs[len(wcs) // 2] if len(wcs) % 2 == 1 else (wcs[len(wcs) // 2 - 1] + wcs[len(wcs) // 2]) / 2.0,
                "min": wcs[0],
                "max": wcs[-1],
                "condition_constraint_count": cond_cnt,
                "condition_constraint_ratio": round(cond_cnt / len(all_requirements), 4),
            },
            "code_files_snapshot": {
                "evaluation_cpp_files": len(copied_cpp_files),
                "auxiliary_hpp_files": len(copied_hpp_files),
                "auxiliary_fpp_fppi_files": len(copied_fpp_files),
                "total_cpp_ncloc": total_cpp_ncloc,
            },
            "code_functions": {
                "non_trivial_count": len(all_functions),
                "trivial_filtered_count": total_trivial_filtered,
                "intra_component_call_edges": total_call_edges,
                "functions_with_member_access": funcs_with_members,
                "functions_with_fpp_binding": funcs_with_fpp,
                "fpp_binding_coverage_ratio": round(funcs_with_fpp / len(all_functions), 4),
            },
            "design_fpp": {
                "total_elements": len(all_design_fpp),
                "domain_elements_excl_special_ports": sum(1 for e in all_design_fpp if not e["is_special_port"]),
                "special_ports_count": sum(1 for e in all_design_fpp if e["is_special_port"]),
                "inherited_interface_elements": sum(1 for e in all_design_fpp if e["inherited_from"] is not None),
                "by_kind": dict(sorted(fpp_kind_counts.items())),
            },
            "stage1_evidence_coverage": {
                "reqs_with_explicit_ut_requirement_macro": reqs_with_ut_macro,
                "reqs_with_fpp_anchor": reqs_with_fpp_anchor,
                "avg_closure_candidate_funcs_per_req": avg_closure,
            },
            "normalized_req_ids": normalized_req_id_log,
            "per_component": per_component_stats,
        },
        "stage2_ground_truth": {
            "status": "pending",
            "cohens_kappa": None,
            "ambiguous_excluded_reqs": None,
            "gt_req2design_links": None,
            "gt_req2file_links": None,
            "gt_req2func_links": None,
        },
    }

    (dataset_dir / "metadata.json").write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")
    return metadata


def verify_stage1_outputs(dataset_dir: pathlib.Path) -> None:
    """Run all automated verification checks defined in stage1_implementation_plan.md."""
    reqs = [json.loads(l) for l in (dataset_dir / "requirements.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    fpps = [json.loads(l) for l in (dataset_dir / "design_fpp.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    funcs = [json.loads(l) for l in (dataset_dir / "code_functions.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    evs = [json.loads(l) for l in (dataset_dir / "stage1_artifacts/stage1_evidence.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    code_files_dir = dataset_dir / "code_files"

    # 1. Exact scale consistency
    assert len(reqs) == 138, f"Expected 138 reqs, got {len(reqs)}"
    assert len(funcs) == 344, f"Expected 344 non-trivial funcs, got {len(funcs)}"
    req_ids = [r["req_id"] for r in reqs]
    assert len(req_ids) == len(set(req_ids)), "Duplicate req_id found!"
    func_ids = [f["func_id"] for f in funcs]
    assert len(func_ids) == len(set(func_ids)), "Duplicate func_id found!"
    design_ids = [d["design_id"] for d in fpps]
    assert len(design_ids) == len(set(design_ids)), "Duplicate design_id found!"

    expected_comps = {f"Svc/{c}" for c in PLAN_C_NO_CFDP_COMPONENTS}
    assert {r["component"] for r in reqs} == expected_comps
    assert {d["component"] for d in fpps} == expected_comps
    assert {f["component"] for f in funcs} == expected_comps
    assert len(evs) == 138 and {e["req_id"] for e in evs} == set(req_ids)

    # 2. Zero boilerplate / test / config contamination in code_files/
    all_snapshot_files = [p for p in code_files_dir.rglob("*") if p.is_file()]
    cpp_snapshot_files = [p for p in all_snapshot_files if p.suffix == ".cpp"]
    assert len(cpp_snapshot_files) == 32, f"Expected 32 .cpp files, got {len(cpp_snapshot_files)}"
    for p in all_snapshot_files:
        rel = p.relative_to(code_files_dir)
        assert not p.name.endswith(("Ac.cpp", "Ac.hpp")), f"Auto-generated file leaked: {rel}"
        for part in rel.parts:
            assert part.lower() not in {"test", "tests", "ut", "config", "docs", "top", "ref"}, f"Excluded dir leaked: {rel}"

    # 3. Internal reference closure
    func_id_set = set(func_ids)
    design_id_set = set(design_ids)
    for fn in funcs:
        assert (code_files_dir / fn["file_path"]).is_file(), f"Missing file in code_files/: {fn['file_path']}"
        for ce in fn["direct_callees"]:
            assert ce in func_id_set, f"Dangling callee: {ce}"
        for cr in fn["direct_callers"]:
            assert cr in func_id_set, f"Dangling caller: {cr}"
        for did in fn["fpp_bound_design_ids"]:
            assert did in design_id_set, f"Dangling fpp_bound_design_id: {did}"

    for ev in evs:
        for af in ev["anchor_fpp_elements"]:
            assert af["design_id"] in design_id_set, f"Dangling anchor FPP: {af['design_id']}"
        for cf in ev["candidate_functions"]:
            assert cf["func_id"] in func_id_set, f"Dangling candidate func: {cf['func_id']}"

    # 4. Review cards check
    cards = list((dataset_dir / "stage1_artifacts/review_cards").glob("*.md"))
    assert len(cards) == 20, f"Expected 20 review cards, got {len(cards)}"

    print("[VERIFY PASS] All Stage 1 invariants verified cleanly:")
    print(f"  - Components: 20")
    print(f"  - Requirements: {len(reqs)} (0 duplicate IDs)")
    print(f"  - Design FPP elements: {len(fpps)} (0 duplicate IDs)")
    print(f"  - Snapshot files: {len(cpp_snapshot_files)} .cpp + {len(all_snapshot_files) - len(cpp_snapshot_files)} .hpp/.fpp/.fppi (0 boilerplate/test/config)")
    print(f"  - Non-trivial C++ functions: {len(funcs)} (0 dangling callees/callers/files/FPP bindings)")
    print(f"  - Evidence packages: {len(evs)} reqs + {len(cards)} component review cards (0 dangling references)")


def main() -> None:
    ap = argparse.ArgumentParser(description="Stage 1 Static Extraction Pipeline for FPrime-TLR")
    ap.add_argument("--repo-root", type=pathlib.Path, required=True)
    ap.add_argument("--dataset-dir", type=pathlib.Path, required=True)
    ap.add_argument("--release-tag", default="v4.4.2")
    ap.add_argument("--commit-sha", default="f22ce8f2f2943e641d454e9daa7f129e6c878d32")
    ap.add_argument("--verify", action="store_true", help="Run automated verification checks after extraction")
    args = ap.parse_args()

    meta = run_stage1(
        repo_root=args.repo_root,
        dataset_dir=args.dataset_dir,
        release_tag=args.release_tag,
        commit_sha=args.commit_sha,
    )
    print("=== Stage 1 Extraction Complete ===")
    print(json.dumps(meta["stage1_extraction_stats"], indent=2, ensure_ascii=False))
    if args.verify:
        verify_stage1_outputs(args.dataset_dir)


if __name__ == "__main__":
    main()

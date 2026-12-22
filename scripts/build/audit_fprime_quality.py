#!/usr/bin/env python3
"""
Stage 0 Automated Quality Gate (Go/No-Go Gate) for FPrime-TLR Dataset.
Strictly implements Section 1.2 and Section 2 (Table 1 & Table 2) of
NASA_FPrime_TLR数据集构建指南.md on nasa/fprime Svc/ directory.
"""

from __future__ import annotations

import argparse
import json
import math
import pathlib
import random
import re
import sys
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from typing import Any

import tree_sitter_cpp as tscpp
from rank_bm25 import BM25Okapi
from tree_sitter import Language, Node, Parser

CPP_LANGUAGE = Language(tscpp.language())
PARSER = Parser(CPP_LANGUAGE)

# Directories under Svc/ excluded per Section 1.2 (wiring, ports, interfaces, types, tests)
EXCLUDED_SVC_PREFIXES = (
    "Subtopologies",
    "Ports",
    "Interfaces",
    "Types",
    "build",
    "check",
)

# Table 1 core candidate components mapped to fprime v4.4.2 paths
TABLE1_CANDIDATES_V4 = {
    "CmdDispatcher": "Svc/CmdDispatcher",
    "CmdSequencer": "Svc/CmdSequencer",
    "FileUplink": "Svc/FileUplink",
    "FileDownlink": "Svc/FileDownlink",
    "Health": "Svc/Health",
    "PrmDb": "Svc/PrmDb",
    "EventManager": "Svc/EventManager",
    "TlmChan": "Svc/TlmChan",
    "TlmPacketizer": "Svc/TlmPacketizer",
    "BufferManager": "Svc/BufferManager",
    "FprimeFramer": "Svc/FprimeFramer (v4 replacement for Framer)",
    "FprimeDeframer": "Svc/FprimeDeframer (v4 replacement for Deframer)",
    "FrameAccumulator": "Svc/FrameAccumulator (v4 framing pipeline)",
    "DpManager": "Svc/DpManager",
    "DpWriter": "Svc/DpWriter",
    "ComQueue": "Svc/ComQueue",
}

BRANCH_NODE_TYPES = {
    "if_statement",
    "switch_statement",
    "for_statement",
    "for_range_loop",
    "while_statement",
    "do_statement",
    "conditional_expression",
}

# Explicit operating condition / constraint lexical markers for Dimension 3
CONDITION_CONSTRAINT_PATTERNS = [
    r"\bif\b",
    r"\bwhen\b",
    r"\bwhile\b",
    r"\bunless\b",
    r"\buntil\b",
    r"\bupon\b",
    r"\bon\s+(?:receiving|receipt|a\s+received|failure|error|timeout|startup|start-up)\b",
    r"\bwithin\b",
    r"\bexceed(?:s|ed|ing)?\b",
    r"\btimeout(?:s)?\b",
    r"\bfail(?:s|ed|ure|ing)?\b",
    r"\berror(?:s)?\b",
    r"\binvalid\b",
    r"\boverflow(?:s|ed|ing)?\b",
    r"\bunderflow\b",
    r"\blimit(?:s|ed|ing)?\b",
    r"\bmaximum\b|\bmax\b|\bminimum\b|\bmin\b",
    r"\bbound(?:s|ed|ing)?\b",
    r"\bat\s+(?:least|most)\b",
    r"\b(?:greater|less)\s+than\b",
    r"\bequal(?:s|ing)?\b|\bzero\b",
    r"\bvalidat(?:e|es|ed|ing|ion)\b|\bverif(?:y|ies|ied|ication)\b|\bcheck(?:s|ed|ing)?\b",
    r"\bcrc\b|\bchecksum\b|\bauthenticati(?:on|ng)\b|\bencrypt(?:ed|ing|ion)?\b|\bdecrypt(?:ed|ing|ion)?\b",
    r"\bpriorit(?:y|ies)\b|\bround\s*robin\b",
    r"\bconcurrent(?:ly)?\b|\bthread(?:s)?\b|\bmutex\b|\bblocking\b|\bnon-blocking\b",
    r"\b(?:enable|disable)(?:s|d|ing)?\b",
    r"\babort(?:s|ed|ing)?\b|\bcancel(?:s|ed|led|ing|ling)?\b|\bdrop(?:s|ped|ping)?\b|\bdiscard(?:s|ed|ing)?\b",
    r"\bthrottl(?:e|es|ed|ing)\b|\bcooldown\b|\bpause\b|\bresume\b",
    r"\bfull\b|\bempty\b|\bthreshold(?:s)?\b|\bfatal\b|\bwarning\b",
    r"\bconfigur(?:ed|able)\b|\bdepth\b|\bcapacity\b|\bsize\b|\bfilter(?:s|ed|ing)?\b",
    r"\bshall\s+not\b|\bmust\s+not\b|\bonly\s+(?:if|when)\b|\bbased\s+on\b|\baccording\s+to\b",
    r"\bmatch(?:es|ed|ing)?\b|\bexactly\b|\bonce\b|\bbefore\b|\bafter\b|\bduring\b",
    r"\bmissing\b|\bduplicate\b|\bcorrupt(?:ed)?\b|\bmalformed\b|\buntracked\b|\bunknown\b",
]
CONDITION_RE = re.compile("|".join(CONDITION_CONSTRAINT_PATTERNS), re.I)

# Vacuous / non-code-traceable requirement filter rules (Section 1.2 item 5)
VACUOUS_REQ_PATTERNS = [
    (
        "framework_integration_only",
        re.compile(
            r"\b(?:integrate(?:d)?\s+(?:into|with)\s+f['´]?\s*prime|conform\s+to\s+.*coding\s+standard|document(?:ation)?\s+structure|build\s+system|cmake)\b",
            re.I,
        ),
    ),
    (
        "hardware_installation_only",
        re.compile(r"\b(?:hardware\s+installation|physical\s+mounting|mechanical\s+interface)\b", re.I),
    ),
]


@dataclass
class RequirementRecord:
    req_id: str
    component: str
    source_doc: str
    raw_text: str
    masked_text: str
    rationale: str
    verification_method: str
    word_count: int
    has_condition_constraint: bool
    excluded_reason: str | None = None


@dataclass
class FunctionRecord:
    func_id: str
    component: str
    file_path: str
    qualified_name: str
    func_name: str
    start_line: int
    end_line: int
    ncloc: int
    has_branch: bool
    call_count: int
    stmt_count: int
    is_trivial: bool
    trivial_reason: str | None
    source_code: str = ""


def strip_markdown_inline(text: str) -> str:
    # Convert [label](url) -> label
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    # Remove markdown backticks and bold/italic asterisks
    text = re.sub(r"[`*]", "", text)
    # Remove markdown italic underscores only at word boundaries (preserve identifiers like WARNING_HI)
    text = re.sub(r"(?<![A-Za-z0-9])_([^_]+)_(?![A-Za-z0-9])", r"\1", text)
    # Collapse HTML breaks and whitespace
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.I)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def count_words(text: str) -> int:
    clean = strip_markdown_inline(text)
    tokens = re.findall(r"[A-Za-z0-9_]+(?:[-'][A-Za-z0-9_]+)*", clean)
    return len(tokens)


def is_excluded_path(rel_parts: tuple[str, ...]) -> bool:
    for part in rel_parts:
        if part.lower() in {"test", "tests", "ut", "docs", "doc", "config", "top", "ref", "cmake", "os"}:
            return True
    return False


def compute_ncloc_from_bytes(code_bytes: bytes, root_node: Node, start_row: int, end_row: int) -> int:
    """Count non-blank, non-comment lines within [start_row, end_row] (0-indexed inclusive)."""
    lines = code_bytes.decode("utf-8", errors="replace").splitlines()
    comment_chars_by_line: dict[int, list[tuple[int, int]]] = defaultdict(list)

    stack = [root_node]
    while stack:
        node = stack.pop()
        if node.type == "comment":
            s_row, s_col = node.start_point
            e_row, e_col = node.end_point
            if e_row < start_row or s_row > end_row:
                continue
            for r in range(max(s_row, start_row), min(e_row, end_row) + 1):
                c0 = s_col if r == s_row else 0
                c1 = e_col if r == e_row else len(lines[r]) if r < len(lines) else 0
                comment_chars_by_line[r].append((c0, c1))
        else:
            if node.end_point[0] >= start_row and node.start_point[0] <= end_row:
                stack.extend(node.children)

    ncloc = 0
    for r in range(start_row, min(end_row + 1, len(lines))):
        line = lines[r]
        if r in comment_chars_by_line:
            chars = list(line)
            for c0, c1 in comment_chars_by_line[r]:
                for idx in range(max(0, c0), min(len(chars), c1)):
                    chars[idx] = " "
            line = "".join(chars)
        if line.strip():
            ncloc += 1
    return ncloc


def extract_function_name(func_node: Node, code_bytes: bytes) -> tuple[str, str]:
    """Return (qualified_name, simple_name) for a C++ function_definition node."""
    declarator = func_node.child_by_field_name("declarator")
    # Unwrap pointer_declarator / reference_declarator / function_declarator
    cur = declarator
    while cur is not None:
        if cur.type == "function_declarator":
            name_node = cur.child_by_field_name("declarator")
            if name_node is not None:
                qname = code_bytes[name_node.start_byte : name_node.end_byte].decode("utf-8", errors="replace").strip()
                qname = re.sub(r"\s+", "", qname)
                sname = qname.split("::")[-1]
                return qname, sname
            break
        next_decl = cur.child_by_field_name("declarator")
        if next_decl is None:
            break
        cur = next_decl
    raw = code_bytes[func_node.start_byte : min(func_node.start_byte + 80, func_node.end_byte)].decode(
        "utf-8", errors="replace"
    )
    return raw.splitlines()[0].strip(), "unknown"


def analyze_function_body(body_node: Node, code_bytes: bytes) -> tuple[bool, int, int, bool]:
    """
    Inspect function compound_statement body.
    Returns (has_branch, call_count, stmt_count, is_thin_passthrough).
    """
    has_branch = False
    call_count = 0
    has_binary_or_assign = False
    direct_stmts: list[Node] = []

    for child in body_node.named_children:
        if child.type != "comment":
            direct_stmts.append(child)

    stack = [body_node]
    while stack:
        n = stack.pop()
        if n.type in BRANCH_NODE_TYPES:
            has_branch = True
        elif n.type == "call_expression":
            call_count += 1
        elif n.type in {"assignment_expression", "update_expression", "binary_expression"}:
            has_binary_or_assign = True
        stack.extend(n.children)

    stmt_count = len(direct_stmts)
    is_thin_passthrough = False
    if not has_branch and stmt_count == 1 and call_count == 1 and not has_binary_or_assign:
        stmt = direct_stmts[0]
        if stmt.type in {"expression_statement", "return_statement"}:
            stmt_text = code_bytes[stmt.start_byte : stmt.end_byte].decode("utf-8", errors="replace")
            # Direct log / port / single wrapper forward call
            if re.search(
                r"(?:_out\s*\(|log_|tlmWrite_|this->\w+\s*\(|^\s*(?:return\s+)?[\w:>\-.]+\s*\([^;]*\)\s*;)",
                stmt_text.strip(),
            ):
                is_thin_passthrough = True

    return has_branch, call_count, stmt_count, is_thin_passthrough


def parse_cpp_file(
    cpp_path: pathlib.Path,
    repo_root: pathlib.Path,
    component: str,
) -> tuple[int, list[FunctionRecord]]:
    code_bytes = cpp_path.read_bytes()
    tree = PARSER.parse(code_bytes)
    lines = code_bytes.decode("utf-8", errors="replace").splitlines()
    file_ncloc = compute_ncloc_from_bytes(code_bytes, tree.root_node, 0, max(0, len(lines) - 1))

    rel_file = str(cpp_path.relative_to(repo_root))
    funcs: list[FunctionRecord] = []
    seen_ids: dict[str, int] = defaultdict(int)

    # Walk AST collecting function_definition (avoid nested lambdas)
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        if node.type == "function_definition":
            body = node.child_by_field_name("body")
            if body is None or body.type != "compound_statement":
                continue
            qname, sname = extract_function_name(node, code_bytes)
            s_row = node.start_point[0]
            e_row = node.end_point[0]
            fn_ncloc = compute_ncloc_from_bytes(code_bytes, tree.root_node, s_row, e_row)
            body_ncloc = compute_ncloc_from_bytes(code_bytes, tree.root_node, body.start_point[0], body.end_point[0])
            has_branch, call_count, stmt_count, is_thin = analyze_function_body(body, code_bytes)

            is_trivial = False
            trivial_reason = None
            # Section 1.2 Rule 4:
            # (a) NCLOC < 5 and no branch and no cross-function call
            if fn_ncloc < 5 and not has_branch and call_count == 0:
                is_trivial = True
                trivial_reason = "ncloc_lt_5_no_branch_no_call"
            # Also empty body / trivial ctor/dtor with only member initializer list (body has 0 statements)
            elif stmt_count == 0 and call_count == 0 and not has_branch:
                is_trivial = True
                trivial_reason = "empty_body_or_trivial_ctor_dtor"
            # (b) Thin pass-through wrapper (single forwarding/log/port call, no branches, compact)
            elif is_thin and body_ncloc <= 6:
                is_trivial = True
                trivial_reason = "thin_passthrough_wrapper"

            base_id = f"{rel_file}::{qname}"
            seen_ids[base_id] += 1
            func_id = base_id if seen_ids[base_id] == 1 else f"{base_id}#{seen_ids[base_id]}"
            src_text = code_bytes[node.start_byte : node.end_byte].decode("utf-8", errors="replace")

            funcs.append(
                FunctionRecord(
                    func_id=func_id,
                    component=component,
                    file_path=rel_file,
                    qualified_name=qname,
                    func_name=sname,
                    start_line=s_row + 1,
                    end_line=e_row + 1,
                    ncloc=fn_ncloc,
                    has_branch=has_branch,
                    call_count=call_count,
                    stmt_count=stmt_count,
                    is_trivial=is_trivial,
                    trivial_reason=trivial_reason,
                    source_code=src_text,
                )
            )
            # Do not descend into function body for nested local functions
            continue
        for child in reversed(node.children):
            stack.append(child)

    return file_ncloc, funcs


def split_md_table_row(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    # Split on unescaped pipes
    cells = re.split(r"(?<!\\)\|", s)
    return [c.replace(r"\|", "|").strip() for c in cells]


def is_md_separator_row(cells: list[str]) -> bool:
    if not cells:
        return False
    return all(bool(re.match(r"^:?-{2,}:?$", c.strip())) for c in cells if c.strip() != "") and any(
        "-" in c for c in cells
    )


def mask_component_clues(text: str, component: str, extra_names: list[str] | None = None) -> str:
    """
    Mask explicit component path prefixes, namespace qualifiers, and component names
    for de-leaked lexical baseline testing (Section 2 Table 2 & Section 3).
    """
    comp_leaf = component.split("/")[-1]
    comp_path_colon = component.replace("/", "::")
    comp_path_dot = component.replace("/", ".")

    # Collect identifiers to mask (longest first)
    targets = {
        component,
        comp_path_colon,
        comp_path_dot,
        f"Svc::{comp_leaf}",
        f"Svc.{comp_leaf}",
        f"{comp_leaf}ComponentImpl",
        f"{comp_leaf}Impl",
        comp_leaf,
    }
    # Add camel-case split version, e.g., CmdDispatcher -> Cmd Dispatcher
    spaced = re.sub(r"([a-z])([A-Z])", r"\1 \2", comp_leaf)
    if spaced != comp_leaf:
        targets.add(spaced)
    if extra_names:
        for nm in extra_names:
            if len(nm) >= 4:
                targets.add(nm)

    masked = text
    for t in sorted(targets, key=len, reverse=True):
        if not t:
            continue
        # Match as word/token boundary (case-insensitive)
        pattern = re.compile(rf"(?<![A-Za-z0-9_]){re.escape(t)}(?![A-Za-z0-9_])", re.I)
        masked = pattern.sub("COMPONENT", masked)
    # Also strip Svc:: / Ccsds:: namespace prefixes
    masked = re.sub(r"\b(?:Svc|Ccsds)::", "", masked)
    return masked


def parse_sdd_requirements(
    sdd_path: pathlib.Path,
    repo_root: pathlib.Path,
    component: str,
) -> list[RequirementRecord]:
    text = sdd_path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    rel_doc = str(sdd_path.relative_to(repo_root))

    # Find Requirements section(s)
    req_sections: list[list[str]] = []
    i = 0
    while i < len(lines):
        m = re.match(r"^(#{1,4})\s+([^\n]*requirement[^\n]*)$", lines[i], re.I)
        if m:
            lvl = len(m.group(1))
            sec: list[str] = []
            j = i + 1
            while j < len(lines):
                m2 = re.match(r"^(#{1,4})\s+", lines[j])
                if m2 and len(m2.group(1)) <= lvl:
                    break
                sec.append(lines[j])
                j += 1
            req_sections.append(sec)
            i = j
        else:
            i += 1

    reqs: list[RequirementRecord] = []
    seen_req_ids: dict[str, int] = defaultdict(int)

    for sec in req_sections:
        idx = 0
        while idx < len(sec) - 1:
            line = sec[idx]
            next_line = sec[idx + 1]
            if "|" in line and "|" in next_line:
                hdr_cells = [strip_markdown_inline(c).lower() for c in split_md_table_row(line)]
                sep_cells = split_md_table_row(next_line)
                if len(hdr_cells) >= 2 and is_md_separator_row(sep_cells):
                    # Identify column indices
                    id_col = 0
                    desc_col = 1
                    rat_col = None
                    ver_col = None
                    for ci, h in enumerate(hdr_cells):
                        if any(k in h for k in ("description", "requirement")) and ci > 0:
                            desc_col = ci
                        elif "rationale" in h:
                            rat_col = ci
                        elif any(k in h for k in ("verification", "validation")):
                            ver_col = ci
                    # Ensure id_col is column 0 if header is id/name/requirement
                    if hdr_cells[0] in {"id", "name", "requirement", "req", "req id", "requirement id"}:
                        id_col = 0
                        if desc_col == 0:
                            desc_col = 1

                    idx += 2
                    while idx < len(sec) and "|" in sec[idx]:
                        row_line = sec[idx].strip()
                        if not row_line:
                            break
                        cells = split_md_table_row(row_line)
                        if len(cells) >= 2 and not is_md_separator_row(cells):
                            raw_id = strip_markdown_inline(cells[id_col])
                            raw_desc = cells[desc_col].strip() if desc_col < len(cells) else ""
                            rationale = cells[rat_col].strip() if (rat_col is not None and rat_col < len(cells)) else ""
                            verif = (
                                strip_markdown_inline(cells[ver_col])
                                if (ver_col is not None and ver_col < len(cells))
                                else ""
                            )

                            # Skip empty or placeholder rows
                            if raw_id and raw_desc and not raw_id.startswith("---"):
                                # Disambiguate duplicate req IDs within same component
                                key = f"{component}::{raw_id}"
                                seen_req_ids[key] += 1
                                final_id = raw_id if seen_req_ids[key] == 1 else f"{raw_id}#{seen_req_ids[key]}"

                                clean_desc = strip_markdown_inline(raw_desc)
                                wc = count_words(clean_desc)
                                has_cond = bool(CONDITION_RE.search(clean_desc))

                                excluded_reason = None
                                if re.search(r"\bnot\s+implemented\b|\btbd\b|\bdeprecated\b|\bn/a\b", verif, re.I):
                                    excluded_reason = f"verification_status:{verif}"
                                elif wc < 4:
                                    excluded_reason = "too_short_lt_4_words"
                                else:
                                    for pat_name, pat_re in VACUOUS_REQ_PATTERNS:
                                        if pat_re.search(clean_desc):
                                            excluded_reason = pat_name
                                            break

                                masked = mask_component_clues(clean_desc, component)
                                reqs.append(
                                    RequirementRecord(
                                        req_id=final_id,
                                        component=component,
                                        source_doc=rel_doc,
                                        raw_text=clean_desc,
                                        masked_text=masked,
                                        rationale=strip_markdown_inline(rationale),
                                        verification_method=verif,
                                        word_count=wc,
                                        has_condition_constraint=has_cond,
                                        excluded_reason=excluded_reason,
                                    )
                                )
                        idx += 1
                    continue
            idx += 1

    return reqs


def tokenize_for_bm25(text: str) -> list[str]:
    """Identifier-aware camelCase and snake_case tokenizer for standard software engineering BM25."""
    # Split camelCase before lowercasing
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", s)
    raw_tokens = re.findall(r"[A-Za-z0-9]+", s)
    tokens: list[str] = []
    stopwords = {
        "the", "a", "an", "of", "to", "in", "for", "on", "with", "at", "by", "from", "as", "is", "be",
        "are", "was", "were", "that", "this", "it", "its", "or", "and", "shall", "will", "should",
        "component", "svc", "fw", "void", "const", "return", "true", "false", "auto", "static",
        "int", "uint", "u32", "u16", "u8", "i32", "size", "native", "type", "nullptr",
    }
    for tok in raw_tokens:
        low = tok.lower()
        if len(low) >= 2 and low not in stopwords:
            tokens.append(low)
    return tokens


def mask_code_document(fn: FunctionRecord) -> str:
    """
    Build de-leaked code representation: mask component name, file stem, and class/namespace prefixes
    so BM25 cannot shortcut via directory/component naming.
    """
    file_stem = pathlib.Path(fn.file_path).stem
    class_parts = fn.qualified_name.split("::")[:-1]
    extra = [file_stem] + class_parts
    # Include function name (without class prefix) + source code body with component clues masked
    raw_doc = f"{fn.func_name}\n{fn.source_code}"
    return mask_component_clues(raw_doc, fn.component, extra_names=extra)


def raw_code_document(fn: FunctionRecord) -> str:
    return f"{fn.file_path} {fn.qualified_name}\n{fn.source_code}"


def evaluate_bm25(
    manual_audit: list[dict[str, Any]],
    req_by_key: dict[str, RequirementRecord],
    funcs_pool: list[FunctionRecord],
    masked: bool,
) -> dict[str, Any]:
    """Evaluate pure lexical BM25 on the unified cross-component function pool."""
    if not manual_audit or not funcs_pool:
        return {}

    func_ids = [f.func_id for f in funcs_pool]
    func_files = [f.file_path for f in funcs_pool]
    corpus_tokens = [
        tokenize_for_bm25(mask_code_document(f) if masked else raw_code_document(f)) for f in funcs_pool
    ]
    bm25 = BM25Okapi(corpus_tokens)

    # Also build file-level corpus (concatenated functions per file)
    file_to_docs: dict[str, list[str]] = defaultdict(list)
    for f in funcs_pool:
        file_to_docs[f.file_path].append(mask_code_document(f) if masked else raw_code_document(f))
    file_list = sorted(file_to_docs.keys())
    file_corpus_tokens = [tokenize_for_bm25("\n".join(file_to_docs[fp])) for fp in file_list]
    bm25_file = BM25Okapi(file_corpus_tokens)

    func_aps: list[float] = []
    func_mrrs: list[float] = []
    func_r5s: list[float] = []
    func_r10s: list[float] = []
    func_p1s: list[float] = []
    file_aps: list[float] = []
    file_r5s: list[float] = []
    per_req_details: list[dict[str, Any]] = []

    for item in manual_audit:
        key = f"{item['component']}::{item['req_id']}"
        req = req_by_key[key]
        gt_funcs = set(item["gt_func_ids"])
        gt_files = {fid.split("::")[0] for fid in gt_funcs}
        if not gt_funcs:
            continue

        query_text = req.masked_text if masked else req.raw_text
        q_tokens = tokenize_for_bm25(query_text)

        # Function-level ranking
        scores = bm25.get_scores(q_tokens)
        ranked_idx = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        ranked_fids = [func_ids[i] for i in ranked_idx]

        hits = 0
        ap_sum = 0.0
        first_hit_rank = None
        gt_ranks: dict[str, int] = {}
        for rank, fid in enumerate(ranked_fids, start=1):
            if fid in gt_funcs:
                hits += 1
                ap_sum += hits / rank
                gt_ranks[fid] = rank
                if first_hit_rank is None:
                    first_hit_rank = rank
        ap = ap_sum / len(gt_funcs)
        mrr = 1.0 / first_hit_rank if first_hit_rank else 0.0
        r5 = len(gt_funcs.intersection(ranked_fids[:5])) / len(gt_funcs)
        r10 = len(gt_funcs.intersection(ranked_fids[:10])) / len(gt_funcs)
        p1 = 1.0 if ranked_fids[0] in gt_funcs else 0.0

        func_aps.append(ap)
        func_mrrs.append(mrr)
        func_r5s.append(r5)
        func_r10s.append(r10)
        func_p1s.append(p1)

        # File-level ranking
        f_scores = bm25_file.get_scores(q_tokens)
        f_ranked_idx = sorted(range(len(f_scores)), key=lambda i: f_scores[i], reverse=True)
        f_ranked = [file_list[i] for i in f_ranked_idx]
        f_hits = 0
        f_ap_sum = 0.0
        for rank, fp in enumerate(f_ranked, start=1):
            if fp in gt_files:
                f_hits += 1
                f_ap_sum += f_hits / rank
        file_aps.append(f_ap_sum / len(gt_files))
        file_r5s.append(len(gt_files.intersection(f_ranked[:5])) / len(gt_files))

        per_req_details.append(
            {
                "component": item["component"],
                "req_id": item["req_id"],
                "gt_func_count": len(gt_funcs),
                "func_ap": round(ap, 4),
                "func_mrr": round(mrr, 4),
                "func_recall_at_5": round(r5, 4),
                "top1_pred": ranked_fids[0],
                "gt_ranks": gt_ranks,
            }
        )

    n = len(func_aps)
    return {
        "evaluated_requirements": n,
        "candidate_functions": len(funcs_pool),
        "candidate_files": len(file_list),
        "func_map": round(sum(func_aps) / n, 4) if n else 0.0,
        "func_mrr": round(sum(func_mrrs) / n, 4) if n else 0.0,
        "func_recall_at_5": round(sum(func_r5s) / n, 4) if n else 0.0,
        "func_recall_at_10": round(sum(func_r10s) / n, 4) if n else 0.0,
        "func_p_at_1": round(sum(func_p1s) / n, 4) if n else 0.0,
        "file_map": round(sum(file_aps) / n, 4) if n else 0.0,
        "file_recall_at_5": round(sum(file_r5s) / n, 4) if n else 0.0,
        "per_requirement": per_req_details,
    }


def select_stratified_sample_20(
    valid_components: list[dict[str, Any]],
    substantive_reqs: list[RequirementRecord],
    seed: int = 42,
) -> list[dict[str, Any]]:
    """
    Deterministically select 20 requirements stratified across valid components,
    prioritizing Table 1 core flight-software components (at least 1 per valid Table 1
    component, plus additional diverse Svc/ components up to 20).
    """
    rng = random.Random(seed)
    by_comp: dict[str, list[RequirementRecord]] = defaultdict(list)
    for r in substantive_reqs:
        by_comp[r.component].append(r)

    valid_names = [c["component"] for c in valid_components]
    table1_valid = [c for c in valid_names if c in TABLE1_CANDIDATES_V4]
    other_valid = [c for c in valid_names if c not in TABLE1_CANDIDATES_V4]

    # Prioritize Table 1 components first, then top non-Table-1 substantive components
    # Sort non-Table-1 by substantive req count + non-trivial func count for high representativeness
    comp_meta = {c["component"]: c for c in valid_components}
    other_valid_sorted = sorted(
        other_valid,
        key=lambda c: (comp_meta[c]["substantive_reqs"], comp_meta[c]["non_trivial_funcs"]),
        reverse=True,
    )

    chosen_comps: list[str] = list(table1_valid)
    for c in other_valid_sorted:
        if len(chosen_comps) >= 20:
            break
        chosen_comps.append(c)

    sample: list[RequirementRecord] = []
    # Pick 1 requirement per component in chosen_comps
    for c in chosen_comps[:20]:
        pool = by_comp[c]
        if pool:
            sample.append(rng.choice(pool))

    # If fewer than 20 (unlikely), fill round-robin from remaining requirements
    chosen_keys = {(r.component, r.req_id) for r in sample}
    if len(sample) < 20:
        remaining = [r for r in substantive_reqs if (r.component, r.req_id) not in chosen_keys]
        rng.shuffle(remaining)
        sample.extend(remaining[: 20 - len(sample)])

    return [
        {
            "component": r.component,
            "req_id": r.req_id,
            "source_doc": r.source_doc,
            "raw_text": r.raw_text,
            "masked_text": r.masked_text,
            "verification_method": r.verification_method,
            "word_count": r.word_count,
            "has_condition_constraint": r.has_condition_constraint,
        }
        for r in sample
    ]


def run_audit(
    repo_root: pathlib.Path,
    output_path: pathlib.Path,
    manual_audit_path: pathlib.Path | None,
    sample_out_path: pathlib.Path | None,
    release_tag: str,
    commit_sha: str,
) -> dict[str, Any]:
    svc_root = repo_root / "Svc"
    if not svc_root.is_dir():
        raise FileNotFoundError(f"Svc directory not found under {repo_root}")

    sdd_files = sorted(svc_root.rglob("docs/sdd.md"))
    all_component_reports: list[dict[str, Any]] = []
    valid_components: list[dict[str, Any]] = []
    all_reqs: list[RequirementRecord] = []
    all_funcs: list[FunctionRecord] = []

    for sdd in sdd_files:
        comp_dir = sdd.parent.parent
        rel_comp = str(comp_dir.relative_to(svc_root))
        top_dir = rel_comp.split("/")[0]
        if top_dir in EXCLUDED_SVC_PREFIXES:
            continue

        # Discover .fpp and handwritten .cpp files (strictly excluding test/ut/Ac)
        fpp_files = [
            f
            for f in sorted(comp_dir.rglob("*.fpp"))
            if not is_excluded_path(f.relative_to(comp_dir).parts)
        ]
        cpp_files = [
            f
            for f in sorted(comp_dir.rglob("*.cpp"))
            if not is_excluded_path(f.relative_to(comp_dir).parts)
            and not f.name.endswith("Ac.cpp")
        ]

        total_cpp_ncloc = 0
        comp_funcs: list[FunctionRecord] = []
        for cpp in cpp_files:
            fn_loc, fns = parse_cpp_file(cpp, repo_root, rel_comp)
            total_cpp_ncloc += fn_loc
            comp_funcs.extend(fns)

        non_trivial_funcs = [f for f in comp_funcs if not f.is_trivial]
        trivial_funcs = [f for f in comp_funcs if f.is_trivial]

        comp_reqs = parse_sdd_requirements(sdd, repo_root, rel_comp)
        substantive_reqs = [r for r in comp_reqs if r.excluded_reason is None]
        excluded_reqs = [r for r in comp_reqs if r.excluded_reason is not None]

        has_req_table = len(substantive_reqs) > 0
        has_fpp = len(fpp_files) > 0
        passes_ncloc = total_cpp_ncloc >= 150
        is_valid = has_req_table and has_fpp and passes_ncloc

        avg_wc = (
            round(sum(r.word_count for r in substantive_reqs) / len(substantive_reqs), 2)
            if substantive_reqs
            else 0.0
        )
        cond_ratio = (
            round(sum(1 for r in substantive_reqs if r.has_condition_constraint) / len(substantive_reqs), 4)
            if substantive_reqs
            else 0.0
        )

        comp_summary = {
            "component": rel_comp,
            "is_table1_candidate": rel_comp in TABLE1_CANDIDATES_V4,
            "is_valid_component": is_valid,
            "fail_reasons": [
                reason
                for cond, reason in [
                    (not has_req_table, "no_substantive_requirements"),
                    (not has_fpp, "no_fpp_definition"),
                    (not passes_ncloc, f"cpp_ncloc_lt_150 ({total_cpp_ncloc})"),
                ]
                if cond
            ],
            "fpp_file_count": len(fpp_files),
            "cpp_file_count": len(cpp_files),
            "cpp_files": [str(f.relative_to(repo_root)) for f in cpp_files],
            "cpp_ncloc": total_cpp_ncloc,
            "total_parsed_funcs": len(comp_funcs),
            "non_trivial_funcs": len(non_trivial_funcs),
            "trivial_funcs_filtered": len(trivial_funcs),
            "raw_reqs_extracted": len(comp_reqs),
            "substantive_reqs": len(substantive_reqs),
            "excluded_reqs": len(excluded_reqs),
            "req_avg_word_count": avg_wc,
            "req_condition_ratio": cond_ratio,
        }
        all_component_reports.append(comp_summary)
        if is_valid:
            valid_components.append(comp_summary)
            all_reqs.extend(comp_reqs)
            all_funcs.extend(comp_funcs)

    valid_sub_reqs = [r for r in all_reqs if r.excluded_reason is None]
    valid_excl_reqs = [r for r in all_reqs if r.excluded_reason is not None]
    valid_non_trivial_funcs = [f for f in all_funcs if not f.is_trivial]
    valid_trivial_funcs = [f for f in all_funcs if f.is_trivial]

    # Table 1 core subset metrics
    t1_valid_comps = [c for c in valid_components if c["is_table1_candidate"]]
    t1_comp_set = {c["component"] for c in t1_valid_comps}
    t1_sub_reqs = [r for r in valid_sub_reqs if r.component in t1_comp_set]
    t1_non_trivial_funcs = [f for f in valid_non_trivial_funcs if f.component in t1_comp_set]

    # Requirement richness metrics (overall valid Svc/ & Table 1 core)
    def req_richness_stats(reqs: list[RequirementRecord]) -> dict[str, Any]:
        if not reqs:
            return {"count": 0, "avg_word_count": 0.0, "median_word_count": 0.0, "condition_ratio": 0.0}
        wcs = sorted(r.word_count for r in reqs)
        mid = len(wcs) // 2
        median = wcs[mid] if len(wcs) % 2 == 1 else (wcs[mid - 1] + wcs[mid]) / 2.0
        return {
            "count": len(reqs),
            "avg_word_count": round(sum(wcs) / len(wcs), 2),
            "median_word_count": round(median, 2),
            "min_word_count": wcs[0],
            "max_word_count": wcs[-1],
            "condition_count": sum(1 for r in reqs if r.has_condition_constraint),
            "condition_ratio": round(sum(1 for r in reqs if r.has_condition_constraint) / len(reqs), 4),
        }

    overall_richness = req_richness_stats(valid_sub_reqs)
    t1_richness = req_richness_stats(t1_sub_reqs)

    # Stratified sample of 20 requirements for manual cross-function dispersion + BM25 check
    sample20 = select_stratified_sample_20(valid_components, valid_sub_reqs, seed=42)
    if sample_out_path is not None:
        # Also include available non-trivial function IDs per sampled component to facilitate manual inspection
        funcs_by_comp: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for f in valid_non_trivial_funcs:
            funcs_by_comp[f.component].append(
                {
                    "func_id": f.func_id,
                    "file_path": f.file_path,
                    "start_line": f.start_line,
                    "end_line": f.end_line,
                    "ncloc": f.ncloc,
                }
            )
        enriched_sample = []
        for s in sample20:
            s_copy = dict(s)
            s_copy["component_non_trivial_funcs"] = funcs_by_comp[s["component"]]
            enriched_sample.append(s_copy)
        sample_out_path.write_text(json.dumps(enriched_sample, indent=2, ensure_ascii=False), encoding="utf-8")

    # Dimensions 5 & 6: Cross-function dispersion and BM25 baseline probe
    dispersion_report: dict[str, Any] = {"status": "pending_manual_20_req_inspection"}
    bm25_report: dict[str, Any] = {"status": "pending_manual_20_req_inspection"}

    if manual_audit_path is not None and manual_audit_path.is_file():
        manual_data = json.loads(manual_audit_path.read_text(encoding="utf-8"))
        req_by_key = {f"{r.component}::{r.req_id}": r for r in valid_sub_reqs}
        valid_func_id_set = {f.func_id for f in valid_non_trivial_funcs}

        # Validate manual audit ground truth IDs exist in non-trivial function pool
        missing_fids = []
        multi_func_count = 0
        cross_file_count = 0
        func_counts: list[int] = []
        for entry in manual_data:
            gt_fids = entry["gt_func_ids"]
            for fid in gt_fids:
                if fid not in valid_func_id_set:
                    missing_fids.append((entry["component"], entry["req_id"], fid))
            func_counts.append(len(gt_fids))
            if len(gt_fids) >= 2:
                multi_func_count += 1
            gt_files = {fid.split("::")[0] for fid in gt_fids}
            if len(gt_files) >= 2:
                cross_file_count += 1

        if missing_fids:
            raise ValueError(f"Manual audit contains func_ids not in non-trivial pool: {missing_fids}")

        n_sample = len(manual_data)
        multi_ratio = round(multi_func_count / n_sample, 4) if n_sample else 0.0
        cross_file_ratio = round(cross_file_count / n_sample, 4) if n_sample else 0.0
        dispersion_report = {
            "status": "completed",
            "sample_size": n_sample,
            "single_func_reqs": sum(1 for c in func_counts if c == 1),
            "multi_func_reqs_ge_2": multi_func_count,
            "multi_func_ratio": multi_ratio,
            "cross_file_reqs_ge_2": cross_file_count,
            "cross_file_ratio": cross_file_ratio,
            "avg_funcs_per_req": round(sum(func_counts) / n_sample, 2) if n_sample else 0.0,
            "max_funcs_per_req": max(func_counts) if func_counts else 0,
            "sample_annotations": manual_data,
        }

        # BM25 evaluation across full valid Svc/ pool (both masked and raw)
        bm25_masked_full = evaluate_bm25(manual_data, req_by_key, valid_non_trivial_funcs, masked=True)
        bm25_raw_full = evaluate_bm25(manual_data, req_by_key, valid_non_trivial_funcs, masked=False)

        # Also evaluate BM25 restricted to Table 1 subset for sample items in Table 1
        t1_manual = [m for m in manual_data if m["component"] in t1_comp_set]
        bm25_masked_t1 = evaluate_bm25(t1_manual, req_by_key, t1_non_trivial_funcs, masked=True) if t1_manual else {}
        bm25_raw_t1 = evaluate_bm25(t1_manual, req_by_key, t1_non_trivial_funcs, masked=False) if t1_manual else {}

        bm25_report = {
            "status": "completed",
            "full_valid_svc_pool": {
                "masked_deleaked": bm25_masked_full,
                "raw_unmasked": bm25_raw_full,
            },
            "table1_core_pool": {
                "masked_deleaked": bm25_masked_t1,
                "raw_unmasked": bm25_raw_t1,
            },
        }

    # Gate Verdict Computation (strictly Table 2 thresholds)
    g1_val = len(valid_components)
    g1_pass = g1_val >= 12

    g2_val = len(valid_sub_reqs)
    g2_pass = g2_val >= 80

    g3_wc = overall_richness["avg_word_count"]
    g3_cond = overall_richness["condition_ratio"]
    g3_pass = (g3_wc >= 15.0) and (g3_cond >= 0.40)

    g4_val = len(valid_non_trivial_funcs)
    g4_pass = g4_val >= 250

    if dispersion_report.get("status") == "completed":
        g5_val = dispersion_report["multi_func_ratio"]
        g5_pass: bool | None = g5_val >= 0.35
    else:
        g5_val = None
        g5_pass = None

    if bm25_report.get("status") == "completed":
        g6_val = bm25_report["full_valid_svc_pool"]["masked_deleaked"]["func_map"]
        g6_pass: bool | None = g6_val <= 0.55
    else:
        g6_val = None
        g6_pass = None

    gates = {
        "dim1_valid_components": {
            "value": g1_val,
            "table1_valid_value": len(t1_valid_comps),
            "threshold": ">= 12",
            "pass": g1_pass,
        },
        "dim2_substantive_requirements": {
            "value": g2_val,
            "table1_value": len(t1_sub_reqs),
            "threshold": ">= 80",
            "pass": g2_pass,
        },
        "dim3_requirement_semantic_richness": {
            "avg_word_count": g3_wc,
            "condition_ratio": g3_cond,
            "table1_avg_word_count": t1_richness["avg_word_count"],
            "table1_condition_ratio": t1_richness["condition_ratio"],
            "threshold": "avg_word_count >= 15 AND condition_ratio >= 0.40",
            "pass": g3_pass,
        },
        "dim4_effective_cpp_functions": {
            "value": g4_val,
            "table1_value": len(t1_non_trivial_funcs),
            "trivial_filtered_count": len(valid_trivial_funcs),
            "threshold": ">= 250",
            "pass": g4_pass,
        },
        "dim5_cross_function_dispersion": {
            "value": g5_val,
            "threshold": ">= 0.35 (on 20-req sample)",
            "pass": g5_pass,
        },
        "dim6_deleaked_bm25_func_map": {
            "value": g6_val,
            "threshold": "<= 0.55 (masked function-level MAP)",
            "pass": g6_pass,
        },
    }

    gate_bools = [g["pass"] for g in gates.values()]
    if all(b is True for b in gate_bools):
        overall_verdict = "GO"
    elif any(b is None for b in gate_bools):
        overall_verdict = "PENDING_STAGE0_MANUAL_SAMPLE"
    else:
        failed_count = sum(1 for b in gate_bools if b is False)
        overall_verdict = "NO_GO" if failed_count >= 2 else "CONDITIONAL_REVIEW"

    # Summarize trivial filter reasons
    trivial_reason_counts: dict[str, int] = defaultdict(int)
    for f in valid_trivial_funcs:
        trivial_reason_counts[f.trivial_reason or "unknown"] += 1

    report = {
        "metadata": {
            "repository": "https://github.com/nasa/fprime",
            "license": "Apache-2.0",
            "release_tag": release_tag,
            "commit_sha": commit_sha,
            "audit_scope": "Svc/ (excluding Subtopologies/, Ports/, Interfaces/, Types/, test/, ut/, *Ac.*)",
        },
        "overall_verdict": overall_verdict,
        "gate_summary": gates,
        "overall_svc_valid_stats": {
            "scanned_sdd_components": len(all_component_reports),
            "valid_components_count": len(valid_components),
            "total_cpp_files": sum(c["cpp_file_count"] for c in valid_components),
            "total_cpp_ncloc": sum(c["cpp_ncloc"] for c in valid_components),
            "total_parsed_funcs": len(all_funcs),
            "non_trivial_funcs": len(valid_non_trivial_funcs),
            "trivial_funcs_filtered": len(valid_trivial_funcs),
            "trivial_filter_breakdown": dict(trivial_reason_counts),
            "raw_reqs_extracted": len(all_reqs),
            "substantive_reqs": len(valid_sub_reqs),
            "excluded_reqs": len(valid_excl_reqs),
            "requirement_richness": overall_richness,
        },
        "table1_core_subset_stats": {
            "valid_components_count": len(t1_valid_comps),
            "components": [c["component"] for c in t1_valid_comps],
            "total_cpp_files": sum(c["cpp_file_count"] for c in t1_valid_comps),
            "total_cpp_ncloc": sum(c["cpp_ncloc"] for c in t1_valid_comps),
            "non_trivial_funcs": len(t1_non_trivial_funcs),
            "substantive_reqs": len(t1_sub_reqs),
            "requirement_richness": t1_richness,
        },
        "cross_function_dispersion_20req": dispersion_report,
        "bm25_baseline_probe": bm25_report,
        "excluded_requirements_log": [
            {
                "component": r.component,
                "req_id": r.req_id,
                "reason": r.excluded_reason,
                "raw_text": r.raw_text,
            }
            for r in valid_excl_reqs
        ],
        "component_breakdown": all_component_reports,
    }

    output_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


def main() -> None:
    ap = argparse.ArgumentParser(description="Stage 0 Quality Gate Audit for NASA FPrime-TLR")
    ap.add_argument("--repo-root", type=pathlib.Path, required=True)
    ap.add_argument("--output", type=pathlib.Path, required=True)
    ap.add_argument("--manual-audit", type=pathlib.Path, default=None)
    ap.add_argument("--dump-sample20", type=pathlib.Path, default=None)
    ap.add_argument("--release-tag", default="v4.4.2")
    ap.add_argument("--commit-sha", default="f22ce8f2f2943e641d454e9daa7f129e6c878d32")
    args = ap.parse_args()

    report = run_audit(
        repo_root=args.repo_root,
        output_path=args.output,
        manual_audit_path=args.manual_audit,
        sample_out_path=args.dump_sample20,
        release_tag=args.release_tag,
        commit_sha=args.commit_sha,
    )
    print("=== Stage 0 Quality Audit Summary ===")
    print(f"Overall Verdict: {report['overall_verdict']}")
    print(json.dumps(report["gate_summary"], indent=2, ensure_ascii=False))
    print("\n--- Overall Valid Svc Stats ---")
    print(json.dumps(report["overall_svc_valid_stats"], indent=2, ensure_ascii=False))
    print("\n--- Table 1 Core Subset Stats ---")
    print(json.dumps(report["table1_core_subset_stats"], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

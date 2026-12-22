#!/usr/bin/env python3
"""Verify a downloaded FPrime-TLR dataset release using only the standard library."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from pathlib import Path


FUNCTION_HEADER = ("req_id", "func_id", "link_role", "subgraph_group_id", "evidence_source", "confidence")
FILE_HEADER = ("req_id", "file_path")
DESIGN_HEADER = ("req_id", "design_id", "evidence_source", "confidence")
EXPECTED_COMMIT = "f22ce8f2f2943e641d454e9daa7f129e6c878d32"
EXPECTED_COUNTS = {"requirements": 138, "functions": 344, "designs": 547}
EXPECTED_LINK_COUNTS = {"functions": 858, "files": 163, "direct_designs": 156}
EXPECTED_VERSION = "1.0.0"
EXPECTED_COMPONENTS = 20
FUNCTION_ROLES = {"primary_entry", "core_helper"}
CONFIDENCES = {"confirmed"}
CJK = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")


def fail(message: str) -> None:
    raise ValueError(message)


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def rows(path: Path, header: tuple[str, ...]):
    with path.open(newline="", encoding="utf-8") as stream:
        reader = csv.reader(stream)
        actual = tuple(next(reader, []))
        if actual != header:
            fail(f"{path}: wrong header")
        result = [tuple(row) for row in reader]
    if len({row[:2] for row in result}) != len(result):
        fail(f"{path}: duplicate pair")
    if any(len(row) != len(header) for row in result):
        fail(f"{path}: wrong field count")
    return result


def source_path(root: Path, relative: str) -> Path:
    code_root = (root / "code_files").resolve()
    path = (code_root / relative).resolve()
    if code_root not in path.parents or not path.is_file():
        fail(f"missing source snapshot: {relative}")
    return path


def verify_excerpt(item: dict, root: Path, location: str) -> None:
    path = source_path(root, item["file"])
    if sha256(path) != item["sha256"]:
        fail(f"{location}: source hash mismatch")
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    intervals = item["lines"]
    excerpts = item["excerpts"]
    if len(intervals) != len(excerpts):
        fail(f"{location}: excerpt count mismatch")
    for interval, excerpt in zip(intervals, excerpts, strict=True):
        low, high = interval
        if not (1 <= low <= high <= len(lines)):
            fail(f"{location}: line range out of bounds")
        if "\n".join(lines[low - 1:high]) != excerpt:
            fail(f"{location}: excerpt drift")


def validate_language(evidence: list[dict]) -> None:
    fields = ("reason", "failure_consequence")
    for row in evidence:
        for group in ("functions", "designs", "near_misses"):
            for item in row[group]:
                for field in fields:
                    if field in item and CJK.search(item[field]):
                        fail(f"{row['req_id']}/{group}: non-English explanation")
        for edge in row["edges"]:
            if CJK.search(edge["basis"]):
                fail(f"{row['req_id']}: non-English edge explanation")


def verify_evaluation_scope(root: Path, evidence: list[dict]) -> None:
    with (root / "ground_truth/evaluation_scope.csv").open(newline="", encoding="utf-8") as stream:
        actual = list(csv.DictReader(stream))
    if len(actual) != EXPECTED_COUNTS["requirements"]:
        fail("evaluation scope requirement count mismatch")
    by_req = {row["req_id"]: row for row in evidence}
    expected = []
    for req_id in sorted(by_req):
        row = by_req[req_id]
        functions = [item for item in row["functions"] if item["grade"] == "confirmed"]
        direct = [item for item in row["designs"] if item["grade"] == "confirmed" and item["kind"] == "direct"]
        support = [item for item in row["designs"] if item["kind"] == "support"]
        excluded = row.get("layer_exclusions", {})
        expected.append({"req_id": req_id, "component": row["component"], "num_functions": str(len(functions)),
                         "num_files": str(len({item["file"] for item in functions})), "num_direct_designs": str(len(direct)),
                         "num_support_designs": str(len(support)), "function_evaluable": str(bool(functions)),
                         "file_evaluable": str(bool(functions)), "design_evaluable": str(bool(direct)),
                         "function_status": "excluded" if "function" in excluded else ("covered" if functions else "empty"),
                         "design_status": "excluded" if "design" in excluded else ("covered" if direct else "empty")})
    if actual != expected:
        fail("evaluation scope does not match evidence")


def verify_manifest(root: Path) -> None:
    path = root / "manifest.json"
    if not path.is_file():
        fail("manifest.json is required")
    manifest = load_json(path)
    if manifest.get("dataset") != "FPrime-TLR" or manifest.get("version") != EXPECTED_VERSION or manifest.get("source_commit") != EXPECTED_COMMIT:
        fail("manifest identity mismatch")
    listing = manifest.get("files")
    if not isinstance(listing, dict) or not listing:
        fail("manifest file list is missing")
    actual = {str(item.relative_to(root)) for item in root.rglob("*") if item.is_file() and item.name not in {"manifest.json", "SHA256SUMS"}}
    if set(listing) != actual:
        fail("manifest file list is incomplete")
    for name, expected in listing.items():
        item = root / name
        if not item.is_file() or sha256(item) != expected:
            fail(f"manifest drift: {name}")
    checksum_path = root / "SHA256SUMS"
    if not checksum_path.is_file():
        fail("SHA256SUMS is required")
    checks = {}
    for line in checksum_path.read_text(encoding="utf-8").splitlines():
        digest, separator, name = line.partition("  ")
        if not separator or len(digest) != 64:
            fail("invalid SHA256SUMS row")
        checks[name] = digest
    if checks != listing:
        fail("SHA256SUMS does not match manifest")


def verify(root: Path) -> dict:
    metadata = load_json(root / "metadata.json")
    if metadata.get("dataset_name") != "FPrime-TLR" or metadata.get("version") != EXPECTED_VERSION or metadata.get("status") != "published":
        fail("unexpected dataset name")
    source = metadata["source_repository"]
    if source["commit_sha"] != EXPECTED_COMMIT or source["license"] != "Apache-2.0":
        fail("source provenance mismatch")
    if len(metadata.get("selection_protocol", {}).get("components", [])) != EXPECTED_COMPONENTS:
        fail("component count mismatch")
    requirements = load_jsonl(root / "data/requirements.jsonl")
    functions = load_jsonl(root / "data/code_functions.jsonl")
    designs = load_jsonl(root / "data/design_fpp.jsonl")
    if len(requirements) != EXPECTED_COUNTS["requirements"]:
        fail("requirement count mismatch")
    if len(functions) != EXPECTED_COUNTS["functions"]:
        fail("function count mismatch")
    if len(designs) != EXPECTED_COUNTS["designs"]:
        fail("design count mismatch")
    req = {item["req_id"]: item for item in requirements}
    fn = {item["func_id"]: item for item in functions}
    design = {item["design_id"]: item for item in designs}
    if len(req) != len(requirements) or len(fn) != len(functions) or len(design) != len(designs):
        fail("duplicate entity identifier")
    evidence = load_jsonl(root / "evidence/evidence.jsonl")
    if len(evidence) != len(req) or len({row["req_id"] for row in evidence}) != len(evidence) or set(row["req_id"] for row in evidence) != set(req):
        fail("evidence requirement coverage mismatch")
    if any(row["component"] != req[row["req_id"]]["component"] for row in evidence):
        fail("evidence component mismatch")
    validate_language(evidence)
    function_rows = rows(root / "ground_truth/gt_req2func.csv", FUNCTION_HEADER)
    file_rows = rows(root / "ground_truth/gt_req2file.csv", FILE_HEADER)
    design_rows = rows(root / "ground_truth/gt_req2design.csv", DESIGN_HEADER)
    function_pairs = {(row[0], row[1]) for row in function_rows}
    file_pairs = {(row[0], row[1]) for row in file_rows}
    design_pairs = {(row[0], row[1]) for row in design_rows}
    if len(function_rows) != EXPECTED_LINK_COUNTS["functions"] or len(file_rows) != EXPECTED_LINK_COUNTS["files"] or len(design_rows) != EXPECTED_LINK_COUNTS["direct_designs"]:
        fail("ground-truth link count mismatch")
    if any(row[2] not in FUNCTION_ROLES or row[5] not in CONFIDENCES for row in function_rows):
        fail("invalid function link vocabulary")
    if any(not row[3] for row in function_rows):
        fail("missing function subgraph group")
    if any(row[3] not in CONFIDENCES for row in design_rows):
        fail("invalid design confidence vocabulary")
    expected_files = {(req_id, fn_id and fn[fn_id]["file_path"]) for req_id, fn_id in function_pairs}
    if file_pairs != expected_files:
        fail("function-to-file projection is not closed")
    confirmed_functions = {(row["req_id"], item["func_id"]) for row in evidence for item in row["functions"] if item["grade"] == "confirmed"}
    confirmed_designs = {(row["req_id"], item["design_id"]) for row in evidence for item in row["designs"] if item["grade"] == "confirmed" and item["kind"] == "direct"}
    if function_pairs != confirmed_functions:
        fail("function ground truth does not match confirmed evidence")
    if design_pairs != confirmed_designs:
        fail("design ground truth does not match direct evidence")
    for row in evidence:
        component = req[row["req_id"]]["component"]
        selected = {item["func_id"] for item in row["functions"] if item["grade"] == "confirmed"}
        for item in row["functions"]:
            target = fn.get(item["func_id"])
            if target is None or target["component"] != component:
                fail(f"{row['req_id']}: function component boundary")
            verify_excerpt(item, root, f"{row['req_id']}/{item['func_id']}")
        for item in row["designs"]:
            target = design.get(item["design_id"])
            if target is None or target["component"] != component:
                fail(f"{row['req_id']}: design component boundary")
            verify_excerpt(item, root, f"{row['req_id']}/{item['design_id']}")
        for item in row["near_misses"]:
            verify_excerpt(item, root, f"{row['req_id']}/{item['id']}")
        for edge in row["edges"]:
            if edge["src"] not in selected or edge["dst"] not in selected:
                fail(f"{row['req_id']}: edge endpoint is not selected")
            verify_excerpt(edge["src_evidence"], root, f"{row['req_id']}/edge/src")
            verify_excerpt(edge["dst_evidence"], root, f"{row['req_id']}/edge/dst")
    if any(row[0] not in req or row[1] not in fn for row in function_rows):
        fail("unknown function link")
    if any(row[0] not in req or row[1] not in design for row in design_rows):
        fail("unknown design link")
    for item in functions:
        path = source_path(root, item["file_path"])
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        if not (1 <= item["start_line"] <= item["end_line"] <= len(lines)):
            fail(f"function source bounds invalid: {item['func_id']}")
    for item in designs:
        path = source_path(root, item["source_file"])
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        if not (1 <= item["start_line"] <= len(lines)):
            fail(f"design source bounds invalid: {item['design_id']}")
    verify_evaluation_scope(root, evidence)
    verify_manifest(root)
    return {"status": "passed", "requirements": len(req), "functions": len(fn), "designs": len(design),
            "links": {"functions": len(function_rows), "files": len(file_rows), "direct_designs": len(design_rows)}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.dataset_dir.resolve()), sort_keys=True))
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
        parser.exit(1, f"verification failed: {error}\n")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Create the layer-specific evaluation scope from final evidence."""

import argparse
import csv
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = [json.loads(line) for line in args.evidence.read_text(encoding="utf-8").splitlines() if line.strip()]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fields = ["req_id", "component", "num_functions", "num_files", "num_direct_designs", "num_support_designs",
              "function_evaluable", "file_evaluable", "design_evaluable", "function_status", "design_status"]
    with args.output.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for row in sorted(rows, key=lambda item: item["req_id"]):
            functions = [item for item in row["functions"] if item["grade"] == "confirmed"]
            direct = [item for item in row["designs"] if item["grade"] == "confirmed" and item["kind"] == "direct"]
            support = [item for item in row["designs"] if item["kind"] == "support"]
            excluded = row.get("layer_exclusions", {})
            function_status = "excluded" if "function" in excluded else ("covered" if functions else "empty")
            design_status = "excluded" if "design" in excluded else ("covered" if direct else "empty")
            writer.writerow({"req_id": row["req_id"], "component": row["component"], "num_functions": len(functions),
                             "num_files": len({item["file"] for item in functions}), "num_direct_designs": len(direct),
                             "num_support_designs": len(support), "function_evaluable": bool(functions),
                             "file_evaluable": bool(functions), "design_evaluable": bool(direct),
                             "function_status": function_status, "design_status": design_status})


if __name__ == "__main__":
    main()

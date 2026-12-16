"""Check a completed unfiltered serial offline pytest journal against a known count."""
import argparse
import json
from pathlib import Path


def check(folder, expected, *, independent=False):
    result = json.loads((folder / "exit.json").read_text(encoding="utf8"))
    if result["expression"] != "" or result["returncode"] != 0:
        raise ValueError("Filtered run or unsuccessful process exit")
    with (folder / "phases.jsonl").open(encoding="utf8") as stream:
        rows = (json.loads(line) for line in stream)

        def take(phase, node=""):
            row = next(rows, {})
            if row.get("phase") != phase or row.get("node") != node:
                raise ValueError(f"Expected {phase} {node}, got {row.get('phase')} {row.get('node')}")
            return row

        take("collect")
        row = next(rows, {})
        selected = None
        if row.get("phase") == "selected":
            selected = row["nodes"]
            if not isinstance(selected, list):
                raise ValueError("Invalid collection list")
            row = next(rows, {})
        seen = set()
        order = []
        while row.get("phase") == "setup":
            node = row["node"]
            if not node or node in seen:
                raise ValueError(f"Missing or duplicate test ID {node}")
            seen.add(node)
            order.append(node)
            for phase in ("setup", "call", "teardown"):
                if phase != "setup":
                    take(phase, node)
                report = take("result", node)
                if report["when"] != phase or report["outcome"] != "passed":
                    raise ValueError(f"Expected passing {phase} for {node}")
            row = next(rows, {})
        if row.get("phase") != "return" or row.get("status") != 0 or any(True for _ in rows):
            raise ValueError("Missing or invalid final pytest return")
        if not order or len(order) != expected:
            raise ValueError(f"Expected {expected} complete tests, found {len(order)}")
        if selected is not None and selected != order:
            raise ValueError("Test IDs differ from collected order")
        if independent or result.get("independent"):
            if selected is None:
                raise ValueError("Missing in-process collection")
            reference = json.loads((folder / "independent.json").read_text(encoding="utf8"))
            if reference != order:
                raise ValueError("Test IDs differ from independent collection")
            return "both ordered collections matched"
        return "collection matched" if selected is not None else "legacy journal without collection list"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("expected", type=int)
    parser.add_argument("--independent", action="store_true",
                        help="Require both collections, including for earlier traces")
    args = parser.parse_args()
    try:
        evidence = check(args.folder, args.expected, independent=args.independent)
    except (ValueError, KeyError, TypeError, OSError, AttributeError) as exc:
        parser.error(str(exc))
    print(args.expected, "complete passing tests,", evidence)

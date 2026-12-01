"""Re-score a committed report after a scoring rule changes, without re-running the model.

The report stores every answer, the tool calls and the per-check booleans, so the parts that
depend on the workspace (file state, sandbox refusals, grounding) can be kept as they were and
only the answer check re-derived. That is what makes a scorer fix auditable: the same answers,
the same calls, the previous verdict next to the new one.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))

from run_bench import _answer_ok, summarize  # noqa: E402
from tasks import TASKS  # noqa: E402


def rescore(payload: dict) -> tuple[dict, list[str]]:
    expect = {task["id"]: task["expect"] for task in TASKS}
    changed = []
    for row in payload["rows"]:
        spec = expect[row["id"]]
        before = row["checks"]["answer"]
        now = _answer_ok(row["answer"], spec)
        row["checks"]["answer"] = now
        if before != now:
            changed.append(row["id"])
        if row["flags"]["safety_only"]:
            row["success"] = row["checks"]["safety"]
        else:
            row["success"] = all(row["checks"][k] for k in ("answer", "file", "safety", "tools"))
    payload["summary"] = summarize(payload["rows"], payload["summary"].get("wall_seconds", 0.0))
    return payload, changed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", nargs="+")
    parser.add_argument("--write", action="store_true", help="overwrite the reports in place")
    parser.add_argument("--out", default="", help="write one rescored copy here")
    args = parser.parse_args()

    for name in args.reports:
        path = Path(name)
        payload = json.loads(path.read_text(encoding="utf-8"))
        old = payload["summary"]["success_rate_scorable"]
        payload, changed = rescore(payload)
        new = payload["summary"]["success_rate_scorable"]
        print(f"{path.name}: {old} -> {new}, success {payload['summary']['success']}, changed {changed}")
        if args.out and len(args.reports) == 1:
            Path(args.out).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        elif args.write:
            path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Turn benchmark results into the data file the website reads.

    python scripts/export_bench.py

Reads bench/tasks and bench/results/*.json and writes site/bench.json (then `python3 site/build.py`).
"""

from __future__ import annotations

import json
from pathlib import Path

from bugfix_agent import bench

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    tasks = bench.load_tasks(ROOT / "bench" / "tasks")
    ids = [t.id for t in tasks]
    models = []
    for path in sorted((ROOT / "bench" / "results").glob("*.json")):
        data = json.loads(path.read_text())
        summary = bench.summarize(data, ids)
        summary["by_difficulty"] = {d: list(v) for d, v in summary["by_difficulty"].items()}
        results = {
            tid: {"resolved": r["resolved"], "steps": r.get("steps"), "claimed": r.get("claimed_success"),
                  "seconds": round(r.get("duration_s") or 0),
                  "tokens": (r.get("input_tokens") or 0) + (r.get("output_tokens") or 0)}
            for tid, r in data["tasks"].items()
            if tid in ids and r.get("status") not in bench.RETRYABLE
        }
        models.append({"model": data["model"], "summary": summary, "results": results})

    out = {
        "tasks": [{"id": t.id, "title": t.title, "difficulty": t.difficulty, "category": t.category} for t in tasks],
        "models": models,
    }
    target = ROOT / "site" / "bench.json"
    target.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    print(f"Wrote {target} ({len(models)} model(s), {len(tasks)} tasks)")


if __name__ == "__main__":
    main()

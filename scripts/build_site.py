"""Copy published results into docs/data/ for the GitHub Pages site.

  python3 scripts/build_site.py      (run after build_results.py)
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
OUT = ROOT / "docs" / "data"

FIELDS = ["id", "family", "kind", "basis", "grade", "verdict", "note", "citing", "citing_art",
          "target", "target_art", "target_deleted_on", "fix_scheduled", "saving_clause",
          "decree_quote", "quote", "theorem", "citing_url", "target_url"]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = json.loads((RESULTS / "errors.json").read_text(encoding="utf-8"))
    slim = [{k: r[k] for k in FIELDS if r.get(k)} for r in rows]
    (OUT / "errors.json").write_text(
        json.dumps(slim, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    summary = json.loads((RESULTS / "summary.json").read_text(encoding="utf-8"))
    (OUT / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    refs = json.loads((RESULTS / "refs_summary.json").read_text(encoding="utf-8"))
    summary["refs"] = {k: refs[k] for k in ("ref_date", "act_count", "totals", "external", "internal")}
    (OUT / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"docs/data/errors.json: {len(slim)} rows")


if __name__ == "__main__":
    main()

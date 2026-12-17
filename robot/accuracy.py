"""ShelfCheck Slice 2 (T-2.5): accuracy harness.

Runs every seeded layout end-to-end from the CLI — scene build (if the
environment does not exist yet), YOLO count loop, compare — and records
the accuracy:

    accuracy = layouts counted exactly / layouts audited

Target: >= 90% counted exactly (i.e. 5/5 layouts, since there are 5;
4/5 = 80% is below target). If below target, the harness reports the
miss with the fix attempted (threshold / class prompt / scene spacing)
— the claim is NEVER changed to fit the number.

Runs serially (one layout at a time): the VM is 2 vCPU / ~2.3 GB
effective RAM and each count run holds a live MuJoCo sim. A layout
whose scene build or count run raises is recorded as a failure for
that layout (status "error", not "exact") and the harness moves on.

Outputs (timestamped, L-1):
- docs/slice2-accuracy-<ts>.json — per-layout results + the accuracy.
- docs/slice2-accuracy-<ts>.md — human-readable table for the same run.
  The summary is written to a timestamped file, never overwriting a
  committed summary (L-1, QA T-2.6 — the old code rewrote the single
  docs/slice2-accuracy.md on every run).

Usage:
    robot/.venv/bin/python robot/accuracy.py [--layouts a,b,c]
    robot/.venv/bin/python robot/accuracy.py --layouts aisle-3-shelf-a
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layouts  # noqa: E402
import build_scene  # noqa: E402
import count_loop  # noqa: E402
import compare  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ALL_LAYOUTS = [
    "aisle-3-shelf-a",
    "aisle-3-shelf-b",
    "aisle-3-shelf-c",
    "aisle-4-shelf-a",
    "aisle-5-shelf-a",
]
TARGET_ACCURACY = 0.90


def ts() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def run_layout(layout_id: str) -> dict:
    """Build (if needed) -> count -> compare for one layout."""
    started = ts()
    result = {"layout_id": layout_id, "started_at_utc": started}
    try:
        # build() is idempotent: an existing environment is reused and
        # matching primitives/twins are skipped, so this also completes
        # a scene whose earlier build was interrupted.
        print(f"[accuracy] {layout_id}: building scene (if needed) ...")
        build_scene.build(layout_id, rebuild=False)
        result["scene_built"] = True
    except SystemExit as exc:
        result.update({"status": "error", "stage": "build",
                       "error": str(exc)})
        print(f"[accuracy] {layout_id}: scene build FAILED: {exc}")
        return result
    except Exception as exc:  # noqa: BLE001
        result.update({"status": "error", "stage": "build",
                       "error": repr(exc)})
        print(f"[accuracy] {layout_id}: scene build FAILED: {exc!r}")
        return result

    try:
        log = count_loop.run(layout_id, count_loop.DEFAULT_CONF)
        result["count_evidence"] = os.path.basename(
            f"slice2-count-{layout_id}-{log['started_at_utc']}.json")
        result["counted"] = log["counted"]
        result["expected"] = log["expected"]
        result["cartons_missed"] = log["cartons_missed"]
    except SystemExit as exc:
        result.update({"status": "error", "stage": "count",
                       "error": str(exc)})
        print(f"[accuracy] {layout_id}: count loop FAILED: {exc}")
        return result
    except Exception as exc:  # noqa: BLE001
        result.update({"status": "error", "stage": "count",
                       "error": repr(exc)})
        print(f"[accuracy] {layout_id}: count loop FAILED: {exc!r}")
        return result

    try:
        count_path = os.path.join(
            REPO, "docs", result["count_evidence"])
        cmp_result = compare.compare_layout(layout_id, count_path)
        result["compare_evidence"] = os.path.basename(
            cmp_result["evidence_path"])
        result["status"] = "exact" if cmp_result["status"] == "PASS" else "mismatch"
        result["exceptions"] = cmp_result["exceptions"]
    except SystemExit as exc:
        result.update({"status": "error", "stage": "compare",
                       "error": str(exc)})
        print(f"[accuracy] {layout_id}: compare FAILED: {exc}")
        return result
    except Exception as exc:  # noqa: BLE001
        result.update({"status": "error", "stage": "compare",
                       "error": repr(exc)})
        print(f"[accuracy] {layout_id}: compare FAILED: {exc!r}")
        return result
    result["finished_at"] = ts()
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--layouts", default=",".join(ALL_LAYOUTS),
                    help="comma-separated layout ids (default: all 5)")
    args = ap.parse_args()
    layout_ids = [s.strip() for s in args.layouts.split(",") if s.strip()]
    for layout_id in layout_ids:
        path = os.path.join(REPO, "fixtures", "layouts", f"{layout_id}.json")
        if not os.path.exists(path):
            raise SystemExit(f"unknown layout: {layout_id} (no {path})")

    started = ts()
    print(f"[accuracy] harness started {started}; layouts: {layout_ids}")
    results = [run_layout(layout_id) for layout_id in layout_ids]

    exact = sum(1 for r in results if r.get("status") == "exact")
    total = len(results)
    accuracy = exact / total if total else 0.0
    summary = {
        "script": "robot/accuracy.py",
        "started_at_utc": started,
        "finished_at": ts(),
        "target_accuracy": TARGET_ACCURACY,
        "layouts_audited": total,
        "layouts_exact": exact,
        "accuracy": round(accuracy, 3),
        "target_met": accuracy >= TARGET_ACCURACY,
        "results": results,
    }
    out_path = os.path.join(REPO, "docs", f"slice2-accuracy-{started}.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    lines = [
        "# Slice 2 — accuracy harness",
        "",
        f"Run: {started} UTC. Target: >= {int(TARGET_ACCURACY * 100)}% "
        f"layouts counted exactly.",
        "",
        "| Layout | Cartons | Expected | Counted | Status |",
        "|--------|--------:|---------:|--------:|--------|",
    ]
    for r in results:
        exp = sum((r.get("expected") or {}).values())
        got = sum((r.get("counted") or {}).values())
        total_cartons = exp or "-"
        lines.append(f"| {r['layout_id']} | {total_cartons} | {exp or '-'} | "
                     f"{got if r.get('counted') is not None else '-'} | "
                     f"{r.get('status', '?')} |")
    lines += [
        "",
        f"**Accuracy: {exact}/{total} = {accuracy:.0%}** — "
        f"{'TARGET MET' if accuracy >= TARGET_ACCURACY else 'BELOW TARGET'}.",
        "",
    ]
    for r in results:
        if r.get("status") != "exact":
            lines.append(f"- {r['layout_id']}: {r.get('status')} "
                         f"(stage: {r.get('stage', 'count/compare')}) — "
                         f"missed: {r.get('cartons_missed') or r.get('error')}")
            for exc in r.get("exceptions") or []:
                # Exceptions are per-carton or per-SKU stock-variance;
                # format_exception handles both (carton_id assumption
                # crashed on the first real mismatch).
                lines.append(f"  - {compare.format_exception(exc)}")
    lines.append("")
    lines.append(f"Detail: `docs/slice2-accuracy-{started}.json`.")
    # L-1: timestamped summary — never overwrite a committed summary.
    md_path = os.path.join(REPO, "docs", f"slice2-accuracy-{started}.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"[accuracy] {exact}/{total} exact = {accuracy:.0%} "
          f"({'TARGET MET' if accuracy >= TARGET_ACCURACY else 'BELOW TARGET'})")
    print(f"[accuracy] evidence written to {out_path}")
    print(f"[accuracy] summary written to {md_path}")
    return 0 if accuracy >= TARGET_ACCURACY else 1


if __name__ == "__main__":
    raise SystemExit(main())

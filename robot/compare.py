"""ShelfCheck Slice 2 (T-2.4): compare engine + exceptions.

Compares a count run's counted cartons against the fixture's expected
list for one layout and produces the compare table (expected / counted
/ variance / status per SKU) plus the exception list (every missed
carton, with the evidence frames that should have shown it).

Input: a count evidence JSON produced by robot/count_loop.py
(`docs/slice2-count-<layout>-<ts>.json`) and the layout fixture.
Output: timestamped JSON in docs/ (never overwrites committed
evidence, L-1).

A layout is PASS only when counted == expected (separate stock list,
fixtures/stock/ or --stock) for every SKU. Short = missing or detector
miss (indistinguishable from counts alone); over = extra carton vs
stock; balanced short+over = swapped; unbalanced = mixed.

Usage:
    robot/.venv/bin/python robot/compare.py --layout aisle-3-shelf-a
    robot/.venv/bin/python robot/compare.py --layout aisle-3-shelf-a \
        --count docs/slice2-count-aisle-3-shelf-a-20261201T041246Z.json
"""

import argparse
import glob
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layouts  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def ts() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def latest_count_json(layout_id: str) -> str:
    pattern = os.path.join(REPO, "docs", f"slice2-count-{layout_id}-*.json")
    matches = sorted(glob.glob(pattern))
    if not matches:
        raise SystemExit(f"no count evidence found for {layout_id} "
                         f"({pattern}) — run count_loop.py first")
    return matches[-1]


def compare_counts(expected: dict, counted: dict) -> dict:
    """Pure compare: separate stock list vs counted. Detects missing/extra/swapped."""
    table=[]
    for sku in sorted(set(expected)|set(counted)):
        exp,got=int(expected.get(sku,0)),int(counted.get(sku,0)); var=got-exp
        table.append({"sku":sku,"expected":exp,"counted":got,"variance":var,
                      "status":"match" if var==0 else ("short" if var<0 else "over")})
    short=[r for r in table if r["variance"]<0]; over=[r for r in table if r["variance"]>0]
    balanced = short and over and sum(-r["variance"] for r in short)==sum(r["variance"] for r in over)
    kind="match" if not short and not over else ("swapped" if balanced else ("mixed" if short and over else ("missing" if short else "extra")))
    return {"table":table,"kind":kind,"exceptions":[r for r in table if r["variance"]!=0]}

def format_exception(exc: dict) -> str:
    """One-line summary of either exception kind compare_layout builds:
    per-carton "not detected" entries (have carton_id/level/zone) and
    per-SKU stock-variance entries (have expected/counted/variance).
    Summary printing must handle both — assuming carton_id crashed the
    first real mismatch run after the evidence JSON was written."""
    if "carton_id" in exc:
        return (f"{exc['carton_id']} ({exc['sku']}, "
                f"L{exc['level']} {exc['zone']}): {exc['reason']}")
    return (f"{exc['sku']} stock variance: expected {exc['expected']}, "
            f"counted {exc['counted']}, variance {exc['variance']:+d}: "
            f"{exc['reason']}")

def load_stock(layout_id: str, stock_path: str = None) -> dict:
    path=stock_path or os.path.join(REPO,"fixtures","stock",f"{layout_id}.json")
    try:
        with open(path,encoding="utf-8") as f: data=json.load(f)
        return {k:int(v) for k,v in data["stock"].items()}
    except (OSError, KeyError, TypeError, ValueError) as e:
        raise SystemExit(f"stock list unreadable: {path} ({e})")

def compare_layout(layout_id: str, count_path: str, stock_path: str = None) -> dict:
    started = ts()
    fixture_path = os.path.join(REPO, "fixtures", "layouts",
                                f"{layout_id}.json")
    data = layouts.load_layout(fixture_path)
    errors = layouts.validate_layout(data, fixture_path)
    if errors:
        raise SystemExit("fixture invalid:\n" + "\n".join(f"  - {e}" for e in errors))
    with open(count_path, encoding="utf-8") as f:
        count = json.load(f)
    if count.get("layout_id") != layout_id:
        raise SystemExit(f"count JSON is for layout {count.get('layout_id')}, "
                         f"not {layout_id}: {count_path}")

    # Expected stock comes from the SEPARATE stock list, not the
    # shelf-building fixture, so real mismatches can occur.
    expected = load_stock(layout_id, stock_path)
    counted = {k:int(v) for k,v in (count.get("counted") or {}).items()}
    seen = set(count.get("cartons_seen") or [])
    all_ids = {c["id"] for c in data["cartons"]}
    missed_ids = sorted(all_ids - seen)

    cmp_result = compare_counts(expected, counted)
    table = cmp_result["table"]

    # Evidence frames: the count run's raw frames (one per waypoint).
    frames_dir = None
    frame_files = []
    for frame in count.get("frames") or []:
        frame_files.append(frame.get("raw_frame"))
    count_name = os.path.basename(count_path)
    frames_dirname = "slice2-frames-" + count_name[len("slice2-count-"):-len(".json")]
    frames_dir = os.path.join(REPO, "docs", frames_dirname)

    exceptions = []
    for carton_id in missed_ids:
        carton = next(c for c in data["cartons"] if c["id"] == carton_id)
        exceptions.append({
            "carton_id": carton_id,
            "sku": carton["sku"],
            "level": int(carton["level"]),
            "zone": carton["zone"],
            "shelf_x_m": float(carton["x"]),
            "reason": "not detected in any frame (no YOLO detection "
                      "covered its predicted interval)",
            "evidence_frames": frame_files,
            "evidence_frames_dir": frames_dirname,
        })

    for row in cmp_result["exceptions"]:
        exceptions.append({"sku":row["sku"],"expected":row["expected"],
            "counted":row["counted"],"variance":row["variance"],
            "reason":"stock variance vs separate stock list (short may be missing carton or detector miss)",
            "evidence_frames":frame_files,"evidence_frames_dir":frames_dirname})
    exact = cmp_result["kind"]=="match" and not missed_ids
    result = {
        "script": "robot/compare.py",
        "layout_id": layout_id,
        "started_at_utc": started,
        "count_evidence": os.path.basename(count_path),
        "environment_uuid": count.get("environment_uuid"),
        "compare_table": table,
        "expected_total": sum(expected.values()),
        "counted_total": sum(counted.values()),
        "variance_total": sum(counted.values()) - sum(expected.values()),
        "exceptions": exceptions,
        "exception_count": len(exceptions),
        "mismatch_kind": cmp_result["kind"],
        "stock_source": (stock_path or f"fixtures/stock/{layout_id}.json") + " (separate stock list)",
        "status": "PASS" if exact else "FAIL",
        "frames_dir": frames_dirname,
    }
    out_path = os.path.join(
        REPO, "docs", f"slice2-compare-{layout_id}-{started}.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    print(f"[compare] {layout_id}: expected {result['expected_total']}, "
          f"counted {result['counted_total']}, "
          f"exceptions {len(exceptions)} -> {result['status']}")
    for row in table:
        print(f"[compare]   {row['sku']}: expected {row['expected']}, "
              f"counted {row['counted']}, variance {row['variance']} "
              f"({row['status']})")
    for exc in exceptions:
        print(f"[compare]   EXCEPTION {format_exception(exc)}")
    print(f"[compare] evidence written to {out_path}")
    result["evidence_path"] = out_path
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--layout", required=True)
    ap.add_argument("--stock", default=None, help="stock list JSON (default fixtures/stock/<layout>.json)")
    ap.add_argument("--count", default=None,
                    help="count evidence JSON (default: latest for the layout)")
    args = ap.parse_args()
    count_path = args.count or latest_count_json(args.layout)
    print(f"[compare] using count evidence {os.path.basename(count_path)}")
    result = compare_layout(args.layout, count_path, args.stock)
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())

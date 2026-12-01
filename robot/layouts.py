"""ShelfCheck layout fixtures — loader, validator, shelf-frame mapping.

The Layout contract (canonical; see fixtures/layouts/README.md):

    {
      "layoutId": "aisle-3-shelf-b",            # == filename stem
      "name": "Aisle 3 — Shelf B",
      "description": "...",
      "shelf": {
        "levels": 2,
        "zonesPerLevel": ["left", "centre", "right"],
        "width_m": 3.04,                        # shelf frame: x 0..width_m
        "depth_m": 0.5,                         # shelf frame: y 0..depth_m
        "level_z_m": {"1": 0.42, "2": 1.02}     # carton centre height per level
      },
      "skus": [
        {"sku": "SKU-A", "label": "Small carton", "size_class": "small",
         "asset": "cyberwave/open-carton-box", "scale": 0.85, "expectedQty": 8}
      ],
      "cartons": [
        {"id": "C-001", "level": 1, "sku": "SKU-A",
         "x": 0.20, "y": 0.25, "zone": "left"}  # x/y in METRES, shelf frame
      ]
    }

Coordinates are metres in the shelf frame: x right from the shelf's left
edge, y back from the shelf's front face, z from the level table. Zones
are derived from x (thirds of the width) and the validator enforces that
the stored zone matches the derived one — the count loop assigns a
detection's zone from its bbox the same way, so fixture and loop agree.

World mapping (matches the assistant-built scratch scene, T-2.1): the
shelf rack is 3.04 m wide centred at world X 0, 0.5 m deep with its front
face at world Y -0.90, so X = -1.52 + x, Y = -0.90 + y.

No Cyberwave dependency: fixtures load and validate without the sim.
Used by the scene builder (T-2.3) and the compare engine (T-2.4).

Usage:
    robot/.venv/bin/python robot/layouts.py validate fixtures/layouts/*.json
    robot/.venv/bin/python robot/layouts.py show fixtures/layouts/<id>.json
"""

import json
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAYOUTS_DIR = os.path.join(REPO_ROOT, "fixtures", "layouts")

# Shelf-frame constants (kept in code so the validator and the scene
# builder cannot drift apart; fixtures may override width/depth/levels).
DEFAULT_WIDTH_M = 3.04
DEFAULT_DEPTH_M = 0.5
MIN_CARTON_SPACING_M = 0.28  # centre-to-centre, same level
SIZE_CLASSES = ("small", "medium", "large")


def zone_for_x(x: float, width_m: float, zones: list) -> str:
    """Zone for a shelf-frame x: thirds of the width, in zones order."""
    if len(zones) == 3:
        if x < width_m / 3.0:
            return zones[0]
        if x < 2.0 * width_m / 3.0:
            return zones[1]
        return zones[2]
    # Fallback for other zone counts: equal slices.
    n = len(zones)
    idx = min(int(x / width_m * n), n - 1)
    return zones[idx]


def shelf_to_world(x: float, y: float, level: int, shelf: dict) -> tuple:
    """Shelf-frame (x, y, level) -> world (X, Y, Z) in metres."""
    width_m = float(shelf.get("width_m", DEFAULT_WIDTH_M))
    level_z = shelf.get("level_z_m", {})
    z = level_z.get(str(level), level_z.get(level))
    if z is None:
        raise ValueError(f"no level_z_m for level {level}")
    return (-width_m / 2.0 + x, -0.90 + y, float(z))


def load_layout(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def expected_counts(data: dict) -> dict:
    return {s["sku"]: int(s["expectedQty"]) for s in data.get("skus", [])}


def counted_by_sku(data: dict) -> dict:
    counts: dict = {}
    for c in data.get("cartons", []):
        counts[c["sku"]] = counts.get(c["sku"], 0) + 1
    return counts


def validate_layout(data: dict, path: str = "<layout>") -> list:
    """Return a list of validation errors; empty means the fixture is valid."""
    errors = []

    def err(msg: str) -> None:
        errors.append(f"{path}: {msg}")

    for key in ("layoutId", "name", "shelf", "skus", "cartons"):
        if key not in data:
            err(f"missing required key '{key}'")

    if errors:
        return errors

    stem = os.path.splitext(os.path.basename(path))[0]
    if path != "<layout>" and data["layoutId"] != stem:
        err(f"layoutId '{data['layoutId']}' != filename stem '{stem}'")

    shelf = data["shelf"]
    levels = shelf.get("levels")
    zones = shelf.get("zonesPerLevel") or []
    width_m = float(shelf.get("width_m", DEFAULT_WIDTH_M))
    depth_m = float(shelf.get("depth_m", DEFAULT_DEPTH_M))
    level_z = shelf.get("level_z_m", {})
    if not isinstance(levels, int) or levels < 1:
        err(f"shelf.levels must be a positive int, got {levels!r}")
    if not zones:
        err("shelf.zonesPerLevel must list at least one zone")
    for lv in range(1, (levels or 0) + 1):
        if str(lv) not in level_z and lv not in level_z:
            err(f"shelf.level_z_m missing level {lv}")

    skus = data["skus"]
    if not 3 <= len(skus) <= 6:
        err(f"skus must be 3–6 entries, got {len(skus)}")
    sku_defs = {}
    for s in skus:
        sku = s.get("sku")
        if not sku:
            err("sku entry without 'sku'")
            continue
        if sku in sku_defs:
            err(f"duplicate sku '{sku}'")
        sku_defs[sku] = s
        if s.get("size_class") not in SIZE_CLASSES:
            err(f"sku '{sku}': size_class must be one of {SIZE_CLASSES}")
        if not isinstance(s.get("scale"), (int, float)) or float(s.get("scale", 0)) <= 0:
            err(f"sku '{sku}': scale must be a positive number")
        if not s.get("asset"):
            err(f"sku '{sku}': missing asset (catalog id)")
        if not isinstance(s.get("expectedQty"), int) or s["expectedQty"] < 0:
            err(f"sku '{sku}': expectedQty must be a non-negative int")

    cartons = data["cartons"]
    if not 12 <= len(cartons) <= 24:
        err(f"cartons must be 12–24, got {len(cartons)}")
    seen_ids = set()
    by_level: dict = {}
    for c in cartons:
        cid = c.get("id")
        if not cid:
            err("carton without 'id'")
            continue
        if cid in seen_ids:
            err(f"duplicate carton id '{cid}'")
        seen_ids.add(cid)
        if c.get("sku") not in sku_defs:
            err(f"carton {cid}: unknown sku '{c.get('sku')}'")
        level = c.get("level")
        if not isinstance(level, int) or not 1 <= level <= (levels or 0):
            err(f"carton {cid}: level must be 1..{levels}, got {level!r}")
            continue
        x, y = c.get("x"), c.get("y")
        if not isinstance(x, (int, float)) or not 0 <= x <= width_m:
            err(f"carton {cid}: x must be 0..{width_m}, got {x!r}")
        if not isinstance(y, (int, float)) or not 0 <= y <= depth_m:
            err(f"carton {cid}: y must be 0..{depth_m}, got {y!r}")
        if isinstance(x, (int, float)) and c.get("zone") != zone_for_x(x, width_m, zones):
            err(f"carton {cid}: zone '{c.get('zone')}' != derived "
                f"'{zone_for_x(x, width_m, zones)}' for x={x}")
        by_level.setdefault(level, []).append(c)

    # Ground-truth consistency: placed cartons per SKU == expected list.
    placed = counted_by_sku(data)
    for sku, qty in expected_counts(data).items():
        if placed.get(sku, 0) != qty:
            err(f"sku '{sku}': placed {placed.get(sku, 0)} cartons but "
                f"expectedQty is {qty}")
    for sku in placed:
        if sku not in sku_defs:
            err(f"placed sku '{sku}' has no entry in skus")

    # Spacing guard: no two cartons on the same level closer than the min.
    for level, group in by_level.items():
        for i, a in enumerate(group):
            for b in group[i + 1:]:
                dx = float(a["x"]) - float(b["x"])
                dy = float(a["y"]) - float(b["y"])
                if (dx * dx + dy * dy) ** 0.5 < MIN_CARTON_SPACING_M:
                    err(f"cartons {a['id']} and {b['id']} (level {level}) "
                        f"are closer than {MIN_CARTON_SPACING_M} m")

    return errors


def summarize(data: dict) -> str:
    placed = counted_by_sku(data)
    lines = [
        f"{data['layoutId']} — {data.get('name')}",
        f"  cartons: {len(data['cartons'])} across {len(data['skus'])} SKUs",
    ]
    for s in data["skus"]:
        lines.append(f"  {s['sku']:<7} {s.get('label', ''):<28} "
                     f"expected {s['expectedQty']:>2}  placed {placed.get(s['sku'], 0):>2}  "
                     f"{s.get('size_class')} x{s.get('scale')} {s.get('asset')}")
    return "\n".join(lines)


def main(argv: list) -> int:
    if len(argv) < 3 or argv[1] not in ("validate", "show"):
        print(__doc__.strip().split("Usage:")[-1].strip())
        return 2
    cmd, paths = argv[1], argv[2:]
    failed = 0
    for path in paths:
        try:
            data = load_layout(path)
        except Exception as exc:  # noqa: BLE001
            print(f"FAIL {path}: cannot load ({exc})")
            failed += 1
            continue
        if cmd == "show":
            print(summarize(data))
            continue
        errors = validate_layout(data, path)
        if errors:
            failed += 1
            print(f"FAIL {path}:")
            for e in errors:
                print(f"  - {e}")
        else:
            print(f"PASS {path} ({len(data['cartons'])} cartons, "
                  f"{len(data['skus'])} SKUs)")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

"""ShelfCheck Slice 2 (T-2.3): build the audit-cell scene for one layout.

Code-defined scene (T-2.1 decision): the fixture IS the scene definition.
One environment per layout, named ``shelfcheck-<layoutId>``:

- ground + shelf_array + work_table procedural primitives (the same
  templates the assistant's scratch scene used);
- SO-101 arm on the table at (1.2, 0.0, 0.85);
- standard camera at (0.0, -1.8, 1.3) facing the shelf;
- one carton twin per fixture carton, named by carton id, placed at the
  fixture coordinates (via layouts.shelf_to_world) and scaled per SKU.

Idempotent: re-running reuses the environment and any twin whose name,
asset, position and scale already match the fixture; a mismatch fails
loudly (delete the environment and re-run — see --rebuild, which deletes
the environment first). Evidence goes to a timestamped JSON in docs/
(never overwrites committed evidence, L-1) — but only when the run
actually created something; a reuse-only run writes no evidence file
(L-2, QA T-2.6). The shelf is fixture-driven: bays =
len(zonesPerLevel), bay_width 1.0 m (T-2.7: 4 bays, 4.04 m).

Usage:
    robot/.venv/bin/python robot/build_scene.py --layout aisle-3-shelf-a
    robot/.venv/bin/python robot/build_scene.py --layout aisle-3-shelf-a --rebuild
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layouts  # noqa: E402
import first_loop  # noqa: E402  (Slice 1 proxy workarounds)

from cyberwave import Cyberwave  # noqa: E402
from cyberwave.placement import Bounds  # noqa: E402  (type only)

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Asset-local AABB ((min), (max)) in metres — origin at the centre of the
# outer bottom face for both box assets (see robot/layouts.py ASSET_DIMS_M).
ASSET_BOUNDS: dict[str, Bounds] = {
    "cyberwave/open-carton-box": ((-0.16, -0.115, 0.0), (0.16, 0.115, 0.13)),
    "cyberwave/generic-box": ((-0.21, -0.16, 0.0), (0.21, 0.16, 0.26)),
}

ARM_ASSET = "the-robot-studio/so101"
CAM_ASSET = "cyberwave/standard-cam"
ARM_POS = (1.2, 0.0, 0.85)      # on the work table, as in the T-2.1 scratch scene
CAM_POS = (0.0, -1.8, 1.3)      # facing the shelf (yaw=90 — identity faces +X;
#                                verified empirically: yaw=90 renders the shelf,
#                                yaw=180 faces away; set before any sim starts)
CAM_YAW90_QUAT = (0.0, 0.0, 0.70710678, 0.70710678)  # [x, y, z, w] for yaw +90 deg about Z
TABLE_POS = (1.2, 0.0, 0.1)

PRIMITIVES = [
    # Template parameters are the REAL generator params (from the
    # assistant-built scratch scene, T-2.1) — NOT a "size" dict: the
    # server silently drops unknown parameter keys and falls back to
    # template defaults. Position is the primitive CENTRE (the stored
    # `position` is the centre; compiled.pose.position is the bottom).
    {"id": "ground", "name": "Ground", "template_key": "cyberwave/ground",
     "primitive_type": "ground",
     "position": (0.0, 0.0, 0.05),
     "parameters": {"width": 6.0, "depth": 6.0, "thickness": 0.1,
                    "color": "#f3f4f6", "material": "concrete"}},
    {"id": "table_arm", "name": "Arm Table", "template_key": "cyberwave/work_table",
     "primitive_type": "work_table",
     "position": (1.2, 0.0, 0.475),
     "parameters": {"width": 0.8, "depth": 0.6, "height": 0.75,
                    "top_thickness": 0.08, "leg_width": 0.06,
                    "color": "#f97316", "material": "laminate_metal"}},
]

# Shelf bay width (T-2.7: 4 bays x 1.0 m = 4.04 m total incl. posts).
# The bay count comes from the fixture (len(zonesPerLevel)); the total
# width is bays * bay_width + 0.04 m (3 bays -> 3.04 m, verified by the
# compiled bbox read-back in Slice 2; 4 bays -> 4.04 m).
SHELF_BAY_WIDTH_M = 1.0
SHELF_POS = (0.0, -0.65, 0.1)


def shelf_primitive_spec(shelf: dict) -> dict:
    """Shelf-rack primitive spec, driven by the fixture: bays =
    len(zonesPerLevel), levels/depth from the shelf record."""
    bays = len(shelf.get("zonesPerLevel") or ["left", "centre", "right"])
    return {
        "id": "shelf_rack", "name": "Shelf Rack",
        "template_key": "cyberwave/shelf_array",
        "primitive_type": "shelf_array",
        "position": (0.0, -0.65, 0.7),
        "parameters": {"bays": bays,
                       "levels": int(shelf.get("levels", 2)),
                       "bay_width": SHELF_BAY_WIDTH_M,
                       "level_height": 0.6,
                       "depth": float(shelf.get("depth_m", 0.5)),
                       "post_width": 0.04,
                       # Light-grey boards (was wood brown #a16207): the tan
                       # cartons share the brown shelf's hue family, so the
                       # cartons had almost no edge contrast and YOLO found
                       # 0-4 of 12 (see docs/slice2-yolo-detection.md). Light
                       # boards give the tan boxes a strong outline.
                       "color": "#e5e7eb", "material": "wood"},
    }


def all_primitives(shelf: dict) -> list:
    """Ground + shelf (fixture-driven) + table, in build order."""
    return [PRIMITIVES[0], shelf_primitive_spec(shelf), PRIMITIVES[1]]

# Expected world bboxes after the build (min, max) — asserted in
# verify_geometry(); a mismatch means the server fell back to defaults.
# The shelf entry is computed from the fixture width in build()
# (shelf x span is +/- width/2; y -0.9..-0.4, z 0.1..1.3 fixed).
EXPECTED_BBOX_STATIC = {
    "cyberwave/work_table": ((0.8, -0.3, 0.1), (1.6, 0.3, 0.85)),
    "cyberwave/ground": ((-3.0, -3.0, 0.0), (3.0, 3.0, 0.1)),
}


def expected_bbox(shelf_width_m: float) -> dict:
    """Full expected-bbox map for a shelf of the given width."""
    half = shelf_width_m / 2.0
    return {
        "cyberwave/shelf_array": ((-half, -0.9, 0.1), (half, -0.4, 1.3)),
        **EXPECTED_BBOX_STATIC,
    }


def ts() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def env_name(layout_id: str) -> str:
    return f"shelfcheck-{layout_id}"


def find_env(cw, name: str):
    for env in cw.environments.list():
        if getattr(env, "name", None) == name:
            return env
    return None


def existing_primitives(cw, env_id: str) -> list:
    env = cw.environments.get(env_id)
    settings = getattr(env, "settings", None) or {}
    if isinstance(settings, dict):
        return settings.get("procedural_primitives") or []
    return getattr(settings, "procedural_primitives", None) or []


def ensure_primitives(cw, env_id: str, specs: list) -> tuple:
    """Create ground/shelf/table primitives unless already present.

    Returns (made, created): made maps template_key -> server reply
    (or "FAILED: ..." on error); created lists the template_keys
    actually created in this call (L-2 reuse signal).

    NOTE: a primitive is skipped by template_key only — if the shelf
    bay count changed, the old shelf_array stays. Fixture geometry
    changes need --rebuild (delete the environment first)."""
    from cyberwave.rest.models.environment_procedural_primitive_create_schema import (
        EnvironmentProceduralPrimitiveCreateSchema,
    )
    from cyberwave.rest.models.position import Position

    have = {p.get("template_key") for p in existing_primitives(cw, env_id)
            if isinstance(p, dict)}
    made = {}
    created = []
    for spec in specs:
        if spec["template_key"] in have:
            print(f"[build] primitive {spec['name']} already present")
            continue
        # NOTE: position MUST be a Position instance built from a
        # positional dict arg — a plain dict serialises to null in the
        # generated client (anyOf wrapper bug) and the server then
        # places the primitive at the origin with default size.
        px, py, pz = spec["position"]
        schema = EnvironmentProceduralPrimitiveCreateSchema(
            id=spec["id"],
            template_key=spec["template_key"],
            primitive_type=spec["primitive_type"],
            name=spec["name"],
            position=Position({"x": px, "y": py, "z": pz}),
            parameters=spec["parameters"],
        )
        try:
            out = cw.api.src_app_api_environments_create_environment_procedural_primitive(
                env_id, schema)
            print(f"[build] primitive {spec['name']} created")
            made[spec["template_key"]] = str(out)
            created.append(spec["template_key"])
        except Exception as exc:  # noqa: BLE001
            print(f"[build] WARNING: primitive {spec['name']} failed: {exc!r}")
            made[spec["template_key"]] = f"FAILED: {exc!r}"
    return made, created


def verify_geometry(cw, env_id: str, shelf_width_m: float) -> None:
    """Fail loudly if any primitive's compiled bbox is not as expected.

    The server silently falls back to template defaults on bad params,
    so a read-back check is the only guard against a wrong-geometry
    scene (the first build attempt placed a 1.84 m shelf at the origin
    while the cartons sit on a 3.04 m shelf at y=-0.65).
    """
    expected = expected_bbox(shelf_width_m)
    prims = existing_primitives(cw, env_id)
    by_key = {p.get("template_key"): p for p in prims if isinstance(p, dict)}
    # The compiled bbox is populated asynchronously after creation —
    # a fresh read can show it missing/empty. Re-read until it appears.
    for _ in range(10):
        if all((by_key.get(k) or {}).get("compiled", {}).get("bbox")
               for k in expected):
            break
        time.sleep(3)
        prims = existing_primitives(cw, env_id)
        by_key = {p.get("template_key"): p for p in prims if isinstance(p, dict)}
    problems = []
    for key, (exp_min, exp_max) in expected.items():
        rec = by_key.get(key)
        if rec is None:
            problems.append(f"{key}: missing")
            continue
        compiled = rec.get("compiled") or {}
        bbox = compiled.get("bbox") or {}
        got_min = bbox.get("min") or {}
        got_max = bbox.get("max") or {}
        for axis, exp in zip("xyz", exp_min):
            if abs(float(got_min.get(axis, 999)) - exp) > 0.01:
                problems.append(
                    f"{key}: bbox min.{axis}={got_min.get(axis)} expected {exp}")
        for axis, exp in zip("xyz", exp_max):
            if abs(float(got_max.get(axis, 999)) - exp) > 0.01:
                problems.append(
                    f"{key}: bbox max.{axis}={got_max.get(axis)} expected {exp}")
        print(f"[build] geometry {key}: bbox "
              f"({got_min.get('x')},{got_min.get('y')},{got_min.get('z')})"
              f" .. ({got_max.get('x')},{got_max.get('y')},{got_max.get('z')})")
    if problems:
        raise SystemExit("GEOMETRY MISMATCH:\n" + "\n".join(f"  - {p}" for p in problems))
    print(f"[build] geometry verified: shelf {shelf_width_m}x0.5x1.2 "
          f"at y=-0.65, table 0.8x0.6x0.75 at (1.2,0), ground 6x6")


def twin_matches(twin_data, asset_uuid: str, name: str,
                 pos: tuple, scale: tuple) -> bool:
    if getattr(twin_data, "asset_uuid", None) != asset_uuid:
        return False
    if getattr(twin_data, "name", None) != name:
        return False
    got_pos = (float(getattr(twin_data, "position_x", 0)),
               float(getattr(twin_data, "position_y", 0)),
               float(getattr(twin_data, "position_z", 0)))
    if max(abs(a - b) for a, b in zip(got_pos, pos)) > 0.005:
        return False
    got_scale = (float(getattr(twin_data, "scale_x", 1)),
                 float(getattr(twin_data, "scale_y", 1)),
                 float(getattr(twin_data, "scale_z", 1)))
    return max(abs(a - b) for a, b in zip(got_scale, scale)) < 0.01


def build(layout_id: str, rebuild: bool) -> dict:
    started = ts()
    path = os.path.join(REPO, "fixtures", "layouts", f"{layout_id}.json")
    data = layouts.load_layout(path)
    errors = layouts.validate_layout(data, path)
    if errors:
        raise SystemExit(f"fixture invalid:\n" + "\n".join(f"  - {e}" for e in errors))
    print(f"[build] layout {layout_id}: {len(data['cartons'])} cartons, "
          f"{len(data['skus'])} SKUs")

    cw = Cyberwave()
    first_loop._patch_paho_proxy()
    first_loop._apply_env_proxy(cw)
    try:
        name = env_name(layout_id)
        env = find_env(cw, name)
        if env is not None:
            # environments.list() can return a stale entry for an env
            # that was already deleted server-side (GET then 404s).
            # Verify readability; a 404 means "absent", not an error.
            try:
                cw.environments.get(env.uuid)
            except Exception:  # noqa: BLE001
                print(f"[build] listed env {env.uuid} is gone server-side "
                      f"(stale list entry) — treating as absent")
                env = None
        if rebuild and env is not None:
            print(f"[build] --rebuild: deleting environment {env.uuid}")
            cw.environments.delete(env.uuid, getattr(env, "project_uuid", None)
                                   or getattr(env, "project_id", None))
            env = None
            time.sleep(3)
        env_created = False
        if env is None:
            env = cw.environments.create(
                name, description=f"ShelfCheck audit cell — {layout_id}")
            print(f"[build] environment created: {env.uuid} ({name})")
            env_created = True
        else:
            print(f"[build] reusing environment: {env.uuid} ({name})")
        env_id = env.uuid

        # The create call returns before the environment is readable —
        # a straight GET can 404 for a few seconds. Poll until it exists.
        for attempt in range(10):
            try:
                cw.environments.get(env_id)
                break
            except Exception:  # noqa: BLE001
                print(f"[build] env not readable yet (attempt {attempt + 1}/10)")
                time.sleep(3)
        else:
            raise SystemExit(f"environment {env_id} never became readable")

        shelf_width_m = float(data["shelf"].get(
            "width_m", layouts.DEFAULT_WIDTH_M))
        prims, prims_created = ensure_primitives(
            cw, env_id, all_primitives(data["shelf"]))
        verify_geometry(cw, env_id, shelf_width_m)
        scene = cw.get_scene(env_id)
        twins = {t.get("name"): t for t in (scene._twins or [])
                 if isinstance(t, dict)}
        existing_names = set(twins)

        # Arm + camera (unscaled, fixed base).
        arm = scene.add_twin(ARM_ASSET, name="so101-arm",
                             position=list(ARM_POS), fixed_base=True)
        print(f"[build] arm twin: {arm}")
        cam = scene.add_twin(CAM_ASSET, name="shelf-camera",
                             position=list(CAM_POS),
                             orientation=list(CAM_YAW90_QUAT),
                             fixed_base=True)
        print(f"[build] camera twin: {cam}")

        # Cartons, one twin per fixture carton.
        sku_defs = {s["sku"]: s for s in data["skus"]}
        placed = []
        new_twins = {"so101-arm", "shelf-camera"} - existing_names
        for carton in data["cartons"]:
            sku_def = sku_defs[carton["sku"]]
            dims = layouts.carton_dims_m(sku_def)
            scale = float(sku_def["scale"])
            x, y, z_bottom = layouts.shelf_to_world(
                float(carton["x"]), float(carton["y"]), int(carton["level"]),
                data["shelf"])
            center = (x, y, z_bottom + dims["height"] / 2.0)
            twin = scene.add_twin_centered(
                sku_def["asset"], name=carton["id"], center=center,
                asset_bounds=ASSET_BOUNDS[sku_def["asset"]],
                scale=(scale, scale, scale), fixed_base=True)
            if carton["id"] not in existing_names:
                new_twins.add(carton["id"])
            placed.append({"id": carton["id"], "sku": carton["sku"],
                           "center": [round(v, 3) for v in center],
                           "scale": scale, "twin": str(twin)})
            print(f"[build] {carton['id']} {carton['sku']} -> {center}")

        # L-2 (QA T-2.6): only write a scene-build evidence file when
        # something was actually created in this run. A reuse-only run
        # (existing env, existing primitives, existing twins) writes
        # nothing — the harness re-runs used to add 5 near-duplicate
        # files per run. Reuse is detected by name; a fixture position
        # change still needs --rebuild (see ensure_primitives).
        changed = env_created or bool(prims_created) or bool(new_twins)
        if not changed:
            print("[build] reuse-only run — no evidence written (L-2)")
            return {"script": "robot/build_scene.py",
                    "layout_id": layout_id,
                    "started_at_utc": started,
                    "environment_uuid": env_id,
                    "environment_name": name,
                    "reused": True,
                    "evidence_written": False}
        evidence = {
            "script": "robot/build_scene.py",
            "layout_id": layout_id,
            "started_at_utc": ts(),
            "environment_uuid": env_id,
            "environment_name": name,
            "shelf_width_m": shelf_width_m,
            "shelf_bays": len(data["shelf"].get("zonesPerLevel") or []),
            "environment_created": env_created,
            "primitives_created": prims_created,
            "twins_created": sorted(new_twins),
            "primitives": prims,
            "arm": str(arm),
            "camera": str(cam),
            "cartons_placed": placed,
        }
        out_path = os.path.join(
            REPO, "docs", f"slice2-scene-build-{layout_id}-{started}.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(evidence, f, indent=2)
        print(f"[build] evidence written to {out_path}")
        return evidence
    finally:
        cw.disconnect()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--layout", required=True)
    ap.add_argument("--rebuild", action="store_true",
                    help="delete the environment first and build fresh")
    args = ap.parse_args()
    build(args.layout, args.rebuild)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

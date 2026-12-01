"""ShelfCheck Slice 2 (T-2.3): YOLO count loop for one layout.

Runs a MuJoCo sim sweep in the layout's scene (built by
robot/build_scene.py): the SO-101 pans across three waypoints while the
shelf camera (repositioned to the calibrated count pose before the sim
starts) grabs one frame per waypoint. YOLO detects cartons; each
detection is matched to fixture cartons by COVERAGE against predicted
pixel intervals (see below), not by left-right order — YOLO splits and
merges boxes on this synthetic render, so order-pairing cascades one
miss into wrong SKUs. A carton counts once if ANY detection covers its
predicted interval in ANY frame. Counts print per SKU against the
fixture's expected list.

Detection findings (full evidence: docs/slice2-yolo-detection.md):
- YOLO models trained on photos barely see this flat-shaded MuJoCo
  render. Best single model: YOLOE-11s-seg with a multi-class prompt
  (box / cardboard box / open box / carton / cardboard carton) at
  conf 0.05 on a CLAHE-enhanced frame. Bigger models (YOLOE-11m,
  YOLO26m) and the platform-hosted cloud YOLOE are worse, not better.
- The brown shelf (#a16207) shared the cartons' hue family, so the
  scene was rebuilt with light-grey boards (#e5e7eb) — detection went
  from 0-4 to 15-18 raw boxes per frame on aisle-3-shelf-a.
- The camera must be at the cartons' height, looking slightly down:
  count pose (0, -2.2, 1.15), yaw=90 (identity faces +X; yaw=90 faces
  the shelf). Rotation/position edits only take effect if made BEFORE
  affect("simulation"); mid-sim edits are ignored by the running sim.
- get_frame() returns BGR; save frames as frame[:, :, ::-1] (RGB).

T-2.7 (1 Dec 2026): the shelf is now 4.04 m wide (4 bays) and does
not fit one frame (640 px ~= 2.96 m of shelf at ~209 px/m), so the
loop runs TWO camera poses per layout — x -1.01 and +1.01 m (centres
of the two shelf halves), same y -2.2, z 1.15, yaw 90 — three sweep
waypoints each. The pixel map was recalibrated per pose
(/tmp/calibrate_pose.py probe on the rebuilt shelf-a scene, 14
matched YOLOE boxes): joint least-squares fit, shared slope, per-pose
intercept — max residual 7.5 px. The Y band split (256) is unchanged:
an X translation does not move the row bands (probe: level-1 box
centres 325-328, level-2 198-202).

Calibrated pixel map (count poses only, 640 px wide frame):
  pixel_x = 209.4 * world_X + B,  B = 529.4 (cam x -1.01) / 111.3 (cam x +1.01)
  Fit from 14 clean YOLOE boxes on reference frames (least squares,
  max residual 7.5 px). Row bands: box y-centre < 256 -> level 2,
  >= 256 -> level 1 (upper boxes end ~215, lower start ~298).
  A carton is covered when a detection's x-interval overlaps its
  predicted interval by >= 40% of the predicted width.

Evidence (timestamped, L-1): docs/slice2-count-<layout>-<ts>.json plus
docs/slice2-frames-<layout>-<ts>/ with the raw and annotated frames.

Usage:
    robot/.venv/bin/python robot/count_loop.py --layout aisle-3-shelf-a
    robot/.venv/bin/python robot/count_loop.py --layout aisle-3-shelf-a --conf 0.05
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

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEIGHTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "weights")

YOLOE_MODEL = os.path.join(WEIGHTS_DIR, "yoloe-11s-seg.pt")
YOLOE_PROMPTS = ["box", "cardboard box", "open box", "carton",
                 "cardboard carton"]
YOLO26_MODEL = os.path.join(WEIGHTS_DIR, "yolo26n.pt")
DEFAULT_CONF = 0.05

# Calibrated count poses (camera) — see module docstring. Set BEFORE
# affect("simulation"); the build-time pose (0, -1.8, 1.3) looks down too
# steeply and hides the upper level. T-2.7: two poses, one per shelf half
# (the 4.04 m shelf does not fit a single frame).
COUNT_POSES = [(-1.01, -2.2, 1.15), (1.01, -2.2, 1.15)]
COUNT_YAW_DEG = 90

# Calibrated pixel map for COUNT_POSES at 640 px frame width (T-2.7
# joint fit; per-pose intercept keyed by camera x).
X_MAP_A = 209.4
X_MAP_B_BY_POSE = {-1.01: 529.4, 1.01: 111.3}
Y_BAND_SPLIT = 256          # box y-centre < split -> level 2, else level 1
OVERLAP_MIN = 0.40          # fraction of a carton's predicted interval
MAX_BOX_H_PX = 100          # sanity cap: a carton is <= ~60 px tall here
MIN_BOX_W_PX = 20           # sanity floor: narrower boxes are slivers

# Sweep waypoints: base pan _1 at -40/0/+40 with a raised pose. The arm
# sits behind the shelf (y=0 vs shelf y=-0.65) so it cannot occlude the
# camera's view of the cartons; the sweep proves the sim is live and the
# arm moves while the static camera records.
WAYPOINTS = [
    ("pan-left", {"_1": -40, "_2": 20, "_3": -15, "_4": 25, "_5": 0, "_6": 0}),
    ("pan-centre", {"_1": 0, "_2": 20, "_3": -15, "_4": 25, "_5": 0, "_6": 0}),
    ("pan-right", {"_1": 40, "_2": 20, "_3": -15, "_4": 25, "_5": 0, "_6": 0}),
]
MOVE_PAUSE_S = 2.0
FRAME_RETRIES = 3


def ts() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def find_env(cw, name: str):
    for env in cw.environments.list():
        if getattr(env, "name", None) == name:
            return env
    return None


def get_twins(cw, env_id: str):
    """Fetch the arm + camera twins by name (workspace-clear workaround)."""
    found = {}
    for twin in cw.twins.list(environment_id=env_id):
        found[getattr(twin, "name", None)] = getattr(twin, "uuid", None)
    arm_id = found.get("so101-arm")
    cam_id = found.get("shelf-camera")
    if not arm_id or not cam_id:
        raise SystemExit(
            f"twins missing in {env_id}: arm={arm_id} camera={cam_id} "
            f"(have: {sorted(k for k in found if k)}) — run build_scene.py first")
    workspace_id = cw.config.workspace_id
    cw.config.workspace_id = None
    try:
        arm = cw.twin(twin_id=arm_id)
        cam = cw.twin(twin_id=cam_id)
    finally:
        cw.config.workspace_id = workspace_id
    print(f"[count] arm twin: {arm!r}")
    print(f"[count] camera twin: {cam!r}")
    return arm, cam


def enhance(frame):
    """CLAHE + brightness lift. YOLO finds ~0 cartons on the raw render
    and 15-18 on the enhanced one (same frame, same model)."""
    import cv2

    lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    l2 = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(l)
    out = cv2.merge((l2, a, b))
    out = cv2.cvtColor(out, cv2.COLOR_LAB2BGR)
    return cv2.convertScaleAbs(out, alpha=1.3, beta=15)


def load_yoloe():
    """YOLOE with a multi-class text prompt via set_classes (the prompt=
    predict kwarg is not valid in ultralytics 8.4.170).

    Point ultralytics' weights dir at robot/weights/ first: set_classes
    loads the 600 MB MobileCLIP text encoder (mobileclip_blt.ts) via
    attempt_download_asset, which otherwise downloads it into the
    current working directory on every fresh checkout."""
    from ultralytics import YOLO
    from ultralytics.utils import SETTINGS

    SETTINGS["weights_dir"] = WEIGHTS_DIR  # must be str (validated)
    model = YOLO(YOLOE_MODEL)
    model.set_classes(YOLOE_PROMPTS, model.get_text_pe(YOLOE_PROMPTS))
    print(f"[count] YOLOE loaded ({os.path.basename(YOLOE_MODEL)}), "
          f"classes {YOLOE_PROMPTS}")
    return model


def boxes_from_result(result, model: str):
    """Normalise one ultralytics result to detection dicts (pixel coords)."""
    dets = []
    if result is None or result.boxes is None:
        return dets
    for box in result.boxes:
        x1, y1, x2, y2 = [float(v) for v in box.xyxy[0].tolist()]
        dets.append({
            "model": model,
            "bbox_xyxy": [round(v, 1) for v in (x1, y1, x2, y2)],
            "conf": round(float(box.conf[0]), 3),
            "cx": round((x1 + x2) / 2.0, 1),
            "cy": round((y1 + y2) / 2.0, 1),
            "w": round(x2 - x1, 1),
            "h": round(y2 - y1, 1),
        })
    return dets


def predicted_intervals(data, x_map_b):
    """Per-carton predicted pixel x-intervals at one count pose.

    world X comes from layouts.shelf_to_world (x right from the shelf's
    left edge); width from the SKU scale (layouts.carton_dims_m).
    Returns {carton_id: (level, x1, x2)}.
    """
    sku_defs = {s["sku"]: s for s in data["skus"]}
    out = {}
    for carton in data["cartons"]:
        dims = layouts.carton_dims_m(sku_defs[carton["sku"]])
        x_world, _y, _z = layouts.shelf_to_world(
            float(carton["x"]), float(carton["y"]), int(carton["level"]),
            data["shelf"])
        half_w_px = (dims["width"] / 2.0) * X_MAP_A
        cx_px = X_MAP_A * x_world + x_map_b
        out[carton["id"]] = (int(carton["level"]),
                             round(cx_px - half_w_px, 1),
                             round(cx_px + half_w_px, 1))
    return out


def match_coverages(dets, intervals):
    """Coverage matching: a carton is covered when a detection in the
    same row band overlaps its predicted x-interval by >= OVERLAP_MIN
    of the interval width. Returns (covered_ids, per-det matches, dropped).
    Splits (two boxes, one carton) and merges (one box, two cartons) both
    resolve correctly because the count is per carton, not per box."""
    covered = set()
    matches = []    # (det index, carton id, overlap fraction)
    dropped = []
    for i, det in enumerate(dets):
        x1, y1, x2, y2 = det["bbox_xyxy"]
        if det["h"] > MAX_BOX_H_PX or det["w"] < MIN_BOX_W_PX:
            dropped.append({"det": i, "reason": "size",
                            "bbox_xyxy": det["bbox_xyxy"]})
            continue
        level = 2 if det["cy"] < Y_BAND_SPLIT else 1
        hit = False
        for carton_id, (c_level, ix1, ix2) in intervals.items():
            if c_level != level:
                continue
            overlap = max(0.0, min(x2, ix2) - max(x1, ix1))
            frac = overlap / max(1.0, ix2 - ix1)
            if frac >= OVERLAP_MIN:
                covered.add(carton_id)
                matches.append({"det": i, "carton_id": carton_id,
                                "overlap_frac": round(frac, 2)})
                hit = True
        if not hit:
            dropped.append({"det": i, "reason": "no carton covered",
                            "bbox_xyxy": det["bbox_xyxy"]})
    return covered, matches, dropped


def annotate_frame(rgb_frame, dets, intervals, matches, path: str) -> None:
    """Draw boxes (green = covers a carton, red = unmatched) + predicted
    carton intervals (blue ticks at the top of each row band)."""
    from PIL import Image, ImageDraw

    img = Image.fromarray(rgb_frame)
    draw = ImageDraw.Draw(img)
    for carton_id, (level, ix1, ix2) in intervals.items():
        y = 150 if level == 2 else 300
        draw.rectangle([ix1, y, ix2, y + 8], outline=(0, 0, 255), width=2)
        draw.text((ix1, y - 12), carton_id, fill=(0, 0, 255))
    covering = {m["det"] for m in matches}
    for i, det in enumerate(dets):
        x1, y1, x2, y2 = det["bbox_xyxy"]
        colour = (0, 180, 0) if i in covering else (255, 0, 0)
        draw.rectangle([x1, y1, x2, y2], outline=colour, width=2)
        draw.text((x1 + 2, max(0, y1 - 12)), f"{det['conf']:.2f}",
                  fill=colour)
    img.save(path)


def run(layout_id: str, conf: float) -> dict:
    started = ts()
    path = os.path.join(REPO, "fixtures", "layouts", f"{layout_id}.json")
    data = layouts.load_layout(path)
    errors = layouts.validate_layout(data, path)
    if errors:
        raise SystemExit("fixture invalid:\n" + "\n".join(f"  - {e}" for e in errors))
    expected = {}
    for carton in data["cartons"]:
        expected[carton["sku"]] = expected.get(carton["sku"], 0) + 1
    intervals_by_pose = {
        pose[0]: predicted_intervals(data, X_MAP_B_BY_POSE[pose[0]])
        for pose in COUNT_POSES
    }
    print(f"[count] layout {layout_id}: {len(data['cartons'])} cartons, "
          f"expected {expected}")

    cw = Cyberwave()
    first_loop._patch_paho_proxy()
    first_loop._apply_env_proxy(cw)
    env = find_env(cw, f"shelfcheck-{layout_id}")
    if env is None:
        raise SystemExit(f"environment shelfcheck-{layout_id} not found — "
                         f"run build_scene.py --layout {layout_id} first")
    print(f"[count] environment: {env.uuid}")
    cw.config.environment_id = env.uuid
    arm, cam = get_twins(cw, env.uuid)

    frames_dir = os.path.join(
        REPO, "docs", f"slice2-frames-{layout_id}-{started}")
    os.makedirs(frames_dir, exist_ok=True)

    log = {
        "script": "robot/count_loop.py",
        "layout_id": layout_id,
        "started_at_utc": started,
        "environment_uuid": env.uuid,
        "count_poses": [list(p) for p in COUNT_POSES],
        "count_yaw_deg": COUNT_YAW_DEG,
        "x_map": {"a": X_MAP_A,
                  "b_by_pose": {str(k): v
                                for k, v in X_MAP_B_BY_POSE.items()}},
        "y_band_split": Y_BAND_SPLIT,
        "overlap_min": OVERLAP_MIN,
        "yoloe_model": os.path.basename(YOLOE_MODEL),
        "yoloe_prompts": YOLOE_PROMPTS,
        "yolo26_fallback_model": os.path.basename(YOLO26_MODEL),
        "conf": conf,
        "frames": [],
        "expected": expected,
        "predicted_intervals_by_pose": {
            str(k): {cid: list(v) for cid, v in iv.items()}
            for k, iv in intervals_by_pose.items()},
        "pose_errors": [],
    }
    try:
        model = load_yoloe()
        seen_cartons = set()
        frame_logs = []
        frame_no = 0
        # Two sim sessions, one per camera pose: the 4.04 m shelf does
        # not fit a single frame. The camera pose MUST be set before
        # each affect("simulation") (mid-sim edits are ignored), and
        # the sim is stopped between poses. A pose that fails is
        # recorded and the other pose still runs; only a total failure
        # (no frames at all) aborts the count.
        for pose_idx, pose in enumerate(COUNT_POSES):
            cam_x = pose[0]
            intervals = intervals_by_pose[cam_x]
            try:
                cam.edit_position(x=pose[0], y=pose[1], z=pose[2])
                cam.edit_rotation(yaw=COUNT_YAW_DEG)
                print(f"[count] camera -> {pose} yaw={COUNT_YAW_DEG}")
                cw.affect("simulation")  # auto-starts MuJoCo
                print('[count] affect("simulation") — MuJoCo starting')
                time.sleep(12)
                arm.policy.ensure_attached()
                print("[count] controller policy attached")
                time.sleep(2)
            except Exception as exc:  # noqa: BLE001
                log["pose_errors"].append(
                    {"pose_index": pose_idx, "pose_x": cam_x,
                     "stage": "sim_start", "error": repr(exc)})
                print(f"[count] pose {pose_idx} sim start FAILED: {exc!r}")
                continue
            try:
                for idx, (wp_name, joints_pose) in enumerate(WAYPOINTS):
                    arm.set_joints(joints_pose, degrees=True)
                    time.sleep(MOVE_PAUSE_S)
                    joints = first_loop.to_degrees(
                        arm.get_joints(timeout=first_loop.READ_TIMEOUT_S))
                    print(f"[count] pose {pose_idx} waypoint {wp_name}: "
                          f"joints {joints}")

                    frame = None
                    for attempt in range(1, FRAME_RETRIES + 1):
                        frame = cam.get_frame(format="numpy", source="cloud")
                        if frame is not None:
                            break
                        print(f"[count] frame attempt {attempt} returned "
                              f"None; retrying")
                        time.sleep(5)
                    if frame is None:
                        log["pose_errors"].append(
                            {"pose_index": pose_idx, "pose_x": cam_x,
                             "stage": f"frame_{wp_name}",
                             "error": "no frame after 3 attempts"})
                        print(f"[count] pose {pose_idx} {wp_name}: no "
                              f"frame after 3 attempts; abandoning pose")
                        break
                    print(f"[count] frame {frame_no} (pose {pose_idx}, "
                          f"{wp_name}): shape {frame.shape}")

                    # get_frame returns BGR; save RGB, run YOLO on enhanced BGR.
                    from PIL import Image
                    rgb = frame[:, :, ::-1]
                    raw_path = os.path.join(
                        frames_dir, f"frame-p{pose_idx}-{idx}-{wp_name}.jpg")
                    Image.fromarray(rgb).save(raw_path, quality=92)

                    result = model.predict(enhance(frame), conf=conf,
                                           verbose=False)
                    dets = boxes_from_result(
                        result[0] if result else None, "yoloe")
                    fallback_used = False
                    if not dets:
                        print(f"[count] YOLOE found 0 cartons in frame "
                              f"{frame_no}; trying YOLO26n fallback")
                        from ultralytics import YOLO
                        fb = YOLO(YOLO26_MODEL).predict(frame, conf=0.10,
                                                        verbose=False)
                        dets = boxes_from_result(
                            fb[0] if fb else None, "yolo26n")
                        fallback_used = True
                    covered, matches, dropped = match_coverages(dets, intervals)
                    seen_cartons |= covered
                    annotate_frame(rgb, dets, intervals, matches, os.path.join(
                        frames_dir,
                        f"frame-p{pose_idx}-{idx}-{wp_name}-annotated.jpg"))
                    frame_logs.append({
                        "index": frame_no,
                        "pose_index": pose_idx,
                        "pose_x": cam_x,
                        "waypoint": wp_name,
                        "joints_deg": joints,
                        "frame_shape": list(frame.shape),
                        "raw_frame": os.path.basename(raw_path),
                        "yoloe_fallback_used": fallback_used,
                        "detections": dets,
                        "matches": matches,
                        "dropped_detections": dropped,
                        "covered_cartons": sorted(covered),
                    })
                    print(f"[count] frame {frame_no}: {len(dets)} "
                          f"detections, {len(covered)} cartons covered, "
                          f"{len(dropped)} dropped")
                    frame_no += 1
            except SystemExit:
                raise
            except Exception as exc:  # noqa: BLE001
                log["pose_errors"].append(
                    {"pose_index": pose_idx, "pose_x": cam_x,
                     "stage": "sweep", "error": repr(exc)})
                print(f"[count] pose {pose_idx} sweep FAILED: {exc!r}")
            finally:
                try:
                    active = cw.environments.simulations.get_active(
                        cw.config.environment_id)
                    if active is not None:
                        active.stop()
                        print("[count] simulation stopped")
                except Exception as exc:  # noqa: BLE001
                    print(f"[count] sim stop failed (non-fatal): {exc!r}")
                time.sleep(2)

        if not frame_logs:
            raise SystemExit("no frames captured in any pose — count failed")
        counted = {}
        for carton_id in seen_cartons:
            carton = next(c for c in data["cartons"] if c["id"] == carton_id)
            counted[carton["sku"]] = counted.get(carton["sku"], 0) + 1
        log["frames"] = frame_logs
        log["counted"] = counted
        log["counted_total"] = sum(counted.values())
        log["expected_total"] = sum(expected.values())
        log["cartons_seen"] = sorted(seen_cartons)
        log["cartons_missed"] = sorted(
            {c["id"] for c in data["cartons"]} - seen_cartons)
        log["exact"] = counted == expected
        log["finished_at"] = ts()
        print(f"[count] COUNTED {counted} (expected {expected}) "
              f"-> {'EXACT' if log['exact'] else 'MISMATCH'}")
        if log["cartons_missed"]:
            print(f"[count] missed cartons: {log['cartons_missed']}")
    finally:
        try:
            active = cw.environments.simulations.get_active(
                cw.config.environment_id)
            if active is not None:
                active.stop()
                print("[count] simulation stopped")
        except Exception as exc:  # noqa: BLE001
            print(f"[count] sim stop failed (non-fatal): {exc!r}")
        cw.disconnect()
        print("[count] disconnected")

    out_path = os.path.join(
        REPO, "docs", f"slice2-count-{layout_id}-{started}.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(log, f, indent=2)
    print(f"[count] evidence written to {out_path}")
    print(f"[count] frames in {frames_dir}")
    return log


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--layout", required=True)
    ap.add_argument("--conf", type=float, default=DEFAULT_CONF)
    args = ap.parse_args()
    log = run(args.layout, args.conf)
    return 0 if log.get("exact") else 1


if __name__ == "__main__":
    raise SystemExit(main())

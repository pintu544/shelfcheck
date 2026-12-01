"""ShelfCheck Slice 1 (T-1.3): first arm moving in the Playground.

Joints-only adaptation of the official Cyberwave "first AI loop" starter
(https://docs.cyberwave.com/overview/first-ai-loop.md).

The starter is vision-guided pick-and-sort with a webcam. This VM has no
webcam, so instead of the camera/YOLO loop we move the SO-101 through the
starter's fixed pose sequence and verify movement by reading back live
joint state from the twin before and after each move.

Evidence is printed to stdout and written to docs/slice1-first-run.json
(joint angles in degrees + timestamps; no secrets).

VM proxy note: this VM reaches the internet through an egress proxy
(https_proxy env). The SDK's generated REST client ignores env proxies,
so after constructing the client we point its configuration at the
environment's proxy and rebuild its pool manager. MQTT is the same story:
paho has no env-proxy support, so Client.connect/connect_async are wrapped
to call proxy_set() with the egress proxy first — the egress proxy itself
allows CONNECT to mqtt.cyberwave.com:8883 (verified), while the local
egress forwarder (127.0.0.1:8888) stalls CONNECT to non-443 ports, so the
direct egress proxy is used, not the forwarder. The hostname stays
mqtt.cyberwave.com, so TLS/SNI still validates. Proxy URLs (which may
carry credentials) are read from the environment at runtime — they are
never printed or committed. Raw TCP to mqtt.cyberwave.com:8883 connects
but the TLS handshake is intercepted, so there is no direct-MQTT path.

Usage:
    robot/.venv/bin/python robot/first_loop.py
"""

import json
import math
import os
import sys
import time
import urllib.parse
from datetime import datetime, timezone

from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

from cyberwave import Cyberwave

# Poses from the official starter (degrees). HOME zeroes the arm; REACH/LIFT
# are the pick poses; OPEN/CLOSED drive the gripper.
#
# Deviation from the starter: the starter names joints shoulder_pan,
# shoulder_lift, elbow_flex, wrist_flex, gripper — but this twin (SDK 0.7.6)
# exposes indexed joints _1.._6, and set_joints() rejects the semantic
# names. Mapping is positional per the asset's actuator order (motor1..6):
# _1 shoulder_pan, _2 shoulder_lift, _3 elbow_flex, _4 wrist_flex,
# _5 wrist_roll, _6 gripper.
HOME = {"_1": 0, "_2": 0, "_3": 0, "_4": 0, "_5": 0, "_6": 0}
REACH = {"_2": 45, "_3": -35, "_4": 50}
LIFT = {"_2": 10, "_3": -10, "_4": 20}
OPEN = {"_6": 35}
CLOSED = {"_6": 0}

# Fixed sequence: home -> reach -> lift -> open -> close -> home.
SEQUENCE = [
    ("HOME", HOME),
    ("REACH", REACH),
    ("LIFT", LIFT),
    ("OPEN", OPEN),
    ("CLOSED", CLOSED),
    ("HOME", HOME),
]

MOVE_PAUSE_S = 2.0      # let the arm arrive before the next move
READ_TIMEOUT_S = 10.0   # wait for a live MQTT joint update before reading

EVIDENCE_PATH = os.path.join(
    os.path.dirname(__file__), "..", "docs", "slice1-first-run.json"
)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def to_degrees(radians_view) -> dict:
    """Snapshot a live JointStateView (radians) as plain {joint: degrees}."""
    return {name: round(math.degrees(float(v)), 2) for name, v in dict(radians_view).items()}


def max_joint_delta(a: dict, b: dict) -> float:
    names = set(a) | set(b)
    return max((abs(a.get(n, 0.0) - b.get(n, 0.0)) for n in names), default=0.0)


def _apply_env_proxy(cw) -> None:
    """Point the SDK's REST client at the environment's egress proxy.

    The generated REST client builds a plain urllib3 PoolManager and never
    reads proxy env vars, so on this VM its TLS handshake hits the
    intercepting egress directly and fails with SSLError WRONG_VERSION_NUMBER.
    Setting configuration.proxy and rebuilding the pool manager makes it use
    urllib3.ProxyManager instead. The proxy URL (which may carry
    credentials) is read from the environment only — never logged.
    """
    proxy = os.environ.get("https_proxy") or os.environ.get("HTTPS_PROXY")
    if not proxy:
        print("[first_loop] no https_proxy in environment; REST will connect directly")
        return
    cfg = cw._api_client.configuration
    cfg.proxy = proxy
    cw._api_client.rest_client = type(cw._api_client.rest_client)(cfg)
    print("[first_loop] REST proxy applied from environment")


def _patch_paho_proxy() -> None:
    """Route paho MQTT through the VM's egress proxy (direct, not the forwarder).

    paho has no env-proxy support and the SDK never calls proxy_set, so
    wrap Client.connect/connect_async to call proxy_set() first. The egress
    proxy allows CONNECT to mqtt.cyberwave.com:8883 (verified with curl);
    the local egress forwarder stalls CONNECT to non-443 ports, so the
    direct egress proxy from the environment is used. The connect hostname
    stays mqtt.cyberwave.com, so TLS/SNI validation is unchanged, and
    reconnect() reuses the same proxy setting. Proxy credentials are parsed
    from the environment URL only — never logged. Idempotent.
    """
    import socks
    import paho.mqtt.client as _paho

    proxy_url = os.environ.get("https_proxy") or os.environ.get("HTTPS_PROXY")
    if not proxy_url:
        print("[first_loop] no https_proxy in environment; MQTT will connect directly")
        return
    parsed = urllib.parse.urlparse(proxy_url)
    if not parsed.hostname:
        print("[first_loop] https_proxy unparsable; MQTT will connect directly")
        return
    orig_connect = _paho.Client.connect
    orig_connect_async = _paho.Client.connect_async

    def _ensure_proxy(client) -> None:
        if getattr(client, "_egress_proxy_set", False):
            return
        client.proxy_set(
            proxy_type=socks.HTTP,
            proxy_addr=parsed.hostname,
            proxy_port=parsed.port or 3128,
            proxy_username=urllib.parse.unquote(parsed.username)
            if parsed.username
            else None,
            proxy_password=urllib.parse.unquote(parsed.password)
            if parsed.password
            else None,
        )
        client._egress_proxy_set = True

    def connect(self, *args, **kwargs):
        _ensure_proxy(self)
        return orig_connect(self, *args, **kwargs)

    def connect_async(self, *args, **kwargs):
        _ensure_proxy(self)
        return orig_connect_async(self, *args, **kwargs)

    _paho.Client.connect = connect
    _paho.Client.connect_async = connect_async
    print("[first_loop] MQTT proxy applied from environment (egress proxy)")


def _get_arm(cw):
    """Create or reuse the SO-101 twin in the Quickstart Environment.

    SDK quirk (cyberwave 0.7.6): once config.workspace_id is set, the
    client appends ?workspace_uuid= to every request, and the public asset
    catalog is not visible under that scope — so cw.twin()'s internal asset
    lookup fails with "Asset 'the-robot-studio/so101' not found" whenever
    the environment is resolved first (verified: the lookup returns 0
    results once the workspace is pinned, 1 result before). Workaround:
    resolve the environment first, then run twin() with the workspace
    temporarily cleared — the explicit environment_id keeps the request
    unambiguous — and restore it immediately after.
    """
    env_id, created = cw.get_or_create_quickstart_environment()
    print(f"[first_loop] environment: {env_id} (created={created})")
    workspace_id = cw.config.workspace_id
    cw.config.workspace_id = None
    try:
        return cw.twin("the-robot-studio/so101", environment_id=env_id)
    finally:
        cw.config.workspace_id = workspace_id


def main() -> int:
    started_at = now_iso()
    print(f"[first_loop] start {started_at} (Python {sys.version.split()[0]})")

    cw = Cyberwave()  # reads CYBERWAVE_API_KEY from the environment
    print("[first_loop] Cyberwave client created")
    _patch_paho_proxy()  # before any MQTT use (client is created lazily)
    _apply_env_proxy(cw)
    arm = _get_arm(cw)  # creates or reuses the SO-101 twin in Quickstart Environment
    print(f"[first_loop] twin: {arm!r}")
    cw.affect("playground")  # free kinematic simulation; no cloud instance
    print('[first_loop] affect("playground")')
    arm.policy.ensure_attached()  # this script becomes the arm's controller
    print("[first_loop] controller policy attached")
    time.sleep(2)  # give the controller a moment to come up

    log = {
        "run": "slice1-first-run",
        "started_at": started_at,
        "python": sys.version.split()[0],
        "twin": str(arm),
        "mode": "playground",
        "steps": [],
    }

    try:
        before = to_degrees(arm.get_joints(timeout=READ_TIMEOUT_S))
        print(f"[first_loop] joints before: {before}")
        log["joints_before"] = before

        previous = before
        for name, pose in SEQUENCE:
            arm.set_joints(pose, degrees=True)
            time.sleep(MOVE_PAUSE_S)
            after = to_degrees(arm.get_joints(timeout=READ_TIMEOUT_S))
            delta = round(max_joint_delta(previous, after), 2)
            step = {
                "pose": name,
                "commanded_deg": pose,
                "joints_deg": after,
                "max_delta_from_previous_deg": delta,
                "at": now_iso(),
            }
            log["steps"].append(step)
            print(f"[first_loop] {name}: commanded {pose} -> joints {after} (max delta {delta} deg)")
            previous = after

        log["joints_after"] = previous
        log["max_delta_deg"] = round(
            max(
                (s["max_delta_from_previous_deg"] for s in log["steps"]),
                default=0.0,
            ),
            2,
        )
        log["moved"] = log["max_delta_deg"] >= 1.0
        log["finished_at"] = now_iso()

        if log["moved"]:
            print(f"[first_loop] VERDICT: ARM MOVED (max joint delta {log['max_delta_deg']} deg)")
        else:
            print("[first_loop] VERDICT: NO MOVEMENT OBSERVED (max joint delta "
                  f"{log['max_delta_deg']} deg) — see docs/slice1-first-run.md")
    finally:
        cw.disconnect()
        print("[first_loop] disconnected")

    with open(EVIDENCE_PATH, "w", encoding="utf-8") as f:
        json.dump(log, f, indent=2)
    print(f"[first_loop] evidence written to {EVIDENCE_PATH}")

    return 0 if log.get("moved") else 1


if __name__ == "__main__":
    raise SystemExit(main())

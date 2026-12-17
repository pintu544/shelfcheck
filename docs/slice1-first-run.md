# Slice 1 — first run (T-1.3): first arm moving

Run: **1 Dec 2026, 07:52:56–07:53:34 IST** (02:22:56–02:23:34 UTC)
Script: `robot/first_loop.py` (Python **3.12.3**)
Twin: SO-101, `GripperJointTwin(uuid='51403ce7-9d89-4340-ae81-8fb1f8b29f23')`
Environment: Quickstart Environment `86913c11-5885-4cf9-96d2-ab070443aaf9`
Mode: `playground` (free kinematic simulation)
Raw evidence: [`slice1-first-run.json`](slice1-first-run.json)

## Verdict: ARM MOVED — max joint delta 50.0°

Joints-only run (this VM has no webcam, so the official starter's
camera/YOLO loop is replaced by the starter's fixed pose sequence).
Joint state is read back live from the twin before/after every move;
every readback exactly matched the commanded pose.

| Step | Commanded (deg) | Read back (deg) | Max delta |
|------|-----------------|-----------------|-----------|
| before | — | `_1`–`_6` all 0.0 | — |
| HOME | all 0 | all 0.0 | 0.0° |
| REACH | `_2` 45, `_3` −35, `_4` 50 | `_2` 45.0, `_3` −35.0, `_4` 50.0 | **50.0°** |
| LIFT | `_2` 10, `_3` −10, `_4` 20 | `_2` 10.0, `_3` −10.0, `_4` 20.0 | 35.0° |
| OPEN | `_6` 35 | `_6` 35.0 | 35.0° |
| CLOSED | `_6` 0 | `_6` 0.0 | 35.0° |
| HOME | all 0 | all 0.0 | 20.0° |

Joint names are `_1`..`_6` (positional: `_1` shoulder pan, `_2` shoulder
lift, `_3` elbow flex, `_4` wrist flex, `_5` wrist roll, `_6` gripper).

## Visual evidence — H-1 closed 1 Dec 2026

The maintainer captured the arm in the Playground web view from his phone and
sent the shots at 08:13:59 and 08:14:12 IST 1 Dec 2026; both are filed
here:

- [`slice1-playground-arm-1.jpg`](slice1-playground-arm-1.jpg)
- [`slice1-playground-arm-2.jpg`](slice1-playground-arm-2.jpg)

Both show the SO-101 in the Quickstart Environment with the arm extended
(REACH pose). Stated plainly: the two frames are near-identical, so they
evidence the arm rendered and posed in the sim — the *movement* itself is
evidenced by the live joint telemetry above, not by a before/after pair.

## VM workarounds (all in `robot/first_loop.py`, documented in-code)

1. **REST proxy** — the SDK's generated REST client ignores env proxies;
   `configuration.proxy` is set from `https_proxy` and the pool manager
   rebuilt. Without it: `SSLError: WRONG_VERSION_NUMBER`.
2. **MQTT proxy** — paho has no env-proxy support; `Client.connect` /
   `connect_async` are wrapped to call `proxy_set()` (PySocks, added to
   `robot/requirements.txt`) with the egress proxy. The local egress
   forwarder stalls CONNECT to non-443 ports, so the direct egress proxy
   is used. Note: the IPv4-blackholes / IPv6-allows mechanism is a hypothesis, not an evidenced finding — the proxy path works (two live runs prove it), but no log establishes the address-family split or the timing.
3. **Workspace-scoped asset lookup** — once `config.workspace_id` is set,
   the client appends `?workspace_uuid=` to every request and the public
   asset catalog stops matching, so `cw.twin()` fails with "Asset not
   found". The environment is resolved first, then `twin()` runs with the
   workspace temporarily cleared and an explicit `environment_id`.
4. **Joint names** — the docs starter's semantic names (`shoulder_pan`,
   …) are rejected by SDK 0.7.6; this twin exposes `_1`..`_6`.

No secrets are in this note, in `slice1-first-run.json`, or in the commit.
The API key lives only in gitignored `robot/.env`.

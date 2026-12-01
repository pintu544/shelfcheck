# robot/ — the robot loop (Python 3.10+)

Thin Python loop, built on the Cyberwave Python SDK (the only verified
first-class SDK — the TypeScript SDK is claimed on a marketing page but no
package or docs were found, so TypeScript never touches Cyberwave directly;
it talks to this loop over local HTTP only).

## What it will do (Slice 2)

- Start a MuJoCo sim of the warehouse shelf and move the SO-101 arm
  through fixed sweep waypoints.
- Capture one camera frame per waypoint, run YOLO on each frame, and count
  cartons per SKU — deduped by shelf zone, so a carton seen from two
  waypoints counts once.
- Compare counts against the fixture's expected list and produce the
  compare table + exception list as JSON.
- Serve the dashboard over a local FastAPI on `127.0.0.1:8000`
  (never exposed).

## Setup

```bash
python3.10 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Configuration

The Cyberwave API key lives in `robot/.env` (gitignored — never committed,
never printed):

```text
CYBERWAVE_API_KEY=<your key from your Cyberwave account>
```

The key is created in Slice 1, after the Cyberwave account exists.
Do NOT run the Cyberwave starter until the key is in place.

## Status

Slice 1: first loop runs — see `first_loop.py`. The YOLO count loop lands in Slice 2.

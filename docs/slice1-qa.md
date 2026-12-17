# Slice 1 QA pass (T-1.6) — adversarial review

Reviewer: fresh subagent (did not build this slice). Date: **1 Dec 2026, ~08:00 IST**.
Scope: `main` @ `b98bda5` ("Slice 1 (T-1.3): first arm moving in Playground"),
spec at `~/workspace/cyberwave-builders/spec/` (TASKS.md / SPEC.md / DESIGN.md).
Method: independent live re-run of the robot loop + full read of the code,
commit, and evidence. No code was fixed, nothing deployed, Discord untouched.

## Verdict: FAIL (conditional — one High finding to close)

The core claim — the SO-101 arm moved in the live Playground sim — is
**verified twice** (builder's run + this reviewer's independent re-run, same
twin, same telemetry). But T-1.3's written acceptance criterion is not fully
met: it requires a screenshot or short clip saved in `docs/`, and none
exists. The gap is honestly disclosed, not hidden — which is why this is a
conditional fail, not a trust failure. Slice 1 closes when H-1 is closed
by either of its two stated options.

## Independent reproduction (the real check)

Re-ran `robot/.venv/bin/python robot/first_loop.py` 1 Dec 2026, start
02:25:16 UTC, exit 0, `VERDICT: ARM MOVED (max joint delta 50.0 deg)`.

- Same twin `GripperJointTwin(uuid='51403ce7-9d89-4340-ae81-8fb1f8b29f23')`
  and same environment `86913c11-5885-4cf9-96d2-ab070443aaf9`
  (`created=False` — the run reused the builder's twin, no duplicate).
- Same pose sequence HOME → REACH → LIFT → OPEN → CLOSED → HOME with
  readbacks exactly matching every commanded pose (REACH 50.0°,
  LIFT 35.0°, OPEN 35.0°, CLOSED 35.0°, final HOME 20.0°).
- Telemetry byte-identical to `docs/slice1-first-run.json` except
  timestamps (builder run 02:22:56–02:23:34 UTC; QA run 02:25:16–02:25:54
  UTC). Python 3.12.3 both runs; `cyberwave` 0.7.6 in `robot/.venv`.
- Full QA log: `/tmp/qa-rerun.log`.

## Findings

### H-1 — T-1.3 visual criterion unmet: no screenshot or clip in `docs/`

- **Severity: High.** Blocks Slice 1 close.
- **Criterion (spec/TASKS.md:33-37):** "the SO-101 arm visibly moves in
  Playground (screenshot or short clip saved in `docs/`)".
- **Evidence:** `docs/` contains only `build-notes.md`,
  `slice1-first-run.md`, `slice1-first-run.json` — no image or video file.
  `git ls-files` confirms nothing visual is tracked.
- **What is honest:** the gap is disclosed in both places it should be —
  `docs/slice1-first-run.md` ("No visual — stated plainly… There is **no
  screenshot or clip** from this run") and the T-1.3 DONE annotation in
  spec/TASKS.md ("NO screenshot/clip — VM cannot capture the Playground
  3D view, stated in the note; visual outstanding from the Playground web
  view"). The tick is not a fabrication; it is a tick against a
  criterion that is only partly satisfied.
- **Why it still fails the slice:** TASKS.md's header rule is "Check off
  only when acceptance criteria pass." Live joint telemetry proves joint
  state changed in the twin, but it is not the "visibly moves" evidence
  the criterion names — a rendered 3D view is a different, stronger
  check, and it is the one the spec asked for.
- **Close-out (either):**
  1. Capture a screenshot/clip from the Playground web view
     (https://cyberwave.com/pintus-workspace/envs/quickstart-environment)
     into `docs/` — the maintainer's step, ~2 min from his browser; or
  2. the maintainer approves amending the T-1.3 criterion to accept live joint
     telemetry as the movement evidence, recorded as a spec update
     (not silently absorbed).

### L-1 — Re-running `first_loop.py` silently overwrites the committed evidence

- **Severity: Low.**
- `robot/first_loop.py:74-76,258-260` writes the run record to a fixed
  path `docs/slice1-first-run.json` with mode `"w"`. This QA re-run
  overwrote the builder's committed evidence in the working tree
  (diff: timestamps only, 8 lines); it was restored with
  `git checkout -- docs/slice1-first-run.json` and the tree is clean
  again. Had the tree been dirty or the file uncommitted, the original
  run record would have been lost with no trace.
- **Fix (Slice 2):** write evidence to a timestamped file
  (`docs/runs/slice1-first-run-<ts>.json`) or refuse to overwrite an
  existing record.

### L-2 — `cyberwave` unpinned while the code depends on its private internals

- **Severity: Low.**
- `robot/requirements.txt:3` lists bare `cyberwave`; the workarounds reach
  into private SDK surface (`robot/first_loop.py:93-111`,
  `_apply_env_proxy` rebuilds `cw._api_client.rest_client`) and globally
  monkey-patch paho (`:113-165`). A future SDK bump could silently break
  both. `robot/requirements.txt:1-2` itself says "Versions are pinned in
  Slice 2, once the loop runs against the live SDK" — the loop has now
  run against the live SDK (0.7.6), so the pin is due.
- **Fix (Slice 2):** pin `cyberwave==0.7.6` (and `paho-mqtt`) before any
  further loop work.

### L-3 — `robot/README.md` status line is stale and contradicts the repo

- **Severity: Low.**
- `robot/README.md:40-42`: "Scaffold only — README + requirements. The
  loop lands in Slice 2." `robot/first_loop.py` (266 lines) now exists
  and runs. Commit `b98bda5` did not update the status line.
- **Fix:** one-line status update ("Slice 1: first loop runs, see
  `first_loop.py`; YOLO count loop lands in Slice 2").

### L-4 — T-1.1 and T-1.2 are done but still unticked in spec/TASKS.md

- **Severity: Low.**
- Only T-1.3 is ticked. T-1.1 (account + key) is done — the key is in
  gitignored `robot/.env` and both live runs authenticated against it.
  T-1.2 (scaffold) is done — commit `d6e05e3`, repo public with
  description + 7 topics (per `docs/build-notes.md`). Neither is ticked,
  so TASKS.md understates Slice 1.
- **Fix:** tick T-1.1 and T-1.2 with their DONE notes, or record why
  they are deliberately left open.

### L-5 — IPv4/IPv6 proxy-mechanism claim in the run note is unevidenced

- **Severity: Low.**
- `docs/slice1-first-run.md`, workaround 2: "the egress proxy's **IPv4**
  listener blackholes CONNECT to `:8883` while its **IPv6** listener
  allows it; PySocks' `create_connection` tries IPv6 first, so it works
  (0.5 s)." Neither the code (`robot/first_loop.py:113-165` does no
  address-family selection) nor any run log evidences the IPv4/IPv6
  split or the "0.5 s" figure. The proxy path itself works (two live
  runs prove it); only the mechanism explanation is asserted, not shown.
- **Fix:** soften to "via the direct egress proxy (forwarder stalls
  non-443 CONNECT)" or attach the probe output that established the
  IPv4/IPv6 behaviour.

### L-6 (nit) — "FloNeo first day" rationale in the slice plan is now stale

- **Severity: Low.**
- `README.md:38` and `docs/build-notes.md:17` describe Slice 1 as
  "deliberately light — FloNeo first day". the maintainer dropped the FloNeo
  internship on 1 Dec 2026 and never joined, so the rationale is
  outdated (the light slice itself is unchanged).
- **Fix:** one-line edit ("deliberately light") in both files.

## Verified clean (no finding)

- **Commit `b98bda5`:** author the maintainer
  <64580363+pintu544@users.noreply.github.com>; exactly the 4 claimed
  files (`docs/slice1-first-run.json`, `docs/slice1-first-run.md`,
  `robot/first_loop.py`, `robot/requirements.txt` — PySocks added with
  an explanatory comment). `robot/.env` is not in the commit, is not
  tracked (`git ls-files` shows no env file), and is gitignored
  (`.gitignore`: `.env`, `*.env`).
- **Secrets:** no key material anywhere in the diff or the tree — the
  only `CYBERWAVE_API_KEY` mention is the `<redacted>` placeholder in
  `robot/README.md:34`. The key is read only from `robot/.env`
  (`robot/first_loop.py:40-42`, `load_dotenv` + `Cyberwave()` env read,
  `:195`). Proxy credentials are parsed from the environment at runtime
  (`:142-152`) and never printed; run output contains no proxy URL.
- **Workarounds documented and correct:** REST proxy from env (`:93-111`),
  MQTT `proxy_set` wrap (`:113-165`, idempotent via `_egress_proxy_set`),
  workspace temporarily cleared for the asset lookup with `finally`
  restore (`:168-187`), indexed joints `_1`..`_6` with the positional
  mapping documented (`:43-50`). All four reproduced live in the QA run.
- **Telemetry exactness:** every readback in the committed JSON matches
  its commanded pose exactly; doc table, JSON, and QA re-run agree.
  Run times in the note (07:52:56–07:53:34 IST) match the JSON
  (02:22:56–02:23:34 UTC).
- **Scope:** no deploys, no Discord touches, no Slice 2 work in this
  commit. The example fixture `fixtures/layouts/aisle-3-shelf-b.json`
  predates Slice 1 (scaffold commit `d6e05e3`), so it is not scope creep.
- **README/docs claims:** concept, slice plan, and 31 Dec 2026 deadline
  match the spec; Python 3.10+ confirmed (3.12.3).

## Close-out checklist for Slice 1

1. H-1: screenshot/clip into `docs/`, or the maintainer-approved T-1.3 criterion
   amendment recorded in the spec.
2. L-1–L-6 as noted (L-2's pin and L-1's timestamped evidence belong in
   Slice 2; the rest are one-line edits).
3. Re-run this QA's H-1 check only — no full re-review needed once the
   visual (or the approved amendment) lands.

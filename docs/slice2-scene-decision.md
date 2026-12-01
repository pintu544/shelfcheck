# Slice 2 — scene-authoring decision (T-2.1)

Date: **1 Dec 2026**. Decision: **MJCF / code-defined scene via the SDK
`Scene` API — NOT the Studio environment assistant.**

The assistant was genuinely tried, twice, through the Python SDK
(`cw.agents.environment.create` / `.message`), against the exact
`fixtures/layouts/aisle-3-shelf-b.json` layout (18 cartons, 3 SKUs,
2 levels, 3 zones per level) plus an SO-101 arm and a standard camera.
Raw evidence (timestamped, L-1):

- `slice2-scene-assistant-try-20261201T025420Z.json` (attempt 1, create)
- `slice2-scene-assistant-try2-20261201T025702Z.json` (attempt 2, follow-up
  message; `structured_results` excerpted before commit — the file was
  2.25 MB of raw schema blobs; counts and positions are unchanged)

## Attempt 1 — default chat model out of quota (platform-side)

`create()` with the default chat model (GPT-6.1 Sol, OpenAI) failed in
5.5 s with HTTP 400:

> OpenAI rejected this run because the configured API key has
> insufficient quota — repeating the call will not clear it. … Upstream
> said: You have no credits remaining.

That is Cyberwave's backend key, not ours — nothing on our side can fix
it, and the error itself suggests selecting another configured model.

## Attempt 1 (retry) — scene built, cartons silently dropped

Retried with Gemini 3.5 Flash-Lite (`mlmodel_uuid`
890ff9d1-c62f-439a-9af4-bee18755ce38), the lightest non-OpenAI chat model
the agent API lists. It returned after 108.3 s and created environment
`c922052e-b0c9-4fd8-8b41-0339a29e6a32` ("a warehouse shelf-audit cell",
slug `pintus-workspace/envs/a-warehouse-shelf-audit-cell`). What it
built, read back via `client.get_scene()`:

- 1 twin: SO-101 Arm at (1.2, 0.0, 0.85)
- 3 procedural primitives: Ground (6×6 m), Shelf Rack
  (`cyberwave/shelf_array`, 3.04 × 0.5 × 1.2 m), Arm Table
  (`cyberwave/work_table`)
- **0 cartons. No camera.** The entire carton requirement — the core of
  the task — was silently dropped; the assistant's own answer ("Built
  the environment with 1 robot or device and 3 scene objects") never
  mentions cartons.

## Attempt 2 — follow-up asking for the cartons: wrong counts, duplicates

A follow-up `message()` in the same environment, restating the exact
carton counts, returned after 101.4 s claiming "successfully added the
requested 18 carton boxes … The visual preview confirms all items are
correctly positioned". Readback says otherwise — 19 twins (arm + camera
+ **17 carton twins**, not 18):

- Level 1 (z = 0.42): 8 cartons — count matches the request, but all are
  the identical `cyberwave/open-carton-box` asset; no small / medium /
  large distinction, so **no SKU identity in the scene**.
- Level 2 (z = 1.02): 9 entries for 10 requested, of which **2 are
  exact position duplicates** — (-0.85, -0.65, 1.02) and
  (-0.55, -0.65, 1.02) each appear twice, i.e. two cartons occupying
  the same space (they would interpenetrate in MuJoCo). Only 7 distinct
  level-2 positions.
- Zone mapping is unverifiable: every carton sits in a single row at
  y = -0.65 with an x spread; there is no left / centre / right zone
  structure to check counts against.

## Why the assistant path fails the T-2.1 criterion

1. **No exact placement input.** It takes prose, not coordinates. The
   fixture cannot drive it; ground truth would have to be read back
   from its output and cleaned up by hand (dedupe, recount) — the
   fixture would be derived from the scene, not the scene from the
   fixture. That inverts the design (GRILL Q10: "the fixture IS the
   scene definition").
2. **Counts are wrong and the failure is silent.** Attempt 1 dropped
   the requirement entirely; attempt 2 claimed success while placing
   17/18 with 2 overlaps. An audit built on this would be counting
   against fiction.
3. **No SKU distinction.** One carton asset for three SKUs. The count
   loop needs per-SKU counts; the assistant gives it nothing to
   classify on.
4. **Nondeterministic.** Attempt 1 and attempt 2 behaved differently
   for the same requirement (8 turns, 2 replans, 3 recoveries in
   attempt 1). Five seeded layouts cannot be reproduced from prompts.
5. **Platform fragility.** The default chat model is out of quota on
   Cyberwave's backend; only a non-default model worked.

## Decision — code-defined scene (the GRILL Q10 fallback)

Build the scene in code with the SDK `Scene` API, driven by the
fixture file:

- `Scene.add_twin("cyberwave/open-carton-box", name=<carton id>,
  position=[x, y, z], scale=<per-SKU size>)` — exact fixture
  coordinates; `add_twin_centered` / `Twin.edit_scale` give per-SKU
  size (small / medium / large), so SKUs are visually distinct.
- Shelf: the `cyberwave/shelf_array` procedural primitive template the
  assistant's run surfaced (3.04 × 0.5 × 1.2 m) — to be placed via the
  SDK/REST primitives API in T-2.3; if that API cannot create it, the
  shelf is built from primitives the same way the assistant did.
- Camera: `cyberwave/standard-cam` twin, facing the shelf (the
  assistant placed one at (0.0, -1.8, 1.3) — a usable starting pose).
- Arm: `the-robot-studio/so101` twin, as in Slice 1.

Gotcha recorded for the implementation: `client.twin()` **reuses** an
existing twin with the same asset UUID and name, so every carton twin
needs a distinct `name=` (the fixture carton id, e.g. `C-001`).

The scratch environment `c922052e-b0c9-4fd8-8b41-0339a29e6a32` is left in
place, unused by the build (no delete API on the client; it costs
nothing while idle — no sim is running in it).

## Useful discoveries (kept)

- Catalog carton assets: `cyberwave/open-carton-box` ("Open Carton
  Box"), `cyberwave/generic-box` ("Generic Box (Flaps Out)").
- Catalog camera: `cyberwave/standard-cam` (RGB sensor).
- Shelf primitive template: `cyberwave/shelf_array`.
- `Scene.add_twin` takes explicit `[x, y, z]` positions;
  `add_twin_centered` takes an explicit per-axis `scale`.
- YOLO path for T-2.3 (from the official first-ai-loop docs):
  `cw.models.load("yolo26n.pt")` / `cw.models.load("yoloe-11s-seg.pt")`
  with `model.predict(frame, confidence=…, prompt=…)`; sim frames via
  `cam.get_frame("numpy")` after `cw.affect("simulation")`. Note:
  `ultralytics` / `cv2` (`cyberwave[ml,camera]` extras) are **not**
  installed in `robot/.venv` yet — T-2.3 installs them.

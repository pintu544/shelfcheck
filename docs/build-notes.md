# Build notes — ShelfCheck

## Approval

Spec pack (GRILL → SPEC → DESIGN → TASKS) approved by Pintu on 30 Nov
2026, as written. Open questions took their recommended values:

- 5 seeded layouts, each 12–24 cartons across 3–6 SKUs; accuracy target
  ≥90% of layouts counted exactly, 100% of mismatches surfaced.
- Pune workshop (Sat 5 Dec) skipped unless Slice 2 is stuck by Fri 4 Dec.
- Public repo `pintu544/shelfcheck`.

## Slice plan

| Slice | When | Scope |
|---|---|---|
| 1 | 1–3 Dec 2026 | Account + first arm moving (deliberately light — FloNeo first day) |
| 2 | 4–8 Dec 2026 | Shelf scene + YOLO count loop; 5 seeded layouts, accuracy harness |
| — | 9–14 Dec 2026 | **Pause** — AI BuildFest (9–12 Dec) + BUILD 2036 finale, Indore (14 Dec) |
| 3 | 15–22 Dec 2026 | Dashboard + approval flow + demo video |
| 4 | 23–31 Dec 2026 | Buffer + submit (filing target 30 Dec) |

**Submission deadline: 31 December 2026.**

## Key facts (from the acceptance mail + win research)

- Program: Cyberwave Builders Program, Cohort 3, Simulation Track.
  Everything runs in simulation in the browser; no physical robot.
- Prizes: $250 cash × top 10 projects; $100 × 5 posts with most reach;
  swag for every valid submission.
- Kickoff call: Thu 3 Dec 2026, 21:30 IST, Discord (weekly Office Hours,
  same time).
- Free account comes with €50 in credits (~83 MuJoCo sim hours);
  sim budget for this build is ≤10 hours. No extra spend.
- Submission needs: demo video (≤2 min) + public code link +
  Discord `#show-your-build` post link.
- No published judging rubric — the program bar is shipping a working
  automation. Python is the only verified first-class SDK; the TypeScript
  SDK is claimed but unverified, so the robot loop is Python and the
  dashboard talks to it over local HTTP only.

## Run log

- 30 Nov 2026 — T-0.1 repo created (public, description + 7 topics);
  T-1.2 scaffold pushed (this repo's first commit).

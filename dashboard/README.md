# ShelfCheck dashboard

The Slice 3 warehouse operations dashboard is implemented in Next.js 15 and
TypeScript. It shows the 1 Dec 2026 measured audit and lets operators practice
reviewing a simulated shortage.

## Run locally

```bash
npm install
npm run dev
```

Open http://localhost:3000 after checking that the port is free. Use
`npm run build` to verify a production build.

## Measured evidence

The five layouts are embedded in `app/measured-data.ts` from
`../fixtures/layouts/` and the matching 1 Dec 2026 compare JSON files in
`../docs/`. Each layout's Compare record shows its source filename and UTC
timestamp. The harness measured 5/5 exact layouts and 75/75 cartons after the
shelf was widened to 4.04 m, versus 1/5 exact layouts on the 3.04 m shelf.
Wider spacing made cartons easier to count. YOLO's lower-row weakness remains
and the detector did not improve.

`public/evidence.jpg` is a byte-for-byte copy of
`../docs/slice2-frames-aisle-3-shelf-a-20261201T053413Z/frame-p0-1-pan-centre-annotated.jpg`.
It shows the centre sweep of that measured Aisle 3 Shelf A run.

## Live and demo operation

- **Run audit** posts the selected layout to `/api/audit`. The route forwards
  `{ "layout_id": "..." }` to `http://127.0.0.1:8000/scan` with a 2.5-second
  timeout and reports the confirmed run ID or error. The robot HTTP service
  must run on the same host as Next.js. This checkout contains the robot
  scripts and the API spec, with the HTTP service still pending. The dashboard
  keeps showing measured counts and the recorded camera frame while live
  telemetry is unavailable.
- **Demo exception** opens one simulated shortage for Aisle 3 Shelf A.
  Turning the toggle off hides the example. Turning it back on resumes a
  pending example or starts a new one after a decision. Approve and Reject
  resolve only the demo case, append a UTC timestamp to the browser's
  localStorage log, and leave the measured counts untouched.
- **Print report** prints the measured layout results and the labelled demo
  audit trail. Approval and rejection each count as one resolved demo case.

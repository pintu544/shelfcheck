# ShelfCheck — voiced demo script

Source video: `shelfcheck-demo.mp4` (63.0s, 1280×720, 7 slides × 9s, no audio).
Voiced output: `shelfcheck-demo-voiced.mp4` (60.9s, 1280×720, H.264 + AAC).
Voice: ElevenLabs paid Creator key from Doppler `muse/dev` (saved voice
"Sarah", `eleven_multilingual_v2`), generated per slide. Slides were honestly
re-timed to the narration (same slide frames/content, holds adjusted;
accuracy slide held longer, others trimmed slightly; that one segment's
number-heavy delivery was sped 1.18× pitch-preserved). Speech ≈56.7s.
This is a slide demo with real arm/evidence images — not a live sim screen
recording, and it is not labelled as one.

| Time | Slide | Voiceover |
|---|---|---|
| 0:00–0:09 | ShelfCheck (title) | "This is ShelfCheck — a warehouse shelf audit run by an SO-101 arm, built for Cyberwave Builders Cohort 3, Simulation Track." |
| 0:09–0:16 | The problem | "Stock records drift. Manual shelf audits are slow, and errors stay hidden until a customer order fails." |
| 0:16–0:25 | Simulated shelf, real count loop | "In MuJoCo, the arm sweeps two camera poses. YOLO counts cartons per zone, deduped, then compares them with expected stock." |
| 0:25–0:33 | Evidence, not just numbers | "Every count ships with an annotated evidence frame. Any mismatch goes to a human approval queue — never auto-corrected." |
| 0:33–0:44 | Honest accuracy | "20%, one of five, before. 100%, 75 of 75, after the wider four-bay redesign. Scene fix, not detector fix. YOLO's lower-row weakness remains." |
| 0:44–0:53 | Dashboard | "The live dashboard shows counted versus expected, exceptions, the approve-or-reject decision log, and a printable shift report." |
| 0:53–1:01 | ShelfCheck (close) | "ShelfCheck. Demo data is labelled, counts are measured, and nothing is corrected without a human. Links are on screen." |

Honesty notes kept on screen and in voice: 20% (1/5 layouts) on the original
shelf → 100% (5/5 layouts, 75/75 cartons) after the wider 4-bay redesign;
that is a scene fix, not a detector fix, and YOLO's lower-row weakness is
unchanged. Live: https://shelfcheck-sooty.vercel.app ·
Code: https://github.com/pintu544/shelfcheck

Verification (12 Dec 2026): ffprobe 60.9s, video 1280×720 H.264 30fps,
audio AAC 48kHz mono 60.7s; loudness −16.25 LUFS integrated, true peak
−1.30 dBTP, mean volume −16.4 dB (non-silent); frames extracted at 9s
intervals confirm all 7 slides in order with honesty text intact.
Not posted/uploaded/submitted anywhere — awaiting the maintainer's approval.

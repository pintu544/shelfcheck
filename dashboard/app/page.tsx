"use client";

import { useEffect, useState } from "react";
import Image from "next/image";
import {
  actionLabels,
  demoStorageKey,
  readDemoLog,
  updateDemoLog,
  type Decision,
  type DemoEvent,
} from "./demo-log";
import {
  formatCompareTime,
  measuredDate,
  measuredLayouts,
  measuredTotals,
} from "./measured-data";
import { stockScenarios } from "./stock-scenarios";

type Layout = (typeof measuredLayouts)[number];
type LiveAudit =
  | { kind: "idle" }
  | { kind: "requesting"; layout: Layout }
  | { kind: "accepted"; layout: Layout; runId: string }
  | { kind: "error"; layout: Layout; message: string };

const demoLayout = measuredLayouts[0];
const demoSku = demoLayout.rows[0];
const demoCount = demoSku.expected - 1;
const demoLabel = "Demo exception (simulated shortage, not a measured result)";
const accuracy = Math.round((measuredTotals.exact / measuredLayouts.length) * 100);

function HonestyPanel() {
  return (
    <section className="honesty">
      <h2>Accuracy context</h2>
      <div className="accuracy-comparison">
        <p>
          <b>After:</b>{" "}
          <strong className="mono">{accuracy}%</strong>{" "}
          <span className="mono">(5/5, 75/75)</span> on wider 4.04m 4-bay shelf
        </p>
        <p>
          <b>Before:</b>{" "}
          <strong className="mono">20%</strong>{" "}
          <span className="mono">(1/5)</span> on 3.04m shelf
        </p>
      </div>
      <p className="honesty-note">
        YOLO lower-row weakness unchanged. The wider shelf made layouts easier to count.
        The detector did not improve.
      </p>
    </section>
  );
}

function CompareTable({ layout, onSelect }: { layout: Layout; onSelect: (layout: Layout) => void }) {
  const expected = layout.rows.reduce((sum, row) => sum + row.expected, 0);
  const counted = layout.rows.reduce((sum, row) => sum + row.counted, 0);
  const compareTime = formatCompareTime(layout.compareTimestamp);

  return (
    <section id="compare" className="panel" tabIndex={-1}>
      <div className="section-bar">
        <h2>Inventory comparison</h2>
        <span className="pill pill-neutral">Measured</span>
      </div>
      <div className="layout-bar">
        <label htmlFor="shelf-layout">Shelf layout</label>
        <select
          id="shelf-layout"
          value={layout.id}
          onChange={(event) => {
            const selection = measuredLayouts.find((item) => item.id === event.target.value);
            if (selection) onSelect(selection);
          }}
        >
          {measuredLayouts.map((item) => (
            <option key={item.id} value={item.id}>
              {item.name} · {item.rows.reduce((sum, row) => sum + row.expected, 0)} cartons
            </option>
          ))}
        </select>
      </div>
      <div className="table-scroll" tabIndex={0} role="region" aria-label="Measured SKU comparison">
        <table className="sku-table">
          <caption className="sr-only">Measured count by SKU for {layout.name}</caption>
          <thead>
            <tr>
              <th scope="col">SKU</th>
              <th scope="col">Item</th>
              <th scope="col" className="qty">System qty</th>
              <th scope="col" className="qty">Counted qty</th>
              <th scope="col" className="qty">Variance</th>
              <th scope="col">Status</th>
            </tr>
          </thead>
          <tbody>
            {layout.rows.map((row) => (
              <tr key={row.sku}>
                <th scope="row" className="mono">{row.sku}</th>
                <td>{row.item}</td>
                <td className="qty mono">{row.expected}</td>
                <td className="qty mono">{row.counted}</td>
                <td className="qty mono">{Number(row.counted) - row.expected}</td>
                <td><span className="pill pill-match">Match</span></td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <th scope="row" colSpan={2}>Layout total</th>
              <td className="qty mono">{expected}</td>
              <td className="qty mono">{counted}</td>
              <td className="qty mono">{counted - expected}</td>
              <td />
            </tr>
          </tfoot>
        </table>
      </div>
      <details className="source-note">
        <summary>
          Compare record · <time className="mono" dateTime={compareTime}>{compareTime} UTC</time>
        </summary>
        <p>System quantities measured 1 Dec vs layout fixture; <code>fixtures/stock/{layout.id}.json</code> (added 16 Dec) now holds them as the separate stock list.</p>
        <p>Counts from <code>docs/slice2-compare-{layout.id}-{layout.compareTimestamp}.json</code>.</p>
      </details>
    </section>
  );
}

function LiveRun({ layout }: { layout: Layout }) {
  const [run, setRun] = useState<LiveAudit>({ kind: "idle" });
  const requesting = run.kind === "requesting";

  async function startAudit() {
    if (requesting) return;

    setRun({ kind: "requesting", layout });
    try {
      const response = await fetch("/api/audit", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ layoutId: layout.id }),
        signal: AbortSignal.timeout(6000),
      });
      const result = await response.json();
      if (!response.ok || typeof result.runId !== "string") {
        setRun({
          kind: "error",
          layout,
          message: typeof result.error === "string"
            ? result.error
            : "The dashboard could not confirm that the audit started.",
        });
        return;
      }
      setRun({ kind: "accepted", layout, runId: result.runId });
    } catch {
      setRun({
        kind: "error",
        layout,
        message: "The dashboard did not receive an audit response. Showing the measured run.",
      });
    }
  }

  return (
    <section className="panel" id="live">
      <div className="section-bar">
        <h2>Live run</h2>
      </div>
      <div className="live-body">
        <div className="live-controls">
          <div>
            <p className="field-label">Selected layout</p>
            <p>{layout.name}</p>
          </div>
          <button type="button" className="primary" onClick={startAudit} aria-disabled={requesting}>
            {requesting ? "Requesting…" : "Run audit"}
          </button>
        </div>
        <div className="run-status" role="status">
          {run.kind === "idle" && <p>Hosted dashboard shows the measured run; live audit runs only when a robot loop is connected (ROBOT_SCAN_URL).</p>}
          {run.kind === "requesting" && <p>Waiting for the robot loop to confirm {run.layout.name}.</p>}
          {run.kind === "accepted" && (
            <>
              <p>Audit started for {run.layout.name} · <code>{run.runId}</code></p>
              <p>Showing the recorded frame and measured counts while live telemetry is unavailable.</p>
            </>
          )}
          {run.kind === "error" && (
            <p className="run-error">{run.message}</p>
          )}
        </div>
        <figure className="camera">
          <Image
            src="/evidence.jpg"
            alt="Annotated robot view of cartons on two levels of the simulated shelf"
            width={640}
            height={360}
            unoptimized
          />
          <figcaption>
            <strong>Robot camera — measured run {measuredDate}</strong>
            <span>{demoLayout.name} · Centre sweep · <span className="mono">05:34:13 UTC</span> run</span>
          </figcaption>
        </figure>
      </div>
    </section>
  );
}

function DecisionTrail({ events }: { events: DemoEvent[] }) {
  return events.length ? (
    <div className="table-scroll" tabIndex={0} role="region" aria-label="Demo audit trail">
      <table className="trail-table">
        <caption className="sr-only">Demo audit trail, oldest first</caption>
        <thead>
          <tr>
            <th scope="col">Timestamp (UTC)</th>
            <th scope="col">Exception</th>
            <th scope="col">Action</th>
          </tr>
        </thead>
        <tbody>
          {[...events].sort((a, b) => Date.parse(a.timestamp) - Date.parse(b.timestamp)).map((entry) => (
            <tr key={`${entry.exceptionId}-${entry.action}`}>
              <td className="mono"><time dateTime={entry.timestamp}>{new Date(entry.timestamp).toISOString().slice(0, 23).replace("T", " ")}</time></td>
              <th scope="row">Demo #{entry.exceptionId} · <span className="mono">{demoSku.sku}</span></th>
              <td>{actionLabels[entry.action]}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  ) : <p className="secondary">No demo events recorded.</p>;
}


function StockScenarios() {
  const [sel, setSel] = useState<(typeof stockScenarios)[number]>(stockScenarios[0]);
  const [decision, setDecision] = useState<string>("");
  return (
    <section className="panel" id="scenarios">
      <div className="section-bar"><h2>Stock mismatch cases</h2><span className="pill pill-neutral">Separate stock list</span></div>
      <div className="exception-body">
        <p>Synthetic scripted cases: expected stock from <code>fixtures/stock/aisle-3-shelf-a.json</code> (separate from shelf-building fixture), counted values scripted in <code>fixtures/scenarios/</code> — not robot-counted. Compare logic unit-tested. Pick a case, then approve or reject (demo decision, nothing written).</p>
        <div className="demo-actions">
          {stockScenarios.map((sc) => (
            <button key={sc.id} type="button" aria-pressed={sel.id===sc.id} onClick={() => { setSel(sc); setDecision(""); }}>{sc.label}</button>
          ))}
        </div>
        <h3>{sel.label} — {sel.note}</h3>
        <table className="sku-table"><thead><tr><th>SKU</th><th className="qty">System qty</th><th className="qty">Counted</th><th className="qty">Variance</th></tr></thead>
        <tbody>{sel.rows.map((r) => (<tr key={r.sku}><th className="mono">{r.sku}</th><td className="qty mono">{r.expected}</td><td className="qty mono">{r.counted}</td><td className="qty mono">{r.counted - r.expected}</td></tr>))}</tbody></table>
        <div className="demo-actions">
          <span role="status" className="pill pill-neutral">{decision || "Pending human decision"}</span>
          <button type="button" onClick={() => setDecision("Approved (demo — no stock record written)")}>Approve correction</button>
          <button type="button" onClick={() => setDecision("Rejected (demo — stock unchanged, no recount queued)")}>Reject</button>
        </div>
      </div>
    </section>
  );
}

function ShiftReport({ events, ready, logReadFailed }: { events: DemoEvent[]; ready: boolean; logReadFailed: boolean }) {
  const raised = events.filter((entry) => entry.action === "raise").length;
  const resolved = events.length - raised;

  return (
    <section className="panel report" id="report">
      <div className="section-bar">
        <div>
          <h2>Shift audit report</h2>
          <p className="secondary">Measured run · {measuredDate}</p>
        </div>
        <button type="button" onClick={() => window.print()}>Print report</button>
      </div>
      <div className="report-body">
        <div>
          <h3>Measured layout results</h3>
          <div className="table-scroll" tabIndex={0} role="region" aria-label="Measured layout totals">
            <table>
              <caption className="sr-only">System and counted quantities for all measured layouts</caption>
              <thead>
                <tr>
                  <th scope="col">Layout</th>
                  <th scope="col" className="qty">System qty</th>
                  <th scope="col" className="qty">Counted qty</th>
                </tr>
              </thead>
              <tbody>
                {measuredLayouts.map((layout) => (
                  <tr key={layout.id}>
                    <th scope="row">{layout.name}</th>
                    <td className="qty mono">{layout.rows.reduce((sum, row) => sum + row.expected, 0)}</td>
                    <td className="qty mono">{layout.rows.reduce((sum, row) => sum + row.counted, 0)}</td>
                  </tr>
                ))}
              </tbody>
              <tfoot>
                <tr>
                  <th scope="row">{measuredLayouts.length} layouts audited</th>
                  <td className="qty mono">{measuredTotals.expected}</td>
                  <td className="qty mono">{measuredTotals.counted}</td>
                </tr>
              </tfoot>
            </table>
          </div>
          <p className="report-note">
            <b>Accuracy:</b> <span className="mono">100% (5/5)</span> after shelf widening and{" "}
            <span className="mono">20% (1/5)</span> before. The detector did not improve.
          </p>
          <p className="report-note">
            <b>Measured exceptions:</b> <span className="mono">0</span> raised · <span className="mono">0</span> resolved
          </p>
        </div>
        <div>
          <h3>Demo audit trail</h3>
          <p className="demo-report-summary">
            <b>Simulated exceptions:</b>{" "}
            {ready && !logReadFailed ? (
              <><span className="mono">{raised}</span> raised · <span className="mono">{resolved}</span> resolved</>
            ) : "Totals unavailable"}
          </p>
          {ready && !logReadFailed && <DecisionTrail events={events} />}
        </div>
      </div>
    </section>
  );
}

export default function Home() {
  const [layout, setLayout] = useState<Layout>(measuredLayouts[0]);
  const [demoVisible, setDemoVisible] = useState(false);
  const [events, setEvents] = useState<DemoEvent[]>([]);
  const [ready, setReady] = useState(false);
  const [logReadFailed, setLogReadFailed] = useState(false);
  const [storageError, setStorageError] = useState("");
  const [saving, setSaving] = useState<DemoEvent["action"] | null>(null);
  const latest = events.at(-1);

  useEffect(() => {
    function sync() {
      try {
        const stored = readDemoLog();
        setEvents(stored);
        if (!stored.length) setDemoVisible(false);
        setLogReadFailed(false);
      } catch {
        setLogReadFailed(true);
      }
      setReady(true);
    }

    function onStorage(event: StorageEvent) {
      if (event.key === demoStorageKey || event.key === null) sync();
    }

    sync();
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, []);

  async function recordDemoEvent(action: DemoEvent["action"], exceptionId?: number) {
    setSaving(action);
    setStorageError("");
    try {
      const updated = await updateDemoLog((entries) => {
        const last = entries.at(-1);
        if (action === "raise" && last?.action !== "raise") {
          return { action, exceptionId: (last?.exceptionId ?? 0) + 1, timestamp: new Date().toISOString() };
        }
        if (action !== "raise" && last?.action === "raise" && last.exceptionId === exceptionId) {
          return { action, exceptionId, timestamp: new Date().toISOString() };
        }
      });
      setEvents(updated);
      setLogReadFailed(false);
    } catch {
      if (action === "raise") setDemoVisible(false);
      setStorageError("Unable to save the demo event. Check that browser storage is available and try again.");
    } finally {
      setSaving(null);
    }
  }

  function toggleDemo(checked: boolean) {
    setDemoVisible(checked);
    if (checked) void recordDemoEvent("raise");
  }

  function decide(action: Decision) {
    if (!saving && latest?.action === "raise") void recordDemoEvent(action, latest.exceptionId);
  }

  return (
    <>
      <header className="app-header">
        <div className="shell header-inner">
          <a className="skip-link" href="#compare">Skip to inventory comparison</a>
          <span className="wordmark">ShelfCheck</span>
          <nav aria-label="Dashboard sections">
            <a href="#compare">Inventory</a>
            <a href="#exceptions">Exceptions</a>
            <a href="#report">Shift report</a>
          </nav>
        </div>
      </header>
      <main className="shell dashboard">
        <div className="page-heading">
          <h1>Warehouse shelf audit</h1>
          <p>Measured run · <time dateTime="2026-12-01">{measuredDate}</time></p>
        </div>
        <dl className="kpi-strip" aria-label="Measured run totals">
          <div><dt>Layouts audited</dt><dd>{measuredLayouts.length}</dd></div>
          <div><dt>Cartons counted</dt><dd>{measuredTotals.counted}/{measuredTotals.expected}</dd></div>
          <div><dt>Discrepancies</dt><dd>{measuredTotals.discrepancies}</dd></div>
          <div><dt>Count accuracy</dt><dd>{accuracy}% <small>({measuredTotals.exact}/{measuredLayouts.length} layouts exact)</small></dd></div>
        </dl>
        <HonestyPanel />

        <div className="workspace">
          <div className="operations">
            <CompareTable layout={layout} onSelect={setLayout} />
            <section className="panel exceptions" id="exceptions">
              <div className="section-bar">
                <h2>Exception queue</h2>
                <span className="pill pill-match">0 measured</span>
              </div>
              <div className="exception-body">
                <p><strong>No measured exceptions.</strong> All recorded SKU counts matched system quantities.</p>
                <label className="demo-toggle">
                  <input
                    type="checkbox"
                    checked={demoVisible}
                    disabled={!ready || saving !== null}
                    onChange={(event) => toggleDemo(event.target.checked)}
                  />
                  {demoLabel}
                </label>
                {logReadFailed && <p role="status">The saved demo log could not be read in this browser.</p>}
                {storageError && <p role="status" className="run-error">{storageError}</p>}
                {demoVisible && saving !== "raise" && latest && (
                  <div className="demo-case">
                    <div className="demo-line">
                      <h3>Demo #{latest.exceptionId} · {demoLayout.name} · <span className="mono">{demoSku.sku}</span></h3>
                      <span className="pill pill-shortage">Simulated shortage</span>
                    </div>
                    <p>
                      System qty <b className="mono">{demoSku.expected}</b> · Demo counted qty{" "}
                      <b className="mono">{demoCount}</b> · Demo variance <b className="mono">−1</b>
                    </p>
                    <p className="secondary">Camera evidence is unavailable for this simulated shortage.</p>
                    <div className="demo-actions">
                      <span role="status" className="pill pill-neutral">
                        Demo {latest.action === "raise" ? "pending" : actionLabels[latest.action].toLowerCase()}
                      </span>
                      <button type="button" aria-disabled={saving !== null || latest.action !== "raise"} onClick={() => decide("approve")}>Approve</button>
                      <button type="button" aria-disabled={saving !== null || latest.action !== "raise"} onClick={() => decide("reject")}>Reject</button>
                    </div>
                  </div>
                )}
              </div>
            </section>
          </div>
          <LiveRun layout={layout} />
        </div>

        <StockScenarios />
        <ShiftReport events={events} ready={ready} logReadFailed={logReadFailed} />
      </main>
    </>
  );
}

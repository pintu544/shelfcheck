import { measuredLayouts, offlineMessage } from "../../measured-data";

export const runtime = "nodejs";

const scanUrl = "http://127.0.0.1:8000/scan";
const timeoutMs = 2500;

function errorResponse(error: string, status: number) {
  return Response.json({ error }, { status });
}

export async function POST(request: Request) {
  const contentType = request.headers.get("content-type")?.split(";")[0].trim().toLowerCase();
  if (contentType !== "application/json") {
    return errorResponse("Send audit requests as application/json.", 415);
  }

  const body = await request.json().catch(() => null);
  const layoutId = body?.layoutId;
  if (!measuredLayouts.some((layout) => layout.id === layoutId)) {
    return errorResponse("Choose a valid shelf layout.", 400);
  }

  const signal = AbortSignal.timeout(timeoutMs);
  let scan: Response;
  try {
    scan = await fetch(scanUrl, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ layout_id: layoutId }),
      cache: "no-store",
      redirect: "error",
      signal,
    });
  } catch {
    return errorResponse(offlineMessage, 503);
  }

  if (scan.status === 409) {
    return errorResponse("The robot loop already has an audit running.", 409);
  }

  if (!scan.ok) {
    return errorResponse(`Robot loop rejected the audit request (HTTP ${scan.status}).`, 502);
  }

  const result = await scan.json().catch(() => null);
  if (signal.aborted) return errorResponse(offlineMessage, 503);
  if (typeof result?.run_id !== "string" || !result.run_id.trim() || result.status !== "running") {
    return errorResponse("Robot loop did not confirm that the audit started.", 502);
  }

  return Response.json({ runId: result.run_id }, { status: 202 });
}

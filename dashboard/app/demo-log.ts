export const demoStorageKey = "shelfcheck.demo-audit.v1";

export type Decision = "approve" | "reject";

export type DemoEvent = {
  exceptionId: number;
  action: "raise" | Decision;
  timestamp: string;
};

export const actionLabels = {
  raise: "Raised",
  approve: "Approved",
  reject: "Rejected",
};

export function readDemoLog(): DemoEvent[] {
  const stored = localStorage.getItem(demoStorageKey);
  if (stored === null) return [];

  const entries: unknown = JSON.parse(stored);
  if (!Array.isArray(entries)) throw new Error("Invalid demo log.");

  return entries.map((entry, index) => {
    const previous = entries[index - 1];
    if (
      !Number.isSafeInteger(entry?.exceptionId) ||
      entry.exceptionId < 1 ||
      typeof entry.timestamp !== "string" ||
      !Number.isFinite(Date.parse(entry.timestamp)) ||
      (entry.action === "raise"
        ? previous?.action === "raise" || entry.exceptionId !== (previous?.exceptionId ?? 0) + 1
        : !["approve", "reject"].includes(entry.action) ||
          previous?.action !== "raise" ||
          entry.exceptionId !== previous.exceptionId)
    ) {
      throw new Error("Invalid demo log entry.");
    }
    return entry as DemoEvent;
  });
}

export async function updateDemoLog(createEvent: (entries: DemoEvent[]) => DemoEvent | undefined) {
  function writeEvent() {
    const entries = readDemoLog();
    const event = createEvent(entries);
    if (!event) return entries;

    const updated = [...entries, event];
    localStorage.setItem(demoStorageKey, JSON.stringify(updated));
    return updated;
  }

  // Serialize updates across tabs when the browser provides Web Locks.
  return navigator.locks ? navigator.locks.request(demoStorageKey, writeEvent) : writeEvent();
}

import type { Data, Session } from "./types";
export const base = (import.meta.env.VITE_API_URL || "") + "/api/v1/";
export const headers = ():Record<string,string> => {
  if (import.meta.env.VITE_PUBLIC_DEMO === "true"){
    sessionStorage.demoId ||= crypto.randomUUID().replaceAll("-","");
    return {"X-Demo-Session":sessionStorage.demoId}
  }
  return sessionStorage.operator?{Authorization:"Bearer "+sessionStorage.operator}:{};
}
export async function api<T = unknown>(
  path: string,
  method = "GET",
  data?: unknown,
): Promise<T> {
  const upload = data instanceof FormData;
  const r = await fetch(base + path, {
    method,
    headers: {
      ...headers(),
      ...(!upload && data ? { "Content-Type": "application/json" } : {}),
    },
    body: upload ? data : JSON.stringify(data),
  });
  if (!r.ok) {
    if (r.status === 401) {
      sessionStorage.removeItem("operator");
      throw Error("Operator key required");
    }
    throw Error(
      (await r.json().catch(() => ({}))).error || "Service error " + r.status,
    );
  }
  return r.json();
}
export async function load(session: Session): Promise<Data> {
  const id = "?limit=500&session_id=" + session.session_id;
  const [frames, events, summary, alerts, telemetry, queries, zones, settings] =
    await Promise.all(
      [
        "frames",
        "events",
        "analytics/summary",
        "alerts",
        "telemetry",
        "investigator/history",
        "zones",
        "settings",
      ].map((k) => api(k + id)),
    );
  return {
    session,
    frames,
    events,
    summary,
    alerts,
    telemetry,
    queries,
    zones,
    settings,
  } as Data;
}
export const time = (s?: string) => s?.slice(11, 19) || "—";
export const label = (s: string) =>
  s.replaceAll("_", " ").replace(/^./, (m) => m.toUpperCase());
export const scenarios: Record<string, string> = {
  patrol: "Estate patrol",
  normal: "Normal operations",
  gate: "Potential loitering",
  restricted: "Restricted zone entry",
  midnight: "Midnight watch",
  anomaly: "Operational anomaly",
  manual: "Manual ingestion",
};
export const count = (obj: Record<string, number>) =>
  Object.values(obj).reduce((x, y) => x + y, 0);

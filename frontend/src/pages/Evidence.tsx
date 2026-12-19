import { useState, useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import { X, Video, ScanLine } from "lucide-react";
import { Panel, Launch, Rows, Evidence, Tag } from "../components/Common";
import { Button } from "../components/ui/button";
import { api, base, headers, time, label } from "../api";
import type { Frame, Session, EventRow, Props } from "../types";
function Media({ name, video = false }: { name: string; video?: boolean }) {
  const [url, set] = useState("");
  useEffect(() => {
    let active = true,
      src = "";
    fetch(base + "media/" + name, { headers: headers() })
      .then((r) => r.blob())
      .then((blob) => {
        if (active) {
          src = URL.createObjectURL(blob);
          set(src);
        }
      });
    return () => {
      active = false;
      URL.revokeObjectURL(src);
    };
  }, [name]);
  return video ? (
    <video controls className="w-full max-h-96" src={url} />
  ) : (
    <img className="w-full" src={url} alt="Extracted frame" />
  );
}
function Preview({ f }: { f: Frame }) {
  return (
    <div className="stack">
      <div className="preview">
        {f.media_path ? (
          <>
            <Media key={f.media_path} name={f.media_path} />
            {f.objects.map((o, i) => {
              const b = o.bounding_box;
              return (
                b && (
                  <div
                    className="bbox"
                    key={i}
                    style={{
                      left: b[0] * 100 + "%",
                      top: b[1] * 100 + "%",
                      width: (b[2] - b[0]) * 100 + "%",
                      height: (b[3] - b[1]) * 100 + "%",
                    }}
                  >
                    {o.object_class}
                  </div>
                )
              );
            })}
          </>
        ) : (
          <div className="synthetic">
            <ScanLine />
            <small>SIMULATED DESCRIPTION</small>
            <h3>{f.description}</h3>
          </div>
        )}
      </div>
      <p>
        #{f.frame_number} · {f.timestamp} · {f.zone_id} · {f.processing_status}{" "}
        · {f.telemetry_reference ? "Telemetry linked" : "No telemetry"}
      </p>
      {f.media_path && <p>{f.description}</p>}
      {f.objects.map((o, i) => (
        <div key={i}>
          {label(o.object_class)} · {Object.values(o.attributes).join(" ")} ·{" "}
          {(o.confidence * 100).toFixed(0)}%
        </div>
      ))}
    </div>
  );
}
export function Modal({
  id,
  close,
  p,
}: {
  id: string;
  close: () => void;
  p: Props;
}) {
  const { data: f, error } = useQuery({
    queryKey: ["frame", id],
    queryFn: () =>
      api<Frame & { surrounding: Frame[]; events: EventRow[] }>("frames/" + id),
  });
  const [caption, set] = useState("");
  useEffect(() => {
    const esc = (e: KeyboardEvent) => {
      if (e.key === "Escape") close();
    };
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [close]);
  return (
    <div className="shade" onClick={close}>
      <div role="dialog" onClick={(e) => e.stopPropagation()}>
        <Panel
          title={"Evidence · " + id}
          action={
            <button aria-label="Close" onClick={close}>
              <X />
            </button>
          }
        >
          <div className="stack pad">
            {error?.message}
            {f && (
              <>
                <Preview f={f} />
                <h3>Adjacent frames</h3>
                <div className="controls">
                  {f.surrounding.map((x) => (
                    <button
                      className="chip"
                      disabled={id === x.frame_id}
                      key={x.frame_id}
                      onClick={() => p.open(x.frame_id)}
                    >
                      #{x.frame_number} {time(x.timestamp)}
                    </button>
                  ))}
                </div>
                {f.events.map((e) => (
                  <p key={e.event_id}>
                    {label(e.event_type)} · {e.event_id}
                  </p>
                ))}
                {p.settings.vision && f.media_path && (
                  <Button
                    onClick={() =>
                      p.run(async () =>
                        set(
                          JSON.stringify(
                            await api("frames/" + id + "/describe", "POST"),
                          ),
                        ),
                      )
                    }
                  >
                    Send frame to configured vision provider
                  </Button>
                )}
                {caption}
              </>
            )}
          </div>
        </Panel>
      </div>
    </div>
  );
}
export function Surveillance(p: Props) {
  const [idx, set] = useState(0),
    [zone, z] = useState("Unknown"),
    [file, choose] = useState<File>(),
    [stamp, date] = useState("");
  const f = p.frames[idx];
  return (
    <>
      <Panel title="Simulation">
        <div className="pad">
          <Launch {...p} />
        </div>
      </Panel>
      <Panel title="Import video" action={<Video size={17} />}>
        <div className="pad stack">
          <div className="controls">
            <input
              type="file"
              accept=".avi,.mp4,.mov,.webm"
              onChange={(e) => choose(e.target.files?.[0])}
            />
            <label>
              Zone
              <select value={zone} onChange={(e) => z(e.target.value)}>
                <option>Unknown</option>
                {Object.entries(p.zones).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Start UTC · optional
              <input
                type="datetime-local"
                value={stamp}
                onChange={(e) => date(e.target.value)}
              />
            </label>
            <Button
              disabled={!file || p.busy}
              onClick={() =>
                p.run(async () => {
                  const data = new FormData();
                  data.append("file", file!);
                  p.select(
                    (
                      await api<Session>(
                        "videos?zone=" +
                          zone +
                          (stamp ? "&start=" + stamp + ":00Z" : ""),
                        "POST",
                        data,
                      )
                    ).session_id,
                  );
                })
              }
            >
              Process video
            </Button>
          </div>
          <p>
            {import.meta.env.VITE_PUBLIC_DEMO==="true"?"10 MiB · first 12 samples":"50 MiB · first 120 samples"} · {p.settings.rules.sample_seconds}s
            interval ·{" "}
            {p.settings.detector
              ? "YOLO loaded"
              : "Extraction only, YOLO unavailable"}{" "}
            · defaults to upload time
          </p>
        </div>
      </Panel>
      {p.session.metadata.video && (
        <Media name={p.session.metadata.video} video />
      )}
      {f && (
        <Panel
          title="Frame review"
          action={
            <button className="link" onClick={() => p.open(f.frame_id)}>
              Inspect frame
            </button>
          }
        >
          <div className="pad stack">
            <Preview f={f} />
            <input
              aria-label="Frame position"
              type="range"
              min={0}
              max={p.frames.length - 1}
              value={idx}
              onChange={(e) => set(+e.target.value)}
            />
            <div className="controls">
              {p.frames.map((x, i) => (
                <button
                  className="chip"
                  disabled={idx === i}
                  key={x.frame_id}
                  onClick={() => set(i)}
                >
                  #{x.frame_number} {time(x.timestamp)}
                </button>
              ))}
            </div>
          </div>
        </Panel>
      )}
    </>
  );
}
export function Events(p: Props) {
  const [filter, set] = useState<Record<string, string>>({}),
    [selected, choose] = useState<EventRow>(),
    [offset, page] = useState(0);
  const params = new URLSearchParams({
    session_id: p.session.session_id,
    limit: "30",
    offset: String(offset),
  });
  Object.entries(filter).forEach(([k, v]) => {
    if (v)
      params.set(
        k,
        ["start", "end"].includes(k)
          ? v + (v.length === 16 ? ":00" : "") + "Z"
          : v,
      );
  });
  const result = useQuery({
    queryKey: ["results", params.toString()],
    queryFn: () => api<EventRow[]>("events?" + params),
  });
  const tid = selected?.object_track_id;
  const track = useQuery({
    queryKey: ["track", tid],
    enabled: !!tid,
    queryFn: () =>
      api<{
        first_seen: string;
        last_seen: string;
        associated_frame_ids: string[];
        tracking_confidence: number;
      }>("objects/" + tid + "/history"),
  });
  const input = (k: string) => ({
    value: filter[k] || "",
    onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
      page(0);
      choose(undefined);
      set({ ...filter, [k]: e.target.value });
    },
  });
  return (
    <>
      <Panel title="Search memory">
        <div className="controls pad">
          <input placeholder="Search descriptions" {...input("q")} />
          <select {...input("object_class")}>
            <option value="">All objects</option>
            <option>person</option>
            <option>vehicle</option>
          </select>
          <select {...input("zone")}>
            <option value="">All zones</option>
            {Object.entries(p.zones).map(([k, v]) => (
              <option value={k} key={k}>
                {v}
              </option>
            ))}
          </select>
          <select {...input("event_type")}>
            <option value="">All events</option>
            {Object.keys(p.summary.events).map((k) => (
              <option key={k} value={k}>
                {label(k)}
              </option>
            ))}
          </select>
          {["start", "end"].map((k) => (
            <label key={k}>
              {label(k)} UTC
              <input type="datetime-local" step="1" {...input(k)} />
            </label>
          ))}
        </div>
      </Panel>
      {selected && (
        <Panel
          title={label(selected.event_type)}
          action={
            <button onClick={() => choose(undefined)}>
              <X />
            </button>
          }
        >
          <div className="pad stack">
            <p>
              {selected.description} · {selected.source} · {selected.event_id}
            </p>
            <Evidence ids={selected.evidence_frame_ids} open={p.open} />
            {tid && track.data && (
              <>
                <h3>Estimated track · {tid}</h3>
                <p>
                  {time(track.data.first_seen)} – {time(track.data.last_seen)}{" "}
                  UTC · {Math.round(track.data.tracking_confidence * 100)}%
                  association score
                </p>
                <Evidence ids={track.data.associated_frame_ids} open={p.open} />
              </>
            )}
          </div>
        </Panel>
      )}
      <Panel
        title="Event history"
        action={
          <div className="flex gap-3">
            <button disabled={!offset} onClick={() => page(offset - 30)}>
              Previous
            </button>
            <button
              disabled={result.data?.length !== 30}
              onClick={() => page(offset + 30)}
            >
              Next
            </button>
          </div>
        }
      >
        {result.error?.message}
        <Rows list={result.data || []} p={p} choose={choose} />
      </Panel>
    </>
  );
}
export function Alerts(p: Props) {
  return (
    <>
      {!p.alerts.length && "No alerts in this session"}
      {p.alerts.map((a) => (
        <Panel
          key={a.alert_id}
          title={a.rule_id + " · " + a.title}
          action={<Tag value={a.severity} />}
        >
          <div className="stack pad">
            <p>
              {a.timestamp} · {a.status} · {a.event_id}
            </p>
            <h3>{a.description}</h3>
            <p>{a.recommended_action}</p>
            <Evidence ids={a.evidence_frame_ids} open={p.open} />
            <div className="controls">
              {["acknowledged", "resolved", "open"].map((status, i) => (
                <Button
                  key={status}
                  variant="outline"
                  disabled={status === a.status || p.busy}
                  onClick={() =>
                    p.run(() =>
                      api("alerts/" + a.alert_id, "PATCH", { status }),
                    )
                  }
                >
                  {["Acknowledge", "Resolve", "Reopen"][i]}
                </Button>
              ))}
            </div>
          </div>
        </Panel>
      ))}
    </>
  );
}

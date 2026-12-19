import {
  ScanLine,
  Boxes,
  ShieldAlert,
  Route,
  BatteryCharging,
  Navigation,
  Radio,
  Plane,
  Timer,
} from "lucide-react";
import {
  AreaChart,
  Area,
  ResponsiveContainer,
  XAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";
import { Panel, More, Rows, Launch, Tag } from "../components/Common";
import { Property } from "../components/Map";
import { Button } from "../components/ui/button";
import { api, count, time, label } from "../api";
import type { Props, RecordMap, Summary } from "../types";
import { useQuery } from "@tanstack/react-query";

function Stats({ summary: s }: Props) {
  return (
    <div className="stats">
      {[
        {
          icon: ScanLine,
          name: "Frames processed",
          value: s.frames,
          sub: s.failed ? s.failed + " failed" : "Indexed frames",
        },
        {
          icon: Boxes,
          name: "Object sightings",
          value: count(s.objects),
          sub: s.tracks + " estimated tracks",
        },
        {
          icon: ShieldAlert,
          name: "Security alerts",
          value: count(s.severity),
          sub: s.open + " unresolved",
        },
        {
          icon: Timer,
          name: "Session duration",
          value:
            Math.floor(s.duration / 60) +
            ":" +
            String(Math.floor(s.duration % 60)).padStart(2, "0"),
          sub: "Minutes / seconds",
        },
      ].map(({ name, value, sub, icon: Icon }) => (
        <section key={name} className="stat">
          <div>
            {name}
            <b>{value}</b>
            <small>{sub}</small>
          </div>
          <Icon size={22} />
        </section>
      ))}
    </div>
  );
}
function Timeline({ frames, events, alerts }: Props) {
  const data = frames.map((f) => ({
    time: time(f.timestamp),
    Events: events.filter((e) => e.start_timestamp === f.timestamp).length,
    Alerts: alerts.filter((a) => a.timestamp === f.timestamp).length,
  }));
  return (
    <Panel
      title="Activity timeline"
      action={
        <small className="legend">
          ● Events　<span>● Alerts</span>
        </small>
      }
    >
      <div className="chart">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data} margin={{ left: 18, right: 18, top: 14 }}>
            <defs>
              <linearGradient id="wash" x2="0" y2="1">
                <stop stopColor="#36d2ef" stopOpacity=".35" />
                <stop offset="1" stopColor="#36d2ef" stopOpacity="0" />
              </linearGradient>
            </defs>
            <CartesianGrid vertical={false} stroke="#233245" />
            <XAxis
              dataKey="time"
              minTickGap={20}
              tickLine={false}
              axisLine={false}
              tickMargin={8}
            />
            <Tooltip
              contentStyle={{ background: "#101c2d", borderColor: "#34475e" }}
            />
            <Area
              type="monotone"
              dataKey="Events"
              stroke="#54dcf6"
              strokeWidth={2}
              fill="url(#wash)"
            />
            <Area
              type="monotone"
              dataKey="Alerts"
              stroke="#ffb554"
              fill="none"
              strokeWidth={2}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </Panel>
  );
}
function Drone(p: Props) {
  const f = p.frames.at(-1),
    t = p.telemetry.find((t) => t.telemetry_id === f?.telemetry_reference);
  return (
    <Panel
      title="Drone telemetry"
      action={<Tag value={t ? t.flight_status : "unavailable"} />}
    >
      <div className="drone">
        <Plane size={32} />
        <div>
          <h3>{p.session.drone_id}</h3>
          {p.zones[f?.zone_id || ""] || "Location unknown"}
        </div>
        <div className="ml-auto flex items-center gap-2 text-teal-300">
          <BatteryCharging />
          {t ? t.battery_percentage + "%" : "—"}
        </div>
      </div>
      <div className="metrics">
        {[
          ["Altitude", t ? t.altitude_m + " m" : "—"],
          ["Speed", t ? t.speed_mps + " m/s" : "—"],
          ["Heading", t ? t.heading_degrees + "°" : "—"],
          ["GPS quality", t?.gps_quality || "—"],
        ].map(([k, v]) => (
          <div key={k}>
            {k}
            <b>{v}</b>
          </div>
        ))}
      </div>
      <div className="coords">
        <Navigation size={14} />{" "}
        {t ? t.latitude + "°, " + t.longitude + "°" : "Coordinates unavailable"}
      </div>
    </Panel>
  );
}
function Site(p: Props) {
  return (
    <Panel
      title="Property map"
      action={
        <span className="flex items-center gap-2">
          <Route size={14} /> Zone sequence
        </span>
      }
    >
      <Property {...p} />
    </Panel>
  );
}
export function Overview(p: Props) {
  return (
    <>
      <Stats {...p} />
      <div className="split">
        <Site {...p} />
        <Drone {...p} />
      </div>
      <div className="split">
        <Panel title="Recent events" action={<More to="/events" />}>
          <Rows list={p.events.slice(-5).reverse()} p={p} />
        </Panel>
        <div className="stack">
          <Panel title="Alert severity" action={<More to="/alerts" />}>
            <div className="levels">
              {["critical", "high", "medium", "low"].map((k) => (
                <div key={k}>
                  <b>{p.summary.severity[k] || 0}</b>
                  <Tag value={k} />
                </div>
              ))}
            </div>
          </Panel>
          <Timeline {...p} />
        </div>
      </div>
    </>
  );
}
export function Mission(p: Props) {
  return (
    <>
      <Panel
        title="Flight operations"
        action={
          <span className="flex items-center gap-2">
            <Radio size={15} />
            {p.session.processing_mode === "simulation"
              ? "Simulated link"
              : "Recorded video"}
          </span>
        }
      >
        <div className="pad stack">
          <Launch {...p} />
          <p>
            Simulation loads the sequence immediately. Stop to close the record.
          </p>
          <div>
            {p.session.status !== "completed" ? (
              <Button
                variant="outline"
                disabled={p.busy}
                onClick={() =>
                  p.run(() =>
                    api(
                      "sessions/" +
                        p.session.session_id +
                        (p.session.status === "ready" ? "/start" : "/stop"),
                      "POST",
                    ),
                  )
                }
              >
                {p.session.status === "ready" ? "Start" : "Stop"} selected
                session
              </Button>
            ) : (
              "Completed · " + p.session.session_id
            )}
          </div>
        </div>
      </Panel>
      <div className="split">
        <Site {...p} />
        <Drone {...p} />
      </div>
      <Timeline {...p} />
    </>
  );
}
function Distribution({ title, values }: { title: string; values: RecordMap }) {
  return (
    <Panel title={title}>
      <div className="pad stack">
        {Object.entries(values).map(([k, v]) => (
          <div key={k}>
            {label(k)} · {v}
            <div
              className="mt-2 bg-cyan-400 h-1 rounded"
              style={{ width: (v / count(values)) * 100 + "%" }}
            />
          </div>
        ))}
        {!count(values) && "No records"}
      </div>
    </Panel>
  );
}
export function Analytics(p: Props) {
  const s = p.summary;
  const compare = useQuery({
    queryKey: ["compare", p.session.session_id],
    queryFn: async () =>
      Promise.all(
        (await api<{ session_id: string }[]>("sessions?limit=6")).map((x) =>
          api<Summary>("analytics/summary?session_id=" + x.session_id),
        ),
      ),
  });
  return (
    <>
      <Stats {...p} />
      <Panel
        title="Monitoring report"
        action={
          <a
            className="link"
            download="mission.json"
            href={
              "data:application/json;charset=utf-8," +
              encodeURIComponent(JSON.stringify(s, null, 2))
            }
          >
            Export JSON
          </a>
        }
      >
        <div className="pad stack">
          <h3>{s.headline}</h3>
          <p>
            {s.first} – {s.last} · {s.anomalies} operational alerts · {s.tracks}{" "}
            estimated tracks
          </p>
          {s.incidents.map((a) => (
            <button
              key={a.alert_id}
              className="text-left"
              onClick={() => p.open(a.evidence_frame_ids[0])}
            >
              {time(a.timestamp)} · {a.rule_id} · {a.description}
            </button>
          ))}
        </div>
      </Panel>
      <Timeline {...p} />
      <div className="pair">
        <Distribution
          title="Zone activity"
          values={Object.fromEntries(
            Object.entries(s.zones).map(([k, v]) => [p.zones[k] || k, v]),
          )}
        />
        <Distribution title="Object observations" values={s.objects} />
        <Distribution title="Alert severity" values={s.severity} />
        <Distribution title="Event counts" values={s.events} />
      </div>
      <Panel title="Recent sessions">
        <div className="stack pad">
          {compare.data?.map((x) => (
            <button
              className="text-left link"
              key={x.session_id}
              onClick={() => p.select(x.session_id)}
            >
              {x.session_id} · {x.headline}
            </button>
          ))}
        </div>
      </Panel>
    </>
  );
}

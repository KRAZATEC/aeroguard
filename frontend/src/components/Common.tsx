import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { ArrowUpRight, ScanLine, ChevronRight } from "lucide-react";
import { Button } from "./ui/button";
import { scenarios, time, label } from "../api";
import type { Props, EventRow } from "../types";
export function Panel({
  title,
  action,
  children,
}: {
  title: string;
  action?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section>
      <header>
        <h2>{title}</h2>
        {action}
      </header>
      {children}
    </section>
  );
}
export function More({ to }: { to: string }) {
  return (
    <Link className="link" to={to}>
      View all <ArrowUpRight size={15} />
    </Link>
  );
}
export function Tag({ value }: { value: string }) {
  return <span className={"tag " + value}>{value}</span>;
}
export function Evidence({
  ids,
  open,
}: {
  ids: string[];
  open: Props["open"];
}) {
  return (
    <div className="flex flex-wrap gap-2">
      {ids.map((id) => (
        <button title={id} className="chip" key={id} onClick={() => open(id)}>
          <ScanLine size={14} />
          {id.slice(0, 7)}
        </button>
      ))}
    </div>
  );
}
export function Launch({ launch, busy, settings }: Props) {
  const [scenario, set] = useState("patrol"),
    [step, interval] = useState(15);
  return (
    <div className="controls">
      <label>
        Simulation
        <select value={scenario} onChange={(e) => set(e.target.value)}>
          {settings.scenarios.map((k) => (
            <option value={k} key={k}>
              {scenarios[k]}
            </option>
          ))}
        </select>
      </label>
      <label>
        Step · seconds
        <input
          className="w-24"
          type="number"
          min={1}
          max={300}
          value={step}
          onChange={(e) => interval(+e.target.value)}
        />
      </label>
      <Button disabled={busy} onClick={() => launch(scenario, step)}>
        Start session
      </Button>
    </div>
  );
}
export function Rows({
  list,
  p,
  choose,
}: {
  list: EventRow[];
  p: Props;
  choose?: (e: EventRow) => void;
}) {
  return (
    <div>
      {list.map((e) => (
        <button
          key={e.event_id}
          className="event"
          onClick={() => (choose ? choose(e) : p.open(e.evidence_frame_ids[0]))}
        >
          <time>{time(e.start_timestamp)}</time>
          <strong>
            <i className={"dot " + e.severity} />
            {label(e.event_type)}
          </strong>
          <span>{p.zones[e.zone_id] || "Unknown"}</span>
          <Tag value={e.severity} />
          <ChevronRight size={15} />
        </button>
      ))}
      {!list.length && <p className="pad">No matching events</p>}
    </div>
  );
}

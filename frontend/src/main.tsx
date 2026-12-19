import { createRoot } from "react-dom/client";
import { useState } from "react";
import {
  HashRouter,
  NavLink,
  useLocation,
  Routes,
  Route,
} from "react-router-dom";
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
} from "@tanstack/react-query";
import {
  LayoutDashboard,
  RadioTower,
  Video,
  Layers3,
  ShieldAlert,
  Bot,
  ChartNoAxesCombined,
  Settings2,
  MapPin,
  Activity,
  ChevronRight,
  RefreshCw,
} from "lucide-react";
import { Overview, Mission, Analytics } from "./pages/Overview";
import { Events, Alerts, Surveillance, Modal } from "./pages/Evidence";
import { Investigator, Settings } from "./pages/Operator";
import { Button } from "./components/ui/button";
import { Tag } from "./components/Common";
import { api, load, scenarios } from "./api";
import type { Session, Props } from "./types";
import "./styles.css";
const client = new QueryClient({
  defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } },
});
const views = [
  { path: "/", title: "Overview", Icon: LayoutDashboard, Page: Overview },
  {
    path: "/mission",
    title: "Mission Control",
    Icon: RadioTower,
    Page: Mission,
  },
  {
    path: "/surveillance",
    title: "Surveillance",
    Icon: Video,
    Page: Surveillance,
  },
  { path: "/events", title: "Event Intelligence", Icon: Layers3, Page: Events },
  {
    path: "/alerts",
    title: "Security Alerts",
    Icon: ShieldAlert,
    Page: Alerts,
  },
  {
    path: "/investigator",
    title: "AI Investigator",
    Icon: Bot,
    Page: Investigator,
  },
  {
    path: "/analytics",
    title: "Analytics",
    Icon: ChartNoAxesCombined,
    Page: Analytics,
  },
  { path: "/settings", title: "Settings", Icon: Settings2, Page: Settings },
];
async function create(scenario: string, interval: number) {
  const s = await api<Session>("sessions", "POST", { scenario, interval });
  return api<Session>("sessions/" + s.session_id + "/start", "POST");
}
function Logo() {
  return (
    <div className="brand">
      <svg width="35" height="37" viewBox="0 0 40 40">
        <path fill="#4ce2f4" d="M20 1 39 33 26 27 20 15 14 27 1 33Z" />
        <path fill="#91a4ff" d="M20 22 27 36 20 32 13 36Z" />
      </svg>
      AEROGUARD
    </div>
  );
}
function App() {
  const [id, select] = useState(""),
    [fid, open] = useState(""),
    [error, fail] = useState(""),
    [busy, wait] = useState(false);
  const loc = useLocation();
  const sessions = useQuery({
    queryKey: ["sessions"],
    queryFn: async () => {
      const list = await api<Session[]>("sessions");
      return list.length ? list : [await create("patrol", 15)];
    },
  });
  const s =
    sessions.data?.find((x) => x.session_id === id) || sessions.data?.[0];
  const data = useQuery({
    queryKey: ["data", s?.session_id],
    enabled: !!s,
    queryFn: () => load(s!),
    refetchInterval: s?.status === "active" ? 20000 : false,
  });
  async function run(fn: () => Promise<unknown>) {
    wait(true);
    fail("");
    try {
      await fn();
      await client.invalidateQueries();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  function launch(scenario: string, interval: number) {
    run(async () => select((await create(scenario, interval)).session_id));
  }
  const message = sessions.error?.message || data.error?.message;
  if (message)
    return (
      <main className="welcome">
        <Logo />
        <h2>{message}</h2>
        <form
          className="controls"
          onSubmit={(e) => {
            e.preventDefault();
            sessionStorage.operator =
              new FormData(e.currentTarget).get("key") || "";
            location.reload();
          }}
        >
          <input type="password" name="key" placeholder="Operator key" />
          <Button>Reconnect</Button>
        </form>
      </main>
    );
  if (!s || !data.data)
    return (
      <main className="welcome">
        <Logo />
        Opening session…
      </main>
    );
  const p: Props = {
    ...data.data,
    session: s,
    open,
    run,
    launch,
    select,
    busy,
  };
  return (
    <>
      <aside>
        <Logo />
        <nav>
          {views.map(({ path, title, Icon }) => (
            <NavLink key={path} to={path}>
              <Icon size={18} />
              {title}
              {path === "/alerts" && p.summary.open > 0 && (
                <em>{p.summary.open}</em>
              )}
            </NavLink>
          ))}
        </nav>
        <footer>
          <Activity size={17} /> API connected
        </footer>
      </aside>
      <main>
        {import.meta.env.VITE_PUBLIC_DEMO==="true"&&<div className="bg-amber-950 text-amber-200 text-center p-2 text-xs">Free demo · Temporary storage · Use non-sensitive footage only · 10 MiB and 12 samples per clip</div>}
        <div className="top">
          <MapPin size={16} /> Northstar Industrial Estate{" "}
          <ChevronRight size={14} />
          <Tag value={s.processing_mode} />
          <span className="grow" />
          <button title="Refresh" onClick={() => run(async () => {})}>
            <RefreshCw size={16} className={busy ? "animate-spin" : ""} />
          </button>
          <span className="avatar">OP</span>
        </div>
        <div className="content stack">
          <div className="heading">
            <div>
              <h1>{views.find((v) => v.path === loc.pathname)?.title}</h1>
              <small>
                {s.start_timestamp.slice(0, 10)}　/　UTC　/　{s.drone_id}
              </small>
            </div>
            <div className="controls">
              <Tag value={s.status} />
              <select
                aria-label="Session"
                value={s.session_id}
                onChange={(e) => select(e.target.value)}
              >
                {sessions.data?.map((x) => (
                  <option key={x.session_id} value={x.session_id}>
                    {x.processing_mode === "video"
                      ? "Video"
                      : scenarios[x.scenario]}{" "}
                    · {x.session_id.slice(0, 6)}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <Routes>
            {views.map(({ path, Page }) => (
              <Route
                path={path}
                key={path}
                element={<Page key={s.session_id} {...p} />}
              />
            ))}
          </Routes>
        </div>
      </main>
      {fid && <Modal key={fid} id={fid} close={() => open("")} p={p} />}
      {error && (
        <button role="alert" className="toast" onClick={() => fail("")}>
          {error} ×
        </button>
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(
  <QueryClientProvider client={client}>
    <HashRouter>
      <App />
    </HashRouter>
  </QueryClientProvider>,
);

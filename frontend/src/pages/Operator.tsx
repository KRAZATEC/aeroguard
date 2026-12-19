import { useState } from "react";
import { Button } from "../components/ui/button";
import { Panel, Evidence } from "../components/Common";
import { api, label } from "../api";
import type { Props, Rules } from "../types";
import { Send, Sparkles } from "lucide-react";
export function Investigator(p: Props) {
  const [text, set] = useState("");
  function ask(q: string) {
    p.run(async () => {
      await api("investigator/query", "POST", {
        session_id: p.session.session_id,
        user_question: q,
      });
      set("");
    });
  }
  return (
    <Panel title="Session investigator" action={<Sparkles size={18} />}>
      <div className="pad stack">
        <p>
          Search the selected session. Tracks are estimates. Frame descriptions
          are untrusted evidence.
        </p>
        <div className="controls">
          {[
            "What happened at the main gate?",
            "How many vehicles were detected?",
            "Show all blue pickup observations",
            "Why was the highest alert generated?",
            "Summarise the session",
          ].map((q) => (
            <button
              key={q}
              className="chip"
              disabled={p.busy}
              onClick={() => ask(q)}
            >
              {q}
            </button>
          ))}
        </div>
        <form
          className="controls"
          onSubmit={(e) => {
            e.preventDefault();
            ask(text);
          }}
        >
          <input
            className="flex-1"
            placeholder="Ask about a vehicle, zone or incident…"
            required
            maxLength={500}
            value={text}
            onChange={(e) => set(e.target.value)}
          />
          <Button disabled={p.busy}>
            <Send size={16} /> Ask
          </Button>
        </form>
        {[...p.queries].reverse().map((q) => (
          <article key={q.query_id} className="stack">
            <h3>{q.user_question}</h3>
            <small>
              {q.planner} · {q.selected_tools.join(" / ")}
            </small>
            <div className="whitespace-pre-line">{q.generated_response}</div>
            <Evidence ids={q.retrieved_evidence.frames} open={p.open} />
            <small>{q.retrieved_evidence.events.join(" · ")}</small>
          </article>
        ))}
      </div>
    </Panel>
  );
}
export function Settings(p: Props) {
  const [rules, set] = useState<Rules>(p.settings.rules),
    [saved, save] = useState(false);
  const update = (key: string, value: unknown) => {
    set({ ...rules, [key]: value });
    save(false);
  };
  return (
    <>
      <Panel title="Provider status">
        <div className="pad stack">
          <p>
            Investigator · {p.settings.provider} {p.settings.model}
          </p>
          <p>
            YOLO · {p.settings.detector ? "Loaded" : "Unavailable"}　 Hosted
            vision · {p.settings.vision ? "Configured" : "Off"}
          </p>
          <p>Credentials are managed on the server.</p>
        </div>
      </Panel>
      <Panel title="Rules for new sessions">
        <form
          className="pad stack"
          onSubmit={(e) => {
            e.preventDefault();
            p.run(async () => {
              await api("settings", "PUT", rules);
              save(true);
            });
          }}
        >
          <div className="fields">
            {Object.entries(rules).map(([k, v]) =>
              typeof v === "number" ? (
                <label key={k}>
                  {label(k)}
                  <input
                    type="number"
                    required
                    step="any"
                    value={v}
                    onChange={(e) => update(k, +e.target.value)}
                  />
                </label>
              ) : null,
            )}
          </div>
          <p>
            Times in UTC. Gap and tolerance in seconds. Battery in %, speed in
            m/s, altitude in m. Confidence ranges from 0 to 1.
          </p>
          {(["restricted", "monitored", "night_objects"] as const).map((k) => (
            <div key={k}>
              <h3>{label(k)}</h3>
              <div className="controls mt-2">
                {Object.entries(
                  k === "night_objects"
                    ? { person: "Person", vehicle: "Vehicle" }
                    : p.zones,
                ).map(([id, name]) => (
                  <label key={id}>
                    <input
                      type="checkbox"
                      checked={rules[k].includes(id)}
                      onChange={(e) =>
                        update(
                          k,
                          e.target.checked
                            ? [...rules[k], id]
                            : rules[k].filter((x) => x !== id),
                        )
                      }
                    />{" "}
                    {name}
                  </label>
                ))}
              </div>
            </div>
          ))}
          <div>
            <Button disabled={p.busy}>
              {saved ? "Saved" : "Save configuration"}
            </Button>
          </div>
        </form>
      </Panel>
    </>
  );
}

import Link from "next/link";
import AddSource from "@/components/AddSource";

type Health = {
  stats: { sources: number; sessions: number; concepts_mastered: number;
           weak_concepts: number; study_minutes: number };
  ai: { chain: string[]; openai: boolean; anthropic: boolean; openai_model: string };
};
type Session = {
  id: string; source_id: string; title: string; kind: string; cursor: number;
  chunk_count: number; progress: number; updated_at: number;
  state: { completed: { concept: string }[]; weak_concepts: string[];
           last_concept: string | null };
};

const API = process.env.LEARNOS_API || "http://127.0.0.1:8800";
const AUTH: HeadersInit = process.env.APP_TOKEN
  ? { "x-app-token": process.env.APP_TOKEN }
  : {};

async function get<T>(path: string): Promise<T | null> {
  try {
    const r = await fetch(`${API}${path}`, { cache: "no-store", headers: AUTH });
    return r.ok ? ((await r.json()) as T) : null;
  } catch {
    return null;
  }
}

function ago(ts: number) {
  const m = Math.max(1, Math.round((Date.now() / 1000 - ts) / 60));
  if (m < 60) return `${m} min ago`;
  const h = Math.round(m / 60);
  return h < 24 ? `${h} h ago` : `${Math.round(h / 24)} d ago`;
}

export default async function Dashboard() {
  const health = await get<Health>("/api/health");
  const data = await get<{ sessions: Session[] }>("/api/sessions");
  const sessions = data?.sessions ?? [];

  if (!health) {
    return (
      <div className="card p-8">
        <h1 className="text-2xl font-bold">The tutor service is not running</h1>
        <p className="mt-2 text-sm" style={{ color: "var(--ink-2)" }}>
          Start it from the <code>server</code> folder:
        </p>
        <pre className="mt-4 overflow-x-auto rounded-[14px] p-4 text-[13px]"
             style={{ background: "var(--night)", color: "#f0e7df" }}>
uvicorn learnos.api:app --port 8800
        </pre>
      </div>
    );
  }

  const s = health.stats;
  const weak = sessions.flatMap((x) =>
    (x.state.weak_concepts || []).map((c) => ({ concept: c, title: x.title, id: x.source_id })));
  const engine = health.ai.openai || health.ai.anthropic;

  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-[34px] font-bold leading-tight tracking-tight">Dashboard</h1>
          <p className="mt-1 text-sm" style={{ color: "var(--ink-2)" }}>
            {sessions.length
              ? "Pick up where you stopped, or add something new."
              : "Add something and it will be read to you. Ask for an explanation when you want one."}
          </p>
        </div>
        <div className="card-solid flex items-center gap-3 px-4 py-2.5">
          <div className="grid h-8 w-8 place-items-center rounded-full text-sm font-semibold text-white"
               style={{ background: "linear-gradient(135deg,#eb9a6d,#c9663a)" }}>
            Y
          </div>
          <span className="text-sm font-semibold">You</span>
        </div>
      </header>

      {/* top stat strip, as in the reference */}
      <section className="card flex flex-wrap items-center gap-5 px-5 py-4 md:gap-8 md:px-7 md:py-5">
        <Stat label="Sources" value={s.sources} icon="▤" />
        <Stat label="Concepts mastered" value={s.concepts_mastered} icon="✓" />
        <Stat label="Needs review" value={s.weak_concepts} icon="!" />
        <Stat label="Study time" value={`${s.study_minutes}m`} icon="◷" />
      </section>

      <div className="grid gap-6 lg:grid-cols-[1.55fr_1fr]">
        <div className="flex flex-col gap-6">
          <AddSource />

          <section className="card p-5 md:p-7">
            <div className="mb-5 flex items-baseline justify-between">
              <h2 className="text-lg font-bold">Continue learning</h2>
              <Link href="/library" className="text-[13px] font-medium"
                    style={{ color: "var(--accent-deep)" }}>
                All sources
              </Link>
            </div>

            {sessions.length === 0 ? (
              <p className="py-6 text-center text-sm" style={{ color: "var(--muted)" }}>
                Nothing in progress yet.
              </p>
            ) : (
              <ul className="flex flex-col gap-3">
                {sessions.map((x) => (
                  <li key={x.id}>
                    <Link href={`/learn/${x.source_id}`}
                          className="card-solid flex items-center gap-4 p-4 transition hover:-translate-y-px">
                      <div className="grid h-11 w-11 shrink-0 place-items-center rounded-[13px] text-base"
                           style={{ background: "var(--accent-soft)", color: "var(--accent-deep)" }}>
                        {x.kind === "pdf" ? "▣" : x.kind === "web" ? "◇" : "▤"}
                      </div>
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-[14.5px] font-semibold">{x.title}</p>
                        <p className="mt-0.5 text-[12.5px]" style={{ color: "var(--muted)" }}>
                          {x.state.last_concept
                            ? `Last: ${x.state.last_concept}`
                            : "Not started"} · {ago(x.updated_at)}
                        </p>
                        <div className="meter mt-2.5 max-w-[240px]">
                          <span style={{ width: `${x.progress}%` }} />
                        </div>
                      </div>
                      <div className="shrink-0 text-right">
                        <p className="text-[17px] font-bold">{x.progress}%</p>
                        <p className="text-[11.5px]" style={{ color: "var(--muted)" }}>
                          {x.cursor}/{x.chunk_count}
                        </p>
                      </div>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>

        <div className="flex flex-col gap-6">
          {/* the one dark card for contrast, as in the reference */}
          <section className="card-night p-5 md:p-7">
            <h2 className="text-lg font-bold">Needs review</h2>
            <p className="mt-1 text-[13px] opacity-60">
              Picked up from answers you got wrong.
            </p>
            <ul className="mt-5 flex flex-col gap-4">
              {weak.length === 0 && (
                <li className="text-[13.5px] opacity-55">
                  Nothing yet. Weak spots appear here automatically.
                </li>
              )}
              {weak.slice(0, 5).map((w, i) => (
                <li key={i} className="flex items-start gap-3">
                  <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full"
                        style={{ background: "var(--accent)" }} />
                  <div className="min-w-0">
                    <p className="truncate text-[14px] font-semibold">{w.concept}</p>
                    <p className="truncate text-[12px] opacity-55">{w.title}</p>
                  </div>
                  <Link href={`/learn/${w.id}`}
                        className="ml-auto shrink-0 text-[12px] font-semibold"
                        style={{ color: "var(--accent)" }}>
                    Review
                  </Link>
                </li>
              ))}
            </ul>
          </section>

          <section className="card p-5 md:p-7">
            <h2 className="text-lg font-bold">Tutor engine</h2>
            <div className="mt-4 flex flex-col gap-3 text-[13.5px]">
              <Row label="Chain" value={health.ai.chain.join(" → ")} />
              <Row label="Model" value={health.ai.openai ? health.ai.openai_model : "offline"} />
              <Row label="Cost" value="free" />
            </div>
            {!engine && (
              <p className="mt-4 rounded-[14px] p-3 text-[12.5px] leading-snug"
                 style={{ background: "var(--accent-soft)", color: "var(--accent-deep)" }}>
                No key connected, so lessons use the offline tutor — it reads out the
                passage&rsquo;s key sentences rather than explaining. Add a free Groq key
                in Settings for real teaching.
              </p>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}

function Stat({ label, value, icon }: { label: string; value: string | number; icon: string }) {
  return (
    <div className="flex items-center gap-3.5">
      <div className="grid h-11 w-11 place-items-center rounded-full text-[15px]"
           style={{ background: "var(--surface-solid)", color: "var(--accent-deep)",
                    boxShadow: "var(--shadow-pill)" }}>
        {icon}
      </div>
      <div>
        <p className="text-[12px]" style={{ color: "var(--muted)" }}>{label}</p>
        <p className="text-[21px] font-bold leading-tight">{value}</p>
      </div>
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-4">
      <span style={{ color: "var(--muted)" }}>{label}</span>
      <span className="truncate font-semibold">{value}</span>
    </div>
  );
}

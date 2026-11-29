import Link from "next/link";
import { apiGet, ago, KIND_ICON } from "@/lib/api";

type Session = {
  id: string; source_id: string; title: string; kind: string;
  cursor: number; chunk_count: number; progress: number; updated_at: number;
  sessions_count: number;
  state: {
    completed: { concept: string }[];
    weak_concepts: string[];
    last_concept: string | null;
  };
};

export const dynamic = "force-dynamic";

export default async function ContinueLearning() {
  const data = await apiGet<{ sessions: Session[] }>("/api/sessions");

  if (!data) {
    return (
      <div className="card p-8">
        <h1 className="text-xl font-bold">The tutor service is not answering</h1>
        <p className="mt-2 text-sm" style={{ color: "var(--ink-2)" }}>
          On a free plan it sleeps after 15 minutes idle. Reload in a moment.
        </p>
      </div>
    );
  }

  const sessions = data.sessions;
  const weak = sessions.flatMap((s) =>
    (s.state.weak_concepts || []).map((c) => ({ concept: c, title: s.title, id: s.source_id })));

  return (
    <div className="flex flex-col gap-6">
      <header>
        <h1 className="text-[32px] font-bold leading-tight tracking-tight">Continue Learning</h1>
        <p className="mt-1 text-sm" style={{ color: "var(--ink-2)" }}>
          Everything you have started, and exactly where you stopped.
        </p>
      </header>

      {sessions.length === 0 ? (
        <section className="card p-10 text-center">
          <p className="text-[15px] font-semibold">Nothing in progress</p>
          <p className="mx-auto mt-2 max-w-sm text-[13.5px]" style={{ color: "var(--muted)" }}>
            Open something from your library and take the first lesson. The tutor
            remembers where you got to.
          </p>
          <Link href="/library" className="btn btn-accent mt-5 inline-flex">My Library</Link>
        </section>
      ) : (
        <div className="grid gap-6 lg:grid-cols-[1.5fr_1fr]">
          <section className="card p-5 md:p-7">
            <h2 className="mb-5 text-lg font-bold">In progress</h2>
            <ul className="flex flex-col gap-3">
              {sessions.map((s) => (
                <li key={s.id}>
                  <Link href={`/learn/${s.source_id}`}
                        className="card-solid flex items-start gap-4 p-4 transition hover:-translate-y-px">
                    <div className="grid h-11 w-11 shrink-0 place-items-center rounded-[13px] text-base"
                         style={{ background: "var(--accent-soft)", color: "var(--accent-deep)" }}>
                      {KIND_ICON[s.kind] || "▤"}
                    </div>
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-[14.5px] font-semibold">{s.title}</p>
                      <p className="mt-0.5 truncate text-[12.5px]" style={{ color: "var(--muted)" }}>
                        {s.state.last_concept
                          ? `Last taught: ${s.state.last_concept}`
                          : "Not started"} · {ago(s.updated_at)}
                      </p>
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        {(s.state.completed || []).slice(-3).map((c, i) => (
                          <span key={i} className="chip chip-quiet">{c.concept}</span>
                        ))}
                        {(s.state.weak_concepts || []).slice(0, 2).map((c) => (
                          <span key={c} className="chip">{c}</span>
                        ))}
                      </div>
                      <div className="meter mt-2.5 max-w-[260px]">
                        <span style={{ width: `${s.progress}%` }} />
                      </div>
                    </div>
                    <div className="shrink-0 text-right">
                      <p className="text-[17px] font-bold">{s.progress}%</p>
                      <p className="text-[11.5px]" style={{ color: "var(--muted)" }}>
                        {s.cursor}/{s.chunk_count}
                      </p>
                    </div>
                  </Link>
                </li>
              ))}
            </ul>
          </section>

          <section className="card-night h-fit p-5 md:p-7">
            <h2 className="text-lg font-bold">Needs review</h2>
            <p className="mt-1 text-[13px] opacity-60">
              Concepts you answered wrong at least once.
            </p>
            <ul className="mt-5 flex flex-col gap-4">
              {weak.length === 0 && (
                <li className="text-[13.5px] opacity-55">
                  Nothing yet — these appear automatically.
                </li>
              )}
              {weak.slice(0, 8).map((w, i) => (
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
        </div>
      )}
    </div>
  );
}

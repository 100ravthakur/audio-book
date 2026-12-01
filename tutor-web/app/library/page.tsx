import Link from "next/link";
import DeleteSource from "@/components/DeleteSource";
import { apiGet, ago, KIND_ICON } from "@/lib/api";

type Source = {
  id: string; title: string; kind: string; origin: string;
  chunk_count: number; cursor: number | null; progress: number;
  updated_at: number;
};

export const dynamic = "force-dynamic";

export default async function Library() {
  const data = await apiGet<{ sources: Source[] }>("/api/sources");

  if (!data) {
    return (
      <div className="card p-8">
        <h1 className="text-xl font-bold">The tutor service is not answering</h1>
        <p className="mt-2 text-sm" style={{ color: "var(--ink-2)" }}>
          On a free plan it sleeps after 15 minutes idle and takes about a minute
          to wake. Reload shortly.
        </p>
      </div>
    );
  }

  const sources = data.sources;

  return (
    <div className="flex flex-col gap-6">
      <header>
        <h1 className="text-[32px] font-bold leading-tight tracking-tight">My Library</h1>
        <p className="mt-1 text-sm" style={{ color: "var(--ink-2)" }}>
          {sources.length
            ? `${sources.length} source${sources.length === 1 ? "" : "s"}.`
            : "Nothing here yet."}
        </p>
      </header>

      {sources.length === 0 ? (
        <section className="card p-10 text-center">
          <p className="text-[15px] font-semibold">Your library is empty</p>
          <p className="mx-auto mt-2 max-w-sm text-[13.5px]" style={{ color: "var(--muted)" }}>
            Add a link, a PDF or some text from the dashboard and the tutor will
            start teaching it.
          </p>
          <Link href="/" className="btn btn-accent mt-5 inline-flex">Add something</Link>
        </section>
      ) : (
        <section className="card p-5 md:p-7">
          <ul className="flex flex-col gap-3">
            {sources.map((s) => (
              <li key={s.id} className="card-solid flex items-center gap-2 p-4 transition hover:-translate-y-px">
                <Link href={`/learn/${s.id}`}
                      className="flex min-w-0 flex-1 items-center gap-4">
                  <div className="grid h-11 w-11 shrink-0 place-items-center rounded-[13px] text-base"
                       style={{ background: "var(--accent-soft)", color: "var(--accent-deep)" }}>
                    {KIND_ICON[s.kind] || "▤"}
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-[14.5px] font-semibold">{s.title}</p>
                    <p className="mt-0.5 truncate text-[12.5px]" style={{ color: "var(--muted)" }}>
                      {s.kind.toUpperCase()} · {s.chunk_count} parts · added {ago(s.updated_at)}
                    </p>
                    {s.progress > 0 && (
                      <div className="meter mt-2.5 max-w-[240px]">
                        <span style={{ width: `${s.progress}%` }} />
                      </div>
                    )}
                  </div>
                  <span className="shrink-0 text-[13px] font-semibold"
                        style={{ color: s.progress ? "var(--ink)" : "var(--muted)" }}>
                    {s.progress ? `${s.progress}%` : "not started"}
                  </span>
                </Link>
                <DeleteSource id={s.id} title={s.title} />
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

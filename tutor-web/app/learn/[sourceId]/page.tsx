import Workspace from "@/components/Workspace";

const API = process.env.LEARNOS_API || "http://127.0.0.1:8800";
const AUTH: HeadersInit = process.env.APP_TOKEN
  ? { "x-app-token": process.env.APP_TOKEN }
  : {};

export default async function LearnPage({
  params,
}: {
  params: Promise<{ sourceId: string }>;
}) {
  const { sourceId } = await params;

  let opened = null;
  try {
    const r = await fetch(`${API}/api/learn/start`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...AUTH },
      body: JSON.stringify({ source_id: sourceId }),
      cache: "no-store",
    });
    if (r.ok) opened = await r.json();
  } catch {
    /* handled below */
  }

  if (!opened) {
    return (
      <div className="card p-8">
        <h1 className="text-xl font-bold">Could not open that source</h1>
        <p className="mt-2 text-sm" style={{ color: "var(--ink-2)" }}>
          Either the tutor service is not running, or the source was removed.
        </p>
      </div>
    );
  }

  return <Workspace initial={opened} />;
}

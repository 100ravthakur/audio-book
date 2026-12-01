"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

/** Remove a source, its parts and everything learned about it. */
export default function DeleteSource({ id, title }: { id: string; title: string }) {
  const router = useRouter();
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function remove() {
    setBusy(true);
    setError("");
    try {
      const r = await fetch(`/api/sources/${id}`, { method: "DELETE" });
      if (!r.ok) throw new Error("Could not delete that.");
      setAsking(false);
      router.refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  if (!asking) {
    return (
      <button
        onClick={(e) => { e.preventDefault(); setAsking(true); }}
        className="shrink-0 rounded-[9px] px-2.5 py-1.5 text-[12px] opacity-50 transition hover:opacity-100"
        style={{ color: "var(--warn, #a4452f)" }}
        title={`Delete ${title}`}
      >
        Delete
      </button>
    );
  }

  return (
    <span className="flex shrink-0 items-center gap-2">
      {error && <span className="text-[11.5px]" style={{ color: "var(--accent-deep)" }}>{error}</span>}
      <span className="text-[11.5px]" style={{ color: "var(--muted)" }}>Sure?</span>
      <button
        onClick={(e) => { e.preventDefault(); remove(); }}
        disabled={busy}
        className="rounded-[9px] px-2.5 py-1.5 text-[12px] font-semibold text-white"
        style={{ background: "#a4452f" }}
      >
        {busy ? "…" : "Delete"}
      </button>
      <button
        onClick={(e) => { e.preventDefault(); setAsking(false); }}
        className="rounded-[9px] px-2.5 py-1.5 text-[12px]"
        style={{ color: "var(--muted)" }}
      >
        Keep
      </button>
    </span>
  );
}

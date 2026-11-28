"use client";

import { useRouter } from "next/navigation";
import { useRef, useState } from "react";

export default function AddSource() {
  const router = useRouter();
  const fileRef = useRef<HTMLInputElement>(null);
  const [url, setUrl] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function send(body: FormData) {
    setBusy(true);
    setError("");
    try {
      const r = await fetch("/api/sources", { method: "POST", body });
      const data = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(data.detail || "Could not read that source.");
      router.push(`/learn/${data.source_id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setBusy(false);
    }
  }

  return (
    <section className="card p-5 md:p-7">
      <h2 className="text-lg font-bold">Add something to learn</h2>
      <p className="mt-1 text-[13px]" style={{ color: "var(--ink-2)" }}>
        A link, a PDF, an EPUB, or text you paste.
      </p>

      <div className="mt-5 flex flex-wrap gap-3">
        <input
          className="field min-w-[220px] flex-1"
          placeholder="https://example.com/article"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && url.trim()) {
              const fd = new FormData();
              fd.append("url", url.trim());
              send(fd);
            }
          }}
          disabled={busy}
        />
        <button
          className="btn btn-accent"
          disabled={busy || !url.trim()}
          onClick={() => {
            const fd = new FormData();
            fd.append("url", url.trim());
            send(fd);
          }}
        >
          {busy ? "Reading…" : "Add"}
        </button>
      </div>

      <button
        className="mt-3 w-full rounded-[16px] border border-dashed py-5 text-[13.5px] transition"
        style={{ borderColor: "rgba(43,37,33,0.16)", color: "var(--muted)" }}
        disabled={busy}
        onClick={() => fileRef.current?.click()}
      >
        Drop a PDF, EPUB or text file — or click to choose
      </button>
      <input
        ref={fileRef}
        type="file"
        hidden
        accept=".pdf,.epub,.txt,.md"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (!f) return;
          const fd = new FormData();
          fd.append("file", f);
          send(fd);
        }}
      />

      {error && (
        <p className="mt-3 text-[13px]" style={{ color: "var(--accent-deep)" }}>
          {error}
        </p>
      )}
    </section>
  );
}

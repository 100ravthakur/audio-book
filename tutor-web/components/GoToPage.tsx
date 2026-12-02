"use client";

import { useState } from "react";

/**
 * Open the book where you want it.
 *
 * Parts of a PDF carry the page they came from, so a page number can be
 * resolved to the part that contains it — and whichever mode you are in,
 * reading, teaching or interviewing, carries on from there.
 */
export default function GoToPage({ outline, onGo }: {
  outline: { ord: number; page: number | null }[];
  onGo: (ord: number) => void;
}) {
  const [value, setValue] = useState("");
  const [error, setError] = useState("");

  const paged = outline.filter((o) => o.page != null) as { ord: number; page: number }[];
  if (paged.length === 0) return null;      // not a paged document

  const first = paged[0].page;
  const last = paged[paged.length - 1].page;

  function go() {
    const n = parseInt(value, 10);
    if (!Number.isFinite(n)) { setError("Enter a page number."); return; }
    // The part that contains this page: the last one that starts at or before it.
    let hit = paged[0];
    for (const p of paged) if (p.page <= n) hit = p;
    if (n < first || n > last) {
      setError(`This document runs from page ${first} to ${last}.`);
      return;
    }
    setError("");
    onGo(hit.ord);
  }

  return (
    <div className="mt-5">
      <p className="eyebrow mb-2">Go to page</p>
      <div className="flex gap-2">
        <input
          className="field py-2 text-[13px]"
          inputMode="numeric"
          placeholder={`${first}–${last}`}
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && go()}
          aria-label="Page number"
        />
        <button className="btn shrink-0" style={{ padding: "8px 14px" }} onClick={go}>
          Go
        </button>
      </div>
      {error && (
        <p className="mt-1.5 text-[11.5px]" style={{ color: "var(--accent-deep)" }}>{error}</p>
      )}
    </div>
  );
}

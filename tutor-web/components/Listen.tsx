"use client";

import { useEffect, useRef, useState } from "react";

type Cue = [number, number, string];

/**
 * Reads a lesson aloud and lights each word as it is spoken.
 *
 * The speech service reports when it says every word, so the text can follow
 * the voice exactly — and clicking a word seeks the audio to it.
 */
export default function Listen({ text, voice }: { text: string; voice: string }) {
  const [cues, setCues] = useState<Cue[] | null>(null);
  const [at, setAt] = useState(-1);
  const [busy, setBusy] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [error, setError] = useState("");
  const audio = useRef<HTMLAudioElement | null>(null);
  const frame = useRef(0);

  useEffect(() => () => {
    cancelAnimationFrame(frame.current);
    audio.current?.pause();
  }, []);

  // A new voice invalidates the narration we already fetched.
  useEffect(() => {
    audio.current?.pause();
    audio.current = null;
    setCues(null);
    setAt(-1);
    setPlaying(false);
  }, [voice]);

  function follow() {
    frame.current = requestAnimationFrame(follow);
    const a = audio.current;
    if (!a || !cuesRef.current) return;
    const t = a.currentTime;
    const c = cuesRef.current;
    let lo = 0, hi = c.length - 1, best = -1;
    while (lo <= hi) {
      const mid = (lo + hi) >> 1;
      if (c[mid][0] <= t) { best = mid; lo = mid + 1; } else hi = mid - 1;
    }
    setAt(best);
  }

  const cuesRef = useRef<Cue[] | null>(null);
  useEffect(() => { cuesRef.current = cues; }, [cues]);

  async function toggle() {
    if (audio.current && !audio.current.paused) {
      audio.current.pause();
      setPlaying(false);
      return;
    }
    if (audio.current) {
      audio.current.play();
      setPlaying(true);
      return;
    }
    setBusy(true);
    setError("");
    try {
      const r = await fetch("/api/speak", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, voice }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || "Could not read that aloud.");

      const cueData = await fetch(d.cues_url).then((x) => x.json());
      setCues(cueData.cues as Cue[]);

      const a = new Audio(d.audio_url);
      a.onended = () => { setPlaying(false); setAt(-1); };
      a.onpause = () => setPlaying(false);
      a.onplay = () => setPlaying(true);
      audio.current = a;
      await a.play();
      cancelAnimationFrame(frame.current);
      follow();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  function seek(i: number) {
    if (!audio.current || !cues) return;
    audio.current.currentTime = cues[i][0] + 0.01;
    audio.current.play();
  }

  return (
    <>
      <button
        onClick={toggle}
        disabled={busy}
        className="mt-2 inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-[11.5px] font-semibold transition"
        style={{ background: "var(--accent-soft)", color: "var(--accent-deep)" }}
        title="Read this aloud"
      >
        {busy ? "Preparing…" : playing ? "❙❙ Pause" : "▶ Listen"}
      </button>
      {error && (
        <p className="mt-1 text-[11.5px]" style={{ color: "var(--accent-deep)" }}>
          {error}
        </p>
      )}
      {cues && <ReadAlong text={text} cues={cues} at={at} onSeek={seek} />}
    </>
  );
}

/** The same words, re-rendered so one of them can be lit. */
function ReadAlong({ text, cues, at, onSeek }:
  { text: string; cues: Cue[]; at: number; onSeek: (i: number) => void }) {
  const parts: React.ReactNode[] = [];
  let cursor = 0;
  cues.forEach(([, , word], i) => {
    const idx = text.indexOf(word, cursor);
    if (idx < 0) return;
    if (idx > cursor) parts.push(text.slice(cursor, idx));
    parts.push(
      <span
        key={i}
        onClick={() => onSeek(i)}
        className="cursor-pointer rounded-[3px]"
        style={
          i === at
            ? { background: "var(--accent)", color: "#fff", padding: "1px 3px",
                margin: "0 -2px" }
            : i < at
              ? { color: "var(--ink)" }
              : undefined
        }
      >
        {word}
      </span>,
    );
    cursor = idx + word.length;
  });
  parts.push(text.slice(cursor));

  return (
    <div className="mt-3 whitespace-pre-wrap rounded-[13px] p-3 text-[14px] leading-relaxed"
         style={{ background: "rgba(255,255,255,.55)", color: "var(--muted)" }}>
      {parts}
    </div>
  );
}

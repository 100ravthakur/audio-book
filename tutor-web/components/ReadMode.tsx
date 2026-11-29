"use client";

import { useCallback, useEffect, useRef, useState } from "react";

type Part = { ord: number; heading: string | null; text: string };
type Cue = [number, number, string];
type Ready = { audio: HTMLAudioElement; cues: Cue[]; text: string };

/**
 * Reads the whole document aloud, straight through.
 *
 * The voice service works a part at a time, so the next part is synthesised
 * and preloaded while the current one is still playing. That keeps the
 * boundaries from stalling, and means you press play once for the entire
 * document rather than once per paragraph.
 */
export default function ReadMode({
  sourceId, voice, startAt, onPart,
}: {
  sourceId: string; voice: string; startAt: number;
  onPart?: (ord: number) => void;
}) {
  const [parts, setParts] = useState<Part[] | null>(null);
  const [idx, setIdx] = useState(startAt);
  const [playing, setPlaying] = useState(false);
  const [preparing, setPreparing] = useState(false);
  const [error, setError] = useState("");
  const [cues, setCues] = useState<Cue[] | null>(null);
  const [at, setAt] = useState(-1);
  const [rate, setRate] = useState(1);

  const cache = useRef<Map<number, Ready>>(new Map());
  const current = useRef<HTMLAudioElement | null>(null);
  const cuesRef = useRef<Cue[] | null>(null);
  const frame = useRef(0);
  const idxRef = useRef(startAt);

  useEffect(() => { cuesRef.current = cues; }, [cues]);
  useEffect(() => { idxRef.current = idx; }, [idx]);

  // Changing voice invalidates everything already synthesised.
  useEffect(() => {
    cache.current.forEach((r) => r.audio.pause());
    cache.current.clear();
    current.current?.pause();
    current.current = null;
    setPlaying(false);
    setCues(null);
    setAt(-1);
  }, [voice]);

  useEffect(() => {
    let dead = false;
    fetch(`/api/sources/${sourceId}/parts`)
      .then((r) => r.json())
      .then((d) => { if (!dead) setParts(d.parts || []); })
      .catch(() => { if (!dead) setError("Could not load the document."); });
    return () => {
      dead = true;
      cancelAnimationFrame(frame.current);
      current.current?.pause();
      cache.current.forEach((r) => r.audio.pause());
    };
  }, [sourceId]);

  const prepare = useCallback(async (i: number, list: Part[]): Promise<Ready | null> => {
    if (i < 0 || i >= list.length) return null;
    const hit = cache.current.get(i);
    if (hit) return hit;
    const r = await fetch("/api/speak", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: list[i].text, voice }),
    });
    const d = await r.json();
    if (!r.ok) throw new Error(d.detail || "Could not read that aloud.");
    const cueData = await fetch(d.cues_url).then((x) => x.json());
    const audio = new Audio(d.audio_url);
    audio.preload = "auto";
    const ready: Ready = { audio, cues: cueData.cues as Cue[], text: cueData.text };
    cache.current.set(i, ready);
    return ready;
  }, [voice]);

  const follow = useCallback(() => {
    frame.current = requestAnimationFrame(follow);
    const a = current.current, c = cuesRef.current;
    if (!a || !c) return;
    const t = a.currentTime;
    let lo = 0, hi = c.length - 1, best = -1;
    while (lo <= hi) {
      const mid = (lo + hi) >> 1;
      if (c[mid][0] <= t) { best = mid; lo = mid + 1; } else hi = mid - 1;
    }
    setAt(best);
  }, []);

  const playFrom = useCallback(async (i: number) => {
    const list = parts;
    if (!list || i < 0 || i >= list.length) { setPlaying(false); return; }
    setError("");
    setPreparing(!cache.current.has(i));
    try {
      const ready = await prepare(i, list);
      setPreparing(false);
      if (!ready) return;

      current.current?.pause();
      current.current = ready.audio;
      ready.audio.playbackRate = rate;
      setIdx(i);
      setCues(ready.cues);
      setAt(-1);
      onPart?.(list[i].ord);

      ready.audio.onended = () => {
        if (idxRef.current + 1 < list.length) playFrom(idxRef.current + 1);
        else setPlaying(false);
      };
      ready.audio.onpause = () => setPlaying(false);
      ready.audio.onplay = () => setPlaying(true);
      await ready.audio.play();
      cancelAnimationFrame(frame.current);
      follow();

      // Get the next one ready while this plays — that is what makes it
      // continuous rather than one part at a time.
      prepare(i + 1, list).catch(() => {});
    } catch (e) {
      setPreparing(false);
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [parts, prepare, follow, onPart, rate]);

  function toggle() {
    const a = current.current;
    if (a && !a.paused) { a.pause(); return; }
    if (a) { a.play(); return; }
    playFrom(idx);
  }

  function setSpeed(v: number) {
    setRate(v);
    if (current.current) current.current.playbackRate = v;
  }

  if (error && !parts) {
    return <p className="p-7 text-[13.5px]" style={{ color: "var(--accent-deep)" }}>{error}</p>;
  }
  if (!parts) {
    return <p className="p-7 text-[13.5px]" style={{ color: "var(--muted)" }}>Loading…</p>;
  }

  const part = parts[idx];
  const words = parts.reduce((n, p) => n + p.text.split(/\s+/).length, 0);

  return (
    <div className="flex h-full flex-col">
      <div className="flex flex-wrap items-center gap-3 border-b p-5"
           style={{ borderColor: "var(--hairline)" }}>
        <button className="btn btn-accent" onClick={toggle} disabled={preparing}>
          {preparing ? "Preparing…" : playing ? "❙❙ Pause" : "▶ Read it all"}
        </button>
        <button className="btn" onClick={() => playFrom(idx - 1)} disabled={idx === 0}>
          ← Previous
        </button>
        <button className="btn" onClick={() => playFrom(idx + 1)}
                disabled={idx >= parts.length - 1}>
          Next →
        </button>
        <select className="field w-auto py-2 text-[13px]" value={rate}
                onChange={(e) => setSpeed(Number(e.target.value))}>
          {[0.75, 1, 1.25, 1.5, 1.75, 2].map((v) => (
            <option key={v} value={v}>{v}×</option>
          ))}
        </select>
        <span className="ml-auto text-[12.5px]" style={{ color: "var(--muted)" }}>
          part {idx + 1} of {parts.length} · {words.toLocaleString()} words
        </span>
      </div>

      {error && (
        <p className="px-5 pt-3 text-[13px]" style={{ color: "var(--accent-deep)" }}>{error}</p>
      )}

      <div className="flex-1 overflow-y-auto p-5 md:p-7">
        <p className="eyebrow mb-3">{part.heading || `Part ${idx + 1}`}</p>
        <ReadAlong
          text={cues ? (cache.current.get(idx)?.text ?? part.text) : part.text}
          cues={cues}
          at={at}
          onSeek={(i) => {
            if (current.current && cues) {
              current.current.currentTime = cues[i][0] + 0.01;
              current.current.play();
            }
          }}
        />
      </div>
    </div>
  );
}

/** The text, with the word being spoken lit up. Click a word to jump there. */
function ReadAlong({ text, cues, at, onSeek }: {
  text: string; cues: Cue[] | null; at: number; onSeek: (i: number) => void;
}) {
  const style = {
    fontFamily: '"Iowan Old Style", Georgia, serif',
    fontSize: "17px",
    lineHeight: 1.85,
    maxWidth: "62ch",
    color: "var(--ink-2)",
    whiteSpace: "pre-wrap" as const,
  };
  if (!cues) return <div style={style}>{text}</div>;

  const out: React.ReactNode[] = [];
  let cursor = 0;
  cues.forEach(([, , word], i) => {
    const k = text.indexOf(word, cursor);
    if (k < 0) return;
    if (k > cursor) out.push(text.slice(cursor, k));
    out.push(
      <span key={i} onClick={() => onSeek(i)} className="cursor-pointer rounded-[3px]"
            style={i === at
              ? { background: "var(--accent)", color: "#fff", padding: "1px 3px", margin: "0 -2px" }
              : i < at ? { color: "var(--ink)" } : undefined}>
        {word}
      </span>,
    );
    cursor = k + word.length;
  });
  out.push(text.slice(cursor));
  return <div style={style}>{out}</div>;
}

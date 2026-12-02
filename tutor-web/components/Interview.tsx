"use client";

import { useCallback, useEffect, useRef, useState } from "react";

type Q = { question: string; model_answer: string };
type Score = {
  score: number; verdict: string; covered: string[]; missing: string[];
  feedback: string; better_answer: string;
};

/**
 * A spoken mock interview.
 *
 * It asks a question out loud, listens to the answer you say, marks what you
 * actually said against the answer in your own document, and tells you what
 * you left out. Reading a question bank does not rehearse anyone; being asked
 * and having to answer does.
 *
 * Speech recognition is the browser's own, so it costs nothing. Where it is
 * unavailable you can type instead and everything else works the same.
 */
export default function Interview({ sourceId, ord, voice }: {
  sourceId: string; ord: number; voice: string;
}) {
  const [qs, setQs] = useState<Q[] | null>(null);
  const [i, setI] = useState(0);
  const [heard, setHeard] = useState("");
  const [listening, setListening] = useState(false);
  const [busy, setBusy] = useState("");
  const [score, setScore] = useState<Score | null>(null);
  const [error, setError] = useState("");
  const [supported, setSupported] = useState(true);
  const rec = useRef<any>(null);
  const audio = useRef<HTMLAudioElement | null>(null);

  useEffect(() => {
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    setSupported(Boolean(SR));
    return () => { rec.current?.stop?.(); audio.current?.pause(); };
  }, []);

  useEffect(() => {
    setBusy("questions"); setError(""); setQs(null); setI(0); setScore(null); setHeard("");
    fetch("/api/interview/questions", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ source_id: sourceId, ord }),
    })
      .then((r) => r.json())
      .then((d) => setQs(d.questions || []))
      .catch(() => setError("Could not read the questions from this part."))
      .finally(() => setBusy(""));
  }, [sourceId, ord]);

  const say = useCallback(async (text: string) => {
    if (!text) return;
    try {
      const r = await fetch("/api/speak", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, voice }),
      });
      const d = await r.json();
      if (!r.ok) return;
      audio.current?.pause();
      audio.current = new Audio(d.audio_url);
      audio.current.play().catch(() => {});
    } catch { /* speech is a bonus here, not the point */ }
  }, [voice]);

  function listen() {
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SR) return;
    const r = new SR();
    r.lang = "en-IN";
    r.continuous = true;
    r.interimResults = true;
    let settled = "";
    r.onresult = (e: any) => {
      let interim = "";
      for (let k = e.resultIndex; k < e.results.length; k++) {
        const t = e.results[k][0].transcript;
        if (e.results[k].isFinal) settled += t + " "; else interim += t;
      }
      setHeard((settled + interim).trim());
    };
    r.onerror = (e: any) => {
      setError(e.error === "not-allowed"
        ? "The microphone is blocked. Allow it in the address bar and try again."
        : `Microphone: ${e.error}`);
      setListening(false);
    };
    r.onend = () => setListening(false);
    rec.current = r;
    setHeard(""); setScore(null); setError("");
    r.start();
    setListening(true);
  }

  function stop() { rec.current?.stop?.(); setListening(false); }

  async function submit() {
    if (!qs || !heard.trim()) return;
    stop();
    setBusy("scoring"); setError("");
    try {
      const r = await fetch("/api/interview/score", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: qs[i].question, model_answer: qs[i].model_answer, answer: heard,
        }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || "Could not mark that.");
      setScore(d);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy("");
    }
  }

  function next() {
    setScore(null); setHeard(""); setError("");
    setI((n) => Math.min(n + 1, (qs?.length ?? 1) - 1));
  }

  if (busy === "questions") {
    return <p className="p-7 text-[13.5px]" style={{ color: "var(--muted)" }}>
      Reading the questions out of this part…
    </p>;
  }
  if (error && !qs) {
    return <p className="p-7 text-[13.5px]" style={{ color: "var(--accent-deep)" }}>{error}</p>;
  }
  if (!qs || qs.length === 0) {
    return <div className="p-7">
      <p className="text-[15px] font-semibold">No questions in this part</p>
      <p className="mt-2 text-[13.5px]" style={{ color: "var(--muted)" }}>
        Pick a part of the document that poses questions, from the outline on the left.
      </p>
    </div>;
  }

  const q = qs[i];
  const band = score && (score.score >= 75 ? "var(--sage)"
    : score.score >= 45 ? "var(--amber, #c9863a)" : "var(--warn, #a4452f)");

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-3 border-b p-5" style={{ borderColor: "var(--hairline)" }}>
        <span className="chip">Question {i + 1} of {qs.length}</span>
        <button className="btn" onClick={() => say(q.question)}>🔊 Hear it</button>
        <button className="btn ml-auto" onClick={next} disabled={i >= qs.length - 1}>
          Skip →
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-5 md:p-7">
        <p className="eyebrow mb-2">They ask</p>
        <p className="text-[19px] font-semibold leading-snug"
           style={{ fontFamily: '"Iowan Old Style", Georgia, serif' }}>
          {q.question}
        </p>

        {!score && (
          <div className="mt-6">
            {supported ? (
              <button className={listening ? "btn" : "btn btn-accent"}
                      onClick={listening ? stop : listen}>
                {listening ? "■ Stop and mark it" : "🎤 Answer out loud"}
              </button>
            ) : (
              <p className="mb-2 text-[12.5px]" style={{ color: "var(--muted)" }}>
                This browser has no speech recognition — type your answer instead.
              </p>
            )}

            <textarea
              className="field mt-3 min-h-[120px]"
              placeholder={listening ? "Listening…" : "Your answer"}
              value={heard}
              onChange={(e) => setHeard(e.target.value)}
            />
            <div className="mt-3 flex items-center gap-3">
              <button className="btn btn-accent" onClick={submit}
                      disabled={!heard.trim() || busy === "scoring"}>
                {busy === "scoring" ? "Marking…" : "Mark my answer"}
              </button>
              <span className="text-[12px]" style={{ color: "var(--muted)" }}>
                {heard.trim() ? `${heard.trim().split(/\s+/).length} words` : "say about 20 seconds"}
              </span>
            </div>
          </div>
        )}

        {error && <p className="mt-3 text-[13px]" style={{ color: "var(--accent-deep)" }}>{error}</p>}

        {score && (
          <div className="mt-6 flex flex-col gap-4">
            <div className="card-solid flex items-center gap-4 p-4">
              <div className="grid h-14 w-14 shrink-0 place-items-center rounded-full text-[18px] font-bold"
                   style={{ background: "var(--accent-soft)", color: band as string }}>
                {score.score}
              </div>
              <div className="min-w-0">
                <p className="text-[14px] font-semibold capitalize">{score.verdict}</p>
                <p className="mt-0.5 text-[13.5px]" style={{ color: "var(--ink-2)" }}>
                  {score.feedback}
                </p>
              </div>
            </div>

            {score.covered.length > 0 && (
              <div>
                <p className="eyebrow mb-2">You covered</p>
                <ul className="flex flex-col gap-1.5">
                  {score.covered.map((c, k) => (
                    <li key={k} className="text-[13.5px]" style={{ color: "var(--ink-2)" }}>✓ {c}</li>
                  ))}
                </ul>
              </div>
            )}
            {score.missing.length > 0 && (
              <div>
                <p className="eyebrow mb-2">You left out</p>
                <ul className="flex flex-col gap-1.5">
                  {score.missing.map((c, k) => (
                    <li key={k} className="text-[13.5px]" style={{ color: "var(--accent-deep)" }}>· {c}</li>
                  ))}
                </ul>
              </div>
            )}

            {score.better_answer && (
              <div className="card-solid p-4">
                <div className="mb-2 flex items-center gap-3">
                  <p className="eyebrow">A stronger version</p>
                  <button className="btn" style={{ padding: "4px 10px", fontSize: 12 }}
                          onClick={() => say(score.better_answer)}>
                    🔊 Hear it
                  </button>
                </div>
                <p className="text-[14.5px] leading-relaxed"
                   style={{ fontFamily: '"Iowan Old Style", Georgia, serif', color: "var(--ink-2)" }}>
                  {score.better_answer}
                </p>
              </div>
            )}

            <div className="flex gap-3">
              <button className="btn btn-accent" onClick={next} disabled={i >= qs.length - 1}>
                Next question →
              </button>
              <button className="btn" onClick={() => { setScore(null); setHeard(""); }}>
                Try this one again
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

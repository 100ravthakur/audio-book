"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import Listen from "./Listen";
import ReadMode from "./ReadMode";
import Interview from "./Interview";
import GoToPage from "./GoToPage";

type Msg = { id: string; role: string; action: string | null; content: string;
             concept: string | null };
type Outline = { ord: number; heading: string | null; page: number | null; done: boolean };
type Recap = {
  title: string; position: number; total: number; completed: string[]; weak: string[];
  last_concept: string | null; last_explanation: string | null;
  last_question: string | null; sessions: number;
  actions: { action: string; label: string; why: string }[];
};
type Opened = {
  session: { id: string; cursor: number; difficulty: string };
  source: { id: string; title: string; kind: string };
  total: number; returning: boolean; recap: Recap | null;
  outline: Outline[]; messages: Msg[];
};

const LEVELS = ["beginner", "intermediate", "advanced"] as const;
const VOICES = [
  ["en-IN-NeerjaNeural", "Neerja"],
  ["en-IN-PrabhatNeural", "Prabhat"],
  ["en-US-AriaNeural", "Aria"],
  ["en-GB-SoniaNeural", "Sonia"],
  ["hi-IN-SwaraNeural", "Swara"],
] as const;

export default function Workspace({ initial }: { initial: Opened }) {
  const [state, setState] = useState(initial);
  const [msgs, setMsgs] = useState<Msg[]>(initial.messages);
  const [answer, setAnswer] = useState("");
  const [busy, setBusy] = useState<"" | "lesson" | "answer">("");
  const [error, setError] = useState("");
  const [showRecap, setShowRecap] = useState(initial.returning);
  const [difficulty, setDifficulty] = useState(initial.session.difficulty);
  const [voice, setVoice] = useState(VOICES[0][0] as string);
  // Two ways to use a document: have it read, or be taught it.
  const [howMode, setHowMode] = useState<"read" | "teach" | "interview">("read");
  const feed = useRef<HTMLDivElement>(null);

  useEffect(() => {
    feed.current?.scrollTo({ top: feed.current.scrollHeight, behavior: "smooth" });
  }, [msgs, busy]);

  const waiting = msgs.at(-1)?.action === "question";

  async function call(path: string, body: object) {
    const r = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: state.session.id, ...body }),
    });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(data.detail || "Something went wrong.");
    return data;
  }

  async function refresh() {
    const r = await fetch(`/api/sessions/${state.session.id}/messages`);
    if (r.ok) setMsgs((await r.json()).messages);
  }

  async function teach() {
    setBusy("lesson");
    setError("");
    setShowRecap(false);
    try {
      const d = await call("/api/learn/next", {});
      if (d.done) setError("That is the end of this source.");
      await refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy("");
    }
  }

  async function submit() {
    const text = answer.trim();
    if (!text) return;
    setBusy("answer");
    setError("");
    setAnswer("");
    try {
      const d = await call("/api/learn/answer", { text });
      await refresh();
      setState((s) => ({
        ...s,
        session: { ...s.session, cursor: s.session.cursor + (d.advanced ? 1 : 0) },
        outline: s.outline.map((o) =>
          o.ord < s.session.cursor + (d.advanced ? 1 : 0) ? { ...o, done: true } : o),
      }));
      if (d.advanced) setTimeout(teach, 400);   // straight on to the next concept
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy("");
    }
  }

  async function jump(ord: number) {
    await call("/api/learn/jump", { ord });
    setState((s) => ({ ...s, session: { ...s.session, cursor: ord } }));
    teach();
  }

  const pct = Math.round((100 * state.session.cursor) / Math.max(state.total, 1));

  return (
    <div className="flex flex-col gap-5">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div className="min-w-0">
          <Link href="/" className="text-[12.5px] font-medium"
                style={{ color: "var(--accent-deep)" }}>
            ← Dashboard
          </Link>
          <h1 className="mt-1 truncate text-[27px] font-bold tracking-tight">
            {state.source.title}
          </h1>
        </div>
        <div className="flex flex-wrap items-center gap-3">
        <div className="card-solid flex items-center gap-1 p-1.5">
          {([["read", "Read to me"], ["teach", "Teach me"], ["interview", "Interview me"]] as const).map(([m, label]) => (
            <button key={m} onClick={() => setHowMode(m)}
              className="rounded-[10px] px-3.5 py-2 text-[13px] font-medium transition"
              style={howMode === m
                ? { background: "var(--accent-soft)", color: "var(--accent-deep)", fontWeight: 600 }
                : { color: "var(--muted)" }}>
              {label}
            </button>
          ))}
        </div>
        <select
          className="field w-auto py-2 text-[13px]"
          value={voice}
          onChange={(e) => setVoice(e.target.value)}
          title="Reading voice"
        >
          {VOICES.map(([id, name]) => (
            <option key={id} value={id}>{`♪ ${name}`}</option>
          ))}
        </select>
        <div className="card-solid flex items-center gap-1 p-1.5"
             style={{ display: howMode === "teach" ? undefined : "none" }}>
          {LEVELS.map((l) => (
            <button
              key={l}
              onClick={() => setDifficulty(l)}
              className="rounded-[10px] px-3.5 py-2 text-[13px] font-medium capitalize transition"
              style={
                difficulty === l
                  ? { background: "var(--accent-soft)", color: "var(--accent-deep)",
                      fontWeight: 600 }
                  : { color: "var(--muted)" }
              }
            >
              {l}
            </button>
          ))}
        </div>
        </div>
      </header>

      <div className="grid gap-5 lg:grid-cols-[232px_minmax(0,1fr)]">
        {/* LEFT — outline and progress */}
        <aside className="card order-2 h-fit p-5 lg:order-1 lg:sticky lg:top-5">
          <p className="eyebrow mb-3">Progress</p>
          <div className="meter"><span style={{ width: `${pct}%` }} /></div>
          <p className="mt-2 text-[12.5px]" style={{ color: "var(--muted)" }}>
            {state.session.cursor} of {state.total} parts
          </p>

          <GoToPage outline={state.outline} onGo={(ord) => jump(ord)} />

          <details className="outline-fold mt-6">
            <summary className="eyebrow mb-2 cursor-pointer list-none lg:hidden">
              Outline — {state.outline.length} parts ▾
            </summary>
            <p className="eyebrow mb-2 hidden lg:block">Outline</p>
          <ul className="flex max-h-[46vh] flex-col gap-0.5 overflow-y-auto pr-1">
            {state.outline.map((o) => (
              <li key={o.ord}>
                <button
                  onClick={() => jump(o.ord)}
                  className="flex w-full items-start gap-2 rounded-[11px] px-2.5 py-2 text-left text-[13px] transition hover:bg-white/55"
                  style={o.ord === state.session.cursor
                    ? { background: "var(--accent-soft)", color: "var(--accent-deep)",
                        fontWeight: 600 }
                    : { color: o.done ? "var(--muted)" : "var(--ink-2)" }}
                >
                  <span className="mt-[3px] w-3 shrink-0 text-[10px]">
                    {o.done ? "✓" : "○"}
                  </span>
                  <span className="line-clamp-2 flex-1">
                    {o.heading || `Part ${o.ord + 1}`}
                  </span>
                  {o.page != null && (
                    <span className="shrink-0 text-[11px] tabular-nums"
                          style={{ color: "var(--muted)" }}>
                      {o.page}
                    </span>
                  )}
                </button>
              </li>
            ))}
          </ul>
          </details>
        </aside>

        {/* RIGHT — the tutor */}
        <section className="card order-1 flex min-h-[64vh] flex-col overflow-hidden lg:order-2">
          {howMode === "interview" ? (
            <Interview
              sourceId={state.source.id}
              ord={state.session.cursor}
              voice={voice}
            />
          ) : howMode === "read" ? (
            <ReadMode
              sourceId={state.source.id}
              voice={voice}
              startAt={state.session.cursor}
              onPart={(ord) =>
                setState((s) => ({ ...s, session: { ...s.session, cursor: ord } }))}
            />
          ) : showRecap && state.recap ? (
            <WelcomeBack recap={state.recap} onContinue={teach}
                         onDismiss={() => setShowRecap(false)} />
          ) : (
            <>
              <div ref={feed} className="flex-1 space-y-4 overflow-y-auto p-5 md:p-7">
                {msgs.length === 0 && !busy && (
                  <div className="grid h-full place-items-center text-center">
                    <div>
                      <p className="text-[15px] font-semibold">Ready when you are.</p>
                      <p className="mt-1.5 text-[13.5px]" style={{ color: "var(--muted)" }}>
                        I will explain one concept, give an example, then ask you
                        something.
                      </p>
                      <button className="btn btn-accent mt-5" onClick={teach}>
                        Teach me
                      </button>
                    </div>
                  </div>
                )}
                {msgs.map((m) => <Bubble key={m.id} m={m} voice={voice} />)}
                {busy && (
                  <p className="text-[13px]" style={{ color: "var(--muted)" }}>
                    {busy === "lesson" ? "Preparing the lesson…" : "Marking your answer…"}
                  </p>
                )}
              </div>

              <div className="border-t p-5" style={{ borderColor: "var(--hairline)" }}>
                {error && (
                  <p className="mb-3 text-[13px]" style={{ color: "var(--accent-deep)" }}>
                    {error}
                  </p>
                )}
                <div className="flex gap-3">
                  <input
                    className="field flex-1"
                    placeholder={waiting ? "Your answer…" : "Ask anything, or press Teach me"}
                    value={answer}
                    onChange={(e) => setAnswer(e.target.value)}
                    onKeyDown={(e) => e.key === "Enter" && submit()}
                    disabled={!!busy}
                  />
                  {waiting ? (
                    <button className="btn btn-accent" onClick={submit}
                            disabled={!!busy || !answer.trim()}>
                      Answer
                    </button>
                  ) : (
                    <button className="btn btn-accent" onClick={teach} disabled={!!busy}>
                      Teach me
                    </button>
                  )}
                </div>
                {waiting && (
                  <p className="mt-2.5 text-[12px]" style={{ color: "var(--muted)" }}>
                    Nothing moves on until you answer — that is the point.
                  </p>
                )}
              </div>
            </>
          )}
        </section>
      </div>
    </div>
  );
}

function Bubble({ m, voice }: { m: Msg; voice: string }) {
  if (m.role === "user") {
    return (
      <div className="flex justify-end">
        <p className="max-w-[80%] rounded-[16px] rounded-br-[6px] px-4 py-3 text-[14px] text-white"
           style={{ background: "linear-gradient(135deg,#e08356,#c9663a)" }}>
          {m.content}
        </p>
      </div>
    );
  }
  const tag =
    m.action === "question" ? "Question"
    : m.action === "example" ? "Example"
    : m.action === "evaluate" ? "Feedback"
    : m.concept || "Lesson";
  const accent = m.action === "question";
  return (
    <div className="max-w-[86%]">
      <p className="eyebrow mb-1.5">{tag}</p>
      <div
        className="whitespace-pre-wrap rounded-[16px] rounded-tl-[6px] px-4 py-3 text-[14.5px] leading-relaxed"
        style={
          accent
            ? { background: "var(--accent-soft)", color: "var(--ink)",
                border: "1px solid rgba(224,131,86,.35)" }
            : { background: "var(--surface-solid)", border: "1px solid var(--hairline)" }
        }
      >
        {m.content}
      </div>
      {m.action !== "question" && m.content.length > 40 && (
        <Listen text={m.content} voice={voice} />
      )}
    </div>
  );
}

function WelcomeBack({ recap, onContinue, onDismiss }:
  { recap: Recap; onContinue: () => void; onDismiss: () => void }) {
  return (
    <div className="p-5 md:p-8">
      <p className="eyebrow">Visit {recap.sessions}</p>
      <h2 className="mt-1 text-[24px] font-bold tracking-tight">Welcome back</h2>
      <p className="mt-2 text-[14px]" style={{ color: "var(--ink-2)" }}>
        You stopped at part {recap.position + 1} of {recap.total}.
      </p>

      {recap.last_concept && (
        <div className="card-solid mt-6 p-5">
          <p className="eyebrow">Last time I explained</p>
          <p className="mt-1 text-[15px] font-semibold">{recap.last_concept}</p>
          {recap.last_explanation && (
            <p className="mt-2 line-clamp-4 text-[13.5px] leading-relaxed"
               style={{ color: "var(--ink-2)" }}>
              {recap.last_explanation}
            </p>
          )}
          {recap.last_question && (
            <p className="mt-3 text-[13px]" style={{ color: "var(--muted)" }}>
              I asked: “{recap.last_question}”
            </p>
          )}
        </div>
      )}

      <div className="mt-5 flex flex-wrap gap-5">
        {recap.completed.length > 0 && (
          <div>
            <p className="eyebrow mb-2">Understood</p>
            <div className="flex flex-wrap gap-2">
              {recap.completed.map((c) => <span key={c} className="chip chip-quiet">{c}</span>)}
            </div>
          </div>
        )}
        {recap.weak.length > 0 && (
          <div>
            <p className="eyebrow mb-2">Struggled with</p>
            <div className="flex flex-wrap gap-2">
              {recap.weak.map((c) => <span key={c} className="chip">{c}</span>)}
            </div>
          </div>
        )}
      </div>

      <div className="mt-7 flex flex-wrap gap-3">
        <button className="btn btn-accent" onClick={onContinue}>
          {recap.actions[0]?.label || "Continue"}
        </button>
        <button className="btn" onClick={onDismiss}>See the conversation</button>
      </div>
    </div>
  );
}

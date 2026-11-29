# Your Voice  ·  きみのこえ

Two halves of one project:

- **The reader** — turn a PDF, webpage, EPUB or text file into narrated audio,
  with word-level read-along and click-a-word-to-seek. Static page in `web/`,
  served by `audioreader/`.
- **The tutor (LearnOS)** — the same sources, but *taught*: explain, example,
  question, wait, mark, adapt, and remember all of it between visits. Next.js
  app in `tutor-web/`, served by `learnos/`.

The tutor imports the reader directly, so parsing and narration are written
once. A lesson can be read aloud with the same voices and the same word
timings that drive the reader's read-along.

```powershell
python -m uvicorn learnos.api:app --port 8800    # tutor API (also serves speech)
cd tutor-web; npm install; npm run dev           # tutor UI  -> localhost:3000
python -m audioreader serve                      # the reader -> localhost:8080
```

Both are free to run: narration costs nothing, and the tutor falls back to a
keyless offline mode. See **Running it for real** for a free Groq key, and
`.env.tutor.example` for the tutor's settings.

---

Turn a **PDF**, a **webpage**, an **EPUB** or a text file into narrated audio —
either read word for word, or explained to you chapter by chapter.

Runs entirely on your machine. No API key, no account, no cost.

The web app is themed after the twilight of *Kimi no Na wa* — dusk indigo
falling to a coral horizon, with the red thread across the masthead. The
Python package and the command stay `audioreader`, because the deployed
service starts from that module name.

---

## Install

```powershell
cd "S:\Projects for Future\AudioReader"
python -m pip install -r requirements.txt
```

## Use it — web app

```powershell
python -m audioreader serve
```

Open <http://127.0.0.1:8080>. Paste a URL or drop a PDF, pick the sections you
want, choose a voice, hit **Generate audio**. It plays in the page and
autoplays into the next section; each track has an `mp3` and a `text` link.

The page is a dusk scene with a narrator who
is wired to the audio rather than merely animated: a Web Audio analyser reads
the playing MP3 every frame, and the low-mid energy drives how wide her mouth
opens, so she lip-syncs to the actual narration. She blinks, breathes, follows
and says what she is doing beside the player. The bar meter is the live spectrum. All CSS and inline SVG — no
images, no libraries, nothing fetched from the internet.

## Use it — command line

```powershell
python -m audioreader info "C:\books\atomic-habits.pdf"
```

```powershell
python -m audioreader read "https://paulgraham.com/greatwork.html" --voice neerja
```

```powershell
python -m audioreader explain "C:\books\atomic-habits.pdf" --sections 1-5 --backend local
```

Output lands in `out\<title>\` as one MP3 per chapter, plus `playlist.m3u`
(opens in VLC / any player) and `transcript.md`.

### Options

| Flag | What it does |
|---|---|
| `--voice` | `neerja`, `swara`, `prabhat`, … or any full Edge voice id |
| `--rate` | `-20%` … `+50%` — reading speed |
| `--pitch` | e.g. `+2Hz` |
| `--sections` | `1-3,7` — only those chapters |
| `--single` | one big MP3 instead of one per chapter |
| `--resume` | skip chapters already rendered (safe to re-run) |
| `--out` | output folder |
| `--backend` | *explain only:* `local` (offline) or `claude` (needs a key) |
| `--target` | *explain only:* words of explanation per chapter |

### Voices

```powershell
python -m audioreader voices en-IN
```

Shortcuts built in: `neerja`, `neerja+`, `prabhat` (Indian English),
`swara`, `madhur` (Hindi), `aarohi` (Marathi), `pallavi` (Tamil),
`shruti` (Telugu), `tanishaa` (Bengali), plus `aria`, `guy`, `sonia`.
Any of the ~320 Edge voices works by its full id.

---

## The two modes

**`read`** — speaks the text exactly as written. No network beyond the speech
service, no AI involved.

**`explain`** — rewrites each chapter as a spoken explanation first, then
narrates that. Two engines:

- `--backend local` (default in the web UI): picks the highest-signal
  sentences. Offline, instant, free, and rough.
- `--backend anthropic` or `--backend openai`: real teaching — defines
  jargon, keeps the author's claims, written for the ear.

### Wiring up an explanation API

Both are called over plain HTTP from the standard library, so there is no
provider SDK to install and switching provider is one environment variable.
`/api/health` reports which engines the server can actually use, and the web
app greys out the ones with no key.

**Easiest: paste a key into the page.** Switch to *An explanation*, choose
Claude or an OpenAI-compatible engine, and a key field appears. The key is
kept in that browser only and sent with each request to your own backend,
which uses it for the call and never writes it down. Nothing to configure
on the server.

**Anthropic** - get a key at <https://console.anthropic.com/settings/keys>
(sign in, Create Key, add a little credit). For the server-wide setting:

```powershell
$env:ANTHROPIC_API_KEY = "sk-ant-..."
$env:ANTHROPIC_MODEL = "claude-opus-5-5"   # optional, this is the default
```

Rough cost for a whole book or prep kit, explained chapter by chapter -
say 60,000 words in and 10,000 words of explanation out:

| Model | Input $/M | Output $/M | That book |
|---|---|---|---|
| `claude-opus-5-5` | $4 | $20 | about $0.60 |
| `claude-sonnet-5-5` | $2 | $10 | about $0.30 |
| `claude-haiku-5-5` | $0.10 | $0.50 | about $0.02 |

Opus is the default because it explains best; set `ANTHROPIC_MODEL`, or the
Model box in the page, to trade down.

### Free options

Narration is already free and needs no key at all - the voices cost nothing,
and the offline outline explains without any API. For a real explanation you
need a model, and several providers have a free tier:

| Provider | Free tier | Key from |
|---|---|---|
| **Groq** | yes, no card | <https://console.groq.com/keys> |
| **Google Gemini** | yes | <https://aistudio.google.com/apikey> |
| **OpenRouter** | models ending `:free` | <https://openrouter.ai/keys> |
| **Cerebras** | yes | <https://cloud.cerebras.ai> |
| **Mistral** | yes | <https://console.mistral.ai/api-keys> |
| **Ollama** | entirely free, runs on your machine | <https://ollama.com/download> |

Pick one from the **Provider** list in the page and the base URL fills itself
in. Press **list models** and it asks that provider what it currently offers,
putting any free ones first - model names change constantly, so the app asks
rather than shipping a list that goes stale. Rate limits apply on free tiers;
a provider answers 429 rather than charging you.

Ollama is the only one with no account at all, but it only works for a local
install - a backend on Render cannot reach your laptop.

**Anything OpenAI-compatible** — set the base URL and model to match:

| Provider | `OPENAI_BASE_URL` | typical `OPENAI_MODEL` |
|---|---|---|
| OpenAI | `https://api.openai.com/v1` (default) | `gpt-4o-mini` |
| Groq (free tier) | `https://api.groq.com/openai/v1` | `llama-3.3-70b-versatile` |
| OpenRouter | `https://openrouter.ai/api/v1` | any listed model |
| Together | `https://api.together.xyz/v1` | any listed model |
| Ollama (on your machine) | `http://localhost:11434/v1` | `llama3.1` |

```powershell
$env:OPENAI_API_KEY = "gsk_..."
$env:OPENAI_BASE_URL = "https://api.groq.com/openai/v1"
$env:OPENAI_MODEL = "llama-3.3-70b-versatile"
```

On Render, set the same names under **Environment** instead. Ollama only
works for a local install — a hosted backend cannot reach your localhost.

---

## Notes and limits

- **Scanned PDFs** have no text layer; AudioReader will say so. Run OCR first
  (`ocrmypdf in.pdf out.pdf`) and try again.
- **Chapters** come from the PDF's own table of contents when it has one,
  otherwise it falls back to 12-page blocks.
- **Speed**: roughly 1 minute of audio per 4 seconds of processing, so a
  10-hour book takes about 40 minutes. Use `--resume` to pick up where you
  stopped.
- **Where the text goes**: the text of whatever you're reading is sent to
  Microsoft's Edge speech service to be spoken, and to Anthropic only if you
  choose `--backend claude`. Nothing else leaves the machine.
- Only read things you're entitled to read. This is a reading tool for your
  own material.

## Deploying: Render + Vercel

**Vercel alone cannot run this.** Its functions stop at 10s (60s on Pro), the
filesystem is read-only, and nothing survives between requests. One chapter
takes about a minute to narrate and the MP3 has to stay on disk until you've
listened to it. So the work is split:

| Where | What |
|---|---|
| **Render** | the Python backend — extraction, narration, the job queue |
| **Vercel** | the `web/` folder as a static site, calling that backend |

### 1 · Backend on Render

1. Render → **New** → **Blueprint** → pick this repo. It reads `render.yaml`.
2. Wait for the build, then open `https://<your-service>.onrender.com/api/health`.
   You should get `{"ok": true, ...}`.

The blueprint sets free-plan-sized limits: 25 MB uploads, 8 sections per job,
audio deleted after 45 minutes, work directory in `/tmp`.

### 2 · Frontend on Vercel

1. Vercel → **Add New** → **Project** → same repo. `vercel.json` already
   points the output at `web/`, so take the defaults.
2. Open the deployed page, click **⚙ backend** under the URL box, paste your
   Render URL, **Save**. It is remembered in that browser.

To bake the URL in for everyone instead, edit `web/config.js`:

```js
window.AUDIOREADER_API = "https://your-service.onrender.com";
```

### 3 · Lock it down

Once you know the Vercel domain, set this on Render → Environment, so other
sites cannot use your backend:

```
ALLOWED_ORIGINS = https://your-project.vercel.app
```

To make it private entirely, set `APP_TOKEN` to any random string on Render and
enter the same string under **⚙ backend** on the page.

### What to expect from the free tiers

- **Render free sleeps after 15 minutes idle.** The next request takes
  ~50 seconds to wake it. The page will look stuck; it isn't.
- **512 MB RAM.** A big PDF can run it out of memory. That's why uploads are
  capped at 25 MB and jobs at 8 sections.
- **Ephemeral disk.** A restart or redeploy throws away generated audio and
  in-progress jobs. Download what you want to keep.
- **The speech service may refuse datacenter IPs.** Edge TTS is free and
  unauthenticated, and it sometimes rate-limits or blocks cloud ranges. If
  hosted narration starts failing with 403s, that's why — the local install
  keeps working.
- **Anyone with the link can use it** unless you set `APP_TOKEN`. It fetches
  URLs on your server's behalf, so private addresses (localhost, `10.x`,
  `192.168.x`, and cloud metadata at `169.254.169.254`) are refused.

For a whole book, run it locally. The hosted copy is for articles and chapters.

---

## Running it for real

Configuration is read from the environment, and from a `.env` beside the code
if there is one. Real environment variables always win, so a container's own
settings beat anything left in the image. Copy `.env.example` to `.env`.

```powershell
docker compose up --build
```

Or without Docker:

```powershell
python -m pip install -r requirements.txt; python -m audioreader serve
```

### Which free API to use

**Groq.** Free, no card, and fast enough that a chapter comes back in about a
second. Key at <https://console.groq.com/keys>, then in `.env`:

```
EXPLAIN_CHAIN=openai,local
OPENAI_API_KEY=gsk_...
OPENAI_BASE_URL=https://api.groq.com/openai/v1
OPENAI_MODEL=llama-3.3-70b-versatile
```

Google Gemini is the next best and has a much larger context, so prefer it for
very long chapters: base `https://generativelanguage.googleapis.com/v1beta/openai`,
key from <https://aistudio.google.com/apikey>.

Neither publishes its exact free limits any more - both put the live numbers in
your own console - so the app is built not to care:

- **`EXPLAIN_CHAIN`** tries engines in order and ends at the offline outline.
  A book finishes even when a quota runs out part way; the job reports which
  sections degraded rather than failing.
- **Answers are cached** on disk, keyed by text, model and length, so
  re-running a chapter costs no quota at all. `EXPLAIN_CACHE=false` to disable.
- **429 and 5xx are retried** with exponential backoff, honouring `Retry-After`.
  `EXPLAIN_GAP_MS` paces calls if a tier is strict.

A sensible free setup is `EXPLAIN_CHAIN=openai,local` with Groq, which costs
nothing and never stalls.

### Deploying the tutor

The reader and the tutor are two Render services from this one repo, plus two
Vercel projects. All free.

**1 · A database that survives a restart.** Render's free disk is wiped on
every deploy, which would erase the learning memory — the whole point of the
tutor. Create a free MongoDB Atlas **M0** cluster, add a database user, allow
access from anywhere (`0.0.0.0/0`, since Render has no fixed IP), and copy the
connection string with the real password substituted in.

Check the string before you paste it anywhere:

```powershell
python -m learnos.check "mongodb+srv://user:PASSWORD@cluster0.xxxxx.mongodb.net/"
```

It does a real write-read-delete and names the cause when it fails — a wrong
password, a paused cluster, or an IP that is not allow-listed all look like
the same unhelpful timeout otherwise. The password is never printed back.

**2 · Render.** New → Blueprint → this repo. It reads `render.yaml` and creates
both services. On the **learnos** service → Environment, set:

```
MONGODB_URI    mongodb+srv://user:THEPASSWORD@cluster0.xxxxx.mongodb.net/
OPENAI_API_KEY gsk_...            # free, console.groq.com/keys
APP_TOKEN      any random string  # keeps strangers off your quota
```

Check `https://learnos-xxxx.onrender.com/api/health` reports
`"store": "mongodb"`. If it says `"sqlite"`, the URI did not take and your
progress will vanish on the next deploy.

**3 · Vercel.** Add a second project from the same repo with **Root Directory**
set to `tutor-web`, and one environment variable:

```
LEARNOS_API    https://learnos-xxxx.onrender.com
```

The browser only ever talks to Vercel; Next forwards `/api/*` to Render from
the server side, so your Groq key and the database are never exposed to the
page.

**4 · Lock it down.** `APP_TOKEN` on Render makes every endpoint except
`/api/health` require an `X-App-Token` header — without it, whoever finds the
URL can spend your model quota and write into your database. Put the *same*
value in the Vercel project, where the proxy at `app/api/[...path]/route.ts`
attaches it server-side; the browser never sees it. Also set
`ALLOWED_ORIGINS` to your tutor's Vercel domain.

Free-tier notes: Render sleeps after 15 minutes idle, so the first request
takes about a minute; uploaded files and generated lesson audio live in `/tmp`
and are regenerated on demand, which is why only the database needs to be
durable.

### Hardening

| Setting | Why |
|---|---|
| `ALLOWED_ORIGINS` | lock the API to your own site |
| `APP_TOKEN` | require `X-App-Token` on every call |
| `MAX_UPLOAD_MB`, `MAX_SECTIONS` | bound what one request can cost you |
| `JOB_TTL_MIN` | delete generated audio after N minutes |
| `LOG_LEVEL` | `INFO` logs job start, finish and fallbacks |

Keys are never written to disk or logged - anything key-shaped is replaced with
`«redacted»` on its way to the log, and `/api/health` reports only whether a key
is present. URLs that resolve to private, loopback or link-local addresses are
refused, so a public instance cannot be used to reach your internal network.

### Tests

```powershell
python -m pytest -q
```

Covers text cleanup, speech rewriting, chunking, MP3 frame timing, the SSRF
guard, secret redaction, `.env` precedence and cache keys. No network needed.

## Custom voices

The speech layer is one function — `speak_async` in `audioreader/tts.py`.
To use a cloned voice (XTTS, Piper, ElevenLabs), swap that function's body;
everything upstream is unchanged. Clone only your own voice, or someone's
who agreed to it.

## Layout

```
audioreader/
  extract.py   PDF / web / EPUB / txt  ->  Document(sections)
  model.py     data model + text cleanup for speech
  tts.py       chunking, synthesis, retries
  explain.py   Claude and offline summarizers
  cli.py       read | explain | info | voices | serve
  server.py    local web API
web/index.html the UI
```

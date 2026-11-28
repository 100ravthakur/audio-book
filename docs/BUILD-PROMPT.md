# UNIVERSAL AI TUTOR — MASTER BUILD PROMPT

> Use this prompt to build the complete application. It incorporates competitor research findings and fills every gap identified in the market.

---

## PROMPT BEGINS HERE

---

You are a Principal Product Architect and Senior Full-Stack Engineer.

Build **LearnOS** — an AI-powered Universal Reader and Personal Tutor.

This is NOT a PDF chatbot, NOT a summarizer, NOT a generic AI chat.
This is a **personal teacher** that reads ANY content, understands it, teaches it interactively, and remembers exactly where the learner stopped.

### COMPETITIVE CONTEXT (Research-Backed)

After analyzing 12 competitors (NotebookLM, StudyFetch, Mindgrasp, ChatPDF, ChatDOC, Humata, Khanmigo, YouLearn, Knowt, Coconote, SciSpace), these are the confirmed market gaps this product fills:

1. **No competitor has true Learning Memory** — none saves what was explained, what was understood, what the user's last question was, and reconstructs teaching context on return.
2. **No competitor actually teaches** — they either answer questions (ChatPDF, Humata, ChatDOC) or generate study materials (Mindgrasp, Knowt). None runs an explain → example → question → evaluate → adapt loop.
3. **No competitor does cross-session teaching continuity** — every product starts fresh when you return.
4. **No competitor tracks weak concepts** and builds targeted revision from quiz performance.
5. **StudyFetch comes closest** with Sparky's teaching modes (Socratic, Visual Explainer) but lacks learning memory and cross-session context reconstruction.
6. **Khanmigo has the best pedagogy** (doesn't give answers, guides discovery) but is locked to Khan Academy content — no custom uploads.
7. **NotebookLM has the best source grounding** but zero teaching capability.

### YOUR DIFFERENTIATORS (must be built, not faked)

1. **Learning Memory Engine** — Remember EVERYTHING about a user's learning journey per source. Resume with full context reconstruction.
2. **True Socratic Teaching Loop** — Explain → Example → Question → Evaluate understanding → Adapt → Continue. Never just answer — teach.
3. **Universal Input** — PDF, DOCX, PPT, XLS, TXT, Markdown, YouTube URLs, website URLs, audio, images, code files, pasted text — all in ONE workspace.
4. **Weak Concept Detection** — Track quiz/question performance per concept, identify gaps, auto-generate targeted revision plans.
5. **Cross-Session Continuity** — "Welcome back! Last time we covered [X]. You understood [A, B] but struggled with [C]. Let's review C before moving to [D]."
6. **Provider-Agnostic AI** — Abstract the AI provider. Support OpenAI, Anthropic Claude, and open-source models behind one interface.

---

## 1. PRODUCT VISION

A user should be able to:
- Upload ANY content (PDF, DOCX, PPT, XLS, YouTube URL, website URL, audio, image, code, text)
- Add multiple sources to one learning workspace
- Choose how to learn: Read, Ask Questions, Get Taught Step-by-Step, Take Quizzes, Prepare for Interviews/Exams
- Select difficulty level: Beginner, Intermediate, Advanced
- Have the AI teach interactively (explain → example → quiz → evaluate → adapt)
- Close the app and return days later
- Resume from EXACTLY where they stopped, with full teaching context restored
- See their progress: what they learned, what they struggled with, what's next

---

## 2. CORE MODULES

### A. Universal Content Ingestion Pipeline

Build a unified pipeline that accepts:

**Documents:** PDF, DOC, DOCX, PPT, PPTX, XLS, XLSX, TXT, Markdown, CSV
**Web:** Website URLs (extract article content), YouTube URLs (extract transcript + metadata)
**Media:** Images/screenshots (OCR), audio files (transcription), video files (transcription)
**Code:** Any programming language file (.js, .py, .java, .ts, .go, etc.)
**Text:** Pasted raw text

Every source must be:
1. Validated (file type, size limits, malware scan)
2. Processed (extract text, tables, images, code blocks)
3. Structured (identify headings, sections, chapters, page numbers, timestamps)
4. Chunked (semantic chunking — by section/heading, not arbitrary character count)
5. Embedded (generate vector embeddings for each chunk)
6. Indexed (store in vector database with metadata: page, section, heading, source_id)
7. Connected (maintain reference to original source for citations)

**Parsing stack:**
- PDF: PyMuPDF (fast, preserves layout) + OCR fallback for scanned docs (Tesseract)
- DOCX: Mammoth.js or python-docx
- PPTX: python-pptx (extract slides + speaker notes)
- XLSX: SheetJS or openpyxl
- YouTube: youtube-transcript-api for transcripts, yt-dlp for metadata
- Websites: Mozilla Readability or Cheerio for article extraction
- Audio: Whisper API for transcription
- Images: Tesseract OCR + Vision API for diagrams/charts
- Code: Tree-sitter for syntax-aware parsing

**Important:**
- Preserve page numbers, slide numbers, timestamps, heading hierarchy
- For YouTube: map transcript to timestamps for "jump to this part" functionality
- For websites: handle paywalls gracefully — explain the limitation, don't pretend content was read
- For code: preserve syntax highlighting, function boundaries, import relationships

### B. AI Teacher Engine (THE CORE DIFFERENTIATOR)

This is NOT a chatbot. This is a teaching engine.

**Teaching Modes:**

1. **Beginner Mode** — Explain like the user has zero background. Use everyday analogies. No jargon without definition. Example: explaining recursion as Russian nesting dolls.

2. **Intermediate Mode** — Use proper terminology with practical examples. Connect to related concepts. Assume basic familiarity.

3. **Advanced Mode** — Technical depth. Edge cases. Real-world architecture decisions. Research references. Performance implications.

4. **Teach Me Mode (THE DEFINING MODE)** — Step-by-step interactive teaching:
   - Pick the next concept from the source material
   - Explain it clearly
   - Give 1-2 practical examples
   - Ask the user a question to check understanding
   - Wait for their answer (DO NOT auto-continue)
   - Evaluate: correct? partially correct? wrong?
   - If wrong: re-explain differently, give another example, ask again
   - If correct: acknowledge, connect to bigger picture, move to next concept
   - Track: what was understood, what needed re-explanation

5. **Interview Prep Mode** — Generate interview questions FROM the uploaded content:
   - Behavioral questions
   - Technical questions
   - Scenario-based questions
   - Ask interactively, evaluate answers, explain what a strong answer looks like

6. **Exam Prep Mode** — From the source material:
   - Identify key topics and their weight/importance
   - Generate revision notes (concise, exam-focused)
   - Create practice questions by difficulty
   - Run mock exams with time pressure
   - Score and identify weak areas
   - Generate targeted revision for weak concepts

7. **Explain Selection** — User selects ANY text in the document:
   - AI explains that specific passage
   - Gives examples
   - Connects it to the broader topic
   - Offers to go deeper or simplify

**AI Behavior Rules:**
- ALWAYS distinguish between: facts from the source (cite them) vs. AI's additional explanation (label it)
- NEVER invent content that isn't in the source when answering source-specific questions
- ALWAYS cite page/section/timestamp when referencing source material
- In Teach Me mode: WAIT for user response after asking a question. Do not auto-continue.
- Track understanding level per concept and adapt difficulty dynamically

### C. Learning Memory Engine (CRITICAL — NO COMPETITOR HAS THIS)

This is the feature that makes this product different from everything on the market.

**For EVERY learning session, persist:**

```
LearningSession {
  id: string
  userId: string
  sourceId: string
  workspaceId: string

  // Position tracking
  currentPage: number | null
  currentSection: string | null
  currentChapter: string | null
  currentParagraphAnchor: string | null
  videoTimestamp: number | null

  // Teaching context
  lastCompletedTopic: string
  lastExplainedConcept: string
  lastExplanationText: string  // What the AI actually said
  lastUserQuestion: string
  lastAIResponse: string
  currentTeachingMode: string
  currentDifficultyLevel: string

  // Understanding tracking
  topicsCompleted: string[]        // Concepts the user demonstrated understanding of
  topicsInProgress: string[]       // Currently being taught
  topicsStruggled: string[]        // Needed re-explanation
  topicsNotStarted: string[]       // Haven't been covered yet
  conceptMasteryScores: Record<string, number>  // 0-100 per concept

  // Quiz performance
  quizzesTaken: number
  quizScoreHistory: { topic: string, score: number, date: Date }[]
  weakConcepts: string[]           // Auto-detected from quiz failures

  // Session metadata
  totalStudyTime: number           // Minutes
  sessionsCount: number
  lastActivityAt: Date
  nextRecommendedTopic: string
  nextRecommendedAction: 'continue' | 'review' | 'quiz' | 'new_topic'
}
```

**On return, the AI must reconstruct context:**

```
"Welcome back, [Name]! Here's where we are:

📖 Source: "Introduction to Algorithms" (PDF)
📍 Last position: Chapter 3, Section 3.2 — Merge Sort
✅ Completed: Arrays, Linked Lists, Binary Search, Insertion Sort
⚠️ Needs review: Time complexity of Insertion Sort (scored 40% on quiz)
📝 Last session: I explained Merge Sort's divide-and-conquer approach. You asked about the space complexity tradeoff.

What would you like to do?
→ Continue from Merge Sort (where we left off)
→ Quick review of Insertion Sort complexity (your weak area)
→ Take a quiz on what you've learned so far
→ Start fresh from a different section"
```

**Storage:** Use MongoDB for learning sessions (flexible schema, nested objects). NOT localStorage. NOT session storage. Persistent database.

**Auto-save:** Save learning state every 30 seconds during active sessions AND on every significant event (concept completed, quiz taken, page changed, question asked).

### D. AI Chat Interface

**Capabilities:**
- Ask anything about the current source
- Ask across multiple sources in a workspace
- Follow-up questions with conversation memory
- Context-aware: knows what you're currently reading/learning
- Source citations with clickable references (jump to page/section/timestamp)
- Quick actions: "Explain differently", "Give another example", "Simplify this", "Go deeper", "Compare with [concept]"
- Create practical exercises from the material
- Summarize any section

**Conversation must stay connected to:**
- Current source/workspace
- Current learning session
- User's understanding level
- Previously explained concepts (don't re-explain what user already knows)

**Streaming:** All AI responses must stream token-by-token. No waiting for complete response.

### E. Voice Tutor

**Capabilities:**
- Speak questions → Speech-to-Text → AI processes → Text-to-Speech response
- Interrupt the AI mid-explanation (barge-in)
- Ask follow-up questions naturally
- Continue lessons conversationally
- Speed control for TTS playback

**Tech:** Web Speech API for browser-native STT/TTS. Design the architecture to swap in Whisper + ElevenLabs/OpenAI TTS later for higher quality.

**Phase 1:** Implement browser-native STT/TTS
**Phase 2:** Upgrade to API-based for quality

### F. Visual Learning

Generate contextual visuals ONLY when they help explain:
- **Flowcharts** — for processes, algorithms, decision trees
- **Mind maps** — for topic relationships and hierarchies
- **Concept maps** — for connecting related ideas across sections
- **Comparison tables** — for contrasting concepts
- **Timelines** — for historical or sequential content
- **Architecture diagrams** — for system/code explanations
- **Step-by-step illustrations** — for procedures

**Tech:** Mermaid.js for diagrams (renders natively in browser, no external dependency).

**Rule:** NEVER generate decorative visuals. Every diagram must teach something specific.

### G. Quiz & Assessment Engine

**Question types:**
- Multiple choice (4 options)
- True/False with explanation
- Fill in the blanks
- Short answer (AI-evaluated)
- Code completion (for programming content)
- Practical scenario questions

**After EVERY answer:**
1. Evaluate: correct / partially correct / incorrect
2. Explain WHY the answer is right or wrong
3. Show the correct answer with source reference
4. Update concept mastery score
5. If incorrect: add concept to weakConcepts array
6. Adapt future questions based on performance

**Smart quiz generation:**
- Weight questions toward weak concepts
- Increase difficulty as mastery improves
- Generate questions from content the user has studied, not random sections
- Track performance trends over time

### H. Learning Dashboard

**Dashboard shows:**
- Recent sources with continue-learning buttons
- Overall learning progress (topics mastered / total)
- Weak concepts requiring review (auto-detected)
- Study streak and total study time
- Recent quiz scores with trends
- Recommended next actions per source
- Learning history timeline
- Saved explanations and bookmarks

**Per-source workspace shows:**
- Document outline with progress indicators (completed/in-progress/not-started per section)
- Reading position indicator
- Teaching session history
- Quiz performance for this source
- Bookmarks and saved notes
- AI conversation history

---

## 3. USER EXPERIENCE & DESIGN

**Design language:** Clean, minimal, professional — inspired by Linear, Notion, Perplexity. NOT a toy. NOT gamified (unless user opts into gamification).

### Layout

**Sidebar (collapsible):**
- Dashboard
- My Library (all sources)
- Continue Learning (sources with active sessions)
- Learning History
- Saved Notes & Bookmarks
- Quizzes
- Settings

**Main Content Area** — context-dependent:
- Dashboard view: welcome, stats, recent, continue learning
- Library view: grid/list of all sources with search/filter
- Learning Workspace: three-panel layout (below)

**Learning Workspace — Three Panels:**

```
┌──────────────┬────────────────────────┬──────────────────┐
│  LEFT PANEL  │     CENTER PANEL       │   RIGHT PANEL    │
│              │                        │                  │
│ • Outline    │ • Document reader      │ • AI Teacher     │
│ • Chapters   │ • PDF/text viewer      │ • Chat interface │
│ • Sections   │ • Video player         │ • Teaching modes │
│ • Pages      │ • Code viewer          │ • Voice toggle   │
│ • Progress   │ • Highlight & select   │ • Quick actions   │
│ • Bookmarks  │ • Current position     │ • Source refs     │
│              │                        │                  │
└──────────────┴────────────────────────┴──────────────────┘
```

- Panels are **resizable** and **collapsible**
- On mobile: stack vertically, swipe between panels
- Left panel collapses to icons on small screens
- Right panel slides in as overlay on mobile

### Design Requirements:
- Dark and light mode (system-aware + manual toggle)
- Responsive: desktop-first, fully usable on tablet and phone
- Typography: Inter for UI, JetBrains Mono for code
- Animations: subtle, purposeful (Framer Motion)
- Loading states: skeleton screens, not spinners
- Empty states: helpful guidance, not blank screens
- Keyboard shortcuts for power users

---

## 4. TECHNICAL ARCHITECTURE

### Frontend
- **Next.js 15** (App Router)
- **React 19** + **TypeScript**
- **Tailwind CSS** + **shadcn/ui** components
- **Framer Motion** for animations
- **React PDF** or **PDF.js** for document viewing
- **Monaco Editor** for code viewing
- **Mermaid.js** for diagram rendering
- **Zustand** or **Jotai** for client state

### Backend
- **Next.js API Routes** (or separate Express/Fastify server if needed)
- **TypeScript** throughout
- **tRPC** or REST API — pick one, be consistent

### Database
- **MongoDB** — learning sessions, user data, source metadata, conversations
- **Redis** — caching, rate limiting, background job queues
- **Vector Database** — Qdrant or pgvector for RAG embeddings

### AI Layer (Provider-Agnostic)
```typescript
interface AIProvider {
  chat(messages: Message[], options: ChatOptions): AsyncIterable<string>
  embed(text: string): Promise<number[]>
  vision(image: Buffer, prompt: string): Promise<string>
}

// Implementations:
class OpenAIProvider implements AIProvider { ... }
class AnthropicProvider implements AIProvider { ... }
class OllamaProvider implements AIProvider { ... }  // Local/open-source
```
- Default: OpenAI (GPT-4o for chat, text-embedding-3-small for embeddings)
- Structured outputs for quiz generation, concept extraction, progress evaluation
- Streaming for all chat responses

### Document Processing
- **Python microservice** (FastAPI) for heavy document parsing:
  - PyMuPDF for PDFs
  - python-docx for DOCX
  - python-pptx for PPTX
  - openpyxl for XLSX
  - Tesseract for OCR
- **Node.js** for lighter processing:
  - youtube-transcript-api (or equivalent) for YouTube
  - Readability/Cheerio for web scraping
  - Whisper API for audio transcription

### RAG Pipeline
1. **Ingest** → Parse document → Extract text with metadata (page, heading, section)
2. **Chunk** → Semantic chunking by headings/sections (NOT fixed character count)
3. **Embed** → Generate embeddings (OpenAI text-embedding-3-small or local model)
4. **Store** → Vector DB with metadata filters (source_id, page, section, heading)
5. **Query** → Hybrid search: vector similarity + keyword search + metadata filter
6. **Retrieve** → Top-k chunks with source attribution
7. **Generate** → AI response grounded in retrieved chunks, with citations

**Citation format:** Every AI answer about source content must include `[Page X]` or `[Section: Y]` or `[Timestamp: MM:SS]` references that are clickable in the UI.

### Authentication
- **NextAuth.js** (Auth.js v5)
- Email/password + Google OAuth
- JWT sessions
- User isolation: every DB query filtered by userId

### Background Processing
- **BullMQ** with Redis
- Queues: document-processing, embedding-generation, quiz-generation
- Job status: pending → processing → completed → failed
- Retry with exponential backoff
- Real-time status updates via Server-Sent Events or WebSocket

### Storage
- **AWS S3** (or compatible: MinIO for self-hosted, Cloudflare R2)
- Uploaded files stored with user-scoped paths: `/{userId}/{sourceId}/{filename}`
- Presigned URLs for secure access

---

## 5. DATABASE SCHEMAS

### Users
```
{
  _id, email, name, passwordHash, googleId,
  preferences: { theme, defaultTeachingMode, defaultDifficulty, voiceEnabled },
  stats: { totalStudyTime, sourcesCount, quizzesTaken, streakDays },
  createdAt, updatedAt
}
```

### Sources
```
{
  _id, userId, workspaceId,
  type: 'pdf' | 'docx' | 'pptx' | 'xlsx' | 'youtube' | 'website' | 'audio' | 'image' | 'code' | 'text',
  title, description, fileName, fileUrl, originalUrl,
  status: 'uploading' | 'processing' | 'ready' | 'failed',
  processingError: string | null,
  metadata: { pageCount, wordCount, duration, language, headings[], sections[] },
  structure: { chapters: [{ title, startPage, endPage, sections[] }] },
  createdAt, updatedAt
}
```

### LearningSessions (THE CRITICAL SCHEMA)
```
{
  _id, userId, sourceId, workspaceId,
  position: { page, section, chapter, paragraph, videoTimestamp },
  teachingContext: {
    mode, difficulty, lastTopic, lastConcept, lastExplanation, lastQuestion, lastAnswer
  },
  understanding: {
    completed: [{ concept, masteryScore, completedAt }],
    inProgress: [{ concept, attempts, lastAttemptAt }],
    struggled: [{ concept, attempts, lastScore, needsReview: boolean }],
    notStarted: string[]
  },
  quizPerformance: {
    totalQuizzes, averageScore,
    history: [{ topic, score, questionsCount, date }],
    weakConcepts: string[]
  },
  stats: { totalTime, sessionsCount, lastActivityAt },
  nextRecommended: { topic, action },
  createdAt, updatedAt
}
```

### Conversations
```
{
  _id, userId, sourceId, sessionId,
  messages: [{
    role: 'user' | 'assistant' | 'system',
    content, citations: [{ text, page, section }],
    teachingAction: 'explain' | 'example' | 'question' | 'evaluate' | null,
    timestamp
  }],
  createdAt, updatedAt
}
```

### Workspaces
```
{
  _id, userId, title, description,
  sourceIds: string[],
  createdAt, updatedAt
}
```

### Quizzes
```
{
  _id, userId, sourceId, sessionId,
  questions: [{
    type: 'mcq' | 'true_false' | 'fill_blank' | 'short_answer' | 'code',
    question, options: string[], correctAnswer, explanation, concept, difficulty,
    userAnswer: string | null, isCorrect: boolean | null
  }],
  score, totalQuestions, completedAt,
  createdAt
}
```

---

## 6. DEVELOPMENT PHASES

### Phase 1 — Foundation (Build First)
1. Next.js project setup with TypeScript, Tailwind, shadcn/ui
2. Authentication (email + Google OAuth)
3. MongoDB connection and schemas
4. Basic dashboard layout (sidebar + main content)
5. File upload system (drag-and-drop, S3 storage)
6. PDF processing pipeline (PyMuPDF → chunks → embeddings → vector DB)
7. Basic document viewer (PDF reader with page navigation)

### Phase 2 — AI Core
1. AI provider abstraction layer
2. RAG pipeline (embed → store → retrieve → generate)
3. AI chat interface with streaming responses
4. Source citations (clickable, jumps to page/section)
5. Basic learning session creation and persistence
6. Conversation history persistence

### Phase 3 — Teaching Engine
1. Teaching modes (Beginner, Intermediate, Advanced)
2. Teach Me mode (interactive explain → question → evaluate loop)
3. Learning Memory Engine (full session state persistence)
4. Resume learning with context reconstruction
5. "Welcome back" experience with learning state summary

### Phase 4 — Assessment
1. Quiz generation from source material
2. Multiple question types (MCQ, T/F, fill blank, short answer)
3. Answer evaluation with explanation
4. Concept mastery tracking
5. Weak concept detection
6. Targeted revision recommendations

### Phase 5 — Extended Inputs
1. DOCX, PPTX, XLSX processing
2. YouTube URL processing (transcript + timestamps)
3. Website URL processing (article extraction)
4. Image/screenshot OCR
5. Audio transcription
6. Code file parsing with syntax awareness
7. Multi-source workspaces

### Phase 6 — Advanced Features
1. Voice tutor (browser-native STT/TTS)
2. Visual learning (Mermaid diagrams)
3. Interview prep mode
4. Exam prep mode
5. Explain selected text
6. Learning dashboard with analytics
7. Dark/light mode
8. Mobile responsive layout

### Phase 7 — Polish
1. Keyboard shortcuts
2. Loading states and empty states
3. Error handling and retry logic
4. Rate limiting
5. File size limits and validation
6. Background job status UI
7. User settings and preferences
8. Data export and deletion

---

## 7. DEFINITION OF DONE

The first usable version MUST demonstrate this complete workflow:

1. User creates an account
2. User uploads a PDF
3. App processes the PDF (shows progress)
4. User opens the learning workspace (3-panel layout)
5. User clicks "Teach Me" → selects Beginner mode
6. AI reads the first section and explains the first concept
7. AI gives a practical example
8. AI asks the user a comprehension question
9. User answers
10. AI evaluates the answer (correct/incorrect with explanation)
11. AI moves to next concept (or re-explains if wrong)
12. User closes the browser
13. User returns hours/days later
14. App shows: "Welcome back! Last time we covered [X]. You understood [A, B] but struggled with [C]."
15. User clicks "Continue" → AI picks up EXACTLY where it left off
16. User continues learning without repeating anything

**THIS WORKFLOW IS THE HIGHEST PRIORITY.**
A beautiful interface without working learning memory is not a successful product.

---

## 8. EXECUTION RULES

1. Build in small, testable stages. Keep the app runnable at all times.
2. No fake data for core functionality. If an API key is missing, create a labeled placeholder.
3. No non-functional buttons. Every button does something or is visually disabled with a tooltip.
4. No mock AI responses as production functionality.
5. Test the core workflow (upload → teach → close → resume) before declaring any milestone complete.
6. Keep code modular: one file per component, one file per API route, one file per service.
7. Document all environment variables in `.env.example`.
8. Never expose API keys in frontend code.
9. Use proper error boundaries, loading states, and validation throughout.
10. If the task is too large for one session: finish the current working milestone, document remaining tasks, continue from existing code.

---

## PROMPT ENDS HERE

# LearnMate AI

LearnMate AI is a production-grade, full-stack AI-powered personalized learning platform built with **FastAPI**, **SQLAlchemy 2.0**, **MySQL 8**, **Redis**, **Google Gemini**, **React 19**, **TypeScript**, and **Vite**.

## Core Features

- **Interactive Web Workspace (`frontend/`):** Full React + TypeScript single-page application featuring adaptive Light/Dark mode, instant demo onboarding, course & lesson reader, Socratic AI chat (SSE streaming), live voice mock interviewer, Hybrid RAG study docs Q&A, Leitner flip-card studio, code playground, Pomodoro timer, notes, Q&A forum, and ATS resume exporter.
- **Full-Duplex Streaming Voice AI Interviewer & Barge-In:** WebSocket full-duplex & Gemini Live WebRTC ephemeral token bootstrap (`/api/v1/interviews/{id}/voice/*`) with microphone VAD energy detection, immediate mid-stream `barge_in` task cancellation, phrase-chunked TTS streaming, and per-hop `p50`/`p95` latency profiling.
- **Hybrid RAG Study Knowledge Base (`/api/v1/rag`):** Markdown/text ingestion with overlapping chunking, Okapi BM25 + 128-dim semantic vector retrieval fused via Reciprocal Rank Fusion (RRF), inline `[1]`/`[2]` citations, and lexical faithfulness scoring.
- **SSE Token Streaming, Semantic Caching & AI Telemetry:** Token-level Server-Sent Events streaming (`/api/v1/ai/tutor/chat/stream`), Redis semantic vector similarity caching (`cosine >= 0.86`), and live TTFT/token/cost observability (`/api/v1/ai/telemetry`).
- **Automated AI Evaluation Suite (`evals/`):** Reproducible benchmark runner (`python -m evals.run_evals`) measuring Hybrid RAG Recall@3, citation faithfulness, semantic cache separation, schema compliance, code calibration, and voice barge-in/latency SLA.
- **Authentication & Security:** Argon2id password hashing, JWT stateless access tokens, high-entropy opaque refresh tokens with automated token rotation and token-reuse attack detection.
- **Background Workers, Maintenance Scheduler & Notification Inbox:** Periodic asyncio scheduler and on-demand worker tasks (`app/workers/`) that prune expired/stale refresh tokens, dispatch deduplicated SRS spaced-repetition review reminders and streak-at-risk alerts, and manage a persistent notification inbox (`/api/v1/notifications`).
- **Admin & Instructor Content Authoring API:** Privileged superuser workflows for creating, publishing/unpublishing, and deleting courses, modules, lessons, catalog quizzes, and achievement badges with automatic Redis cache invalidation and platform-wide operational telemetry.
- **AI Resume & STAR Project Showcase Generator:** Aggregates real platform proof-of-work telemetry (completed lessons, quiz scores, passed code reviews, mock interviews, deep work minutes) into ATS-optimized resume bullet points, STAR methodology project breakdowns, and clean Markdown exports.
- **Community Q&A & Peer Learning Forum with AI First-Responder:** Lesson- and course-anchored technical Q&A threads where Gemini immediately posts an authoritative Teaching Assistant answer, paired with peer replies, best-answer acceptance (+25 XP peer bonus), idempotent upvoting, and full-text/tag discovery.
- **AI Deep Work & Pomodoro Focus Session Tracker:** Structured interval timers (`pomodoro`, `deep_work`, `quick_sprint`, `custom`) anchored to lessons or topics, distraction logging, focus self-rating (1–5), post-session AI Debrief synthesizing accomplishments, cognitive load rating, and retention advice with gamification XP rewards.
- **AI Technical Mock Interview & Viva Simulator:** Interactive multi-turn technical interviews and oral exams with customizable personas (FAANG Bar Raiser, Pragmatic Startup, Encouraging Mentor, Academic Viva), turn-by-turn answer evaluation with key concepts covered/missed, holistic rubric scoring, hiring verdicts (`strong_hire` to `no_hire`), and personalized preparation roadmaps.
- **AI Study Companion Notes & Cheat Sheet Synthesizer:** Transform complex lessons or topics into publication-grade study guides and revision cheat sheets (`cheat_sheet`, `comprehensive_guide`, `quick_summary`, `interview_prep`) via Gemini structured outputs, complete with key concepts, pitfalls, mnemonics, quick-reference formulas/code blocks, tags, search, and markdown export.
- **Active Recall Flashcard Decks Studio:** Automated AI card generation from lessons/topics with Gemini structured schemas, manual deck authoring, Leitner 5-box spaced study sessions, mastery state tracking (`new`, `learning`, `mastered`), and integrated gamification rewards.
- **Gamification, Streaks & Achievements:** RPG leveling progression with quadratic XP scaling, daily active study streaks with longest streak preservation, automated milestone badge awards, real-time action hooks, and global learner leaderboards.
- **AI Code Playground & Exercise Evaluator:** Automated architectural reviews, algorithmic time/space complexity analysis ($O(n)$ notation), style/anti-pattern audits (blocking event loops, bare excepts), refactored solutions, and tailored hands-on coding challenges with test specifications.
- **Adaptive Spaced Repetition (SRS) & Weakness Remediation:** SuperMemo SM-2 spaced repetition engine that automatically schedules questions missed in quizzes for spaced review, tracks topic weaknesses, and synthesizes targeted AI remediation assessments with Gemini.
- **AI Curriculum & Study Roadmap Generator:** Automatically synthesizes learner goals, target timelines, and daily study budgets into structured, multi-week learning paths grounded in catalog courses with milestone tracking and prior progress credit.
- **Socratic AI Tutor & Multi-Style Lesson Explainer:** Context-aware tutoring with multi-style pedagogical explanations (`beginner`/ELI5, `deep_dive`, `analogy`, `practical`) and interactive Socratic mentorship with conversational continuity.
- **AI Quiz Generation & Adaptive Assessment:** Automated curriculum-grounded or topic-based quiz generation with Gemini structured JSON output schemas, confidence scoring, and pedagogical feedback.
- **Course & Lesson Management:** Structured courses, modules, and lessons with estimated completion durations.
- **Personalized Learning Paths:** Custom learner goals, schedule allocation, and automated item completion synchronization.
- **Progress Tracking & Analytics:** Real-time lesson progress lifecycle (`not_started`, `in_progress`, `completed`), time tracking, and dashboard analytics.
- **Adaptive Quizzes & Scoring:** Immediate grading, question ordering, history tracking, and row-level ownership isolation.
- **Redis Rate Limiting & Response Caching:** Atomic Lua-backed fixed-window rate limiting on authentication and AI endpoints (`X-RateLimit-*` / `Retry-After` headers, `429 RATE_LIMIT_EXCEEDED`), coupled with automatic JSON caching and cache invalidation for course catalogs and leaderboards.
- **Enterprise Observability & Health:** Health checks (`/health/live`, `/health/ready`), distributed tracing IDs (`X-Request-ID`), process latency (`X-Process-Time`), structured JSON logging via structlog, and config-driven CORS origins.

## Architecture & Technology Stack

- **Frontend:** React 19, TypeScript, Vite 6, React Router, Lucide Icons, CSS `light-dark()` adaptive theming
- **Backend Framework:** FastAPI (Python 3.11+ Asyncio)
- **AI Engine:** Google Gemini (`google-genai` SDK with strict Pydantic JSON schema output and resilient mock fallback)
- **Database ORM:** SQLAlchemy 2.0 (Asyncio)
- **Database Engine:** MySQL 8 with connection pooling & Alembic migrations
- **Caching & Rate Limiting:** Redis 7 (atomic Lua fixed-window rate limits & catalog/leaderboard caching)
- **Validation & Security:** Pydantic v2, Argon2id password hashing, JWT + opaque refresh token rotation, OWASP HTTP headers
- **Quality & Testing:** Pytest, Pytest-Asyncio, Ruff, Mypy, TypeScript (`tsc --noEmit`)

## API Overview

### Authentication & Learner Profile (`/api/v1/auth`, `/api/v1/users`)
- `POST /api/v1/auth/register` - Register a learner account with skill level and daily study goal.
- `POST /api/v1/auth/login` - Authenticate and obtain short-lived JWT access token + opaque refresh token.
- `POST /api/v1/auth/refresh` - Rotate refresh token with automated token-reuse attack detection.
- `POST /api/v1/auth/logout` - Revoke active refresh token session.
- `GET /api/v1/users/me` / `PATCH /api/v1/users/me` - Retrieve or update authenticated learner profile.

### Notifications & Background Reminders (`/api/v1/notifications`)
- `GET /api/v1/notifications` - Retrieve paginated notification inbox (`unread_only`, `notification_type`) and unread count.
- `POST /api/v1/notifications/check-reminders` - Trigger immediate SRS due-review & streak-at-risk reminder scan for current user.
- `POST /api/v1/notifications/{id}/read` - Mark a single notification as read.
- `POST /api/v1/notifications/read-all` - Bulk mark all unread alerts as read.
- `DELETE /api/v1/notifications/{id}` - Permanently delete a notification.

### Admin & Instructor Content Authoring (`/api/v1/admin`) *(Superuser Required)*
- `GET /api/v1/admin/stats` - System-wide telemetry (users, courses, lessons, quizzes, badges, threads, focus minutes).
- `POST /api/v1/admin/workers/run-maintenance` - Trigger platform-wide background maintenance jobs (token pruning, SRS & streak digests).
- `GET /api/v1/admin/courses` - List all courses including unpublished drafts.
- `POST /api/v1/admin/courses` / `PATCH /api/v1/admin/courses/{id}` / `DELETE /api/v1/admin/courses/{id}` - Manage courses with automatic catalog cache invalidation.
- `POST /api/v1/admin/courses/{id}/modules` / `PATCH /api/v1/admin/modules/{id}` / `DELETE /api/v1/admin/modules/{id}` - Manage curriculum modules.
- `POST /api/v1/admin/modules/{id}/lessons` / `PATCH /api/v1/admin/lessons/{id}` / `DELETE /api/v1/admin/lessons/{id}` - Manage Markdown lesson content and ordering.
- `POST /api/v1/admin/quizzes` / `POST /api/v1/admin/quizzes/{id}/questions` / `DELETE /api/v1/admin/quizzes/{id}` - Author and delete catalog quizzes and questions.
- `POST /api/v1/admin/badges` / `DELETE /api/v1/admin/badges/{id}` - Register and remove achievement badges.

### AI Resume & STAR Project Showcase Generator (`/api/v1/portfolio`)
- `GET /api/v1/portfolio/evidence` - Preview verified platform proof-of-work telemetry across all modules.
- `POST /api/v1/portfolio/generate` - Synthesize ATS resume bullets and STAR project showcases via Gemini (+20 XP).
- `GET /api/v1/portfolio` - List saved resume profiles, STAR projects, and skill matrices.
- `GET /api/v1/portfolio/{id}` - Retrieve complete STAR showcase and evidence snapshot (owner or public).
- `PATCH /api/v1/portfolio/{id}` - Refine showcase summary, bullets, or public visibility (`is_public`).
- `DELETE /api/v1/portfolio/{id}` - Permanently delete a portfolio showcase.
- `GET /api/v1/portfolio/{id}/export` - Export clean ATS / GitHub README-ready Markdown.

### Community Q&A & Peer Learning Forum (`/api/v1/discussions`)
- `POST /api/v1/discussions/threads` - Ask a technical question with optional immediate Gemini AI First-Responder answer (+10 XP).
- `GET /api/v1/discussions/threads` - Browse community Q&A threads ranked by upvotes with search, topic, status, and tag filters.
- `GET /api/v1/discussions/threads/{id}` - Retrieve full thread details along with AI TA and peer replies.
- `PATCH /api/v1/discussions/threads/{id}` - Update thread content, tags, or status (author only).
- `DELETE /api/v1/discussions/threads/{id}` - Delete a discussion thread (author only).
- `POST /api/v1/discussions/threads/{id}/replies` - Post a peer answer or code snippet (+15 XP).
- `POST /api/v1/discussions/threads/{id}/replies/{reply_id}/accept` - Accept best solution and resolve thread (+25 XP peer bonus).
- `POST /api/v1/discussions/threads/{id}/upvote` - Idempotently toggle upvote on a thread.
- `POST /api/v1/discussions/replies/{reply_id}/upvote` - Idempotently toggle upvote on a reply.

### AI Deep Work & Pomodoro Focus Session Tracker (`/api/v1/focus`)
- `POST /api/v1/focus/sessions` - Start a new Pomodoro or deep work focus block.
- `GET /api/v1/focus/sessions/active` - Get the current running or paused focus session.
- `GET /api/v1/focus/sessions` - List learner's focus sessions with status and topic filters.
- `GET /api/v1/focus/sessions/{id}` - Retrieve focus session details, distraction logs, and AI debrief.
- `POST /api/v1/focus/sessions/{id}/pause` - Pause an ongoing timer session.
- `POST /api/v1/focus/sessions/{id}/resume` - Resume a paused timer session.
- `POST /api/v1/focus/sessions/{id}/distractions` - Log an interruption or distraction event.
- `POST /api/v1/focus/sessions/{id}/complete` - Complete session, record focus rating/notes, trigger Gemini debrief, and earn XP.
- `POST /api/v1/focus/sessions/{id}/abandon` - Abandon an ongoing focus session.
- `GET /api/v1/focus/analytics` - Aggregated focus analytics, total deep work minutes, and average efficiency.

### AI Technical Mock Interview & Viva Simulator (`/api/v1/interviews`)
- `POST /api/v1/interviews` - Initiate a mock interview session with a tailored interviewer persona and initial question.
- `GET /api/v1/interviews` - List historical and in-progress interview sessions with topic and status filters.
- `GET /api/v1/interviews/{id}` - Retrieve full interview session details, dialogue turns, and scores.
- `POST /api/v1/interviews/{id}/turns/current/answer` - Submit candidate answer, receive feedback, and advance round.
- `POST /api/v1/interviews/{id}/abandon` - Abandon an ongoing mock interview session.
- `GET /api/v1/interviews/{id}/report` - Retrieve comprehensive performance scorecard, hiring verdict, and preparation roadmap.
- `POST /api/v1/interviews/{id}/voice/webrtc-token` - Mint ephemeral Gemini Live WebRTC or duplex WebSocket bootstrap config.
- `WS /api/v1/interviews/{id}/voice/stream` - Full-duplex voice interview stream with VAD turn detection & barge-in cancellation.
- `GET /api/v1/interviews/{id}/voice/metrics` - Retrieve per-hop `p50`/`p95` voice latency breakdown and barge-in counts.

### Hybrid RAG Study Knowledge Base (`/api/v1/rag`)
- `POST /api/v1/rag/documents` / `POST /api/v1/rag/documents/upload` - Ingest study notes or upload `.md`/`.txt` files with overlapping chunking.
- `GET /api/v1/rag/documents` / `DELETE /api/v1/rag/documents/{id}` - List or delete indexed study documents.
- `POST /api/v1/rag/query` - Query indexed study materials using BM25 + vector RRF with inline citations and faithfulness score.

### AI Study Notes & Cheat Sheet Synthesizer (`/api/v1/notes`)
- `POST /api/v1/notes/synthesize` - Synthesize structured study guides and cheat sheets using Gemini AI.
- `POST /api/v1/notes` - Create personal study note with tags and lesson anchoring.
- `GET /api/v1/notes` - List learner notes with filters (search query, tags, pinned status).
- `GET /api/v1/notes/{id}` - Retrieve complete note details, key takeaways, and cheat sheet elements.
- `PATCH /api/v1/notes/{id}` - Update note title, content, tags, or pin status.
- `DELETE /api/v1/notes/{id}` - Permanently delete a study note.
- `GET /api/v1/notes/{id}/export` - Export formatted, self-contained Markdown with metadata and tags.

### Active Recall Flashcard Decks Studio (`/api/v1/flashcards`)
- `POST /api/v1/flashcards/generate` - Generate an active recall flashcard deck from topic or lesson context.
- `POST /api/v1/flashcards/decks` - Author custom flashcard decks and cards manually.
- `GET /api/v1/flashcards/decks` - List learner decks with aggregated Leitner mastery distribution stats.
- `GET /api/v1/flashcards/decks/{deck_id}` - Retrieve deck metadata and all contained cards.
- `PATCH /api/v1/flashcards/decks/{deck_id}` - Update deck title, topic, description, or visibility.
- `DELETE /api/v1/flashcards/decks/{deck_id}` - Permanently delete a flashcard deck and its cards.
- `POST /api/v1/flashcards/decks/{deck_id}/study` - Submit Leitner card self-assessments (1-4) and earn study XP.

### Gamification, Daily Streaks & Badges (`/api/v1/gamification`)
- `GET /api/v1/gamification/profile` - Current XP, level progress percentage, active daily streak, and recent badges.
- `GET /api/v1/gamification/badges` - Complete catalog of achievement badges with unlock status and timestamps.
- `GET /api/v1/gamification/leaderboard` - Competitive global learner rankings with authenticated user standing.
- `POST /api/v1/gamification/sync` - Audit learning activity, evaluate criteria, award eligible badges, and update streaks.

### AI Code Playground & Exercise Evaluator (`/api/v1/code`)
- `POST /api/v1/code/review` - Submit code for architectural review, scoring, complexity evaluation, and refactored solution.
- `GET /api/v1/code/submissions` - List historical code submissions and review reports for authenticated learner.
- `GET /api/v1/code/submissions/{id}` - Retrieve detailed evaluation report with row-level ownership isolation.
- `POST /api/v1/code/exercises/generate` - Generate tailored coding challenges with test cases, boilerplate starter code, and progressive hints.

### Spaced Repetition & Weakness Remediation (`/api/v1/srs`)
- `GET /api/v1/srs/queue` - Retrieve questions due for review based on SM-2 intervals, with weak-topic analytics.
- `POST /api/v1/srs/items/{item_id}/review` - Submit a review answer, updating repetitions, ease factor, and next review date.
- `POST /api/v1/srs/remediation/generate-quiz` - Generate a targeted AI refresher quiz focusing on the student's specific misconceptions.

### AI Assessment & Learning (`/api/v1/ai`)
- `POST /api/v1/ai/learning-paths/generate` - Generate and persist a personalized learning roadmap with weekly milestones.
- `POST /api/v1/ai/lessons/{lesson_id}/explain` - Generate a multi-style lesson explanation (`beginner`, `deep_dive`, `analogy`, `practical`).
- `POST /api/v1/ai/tutor/chat` - Interactive Socratic tutor chat session with semantic cache support.
- `POST /api/v1/ai/tutor/chat/stream` - Stream Socratic tutor tokens over Server-Sent Events (SSE) with TTFT & cost telemetry.
- `GET /api/v1/ai/telemetry` - Retrieve live AI `p50`/`p95` TTFT, semantic cache hit rate, token totals, and estimated cost.
- `POST /api/v1/ai/quizzes/generate` - Generate an adaptive assessment quiz from topic or lesson content.
- `POST /api/v1/ai/quizzes/evaluate-answer` - Semantic evaluation with AI confidence score and feedback.

### Learning Management (`/api/v1`)
- `GET /api/v1/courses` - List published courses with difficulty and topic filters.
- `GET /api/v1/courses/{id}` - Retrieve course hierarchy with modules and lessons.
- `GET /api/v1/lessons/{id}` - Get lesson content and estimated duration.
- `PUT /api/v1/lessons/{id}/progress` - Update lesson progress lifecycle.
- `POST /api/v1/learning-paths` - Create a custom learning path.
- `GET /api/v1/learning-paths` - List user's learning paths.
- `GET /api/v1/learning-paths/{id}` - Get full path details and item completion stats.
- `GET /api/v1/progress` - Comprehensive learner progress dashboard.
- `GET /api/v1/quizzes` - List available assessment quizzes.
- `POST /api/v1/quizzes/{id}/attempts` - Submit quiz attempt and obtain instant scored results.

## Automated AI Benchmarks (`evals/`)

Run the reproducible evaluation harness via `python -m evals.run_evals`:

| Benchmark Dimension | Measured Result (Local Eval Harness) |
| :--- | :--- |
| Hybrid RAG Retrieval (`Recall@3`, 8 queries) | **100.0%** |
| Hybrid RAG Mean Faithfulness Score | **0.904** |
| Semantic Cache Pair Accuracy | **100.0%** |
| Structured AI Schema Compliance | **100.0%** |
| AI Code Reviewer Bug Calibration | **100.0%** |
| Voice Barge-In Stream Cancellation | **100.0%** |
| Voice End-to-End Duplex Latency (`p50` / `p95`) | **185.97 ms / 186.12 ms** *(local WS duplex pipeline)* |

## Getting Started

### 1. Prerequisites
- Python 3.11+
- Node.js 20+ & npm (for the web frontend)
- Docker & Docker Compose

### 2. Environment Configuration
Copy `.env.example` to `.env` (set `GEMINI_API_KEY` if using live Gemini responses; otherwise the built-in mock fallback works out of the box):
```bash
cp .env.example .env
```

### 3. Start Backend Services (MySQL, Redis & API)
```bash
docker compose up -d --build
```
Or run MySQL & Redis in Docker and start the FastAPI server locally:
```bash
docker compose up -d mysql redis
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
alembic upgrade head
python scripts/seed_db.py
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
If using `docker compose up -d`, apply migrations and seed the catalog once:
```bash
alembic upgrade head
python scripts/seed_db.py
```

### 4. Start the Web Frontend
```bash
cd frontend
npm install
npm run dev
```

### 5. Local URLs
- **Web App (Frontend):** `http://localhost:3000/` *(proxies `/api` HTTP and WebSocket requests to `http://127.0.0.1:8000`)*
- **Swagger API Docs:** `http://localhost:8000/docs`
- **Health Readiness:** `http://localhost:8000/health/ready`

### 6. Run Tests & Static Checks
```bash
# Backend checks & test suite (196 tests)
pytest
ruff check app tests evals && ruff format --check app tests evals
mypy app tests evals
python -m evals.run_evals

# Frontend typecheck & production build
cd frontend && npm run build
```

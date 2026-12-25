import { useEffect, useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Bot,
  Code2,
  Layers,
  Mic,
  Pause,
  Play,
  Send,
  Timer,
  Trophy,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { api } from '../lib/api';
import type {
  AITutorChatMessage,
  CodeSubmission,
  DashboardProgress,
  FlashcardDeck,
  FocusSessionDetail,
  InterviewSessionSummary,
  LeaderboardResponse,
  ReviewQueueResponse,
} from '../types/api';

export function DashboardPage() {
  const { gamification } = useAuth();
  const [progress, setProgress] = useState<DashboardProgress | null>(null);
  const [decks, setDecks] = useState<FlashcardDeck[]>([]);
  const [srsQueue, setSrsQueue] = useState<ReviewQueueResponse | null>(null);
  const [submissions, setSubmissions] = useState<CodeSubmission[]>([]);
  const [interviews, setInterviews] = useState<InterviewSessionSummary[]>([]);
  const [leaderboard, setLeaderboard] = useState<LeaderboardResponse | null>(null);
  const [activeFocus, setActiveFocus] = useState<FocusSessionDetail | null>(null);
  const [loading, setLoading] = useState(true);

  // Quick Socratic Tutor widget state
  const [chatInput, setChatInput] = useState('');
  const [chatHistory, setChatHistory] = useState<AITutorChatMessage[]>([
    {
      role: 'assistant',
      content: 'Ask me any technical question—I will guide you step by step with Socratic hints.',
    },
  ]);
  const [chatLoading, setChatLoading] = useState(false);

  const loadDashboard = async () => {
    setLoading(true);
    const results = await Promise.allSettled([
      api.progress.dashboard(),
      api.flashcards.listDecks(),
      api.srs.queue(),
      api.code.listSubmissions(),
      api.interviews.list(),
      api.gamification.leaderboard(5),
      api.focus.active(),
    ]);
    if (results[0].status === 'fulfilled') setProgress(results[0].value);
    if (results[1].status === 'fulfilled') setDecks(results[1].value);
    if (results[2].status === 'fulfilled') setSrsQueue(results[2].value);
    if (results[3].status === 'fulfilled') setSubmissions(results[3].value);
    if (results[4].status === 'fulfilled') setInterviews(results[4].value);
    if (results[5].status === 'fulfilled') setLeaderboard(results[5].value);
    if (results[6].status === 'fulfilled') setActiveFocus(results[6].value);
    setLoading(false);
  };

  useEffect(() => {
    void loadDashboard();
  }, []);

  const handleQuickChat = async (e: FormEvent) => {
    e.preventDefault();
    if (!chatInput.trim() || chatLoading) return;
    const userMsg = chatInput.trim();
    setChatInput('');
    const nextHistory: AITutorChatMessage[] = [...chatHistory, { role: 'user', content: userMsg }];
    setChatHistory(nextHistory);
    setChatLoading(true);
    try {
      const res = await api.ai.tutorChat({
        message: userMsg,
        history: nextHistory.slice(-6),
      });
      const text = res.socratic_question
        ? `${res.reply}\n\nCheck: ${res.socratic_question}`
        : res.reply;
      setChatHistory([...nextHistory, { role: 'assistant', content: text }]);
    } catch {
      setChatHistory([
        ...nextHistory,
        { role: 'assistant', content: 'Could not reach AI Tutor right now.' },
      ]);
    } finally {
      setChatLoading(false);
    }
  };

  const handleQuickFocusStart = async () => {
    try {
      const created = await api.focus.start({
        title: 'Pomodoro Deep Work Sprint',
        topic: 'Core Curriculum',
        session_type: 'pomodoro',
        target_duration_minutes: 25,
      });
      setActiveFocus(created);
    } catch {
      // Ignore
    }
  };

  const handleQuickFocusToggle = async () => {
    if (!activeFocus) return;
    const updated =
      activeFocus.status === 'active'
        ? await api.focus.pause(activeFocus.id)
        : await api.focus.resume(activeFocus.id);
    setActiveFocus(updated);
  };

  const totalCardsNew = decks.reduce((s, d) => s + d.new_count, 0);
  const totalCardsLearning = decks.reduce((s, d) => s + d.learning_count, 0);
  const totalCardsMastered = decks.reduce((s, d) => s + d.mastered_count, 0);
  const latestSubmission = submissions[0];
  const latestInterview = interviews[0];

  return (
    <>
      <div className="page-header">
        <div>
          <h1 className="page-title">Learning Dashboard</h1>
          <p className="page-subtitle">
            Pick up right where you left off with structured lessons, smart review, and one-on-one AI mentorship.
          </p>
        </div>
        <div className="row">
          <Link to="/courses" className="btn btn-primary">
            Explore Courses <ArrowRight size={15} />
          </Link>
        </div>
      </div>

      <div className="dashboard-grid">
        {/* Left Primary Column */}
        <div className="stack">
          {/* Progress & Roadmap Hero Card */}
          <section className="card">
            <div className="card-header">
              <div>
                <div className="kicker">Curriculum Progress</div>
                <h2 style={{ margin: '0.25rem 0 0', fontSize: '1.2rem' }}>
                  {progress?.active_paths_progress[0]?.title || 'Personalized Learning Workspace'}
                </h2>
                <p className="hint" style={{ margin: '0.25rem 0 0' }}>
                  {progress
                    ? `${progress.completed_lessons} of ${progress.total_lessons_available} lessons completed · ${progress.total_time_spent_minutes} study mins logged`
                    : loading
                      ? 'Loading learning telemetry...'
                      : 'Start a course or generate an AI learning roadmap'}
                </p>
              </div>
              <span className="pill pill-indigo tabular">
                {Math.round(progress?.overall_completion_pct ?? 0)}% Complete
              </span>
            </div>

            <div className="progress-track" style={{ marginBottom: '1rem' }}>
              <div
                className="progress-fill"
                style={{ width: `${Math.min(100, progress?.overall_completion_pct ?? 0)}%` }}
              />
            </div>

            <div className="row">
              <Link to="/courses" className="btn btn-primary">
                Resume Curriculum
              </Link>
              <Link to="/tutor" className="btn">
                Open AI Tutor
              </Link>
              <Link to="/portfolio" className="btn">
                Export STAR Resume
              </Link>
            </div>
          </section>

          {/* Active Recall & SM-2 Spaced Repetition Card */}
          <section className="card">
            <div className="card-header">
              <div>
                <div className="kicker">Memory & Retention</div>
                <h2 style={{ margin: '0.2rem 0 0', fontSize: '1.1rem' }}>
                  Active Recall & Smart Review
                </h2>
              </div>
              <span className="pill pill-indigo tabular">
                {(srsQueue?.due_count ?? 0) + totalCardsNew} Due Today
              </span>
            </div>

            <div className="grid-3" style={{ marginBottom: '1rem' }}>
              <div style={{ padding: '0.75rem', borderRadius: '8px', background: 'var(--bg-canvas)' }}>
                <div className="kicker">New Cards</div>
                <strong style={{ fontSize: '1.25rem' }} className="tabular">
                  {totalCardsNew}
                </strong>
              </div>
              <div style={{ padding: '0.75rem', borderRadius: '8px', background: 'var(--indigo-50)' }}>
                <div className="kicker">Learning (Box 2-3)</div>
                <strong style={{ fontSize: '1.25rem', color: 'var(--indigo-700)' }} className="tabular">
                  {totalCardsLearning}
                </strong>
              </div>
              <div style={{ padding: '0.75rem', borderRadius: '8px', background: 'var(--emerald-50)' }}>
                <div className="kicker">Mastered (Box 4-5)</div>
                <strong style={{ fontSize: '1.25rem', color: 'var(--emerald-600)' }} className="tabular">
                  {totalCardsMastered}
                </strong>
              </div>
            </div>

            <div className="row" style={{ justifyContent: 'space-between' }}>
              <span className="hint">
                {decks.length} deck{decks.length === 1 ? '' : 's'} · {srsQueue?.due_count ?? 0}{' '}
                concepts scheduled for review
              </span>
              <Link to="/flashcards" className="btn btn-sm">
                <Layers size={15} /> Study Now
              </Link>
            </div>
          </section>

          {/* Bottom 3 Stat Cards */}
          <div className="grid-3">
            <Link to="/code" className="card" style={{ display: 'block' }}>
              <div className="row" style={{ justifyContent: 'space-between', marginBottom: '0.4rem' }}>
                <span className="kicker">AI Code Review</span>
                <Code2 size={16} color="var(--indigo-600)" />
              </div>
              <div style={{ fontSize: '1.25rem', fontWeight: 700 }} className="tabular">
                {latestSubmission ? `${latestSubmission.score}/100` : 'No reviews'}
              </div>
              <div className="hint">
                {latestSubmission?.time_complexity
                  ? `Time ${latestSubmission.time_complexity} · ${latestSubmission.language}`
                  : 'Submit code for complexity audit'}
              </div>
            </Link>

            <Link to="/interviews" className="card" style={{ display: 'block' }}>
              <div className="row" style={{ justifyContent: 'space-between', marginBottom: '0.4rem' }}>
                <span className="kicker">Mock Interview</span>
                <Mic size={16} color="var(--emerald-600)" />
              </div>
              <div style={{ fontSize: '1.25rem', fontWeight: 700, textTransform: 'capitalize' }}>
                {latestInterview?.verdict
                  ? latestInterview.verdict.replace(/_/g, ' ')
                  : latestInterview?.status || 'Ready'}
              </div>
              <div className="hint">
                {latestInterview?.overall_score != null
                  ? `Overall Score: ${Math.round(latestInterview.overall_score)}%`
                  : 'Practice with AI Bar Raiser'}
              </div>
            </Link>

            <div className="card">
              <div className="row" style={{ justifyContent: 'space-between', marginBottom: '0.4rem' }}>
                <span className="kicker">Global Rank</span>
                <Trophy size={16} color="var(--amber-600)" />
              </div>
              <div style={{ fontSize: '1.25rem', fontWeight: 700 }} className="tabular">
                {leaderboard?.user_rank ? `#${leaderboard.user_rank}` : '#1'}
              </div>
              <div className="hint">
                {gamification
                  ? `${gamification.unlocked_badges_count}/${gamification.total_badges_count} badges unlocked`
                  : 'Earn XP across modules'}
              </div>
            </div>
          </div>
        </div>

        {/* Right Side Panel: Socratic AI Tutor + Pomodoro Focus Timer */}
        <div className="stack">
          <section className="card">
            <div className="card-header">
              <div className="row">
                <Bot size={18} color="var(--indigo-600)" />
                <h2 style={{ margin: 0, fontSize: '1.05rem' }}>Socratic AI Tutor</h2>
              </div>
              <span className="pill pill-emerald">Active</span>
            </div>

            <div
              className="stack"
              style={{
                maxHeight: '250px',
                overflowY: 'auto',
                marginBottom: '0.75rem',
                padding: '0.5rem',
                background: 'var(--bg-canvas)',
                borderRadius: '8px',
              }}
            >
              {chatHistory.map((m, idx) => (
                <div
                  key={idx}
                  style={{
                    alignSelf: m.role === 'user' ? 'flex-end' : 'flex-start',
                    maxWidth: '90%',
                    padding: '0.55rem 0.75rem',
                    borderRadius: '10px',
                    fontSize: '0.86rem',
                    whiteSpace: 'pre-wrap',
                    background: m.role === 'user' ? 'var(--indigo-600)' : 'var(--bg-surface)',
                    color: m.role === 'user' ? '#fff' : 'var(--text-primary)',
                    border: m.role === 'user' ? 'none' : '1px solid var(--border-subtle)',
                  }}
                >
                  {m.content}
                </div>
              ))}
            </div>

            <form onSubmit={handleQuickChat} className="row" style={{ flexWrap: 'nowrap' }}>
              <input
                type="text"
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                placeholder="Ask Socratic Tutor..."
                aria-label="Ask Socratic Tutor"
              />
              <button type="submit" className="btn btn-primary" disabled={chatLoading} aria-label="Send message">
                <Send size={15} />
              </button>
            </form>
          </section>

          <section className="card">
            <div className="card-header">
              <div className="row">
                <Timer size={18} color="var(--indigo-600)" />
                <h2 style={{ margin: 0, fontSize: '1.05rem' }}>Deep Work Focus Timer</h2>
              </div>
              <span className="pill pill-indigo">+XP</span>
            </div>

            {activeFocus ? (
              <div className="stack" style={{ alignItems: 'center', textAlign: 'center' }}>
                <div style={{ fontSize: '2rem', fontWeight: 800 }} className="tabular">
                  {activeFocus.target_duration_minutes}:00
                </div>
                <div className="hint">{activeFocus.title}</div>
                <div className="row">
                  <button type="button" className="btn btn-sm" onClick={() => void handleQuickFocusToggle()}>
                    {activeFocus.status === 'active' ? <Pause size={14} /> : <Play size={14} />}
                    <span>{activeFocus.status === 'active' ? 'Pause' : 'Resume'}</span>
                  </button>
                  <Link to="/focus" className="btn btn-primary btn-sm">
                    Open Timer
                  </Link>
                </div>
              </div>
            ) : (
              <div className="stack" style={{ alignItems: 'center', textAlign: 'center' }}>
                <div style={{ fontSize: '2rem', fontWeight: 800 }} className="tabular">
                  25:00
                </div>
                <div className="hint">Ready for a distraction-free sprint</div>
                <div className="row">
                  <button type="button" className="btn btn-primary btn-sm" onClick={() => void handleQuickFocusStart()}>
                    <Play size={14} /> Start 25m Sprint
                  </button>
                  <Link to="/focus" className="btn btn-sm">
                    Configure
                  </Link>
                </div>
              </div>
            )}
          </section>
        </div>
      </div>
    </>
  );
}

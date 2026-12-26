import { useEffect, useState, type FormEvent } from 'react';
import { Mic, Send } from 'lucide-react';
import { VoiceInterviewPanel } from '../components/VoiceInterviewPanel';
import { useAuth } from '../context/AuthContext';
import { api, ApiError } from '../lib/api';
import type {
  DifficultyLevel,
  InterviewPersona,
  InterviewSessionDetail,
  InterviewSessionSummary,
} from '../types/api';

export function InterviewsPage() {
  const { refreshUserStats } = useAuth();
  const [sessions, setSessions] = useState<InterviewSessionSummary[]>([]);
  const [active, setActive] = useState<InterviewSessionDetail | null>(null);
  const [targetRole, setTargetRole] = useState('Senior Backend Python Engineer');
  const [topic, setTopic] = useState('FastAPI, Asyncio & Database Concurrency');
  const [difficulty, setDifficulty] = useState<DifficultyLevel>('intermediate');
  const [persona, setPersona] = useState<InterviewPersona>('pragmatic_startup');
  const [answer, setAnswer] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadList = async () => {
    try {
      setSessions(await api.interviews.list());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load interviews');
    }
  };

  useEffect(() => {
    void loadList();
  }, []);

  const handleStart = async (e: FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const created = await api.interviews.start({
        target_role: targetRole.trim(),
        topic: topic.trim(),
        difficulty,
        persona,
        total_questions: 3,
      });
      setActive(created);
      await loadList();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not start interview');
    } finally {
      setLoading(false);
    }
  };

  const handleSubmitAnswer = async (e: FormEvent) => {
    e.preventDefault();
    if (!active || !answer.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const updated = await api.interviews.submitAnswer(active.id, answer.trim());
      setActive(updated);
      setAnswer('');
      await refreshUserStats();
      await loadList();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not submit answer');
    } finally {
      setLoading(false);
    }
  };

  const currentTurn = active?.turns.find((t) => !t.user_answer);

  return (
    <>
      <div className="page-header">
        <div>
          <h1 className="page-title">AI Technical Mock Interviews</h1>
          <p className="page-subtitle">
            Multi-turn technical interviews with persona calibration, round evaluations, and hiring verdicts.
          </p>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="dashboard-grid">
        <section className="card">
          {active ? (
            <div className="stack">
              <div className="card-header" style={{ marginBottom: 0 }}>
                <div>
                  <h2 style={{ margin: 0 }}>{active.title}</h2>
                  <span className="hint">
                    {active.target_role} · {active.persona.replace(/_/g, ' ')}
                  </span>
                </div>
                <span className="pill pill-indigo" style={{ textTransform: 'capitalize' }}>
                  {active.verdict ? active.verdict.replace(/_/g, ' ') : active.status}
                </span>
              </div>

              {active.summary_feedback && (
                <div className="alert alert-success">
                  <strong>Final Score: {Math.round(active.overall_score ?? 0)}%</strong> —{' '}
                  {active.summary_feedback}
                </div>
              )}

              {active.turns.map((turn) => (
                <div
                  key={turn.id}
                  style={{
                    padding: '0.875rem',
                    borderRadius: '10px',
                    border: '1px solid var(--border-subtle)',
                  }}
                >
                  <div className="kicker">
                    Round {turn.turn_index} · {turn.question_focus}
                  </div>
                  <p style={{ fontWeight: 600, margin: '0.35rem 0' }}>{turn.interviewer_question}</p>
                  {turn.user_answer && (
                    <div style={{ marginTop: '0.5rem', background: 'var(--bg-canvas)', padding: '0.6rem', borderRadius: '8px' }}>
                      <strong>Your answer:</strong> {turn.user_answer}
                    </div>
                  )}
                  {turn.feedback && (
                    <div className="hint" style={{ marginTop: '0.4rem' }}>
                      <strong>Evaluation ({Math.round(turn.score ?? 0)}%):</strong> {turn.feedback}
                    </div>
                  )}
                </div>
              ))}

              {active.status === 'in_progress' && (
                <VoiceInterviewPanel interview={active} onSessionUpdated={setActive} />
              )}

              {active.status === 'in_progress' && currentTurn && (
                <form onSubmit={handleSubmitAnswer} className="stack">
                  <div className="field">
                    <label htmlFor="iv-answer">Your Answer</label>
                    <textarea
                      id="iv-answer"
                      required
                      minLength={3}
                      value={answer}
                      onChange={(e) => setAnswer(e.target.value)}
                      placeholder="Explain trade-offs, architecture, and implementation details..."
                    />
                  </div>
                  <div className="row" style={{ justifyContent: 'space-between' }}>
                    <button
                      type="button"
                      className="btn btn-danger"
                      disabled={loading}
                      onClick={() =>
                        void api.interviews
                          .abandon(active.id)
                          .then((res) => {
                            setActive(res);
                            return loadList();
                          })
                          .catch((err) =>
                            setError(err instanceof ApiError ? err.message : 'Could not abandon interview'),
                          )
                      }
                    >
                      Abandon Session
                    </button>
                    <button type="submit" className="btn btn-primary" disabled={loading}>
                      <Send size={15} /> {loading ? 'Evaluating...' : 'Submit Answer'}
                    </button>
                  </div>
                </form>
              )}
            </div>
          ) : (
            <div>
              <h2 style={{ margin: '0 0 0.75rem' }}>Start a New Mock Interview</h2>
              <form onSubmit={handleStart} className="stack">
                <div className="field">
                  <label htmlFor="iv-role">Target Role</label>
                  <input
                    id="iv-role"
                    required
                    value={targetRole}
                    onChange={(e) => setTargetRole(e.target.value)}
                  />
                </div>
                <div className="field">
                  <label htmlFor="iv-topic">Domain / Topic</label>
                  <input
                    id="iv-topic"
                    required
                    value={topic}
                    onChange={(e) => setTopic(e.target.value)}
                  />
                </div>
                <div className="grid-2">
                  <div className="field">
                    <label htmlFor="iv-persona">Persona</label>
                    <select
                      id="iv-persona"
                      value={persona}
                      onChange={(e) => setPersona(e.target.value as InterviewPersona)}
                    >
                      <option value="faang_bar_raiser">FAANG Bar Raiser</option>
                      <option value="pragmatic_startup">Pragmatic Startup</option>
                      <option value="encouraging_mentor">Encouraging Mentor</option>
                      <option value="academic_viva">Academic Viva</option>
                    </select>
                  </div>
                  <div className="field">
                    <label htmlFor="iv-diff">Difficulty</label>
                    <select
                      id="iv-diff"
                      value={difficulty}
                      onChange={(e) => setDifficulty(e.target.value as DifficultyLevel)}
                    >
                      <option value="beginner">Beginner</option>
                      <option value="intermediate">Intermediate</option>
                      <option value="advanced">Advanced</option>
                    </select>
                  </div>
                </div>
                <button type="submit" className="btn btn-primary" disabled={loading}>
                  <Mic size={15} /> {loading ? 'Preparing...' : 'Begin 3-Round Interview'}
                </button>
              </form>
            </div>
          )}
        </section>

        <section className="card">
          <div className="card-header">
            <h2 style={{ margin: 0, fontSize: '1.05rem' }}>Interview History</h2>
            {active && (
              <button type="button" className="btn btn-sm" onClick={() => setActive(null)}>
                New Session
              </button>
            )}
          </div>
          <div className="stack" style={{ gap: '0.45rem' }}>
            {sessions.length === 0 ? (
              <p className="hint">No mock interviews completed yet.</p>
            ) : (
              sessions.map((s) => (
                <button
                  key={s.id}
                  type="button"
                  className={`btn ${active?.id === s.id ? 'btn-primary' : ''}`}
                  style={{ justifyContent: 'space-between', width: '100%' }}
                  onClick={() =>
                    void api.interviews
                      .get(s.id)
                      .then(setActive)
                      .catch((err) =>
                        setError(err instanceof ApiError ? err.message : 'Failed to load interview'),
                      )
                  }
                >
                  <span>{s.topic}</span>
                  <span>
                    {s.overall_score != null ? `${Math.round(s.overall_score)}%` : s.status}
                  </span>
                </button>
              ))
            )}
          </div>
        </section>
      </div>
    </>
  );
}

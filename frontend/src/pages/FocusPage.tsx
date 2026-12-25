import { useEffect, useState, type FormEvent } from 'react';
import { CheckCircle2, Pause, Play, Plus, Timer, XCircle } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { api, ApiError } from '../lib/api';
import type { FocusAnalytics, FocusSessionDetail, FocusSessionType } from '../types/api';

export function FocusPage() {
  const { refreshUserStats } = useAuth();
  const [active, setActive] = useState<FocusSessionDetail | null>(null);
  const [analytics, setAnalytics] = useState<FocusAnalytics | null>(null);
  const [completedSession, setCompletedSession] = useState<FocusSessionDetail | null>(null);

  const [title, setTitle] = useState('Deep Work Study Block');
  const [topic, setTopic] = useState('Backend Engineering');
  const [sessionType, setSessionType] = useState<FocusSessionType>('pomodoro');
  const [targetMinutes, setTargetMinutes] = useState(25);
  const [distractionText, setDistractionText] = useState('');
  const [rating, setRating] = useState(5);
  const [notes, setNotes] = useState('');
  const [remainingSeconds, setRemainingSeconds] = useState(25 * 60);
  const [error, setError] = useState<string | null>(null);

  const refresh = async () => {
    try {
      const [act, stats] = await Promise.all([api.focus.active(), api.focus.analytics()]);
      setActive(act);
      setAnalytics(stats);
      if (act) {
        const elapsed = act.started_at
          ? Math.max(0, Math.floor((Date.now() - Date.parse(act.started_at)) / 1000))
          : 0;
        setRemainingSeconds(Math.max(0, act.target_duration_minutes * 60 - elapsed));
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load focus sessions');
    }
  };

  useEffect(() => {
    void refresh();
  }, []);

  useEffect(() => {
    if (!active || active.status !== 'active') return;
    const id = window.setInterval(() => {
      setRemainingSeconds((sec) => (sec > 0 ? sec - 1 : 0));
    }, 1000);
    return () => window.clearInterval(id);
  }, [active]);

  const handleStart = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setCompletedSession(null);
    try {
      const session = await api.focus.start({
        title: title.trim(),
        topic: topic.trim(),
        session_type: sessionType,
        target_duration_minutes: targetMinutes,
      });
      setActive(session);
      setRemainingSeconds(session.target_duration_minutes * 60);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not start session');
    }
  };

  const handleLogDistraction = async (e: FormEvent) => {
    e.preventDefault();
    if (!active || !distractionText.trim()) return;
    setError(null);
    try {
      await api.focus.logDistraction(active.id, distractionText.trim());
      setDistractionText('');
      setActive(await api.focus.get(active.id));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not log distraction');
    }
  };

  const handleComplete = async (e: FormEvent) => {
    e.preventDefault();
    if (!active) return;
    setError(null);
    try {
      const done = await api.focus.complete(active.id, {
        focus_rating: rating,
        actual_duration_minutes: active.target_duration_minutes,
        user_notes: notes.trim() || undefined,
      });
      setCompletedSession(done);
      setActive(null);
      setNotes('');
      setAnalytics(await api.focus.analytics());
      await refreshUserStats();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not complete focus session');
    }
  };

  const mins = String(Math.floor(remainingSeconds / 60)).padStart(2, '0');
  const secs = String(remainingSeconds % 60).padStart(2, '0');

  return (
    <>
      <div className="page-header">
        <div>
          <h1 className="page-title">Deep Work & Focus Timer</h1>
          <p className="page-subtitle">
            Build distraction-free study habits with Pomodoro intervals and post-session AI learning insights.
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
                  <span className="hint">{active.topic}</span>
                </div>
                <span className="pill pill-indigo">{active.status}</span>
              </div>

              <div style={{ textAlign: 'center', padding: '1.5rem 0' }}>
                <div style={{ fontSize: '3.25rem', fontWeight: 800 }} className="tabular">
                  {mins}:{secs}
                </div>
                <div className="row" style={{ justifyContent: 'center', marginTop: '0.75rem' }}>
                  {active.status === 'active' ? (
                    <button
                      type="button"
                      className="btn"
                      onClick={() => void api.focus.pause(active.id).then(setActive)}
                    >
                      <Pause size={15} /> Pause
                    </button>
                  ) : (
                    <button
                      type="button"
                      className="btn btn-primary"
                      onClick={() => void api.focus.resume(active.id).then(setActive)}
                    >
                      <Play size={15} /> Resume
                    </button>
                  )}
                  <button
                    type="button"
                    className="btn btn-danger"
                    onClick={() => void api.focus.abandon(active.id).then(() => setActive(null))}
                  >
                    <XCircle size={15} /> Abandon
                  </button>
                </div>
              </div>

              <form onSubmit={handleLogDistraction} className="row">
                <input
                  value={distractionText}
                  onChange={(e) => setDistractionText(e.target.value)}
                  placeholder="Log distraction (e.g. checked messages)..."
                  style={{ flex: 1 }}
                />
                <button type="submit" className="btn btn-sm">
                  <Plus size={14} /> Log ({active.distraction_count})
                </button>
              </form>

              <form
                onSubmit={handleComplete}
                className="stack"
                style={{ borderTop: '1px solid var(--border-subtle)', paddingTop: '1rem' }}
              >
                <div className="grid-2">
                  <div className="field">
                    <label htmlFor="f-rate">Focus Rating (1-5)</label>
                    <input
                      id="f-rate"
                      type="number"
                      min={1}
                      max={5}
                      value={rating}
                      onChange={(e) => setRating(Number(e.target.value) || 5)}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="f-notes">Session Takeaways</label>
                    <input
                      id="f-notes"
                      value={notes}
                      onChange={(e) => setNotes(e.target.value)}
                      placeholder="Key concepts learned..."
                    />
                  </div>
                </div>
                <button type="submit" className="btn btn-primary">
                  <CheckCircle2 size={15} /> Complete & Get AI Debrief
                </button>
              </form>
            </div>
          ) : (
            <form onSubmit={handleStart} className="stack">
              <h2 style={{ margin: 0 }}>Start Focus Block</h2>
              <div className="field">
                <label htmlFor="f-title">Objective</label>
                <input id="f-title" required value={title} onChange={(e) => setTitle(e.target.value)} />
              </div>
              <div className="grid-3">
                <div className="field">
                  <label htmlFor="f-topic">Topic</label>
                  <input id="f-topic" required value={topic} onChange={(e) => setTopic(e.target.value)} />
                </div>
                <div className="field">
                  <label htmlFor="f-type">Preset</label>
                  <select
                    id="f-type"
                    value={sessionType}
                    onChange={(e) => setSessionType(e.target.value as FocusSessionType)}
                  >
                    <option value="pomodoro">Pomodoro (25m)</option>
                    <option value="deep_work">Deep Work (50m)</option>
                    <option value="quick_sprint">Quick Sprint (15m)</option>
                    <option value="custom">Custom</option>
                  </select>
                </div>
                <div className="field">
                  <label htmlFor="f-mins">Minutes</label>
                  <input
                    id="f-mins"
                    type="number"
                    min={1}
                    max={180}
                    value={targetMinutes}
                    onChange={(e) => setTargetMinutes(Number(e.target.value) || 25)}
                  />
                </div>
              </div>
              <button type="submit" className="btn btn-primary">
                <Timer size={15} /> Start Session
              </button>
            </form>
          )}

          {completedSession?.ai_accomplishments_summary && (
            <div className="alert alert-success" style={{ marginTop: '1rem' }}>
              <strong>AI Cognitive Debrief ({Math.round(completedSession.ai_efficiency_score ?? 0)}% efficiency):</strong>
              <p style={{ margin: '0.25rem 0' }}>{completedSession.ai_accomplishments_summary}</p>
              <p className="hint" style={{ margin: 0 }}>
                Next: {completedSession.ai_recommended_next_action}
              </p>
            </div>
          )}
        </section>

        <section className="card">
          <h2 style={{ margin: '0 0 0.75rem', fontSize: '1.05rem' }}>Focus Analytics</h2>
          {analytics ? (
            <div className="stack">
              <div className="row" style={{ justifyContent: 'space-between' }}>
                <span>Total Deep Work</span>
                <strong className="tabular">{analytics.total_focus_minutes} mins</strong>
              </div>
              <div className="row" style={{ justifyContent: 'space-between' }}>
                <span>Sessions Completed</span>
                <strong className="tabular">{analytics.total_sessions_completed}</strong>
              </div>
              <div className="row" style={{ justifyContent: 'space-between' }}>
                <span>Average Focus Rating</span>
                <strong className="tabular">{analytics.average_focus_rating.toFixed(1)} / 5</strong>
              </div>
              <div className="row" style={{ justifyContent: 'space-between' }}>
                <span>Average Efficiency</span>
                <strong className="tabular">{Math.round(analytics.average_efficiency_score)}%</strong>
              </div>
            </div>
          ) : (
            <p className="hint">Loading focus telemetry...</p>
          )}
        </section>
      </div>
    </>
  );
}

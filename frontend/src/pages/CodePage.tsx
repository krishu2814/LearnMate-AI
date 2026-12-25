import { useEffect, useState, type FormEvent } from 'react';
import { Code2, Sparkles } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { api, ApiError } from '../lib/api';
import type { CodeSubmission, CodingExercise, DifficultyLevel } from '../types/api';

export function CodePage() {
  const { refreshUserStats } = useAuth();
  const [title, setTitle] = useState('Async Batch Fetcher');
  const [language, setLanguage] = useState('python');
  const [sourceCode, setSourceCode] = useState(
    `import asyncio\n\nasync def fetch_all(urls, fetcher):\n    return await asyncio.gather(*(fetcher(u) for u in urls))\n`,
  );
  const [submissions, setSubmissions] = useState<CodeSubmission[]>([]);
  const [selected, setSelected] = useState<CodeSubmission | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const [exTopic, setExTopic] = useState('');
  const [exDifficulty, setExDifficulty] = useState<DifficultyLevel>('intermediate');
  const [exercise, setExercise] = useState<CodingExercise | null>(null);
  const [genEx, setGenEx] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void (async () => {
      try {
        const list = await api.code.listSubmissions();
        setSubmissions(list);
        if (list.length > 0) setSelected(list[0]);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : 'Failed to load submissions');
      }
    })();
  }, []);

  const handleReview = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const res = await api.code.review({
        title: title.trim(),
        language,
        source_code: sourceCode,
        problem_description: exercise?.description,
      });
      setSelected(res);
      setSubmissions(await api.code.listSubmissions());
      await refreshUserStats();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Code review failed');
    } finally {
      setSubmitting(false);
    }
  };

  const handleGenerateExercise = async (e: FormEvent) => {
    e.preventDefault();
    if (!exTopic.trim()) return;
    setGenEx(true);
    setError(null);
    try {
      const ex = await api.code.generateExercise({
        topic: exTopic.trim(),
        difficulty: exDifficulty,
      });
      setExercise(ex);
      setTitle(ex.title);
      setSourceCode(ex.starter_code);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Exercise generation failed');
    } finally {
      setGenEx(false);
    }
  };

  return (
    <>
      <div className="page-header">
        <div>
          <h1 className="page-title">Interactive Code Playground</h1>
          <p className="page-subtitle">
            Practice real coding challenges and get mentor-style feedback on readability, architecture, and time complexity.
          </p>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="dashboard-grid">
        <div className="stack">
          <section className="card">
            <h2 style={{ margin: '0 0 0.75rem', fontSize: '1.1rem' }}>Submit Code for AI Review</h2>
            <form onSubmit={handleReview} className="stack">
              <div className="grid-2">
                <div className="field">
                  <label htmlFor="code-title">Submission Title</label>
                  <input
                    id="code-title"
                    required
                    minLength={2}
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                  />
                </div>
                <div className="field">
                  <label htmlFor="code-lang">Language</label>
                  <select id="code-lang" value={language} onChange={(e) => setLanguage(e.target.value)}>
                    <option value="python">Python</option>
                    <option value="typescript">TypeScript</option>
                    <option value="javascript">JavaScript</option>
                    <option value="sql">SQL</option>
                  </select>
                </div>
              </div>
              <div className="field">
                <label htmlFor="code-src">Source Code</label>
                <textarea
                  id="code-src"
                  required
                  minLength={5}
                  value={sourceCode}
                  onChange={(e) => setSourceCode(e.target.value)}
                  style={{
                    minHeight: '200px',
                    fontFamily: 'ui-monospace, SFMono-Regular, Menlo, monospace',
                    fontSize: '0.88rem',
                  }}
                />
              </div>
              <button type="submit" className="btn btn-primary" disabled={submitting}>
                <Code2 size={15} /> {submitting ? 'Analyzing...' : 'Run AI Code Review'}
              </button>
            </form>
          </section>

          {selected && (
            <section className="card">
              <div className="card-header">
                <div>
                  <h2 style={{ margin: 0 }}>{selected.title}</h2>
                  <span className="hint">{selected.language}</span>
                </div>
                <div className="row">
                  <span className={`pill ${selected.is_passed ? 'pill-emerald' : 'pill-rose'}`}>
                    Score: {selected.score}/100
                  </span>
                  {selected.time_complexity && (
                    <span className="pill pill-indigo">Time {selected.time_complexity}</span>
                  )}
                  {selected.space_complexity && (
                    <span className="pill">Space {selected.space_complexity}</span>
                  )}
                </div>
              </div>
              <p>{selected.review_summary}</p>
              {selected.issues.length > 0 && (
                <div className="stack" style={{ marginBottom: '0.75rem' }}>
                  <strong>Detected Issues</strong>
                  {selected.issues.map((issue, idx) => (
                    <div key={idx} className="alert alert-info">
                      <strong>[{issue.severity.toUpperCase()}]</strong> {issue.message} —{' '}
                      {issue.suggestion}
                    </div>
                  ))}
                </div>
              )}
              {selected.refactored_code && (
                <div>
                  <strong>Refactored Solution</strong>
                  <pre className="code-block">
                    <code>{selected.refactored_code}</code>
                  </pre>
                </div>
              )}
            </section>
          )}
        </div>

        <div className="stack">
          <section className="card">
            <h2 style={{ margin: '0 0 0.75rem', fontSize: '1.05rem' }}>AI Challenge Generator</h2>
            <form onSubmit={handleGenerateExercise} className="stack">
              <div className="field">
                <label htmlFor="ex-topic">Topic</label>
                <input
                  id="ex-topic"
                  required
                  value={exTopic}
                  onChange={(e) => setExTopic(e.target.value)}
                  placeholder="e.g. LRU Cache or Rate Limiter"
                />
              </div>
              <div className="field">
                <label htmlFor="ex-diff">Difficulty</label>
                <select
                  id="ex-diff"
                  value={exDifficulty}
                  onChange={(e) => setExDifficulty(e.target.value as DifficultyLevel)}
                >
                  <option value="beginner">Beginner</option>
                  <option value="intermediate">Intermediate</option>
                  <option value="advanced">Advanced</option>
                </select>
              </div>
              <button type="submit" className="btn btn-primary" disabled={genEx}>
                <Sparkles size={15} /> {genEx ? 'Crafting...' : 'Generate Challenge'}
              </button>
            </form>

            {exercise && (
              <div style={{ marginTop: '1rem', borderTop: '1px solid var(--border-subtle)', paddingTop: '0.75rem' }}>
                <strong>{exercise.title}</strong>
                <p className="hint">{exercise.description}</p>
              </div>
            )}
          </section>

          <section className="card">
            <h2 style={{ margin: '0 0 0.75rem', fontSize: '1.05rem' }}>Past Submissions</h2>
            <div className="stack" style={{ gap: '0.45rem' }}>
              {submissions.length === 0 ? (
                <p className="hint">No code reviews recorded yet.</p>
              ) : (
                submissions.map((s) => (
                  <button
                    key={s.id}
                    type="button"
                    className={`btn ${selected?.id === s.id ? 'btn-primary' : ''}`}
                    style={{ justifyContent: 'space-between', width: '100%' }}
                    onClick={() => setSelected(s)}
                  >
                    <span>{s.title}</span>
                    <span>{s.score}/100</span>
                  </button>
                ))
              )}
            </div>
          </section>
        </div>
      </div>
    </>
  );
}

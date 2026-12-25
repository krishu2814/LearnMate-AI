import { useEffect, useState, type FormEvent } from 'react';
import { Download, Globe, Lock, Sparkles, Trash2 } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { api, ApiError } from '../lib/api';
import type { PortfolioEvidence, PortfolioItem, PortfolioSummary, ShowcaseType } from '../types/api';

export function PortfolioPage() {
  const { refreshUserStats } = useAuth();
  const [evidence, setEvidence] = useState<PortfolioEvidence | null>(null);
  const [items, setItems] = useState<PortfolioSummary[]>([]);
  const [selected, setSelected] = useState<PortfolioItem | null>(null);

  const [targetRole, setTargetRole] = useState('Senior Backend Python Engineer');
  const [showcaseType, setShowcaseType] = useState<ShowcaseType>('star_project');
  const [focusTopic, setFocusTopic] = useState('');
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadAll = async () => {
    try {
      const [ev, list] = await Promise.all([api.portfolio.evidence(), api.portfolio.list()]);
      setEvidence(ev);
      setItems(list);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load portfolio');
    }
  };

  useEffect(() => {
    void loadAll();
  }, []);

  const handleGenerate = async (e: FormEvent) => {
    e.preventDefault();
    setGenerating(true);
    setError(null);
    try {
      const created = await api.portfolio.generate({
        target_role: targetRole.trim(),
        showcase_type: showcaseType,
        focus_topic: focusTopic.trim() || undefined,
        is_public: false,
      });
      setSelected(created);
      await refreshUserStats();
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Showcase generation failed');
    } finally {
      setGenerating(false);
    }
  };

  const handleExport = async (id: string) => {
    const exp = await api.portfolio.exportMarkdown(id);
    const blob = new Blob([exp.markdown_content], { type: 'text/markdown' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = exp.filename || 'resume-showcase.md';
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <>
      <div className="page-header">
        <div>
          <h1 className="page-title">Career Portfolio & Resume Builder</h1>
          <p className="page-subtitle">
            Transform your verified lessons, code reviews, and mock interviews into ATS-ready resume bullets and STAR stories.
          </p>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {evidence && (
        <section className="grid-3">
          <div className="card">
            <div className="kicker">Completed Lessons</div>
            <strong style={{ fontSize: '1.35rem' }} className="tabular">
              {evidence.completed_lessons_count}
            </strong>
          </div>
          <div className="card">
            <div className="kicker">Code Reviews Passed</div>
            <strong style={{ fontSize: '1.35rem' }} className="tabular">
              {evidence.code_submissions_passed}
            </strong>
          </div>
          <div className="card">
            <div className="kicker">Deep Work Logged</div>
            <strong style={{ fontSize: '1.35rem' }} className="tabular">
              {evidence.deep_work_minutes} mins
            </strong>
          </div>
        </section>
      )}

      <div className="dashboard-grid">
        <section className="card">
          {selected ? (
            <div className="stack">
              <div className="card-header" style={{ marginBottom: 0 }}>
                <div>
                  <button
                    type="button"
                    className="btn btn-sm"
                    style={{ marginBottom: '0.5rem' }}
                    onClick={() => setSelected(null)}
                  >
                    All Showcases
                  </button>
                  <h2 style={{ margin: 0 }}>{selected.title}</h2>
                  <p className="hint" style={{ margin: '0.2rem 0 0' }}>
                    {selected.headline}
                  </p>
                </div>
                <div className="row">
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={() =>
                      void api.portfolio.togglePublic(selected.id, !selected.is_public).then(setSelected)
                    }
                  >
                    {selected.is_public ? <Globe size={14} /> : <Lock size={14} />}
                    <span>{selected.is_public ? 'Public' : 'Private'}</span>
                  </button>
                  <button type="button" className="btn btn-sm" onClick={() => void handleExport(selected.id)}>
                    <Download size={14} /> Export .md
                  </button>
                </div>
              </div>

              <p>{selected.summary}</p>

              {selected.resume_bullets.length > 0 && (
                <div>
                  <strong>ATS Resume Bullets</strong>
                  <ul>
                    {selected.resume_bullets.map((b, i) => (
                      <li key={i}>{b}</li>
                    ))}
                  </ul>
                </div>
              )}

              {selected.star_situation && (
                <div className="stack" style={{ background: 'var(--bg-canvas)', padding: '0.875rem', borderRadius: '10px' }}>
                  <strong>STAR Project Breakdown</strong>
                  <div>
                    <strong>Situation:</strong> {selected.star_situation}
                  </div>
                  <div>
                    <strong>Task:</strong> {selected.star_task}
                  </div>
                  <div>
                    <strong>Action:</strong> {selected.star_action}
                  </div>
                  <div>
                    <strong>Result:</strong> {selected.star_result}
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div className="stack">
              <h2 style={{ margin: 0 }}>Saved Showcases</h2>
              {items.length === 0 ? (
                <p className="hint">No showcases generated yet. Generate your first STAR portfolio on the right.</p>
              ) : (
                items.map((item) => (
                  <div
                    key={item.id}
                    className="row"
                    style={{
                      justifyContent: 'space-between',
                      padding: '0.75rem',
                      borderRadius: '10px',
                      border: '1px solid var(--border-subtle)',
                    }}
                  >
                    <button
                      type="button"
                      className="btn"
                      style={{ border: 'none', background: 'transparent', padding: 0, textAlign: 'left', flex: 1, justifyContent: 'flex-start' }}
                      onClick={() =>
                        void api.portfolio
                          .get(item.id)
                          .then(setSelected)
                          .catch((err) =>
                            setError(err instanceof ApiError ? err.message : 'Failed to load showcase'),
                          )
                      }
                    >
                      <div>
                        <div>{item.title}</div>
                        <span className="hint">{item.target_role}</span>
                      </div>
                    </button>
                    <button
                      type="button"
                      className="btn btn-danger btn-sm"
                      aria-label={`Delete showcase ${item.title}`}
                      onClick={() =>
                        void api.portfolio
                          .delete(item.id)
                          .then(loadAll)
                          .catch((err) =>
                            setError(err instanceof ApiError ? err.message : 'Failed to delete showcase'),
                          )
                      }
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                ))
              )}
            </div>
          )}
        </section>

        <section className="card">
          <h2 style={{ margin: '0 0 0.75rem', fontSize: '1.05rem' }}>Synthesize Showcase (+20 XP)</h2>
          <form onSubmit={handleGenerate} className="stack">
            <div className="field">
              <label htmlFor="pf-role">Target Role</label>
              <input
                id="pf-role"
                required
                value={targetRole}
                onChange={(e) => setTargetRole(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="pf-type">Format Preset</label>
              <select
                id="pf-type"
                value={showcaseType}
                onChange={(e) => setShowcaseType(e.target.value as ShowcaseType)}
              >
                <option value="star_project">STAR Project</option>
                <option value="resume_profile">Resume Profile</option>
                <option value="skill_matrix">Skill Matrix</option>
              </select>
            </div>
            <div className="field">
              <label htmlFor="pf-focus">Focus Topic (optional)</label>
              <input
                id="pf-focus"
                value={focusTopic}
                onChange={(e) => setFocusTopic(e.target.value)}
                placeholder="e.g. Distributed Asyncio Architecture"
              />
            </div>
            <button type="submit" className="btn btn-primary" disabled={generating}>
              <Sparkles size={15} /> {generating ? 'Synthesizing...' : 'Generate Showcase'}
            </button>
          </form>
        </section>
      </div>
    </>
  );
}

import { useEffect, useState, type FormEvent } from 'react';
import { Play, ShieldCheck } from 'lucide-react';
import { api, ApiError } from '../lib/api';
import type { AdminPlatformStats, Course, DifficultyLevel } from '../types/api';

export function AdminPage() {
  const [stats, setStats] = useState<AdminPlatformStats | null>(null);
  const [courses, setCourses] = useState<Course[]>([]);
  const [forbidden, setForbidden] = useState(false);

  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [subjectTag, setSubjectTag] = useState('');
  const [difficulty, setDifficulty] = useState<DifficultyLevel>('intermediate');
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadAdmin = async () => {
    try {
      const [s, c] = await Promise.all([api.admin.stats(), api.admin.listCourses()]);
      setStats(s);
      setCourses(c);
      setForbidden(false);
    } catch (err) {
      if (err instanceof ApiError && err.status === 403) {
        setForbidden(true);
      } else {
        setError(err instanceof ApiError ? err.message : 'Failed to load admin console');
      }
    }
  };

  useEffect(() => {
    void loadAdmin();
  }, []);

  const handleCreateCourse = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await api.admin.createCourse({
        title: title.trim(),
        description: description.trim(),
        subject_tag: subjectTag.trim(),
        difficulty,
        is_published: true,
      });
      setTitle('');
      setDescription('');
      setSubjectTag('');
      setStatusMsg('Course created and Redis catalog cache invalidated.');
      await loadAdmin();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not create course');
    }
  };

  const handleRunMaintenance = async () => {
    const res = await api.admin.runMaintenance();
    setStatusMsg(
      `Maintenance complete: ${res.srs_reminders_sent} SRS reminders, ${res.streak_alerts_sent} streak alerts, ${res.expired_tokens_pruned} tokens pruned.`,
    );
  };

  if (forbidden) {
    return (
      <section className="card">
        <div className="row" style={{ marginBottom: '0.5rem' }}>
          <ShieldCheck size={20} color="var(--amber-600)" />
          <h1 className="page-title" style={{ fontSize: '1.25rem' }}>
            Superuser Privileges Required
          </h1>
        </div>
        <p className="page-subtitle">
          Admin Studio (`/api/v1/admin/*`) is restricted to accounts with `is_superuser=True`. Sign in
          with a superuser account to author courses, manage quizzes/badges, or trigger platform
          maintenance workers.
        </p>
      </section>
    );
  }

  return (
    <>
      <div className="page-header">
        <div>
          <h1 className="page-title">Admin & Content Authoring Studio</h1>
          <p className="page-subtitle">
            Manage curriculum catalog, platform metrics, and background maintenance workers.
          </p>
        </div>
        <button type="button" className="btn btn-primary btn-sm" onClick={() => void handleRunMaintenance()}>
          <Play size={14} /> Run Maintenance Workers
        </button>
      </div>

      {statusMsg && <div className="alert alert-success">{statusMsg}</div>}
      {error && <div className="alert alert-error">{error}</div>}

      {stats && (
        <section className="grid-3">
          <div className="card">
            <div className="kicker">Users</div>
            <strong style={{ fontSize: '1.35rem' }} className="tabular">
              {stats.total_users} ({stats.active_users} active)
            </strong>
          </div>
          <div className="card">
            <div className="kicker">Catalog Content</div>
            <strong style={{ fontSize: '1.35rem' }} className="tabular">
              {stats.published_courses}/{stats.total_courses} courses · {stats.total_lessons} lessons
            </strong>
          </div>
          <div className="card">
            <div className="kicker">Engagement</div>
            <strong style={{ fontSize: '1.35rem' }} className="tabular">
              {stats.total_focus_minutes_logged} focus mins · {stats.total_discussion_threads} threads
            </strong>
          </div>
        </section>
      )}

      <div className="dashboard-grid">
        <section className="card">
          <h2 style={{ margin: '0 0 0.75rem' }}>All Courses</h2>
          <div className="stack">
            {courses.map((c) => (
              <div
                key={c.id}
                className="row"
                style={{
                  justifyContent: 'space-between',
                  padding: '0.75rem',
                  borderRadius: '10px',
                  border: '1px solid var(--border-subtle)',
                }}
              >
                <div>
                  <strong>{c.title}</strong>
                  <div className="hint">
                    {c.subject_tag} · {c.difficulty}
                  </div>
                </div>
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() =>
                    void api.admin.togglePublishCourse(c.id, !c.is_published).then(loadAdmin)
                  }
                >
                  {c.is_published ? 'Published (Unpublish)' : 'Draft (Publish)'}
                </button>
              </div>
            ))}
          </div>
        </section>

        <section className="card">
          <h2 style={{ margin: '0 0 0.75rem', fontSize: '1.05rem' }}>Create Catalog Course</h2>
          <form onSubmit={handleCreateCourse} className="stack">
            <div className="field">
              <label htmlFor="ac-title">Title</label>
              <input id="ac-title" required minLength={3} value={title} onChange={(e) => setTitle(e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="ac-tag">Subject Tag</label>
              <input
                id="ac-tag"
                required
                minLength={2}
                value={subjectTag}
                onChange={(e) => setSubjectTag(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="ac-diff">Difficulty</label>
              <select
                id="ac-diff"
                value={difficulty}
                onChange={(e) => setDifficulty(e.target.value as DifficultyLevel)}
              >
                <option value="beginner">Beginner</option>
                <option value="intermediate">Intermediate</option>
                <option value="advanced">Advanced</option>
              </select>
            </div>
            <div className="field">
              <label htmlFor="ac-desc">Description</label>
              <textarea
                id="ac-desc"
                required
                minLength={10}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
              />
            </div>
            <button type="submit" className="btn btn-primary">
              Publish Course
            </button>
          </form>
        </section>
      </div>
    </>
  );
}

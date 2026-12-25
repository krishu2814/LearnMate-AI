import { useEffect, useState, type FormEvent } from 'react';
import { CheckCircle, MessageSquare, Plus, ThumbsUp } from 'lucide-react';
import { ModalDialog } from '../components/ModalDialog';
import { useAuth } from '../context/AuthContext';
import { api, ApiError } from '../lib/api';
import type { DiscussionThreadDetail, DiscussionThreadSummary } from '../types/api';

export function DiscussionsPage() {
  const { user, refreshUserStats } = useAuth();
  const [threads, setThreads] = useState<DiscussionThreadSummary[]>([]);
  const [selected, setSelected] = useState<DiscussionThreadDetail | null>(null);
  const [search, setSearch] = useState('');
  const [replyBody, setReplyBody] = useState('');
  const [askOpen, setAskOpen] = useState(false);
  const [newTitle, setNewTitle] = useState('');
  const [newTopic, setNewTopic] = useState('');
  const [newBody, setNewBody] = useState('');
  const [aiFirst, setAiFirst] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadThreads = async (q = '') => {
    try {
      setThreads(await api.discussions.list({ search: q || undefined }));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load discussions');
    }
  };

  useEffect(() => {
    void loadThreads();
  }, []);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const created = await api.discussions.create({
        title: newTitle.trim(),
        body: newBody.trim(),
        topic: newTopic.trim(),
        tags: [newTopic.trim().toLowerCase()],
        request_ai_first_responder: aiFirst,
      });
      setAskOpen(false);
      setNewTitle('');
      setNewTopic('');
      setNewBody('');
      setSelected(created);
      await refreshUserStats();
      await loadThreads(search);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to create thread');
    }
  };

  const handleReply = async (e: FormEvent) => {
    e.preventDefault();
    if (!selected || !replyBody.trim()) return;
    setError(null);
    try {
      await api.discussions.addReply(selected.id, { body: replyBody.trim() });
      setReplyBody('');
      setSelected(await api.discussions.get(selected.id));
      await refreshUserStats();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not post reply');
    }
  };

  return (
    <>
      <div className="page-header">
        <div>
          <h1 className="page-title">Community Q&A Forum</h1>
          <p className="page-subtitle">
            Ask technical questions, share peer solutions, and get immediate guidance from our AI Teaching Assistant.
          </p>
        </div>
        <button type="button" className="btn btn-primary" onClick={() => setAskOpen(true)}>
          <Plus size={15} /> Ask Question
        </button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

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
                    Back to Feed
                  </button>
                  <h2 style={{ margin: 0 }}>{selected.title}</h2>
                  <span className="hint">
                    {selected.topic} · {selected.status} · by {selected.author_name || 'Learner'}
                  </span>
                </div>
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() =>
                    void api.discussions
                      .toggleThreadUpvote(selected.id)
                      .then(() => api.discussions.get(selected.id))
                      .then(setSelected)
                  }
                >
                  <ThumbsUp size={14} /> {selected.upvotes_count}
                </button>
              </div>

              <p style={{ whiteSpace: 'pre-wrap' }}>{selected.body}</p>

              <div className="stack">
                <strong>Replies ({selected.replies.length})</strong>
                {selected.replies.map((r) => (
                  <div
                    key={r.id}
                    style={{
                      padding: '0.875rem',
                      borderRadius: '10px',
                      background: r.is_ai_generated ? 'var(--indigo-50)' : 'var(--bg-canvas)',
                      border: r.is_accepted ? '1.5px solid var(--emerald-600)' : '1px solid var(--border-subtle)',
                    }}
                  >
                    <div className="row" style={{ justifyContent: 'space-between', marginBottom: '0.35rem' }}>
                      <span className="kicker">
                        {r.is_ai_generated ? 'AI Teaching Assistant' : r.author_name || 'Peer'}
                      </span>
                      <div className="row">
                        {r.is_accepted && (
                          <span className="pill pill-emerald">
                            <CheckCircle size={12} /> Accepted
                          </span>
                        )}
                        {user?.id === selected.user_id &&
                          !r.is_accepted &&
                          selected.status !== 'closed' && (
                            <button
                              type="button"
                              className="btn btn-sm"
                              onClick={() =>
                                void api.discussions
                                  .acceptReply(selected.id, r.id)
                                  .then(setSelected)
                                  .catch((err) =>
                                    setError(err instanceof ApiError ? err.message : 'Failed to accept reply'),
                                  )
                              }
                            >
                              Accept
                            </button>
                          )}
                        <button
                          type="button"
                          className="btn btn-sm"
                          onClick={() =>
                            void api.discussions
                              .toggleReplyUpvote(r.id)
                              .then(() => api.discussions.get(selected.id))
                              .then(setSelected)
                          }
                        >
                          <ThumbsUp size={13} /> {r.upvotes_count}
                        </button>
                      </div>
                    </div>
                    <p style={{ margin: 0, whiteSpace: 'pre-wrap' }}>{r.body}</p>
                    {r.code_snippet && (
                      <pre className="code-block">
                        <code>{r.code_snippet}</code>
                      </pre>
                    )}
                  </div>
                ))}
              </div>

              <form onSubmit={handleReply} className="stack">
                <label htmlFor="reply-box" className="visually-hidden">
                  Add a reply
                </label>
                <textarea
                  id="reply-box"
                  required
                  minLength={3}
                  value={replyBody}
                  onChange={(e) => setReplyBody(e.target.value)}
                  placeholder="Write a helpful peer explanation (+15 XP)..."
                />
                <button type="submit" className="btn btn-primary">
                  Post Reply
                </button>
              </form>
            </div>
          ) : (
            <div className="stack">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void loadThreads(search);
                }}
                className="row"
              >
                <input
                  type="search"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search Q&A discussions..."
                  style={{ flex: 1 }}
                />
                <button type="submit" className="btn">
                  Search
                </button>
              </form>

              {threads.length === 0 ? (
                <p className="hint">No threads yet. Ask the first question!</p>
              ) : (
                threads.map((t) => (
                  <button
                    key={t.id}
                    type="button"
                    className="btn"
                    style={{
                      justifyContent: 'space-between',
                      width: '100%',
                      padding: '0.85rem',
                      textAlign: 'left',
                    }}
                    onClick={() =>
                      void api.discussions
                        .get(t.id)
                        .then(setSelected)
                        .catch((err) =>
                          setError(err instanceof ApiError ? err.message : 'Failed to open thread'),
                        )
                    }
                  >
                    <div>
                      <div>{t.title}</div>
                      <span className="hint">
                        {t.topic} · {t.reply_count} replies · {t.status}
                      </span>
                    </div>
                    <span className="pill">
                      <ThumbsUp size={12} /> {t.upvotes_count}
                    </span>
                  </button>
                ))
              )}
            </div>
          )}
        </section>

        <section className="card">
          <div className="row">
            <MessageSquare size={18} color="var(--indigo-600)" />
            <h2 style={{ margin: 0, fontSize: '1.05rem' }}>AI First-Responder</h2>
          </div>
          <p className="hint">
            Enable AI First-Responder when posting a question to receive an immediate Teaching
            Assistant answer grounded in best practices, while peers can follow up and earn +25 XP
            for accepted solutions.
          </p>
        </section>
      </div>

      <ModalDialog open={askOpen} onClose={() => setAskOpen(false)} title="Ask Community Question">
        <form onSubmit={handleCreate} className="stack">
          <div className="field">
            <label htmlFor="q-title">Question Title</label>
            <input
              id="q-title"
              required
              minLength={5}
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="q-topic">Topic</label>
            <input
              id="q-topic"
              required
              minLength={2}
              value={newTopic}
              onChange={(e) => setNewTopic(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="q-body">Details</label>
            <textarea
              id="q-body"
              required
              minLength={10}
              value={newBody}
              onChange={(e) => setNewBody(e.target.value)}
            />
          </div>
          <label style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <input
              type="checkbox"
              checked={aiFirst}
              onChange={(e) => setAiFirst(e.target.checked)}
              style={{ width: 'auto', minHeight: 'auto' }}
            />
            <span>Request instant AI Teaching Assistant answer</span>
          </label>
          <div className="row" style={{ justifyContent: 'flex-end' }}>
            <button type="button" className="btn" onClick={() => setAskOpen(false)}>
              Cancel
            </button>
            <button type="submit" className="btn btn-primary">
              Publish Question
            </button>
          </div>
        </form>
      </ModalDialog>
    </>
  );
}

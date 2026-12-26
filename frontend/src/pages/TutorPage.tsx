import { useEffect, useState, type ChangeEvent, type FormEvent, type KeyboardEvent } from 'react';
import { Activity, BookOpenCheck, Bot, FileUp, RotateCcw, Send, Trash2 } from 'lucide-react';
import { MarkdownView } from '../components/MarkdownView';
import { api, ApiError } from '../lib/api';
import type {
  AITelemetrySummary,
  AITutorChatMessage,
  RAGDocumentSummary,
  RAGQueryResponse,
} from '../types/api';

interface ChatItem extends AITutorChatMessage {
  socraticQuestion?: string | null;
  suggestedTopics?: string[];
  metaTag?: string;
}

export function TutorPage() {
  const [mode, setMode] = useState<'chat' | 'rag'>('chat');
  const [messages, setMessages] = useState<ChatItem[]>([
    {
      role: 'assistant',
      content:
        "Hello! I'm your Socratic AI Tutor. Ask about any concept, code snippet, or engineering problem—I'll help you build real intuition step by step.",
      suggestedTopics: [
        'Asynchronous Programming',
        'System Design & Scaling',
        'Data Structures & Algorithms',
      ],
    },
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [telemetry, setTelemetry] = useState<AITelemetrySummary | null>(null);

  // Hybrid RAG Study Docs state
  const [docs, setDocs] = useState<RAGDocumentSummary[]>([]);
  const [docTitle, setDocTitle] = useState('');
  const [docContent, setDocContent] = useState('');
  const [ragQuery, setRagQuery] = useState('');
  const [ragAnswer, setRagAnswer] = useState<RAGQueryResponse | null>(null);
  const [ragLoading, setRagLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadTelemetry = async () => {
    try {
      setTelemetry(await api.ai.telemetry());
    } catch {
      // Non-fatal
    }
  };

  const loadDocs = async () => {
    try {
      setDocs(await api.rag.listDocuments());
    } catch {
      // Non-fatal
    }
  };

  useEffect(() => {
    void loadTelemetry();
    void loadDocs();
  }, []);

  const sendMessage = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || loading) return;
    setError(null);
    setInput('');

    const historyPayload: AITutorChatMessage[] = messages
      .slice(-8)
      .map((m) => ({ role: m.role, content: m.content }));

    const nextMessages: ChatItem[] = [
      ...messages,
      { role: 'user', content: trimmed },
      { role: 'assistant', content: '' },
    ];
    const assistantIndex = nextMessages.length - 1;
    setMessages(nextMessages);
    setLoading(true);

    try {
      await api.ai.tutorChatStream(
        { message: trimmed, history: historyPayload },
        {
          onDelta: (token) => {
            setMessages((prev) =>
              prev.map((m, idx) => (idx === assistantIndex ? { ...m, content: m.content + token } : m)),
            );
          },
          onDone: (done) => {
            setMessages((prev) =>
              prev.map((m, idx) =>
                idx === assistantIndex
                  ? {
                      ...m,
                      content: done.reply,
                      socraticQuestion: done.socratic_question,
                      suggestedTopics: done.suggested_topics,
                      metaTag: `${done.cache_hit ? 'Semantic Cache Hit' : 'Live Stream'} · TTFT ${Math.round(done.ttft_ms)} ms`,
                    }
                  : m,
              ),
            );
          },
        },
      );
      void loadTelemetry();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Tutor request failed');
      setMessages((prev) => prev.filter((_, idx) => idx !== assistantIndex));
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    void sendMessage(input);
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      void sendMessage(input);
    }
  };

  const handleIngestText = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setRagLoading(true);
    try {
      await api.rag.ingestText({
        title: docTitle.trim(),
        content: docContent.trim(),
        source_type: 'markdown',
      });
      setDocTitle('');
      setDocContent('');
      await loadDocs();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not index study document');
    } finally {
      setRagLoading(false);
    }
  };

  const handleFileUpload = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError(null);
    setRagLoading(true);
    try {
      await api.rag.uploadFile(file);
      await loadDocs();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'File upload failed');
    } finally {
      setRagLoading(false);
      e.target.value = '';
    }
  };

  const handleRagQuery = async (e: FormEvent) => {
    e.preventDefault();
    if (!ragQuery.trim()) return;
    setError(null);
    setRagLoading(true);
    try {
      setRagAnswer(await api.rag.query(ragQuery.trim(), 4));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Knowledge search failed');
    } finally {
      setRagLoading(false);
    }
  };

  return (
    <>
      <div className="page-header">
        <div>
          <h1 className="page-title">Socratic AI Tutor & Study Docs</h1>
          <p className="page-subtitle">
            Streaming engineering mentorship paired with citation-grounded Hybrid RAG over your notes.
          </p>
        </div>
        <div className="row">
          {telemetry && telemetry.total_requests > 0 && (
            <span className="pill pill-indigo tabular">
              <Activity size={13} /> p50 TTFT {telemetry.p50_ttft_ms} ms · Cache{' '}
              {telemetry.cache_hit_rate_pct}%
            </span>
          )}
          <button
            type="button"
            className={`btn btn-sm ${mode === 'chat' ? 'btn-primary' : ''}`}
            onClick={() => setMode('chat')}
          >
            Socratic Chat
          </button>
          <button
            type="button"
            className={`btn btn-sm ${mode === 'rag' ? 'btn-primary' : ''}`}
            onClick={() => setMode('rag')}
          >
            <BookOpenCheck size={14} /> Study Docs ({docs.length})
          </button>
          {mode === 'chat' && (
            <button
              type="button"
              className="btn btn-sm"
              disabled={loading}
              onClick={() =>
                setMessages([
                  {
                    role: 'assistant',
                    content: 'Conversation cleared. What concept would you like to explore?',
                  },
                ])
              }
            >
              <RotateCcw size={14} /> Reset
            </button>
          )}
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {mode === 'chat' ? (
        <section className="card" style={{ display: 'flex', flexDirection: 'column', minHeight: '65vh' }}>
          <div className="stack" style={{ flex: 1, overflowY: 'auto', marginBottom: '1rem' }}>
            {messages.map((m, idx) => (
              <div
                key={idx}
                style={{
                  alignSelf: m.role === 'user' ? 'flex-end' : 'flex-start',
                  maxWidth: '82%',
                  padding: '0.875rem 1rem',
                  borderRadius: '12px',
                  background: m.role === 'user' ? 'var(--indigo-600)' : 'var(--bg-canvas)',
                  color: m.role === 'user' ? '#fff' : 'var(--text-primary)',
                  border: m.role === 'user' ? 'none' : '1px solid var(--border-subtle)',
                }}
              >
                {m.role === 'assistant' && (
                  <div className="row" style={{ justifyContent: 'space-between', marginBottom: '0.35rem' }}>
                    <span className="row" style={{ color: 'var(--indigo-600)' }}>
                      <Bot size={15} />
                      <strong style={{ fontSize: '0.82rem' }}>Socratic Mentor</strong>
                    </span>
                    {m.metaTag && <span className="hint tabular">{m.metaTag}</span>}
                  </div>
                )}

                {m.role === 'user' ? (
                  <div style={{ whiteSpace: 'pre-wrap' }}>{m.content}</div>
                ) : (
                  <MarkdownView content={m.content || '...'} />
                )}

                {m.socraticQuestion && (
                  <div
                    style={{
                      marginTop: '0.65rem',
                      padding: '0.6rem 0.75rem',
                      borderRadius: '8px',
                      background: 'var(--indigo-50)',
                      color: 'var(--indigo-700)',
                      fontSize: '0.88rem',
                    }}
                  >
                    <strong>Check your understanding:</strong> {m.socraticQuestion}
                  </div>
                )}

                {m.suggestedTopics && m.suggestedTopics.length > 0 && (
                  <div className="row" style={{ marginTop: '0.6rem' }}>
                    {m.suggestedTopics.map((topic) => (
                      <button
                        key={topic}
                        type="button"
                        className="btn btn-sm"
                        disabled={loading}
                        onClick={() => void sendMessage(`Explain ${topic}`)}
                      >
                        {topic}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>

          <form onSubmit={handleSubmit} className="row" style={{ alignItems: 'flex-end' }}>
            <div style={{ flex: 1 }}>
              <label htmlFor="tutor-msg" className="visually-hidden">
                Message Socratic Tutor
              </label>
              <textarea
                id="tutor-msg"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="Ask a question (Enter to send, Shift+Enter for new line)..."
                style={{ minHeight: '64px' }}
              />
            </div>
            <button type="submit" className="btn btn-primary" disabled={loading}>
              <Send size={15} /> {loading ? 'Streaming...' : 'Send'}
            </button>
          </form>
        </section>
      ) : (
        <div className="dashboard-grid">
          <div className="stack">
            <section className="card">
              <h2 style={{ margin: '0 0 0.75rem', fontSize: '1.1rem' }}>
                Ask Your Study Documents (Hybrid BM25 + Vector RRF)
              </h2>
              <form onSubmit={handleRagQuery} className="row">
                <input
                  required
                  minLength={2}
                  value={ragQuery}
                  onChange={(e) => setRagQuery(e.target.value)}
                  placeholder="Query uploaded lecture notes or Markdown docs..."
                  style={{ flex: 1 }}
                />
                <button type="submit" className="btn btn-primary" disabled={ragLoading}>
                  {ragLoading ? 'Searching...' : 'Ask Docs'}
                </button>
              </form>

              {ragAnswer && (
                <div className="stack" style={{ marginTop: '1rem' }}>
                  <div className="alert alert-info">
                    <div className="row" style={{ justifyContent: 'space-between', marginBottom: '0.35rem' }}>
                      <strong>Grounded Answer</strong>
                      <span className="pill pill-emerald tabular">
                        Faithfulness {Math.round(ragAnswer.faithfulness_score * 100)}%
                      </span>
                    </div>
                    <p style={{ margin: 0 }}>{ragAnswer.answer}</p>
                  </div>

                  {ragAnswer.citations.map((c) => (
                    <div
                      key={c.chunk_id}
                      style={{
                        padding: '0.75rem',
                        borderRadius: '8px',
                        border: '1px solid var(--border-subtle)',
                      }}
                    >
                      <div className="row" style={{ justifyContent: 'space-between', marginBottom: '0.25rem' }}>
                        <strong>
                          [{c.citation_index}] {c.document_title} (Chunk {c.chunk_index})
                        </strong>
                        <span className="hint tabular">
                          RRF {c.rrf_score} · BM25 {c.bm25_score} · Vec {c.vector_score}
                        </span>
                      </div>
                      <p className="hint" style={{ margin: 0 }}>
                        {c.excerpt}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </section>

            <section className="card">
              <h2 style={{ margin: '0 0 0.75rem', fontSize: '1.05rem' }}>Indexed Documents</h2>
              <div className="stack" style={{ gap: '0.5rem' }}>
                {docs.length === 0 ? (
                  <p className="hint">No study documents indexed yet. Upload a `.md` / `.txt` file or paste notes.</p>
                ) : (
                  docs.map((d) => (
                    <div
                      key={d.document_id}
                      className="row"
                      style={{
                        justifyContent: 'space-between',
                        padding: '0.65rem',
                        borderRadius: '8px',
                        border: '1px solid var(--border-subtle)',
                      }}
                    >
                      <div>
                        <strong>{d.title}</strong>
                        <div className="hint">
                          {d.source_type} · {d.chunk_count} chunk(s)
                        </div>
                      </div>
                      <button
                        type="button"
                        className="btn btn-danger btn-sm"
                        aria-label={`Delete ${d.title}`}
                        onClick={() =>
                          void api.rag
                            .deleteDocument(d.document_id)
                            .then(loadDocs)
                            .catch((err) =>
                              setError(err instanceof ApiError ? err.message : 'Delete failed'),
                            )
                        }
                      >
                        <Trash2 size={14} />
                      </button>
                    </div>
                  ))
                )}
              </div>
            </section>
          </div>

          <section className="card">
            <h2 style={{ margin: '0 0 0.75rem', fontSize: '1.05rem' }}>Index Study Material</h2>
            <div className="field" style={{ marginBottom: '0.85rem' }}>
              <label htmlFor="rag-file">Upload Markdown / Text File</label>
              <label className="btn btn-sm" style={{ cursor: 'pointer', width: 'fit-content' }}>
                <FileUp size={14} /> Choose `.md` or `.txt`
                <input
                  id="rag-file"
                  type="file"
                  accept=".md,.txt,text/markdown,text/plain"
                  className="visually-hidden"
                  onChange={(e) => void handleFileUpload(e)}
                />
              </label>
            </div>

            <form onSubmit={handleIngestText} className="stack">
              <div className="field">
                <label htmlFor="rag-title">Document Title</label>
                <input
                  id="rag-title"
                  required
                  minLength={2}
                  value={docTitle}
                  onChange={(e) => setDocTitle(e.target.value)}
                  placeholder="e.g. Distributed Consensus Notes"
                />
              </div>
              <div className="field">
                <label htmlFor="rag-body">Content</label>
                <textarea
                  id="rag-body"
                  required
                  minLength={20}
                  value={docContent}
                  onChange={(e) => setDocContent(e.target.value)}
                  placeholder="Paste lecture notes, design docs, or study summaries..."
                />
              </div>
              <button type="submit" className="btn btn-primary" disabled={ragLoading}>
                {ragLoading ? 'Indexing...' : 'Index Study Note'}
              </button>
            </form>
          </section>
        </div>
      )}
    </>
  );
}

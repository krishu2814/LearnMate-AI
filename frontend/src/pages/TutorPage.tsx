import { useEffect, useState, type FormEvent, type KeyboardEvent } from 'react';
import { Activity, Bot, RotateCcw, Send } from 'lucide-react';
import { MarkdownView } from '../components/MarkdownView';
import { api, ApiError } from '../lib/api';
import type { AITelemetrySummary, AITutorChatMessage } from '../types/api';

interface ChatItem extends AITutorChatMessage {
  socraticQuestion?: string | null;
  suggestedTopics?: string[];
  metaTag?: string;
}

export function TutorPage() {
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
  const [error, setError] = useState<string | null>(null);

  const loadTelemetry = async () => {
    try {
      setTelemetry(await api.ai.telemetry());
    } catch {
      // Non-fatal
    }
  };

  useEffect(() => {
    void loadTelemetry();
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

  return (
    <>
      <div className="page-header">
        <div>
          <h1 className="page-title">Socratic AI Tutor</h1>
          <p className="page-subtitle">
            Streaming engineering mentorship with semantic response caching and live TTFT telemetry.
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
            className="btn btn-sm"
            onClick={() =>
              setMessages([
                {
                  role: 'assistant',
                  content: 'Conversation cleared. What concept would you like to explore?',
                },
              ])
            }
          >
            <RotateCcw size={14} /> Reset Chat
          </button>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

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
    </>
  );
}

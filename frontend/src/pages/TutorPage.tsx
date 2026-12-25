import { useState, type FormEvent, type KeyboardEvent } from 'react';
import { Bot, RotateCcw, Send } from 'lucide-react';
import { MarkdownView } from '../components/MarkdownView';
import { api, ApiError } from '../lib/api';
import type { AITutorChatMessage } from '../types/api';

interface ChatItem extends AITutorChatMessage {
  socraticQuestion?: string | null;
  suggestedTopics?: string[];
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
  const [error, setError] = useState<string | null>(null);

  const sendMessage = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || loading) return;
    setError(null);
    setInput('');

    const nextMessages: ChatItem[] = [...messages, { role: 'user', content: trimmed }];
    setMessages(nextMessages);
    setLoading(true);

    try {
      const historyPayload: AITutorChatMessage[] = nextMessages
        .slice(-8)
        .map((m) => ({ role: m.role, content: m.content }));
      const res = await api.ai.tutorChat({
        message: trimmed,
        history: historyPayload,
      });
      setMessages([
        ...nextMessages,
        {
          role: 'assistant',
          content: res.reply,
          socraticQuestion: res.socratic_question,
          suggestedTopics: res.suggested_topics,
        },
      ]);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Tutor request failed');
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
            Interactive engineering mentorship that guides reasoning and verifies comprehension.
          </p>
        </div>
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
                <div className="row" style={{ marginBottom: '0.35rem', color: 'var(--indigo-600)' }}>
                  <Bot size={15} />
                  <strong style={{ fontSize: '0.82rem' }}>Socratic Mentor</strong>
                </div>
              )}

              {m.role === 'user' ? (
                <div style={{ whiteSpace: 'pre-wrap' }}>{m.content}</div>
              ) : (
                <MarkdownView content={m.content} />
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
            <Send size={15} /> {loading ? 'Thinking...' : 'Send'}
          </button>
        </form>
      </section>
    </>
  );
}

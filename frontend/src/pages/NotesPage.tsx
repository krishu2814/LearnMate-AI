import { useEffect, useState, type FormEvent } from 'react';
import { Download, Pin, Plus, Sparkles, Trash2 } from 'lucide-react';
import { MarkdownView } from '../components/MarkdownView';
import { ModalDialog } from '../components/ModalDialog';
import { api, ApiError } from '../lib/api';
import type { NoteFormatType, StudyNote, StudyNoteSummary } from '../types/api';

export function NotesPage() {
  const [notes, setNotes] = useState<StudyNoteSummary[]>([]);
  const [selected, setSelected] = useState<StudyNote | null>(null);
  const [search, setSearch] = useState('');
  const [aiTopic, setAiTopic] = useState('');
  const [formatType, setFormatType] = useState<NoteFormatType>('cheat_sheet');
  const [synthesizing, setSynthesizing] = useState(false);

  const [createOpen, setCreateOpen] = useState(false);
  const [manualTitle, setManualTitle] = useState('');
  const [manualContent, setManualContent] = useState('');
  const [error, setError] = useState<string | null>(null);

  const loadNotes = async (q = '') => {
    try {
      setNotes(await api.notes.list({ search: q || undefined }));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load study notes');
    }
  };

  useEffect(() => {
    void loadNotes();
  }, []);

  const handleSynthesize = async (e: FormEvent) => {
    e.preventDefault();
    if (!aiTopic.trim()) return;
    setSynthesizing(true);
    setError(null);
    try {
      const note = await api.notes.synthesize({ topic: aiTopic.trim(), format_type: formatType });
      setSelected(note);
      setAiTopic('');
      await loadNotes(search);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Synthesis failed');
    } finally {
      setSynthesizing(false);
    }
  };

  const handleCreateManual = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const note = await api.notes.create({
        title: manualTitle.trim(),
        content: manualContent.trim(),
      });
      setCreateOpen(false);
      setManualTitle('');
      setManualContent('');
      setSelected(note);
      await loadNotes(search);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not save study note');
    }
  };

  const handleExport = async (noteId: string) => {
    const exp = await api.notes.exportMarkdown(noteId);
    const blob = new Blob([exp.markdown_content], { type: 'text/markdown' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${exp.title.toLowerCase().replace(/[^a-z0-9]+/g, '-')}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <>
      <div className="page-header">
        <div>
          <h1 className="page-title">Study Notes & Cheat Sheets</h1>
          <p className="page-subtitle">
            Turn any topic into structured study guides and quick-reference cheat sheets you can pin or download.
          </p>
        </div>
        <button type="button" className="btn btn-primary" onClick={() => setCreateOpen(true)}>
          <Plus size={15} /> New Note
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
                    All Notes
                  </button>
                  <h2 style={{ margin: 0 }}>{selected.title}</h2>
                </div>
                <div className="row">
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={() =>
                      void api.notes.togglePin(selected.id, !selected.is_pinned).then((n) => {
                        setSelected(n);
                        void loadNotes(search);
                      })
                    }
                  >
                    <Pin size={14} /> {selected.is_pinned ? 'Unpin' : 'Pin'}
                  </button>
                  <button type="button" className="btn btn-sm" onClick={() => void handleExport(selected.id)}>
                    <Download size={14} /> Export .md
                  </button>
                </div>
              </div>
              <MarkdownView content={selected.content} />
              {selected.cheat_sheet && (
                <div style={{ borderTop: '1px solid var(--border-subtle)', paddingTop: '0.75rem' }}>
                  <strong>Quick Cheat Sheet</strong>
                  <MarkdownView content={selected.cheat_sheet} />
                </div>
              )}
            </div>
          ) : (
            <div className="stack">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void loadNotes(search);
                }}
                className="row"
              >
                <input
                  type="search"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search saved study notes..."
                  style={{ flex: 1 }}
                />
                <button type="submit" className="btn">
                  Search
                </button>
              </form>

              {notes.length === 0 ? (
                <p className="hint">No study notes yet. Create your first revision guide using the AI Synthesizer on the right.</p>
              ) : (
                notes.map((n) => (
                  <div
                    key={n.id}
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
                        void api.notes
                          .get(n.id)
                          .then(setSelected)
                          .catch((err) =>
                            setError(err instanceof ApiError ? err.message : 'Failed to load note'),
                          )
                      }
                    >
                      {n.is_pinned && <Pin size={14} color="var(--indigo-600)" />}
                      <span>{n.title}</span>
                    </button>
                    <button
                      type="button"
                      className="btn btn-danger btn-sm"
                      aria-label={`Delete note ${n.title}`}
                      onClick={() =>
                        void api.notes
                          .delete(n.id)
                          .then(() => loadNotes(search))
                          .catch((err) =>
                            setError(err instanceof ApiError ? err.message : 'Failed to delete note'),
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
          <h2 style={{ margin: '0 0 0.75rem', fontSize: '1.05rem' }}>AI Cheat Sheet Synthesizer</h2>
          <form onSubmit={handleSynthesize} className="stack">
            <div className="field">
              <label htmlFor="note-topic">Topic</label>
              <input
                id="note-topic"
                required
                minLength={2}
                value={aiTopic}
                onChange={(e) => setAiTopic(e.target.value)}
                placeholder="e.g. PostgreSQL Indexes & Query Plans"
              />
            </div>
            <div className="field">
              <label htmlFor="note-fmt">Format</label>
              <select
                id="note-fmt"
                value={formatType}
                onChange={(e) => setFormatType(e.target.value as NoteFormatType)}
              >
                <option value="cheat_sheet">Cheat Sheet</option>
                <option value="comprehensive_guide">Comprehensive Guide</option>
                <option value="quick_summary">Quick Summary</option>
                <option value="interview_prep">Interview Prep</option>
              </select>
            </div>
            <button type="submit" className="btn btn-primary" disabled={synthesizing}>
              <Sparkles size={15} /> {synthesizing ? 'Synthesizing...' : 'Generate Note'}
            </button>
          </form>
        </section>
      </div>

      <ModalDialog open={createOpen} onClose={() => setCreateOpen(false)} title="Create Study Note">
        <form onSubmit={handleCreateManual} className="stack">
          <div className="field">
            <label htmlFor="mn-title">Title</label>
            <input
              id="mn-title"
              required
              minLength={2}
              value={manualTitle}
              onChange={(e) => setManualTitle(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="mn-body">Markdown Content</label>
            <textarea
              id="mn-body"
              required
              minLength={5}
              value={manualContent}
              onChange={(e) => setManualContent(e.target.value)}
            />
          </div>
          <div className="row" style={{ justifyContent: 'flex-end' }}>
            <button type="button" className="btn" onClick={() => setCreateOpen(false)}>
              Cancel
            </button>
            <button type="submit" className="btn btn-primary">
              Save Note
            </button>
          </div>
        </form>
      </ModalDialog>
    </>
  );
}

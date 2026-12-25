import { useEffect, useState, type FormEvent } from 'react';
import { Eye, Layers, Plus, RotateCw, Sparkles, Trash2 } from 'lucide-react';
import { ModalDialog } from '../components/ModalDialog';
import { useAuth } from '../context/AuthContext';
import { api, ApiError } from '../lib/api';
import type {
  DifficultyLevel,
  FlashcardDeck,
  FlashcardDeckDetail,
  ReviewQueueResponse,
  ReviewResultResponse,
} from '../types/api';

export function FlashcardsPage() {
  const { refreshUserStats } = useAuth();
  const [tab, setTab] = useState<'decks' | 'srs'>('decks');
  const [decks, setDecks] = useState<FlashcardDeck[]>([]);
  const [activeDeck, setActiveDeck] = useState<FlashcardDeckDetail | null>(null);
  const [cardIndex, setCardIndex] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const [reviews, setReviews] = useState<{ card_id: string; rating: 1 | 2 | 3 | 4 }[]>([]);
  const [studySummary, setStudySummary] = useState<string | null>(null);

  // AI deck generator
  const [aiTopic, setAiTopic] = useState('');
  const [numCards, setNumCards] = useState(5);
  const [difficulty, setDifficulty] = useState<DifficultyLevel>('intermediate');
  const [generating, setGenerating] = useState(false);

  // Manual creation modal
  const [createOpen, setCreateOpen] = useState(false);
  const [manualTitle, setManualTitle] = useState('');
  const [manualTopic, setManualTopic] = useState('');
  const [manualFront, setManualFront] = useState('');
  const [manualBack, setManualBack] = useState('');

  // SRS queue
  const [srsQueue, setSrsQueue] = useState<ReviewQueueResponse | null>(null);
  const [srsAnswer, setSrsAnswer] = useState('');
  const [srsResult, setSrsResult] = useState<ReviewResultResponse | null>(null);

  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    try {
      const [d, q] = await Promise.all([api.flashcards.listDecks(), api.srs.queue()]);
      setDecks(d);
      setSrsQueue(q);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load flashcards');
    }
  };

  useEffect(() => {
    void loadData();
  }, []);

  const handleGenerateDeck = async (e: FormEvent) => {
    e.preventDefault();
    if (!aiTopic.trim()) return;
    setGenerating(true);
    setError(null);
    try {
      const deck = await api.flashcards.generateDeck({
        topic: aiTopic.trim(),
        num_cards: numCards,
        difficulty,
      });
      setAiTopic('');
      setActiveDeck(deck);
      setCardIndex(0);
      setFlipped(false);
      setReviews([]);
      setStudySummary(null);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Deck generation failed');
    } finally {
      setGenerating(false);
    }
  };

  const handleCreateManual = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const deck = await api.flashcards.createDeck({
        title: manualTitle.trim(),
        topic: manualTopic.trim(),
        cards: [{ front: manualFront.trim(), back: manualBack.trim() }],
      });
      setCreateOpen(false);
      setManualTitle('');
      setManualTopic('');
      setManualFront('');
      setManualBack('');
      setActiveDeck(deck);
      setCardIndex(0);
      setFlipped(false);
      setReviews([]);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not create deck');
    }
  };

  const openDeck = async (deckId: string) => {
    setError(null);
    setStudySummary(null);
    const detail = await api.flashcards.getDeck(deckId);
    setActiveDeck(detail);
    setCardIndex(0);
    setFlipped(false);
    setReviews([]);
  };

  const handleRateCard = async (rating: 1 | 2 | 3 | 4) => {
    if (!activeDeck) return;
    const card = activeDeck.cards[cardIndex];
    if (!card) return;
    const nextReviews = [...reviews, { card_id: card.id, rating }];
    setReviews(nextReviews);

    if (cardIndex + 1 < activeDeck.cards.length) {
      setCardIndex(cardIndex + 1);
      setFlipped(false);
    } else {
      try {
        const summary = await api.flashcards.studyDeck(activeDeck.id, nextReviews);
        setStudySummary(
          `Reviewed ${summary.total_reviewed} cards · ${summary.promoted_count} promoted · +${summary.xp_awarded} XP!`,
        );
        await refreshUserStats();
        await loadData();
      } catch (err) {
        setError(err instanceof ApiError ? err.message : 'Could not submit study session');
      }
    }
  };

  const handleDeleteDeck = async (deckId: string) => {
    try {
      await api.flashcards.deleteDeck(deckId);
      if (activeDeck?.id === deckId) setActiveDeck(null);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not delete deck');
    }
  };

  const handleSrsSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const item = srsQueue?.items[0];
    if (!item || !srsAnswer.trim()) return;
    setError(null);
    try {
      const res = await api.srs.submitReview(item.id, srsAnswer.trim());
      setSrsResult(res);
      setSrsAnswer('');
      await refreshUserStats();
      setSrsQueue(await api.srs.queue());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not submit review');
    }
  };

  const currentCard = activeDeck?.cards[cardIndex];

  return (
    <>
      <div className="page-header">
        <div>
          <h1 className="page-title">Active Recall Flashcards & Smart Review</h1>
          <p className="page-subtitle">
            Build long-term memory with 5-stage mastery decks and personalized daily review sessions.
          </p>
        </div>
        <div className="row">
          <button
            type="button"
            className={`btn btn-sm ${tab === 'decks' ? 'btn-primary' : ''}`}
            onClick={() => setTab('decks')}
          >
            Flashcard Decks ({decks.length})
          </button>
          <button
            type="button"
            className={`btn btn-sm ${tab === 'srs' ? 'btn-primary' : ''}`}
            onClick={() => setTab('srs')}
          >
            Smart Review Queue ({srsQueue?.due_count ?? 0})
          </button>
          <button type="button" className="btn btn-primary btn-sm" onClick={() => setCreateOpen(true)}>
            <Plus size={15} /> New Manual Deck
          </button>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {studySummary && <div className="alert alert-success">{studySummary}</div>}

      {tab === 'decks' && (
        <div className="dashboard-grid">
          <section className="card">
            {activeDeck && currentCard ? (
              <div className="stack">
                <div className="card-header" style={{ marginBottom: 0 }}>
                  <div>
                    <h2 style={{ margin: 0 }}>{activeDeck.title}</h2>
                    <span className="hint">
                      Card {cardIndex + 1} of {activeDeck.cards.length} · Box {currentCard.box} (
                      {currentCard.mastery_status})
                    </span>
                  </div>
                  <button type="button" className="btn btn-sm" onClick={() => setActiveDeck(null)}>
                    All Decks
                  </button>
                </div>

                <div
                  style={{
                    padding: '2rem 1.5rem',
                    borderRadius: '14px',
                    background: flipped ? 'var(--indigo-50)' : 'var(--bg-canvas)',
                    border: '1px solid var(--border-subtle)',
                    minHeight: '200px',
                    display: 'flex',
                    flexDirection: 'column',
                    justifyContent: 'center',
                    alignItems: 'center',
                    textAlign: 'center',
                    gap: '0.75rem',
                  }}
                >
                  <span className="kicker">{flipped ? 'Answer' : 'Prompt'}</span>
                  <div style={{ fontSize: '1.15rem', fontWeight: 600 }}>
                    {flipped ? currentCard.back : currentCard.front}
                  </div>
                  {!flipped && currentCard.hint && (
                    <span className="hint">Hint: {currentCard.hint}</span>
                  )}
                </div>

                {!flipped ? (
                  <button type="button" className="btn btn-primary" onClick={() => setFlipped(true)}>
                    <Eye size={16} /> Reveal Answer
                  </button>
                ) : (
                  <div className="grid-2">
                    <button type="button" className="btn btn-danger" onClick={() => void handleRateCard(1)}>
                      <RotateCw size={14} /> 1 · Again (Reset)
                    </button>
                    <button type="button" className="btn" onClick={() => void handleRateCard(2)}>
                      2 · Hard
                    </button>
                    <button type="button" className="btn btn-primary" onClick={() => void handleRateCard(3)}>
                      3 · Good (+1 Box)
                    </button>
                    <button type="button" className="btn btn-primary" onClick={() => void handleRateCard(4)}>
                      4 · Easy (+2 Boxes)
                    </button>
                  </div>
                )}
              </div>
            ) : (
              <div>
                <h2 style={{ margin: '0 0 0.75rem' }}>Your Flashcard Decks</h2>
                <div className="stack">
                  {decks.length === 0 ? (
                    <p className="hint">No decks yet. Generate an AI deck or create one manually.</p>
                  ) : (
                    decks.map((d) => (
                      <div
                        key={d.id}
                        style={{
                          padding: '0.875rem',
                          borderRadius: '10px',
                          border: '1px solid var(--border-subtle)',
                        }}
                      >
                        <div className="card-header" style={{ marginBottom: '0.5rem' }}>
                          <div>
                            <strong>{d.title}</strong>
                            <div className="hint">
                              {d.topic} · {d.card_count} cards
                            </div>
                          </div>
                          <div className="row">
                            <button
                              type="button"
                              className="btn btn-primary btn-sm"
                              disabled={d.card_count === 0}
                              onClick={() => void openDeck(d.id)}
                            >
                              <Layers size={14} /> Study
                            </button>
                            <button
                              type="button"
                              className="btn btn-danger btn-sm"
                              aria-label={`Delete ${d.title}`}
                              onClick={() => void handleDeleteDeck(d.id)}
                            >
                              <Trash2 size={14} />
                            </button>
                          </div>
                        </div>
                        <div className="row">
                          <span className="pill">New: {d.new_count}</span>
                          <span className="pill pill-indigo">Learning: {d.learning_count}</span>
                          <span className="pill pill-emerald">Mastered: {d.mastered_count}</span>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            )}
          </section>

          <section className="card">
            <h2 style={{ margin: '0 0 0.75rem', fontSize: '1.05rem' }}>AI Flashcard Generator</h2>
            <form onSubmit={handleGenerateDeck} className="stack">
              <div className="field">
                <label htmlFor="fc-topic">Topic</label>
                <input
                  id="fc-topic"
                  required
                  minLength={2}
                  value={aiTopic}
                  onChange={(e) => setAiTopic(e.target.value)}
                  placeholder="e.g. CAP Theorem & Consistent Hashing"
                />
              </div>
              <div className="grid-2">
                <div className="field">
                  <label htmlFor="fc-count">Cards (2–20)</label>
                  <input
                    id="fc-count"
                    type="number"
                    min={2}
                    max={20}
                    value={numCards}
                    onChange={(e) => setNumCards(Number(e.target.value) || 5)}
                  />
                </div>
                <div className="field">
                  <label htmlFor="fc-diff">Difficulty</label>
                  <select
                    id="fc-diff"
                    value={difficulty}
                    onChange={(e) => setDifficulty(e.target.value as DifficultyLevel)}
                  >
                    <option value="beginner">Beginner</option>
                    <option value="intermediate">Intermediate</option>
                    <option value="advanced">Advanced</option>
                  </select>
                </div>
              </div>
              <button type="submit" className="btn btn-primary" disabled={generating}>
                <Sparkles size={15} /> {generating ? 'Generating...' : 'Generate AI Deck'}
              </button>
            </form>
          </section>
        </div>
      )}

      {tab === 'srs' && (
        <div className="grid-2">
          <section className="card">
            <h2 style={{ margin: '0 0 0.75rem' }}>Due Concept Review</h2>
            {srsResult && (
              <div
                className={`alert ${srsResult.is_correct ? 'alert-success' : 'alert-error'}`}
                style={{ marginBottom: '0.75rem' }}
              >
                {srsResult.is_correct ? 'Correct!' : `Missed. Answer: ${srsResult.correct_answer}`} · Next
                review in {srsResult.new_interval_days} day(s).
              </div>
            )}
            {srsQueue && srsQueue.items.length > 0 ? (
              <form onSubmit={handleSrsSubmit} className="stack">
                <div style={{ fontWeight: 600 }}>{srsQueue.items[0].question.question}</div>
                {srsQueue.items[0].question.options ? (
                  <div className="stack" style={{ gap: '0.4rem' }}>
                    {srsQueue.items[0].question.options.map((opt) => (
                      <label
                        key={opt}
                        style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', cursor: 'pointer' }}
                      >
                        <input
                          type="radio"
                          name="srs-opt"
                          value={opt}
                          checked={srsAnswer === opt}
                          onChange={() => setSrsAnswer(opt)}
                          style={{ width: 'auto', minHeight: 'auto' }}
                        />
                        <span>{opt}</span>
                      </label>
                    ))}
                  </div>
                ) : (
                  <input
                    required
                    value={srsAnswer}
                    onChange={(e) => setSrsAnswer(e.target.value)}
                    placeholder="Type review answer..."
                  />
                )}
                <button type="submit" className="btn btn-primary">
                  Submit Review Answer
                </button>
              </form>
            ) : (
              <p className="hint">All caught up! No concepts are currently due for spaced review.</p>
            )}
          </section>

          <section className="card">
            <h2 style={{ margin: '0 0 0.75rem' }}>Topics to Reinforce</h2>
            {srsQueue?.weak_topics.length ? (
              <div className="stack">
                {srsQueue.weak_topics.map((wt) => (
                  <div key={wt.topic} className="row" style={{ justifyContent: 'space-between' }}>
                    <span>{wt.topic}</span>
                    <span className="pill pill-amber">{wt.missed_count} missed</span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="hint">Missed quiz questions are automatically queued here for targeted practice.</p>
            )}
          </section>
        </div>
      )}

      <ModalDialog open={createOpen} onClose={() => setCreateOpen(false)} title="Create Flashcard Deck">
        <form onSubmit={handleCreateManual} className="stack">
          <div className="field">
            <label htmlFor="m-title">Deck Title</label>
            <input
              id="m-title"
              required
              minLength={2}
              value={manualTitle}
              onChange={(e) => setManualTitle(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="m-topic">Topic</label>
            <input
              id="m-topic"
              required
              minLength={2}
              value={manualTopic}
              onChange={(e) => setManualTopic(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="m-front">First Card Prompt</label>
            <input
              id="m-front"
              required
              minLength={2}
              value={manualFront}
              onChange={(e) => setManualFront(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="m-back">First Card Answer</label>
            <input
              id="m-back"
              required
              minLength={2}
              value={manualBack}
              onChange={(e) => setManualBack(e.target.value)}
            />
          </div>
          <div className="row" style={{ justifyContent: 'flex-end' }}>
            <button type="button" className="btn" onClick={() => setCreateOpen(false)}>
              Cancel
            </button>
            <button type="submit" className="btn btn-primary">
              Create Deck
            </button>
          </div>
        </form>
      </ModalDialog>
    </>
  );
}

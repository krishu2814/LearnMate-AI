import { useEffect, useState, type FormEvent } from 'react';
import { useSearchParams } from 'react-router-dom';
import { BookOpen, CheckCircle2, Sparkles, Trash2 } from 'lucide-react';
import { MarkdownView } from '../components/MarkdownView';
import { useAuth } from '../context/AuthContext';
import { api, ApiError } from '../lib/api';
import type {
  AIExplanationStyle,
  AILearningPathGenerateResponse,
  AILessonExplainResponse,
  Course,
  CourseDetail,
  DifficultyLevel,
  LearningPath,
  LessonDetail,
  Quiz,
  QuizAttempt,
  QuizDetail,
} from '../types/api';

export function CoursesPage() {
  const { refreshUserStats } = useAuth();
  const [searchParams] = useSearchParams();
  const [tab, setTab] = useState<'catalog' | 'roadmaps' | 'quizzes'>('catalog');
  const [courses, setCourses] = useState<Course[]>([]);
  const [selectedCourse, setSelectedCourse] = useState<CourseDetail | null>(null);
  const [selectedLesson, setSelectedLesson] = useState<LessonDetail | null>(null);
  const [explainStyle, setExplainStyle] = useState<AIExplanationStyle>('deep_dive');
  const [explanation, setExplanation] = useState<AILessonExplainResponse | null>(null);
  const [loadingExplain, setLoadingExplain] = useState(false);

  // Roadmaps
  const [paths, setPaths] = useState<LearningPath[]>([]);
  const [roadmapGoal, setRoadmapGoal] = useState('');
  const [roadmapDiff, setRoadmapDiff] = useState<DifficultyLevel>('intermediate');
  const [roadmapDays, setRoadmapDays] = useState(30);
  const [generatedRoadmap, setGeneratedRoadmap] = useState<AILearningPathGenerateResponse | null>(
    null,
  );
  const [generatingRoadmap, setGeneratingRoadmap] = useState(false);

  // Quizzes
  const [quizzes, setQuizzes] = useState<Quiz[]>([]);
  const [activeQuiz, setActiveQuiz] = useState<QuizDetail | null>(null);
  const [quizAnswers, setQuizAnswers] = useState<Record<string, string>>({});
  const [quizResult, setQuizResult] = useState<QuizAttempt | null>(null);
  const [aiQuizTopic, setAiQuizTopic] = useState('');
  const [generatingQuiz, setGeneratingQuiz] = useState(false);

  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const queryFilter = (searchParams.get('q') || '').toLowerCase();

  useEffect(() => {
    void (async () => {
      try {
        const [c, p, q] = await Promise.all([
          api.courses.list(),
          api.learningPaths.list(),
          api.quizzes.list(),
        ]);
        setCourses(c);
        setPaths(p);
        setQuizzes(q);
        if (c.length > 0) {
          const detail = await api.courses.get(c[0].id);
          setSelectedCourse(detail);
        }
      } catch (err) {
        setError(err instanceof ApiError ? err.message : 'Failed to load curriculum data');
      }
    })();
  }, []);

  const filteredCourses = courses.filter(
    (c) =>
      !queryFilter ||
      c.title.toLowerCase().includes(queryFilter) ||
      c.subject_tag.toLowerCase().includes(queryFilter) ||
      c.description.toLowerCase().includes(queryFilter),
  );

  const openCourse = async (courseId: string) => {
    setSelectedLesson(null);
    setExplanation(null);
    const detail = await api.courses.get(courseId);
    setSelectedCourse(detail);
  };

  const openLesson = async (lessonId: string) => {
    setExplanation(null);
    const lesson = await api.courses.getLesson(lessonId);
    setSelectedLesson(lesson);
  };

  const handleCompleteLesson = async () => {
    if (!selectedLesson) return;
    setError(null);
    try {
      await api.progress.updateLesson(selectedLesson.id, 'completed', 300);
      await api.gamification.sync();
      await refreshUserStats();
      setStatusMsg(`Marked "${selectedLesson.title}" completed and synced XP!`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not update lesson progress');
    }
  };

  const handleExplainLesson = async () => {
    if (!selectedLesson) return;
    setLoadingExplain(true);
    setError(null);
    try {
      const res = await api.ai.explainLesson(selectedLesson.id, explainStyle);
      setExplanation(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to explain lesson');
    } finally {
      setLoadingExplain(false);
    }
  };

  const handleGenerateRoadmap = async (e: FormEvent) => {
    e.preventDefault();
    if (!roadmapGoal.trim()) return;
    setGeneratingRoadmap(true);
    setError(null);
    try {
      const res = await api.ai.generateRoadmap({
        goal: roadmapGoal.trim(),
        difficulty: roadmapDiff,
        total_days: roadmapDays,
        daily_minutes: 60,
      });
      setGeneratedRoadmap(res);
      setPaths(await api.learningPaths.list());
      setRoadmapGoal('');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Roadmap generation failed');
    } finally {
      setGeneratingRoadmap(false);
    }
  };

  const handleDeletePath = async (id: string) => {
    await api.learningPaths.delete(id);
    setPaths((prev) => prev.filter((p) => p.id !== id));
  };

  const handleOpenQuiz = async (quizId: string) => {
    setQuizResult(null);
    setQuizAnswers({});
    setActiveQuiz(await api.quizzes.get(quizId));
  };

  const handleGenerateAiQuiz = async (e: FormEvent) => {
    e.preventDefault();
    if (!aiQuizTopic.trim()) return;
    setGeneratingQuiz(true);
    setError(null);
    try {
      const q = await api.ai.generateQuiz({
        topic: aiQuizTopic.trim(),
        difficulty: 'intermediate',
        num_questions: 4,
      });
      setActiveQuiz(q);
      setQuizResult(null);
      setQuizAnswers({});
      setQuizzes(await api.quizzes.list());
      setAiQuizTopic('');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Quiz generation failed');
    } finally {
      setGeneratingQuiz(false);
    }
  };

  const handleSubmitQuiz = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeQuiz) return;
    const answers = activeQuiz.questions.map((q) => ({
      question_id: q.id,
      user_answer: quizAnswers[q.id] || '',
    }));
    if (answers.some((a) => !a.user_answer)) {
      setError('Please answer all questions before submitting.');
      return;
    }
    setError(null);
    try {
      const result = await api.quizzes.submitAttempt(activeQuiz.id, {
        answers,
        time_seconds: 90,
        is_exam_mode: false,
      });
      setQuizResult(result);
      await api.gamification.sync();
      await refreshUserStats();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not submit quiz attempt');
    }
  };

  return (
    <>
      <div className="page-header">
        <div>
          <h1 className="page-title">Courses, AI Roadmaps & Quizzes</h1>
          <p className="page-subtitle">
            Browse structured curriculum modules, generate personalized AI roadmaps, and test mastery.
          </p>
        </div>
        <div className="row">
          <button
            type="button"
            className={`btn btn-sm ${tab === 'catalog' ? 'btn-primary' : ''}`}
            onClick={() => setTab('catalog')}
          >
            Course Catalog ({courses.length})
          </button>
          <button
            type="button"
            className={`btn btn-sm ${tab === 'roadmaps' ? 'btn-primary' : ''}`}
            onClick={() => setTab('roadmaps')}
          >
            AI Roadmaps ({paths.length})
          </button>
          <button
            type="button"
            className={`btn btn-sm ${tab === 'quizzes' ? 'btn-primary' : ''}`}
            onClick={() => setTab('quizzes')}
          >
            Quizzes ({quizzes.length})
          </button>
        </div>
      </div>

      {statusMsg && <div className="alert alert-success">{statusMsg}</div>}
      {error && <div className="alert alert-error">{error}</div>}

      {tab === 'catalog' && (
        <div className="dashboard-grid">
          <div className="stack">
            {selectedLesson ? (
              <section className="card">
                <div className="card-header">
                  <div>
                    <button
                      type="button"
                      className="btn btn-sm"
                      onClick={() => setSelectedLesson(null)}
                      style={{ marginBottom: '0.5rem' }}
                    >
                      Back to modules
                    </button>
                    <h2 style={{ margin: 0 }}>{selectedLesson.title}</h2>
                    <span className="hint">{selectedLesson.estimated_minutes} min read</span>
                  </div>
                  <button
                    type="button"
                    className="btn btn-primary btn-sm"
                    onClick={() => void handleCompleteLesson()}
                  >
                    <CheckCircle2 size={15} /> Complete Lesson
                  </button>
                </div>

                <MarkdownView content={selectedLesson.content} />

                <div
                  style={{
                    marginTop: '1.25rem',
                    paddingTop: '1rem',
                    borderTop: '1px solid var(--border-subtle)',
                  }}
                >
                  <div className="row" style={{ justifyContent: 'space-between' }}>
                    <strong>AI Lesson Tutor — Get a tailored explanation</strong>
                    <div className="row">
                      <select
                        aria-label="Explanation style"
                        value={explainStyle}
                        onChange={(e) => setExplainStyle(e.target.value as AIExplanationStyle)}
                        style={{ width: 'auto', minHeight: '34px' }}
                      >
                        <option value="beginner">Beginner (ELI5)</option>
                        <option value="deep_dive">Deep Dive</option>
                        <option value="analogy">Analogy</option>
                        <option value="practical">Practical</option>
                      </select>
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        disabled={loadingExplain}
                        onClick={() => void handleExplainLesson()}
                      >
                        <Sparkles size={14} /> {loadingExplain ? 'Explaining...' : 'Explain'}
                      </button>
                    </div>
                  </div>

                  {explanation && (
                    <div className="alert alert-info" style={{ marginTop: '0.75rem' }}>
                      <MarkdownView content={explanation.explanation} />
                      {explanation.key_takeaways.length > 0 && (
                        <ul>
                          {explanation.key_takeaways.map((t, i) => (
                            <li key={i}>{t}</li>
                          ))}
                        </ul>
                      )}
                    </div>
                  )}
                </div>
              </section>
            ) : selectedCourse ? (
              <section className="card">
                <div className="card-header">
                  <div>
                    <span className="pill pill-indigo">{selectedCourse.subject_tag}</span>
                    <h2 style={{ margin: '0.4rem 0 0' }}>{selectedCourse.title}</h2>
                    <p className="hint" style={{ margin: '0.25rem 0 0' }}>
                      {selectedCourse.description}
                    </p>
                  </div>
                  <span className="pill" style={{ textTransform: 'capitalize' }}>
                    {selectedCourse.difficulty}
                  </span>
                </div>

                <div className="stack">
                  {selectedCourse.modules.map((mod) => (
                    <div
                      key={mod.id}
                      style={{
                        padding: '0.875rem',
                        borderRadius: '10px',
                        border: '1px solid var(--border-subtle)',
                      }}
                    >
                      <h3 style={{ margin: '0 0 0.5rem', fontSize: '1rem' }}>
                        {mod.position}. {mod.title}
                      </h3>
                      <div className="stack" style={{ gap: '0.4rem' }}>
                        {mod.lessons.map((lesson) => (
                          <button
                            key={lesson.id}
                            type="button"
                            className="btn"
                            style={{ justifyContent: 'space-between', width: '100%' }}
                            onClick={() => void openLesson(lesson.id)}
                          >
                            <span>{lesson.title}</span>
                            <span className="hint">{lesson.estimated_minutes}m</span>
                          </button>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              </section>
            ) : (
              <section className="card">
                <p className="hint">
                  No matching courses found in this view. Try clearing your filter or create a
                  custom study roadmap using the AI Roadmaps tab.
                </p>
              </section>
            )}
          </div>

          <aside className="stack">
            <section className="card">
              <h2 style={{ margin: '0 0 0.75rem', fontSize: '1rem' }}>Published Catalog</h2>
              <div className="stack" style={{ gap: '0.5rem' }}>
                {filteredCourses.map((c) => (
                  <button
                    key={c.id}
                    type="button"
                    className={`btn ${selectedCourse?.id === c.id ? 'btn-primary' : ''}`}
                    style={{ justifyContent: 'flex-start', textAlign: 'left', width: '100%' }}
                    onClick={() => void openCourse(c.id)}
                  >
                    <BookOpen size={15} />
                    <span>{c.title}</span>
                  </button>
                ))}
              </div>
            </section>
          </aside>
        </div>
      )}

      {tab === 'roadmaps' && (
        <div className="dashboard-grid">
          <section className="card">
            <h2 style={{ margin: '0 0 0.75rem' }}>Your Learning Paths</h2>
            {generatedRoadmap && (
              <div className="alert alert-info" style={{ marginBottom: '1rem' }}>
                <strong>{generatedRoadmap.learning_path.title}</strong>
                <p style={{ margin: '0.25rem 0' }}>{generatedRoadmap.ai_overview}</p>
                <ul style={{ margin: '0.25rem 0' }}>
                  {generatedRoadmap.weekly_milestones.map((m, i) => (
                    <li key={i}>{m}</li>
                  ))}
                </ul>
              </div>
            )}
            <div className="stack">
              {paths.length === 0 ? (
                <p className="hint">No roadmaps yet. Generate one using the AI builder on the right.</p>
              ) : (
                paths.map((p) => (
                  <div
                    key={p.id}
                    style={{
                      padding: '0.875rem',
                      borderRadius: '10px',
                      border: '1px solid var(--border-subtle)',
                    }}
                  >
                    <div className="card-header" style={{ marginBottom: '0.4rem' }}>
                      <div>
                        <strong>{p.title}</strong>
                        <div className="hint">{p.goal}</div>
                      </div>
                      <button
                        type="button"
                        className="btn btn-danger btn-sm"
                        aria-label={`Delete roadmap ${p.title}`}
                        onClick={() => void handleDeletePath(p.id)}
                      >
                        <Trash2 size={14} />
                      </button>
                    </div>
                    <div className="progress-track">
                      <div className="progress-fill" style={{ width: `${p.completion_pct}%` }} />
                    </div>
                    <div className="hint" style={{ marginTop: '0.3rem' }}>
                      {p.completed_items}/{p.total_items} items · {p.total_days} days
                    </div>
                  </div>
                ))
              )}
            </div>
          </section>

          <section className="card">
            <h2 style={{ margin: '0 0 0.75rem', fontSize: '1.05rem' }}>AI Roadmap Generator</h2>
            <form onSubmit={handleGenerateRoadmap} className="stack">
              <div className="field">
                <label htmlFor="roadmap-goal">Learning goal</label>
                <input
                  id="roadmap-goal"
                  required
                  minLength={3}
                  value={roadmapGoal}
                  onChange={(e) => setRoadmapGoal(e.target.value)}
                  placeholder="e.g. Master Async Python & System Design"
                />
              </div>
              <div className="grid-2">
                <div className="field">
                  <label htmlFor="roadmap-diff">Level</label>
                  <select
                    id="roadmap-diff"
                    value={roadmapDiff}
                    onChange={(e) => setRoadmapDiff(e.target.value as DifficultyLevel)}
                  >
                    <option value="beginner">Beginner</option>
                    <option value="intermediate">Intermediate</option>
                    <option value="advanced">Advanced</option>
                  </select>
                </div>
                <div className="field">
                  <label htmlFor="roadmap-days">Total days</label>
                  <input
                    id="roadmap-days"
                    type="number"
                    min={1}
                    max={365}
                    value={roadmapDays}
                    onChange={(e) => setRoadmapDays(Number(e.target.value) || 30)}
                  />
                </div>
              </div>
              <button type="submit" className="btn btn-primary" disabled={generatingRoadmap}>
                <Sparkles size={15} /> {generatingRoadmap ? 'Generating...' : 'Generate Roadmap'}
              </button>
            </form>
          </section>
        </div>
      )}

      {tab === 'quizzes' && (
        <div className="dashboard-grid">
          <section className="card">
            {activeQuiz ? (
              <div>
                <div className="card-header">
                  <div>
                    <h2 style={{ margin: 0 }}>{activeQuiz.title}</h2>
                    <span className="hint">
                      {activeQuiz.topic} · {activeQuiz.questions.length} questions
                    </span>
                  </div>
                  <button type="button" className="btn btn-sm" onClick={() => setActiveQuiz(null)}>
                    Close Quiz
                  </button>
                </div>

                {quizResult ? (
                  <div className="stack">
                    <div className="alert alert-success">
                      Score: <strong>{Math.round(quizResult.score)}%</strong> ({quizResult.correct_count}/
                      {quizResult.total_questions} correct)
                    </div>
                    {quizResult.answers.map((a, idx) => (
                      <div
                        key={a.question_id}
                        style={{
                          padding: '0.75rem',
                          borderRadius: '8px',
                          border: '1px solid var(--border-subtle)',
                        }}
                      >
                        <div className="row" style={{ justifyContent: 'space-between' }}>
                          <strong>Question {idx + 1}</strong>
                          <span className={`pill ${a.is_correct ? 'pill-emerald' : 'pill-rose'}`}>
                            {a.is_correct ? 'Correct' : 'Missed'}
                          </span>
                        </div>
                        <p style={{ margin: '0.35rem 0' }}>
                          Your answer: <strong>{a.user_answer}</strong> · Correct:{' '}
                          <strong>{a.correct_answer}</strong>
                        </p>
                        {a.explanation && <p className="hint">{a.explanation}</p>}
                      </div>
                    ))}
                  </div>
                ) : (
                  <form onSubmit={handleSubmitQuiz} className="stack">
                    {activeQuiz.questions.map((q, idx) => (
                      <fieldset
                        key={q.id}
                        style={{
                          border: '1px solid var(--border-subtle)',
                          borderRadius: '10px',
                          padding: '0.875rem',
                        }}
                      >
                        <legend style={{ fontWeight: 600, paddingInline: '0.35rem' }}>
                          {idx + 1}. {q.question}
                        </legend>
                        {q.options && q.options.length > 0 ? (
                          <div className="stack" style={{ gap: '0.4rem' }}>
                            {q.options.map((opt) => (
                              <label
                                key={opt}
                                style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', cursor: 'pointer' }}
                              >
                                <input
                                  type="radio"
                                  name={`q-${q.id}`}
                                  value={opt}
                                  checked={quizAnswers[q.id] === opt}
                                  onChange={() => setQuizAnswers((prev) => ({ ...prev, [q.id]: opt }))}
                                  style={{ width: 'auto', minHeight: 'auto' }}
                                />
                                <span>{opt}</span>
                              </label>
                            ))}
                          </div>
                        ) : (
                          <input
                            type="text"
                            value={quizAnswers[q.id] || ''}
                            onChange={(e) =>
                              setQuizAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))
                            }
                            placeholder="Type your answer..."
                          />
                        )}
                      </fieldset>
                    ))}
                    <button type="submit" className="btn btn-primary">
                      Submit Quiz Attempt
                    </button>
                  </form>
                )}
              </div>
            ) : (
              <div>
                <h2 style={{ margin: '0 0 0.75rem' }}>Available Quizzes</h2>
                <div className="stack">
                  {quizzes.length === 0 ? (
                    <p className="hint">No quizzes found yet—generate an AI quiz on the right!</p>
                  ) : (
                    quizzes.map((q) => (
                      <div
                        key={q.id}
                        className="row"
                        style={{
                          justifyContent: 'space-between',
                          padding: '0.75rem',
                          borderRadius: '10px',
                          border: '1px solid var(--border-subtle)',
                        }}
                      >
                        <div>
                          <strong>{q.title}</strong>
                          <div className="hint">
                            {q.topic} · {q.question_count} questions · {q.difficulty}
                          </div>
                        </div>
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          onClick={() => void handleOpenQuiz(q.id)}
                        >
                          Take Quiz
                        </button>
                      </div>
                    ))
                  )}
                </div>
              </div>
            )}
          </section>

          <section className="card">
            <h2 style={{ margin: '0 0 0.75rem', fontSize: '1.05rem' }}>AI Quiz Generator</h2>
            <form onSubmit={handleGenerateAiQuiz} className="stack">
              <div className="field">
                <label htmlFor="ai-quiz-topic">Quiz topic</label>
                <input
                  id="ai-quiz-topic"
                  required
                  minLength={2}
                  value={aiQuizTopic}
                  onChange={(e) => setAiQuizTopic(e.target.value)}
                  placeholder="e.g. FastAPI Dependency Injection"
                />
              </div>
              <button type="submit" className="btn btn-primary" disabled={generatingQuiz}>
                <Sparkles size={15} /> {generatingQuiz ? 'Generating...' : 'Generate 4-Question Quiz'}
              </button>
            </form>
          </section>
        </div>
      )}
    </>
  );
}

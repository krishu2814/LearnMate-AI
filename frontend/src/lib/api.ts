import type {
  AdminPlatformStats,
  AIExplanationStyle,
  AILearningPathGenerateResponse,
  AILessonExplainResponse,
  AITelemetrySummary,
  AITutorChatMessage,
  AITutorChatResponse,
  Badge,
  CodeSubmission,
  CodingExercise,
  Course,
  CourseDetail,
  DashboardProgress,
  DifficultyLevel,
  DiscussionReply,
  DiscussionThreadDetail,
  DiscussionThreadSummary,
  FlashcardDeck,
  FlashcardDeckDetail,
  FocusAnalytics,
  FocusSessionDetail,
  FocusSessionSummary,
  FocusSessionType,
  GamificationProfile,
  InterviewPersona,
  InterviewSessionDetail,
  InterviewSessionSummary,
  LeaderboardResponse,
  LearningPath,
  LearningPathDetail,
  LessonDetail,
  NoteFormatType,
  NotificationListResponse,
  PortfolioEvidence,
  PortfolioItem,
  PortfolioSummary,
  ProgressStatus,
  Quiz,
  QuizAttempt,
  QuizDetail,
  RAGDocumentSummary,
  RAGQueryResponse,
  ReviewQueueResponse,
  ReviewResultResponse,
  ShowcaseType,
  SkillLevel,
  StudyNote,
  StudyNoteSummary,
  StudySessionResponse,
  TokenResponse,
  User,
  VoiceLatencySummary,
  WebRTCTokenResponse,
} from '../types/api';

const TOKEN_STORAGE_KEY = 'learnmate_tokens';
const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');

export class ApiError extends Error {
  status: number;
  code: string;
  details?: Record<string, unknown>;

  constructor(status: number, code: string, message: string, details?: Record<string, unknown>) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export function getStoredTokens(): TokenResponse | null {
  try {
    const raw = localStorage.getItem(TOKEN_STORAGE_KEY);
    return raw ? (JSON.parse(raw) as TokenResponse) : null;
  } catch {
    return null;
  }
}

export function saveTokens(tokens: TokenResponse | null): void {
  if (!tokens) {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
    return;
  }
  localStorage.setItem(TOKEN_STORAGE_KEY, JSON.stringify(tokens));
}

let refreshPromise: Promise<TokenResponse | null> | null = null;

async function refreshAccessToken(): Promise<TokenResponse | null> {
  if (refreshPromise) return refreshPromise;
  const current = getStoredTokens();
  if (!current?.refresh_token) return null;

  refreshPromise = (async () => {
    try {
      const resp = await fetch(`${API_BASE}/api/v1/auth/refresh`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: current.refresh_token }),
      });
      if (!resp.ok) {
        saveTokens(null);
        return null;
      }
      const next = (await resp.json()) as TokenResponse;
      saveTokens(next);
      return next;
    } catch {
      saveTokens(null);
      return null;
    } finally {
      refreshPromise = null;
    }
  })();

  return refreshPromise;
}

async function parseHttpError(
  resp: Response,
  fallbackCode: string,
  fallbackMessage: string,
): Promise<ApiError> {
  let code = fallbackCode;
  let message = `${fallbackMessage} (${resp.status})`;
  let details: Record<string, unknown> | undefined;
  try {
    const body = await resp.json();
    if (body?.error) {
      code = body.error.code || code;
      message = body.error.message || message;
      details = body.error.details;
    } else if (body?.detail) {
      message = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail);
    }
  } catch {
    // Non-JSON error body
  }
  return new ApiError(resp.status, code, message, details);
}

async function request<T>(
  path: string,
  options: RequestInit & { skipAuth?: boolean; retry?: boolean } = {},
): Promise<T> {
  const { skipAuth = false, retry = true, headers, ...rest } = options;
  const tokens = skipAuth ? null : getStoredTokens();

  const mergedHeaders = new Headers(headers);
  if (!mergedHeaders.has('Content-Type') && rest.body !== undefined) {
    mergedHeaders.set('Content-Type', 'application/json');
  }
  if (tokens?.access_token) {
    mergedHeaders.set('Authorization', `Bearer ${tokens.access_token}`);
  }

  const resp = await fetch(`${API_BASE}${path}`, {
    ...rest,
    headers: mergedHeaders,
  });

  if (resp.status === 401 && !skipAuth && retry && tokens?.refresh_token) {
    const refreshed = await refreshAccessToken();
    if (refreshed) {
      return request<T>(path, { ...options, retry: false });
    }
  }

  if (!resp.ok) {
    throw await parseHttpError(resp, 'HTTP_ERROR', 'Request failed');
  }

  if (resp.status === 204) {
    return undefined as T;
  }

  return (await resp.json()) as T;
}

function qs(params: Record<string, string | number | boolean | undefined | null>): string {
  const sp = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== '') {
      sp.set(k, String(v));
    }
  }
  const s = sp.toString();
  return s ? `?${s}` : '';
}

export const api = {
  auth: {
    register: (payload: {
      email: string;
      password: string;
      full_name?: string;
      skill_level?: SkillLevel;
      daily_study_minutes?: number;
      timezone?: string;
    }) =>
      request<User>('/api/v1/auth/register', {
        method: 'POST',
        body: JSON.stringify(payload),
        skipAuth: true,
      }),
    login: (payload: { email: string; password: string }) =>
      request<TokenResponse>('/api/v1/auth/login', {
        method: 'POST',
        body: JSON.stringify(payload),
        skipAuth: true,
      }),
    logout: (refreshToken: string) =>
      request<void>('/api/v1/auth/logout', {
        method: 'POST',
        body: JSON.stringify({ refresh_token: refreshToken }),
        skipAuth: true,
      }),
  },

  users: {
    me: () => request<User>('/api/v1/users/me'),
    updateMe: (payload: Partial<Pick<User, 'full_name' | 'skill_level' | 'daily_study_minutes' | 'timezone'>>) =>
      request<User>('/api/v1/users/me', {
        method: 'PATCH',
        body: JSON.stringify(payload),
      }),
  },

  progress: {
    dashboard: () => request<DashboardProgress>('/api/v1/progress'),
    updateLesson: (lessonId: string, status: ProgressStatus, additionalSeconds = 0) =>
      request(`/api/v1/lessons/${lessonId}/progress`, {
        method: 'PUT',
        body: JSON.stringify({ status, additional_seconds: additionalSeconds }),
      }),
  },

  courses: {
    list: (filters?: { difficulty?: DifficultyLevel; subject_tag?: string }) =>
      request<Course[]>(`/api/v1/courses${qs(filters || {})}`),
    get: (courseId: string) => request<CourseDetail>(`/api/v1/courses/${courseId}`),
    getLesson: (lessonId: string) => request<LessonDetail>(`/api/v1/lessons/${lessonId}`),
  },

  learningPaths: {
    list: () => request<LearningPath[]>('/api/v1/learning-paths'),
    get: (id: string) => request<LearningPathDetail>(`/api/v1/learning-paths/${id}`),
    delete: (id: string) => request<void>(`/api/v1/learning-paths/${id}`, { method: 'DELETE' }),
  },

  quizzes: {
    list: (filters?: { topic?: string; difficulty?: DifficultyLevel }) =>
      request<Quiz[]>(`/api/v1/quizzes${qs(filters || {})}`),
    get: (id: string) => request<QuizDetail>(`/api/v1/quizzes/${id}`),
    submitAttempt: (
      id: string,
      payload: { answers: { question_id: string; user_answer: string }[]; time_seconds: number; is_exam_mode: boolean },
    ) =>
      request<QuizAttempt>(`/api/v1/quizzes/${id}/attempts`, {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
  },

  ai: {
    generateRoadmap: (payload: {
      goal: string;
      difficulty: DifficultyLevel;
      total_days: number;
      daily_minutes: number;
      custom_focus?: string;
    }) =>
      request<AILearningPathGenerateResponse>('/api/v1/ai/learning-paths/generate', {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
    explainLesson: (lessonId: string, style: AIExplanationStyle, focusQuestion?: string) =>
      request<AILessonExplainResponse>(`/api/v1/ai/lessons/${lessonId}/explain`, {
        method: 'POST',
        body: JSON.stringify({
          lesson_id: lessonId,
          style,
          focus_question: focusQuestion || undefined,
        }),
      }),
    tutorChat: (payload: { message: string; lesson_id?: string; history: AITutorChatMessage[] }) =>
      request<AITutorChatResponse>('/api/v1/ai/tutor/chat', {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
    tutorChatStream: async (
      payload: { message: string; lesson_id?: string; history: AITutorChatMessage[] },
      handlers: {
        onDelta: (token: string) => void;
        onDone: (data: {
          reply: string;
          socratic_question: string | null;
          suggested_topics: string[];
          cache_hit: boolean;
          ttft_ms: number;
          total_latency_ms: number;
          estimated_cost_usd: number;
        }) => void;
      },
    ) => {
      let tokens = getStoredTokens();
      const doFetch = (tok: string | undefined) =>
        fetch(`${API_BASE}/api/v1/ai/tutor/chat/stream`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            ...(tok ? { Authorization: `Bearer ${tok}` } : {}),
          },
          body: JSON.stringify(payload),
        });

      let resp = await doFetch(tokens?.access_token);
      if (resp.status === 401 && tokens?.refresh_token) {
        const refreshed = await refreshAccessToken();
        if (refreshed) {
          tokens = refreshed;
          resp = await doFetch(tokens.access_token);
        }
      }
      if (!resp.ok) {
        throw await parseHttpError(resp, 'STREAM_ERROR', 'Stream failed');
      }
      if (!resp.body) {
        throw new ApiError(resp.status, 'STREAM_ERROR', 'Empty stream response body');
      }

      const reader = resp.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      let currentEvent = 'message';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() ?? '';

        for (const rawLine of lines) {
          const line = rawLine.trimEnd();
          if (line.startsWith('event:')) {
            currentEvent = line.slice(6).trim();
          } else if (line.startsWith('data:')) {
            const data = JSON.parse(line.slice(5).trim());
            if (currentEvent === 'delta' && data.token) {
              handlers.onDelta(String(data.token));
            } else if (currentEvent === 'done') {
              handlers.onDone(data);
            }
          }
        }
      }
    },
    telemetry: () => request<AITelemetrySummary>('/api/v1/ai/telemetry'),
    generateQuiz: (payload: {
      topic: string;
      difficulty: DifficultyLevel;
      num_questions: number;
      lesson_id?: string;
    }) =>
      request<QuizDetail>('/api/v1/ai/quizzes/generate', {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
  },

  rag: {
    listDocuments: () => request<RAGDocumentSummary[]>('/api/v1/rag/documents'),
    ingestText: (payload: {
      title: string;
      content: string;
      source_type?: 'markdown' | 'notes' | 'transcript';
    }) =>
      request<RAGDocumentSummary>('/api/v1/rag/documents', {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
    uploadFile: async (file: File, title?: string) => {
      const buildForm = () => {
        const formData = new FormData();
        formData.append('file', file);
        if (title) formData.append('title', title);
        return formData;
      };
      const doUpload = (tok: string | undefined) =>
        fetch(`${API_BASE}/api/v1/rag/documents/upload`, {
          method: 'POST',
          headers: tok ? { Authorization: `Bearer ${tok}` } : {},
          body: buildForm(),
        });

      let tokens = getStoredTokens();
      let resp = await doUpload(tokens?.access_token);
      if (resp.status === 401 && tokens?.refresh_token) {
        const refreshed = await refreshAccessToken();
        if (refreshed) {
          tokens = refreshed;
          resp = await doUpload(tokens.access_token);
        }
      }
      if (!resp.ok) {
        throw await parseHttpError(resp, 'UPLOAD_ERROR', 'Upload failed');
      }
      return (await resp.json()) as RAGDocumentSummary;
    },
    deleteDocument: (id: string) => request<void>(`/api/v1/rag/documents/${id}`, { method: 'DELETE' }),
    query: (query: string, top_k = 4) =>
      request<RAGQueryResponse>('/api/v1/rag/query', {
        method: 'POST',
        body: JSON.stringify({ query, top_k }),
      }),
  },

  srs: {
    queue: () => request<ReviewQueueResponse>('/api/v1/srs/queue'),
    submitReview: (itemId: string, userAnswer: string) =>
      request<ReviewResultResponse>(`/api/v1/srs/items/${itemId}/review`, {
        method: 'POST',
        body: JSON.stringify({ user_answer: userAnswer }),
      }),
    generateRemediationQuiz: (payload: { num_questions: number; difficulty: DifficultyLevel }) =>
      request<QuizDetail>('/api/v1/srs/remediation/generate-quiz', {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
  },

  gamification: {
    profile: () => request<GamificationProfile>('/api/v1/gamification/profile'),
    badges: () => request<Badge[]>('/api/v1/gamification/badges'),
    leaderboard: (limit = 15) => request<LeaderboardResponse>(`/api/v1/gamification/leaderboard${qs({ limit })}`),
    sync: () => request('/api/v1/gamification/sync', { method: 'POST' }),
  },

  flashcards: {
    listDecks: () => request<FlashcardDeck[]>('/api/v1/flashcards/decks'),
    getDeck: (id: string) => request<FlashcardDeckDetail>(`/api/v1/flashcards/decks/${id}`),
    generateDeck: (payload: { topic: string; num_cards: number; difficulty: DifficultyLevel; lesson_id?: string }) =>
      request<FlashcardDeckDetail>('/api/v1/flashcards/generate', {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
    createDeck: (payload: {
      title: string;
      topic: string;
      description?: string;
      is_public?: boolean;
      cards: { front: string; back: string; hint?: string }[];
    }) =>
      request<FlashcardDeckDetail>('/api/v1/flashcards/decks', {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
    deleteDeck: (id: string) => request<void>(`/api/v1/flashcards/decks/${id}`, { method: 'DELETE' }),
    studyDeck: (id: string, reviews: { card_id: string; rating: 1 | 2 | 3 | 4 }[]) =>
      request<StudySessionResponse>(`/api/v1/flashcards/decks/${id}/study`, {
        method: 'POST',
        body: JSON.stringify({ reviews }),
      }),
  },

  code: {
    listSubmissions: () => request<CodeSubmission[]>('/api/v1/code/submissions'),
    review: (payload: {
      title: string;
      language: string;
      source_code: string;
      problem_description?: string;
    }) =>
      request<CodeSubmission>('/api/v1/code/review', {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
    generateExercise: (payload: { topic: string; difficulty: DifficultyLevel }) =>
      request<CodingExercise>('/api/v1/code/exercises/generate', {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
  },

  notes: {
    list: (filters?: { search?: string; pinned_only?: boolean }) =>
      request<StudyNoteSummary[]>(`/api/v1/notes${qs(filters || {})}`),
    get: (id: string) => request<StudyNote>(`/api/v1/notes/${id}`),
    synthesize: (payload: { topic: string; format_type: NoteFormatType; lesson_id?: string }) =>
      request<StudyNote>('/api/v1/notes/synthesize', {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
    create: (payload: { title: string; content: string; tags?: string[]; is_pinned?: boolean }) =>
      request<StudyNote>('/api/v1/notes', {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
    togglePin: (id: string, isPinned: boolean) =>
      request<StudyNote>(`/api/v1/notes/${id}`, {
        method: 'PATCH',
        body: JSON.stringify({ is_pinned: isPinned }),
      }),
    delete: (id: string) => request<void>(`/api/v1/notes/${id}`, { method: 'DELETE' }),
    exportMarkdown: (id: string) =>
      request<{ id: string; title: string; markdown_content: string }>(`/api/v1/notes/${id}/export`),
  },

  interviews: {
    list: () => request<InterviewSessionSummary[]>('/api/v1/interviews'),
    get: (id: string) => request<InterviewSessionDetail>(`/api/v1/interviews/${id}`),
    start: (payload: {
      target_role: string;
      topic: string;
      difficulty: DifficultyLevel;
      persona: InterviewPersona;
      total_questions: number;
    }) =>
      request<InterviewSessionDetail>('/api/v1/interviews', {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
    submitAnswer: (id: string, userAnswer: string) =>
      request<InterviewSessionDetail>(`/api/v1/interviews/${id}/turns/current/answer`, {
        method: 'POST',
        body: JSON.stringify({ user_answer: userAnswer }),
      }),
    abandon: (id: string) =>
      request<InterviewSessionDetail>(`/api/v1/interviews/${id}/abandon`, { method: 'POST' }),
    voiceToken: (id: string) =>
      request<WebRTCTokenResponse>(`/api/v1/interviews/${id}/voice/webrtc-token`, {
        method: 'POST',
      }),
    voiceMetrics: (id: string) =>
      request<VoiceLatencySummary>(`/api/v1/interviews/${id}/voice/metrics`),
  },

  focus: {
    active: () => request<FocusSessionDetail | null>('/api/v1/focus/sessions/active'),
    list: () => request<FocusSessionSummary[]>('/api/v1/focus/sessions'),
    analytics: () => request<FocusAnalytics>('/api/v1/focus/analytics'),
    get: (id: string) => request<FocusSessionDetail>(`/api/v1/focus/sessions/${id}`),
    start: (payload: {
      title: string;
      topic: string;
      session_type: FocusSessionType;
      target_duration_minutes: number;
    }) =>
      request<FocusSessionDetail>('/api/v1/focus/sessions', {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
    pause: (id: string) => request<FocusSessionDetail>(`/api/v1/focus/sessions/${id}/pause`, { method: 'POST' }),
    resume: (id: string) => request<FocusSessionDetail>(`/api/v1/focus/sessions/${id}/resume`, { method: 'POST' }),
    abandon: (id: string) => request<FocusSessionDetail>(`/api/v1/focus/sessions/${id}/abandon`, { method: 'POST' }),
    logDistraction: (id: string, description: string) =>
      request(`/api/v1/focus/sessions/${id}/distractions`, {
        method: 'POST',
        body: JSON.stringify({ description }),
      }),
    complete: (id: string, payload: { focus_rating: number; actual_duration_minutes?: number; user_notes?: string }) =>
      request<FocusSessionDetail>(`/api/v1/focus/sessions/${id}/complete`, {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
  },

  discussions: {
    list: (filters?: { search?: string; topic?: string }) =>
      request<DiscussionThreadSummary[]>(`/api/v1/discussions/threads${qs(filters || {})}`),
    get: (id: string) => request<DiscussionThreadDetail>(`/api/v1/discussions/threads/${id}`),
    create: (payload: {
      title: string;
      body: string;
      topic: string;
      tags: string[];
      request_ai_first_responder: boolean;
    }) =>
      request<DiscussionThreadDetail>('/api/v1/discussions/threads', {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
    addReply: (threadId: string, payload: { body: string; code_snippet?: string }) =>
      request<DiscussionReply>(`/api/v1/discussions/threads/${threadId}/replies`, {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
    acceptReply: (threadId: string, replyId: string) =>
      request<DiscussionThreadDetail>(`/api/v1/discussions/threads/${threadId}/replies/${replyId}/accept`, {
        method: 'POST',
      }),
    toggleThreadUpvote: (threadId: string) =>
      request<{ upvotes_count: number; voted: boolean }>(`/api/v1/discussions/threads/${threadId}/upvote`, {
        method: 'POST',
      }),
    toggleReplyUpvote: (replyId: string) =>
      request<{ upvotes_count: number; voted: boolean }>(`/api/v1/discussions/replies/${replyId}/upvote`, {
        method: 'POST',
      }),
  },

  portfolio: {
    evidence: () => request<PortfolioEvidence>('/api/v1/portfolio/evidence'),
    list: () => request<PortfolioSummary[]>('/api/v1/portfolio'),
    get: (id: string) => request<PortfolioItem>(`/api/v1/portfolio/${id}`),
    generate: (payload: {
      target_role: string;
      showcase_type: ShowcaseType;
      focus_topic?: string;
      custom_context?: string;
      is_public: boolean;
    }) =>
      request<PortfolioItem>('/api/v1/portfolio/generate', {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
    togglePublic: (id: string, isPublic: boolean) =>
      request<PortfolioItem>(`/api/v1/portfolio/${id}`, {
        method: 'PATCH',
        body: JSON.stringify({ is_public: isPublic }),
      }),
    delete: (id: string) => request<void>(`/api/v1/portfolio/${id}`, { method: 'DELETE' }),
    exportMarkdown: (id: string) =>
      request<{ id: string; title: string; filename: string; markdown_content: string }>(
        `/api/v1/portfolio/${id}/export`,
      ),
  },

  notifications: {
    list: (unreadOnly = false) => request<NotificationListResponse>(`/api/v1/notifications${qs({ unread_only: unreadOnly })}`),
    markRead: (id: string) => request(`/api/v1/notifications/${id}/read`, { method: 'POST' }),
    markAllRead: () => request('/api/v1/notifications/read-all', { method: 'POST' }),
    checkReminders: () => request('/api/v1/notifications/check-reminders', { method: 'POST' }),
  },

  admin: {
    stats: () => request<AdminPlatformStats>('/api/v1/admin/stats'),
    listCourses: () => request<Course[]>('/api/v1/admin/courses'),
    createCourse: (payload: {
      title: string;
      description: string;
      subject_tag: string;
      difficulty: DifficultyLevel;
      is_published: boolean;
    }) =>
      request<CourseDetail>('/api/v1/admin/courses', {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
    togglePublishCourse: (courseId: string, isPublished: boolean) =>
      request<CourseDetail>(`/api/v1/admin/courses/${courseId}`, {
        method: 'PATCH',
        body: JSON.stringify({ is_published: isPublished }),
      }),
    runMaintenance: () =>
      request<{ srs_reminders_sent: number; streak_alerts_sent: number; expired_tokens_pruned: number }>(
        '/api/v1/admin/workers/run-maintenance',
        { method: 'POST' },
      ),
  },
};

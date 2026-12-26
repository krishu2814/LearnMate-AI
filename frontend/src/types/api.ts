export type DifficultyLevel = 'beginner' | 'intermediate' | 'advanced';
export type SkillLevel = 'beginner' | 'intermediate' | 'advanced';
export type ProgressStatus = 'not_started' | 'in_progress' | 'completed';
export type PathStatus = 'active' | 'completed' | 'paused';
export type QuestionType = 'mcq' | 'true_false' | 'short_answer';
export type AIExplanationStyle = 'beginner' | 'deep_dive' | 'analogy' | 'practical';
export type MasteryStatus = 'new' | 'learning' | 'mastered';
export type NoteFormatType = 'cheat_sheet' | 'comprehensive_guide' | 'quick_summary' | 'interview_prep';
export type InterviewPersona =
  | 'faang_bar_raiser'
  | 'pragmatic_startup'
  | 'encouraging_mentor'
  | 'academic_viva';
export type InterviewStatus = 'in_progress' | 'completed' | 'abandoned';
export type InterviewVerdict = 'strong_hire' | 'hire' | 'lean_hire' | 'lean_no_hire' | 'no_hire';
export type FocusSessionType = 'pomodoro' | 'deep_work' | 'quick_sprint' | 'custom';
export type FocusSessionStatus = 'active' | 'paused' | 'completed' | 'abandoned';
export type ThreadStatus = 'open' | 'resolved' | 'closed';
export type ShowcaseType = 'star_project' | 'resume_profile' | 'skill_matrix';
export type NotificationType = 'srs_due' | 'streak_risk' | 'badge_unlocked' | 'system';
export type CodeIssueSeverity = 'info' | 'warning' | 'critical';

export interface User {
  id: string;
  email: string;
  full_name: string | null;
  skill_level: SkillLevel;
  daily_study_minutes: number;
  timezone: string;
  is_active: boolean;
  is_superuser: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
}

export interface Lesson {
  id: string;
  module_id: string;
  title: string;
  estimated_minutes: number;
  position: number;
}

export interface LessonDetail extends Lesson {
  content: string;
}

export interface CourseModule {
  id: string;
  course_id: string;
  title: string;
  position: number;
  summary: string | null;
  lessons: Lesson[];
}

export interface Course {
  id: string;
  title: string;
  description: string;
  subject_tag: string;
  difficulty: DifficultyLevel;
  is_published: boolean;
}

export interface CourseDetail extends Course {
  modules: CourseModule[];
}

export interface LearningPathItem {
  id: string;
  learning_path_id: string;
  lesson_id: string;
  lesson_title: string;
  estimated_minutes: number;
  position: number;
  item_type: string;
  is_optional: boolean;
  is_completed: boolean;
}

export interface LearningPath {
  id: string;
  user_id: string;
  title: string;
  goal: string;
  status: PathStatus;
  total_days: number;
  daily_minutes: number;
  created_at: string;
  total_items: number;
  completed_items: number;
  completion_pct: number;
}

export interface LearningPathDetail extends LearningPath {
  items: LearningPathItem[];
}

export interface AILearningPathGenerateResponse {
  learning_path: LearningPathDetail;
  ai_overview: string;
  weekly_milestones: string[];
  study_tips: string[];
}

export interface CourseProgressSummary {
  course_id: string;
  course_title: string;
  total_lessons: number;
  completed_lessons: number;
  completion_pct: number;
}

export interface PathProgressSummary {
  path_id: string;
  title: string;
  total_items: number;
  completed_items: number;
  completion_pct: number;
}

export interface DashboardProgress {
  total_lessons_available: number;
  completed_lessons: number;
  in_progress_lessons: number;
  overall_completion_pct: number;
  total_time_spent_seconds: number;
  total_time_spent_minutes: number;
  courses_progress: CourseProgressSummary[];
  active_paths_progress: PathProgressSummary[];
}

export interface QuizQuestion {
  id: string;
  question: string;
  question_type: QuestionType;
  options: string[] | null;
  position: number;
  topic_tag: string | null;
}

export interface Quiz {
  id: string;
  title: string;
  topic: string;
  difficulty: DifficultyLevel;
  question_count: number;
  lesson_id: string | null;
  created_at: string;
}

export interface QuizDetail extends Quiz {
  questions: QuizQuestion[];
}

export interface QuizAnswerResult {
  question_id: string;
  user_answer: string;
  is_correct: boolean;
  correct_answer: string;
  explanation: string | null;
  ai_confidence: number | null;
  ai_feedback: string | null;
}

export interface QuizAttempt {
  id: string;
  quiz_id: string;
  user_id: string;
  score: number;
  total_questions: number;
  correct_count: number;
  time_seconds: number;
  is_exam_mode: boolean;
  submitted_at: string;
  answers: QuizAnswerResult[];
}

export interface AILessonExplainResponse {
  lesson_id: string;
  lesson_title: string;
  style: AIExplanationStyle;
  explanation: string;
  key_takeaways: string[];
  code_example: string | null;
  suggested_followups: string[];
}

export interface AITutorChatMessage {
  role: 'user' | 'assistant';
  content: string;
}

export interface AITutorChatResponse {
  reply: string;
  socratic_question: string | null;
  suggested_topics: string[];
}

export interface Badge {
  id: string;
  name: string;
  description: string;
  icon: string;
  xp_reward: number;
  criteria_type: string;
  criteria_threshold: number;
  is_unlocked: boolean;
  unlocked_at: string | null;
}

export interface GamificationProfile {
  user_id: string;
  total_xp: number;
  current_level: number;
  current_level_base_xp: number;
  next_level_xp: number;
  xp_for_next_level: number;
  level_progress_percentage: number;
  current_streak: number;
  longest_streak: number;
  last_active_date: string | null;
  unlocked_badges_count: number;
  total_badges_count: number;
  recent_badges: Badge[];
}

export interface LeaderboardEntry {
  rank: number;
  user_id: string;
  full_name: string;
  total_xp: number;
  current_level: number;
  current_streak: number;
  badges_count: number;
}

export interface LeaderboardResponse {
  entries: LeaderboardEntry[];
  user_rank: number | null;
  user_entry: LeaderboardEntry | null;
}

export interface Flashcard {
  id: string;
  deck_id: string;
  front: string;
  back: string;
  hint: string | null;
  key_concept: string | null;
  box: number;
  review_count: number;
  correct_count: number;
  last_reviewed_at: string | null;
  mastery_status: MasteryStatus;
  created_at: string;
}

export interface FlashcardDeck {
  id: string;
  user_id: string;
  lesson_id: string | null;
  title: string;
  description: string | null;
  topic: string;
  card_count: number;
  is_public: boolean;
  mastered_count: number;
  learning_count: number;
  new_count: number;
  created_at: string;
  updated_at: string;
}

export interface FlashcardDeckDetail extends FlashcardDeck {
  cards: Flashcard[];
}

export interface StudySessionResponse {
  deck_id: string;
  total_reviewed: number;
  promoted_count: number;
  demoted_count: number;
  newly_mastered_count: number;
  xp_awarded: number;
}

export interface ReviewItem {
  id: string;
  question_id: string;
  topic_tag: string | null;
  interval_days: number;
  repetitions: number;
  ease_factor: number;
  next_review_at: string;
  last_reviewed_at: string | null;
  consecutive_correct: number;
  question: {
    id: string;
    question: string;
    question_type: QuestionType;
    options: string[] | null;
    topic_tag: string | null;
  };
}

export interface ReviewQueueResponse {
  due_count: number;
  total_tracked_count: number;
  weak_topics: { topic: string; missed_count: number }[];
  items: ReviewItem[];
}

export interface ReviewResultResponse {
  item_id: string;
  is_correct: boolean;
  correct_answer: string;
  explanation: string | null;
  new_interval_days: number;
  new_repetitions: number;
  next_review_at: string;
}

export interface CodeIssue {
  line_number: number | null;
  severity: CodeIssueSeverity;
  message: string;
  suggestion: string;
}

export interface CodeSubmission {
  id: string;
  user_id: string;
  lesson_id: string | null;
  title: string;
  language: string;
  source_code: string;
  score: number;
  is_passed: boolean;
  time_complexity: string | null;
  space_complexity: string | null;
  review_summary: string;
  strengths: string[];
  issues: CodeIssue[];
  refactored_code: string | null;
  created_at: string;
}

export interface CodingExercise {
  title: string;
  description: string;
  difficulty: DifficultyLevel;
  starter_code: string;
  test_cases: {
    name: string;
    input_description: string;
    expected_output: string;
    is_hidden: boolean;
  }[];
  hints: string[];
}

export interface StudyNoteSummary {
  id: string;
  user_id: string;
  lesson_id: string | null;
  course_id: string | null;
  title: string;
  tags: string[];
  is_pinned: boolean;
  is_ai_generated: boolean;
  created_at: string;
  updated_at: string;
}

export interface StudyNote extends StudyNoteSummary {
  content: string;
  cheat_sheet: string | null;
}

export interface InterviewTurn {
  id: string;
  turn_index: number;
  interviewer_question: string;
  question_focus: string;
  user_answer: string | null;
  feedback: string | null;
  score: number | null;
  ideal_answer: string | null;
  key_points_covered: string[];
  key_points_missed: string[];
  created_at: string;
  answered_at: string | null;
}

export interface InterviewSessionSummary {
  id: string;
  title: string;
  target_role: string;
  topic: string;
  difficulty: DifficultyLevel;
  persona: InterviewPersona;
  status: InterviewStatus;
  total_questions: number;
  current_question_index: number;
  overall_score: number | null;
  verdict: InterviewVerdict | null;
  created_at: string;
  completed_at: string | null;
}

export interface InterviewSessionDetail extends InterviewSessionSummary {
  user_id: string;
  technical_score: number | null;
  communication_score: number | null;
  problem_solving_score: number | null;
  summary_feedback: string | null;
  strengths: string[];
  improvements: string[];
  recommended_topics: string[];
  turns: InterviewTurn[];
}

export interface FocusDistraction {
  id: string;
  session_id: string;
  description: string;
  logged_at: string;
}

export interface FocusSessionSummary {
  id: string;
  title: string;
  topic: string;
  session_type: FocusSessionType;
  status: FocusSessionStatus;
  target_duration_minutes: number;
  actual_duration_minutes: number;
  distraction_count: number;
  focus_rating: number | null;
  ai_efficiency_score: number | null;
  started_at: string;
  completed_at: string | null;
}

export interface FocusSessionDetail extends FocusSessionSummary {
  user_id: string;
  lesson_id: string | null;
  course_id: string | null;
  user_notes: string | null;
  ai_accomplishments_summary: string | null;
  ai_cognitive_load: string | null;
  ai_retention_advice: string | null;
  ai_recommended_next_action: string | null;
  paused_at: string | null;
  resumed_at: string | null;
  distractions: FocusDistraction[];
}

export interface FocusAnalytics {
  total_focus_minutes: number;
  total_sessions_completed: number;
  total_distractions: number;
  average_focus_rating: number;
  average_efficiency_score: number;
  pomodoro_count: number;
  deep_work_count: number;
  current_active_session_id: string | null;
}

export interface DiscussionReply {
  id: string;
  thread_id: string;
  user_id: string | null;
  author_name: string | null;
  body: string;
  code_snippet: string | null;
  is_ai_generated: boolean;
  is_accepted: boolean;
  upvotes_count: number;
  created_at: string;
  updated_at: string;
}

export interface DiscussionThreadSummary {
  id: string;
  user_id: string;
  author_name: string | null;
  lesson_id: string | null;
  course_id: string | null;
  title: string;
  topic: string;
  tags: string[];
  status: ThreadStatus;
  accepted_reply_id: string | null;
  upvotes_count: number;
  reply_count: number;
  created_at: string;
  updated_at: string;
}

export interface DiscussionThreadDetail extends DiscussionThreadSummary {
  body: string;
  replies: DiscussionReply[];
}

export interface PortfolioEvidence {
  completed_lessons_count: number;
  quizzes_attempted_count: number;
  average_quiz_score: number;
  code_submissions_passed: number;
  mock_interviews_completed: number;
  deep_work_minutes: number;
  top_topics: string[];
}

export interface PortfolioSummary {
  id: string;
  title: string;
  target_role: string;
  showcase_type: ShowcaseType;
  headline: string;
  is_public: boolean;
  created_at: string;
}

export interface PortfolioItem extends PortfolioSummary {
  user_id: string;
  summary: string;
  star_situation: string | null;
  star_task: string | null;
  star_action: string | null;
  star_result: string | null;
  resume_bullets: string[];
  verified_skills: string[];
  evidence_snapshot: Record<string, unknown>;
  updated_at: string;
}

export interface NotificationItem {
  id: string;
  user_id: string;
  title: string;
  message: string;
  notification_type: NotificationType;
  action_url: string | null;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
}

export interface NotificationListResponse {
  items: NotificationItem[];
  total: number;
  unread_count: number;
}

export interface AdminPlatformStats {
  total_users: number;
  active_users: number;
  total_courses: number;
  published_courses: number;
  total_lessons: number;
  total_quizzes: number;
  total_badges: number;
  total_discussion_threads: number;
  total_focus_minutes_logged: number;
}

export interface VoiceTurnLatency {
  turn_index: number;
  vad_eot_ms: number;
  stt_final_ms: number;
  llm_ttft_ms: number;
  tts_first_byte_ms: number;
  mouth_to_ear_ms: number;
  interrupted_by_barge_in: boolean;
  recorded_at: string;
}

export interface VoiceLatencySummary {
  session_id: string;
  total_turns: number;
  barge_in_count: number;
  p50_mouth_to_ear_ms: number;
  p95_mouth_to_ear_ms: number;
  p50_llm_ttft_ms: number;
  p95_llm_ttft_ms: number;
  p50_tts_first_byte_ms: number;
  turns: VoiceTurnLatency[];
}

export interface WebRTCTokenResponse {
  session_id: string;
  mode: 'gemini_live_webrtc' | 'websocket_duplex';
  model: string;
  ws_path: string;
  interaction_id: string | null;
  auth_token: string | null;
  expires_in_seconds: number;
}

export interface AITelemetrySummary {
  total_requests: number;
  cache_hits: number;
  cache_hit_rate_pct: number;
  p50_ttft_ms: number;
  p95_ttft_ms: number;
  total_tokens: number;
  total_estimated_cost_usd: number;
}

export interface RAGDocumentSummary {
  document_id: string;
  title: string;
  source_type: string;
  chunk_count: number;
  created_at: string;
}

export interface RAGChunkCitation {
  citation_index: number;
  chunk_id: string;
  document_id: string;
  document_title: string;
  chunk_index: number;
  excerpt: string;
  bm25_score: number;
  vector_score: number;
  rrf_score: number;
}

export interface RAGQueryResponse {
  query: string;
  answer: string;
  faithfulness_score: number;
  citations: RAGChunkCitation[];
}

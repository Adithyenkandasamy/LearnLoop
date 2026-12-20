import type {
  CourseProgressSummaryDTO,
  DailyLearningSessionDTO,
  DailyMinutesPointDTO,
  LessonDTO,
  NoteDTO,
  QuizAttemptDTO,
  StreakFreezeDTO,
} from './apiTypes';

export interface LessonDetailDTO extends LessonDTO {
  topic_title: string | null;
  topic_summary: string | null;
  learning_objectives: string[];
  key_terms: string[];
  ai_notes: NoteDTO[];
  user_notes: NoteDTO[];
  quiz_summary: {
    quiz_id: string;
    title: string;
    attempt_count: number;
    best_score_pct: number | null;
    latest_score_pct: number | null;
  } | null;
  transcript: {
    transcript_id: string;
    source: string;
    language: string;
    has_timestamps: boolean;
    segment_count: number;
  } | null;
}

export interface PublicQuizQuestionDTO {
  id: string;
  quiz_id: string;
  order_index: number;
  question_type: 'multiple_choice' | 'true_false' | 'short_answer';
  prompt: string;
  options: string[];
}

export interface PublicQuizDTO {
  id: string;
  course_id: string;
  topic_id: string | null;
  lesson_id: string | null;
  title: string;
  description: string | null;
  difficulty: string;
  is_ai_generated: boolean;
  questions: PublicQuizQuestionDTO[];
  attempts: QuizAttemptDTO[];
}

export interface QuizQuestionResultDTO {
  question_id: string;
  prompt: string;
  submitted_answer: string;
  correct_answer: string;
  is_correct: boolean;
  explanation: string;
  evidence_quote: string | null;
  evidence_timestamp_seconds: number | null;
}

export interface QuizSubmitResultDTO {
  attempt: QuizAttemptDTO;
  passed: boolean;
  results: QuizQuestionResultDTO[];
}

export interface WeeklyCalendarCellDTO {
  local_date: string;
  weekday: number;
  watched_minutes: number;
  goal_met: boolean;
  frozen: boolean;
  is_today: boolean;
}

export interface StreakSummaryResponseDTO {
  current_streak: number;
  longest_streak: number;
  total_learning_days: number;
  today_local_date: string;
  today_watched_minutes: number;
  daily_goal_minutes: number;
  daily_goal_progress_pct: number;
  today_goal_met: boolean;
  weekly_days_completed: number;
  weekly_goal_days: number;
  weekly_target_met: boolean;
  last_completed_date: string | null;
  freeze_available: boolean;
  freeze_notice: string | null;
  recent_freezes: StreakFreezeDTO[];
  weekly_calendar: WeeklyCalendarCellDTO[];
  heatmap_days: DailyLearningSessionDTO[];
}

export interface CourseProgressDTO {
  course_id: string;
  total_duration_seconds: number;
  unique_watched_seconds: number;
  completion_pct: number;
  lessons_completed: number;
  lessons_total: number;
  videos: Array<{
    video_id: string;
    unique_watched_seconds: number;
    coverage_pct: number;
    is_completed: boolean;
    last_position_seconds: number;
  }>;
}

export interface HeartbeatResponseDTO {
  accepted: boolean;
  is_duplicate: boolean;
  credited_seconds: number;
  capped_playback_rate?: number;
  goal_met_today?: boolean;
  current_streak?: number;
}

export interface AnalyticsResponseDTO {
  total_hours: number;
  total_unique_watched_minutes: number;
  total_courses: number;
  active_courses: number;
  completed_courses: number;
  total_lessons_completed: number;
  topics_mastered: number;
  avg_daily_study_minutes: number;
  total_quizzes_attempted: number;
  average_quiz_score_pct: number | null;
  current_streak: number;
  longest_streak: number;
  total_learning_days: number;
  weekly_goal_days: number;
  weekly_days_completed: number;
  weekly_activity: Array<{ local_date: string; watched_minutes: number; goal_met: boolean }>;
  daily_trend: DailyMinutesPointDTO[];
  courses: CourseProgressSummaryDTO[];
  quiz_performance_by_topic: Array<{
    topic_id: string;
    course_id: string;
    topic_title: string;
    best_score_pct: number;
    is_completed: boolean;
    mastered: boolean;
  }>;
}

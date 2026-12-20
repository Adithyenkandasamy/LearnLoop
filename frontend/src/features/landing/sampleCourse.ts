import type { LectureTapeSegment } from '@/components/learn';
import type { StreakDayCell } from '@/types';

export const SAMPLE_COURSE_LABEL = 'Sample course';

export const SAMPLE_COURSE_META = {
  title: 'Practical Neural Networks & Backpropagation',
  channel: 'University Open Lecture',
  totalDurationSeconds: 16500, // 4h 35m
  dailyTargetMinutes: 60,
  completedLessons: 3,
  totalLessons: 8,
  currentStreak: 11,
  todayMinutes: 48,
  dailyGoalMinutes: 60,
} as const;

export const SAMPLE_TAPE_SEGMENTS: LectureTapeSegment[] = [
  {
    id: 't1',
    title: 'Perceptrons & linear boundaries',
    startSeconds: 0,
    endSeconds: 1440, // 24m
    dayNumber: 1,
    isCompleted: true,
  },
  {
    id: 't2',
    title: 'Activation functions & nonlinearity',
    startSeconds: 1440,
    endSeconds: 2640, // 20m (total 44m)
    dayNumber: 1,
    isCompleted: true,
  },
  {
    id: 't3',
    title: 'Chain rule & computational graphs',
    startSeconds: 2640,
    endSeconds: 4500, // 31m (Day 1 = 75m — kept intact past 60m target)
    dayNumber: 1,
    isCompleted: true,
  },
  {
    id: 't4',
    title: 'Reverse-mode backpropagation',
    startSeconds: 4500,
    endSeconds: 6780, // 38m
    dayNumber: 2,
  },
  {
    id: 't5',
    title: 'Loss functions & cross-entropy',
    startSeconds: 6780,
    endSeconds: 8340, // 26m (Day 2 = 64m)
    dayNumber: 2,
  },
  {
    id: 't6',
    title: 'Gradient descent & learning rates',
    startSeconds: 8340,
    endSeconds: 10980, // 44m
    dayNumber: 3,
  },
  {
    id: 't7',
    title: 'Batching, momentum & Adam',
    startSeconds: 10980,
    endSeconds: 12960, // 33m (Day 3 = 77m)
    dayNumber: 3,
  },
  {
    id: 't8',
    title: 'Regularization, dropout & evaluation',
    startSeconds: 12960,
    endSeconds: 16500, // 59m (Day 4 = 59m)
    dayNumber: 4,
  },
];

export interface SampleDay {
  dayNumber: number;
  title: string;
  totalDurationSeconds: number;
  targetDurationSeconds: number;
  itemCount: number;
  isCompleted?: boolean;
  isToday?: boolean;
  overflowNote?: string | null;
}

export const SAMPLE_DAYS: SampleDay[] = [
  {
    dayNumber: 1,
    title: 'Perceptrons, activations & chain rule',
    totalDurationSeconds: 4500,
    targetDurationSeconds: 3600,
    itemCount: 3,
    isCompleted: true,
    overflowNote: 'Runs 15 min over target to keep Chain rule & graphs intact.',
  },
  {
    dayNumber: 2,
    title: 'Backpropagation & loss functions',
    totalDurationSeconds: 3840,
    targetDurationSeconds: 3600,
    itemCount: 2,
    isToday: true,
  },
  {
    dayNumber: 3,
    title: 'Optimization & adaptive step sizes',
    totalDurationSeconds: 4620,
    targetDurationSeconds: 3600,
    itemCount: 2,
    overflowNote: 'Runs 17 min over target rather than splitting momentum mid-proof.',
  },
  {
    dayNumber: 4,
    title: 'Regularization & model evaluation',
    totalDurationSeconds: 3540,
    targetDurationSeconds: 3600,
    itemCount: 1,
  },
];

export interface SampleNoteItem {
  id: string;
  term: string;
  body: string;
  timestampSeconds: number;
}

export const SAMPLE_NOTES: SampleNoteItem[] = [
  {
    id: 'n1',
    term: 'Computational graph',
    body: 'Represents each matrix multiply and activation as a node so local derivatives compose predictably.',
    timestampSeconds: 2912,
  },
  {
    id: 'n2',
    term: 'Vanishing gradients',
    body: 'Repeatedly multiplying slopes below 0.25 shrinks early-layer updates toward zero in deep stacks.',
    timestampSeconds: 5140,
  },
  {
    id: 'n3',
    term: 'Cross-entropy loss',
    body: 'Penalizes confident wrong predictions logarithmically, keeping gradients steep during early training.',
    timestampSeconds: 7025,
  },
];

export interface SampleQuizItem {
  prompt: string;
  options: string[];
  correctIndex: number;
  evidenceSeconds: number;
  explanation: string;
}

export const SAMPLE_QUIZ: SampleQuizItem = {
  prompt: 'Why does reverse-mode autodiff reuse intermediate node values from the forward pass?',
  options: [
    'To avoid recomputing local derivatives along shared upstream paths',
    'To replace matrix multiplication with sorting during updates',
    'To eliminate the need for a loss function at the output layer',
  ],
  correctIndex: 0,
  evidenceSeconds: 4865,
  explanation:
    'Caching activations lets the backward pass multiply each upstream gradient by the local slope in one sweep.',
};

// Deterministic 12-week heatmap (84 days) — no randomness so renders stay stable.
const PATTERN_LEVELS: ReadonlyArray<0 | 1 | 2 | 3 | 4> = [
  0, 1, 2, 0, 3, 2, 1, 0, 2, 3, 4, 2, 1, 0,
  1, 2, 3, 2, 0, 1, 2, 3, 4, 3, 2, 1, 0, 2,
  2, 3, 4, 3, 2, 1, 0, 2, 3, 2, 1, 3, 4, 2,
  0, 1, 2, 3, 2, 1, 2, 3, 4, 3, 2, 3, 4, 2,
  1, 0, 2, 3, 4, 3, 2, 1, 2, 3, 2, 4, 3, 2,
  1, 2, 3, 4, 2, 3, 3, 4, 2, 3, 4, 3, 4, 3,
];

function buildSampleHeatmap(): StreakDayCell[] {
  const anchor = new Date(2026, 11, 19); // Fixed reference date for deterministic sample display
  const total = PATTERN_LEVELS.length;

  return PATTERN_LEVELS.map((level, idx) => {
    const d = new Date(anchor);
    d.setDate(anchor.getDate() - (total - 1 - idx));
    const yyyy = d.getFullYear();
    const mm = String(d.getMonth() + 1).padStart(2, '0');
    const dd = String(d.getDate()).padStart(2, '0');
    const isToday = idx === total - 1;
    const freezeUsed = idx === 57; // One automatic freeze example
    const watchedMinutes = level === 0 ? 0 : level * 16 + (isToday ? 0 : 4);

    return {
      local_date: `${yyyy}-${mm}-${dd}`,
      watched_minutes: watchedMinutes,
      goal_minutes: 60,
      level,
      met_goal: level >= 3,
      freeze_used: freezeUsed,
      is_today: isToday,
    };
  });
}

export const SAMPLE_STREAK_HEATMAP: StreakDayCell[] = buildSampleHeatmap();
export const SAMPLE_COMPACT_HEATMAP: StreakDayCell[] = SAMPLE_STREAK_HEATMAP.slice(-42);

export const SAMPLE_EQUAL_CUT_SECONDS = 3600;
export const SAMPLE_SPLIT_CONFLICTS = [
  {
    cutLabel: '60:00',
    topicTitle: 'Chain rule & computational graphs',
    rangeLabel: '44:00 – 75:00',
    note: 'Cuts 16 minutes into the derivation, leaving 15 minutes stranded on Day 2.',
  },
  {
    cutLabel: '120:00',
    topicTitle: 'Loss functions & cross-entropy',
    rangeLabel: '113:00 – 139:00',
    note: 'Breaks right before the softmax gradient simplification.',
  },
];

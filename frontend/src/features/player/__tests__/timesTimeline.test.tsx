import '@testing-library/jest-dom/vitest';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import type { LessonDetailDTO, NoteDTO } from '@/hooks';
import { NotesPanel } from '../NotesPanel';
import { TimelineEntryCard } from '../TimelineEntryCard';
import {
  buildLessonTimeline,
  computeDurationSeconds,
  createTimelineEntry,
  formatTimelineDuration,
  parseTimelineInput,
} from '../timesTimeline';

function makeNote(overrides: Partial<NoteDTO> & Pick<NoteDTO, 'id' | 'title'>): NoteDTO {
  return {
    user_id: 'u-1',
    course_id: 'c-1',
    video_id: 'v-1',
    topic_id: 't-1',
    lesson_id: 'l-1',
    content_markdown: 'Sample note content.',
    key_terms: [],
    timestamp_seconds: 0,
    is_ai_generated: true,
    is_pinned: false,
    created_at: '2026-12-23T00:00:00Z',
    updated_at: '2026-12-23T00:00:00Z',
    ...overrides,
  };
}

function makeLesson(overrides: Partial<LessonDetailDTO> = {}): LessonDetailDTO {
  return {
    id: 'l-1',
    user_id: 'u-1',
    course_id: 'c-1',
    video_id: 'v-1',
    topic_id: 't-1',
    subtopic_id: null,
    title: 'Sample Lesson',
    order_index: 0,
    start_seconds: 38442, // 10:40:42
    end_seconds: 41110, // 11:25:10
    duration_seconds: 2668,
    part_label: null,
    watch_coverage_pct: 0,
    is_completed: false,
    created_at: '2026-12-23T00:00:00Z',
    updated_at: '2026-12-23T00:00:00Z',
    topic_title: 'Topic',
    topic_summary: null,
    learning_objectives: [],
    key_terms: [],
    ai_notes: [],
    user_notes: [],
    quiz_summary: null,
    transcript: null,
    ...overrides,
  };
}

function renderNotesPanel(props: {
  lesson: LessonDetailDTO;
  currentTime?: number;
  onSeek?: (seconds: number) => void;
}) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  const onSeek = props.onSeek ?? vi.fn();

  const view = render(
    <QueryClientProvider client={queryClient}>
      <NotesPanel
        courseId="c-1"
        lesson={props.lesson}
        currentTime={props.currentTime ?? 0}
        mode="timestamps"
        onSeek={onSeek}
      />
    </QueryClientProvider>,
  );

  return { ...view, onSeek };
}

function hmsToSeconds(hms: string): number {
  const [h, m, s] = hms.split(':').map(Number);
  return h! * 3600 + m! * 60 + s!;
}

describe('timesTimeline helpers', () => {
  it('formats durations matching user examples (10:40:42 -> 11:25:10 = 44m, 10:40:42 -> 10:55:18 = 15m)', () => {
    const first = createTimelineEntry({
      id: 'ex-1',
      title: 'Lesson start',
      start: hmsToSeconds('10:40:42'),
      end: hmsToSeconds('11:25:10'),
    });
    expect(first.valid).toBe(true);
    expect(first.start.label).toBe('10:40:42');
    expect(first.end?.label).toBe('11:25:10');
    expect(first.durationSeconds).toBe(2668);
    expect(first.durationLabel).toBe('44m');

    const second = createTimelineEntry({
      id: 'ex-2',
      title: 'Topic segment',
      start: hmsToSeconds('10:40:42'),
      end: hmsToSeconds('10:55:18'),
    });
    expect(second.valid).toBe(true);
    expect(second.start.label).toBe('10:40:42');
    expect(second.end?.label).toBe('10:55:18');
    expect(second.durationSeconds).toBe(876);
    expect(second.durationLabel).toBe('15m');
  });

  it('formats zero, sub-minute, and multi-hour durations cleanly', () => {
    expect(formatTimelineDuration(0)).toBe('0m');
    expect(formatTimelineDuration(0.8)).toBe('0m');
    expect(formatTimelineDuration(45)).toBe('45s');
    expect(formatTimelineDuration(59)).toBe('59s');
    expect(formatTimelineDuration(60)).toBe('1m');
    expect(formatTimelineDuration(3570)).toBe('1h'); // 59m30s rounds to 60m -> 1h
    expect(formatTimelineDuration(3600)).toBe('1h');
    expect(formatTimelineDuration(4500)).toBe('1h 15m');
    expect(formatTimelineDuration(-5)).toBeNull();
    expect(formatTimelineDuration(Number.NaN)).toBeNull();
  });

  it('keeps zero-duration entries visible with durationLabel "0m"', () => {
    const entry = createTimelineEntry({
      id: 'zero',
      title: 'Instant marker',
      start: 120,
      end: 120,
    });
    expect(entry.valid).toBe(true);
    expect(entry.isLive).toBe(false);
    expect(entry.durationSeconds).toBe(0);
    expect(entry.durationLabel).toBe('0m');
  });

  it('marks missing end timestamp as LIVE', () => {
    const withNull = createTimelineEntry({ id: 'live-1', title: 'Live', start: 60, end: null });
    expect(withNull.isLive).toBe(true);
    expect(withNull.end).toBeNull();
    expect(withNull.durationSeconds).toBeNull();
    expect(withNull.durationLabel).toBeNull();
    expect(withNull.valid).toBe(true);

    const withUndefined = createTimelineEntry({ id: 'live-2', title: 'Live 2', start: 60 });
    expect(withUndefined.isLive).toBe(true);
    expect(withUndefined.end).toBeNull();
  });

  it('handles midnight crossings with full ISO strings and Date objects', () => {
    const isoMinutes = createTimelineEntry({
      id: 'midnight-1',
      title: 'Late session',
      start: '2026-12-23T23:45:00Z',
      end: '2026-12-24T00:30:00Z',
    });
    expect(isoMinutes.valid).toBe(true);
    expect(isoMinutes.start.label).toBe('23:45:00');
    expect(isoMinutes.end?.label).toBe('00:30:00');
    expect(isoMinutes.durationSeconds).toBe(2700);
    expect(isoMinutes.durationLabel).toBe('45m');

    const isoSeconds = createTimelineEntry({
      id: 'midnight-2',
      title: 'Across midnight seconds',
      start: '2026-12-23T23:59:30Z',
      end: '2026-12-24T00:00:15Z',
    });
    expect(isoSeconds.valid).toBe(true);
    expect(isoSeconds.start.label).toBe('23:59:30');
    expect(isoSeconds.end?.label).toBe('00:00:15');
    expect(isoSeconds.durationSeconds).toBe(45);
    expect(isoSeconds.durationLabel).toBe('45s');

    const dateObjects = createTimelineEntry({
      id: 'midnight-3',
      title: 'Date crossing',
      start: new Date('2026-12-23T23:50:10Z'),
      end: new Date('2026-12-24T00:05:20Z'),
    });
    expect(dateObjects.valid).toBe(true);
    expect(dateObjects.durationSeconds).toBe(910);
    expect(dateObjects.durationLabel).toBe('15m');
  });

  it('gracefully handles invalid timestamps and inverted ranges without throwing', () => {
    const badValues = [
      Number.NaN,
      Number.POSITIVE_INFINITY,
      Number.NEGATIVE_INFINITY,
      -10,
      '',
      '   ',
      'not-a-timestamp',
      new Date('invalid'),
    ];

    for (const bad of badValues) {
      const parsed = parseTimelineInput(bad);
      expect(parsed.valid).toBe(false);
      expect(parsed.label).toBe('--:--');
    }

    const invertedNumeric = createTimelineEntry({
      id: 'inv-num',
      title: 'Inverted seconds',
      start: 500,
      end: 100,
    });
    expect(invertedNumeric.valid).toBe(false);
    expect(invertedNumeric.durationSeconds).toBeNull();
    expect(invertedNumeric.durationLabel).toBeNull();
    expect(invertedNumeric.end?.label).toBe('--:--');

    const invertedIso = createTimelineEntry({
      id: 'inv-iso',
      title: 'Inverted ISO',
      start: '2026-12-24T00:30:00Z',
      end: '2026-12-23T23:45:00Z',
    });
    expect(invertedIso.valid).toBe(false);
    expect(invertedIso.durationSeconds).toBeNull();
    expect(invertedIso.end?.label).toBe('--:--');

    const mismatched = computeDurationSeconds(
      parseTimelineInput(120),
      parseTimelineInput('2026-12-24T00:00:00Z'),
    );
    expect(mismatched).toBeNull();
  });

  it('builds ordered lesson timelines merging AI and user notes and sorting invalid last', () => {
    const lesson = makeLesson({
      start_seconds: 100,
      end_seconds: 500,
      ai_notes: [
        makeNote({ id: 'ai-2', title: 'Second', timestamp_seconds: 300 }),
        makeNote({ id: 'ai-null', title: 'Unstamped', timestamp_seconds: null }),
        makeNote({ id: 'ai-bad', title: 'Bad', timestamp_seconds: -5 }),
      ],
      user_notes: [
        makeNote({ id: 'u-1', title: 'First', timestamp_seconds: 200, is_ai_generated: false }),
      ],
    });

    const entries = buildLessonTimeline(lesson);
    expect(entries.map((e) => e.id)).toEqual(['lesson-start', 'u-1', 'ai-2', 'ai-bad']);
    expect(entries[0]).toMatchObject({ title: 'Lesson start', durationSeconds: 400 });
    expect(entries[1]).toMatchObject({ title: 'First', durationSeconds: 100 });
    expect(entries[2]).toMatchObject({ title: 'Second', durationSeconds: 200 });
    expect(entries[3]).toMatchObject({ title: 'Bad', valid: false, isLive: true });
    expect(entries[3]?.start.label).toBe('--:--');
  });

  it('keeps Lesson start LIVE when lesson end_seconds is missing or earlier than start_seconds', () => {
    const lesson = makeLesson({ start_seconds: 300, end_seconds: 100 });
    const [first] = buildLessonTimeline(lesson);
    expect(first?.title).toBe('Lesson start');
    expect(first?.isLive).toBe(true);
    expect(first?.durationLabel).toBeNull();
  });
});

describe('TimelineEntryCard', () => {
  it('renders duration badge for user example ranges and "0m" for zero-duration events', () => {
    const ex1 = createTimelineEntry({
      id: 'ex-1',
      title: 'Lesson start',
      start: hmsToSeconds('10:40:42'),
      end: hmsToSeconds('11:25:10'),
    });
    const ex2 = createTimelineEntry({
      id: 'ex-2',
      title: 'Checkpoint',
      start: hmsToSeconds('10:40:42'),
      end: hmsToSeconds('10:55:18'),
    });
    const zero = createTimelineEntry({
      id: 'zero',
      title: 'Zero duration marker',
      start: 600,
      end: 600,
    });

    const { rerender } = render(<TimelineEntryCard entry={ex1} />);
    expect(screen.getByText('44m')).toBeInTheDocument();

    rerender(<TimelineEntryCard entry={ex2} />);
    expect(screen.getByText('15m')).toBeInTheDocument();

    rerender(<TimelineEntryCard entry={zero} />);
    expect(screen.getByText('0m')).toBeInTheDocument();
  });

  it('renders LIVE indicator with animated status dot when end timestamp is missing', () => {
    const liveEntry = createTimelineEntry({
      id: 'live',
      title: 'Ongoing segment',
      start: 90,
      end: null,
    });

    render(<TimelineEntryCard entry={liveEntry} />);
    const liveBadge = screen.getByText('LIVE');
    expect(liveBadge).toBeInTheDocument();

    const dot = liveBadge.querySelector('span[aria-hidden="true"]');
    expect(dot).not.toBeNull();
    expect(dot!.className).toMatch(/animate-pulse/);
  });

  it('renders graceful "--:--" fallback without crashing on invalid timestamps', () => {
    const onSeek = vi.fn();
    const invalidEntry = createTimelineEntry({
      id: 'bad',
      title: 'Broken entry',
      start: 'not-a-date',
      end: Number.NaN,
    });

    render(<TimelineEntryCard entry={invalidEntry} onSeek={onSeek} />);
    const fallbacks = screen.getAllByText('--:--');
    expect(fallbacks).toHaveLength(2);
    for (const pill of fallbacks) {
      fireEvent.click(pill);
    }
    expect(onSeek).not.toHaveBeenCalled();
  });

  it('renders midnight-crossing ISO labels as non-interactive pills with exact duration', () => {
    const onSeek = vi.fn();
    const isoEntry = createTimelineEntry({
      id: 'iso',
      title: 'Overnight study',
      start: '2026-12-23T23:45:00Z',
      end: '2026-12-24T00:30:00Z',
    });

    render(<TimelineEntryCard entry={isoEntry} onSeek={onSeek} />);
    expect(screen.getByText('23:45:00')).toBeInTheDocument();
    expect(screen.getByText('00:30:00')).toBeInTheDocument();
    expect(screen.getByText('45m')).toBeInTheDocument();
    expect(screen.queryByRole('button')).not.toBeInTheDocument();
  });

  it('truncates long titles and exposes the full text via the title tooltip attribute', () => {
    const longTitle =
      'Deep Dive into Distributed Consensus Protocols Including Raft Log Replication and Leader Election Edge Cases';
    const entry = createTimelineEntry({
      id: 'long',
      title: longTitle,
      start: 100,
      end: 700,
    });

    render(<TimelineEntryCard entry={entry} />);
    const titleEl = screen.getByText(longTitle);
    expect(titleEl).toHaveClass('truncate');
    expect(titleEl).toHaveAttribute('title', longTitle);
  });

  it('invokes onSeek with exact seconds when start and end timestamp pills are clicked', () => {
    const onSeek = vi.fn();
    const startSec = hmsToSeconds('10:40:42');
    const endSec = hmsToSeconds('11:25:10');
    const entry = createTimelineEntry({
      id: 'seek',
      title: 'Seekable entry',
      start: startSec,
      end: endSec,
    });

    render(<TimelineEntryCard entry={entry} onSeek={onSeek} />);
    fireEvent.click(screen.getByRole('button', { name: 'Jump to 10:40:42' }));
    fireEvent.click(screen.getByRole('button', { name: 'Jump to 11:25:10' }));

    expect(onSeek).toHaveBeenNthCalledWith(1, startSec);
    expect(onSeek).toHaveBeenNthCalledWith(2, endSec);
  });

  it('applies active highlight attributes and accent border when isActive is true', () => {
    const entry = createTimelineEntry({
      id: 'active',
      title: 'Active segment',
      start: 60,
      end: 180,
    });

    const { rerender } = render(<TimelineEntryCard entry={entry} isActive />);
    const card = screen.getByRole('article');
    expect(card).toHaveAttribute('data-active', 'true');
    expect(card).toHaveAttribute('aria-current', 'time');
    expect(card).toHaveClass('border-l-accent');

    rerender(<TimelineEntryCard entry={entry} isActive={false} />);
    expect(card).not.toHaveAttribute('data-active');
    expect(card).not.toHaveAttribute('aria-current');
  });
});

describe('NotesPanel (mode="timestamps")', () => {
  it('renders Lesson start when a lesson has no stamped notes', () => {
    const lesson = makeLesson({ ai_notes: [], user_notes: [] });
    const { container, onSeek } = renderNotesPanel({ lesson, currentTime: 39000 });

    const articles = screen.getAllByRole('article');
    expect(articles).toHaveLength(1);
    expect(within(articles[0]!).getByText('Lesson start')).toBeInTheDocument();
    expect(within(articles[0]!).getByText('44m')).toBeInTheDocument();
    expect(articles[0]).toHaveAttribute('data-active', 'true');

    fireEvent.click(screen.getByRole('button', { name: 'Jump to 10:40:42' }));
    expect(onSeek).toHaveBeenCalledWith(38442);

    const wrapper = container.firstElementChild;
    expect(wrapper).toHaveClass('min-w-0');
  });

  it('highlights the active entry whose range contains currentTime', () => {
    const lesson = makeLesson({
      start_seconds: 100,
      end_seconds: 500,
      ai_notes: [
        makeNote({ id: 'n1', title: 'Intro', timestamp_seconds: 150 }),
        makeNote({ id: 'n2', title: 'Core idea', timestamp_seconds: 300 }),
      ],
    });

    const { rerender } = renderNotesPanel({ lesson, currentTime: 120 });
    const getActiveTitles = () =>
      screen
        .getAllByRole('article')
        .filter((el) => el.getAttribute('data-active') === 'true')
        .map((el) => el.querySelector('p')?.textContent);

    expect(getActiveTitles()).toEqual(['Lesson start']);

    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
    });
    rerender(
      <QueryClientProvider client={queryClient}>
        <NotesPanel
          courseId="c-1"
          lesson={lesson}
          currentTime={200}
          mode="timestamps"
          onSeek={vi.fn()}
        />
      </QueryClientProvider>,
    );
    expect(getActiveTitles()).toEqual(['Intro']);

    rerender(
      <QueryClientProvider client={queryClient}>
        <NotesPanel
          courseId="c-1"
          lesson={lesson}
          currentTime={350}
          mode="timestamps"
          onSeek={vi.fn()}
        />
      </QueryClientProvider>,
    );
    expect(getActiveTitles()).toEqual(['Core idea']);
  });

  it('uses min-w-0, flex-wrap, and no overflow-forcing fixed pixel widths', () => {
    const lesson = makeLesson({
      ai_notes: [
        makeNote({
          id: 'n1',
          title: 'A very long note title that should truncate gracefully inside a narrow sidebar pane',
          timestamp_seconds: 39318, // 10:55:18
        }),
      ],
    });

    const { container } = renderNotesPanel({ lesson, currentTime: 38442 });
    const articles = screen.getAllByRole('article');
    expect(articles.length).toBeGreaterThanOrEqual(2);

    for (const article of articles) {
      expect(article).toHaveClass('min-w-0', 'w-full', 'max-w-full');
      const row = article.querySelector('div.flex-wrap');
      expect(row).not.toBeNull();
      expect(row).toHaveClass('min-w-0', 'flex-wrap');
    }

    const fixedWidthPattern = /\b(?:min-)?w-\[\d+px\]/;
    const allElements = container.querySelectorAll('*');
    for (const el of allElements) {
      expect(el.className).not.toMatch(fixedWidthPattern);
    }
  });
});

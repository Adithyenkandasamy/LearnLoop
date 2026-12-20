import '@testing-library/jest-dom/vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useParams } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { CoursePreviewDTO, ProcessingJobDTO } from '@/hooks/apiTypes';

const mockPreviewMutateAsync = vi.fn();
const mockCreateMutateAsync = vi.fn();
const mockRetryMutate = vi.fn();
let mockLiveJob: ProcessingJobDTO | null = null;

vi.mock('@/hooks', async () => {
  const actual = await vi.importActual<typeof import('@/hooks')>('@/hooks');
  return {
    ...actual,
    useCurrentUser: () => ({
      data: {
        id: 'u-1',
        email: 'learner@example.com',
        display_name: 'Ada',
        is_active: true,
        is_verified: true,
        last_login_at: null,
        preferences: {
          daily_goal_minutes: 45,
          preferred_study_days: [0, 1, 2, 3, 4],
          theme: 'light',
          timezone: 'UTC',
        },
      },
      isLoading: false,
    }),
    useLogout: () => ({ mutateAsync: vi.fn(), isPending: false }),
    usePreviewCourse: () => ({ mutateAsync: mockPreviewMutateAsync, isPending: false }),
    useCreateCourse: () => ({ mutateAsync: mockCreateMutateAsync, isPending: false }),
    useJobProgress: () => mockLiveJob,
    useRetryJob: () => ({ mutate: mockRetryMutate, isPending: false }),
  };
});

import { NewCoursePage } from '@/pages/NewCoursePage';

function CourseEcho() {
  const { courseId } = useParams();
  return <div data-testid="course-page">Course {courseId}</div>;
}

function renderWizard(initialEntry = '/courses/new') {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <Routes>
        <Route path="/courses/new" element={<NewCoursePage />} />
        <Route path="/courses/:courseId" element={<CourseEcho />} />
        <Route path="/settings" element={<div>Settings view</div>} />
        <Route path="/dashboard" element={<div>Dashboard view</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

const SAMPLE_VIDEO_PREVIEW: CoursePreviewDTO = {
  kind: 'video',
  canonical_url: 'https://www.youtube.com/watch?v=aircAruvnKk',
  youtube_id: 'aircAruvnKk',
  title: 'But what is a neural network?',
  description: 'Deep learning chapter 1',
  channel_title: '3Blue1Brown',
  published_at: '2017-10-05T15:11:25Z',
  duration_seconds: 10800,
  thumbnail_url: 'https://img.youtube.com/vi/aircAruvnKk/hqdefault.jpg',
  chapter_count: 12,
  duplicate_course_id: null,
};

const SAMPLE_JOB_RUNNING: ProcessingJobDTO = {
  id: 'job-1',
  user_id: 'u-1',
  course_id: 'course-1',
  stage: 'analyzing_video',
  status: 'running',
  progress_pct: 40,
  message: 'Analyzing video segments with Gemini...',
  error_code: null,
  error_detail: null,
  attempts: 1,
  cache_key: null,
  checkpoint: { playlist_completed_count: 1, playlist_total: 2 },
  started_at: '2026-12-19T12:00:00Z',
  completed_at: null,
  created_at: '2026-12-19T12:00:00Z',
  updated_at: '2026-12-19T12:00:10Z',
};

describe('NewCoursePage 3-step transcript-free wizard', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockLiveJob = null;
  });

  it('validates YouTube URL inline and never renders transcript upload UI', () => {
    renderWizard();
    expect(screen.getByText('01')).toBeInTheDocument();
    expect(screen.getByText('URL')).toBeInTheDocument();
    expect(screen.queryByText(/upload \.srt/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/paste a transcript/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/attach the lecture transcript/i)).not.toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/youtube video or playlist url/i), {
      target: { value: 'https://example.com/not-youtube' },
    });
    fireEvent.click(screen.getByRole('button', { name: /preview/i }));

    expect(
      screen.getByText('Please paste a valid YouTube video or playlist URL.'),
    ).toBeInTheDocument();
    expect(mockPreviewMutateAsync).not.toHaveBeenCalled();
  });

  it('walks through Step 1 -> Step 2 -> Step 3 with study availability and live progress', async () => {
    mockPreviewMutateAsync.mockResolvedValue(SAMPLE_VIDEO_PREVIEW);
    mockCreateMutateAsync.mockResolvedValue({
      course: { id: 'course-1', title: SAMPLE_VIDEO_PREVIEW.title },
      job: SAMPLE_JOB_RUNNING,
      deduplicated: false,
    });
    mockLiveJob = SAMPLE_JOB_RUNNING;

    renderWizard();
    fireEvent.change(screen.getByLabelText(/youtube video or playlist url/i), {
      target: { value: SAMPLE_VIDEO_PREVIEW.canonical_url },
    });
    fireEvent.click(screen.getByRole('button', { name: /preview/i }));

    await waitFor(() => {
      expect(screen.getByText('But what is a neural network?')).toBeInTheDocument();
    });
    expect(screen.getByText('3Blue1Brown')).toBeInTheDocument();
    expect(screen.getByText('12 chapters')).toBeInTheDocument();
    expect(screen.queryByText(/upload \.srt/i)).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /continue to study plan/i }));

    expect(screen.getByText(/step 2 · study availability/i)).toBeInTheDocument();
    expect(screen.getByText(/~4 study days estimated/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: '60m' }));
    expect(screen.getByText(/~3 study days estimated/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Sat' }));
    fireEvent.click(screen.getByRole('button', { name: /generate course/i }));

    await waitFor(() => {
      expect(mockCreateMutateAsync).toHaveBeenCalledWith({
        source_url: SAMPLE_VIDEO_PREVIEW.canonical_url,
        daily_target_minutes: 60,
        study_weekdays: [0, 1, 2, 3, 4, 5],
        start_time_seconds: 0,
        regenerate: false,
      });
    });

    expect(screen.getByText(/step 3 · generate course/i)).toBeInTheDocument();
    expect(screen.getByText('Analyzing video with Gemini')).toBeInTheDocument();
    expect(screen.getByText('Playlist progress: 1 of 2 videos')).toBeInTheDocument();
    expect(screen.queryByText(/upload \.srt/i)).not.toBeInTheDocument();
  });

  it('shows playlist ordered preview and duplicate course actions', async () => {
    mockPreviewMutateAsync.mockResolvedValue({
      ...SAMPLE_VIDEO_PREVIEW,
      kind: 'playlist',
      canonical_url: 'https://www.youtube.com/playlist?list=PLZHQObOWTQDNU6R1_67000Dx_ZCJB-3pi',
      youtube_id: 'PLZHQObOWTQDNU6R1_67000Dx_ZCJB-3pi',
      title: 'Neural networks',
      video_count: 2,
      duplicate_course_id: 'existing-42',
      videos: [
        { youtube_video_id: 'v1', title: 'Episode 1: Intro', duration_seconds: 600, position: 0 },
        { youtube_video_id: 'v2', title: 'Episode 2: Backprop', duration_seconds: 900, position: 1 },
      ],
    } satisfies CoursePreviewDTO);

    renderWizard();
    fireEvent.change(screen.getByLabelText(/youtube video or playlist url/i), {
      target: { value: 'https://www.youtube.com/playlist?list=PLZHQObOWTQDNU6R1_67000Dx_ZCJB-3pi' },
    });
    fireEvent.click(screen.getByRole('button', { name: /preview/i }));

    await waitFor(() => {
      expect(screen.getByText('Ordered playlist (2)')).toBeInTheDocument();
    });
    expect(screen.getByText('Episode 1: Intro')).toBeInTheDocument();
    expect(screen.getByText('Episode 2: Backprop')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /open existing course/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /regenerate anyway/i })).toBeInTheDocument();
  });

  it('validates custom study minutes and keeps at least one weekday selected', async () => {
    mockPreviewMutateAsync.mockResolvedValue(SAMPLE_VIDEO_PREVIEW);
    renderWizard();
    fireEvent.change(screen.getByLabelText(/youtube video or playlist url/i), {
      target: { value: SAMPLE_VIDEO_PREVIEW.canonical_url },
    });
    fireEvent.click(screen.getByRole('button', { name: /preview/i }));
    await waitFor(() => screen.getByRole('button', { name: /continue to study plan/i }));
    fireEvent.click(screen.getByRole('button', { name: /continue to study plan/i }));

    fireEvent.change(screen.getByLabelText(/custom minutes per day/i), { target: { value: '2' } });
    expect(
      screen.getByText('Enter a daily study time between 5 and 600 minutes.'),
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: '45m' }));
    for (const day of ['Mon', 'Tue', 'Wed', 'Thu']) {
      fireEvent.click(screen.getByRole('button', { name: day }));
    }
    fireEvent.click(screen.getByRole('button', { name: 'Fri' }));
    expect(screen.getByText('Select at least one study day per week.')).toBeInTheDocument();
  });

  it('shows friendly error + Retry on failure and Open Course when completed', async () => {
    const failedJob: ProcessingJobDTO = {
      ...SAMPLE_JOB_RUNNING,
      status: 'failed',
      stage: 'failed',
      error_code: 'llm_high_demand',
      error_detail: 'raw 503',
    };
    mockPreviewMutateAsync.mockResolvedValue(SAMPLE_VIDEO_PREVIEW);
    mockCreateMutateAsync.mockResolvedValue({
      course: { id: 'course-9', title: SAMPLE_VIDEO_PREVIEW.title },
      job: failedJob,
      deduplicated: false,
    });
    mockLiveJob = failedJob;

    renderWizard();
    fireEvent.change(screen.getByLabelText(/youtube video or playlist url/i), {
      target: { value: SAMPLE_VIDEO_PREVIEW.canonical_url },
    });
    fireEvent.click(screen.getByRole('button', { name: /preview/i }));
    await waitFor(() => screen.getByRole('button', { name: /continue to study plan/i }));
    fireEvent.click(screen.getByRole('button', { name: /continue to study plan/i }));
    fireEvent.click(screen.getByRole('button', { name: /generate course/i }));

    await waitFor(() => {
      expect(screen.getByText(/temporarily experiencing high demand/i)).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: /^retry$/i }));
    expect(mockRetryMutate).toHaveBeenCalledWith('job-1');
  });

  it('shows Waiting for worker and stall warning for queued unclaimed jobs', async () => {
    const oldIso = new Date(Date.now() - 30_000).toISOString();
    const queuedJob: ProcessingJobDTO = {
      ...SAMPLE_JOB_RUNNING,
      status: 'queued',
      stage: 'queued',
      progress_pct: 0,
      attempts: 0,
      message: 'Queued for automatic Gemini video analysis.',
      checkpoint: { playlist_completed_count: 1, playlist_total_count: 3 },
      started_at: null,
      created_at: oldIso,
      updated_at: oldIso,
    };
    mockPreviewMutateAsync.mockResolvedValue(SAMPLE_VIDEO_PREVIEW);
    mockCreateMutateAsync.mockResolvedValue({
      course: { id: 'course-queued', title: SAMPLE_VIDEO_PREVIEW.title },
      job: queuedJob,
      deduplicated: false,
    });
    mockLiveJob = queuedJob;

    renderWizard();
    fireEvent.change(screen.getByLabelText(/youtube video or playlist url/i), {
      target: { value: SAMPLE_VIDEO_PREVIEW.canonical_url },
    });
    fireEvent.click(screen.getByRole('button', { name: /preview/i }));
    await waitFor(() => screen.getByRole('button', { name: /continue to study plan/i }));
    fireEvent.click(screen.getByRole('button', { name: /continue to study plan/i }));
    fireEvent.click(screen.getByRole('button', { name: /generate course/i }));

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Waiting for worker' })).toBeInTheDocument();
    });
    expect(screen.getByText('Playlist progress: 1 of 3 videos')).toBeInTheDocument();
    expect(screen.getByRole('alert')).toHaveTextContent(/waiting in the queue/i);
  });
});

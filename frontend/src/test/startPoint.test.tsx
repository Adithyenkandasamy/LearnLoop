import '@testing-library/jest-dom/vitest';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { NewCoursePage } from '@/pages/NewCoursePage';

const apiPost = vi.fn();
const apiGet = vi.fn();

vi.mock('@/lib/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/lib/api')>();
  return {
    ...actual,
    api: {
      ...actual.api,
      get: (...args: unknown[]) => apiGet(...args),
      post: (...args: unknown[]) => apiPost(...args),
    },
    getAccessToken: () => 'test-token',
  };
});

function renderPage() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={['/courses/new']}>
        <NewCoursePage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe('Choose Your Starting Point', () => {
  beforeEach(() => {
    apiPost.mockReset();
    apiGet.mockReset();
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(new Response(null, { status: 404 }))));
  });

  it('defaults to beginning and sends start_time_seconds=0', async () => {
    apiPost.mockImplementation((path: string) => {
      if (path === '/courses/preview') {
        return Promise.resolve({
          kind: 'video',
          canonical_url: 'https://www.youtube.com/watch?v=aircAruvnKk',
          youtube_id: 'aircAruvnKk',
          title: '3-Hour Lecture',
          description: 'Full lecture',
          channel_title: 'Channel',
          duration_seconds: 10800,
          thumbnail_url: null,
          duplicate_course_id: null,
        });
      }
      if (path === '/courses') {
        return Promise.resolve({
          course: { id: 'c-1', title: '3-Hour Lecture', status: 'pending' },
          job: {
            id: 'j-1',
            course_id: 'c-1',
            stage: 'queued',
            status: 'queued',
            progress_pct: 0,
            message: 'Queued',
            error_code: null,
            error_detail: null,
            attempts: 0,
          },
          deduplicated: false,
        });
      }
      return Promise.resolve({});
    });

    renderPage();
    expect(screen.getByText('Where would you like to start watching?')).toBeInTheDocument();
    expect(screen.getByLabelText('Start from the beginning')).toBeChecked();
    expect(screen.queryByLabelText('Hours (HH)')).not.toBeInTheDocument();

    fireEvent.change(screen.getByLabelText('YouTube video or playlist URL'), {
      target: { value: 'https://www.youtube.com/watch?v=aircAruvnKk' },
    });
    fireEvent.click(screen.getByRole('button', { name: /preview/i }));
    await screen.findByText('3-Hour Lecture');
    fireEvent.click(screen.getByRole('button', { name: /continue to study plan/i }));
    fireEvent.click(screen.getByRole('button', { name: /generate course/i }));

    await waitFor(() => {
      expect(apiPost).toHaveBeenCalledWith(
        '/courses',
        expect.objectContaining({ start_time_seconds: 0 }),
        { query: { run_worker: true } },
      );
    });
  });

  it('converts 01:25 to 5100s, updates remaining duration, and validates exceeding duration', async () => {
    apiPost.mockImplementation((path: string) => {
      if (path === '/courses/preview') {
        return Promise.resolve({
          kind: 'video',
          canonical_url: 'https://www.youtube.com/watch?v=aircAruvnKk',
          youtube_id: 'aircAruvnKk',
          title: 'Long Lecture',
          description: 'Full lecture',
          channel_title: 'Channel',
          duration_seconds: 7200, // 2h 00m
          thumbnail_url: null,
          duplicate_course_id: null,
        });
      }
      if (path === '/courses') {
        return Promise.resolve({
          course: { id: 'c-2', title: 'Long Lecture', status: 'pending' },
          job: {
            id: 'j-2',
            course_id: 'c-2',
            stage: 'queued',
            status: 'queued',
            progress_pct: 0,
            message: 'Queued',
            error_code: null,
            error_detail: null,
            attempts: 0,
          },
          deduplicated: false,
        });
      }
      return Promise.resolve({});
    });

    renderPage();
    fireEvent.change(screen.getByLabelText('YouTube video or playlist URL'), {
      target: { value: 'https://www.youtube.com/watch?v=aircAruvnKk' },
    });
    fireEvent.click(screen.getByRole('button', { name: /preview/i }));
    await screen.findByText('Long Lecture');

    fireEvent.click(screen.getByLabelText(/already watched some part/i));
    const hoursInput = screen.getByLabelText('Hours (HH)');
    const minutesInput = screen.getByLabelText('Minutes (MM)');

    // 02:00 equals 7200s duration -> inline validation error
    fireEvent.change(hoursInput, { target: { value: '2' } });
    fireEvent.change(minutesInput, { target: { value: '0' } });
    expect(screen.getByRole('alert')).toHaveTextContent(/shorter than the video duration/i);

    // 01:25 -> 5100s valid (35m remaining out of 2h)
    fireEvent.change(hoursInput, { target: { value: '1' } });
    fireEvent.change(minutesInput, { target: { value: '25' } });
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    expect(screen.getByText('01:25:00')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /continue to study plan/i }));
    expect(screen.getByText(/35 min remaining/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /generate course/i }));

    await waitFor(() => {
      expect(apiPost).toHaveBeenCalledWith(
        '/courses',
        expect.objectContaining({ start_time_seconds: 5100 }),
        { query: { run_worker: true } },
      );
    });
  });

  it('hides starting point selector for playlists', async () => {
    apiPost.mockResolvedValueOnce({
      kind: 'playlist',
      canonical_url: 'https://www.youtube.com/playlist?list=PLZHQObOWTQDNU6R1_67000Dx_ZCJB-3pi',
      youtube_id: 'PLZHQObOWTQDNU6R1_67000Dx_ZCJB-3pi',
      title: 'Linear Algebra Playlist',
      description: 'Playlist',
      channel_title: '3Blue1Brown',
      video_count: 2,
      videos: [
        { youtube_video_id: 'aircAruvnKk', title: 'Part 1', duration_seconds: 600, position: 0 },
      ],
      thumbnail_url: null,
      duplicate_course_id: null,
    });

    renderPage();
    fireEvent.change(screen.getByLabelText('YouTube video or playlist URL'), {
      target: { value: 'https://www.youtube.com/playlist?list=PLZHQObOWTQDNU6R1_67000Dx_ZCJB-3pi' },
    });
    fireEvent.click(screen.getByRole('button', { name: /preview/i }));
    await screen.findByText('Linear Algebra Playlist');
    expect(screen.queryByText('Where would you like to start watching?')).not.toBeInTheDocument();
  });
});

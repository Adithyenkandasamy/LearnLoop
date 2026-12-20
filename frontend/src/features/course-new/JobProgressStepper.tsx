import { useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle2, Clock, ListVideo, Loader2, RotateCcw, XCircle } from 'lucide-react';
import { Button, Card } from '@/components/ui';
import type { JobStage, ProcessingJobDTO } from '@/hooks';
import { cn } from '@/lib/cn';
import { resolveFriendlyError } from './jobErrors';

interface StepDefinition {
  id: string;
  label: string;
  stages: JobStage[];
}

const PROGRESS_STEPS: StepDefinition[] = [
  { id: 'metadata', label: 'Fetching metadata', stages: ['fetching_metadata'] },
  {
    id: 'video',
    label: 'Analyzing video with Gemini',
    stages: ['fetching_transcript', 'analyzing_video', 'segmenting'],
  },
  {
    id: 'topics',
    label: 'Extracting topics & subtopics',
    stages: ['outlining', 'reconciling', 'validating'],
  },
  {
    id: 'content',
    label: 'Generating notes & quizzes',
    stages: ['generating_notes', 'generating_quizzes'],
  },
  { id: 'schedule', label: 'Building daily schedule', stages: ['scheduling'] },
  { id: 'ready', label: 'Ready', stages: ['completed'] },
];

const QUEUE_STALL_WARNING_MS = 15_000;

function findActiveStepIndex(stage: JobStage): number {
  if (stage === 'queued') return -1;
  const idx = PROGRESS_STEPS.findIndex((step) => step.stages.includes(stage));
  return idx >= 0 ? idx : -1;
}

function getPlaylistProgress(
  checkpoint: Record<string, unknown> | null | undefined,
): { completed: number; total: number } | null {
  if (!checkpoint) return null;
  const completedCount = checkpoint.playlist_completed_count;
  const totalCount =
    typeof checkpoint.playlist_total_count === 'number'
      ? checkpoint.playlist_total_count
      : checkpoint.playlist_total;
  if (typeof completedCount === 'number' && typeof totalCount === 'number' && totalCount > 1) {
    return { completed: completedCount, total: totalCount };
  }
  const doneIds = Array.isArray(checkpoint.completed_video_ids)
    ? checkpoint.completed_video_ids.length
    : null;
  const order = Array.isArray(checkpoint.playlist_order) ? checkpoint.playlist_order.length : null;
  if (doneIds !== null && order !== null && order > 1) {
    return { completed: doneIds, total: order };
  }
  return null;
}

export function JobProgressStepper({
  job,
  onRetry,
  isRetrying,
  onOpenCourse,
}: {
  job: ProcessingJobDTO;
  onRetry: () => void;
  isRetrying: boolean;
  onOpenCourse: () => void;
}) {
  const currentIdx = findActiveStepIndex(job.stage);
  const failed = job.status === 'failed';
  const done = job.status === 'completed';
  const isQueued = job.status === 'queued' && job.stage === 'queued';
  const playlistProgress = getPlaylistProgress(job.checkpoint);
  const [waitedMs, setWaitedMs] = useState(0);

  useEffect(() => {
    if (!isQueued) {
      setWaitedMs(0);
      return;
    }
    const refTs = Date.parse(job.updated_at || job.created_at || '');
    const startTs = Number.isNaN(refTs) ? Date.now() : refTs;
    const update = () => setWaitedMs(Math.max(0, Date.now() - startTs));
    update();
    const timer = window.setInterval(update, 2000);
    return () => window.clearInterval(timer);
  }, [isQueued, job.updated_at, job.created_at]);

  const queueStalled = isQueued && job.attempts === 0 && waitedMs >= QUEUE_STALL_WARNING_MS;
  const friendlyError = resolveFriendlyError(
    job.error_code,
    job.error_detail,
    'Check your configured LLM API key (GEMINI_API_KEY or ANTHROPIC_API_KEY) and retry.',
  );

  return (
    <Card variant="index" className="p-5 space-y-5">
      <div className="flex items-start justify-between gap-4">
        <div className="space-y-1">
          <p className="font-mono text-[11px] uppercase tracking-[0.08em] text-ink-muted">
            Step 3 · Generate course
          </p>
          <h2 className="font-serif text-[22px] font-medium text-ink">
            {done
              ? 'Course is ready'
              : failed
                ? 'Generation paused'
                : isQueued
                  ? 'Waiting for worker'
                  : 'Building your course'}
          </h2>
          {job.message && <p className="text-[14px] text-ink-muted">{job.message}</p>}
          {isQueued && (
            <p className="inline-flex items-center gap-1.5 font-mono text-[11px] text-ink-muted">
              <Clock className="h-3.5 w-3.5" strokeWidth={1.5} />
              <span>Queued — waiting for the background worker to start analysis</span>
            </p>
          )}
        </div>
        <span className="font-mono text-[18px] font-medium tabular-nums text-ink">
          {job.progress_pct}%
        </span>
      </div>

      {playlistProgress && (
        <div className="inline-flex items-center gap-2 rounded-sm border border-border bg-surface-2 px-3 py-1.5 font-mono text-[12px] text-ink tabular-nums">
          <ListVideo className="h-3.5 w-3.5 text-ink-muted" strokeWidth={1.5} />
          <span>
            Playlist progress: {playlistProgress.completed} of {playlistProgress.total} videos
          </span>
        </div>
      )}

      <div className="h-2 w-full overflow-hidden rounded-full bg-surface-2 border border-border">
        <div
          className={cn(
            'h-full transition-all duration-base ease-paper',
            failed ? 'bg-danger' : done ? 'bg-done' : 'bg-accent',
          )}
          style={{ width: `${Math.min(100, Math.max(0, job.progress_pct))}%` }}
        />
      </div>

      <ol className="grid grid-cols-1 sm:grid-cols-2 gap-2">
        {PROGRESS_STEPS.map((step, idx) => {
          const isComplete = done || (currentIdx >= 0 && idx < currentIdx);
          const isActive = !done && !failed && currentIdx >= 0 && idx === currentIdx;
          return (
            <li
              key={step.id}
              className={cn(
                'flex items-center gap-2 rounded-sm border px-3 py-2 text-[13px]',
                isComplete
                  ? 'border-done/40 bg-[var(--done-wash)] text-done'
                  : isActive
                    ? 'border-accent bg-accent/10 text-ink font-medium'
                    : 'border-border bg-bg text-ink-muted',
              )}
            >
              {isComplete ? (
                <CheckCircle2 className="h-4 w-4 shrink-0" strokeWidth={1.75} />
              ) : isActive ? (
                <Loader2 className="h-4 w-4 shrink-0 animate-spin" strokeWidth={1.75} />
              ) : (
                <span className="h-2 w-2 rounded-full bg-border shrink-0 mx-1" />
              )}
              <span>{step.label}</span>
            </li>
          );
        })}
      </ol>

      {queueStalled && !failed && (
        <div
          role="alert"
          className="space-y-2 rounded-sm border border-accent/50 bg-accent/10 p-3.5 text-[13px] text-ink"
        >
          <div className="flex items-start gap-2">
            <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5 text-accent-text" strokeWidth={1.5} />
            <p className="leading-relaxed">
              This job has been waiting in the queue for over{' '}
              {Math.max(15, Math.floor(waitedMs / 1000))}s without a worker claiming it. Ensure the
              background worker is running (`python -m app.workers.job_worker`) or try again.
            </p>
          </div>
        </div>
      )}

      {failed && (
        <div
          role="alert"
          className="space-y-3 rounded-sm border border-danger/40 bg-danger/10 p-3.5 text-[13px] text-danger"
        >
          <div className="flex items-start gap-2">
            <XCircle className="h-4 w-4 shrink-0 mt-0.5" strokeWidth={1.5} />
            <div>
              <p className="font-medium font-mono text-[12px]">
                {job.error_code ?? 'processing_failed'}
              </p>
              <p className="text-[13px] mt-0.5 leading-relaxed">{friendlyError}</p>
            </div>
          </div>
          <Button
            size="sm"
            variant="secondary"
            loading={isRetrying}
            leftIcon={<RotateCcw className="h-3.5 w-3.5" strokeWidth={1.5} />}
            onClick={onRetry}
          >
            Retry
          </Button>
        </div>
      )}

      <div className="flex justify-end">
        <Button variant={done ? 'primary' : 'secondary'} onClick={onOpenCourse}>
          {done ? 'Open Course' : 'Continue to course'}
        </Button>
      </div>
    </Card>
  );
}

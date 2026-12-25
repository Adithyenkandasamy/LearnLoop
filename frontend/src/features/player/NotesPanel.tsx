import { useState, type FormEvent } from 'react';
import { Download, Plus, Trash2 } from 'lucide-react';
import { Button, Card, Input, MarkdownContent, Textarea } from '@/components/ui';
import { MarkerNote, TimestampChip } from '@/components/learn';
import {
  extractApiErrorMessage,
  useNoteMutations,
  type LessonDetailDTO,
} from '@/hooks';
import { formatTimestamp } from '@/lib/time';
import { useUiStore } from '@/stores/uiStore';
import { TimelineEntryCard } from './TimelineEntryCard';
import { createTimelineEntry } from './timesTimeline';

export function NotesPanel({
  courseId,
  lesson,
  currentTime,
  mode,
  onSeek,
  focusNewNote,
}: {
  courseId: string;
  lesson: LessonDetailDTO;
  currentTime: number;
  mode: 'ai' | 'concepts' | 'timestamps' | 'mine';
  onSeek: (seconds: number) => void;
  focusNewNote?: number;
}) {
  const pushToast = useUiStore((s) => s.pushToast);
  const { createNote, deleteNote, exportMarkdown } = useNoteMutations(courseId, lesson.id);
  const [title, setTitle] = useState('');
  const [body, setBody] = useState('');

  const handleSave = async (e: FormEvent) => {
    e.preventDefault();
    if (!body.trim()) return;
    try {
      await createNote.mutateAsync({
        video_id: lesson.video_id,
        topic_id: lesson.topic_id,
        lesson_id: lesson.id,
        title: title.trim() || `Note at ${formatTimestamp(currentTime)}`,
        content_markdown: body.trim(),
        timestamp_seconds: Math.floor(currentTime),
      });
      setTitle('');
      setBody('');
      pushToast({ title: 'Note saved', tone: 'success' });
    } catch (err) {
      pushToast({ title: 'Could not save note', description: extractApiErrorMessage(err), tone: 'danger' });
    }
  };

  const handleExport = async () => {
    try {
      const md = await exportMarkdown.mutateAsync();
      const blob = new Blob([md], { type: 'text/markdown;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'kramet-learn-notes.md';
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      pushToast({ title: 'Export failed', description: extractApiErrorMessage(err), tone: 'danger' });
    }
  };

  if (mode === 'ai') {
    return lesson.ai_notes.length === 0 ? (
      <Card variant="subtle" className="min-w-0 p-4 text-[14px] text-text-muted break-words [overflow-wrap:anywhere]">
        No AI study notes for this lesson yet. Notes generate when the pipeline runs with your
        configured LLM provider key.
      </Card>
    ) : (
      <div className="min-w-0 space-y-3">
        {lesson.ai_notes.map((note) => (
          <MarkerNote
            key={note.id}
            term={note.title}
            timestampSeconds={note.timestamp_seconds}
            onSeek={onSeek}
          >
            <MarkdownContent content={note.content_markdown} />
          </MarkerNote>
        ))}
      </div>
    );
  }

  if (mode === 'concepts') {
    return lesson.key_terms.length === 0 ? (
      <p className="text-[14px] text-text-muted">No key concepts extracted for this topic yet.</p>
    ) : (
      <div className="flex min-w-0 flex-wrap gap-2">
        {lesson.key_terms.map((term) => (
          <span
            key={term}
            className="max-w-full rounded-sm border border-border bg-surface-2 px-2.5 py-1 text-[13.5px] font-medium text-text break-words [overflow-wrap:anywhere]"
          >
            {term}
          </span>
        ))}
      </div>
    );
  }

  if (mode === 'timestamps') {
    const lessonStartValid =
      typeof lesson.start_seconds === 'number' &&
      Number.isFinite(lesson.start_seconds) &&
      lesson.start_seconds >= 0;
    const lessonEndValid =
      typeof lesson.end_seconds === 'number' &&
      Number.isFinite(lesson.end_seconds) &&
      lesson.end_seconds >= 0;
    const lessonEndForRange =
      lessonStartValid && lessonEndValid && lesson.end_seconds >= lesson.start_seconds
        ? lesson.end_seconds
        : null;

    const entry = createTimelineEntry({
      id: 'lesson-start',
      title: 'Lesson start & end',
      kind: 'lesson-start',
      start: lesson.start_seconds,
      end: lessonEndForRange,
    });
    const start =
      entry.start.valid && entry.start.kind === 'seconds' ? entry.start.seconds : null;
    const end =
      entry.end && entry.end.valid && entry.end.kind === 'seconds' ? entry.end.seconds : null;
    const isActive =
      start !== null && currentTime >= start && (end === null || currentTime < end);

    return (
      <div className="min-w-0">
        <TimelineEntryCard entry={entry} onSeek={onSeek} isActive={isActive} />
      </div>
    );
  }

  return (
    <div className="min-w-0 space-y-4">
      <form onSubmit={handleSave} className="min-w-0 space-y-2.5 border-b border-border pb-4">
        <div className="flex flex-wrap items-center justify-between gap-2 min-w-0">
          <span className="text-[12px] font-medium text-text-muted tabular-nums whitespace-nowrap">
            New note at {formatTimestamp(currentTime)}
          </span>
          <Button
            type="button"
            size="sm"
            variant="ghost"
            leftIcon={<Download className="h-4 w-4" strokeWidth={1.75} />}
            onClick={handleExport}
          >
            Export .md
          </Button>
        </div>
        <Input
          placeholder="Title (optional)"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
        />
        <Textarea
          key={focusNewNote}
          rows={3}
          autoFocus={Boolean(focusNewNote)}
          placeholder="Capture a thought linked to this moment..."
          value={body}
          onChange={(e) => setBody(e.target.value)}
        />
        <Button
          type="submit"
          size="md"
          variant="primary"
          className="w-full"
          loading={createNote.isPending}
          disabled={!body.trim()}
          leftIcon={<Plus className="h-4 w-4" strokeWidth={1.75} />}
        >
          Save note
        </Button>
      </form>

      <div className="min-w-0 space-y-3">
        {lesson.user_notes.length === 0 ? (
          <p className="text-[14px] text-text-muted">No personal notes on this lesson yet.</p>
        ) : (
          lesson.user_notes.map((n) => (
            <Card key={n.id} variant="surface" padding="sm" className="min-w-0 space-y-2">
              <div className="flex items-start justify-between gap-2 min-w-0">
                <p className="min-w-0 flex-1 text-[14px] font-semibold text-text break-words [overflow-wrap:anywhere]">
                  {n.title}
                </p>
                <div className="flex items-center gap-1 shrink-0">
                  {typeof n.timestamp_seconds === 'number' && (
                    <TimestampChip seconds={n.timestamp_seconds} onSeek={onSeek} />
                  )}
                  <button
                    type="button"
                    aria-label="Delete note"
                    onClick={() => deleteNote.mutate(n.id)}
                    className="inline-flex h-7 w-7 items-center justify-center rounded-sm text-text-muted hover:text-danger hover:bg-danger-soft transition-colors"
                  >
                    <Trash2 className="h-3.5 w-3.5" strokeWidth={1.75} />
                  </button>
                </div>
              </div>
              <MarkdownContent content={n.content_markdown} compact />
            </Card>
          ))
        )}
      </div>
    </div>
  );
}

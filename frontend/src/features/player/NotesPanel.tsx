import { useState, type FormEvent } from 'react';
import { Download, Plus, Trash2 } from 'lucide-react';
import { Button, Card, Input, Textarea } from '@/components/ui';
import { MarkerNote, TimestampChip } from '@/components/learn';
import {
  extractApiErrorMessage,
  useNoteMutations,
  type LessonDetailDTO,
} from '@/hooks';
import { formatTimestamp } from '@/lib/time';
import { useUiStore } from '@/stores/uiStore';
import { TimelineEntryCard } from './TimelineEntryCard';
import { buildLessonTimeline } from './timesTimeline';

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
      <Card variant="subtle" className="min-w-0 p-4 text-[13px] text-ink-muted break-words [overflow-wrap:anywhere]">
        No AI study notes for this lesson yet. Notes generate when the pipeline runs with your
        configured LLM provider key (<code className="font-mono break-all">GEMINI_API_KEY</code> or{' '}
        <code className="font-mono break-all">ANTHROPIC_API_KEY</code>).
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
            <p className="whitespace-pre-wrap break-words [overflow-wrap:anywhere]">{note.content_markdown}</p>
          </MarkerNote>
        ))}
      </div>
    );
  }

  if (mode === 'concepts') {
    return lesson.key_terms.length === 0 ? (
      <p className="text-[13px] text-ink-muted">No key concepts extracted for this topic yet.</p>
    ) : (
      <div className="flex min-w-0 flex-wrap gap-2">
        {lesson.key_terms.map((term) => (
          <span key={term} className="marker-underline max-w-full text-[14px] font-medium text-ink break-words [overflow-wrap:anywhere]">
            {term}
          </span>
        ))}
      </div>
    );
  }

  if (mode === 'timestamps') {
    const entries = buildLessonTimeline(lesson);
    const firstNoteStart =
      entries.find(
        (entry) =>
          entry.kind === 'note' &&
          entry.start.valid &&
          entry.start.kind === 'seconds' &&
          entry.start.seconds !== null,
      )?.start.seconds ?? null;

    return (
      <div className="min-w-0 space-y-2">
        {entries.map((entry) => {
          const start =
            entry.start.valid && entry.start.kind === 'seconds' ? entry.start.seconds : null;
          const end =
            entry.end && entry.end.valid && entry.end.kind === 'seconds' ? entry.end.seconds : null;
          const effectiveEnd =
            entry.kind === 'lesson-start' && firstNoteStart !== null ? firstNoteStart : end;
          const isActive =
            start !== null &&
            currentTime >= start &&
            (effectiveEnd === null || currentTime < effectiveEnd);

          return (
            <TimelineEntryCard
              key={entry.id}
              entry={entry}
              onSeek={onSeek}
              isActive={isActive}
            />
          );
        })}
      </div>
    );
  }

  return (
    <div className="min-w-0 space-y-4">
      <form onSubmit={handleSave} className="min-w-0 space-y-2.5 border-b border-dashed border-border pb-4">
        <div className="flex flex-wrap items-center justify-between gap-2 min-w-0">
          <span className="font-mono text-[11px] uppercase tracking-[0.06em] text-ink-muted whitespace-nowrap">
            New note at {formatTimestamp(currentTime)}
          </span>
          <Button
            type="button"
            size="sm"
            variant="ghost"
            leftIcon={<Download className="h-3.5 w-3.5" strokeWidth={1.5} />}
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
          size="sm"
          variant="primary"
          className="w-full"
          loading={createNote.isPending}
          disabled={!body.trim()}
          leftIcon={<Plus className="h-3.5 w-3.5" strokeWidth={1.5} />}
        >
          Save note
        </Button>
      </form>

      <div className="min-w-0 space-y-2.5">
        {lesson.user_notes.length === 0 ? (
          <p className="text-[13px] text-ink-muted">No personal notes on this lesson yet.</p>
        ) : (
          lesson.user_notes.map((n) => (
            <Card key={n.id} className="min-w-0 p-3 space-y-1.5">
              <div className="flex items-start justify-between gap-2 min-w-0">
                <p className="min-w-0 flex-1 text-[13px] font-semibold text-ink break-words [overflow-wrap:anywhere]">{n.title}</p>
                <div className="flex items-center gap-1 shrink-0">
                  {typeof n.timestamp_seconds === 'number' && (
                    <TimestampChip seconds={n.timestamp_seconds} onSeek={onSeek} />
                  )}
                  <button
                    type="button"
                    aria-label="Delete note"
                    onClick={() => deleteNote.mutate(n.id)}
                    className="rounded-sm p-1 text-ink-muted hover:text-danger"
                  >
                    <Trash2 className="h-3.5 w-3.5" strokeWidth={1.5} />
                  </button>
                </div>
              </div>
              <p className="text-[13px] text-ink-muted whitespace-pre-wrap break-words [overflow-wrap:anywhere]">{n.content_markdown}</p>
            </Card>
          ))
        )}
      </div>
    </div>
  );
}

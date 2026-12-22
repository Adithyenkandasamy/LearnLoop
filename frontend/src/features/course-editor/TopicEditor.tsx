import { useState } from 'react';
import { Pencil, Plus, Trash2, Check, X } from 'lucide-react';
import { Button, Card, Chip, Input } from '@/components/ui';
import { extractApiErrorMessage, useTopicMutations, type TopicDTO } from '@/hooks';
import { formatDuration, formatTimeRange, parseTimestamp } from '@/lib/time';
import { useUiStore } from '@/stores/uiStore';

export function TopicEditor({ courseId, topics }: { courseId: string; topics: TopicDTO[] }) {
  const mutations = useTopicMutations(courseId);
  const pushToast = useUiStore((s) => s.pushToast);

  const [editingId, setEditingId] = useState<string | null>(null);
  const [titleDraft, setTitleDraft] = useState('');
  const [startDraft, setStartDraft] = useState('');
  const [endDraft, setEndDraft] = useState('');
  const [newTitle, setNewTitle] = useState('');
  const [newStart, setNewStart] = useState('0:00');
  const [newEnd, setNewEnd] = useState('10:00');

  const beginEdit = (topic: TopicDTO) => {
    setEditingId(topic.id);
    setTitleDraft(topic.title);
    setStartDraft(formatTimeRange(topic.start_seconds, topic.start_seconds).split('–')[0]?.trim() ?? '0:00');
    setEndDraft(formatTimeRange(topic.end_seconds, topic.end_seconds).split('–')[0]?.trim() ?? '10:00');
  };

  const saveEdit = async (topicId: string) => {
    const startSec = parseTimestamp(startDraft);
    const endSec = parseTimestamp(endDraft);
    if (startSec === null || endSec === null || endSec <= startSec) {
      pushToast({ title: 'Invalid timestamps', description: 'End must be greater than start (mm:ss).', tone: 'danger' });
      return;
    }
    try {
      await mutations.updateTopic.mutateAsync({
        topicId,
        title: titleDraft.trim(),
        start_seconds: startSec,
        end_seconds: endSec,
      });
      setEditingId(null);
      pushToast({ title: 'Topic saved', tone: 'success' });
    } catch (err) {
      pushToast({ title: 'Could not save topic', description: extractApiErrorMessage(err), tone: 'danger' });
    }
  };

  const handleAdd = async () => {
    const startSec = parseTimestamp(newStart);
    const endSec = parseTimestamp(newEnd);
    if (!newTitle.trim() || startSec === null || endSec === null || endSec <= startSec) {
      pushToast({ title: 'Check topic fields', description: 'Provide a title and valid mm:ss range.', tone: 'danger' });
      return;
    }
    try {
      await mutations.createTopic.mutateAsync({
        title: newTitle.trim(),
        start_seconds: startSec,
        end_seconds: endSec,
      });
      setNewTitle('');
      pushToast({ title: 'Topic added', tone: 'success' });
    } catch (err) {
      pushToast({ title: 'Could not add topic', description: extractApiErrorMessage(err), tone: 'danger' });
    }
  };

  return (
    <div className="space-y-4">
      {topics.map((topic, idx) => {
        const isEditing = editingId === topic.id;
        return (
          <Card key={topic.id} className="p-4 space-y-3">
            {isEditing ? (
              <div className="space-y-3">
                <Input label="Topic title" value={titleDraft} onChange={(e) => setTitleDraft(e.target.value)} />
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <Input label="Start (mm:ss)" value={startDraft} onChange={(e) => setStartDraft(e.target.value)} />
                  <Input label="End (mm:ss)" value={endDraft} onChange={(e) => setEndDraft(e.target.value)} />
                </div>
                <div className="flex flex-wrap items-center justify-end gap-2">
                  <Button size="sm" variant="ghost" leftIcon={<X className="h-3.5 w-3.5" />} onClick={() => setEditingId(null)}>
                    Cancel
                  </Button>
                  <Button
                    size="sm"
                    variant="primary"
                    loading={mutations.updateTopic.isPending}
                    leftIcon={<Check className="h-3.5 w-3.5" />}
                    onClick={() => saveEdit(topic.id)}
                  >
                    Save
                  </Button>
                </div>
              </div>
            ) : (
              <div className="flex items-start justify-between gap-2 sm:gap-3 min-w-0">
                <div className="min-w-0 flex-1 space-y-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-mono text-[11px] font-semibold uppercase text-ink-muted tabular-nums">
                      {String(idx + 1).padStart(2, '0')}
                    </span>
                    <span className="font-mono text-[12px] text-ink-muted tabular-nums">
                      {formatTimeRange(topic.start_seconds, topic.end_seconds)} ({formatDuration(topic.duration_seconds)})
                    </span>
                    {topic.prompt_version === 'user-edited' && <Chip tone="accent">Edited</Chip>}
                  </div>
                  <h3 className="font-serif text-[18px] font-medium text-ink break-words">{topic.title}</h3>
                  {topic.subtopics.length > 0 && (
                    <ul className="mt-2 space-y-1 border-l-2 border-border pl-3">
                      {topic.subtopics.map((sub) => (
                        <li
                          key={sub.id}
                          className="flex flex-col sm:flex-row sm:items-center justify-between gap-0.5 sm:gap-2 text-[13px] text-ink-muted min-w-0"
                        >
                          <span className="break-words sm:truncate min-w-0">{sub.title}</span>
                          <span className="font-mono text-[11px] tabular-nums shrink-0">
                            {formatTimeRange(sub.start_seconds, sub.end_seconds)}
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>

                <div className="flex items-center gap-1 shrink-0">
                  <button
                    type="button"
                    aria-label={`Edit ${topic.title}`}
                    onClick={() => beginEdit(topic)}
                    className="rounded-sm p-2 text-ink-muted hover:text-ink hover:bg-surface-2 transition-colors"
                  >
                    <Pencil className="h-4 w-4" strokeWidth={1.5} />
                  </button>
                  <button
                    type="button"
                    aria-label={`Delete ${topic.title}`}
                    onClick={() => mutations.deleteTopic.mutate(topic.id)}
                    className="rounded-sm p-2 text-ink-muted hover:text-danger hover:bg-danger/10 transition-colors"
                  >
                    <Trash2 className="h-4 w-4" strokeWidth={1.5} />
                  </button>
                </div>
              </div>
            )}
          </Card>
        );
      })}

      <Card variant="subtle" className="p-4 space-y-3 min-w-0">
        <h3 className="font-serif text-[17px] font-medium text-ink">Add topic</h3>
        <div className="grid grid-cols-2 sm:grid-cols-12 gap-3 items-end">
          <Input
            label="Title"
            containerClassName="col-span-2 sm:col-span-12 lg:col-span-6"
            value={newTitle}
            onChange={(e) => setNewTitle(e.target.value)}
            placeholder="e.g. Dynamic programming intuition"
          />
          <Input
            label="Start"
            containerClassName="col-span-1 sm:col-span-4 lg:col-span-2"
            value={newStart}
            onChange={(e) => setNewStart(e.target.value)}
          />
          <Input
            label="End"
            containerClassName="col-span-1 sm:col-span-4 lg:col-span-2"
            value={newEnd}
            onChange={(e) => setNewEnd(e.target.value)}
          />
          <Button
            variant="secondary"
            className="col-span-2 sm:col-span-4 lg:col-span-2 w-full"
            loading={mutations.createTopic.isPending}
            leftIcon={<Plus className="h-4 w-4" strokeWidth={1.5} />}
            onClick={handleAdd}
          >
            Add
          </Button>
        </div>
      </Card>
    </div>
  );
}

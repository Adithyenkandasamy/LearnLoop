import { useRef, useState, type FormEvent } from 'react';
import { Send } from 'lucide-react';
import { Button, Card, Textarea } from '@/components/ui';
import { TimestampChip } from '@/components/learn';
import {
  streamAssistantMessage,
  useAssistantConversation,
  type AssistantCitationDTO,
} from '@/hooks';
import { useQueryClient } from '@tanstack/react-query';
import { LEARN_KEYS } from '@/hooks/useLearning';
import { cn } from '@/lib/cn';

const QUICK_PROMPTS = [
  'Summarize this lesson in 3 bullets.',
  'Explain the main intuition simply.',
  'What is a common mistake here?',
];

export function AssistantPanel({
  lessonId,
  onSeek,
}: {
  lessonId: string;
  onSeek: (seconds: number) => void;
}) {
  const qc = useQueryClient();
  const { data: conversation, isLoading } = useAssistantConversation(lessonId);
  const [input, setInput] = useState('');
  const [streamingText, setStreamingText] = useState<string | null>(null);
  const [streamingCitations, setStreamingCitations] = useState<AssistantCitationDTO[]>([]);
  const [pendingUserText, setPendingUserText] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const send = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || streamingText !== null) return;
    setInput('');
    setError(null);
    setPendingUserText(trimmed);
    setStreamingText('');
    setStreamingCitations([]);

    const controller = new AbortController();
    abortRef.current = controller;

    await streamAssistantMessage(
      lessonId,
      trimmed,
      {
        onDelta: (delta) => setStreamingText((prev) => (prev ?? '') + delta),
        onDone: (_full, citations) => {
          setStreamingCitations(citations);
          setStreamingText(null);
          setPendingUserText(null);
          qc.invalidateQueries({ queryKey: LEARN_KEYS.assistant(lessonId) });
        },
        onError: (msg) => {
          setError(msg);
          setStreamingText(null);
          setPendingUserText(null);
        },
      },
      controller.signal,
    );
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    void send(input);
  };

  const messages = conversation?.messages ?? [];

  return (
    <div className="flex min-w-0 flex-col gap-3 lg:h-full lg:min-h-0">
      <div className="shrink-0 flex flex-wrap gap-1.5 min-w-0">
        {QUICK_PROMPTS.map((prompt) => (
          <button
            key={prompt}
            type="button"
            disabled={streamingText !== null}
            onClick={() => void send(prompt)}
            className="max-w-full rounded-sm border border-border bg-bg px-2 py-1 text-left text-[12px] text-ink-muted hover:text-ink hover:border-ink/40 transition-colors disabled:opacity-50 break-words"
          >
            {prompt}
          </button>
        ))}
      </div>

      <div className="flex-1 min-h-[180px] max-h-[55dvh] lg:max-h-none lg:min-h-0 min-w-0 space-y-2.5 overflow-y-auto overscroll-contain pr-1">
        {isLoading && <p className="text-[13px] text-ink-muted">Loading conversation...</p>}
        {!isLoading && messages.length === 0 && !pendingUserText && (
          <Card variant="subtle" className="min-w-0 p-3.5 text-[13px] text-ink-muted break-words">
            Ask a question grounded in this lesson&rsquo;s transcript and notes. Replies cite exact
            video timestamps you can click to jump.
          </Card>
        )}

        {messages.map((m) => (
          <div
            key={m.id}
            className={cn(
              'min-w-0 max-w-full rounded-md border px-3 py-2.5 text-[13px] leading-relaxed space-y-2 break-words [overflow-wrap:anywhere]',
              m.role === 'user'
                ? 'border-ink/25 bg-surface-2 text-ink ml-4 sm:ml-6'
                : 'border-border bg-surface text-ink mr-1 sm:mr-2',
            )}
          >
            <p className="whitespace-pre-wrap break-words [overflow-wrap:anywhere]">{m.content}</p>
            {m.citations.length > 0 && (
              <div className="flex min-w-0 flex-wrap gap-1.5 pt-1 border-t border-dashed border-border">
                {m.citations.map((c, idx) => (
                  <TimestampChip
                    key={`${c.timestamp_seconds}-${idx}`}
                    seconds={c.timestamp_seconds}
                    label={c.label}
                    onSeek={onSeek}
                  />
                ))}
              </div>
            )}
          </div>
        ))}

        {pendingUserText && (
          <div className="min-w-0 max-w-full rounded-md border border-ink/25 bg-surface-2 px-3 py-2.5 text-[13px] text-ink ml-4 sm:ml-6 break-words [overflow-wrap:anywhere]">
            {pendingUserText}
          </div>
        )}

        {streamingText !== null && (
          <div className="min-w-0 max-w-full rounded-md border border-border bg-surface px-3 py-2.5 text-[13px] text-ink mr-1 sm:mr-2 space-y-2 break-words [overflow-wrap:anywhere]">
            <p className="whitespace-pre-wrap break-words [overflow-wrap:anywhere]">{streamingText || 'Thinking...'}</p>
            {streamingCitations.length > 0 && (
              <div className="flex min-w-0 flex-wrap gap-1.5">
                {streamingCitations.map((c, idx) => (
                  <TimestampChip key={idx} seconds={c.timestamp_seconds} onSeek={onSeek} />
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {error && (
        <p role="alert" className="shrink-0 rounded-sm border border-danger/40 bg-danger/10 px-3 py-2 text-[12px] text-danger break-words [overflow-wrap:anywhere]">
          {error}
        </p>
      )}

      <form onSubmit={handleSubmit} className="shrink-0 space-y-2 border-t border-border pt-2">
        <Textarea
          rows={2}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask about this lesson..."
          aria-label="Ask the study assistant"
        />
        <Button
          type="submit"
          size="sm"
          variant="primary"
          className="w-full"
          disabled={!input.trim() || streamingText !== null}
          loading={streamingText !== null}
          rightIcon={<Send className="h-3.5 w-3.5" strokeWidth={1.5} />}
        >
          Send question
        </Button>
      </form>
    </div>
  );
}

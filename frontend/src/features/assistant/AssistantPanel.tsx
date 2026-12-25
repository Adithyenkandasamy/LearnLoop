import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Send } from 'lucide-react';
import { Button, Card, MarkdownContent, Textarea } from '@/components/ui';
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

  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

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
    <div className="flex min-w-0 flex-col gap-3 h-full min-h-0">
      <div className="shrink-0 flex flex-wrap gap-1.5 min-w-0">
        {QUICK_PROMPTS.map((prompt) => (
          <button
            key={prompt}
            type="button"
            disabled={streamingText !== null}
            onClick={() => void send(prompt)}
            className="max-w-full rounded-sm border border-border bg-bg px-2.5 py-1.5 text-left text-[12px] text-text-secondary hover:text-text hover:border-border-strong transition-colors disabled:opacity-50 break-words"
          >
            {prompt}
          </button>
        ))}
      </div>

      <div className="flex-1 min-h-[160px] min-w-0 space-y-3 overflow-y-auto scrollbar-thin overscroll-contain pr-1">
        {isLoading && <p className="text-[13px] text-text-muted">Loading conversation...</p>}
        {!isLoading && messages.length === 0 && !pendingUserText && (
          <Card variant="subtle" className="min-w-0 p-4 text-[14px] text-text-muted break-words">
            Ask a question grounded in this lesson&rsquo;s transcript and notes. Replies cite exact
            video timestamps you can click to jump.
          </Card>
        )}

        {messages.map((m) => (
          <div
            key={m.id}
            className={cn(
              'min-w-0 max-w-full rounded-card border px-3.5 py-3 text-[14px] leading-relaxed space-y-2 break-words [overflow-wrap:anywhere]',
              m.role === 'user'
                ? 'border-border-strong bg-surface-2 text-text ml-6'
                : 'border-border bg-surface-1 text-text mr-1',
            )}
          >
            {m.role === 'user' ? (
              <p className="whitespace-pre-wrap break-words [overflow-wrap:anywhere]">{m.content}</p>
            ) : (
              <MarkdownContent content={m.content} compact />
            )}
            {m.citations.length > 0 && (
              <div className="flex min-w-0 flex-wrap gap-1.5 pt-2 border-t border-border">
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
          <div className="min-w-0 max-w-full rounded-card border border-border-strong bg-surface-2 px-3.5 py-3 text-[14px] text-text ml-6 break-words [overflow-wrap:anywhere]">
            {pendingUserText}
          </div>
        )}

        {streamingText !== null && (
          <div className="min-w-0 max-w-full rounded-card border border-border bg-surface-1 px-3.5 py-3 text-[14px] text-text mr-1 space-y-2 break-words [overflow-wrap:anywhere]">
            {streamingText ? (
              <MarkdownContent content={streamingText} compact />
            ) : (
              <p className="text-text-muted">Thinking...</p>
            )}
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
        <p role="alert" className="shrink-0 rounded-sm border border-danger/35 bg-danger-soft px-3 py-2 text-[12px] text-danger break-words [overflow-wrap:anywhere]">
          {error}
        </p>
      )}

      <form onSubmit={handleSubmit} className="shrink-0 space-y-2 border-t border-border pt-3">
        <Textarea
          rows={2}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask about this lesson..."
          aria-label="Ask the study assistant"
        />
        <Button
          type="submit"
          size="md"
          variant="primary"
          className="w-full"
          disabled={!input.trim() || streamingText !== null}
          loading={streamingText !== null}
          rightIcon={<Send className="h-4 w-4" strokeWidth={1.75} />}
        >
          Send question
        </Button>
      </form>
    </div>
  );
}

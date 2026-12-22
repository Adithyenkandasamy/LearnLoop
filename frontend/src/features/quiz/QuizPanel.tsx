import { useState } from 'react';
import { CheckCircle2, PlayCircle, XCircle } from 'lucide-react';
import { Button, Card, Chip } from '@/components/ui';
import { TimestampChip } from '@/components/learn';
import {
  extractApiErrorMessage,
  useLessonQuiz,
  useSubmitQuiz,
  type QuizSubmitResultDTO,
} from '@/hooks';
import { cn } from '@/lib/cn';

export function QuizPanel({
  lessonId,
  onSeek,
}: {
  lessonId: string;
  onSeek: (seconds: number) => void;
}) {
  const { data: quiz, isLoading, error } = useLessonQuiz(lessonId);
  const submitQuiz = useSubmitQuiz(lessonId);

  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [result, setResult] = useState<QuizSubmitResultDTO | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);

  if (isLoading) {
    return <p className="text-[13px] text-ink-muted py-4">Loading lesson quiz...</p>;
  }

  if (error || !quiz) {
    return (
      <Card variant="subtle" className="min-w-0 p-4 text-[13px] text-ink-muted break-words [overflow-wrap:anywhere]">
        No quiz has been generated for this lesson yet. Quizzes are created automatically when the
        AI curriculum pipeline runs with your configured LLM provider key (
        <code className="font-mono break-all">GEMINI_API_KEY</code> or{' '}
        <code className="font-mono break-all">ANTHROPIC_API_KEY</code>).
      </Card>
    );
  }

  const allAnswered = quiz.questions.every((q) => Boolean(answers[q.id]?.trim()));

  const handleSubmit = async () => {
    setSubmitError(null);
    try {
      const res = await submitQuiz.mutateAsync({ quizId: quiz.id, answers });
      setResult(res);
    } catch (err) {
      setSubmitError(extractApiErrorMessage(err, 'Could not submit quiz.'));
    }
  };

  return (
    <div className="min-w-0 space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-2 min-w-0">
        <div className="min-w-0 flex-1">
          <h3 className="font-serif text-[18px] font-medium text-ink break-words [overflow-wrap:anywhere]">{quiz.title}</h3>
          <p className="font-mono text-[11px] text-ink-muted tabular-nums">
            {quiz.questions.length} questions · Pass at 70%
          </p>
        </div>
        {quiz.attempts.length > 0 && (
          <Chip tone={quiz.attempts[0]!.score_pct >= 70 ? 'done' : 'neutral'} className="shrink-0">
            Best {Math.round(Math.max(...quiz.attempts.map((a) => a.score_pct)))}%
          </Chip>
        )}
      </div>

      {result && (
        <Card
          className={cn(
            'min-w-0 p-3.5 space-y-1 break-words',
            result.passed ? 'border-done bg-[var(--done-wash)]' : 'border-danger/50 bg-danger/10',
          )}
        >
          <p className="font-serif text-[18px] font-medium text-ink tabular-nums">
            Score: {Math.round(result.attempt.score_pct)}% ({result.attempt.correct_count}/
            {result.attempt.total_questions})
          </p>
          <p className="text-[13px] text-ink-muted">
            {result.passed ? 'Topic mastery threshold met.' : 'Review explanations below and try again.'}
          </p>
        </Card>
      )}

      <div className="min-w-0 space-y-3">
        {quiz.questions.map((q, idx) => {
          const graded = result?.results.find((r) => r.question_id === q.id);
          return (
            <Card key={q.id} className="min-w-0 p-3.5 space-y-2.5">
              <p className="text-[14px] font-medium text-ink break-words [overflow-wrap:anywhere]">
                <span className="font-mono text-[12px] text-ink-muted mr-1.5 tabular-nums">
                  {idx + 1}.
                </span>
                {q.prompt}
              </p>

              <div className="min-w-0 space-y-1.5">
                {q.options.map((option) => {
                  const selected = answers[q.id] === option;
                  return (
                    <button
                      key={option}
                      type="button"
                      disabled={Boolean(result)}
                      onClick={() => setAnswers((prev) => ({ ...prev, [q.id]: option }))}
                      className={cn(
                        'w-full min-w-0 rounded-sm border px-3 py-2 text-left text-[13px] whitespace-normal break-words [overflow-wrap:anywhere] transition-colors',
                        selected
                          ? 'border-ink bg-surface-2 text-ink font-medium'
                          : 'border-border bg-bg text-ink-muted hover:text-ink hover:border-ink/40',
                        result && 'cursor-default',
                      )}
                    >
                      {option}
                    </button>
                  );
                })}
              </div>

              {graded && (
                <div className="min-w-0 space-y-2 border-t border-dashed border-border pt-2.5 text-[13px]">
                  <div className={cn('flex items-start gap-1.5 font-medium min-w-0', graded.is_correct ? 'text-done' : 'text-danger')}>
                    {graded.is_correct ? (
                      <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.75} />
                    ) : (
                      <XCircle className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={1.75} />
                    )}
                    <span className="min-w-0 break-words [overflow-wrap:anywhere]">{graded.is_correct ? 'Correct' : `Answer: ${graded.correct_answer}`}</span>
                  </div>
                  <p className="text-ink-muted leading-relaxed break-words [overflow-wrap:anywhere]">{graded.explanation}</p>
                  {graded.evidence_quote && (
                    <blockquote className="border-l-2 border-border pl-2.5 text-[12px] italic text-ink-muted break-words [overflow-wrap:anywhere]">
                      &ldquo;{graded.evidence_quote}&rdquo;
                    </blockquote>
                  )}
                  {typeof graded.evidence_timestamp_seconds === 'number' && (
                    <div className="flex flex-wrap items-center gap-2">
                      <TimestampChip seconds={graded.evidence_timestamp_seconds} onSeek={onSeek} className="shrink-0" />
                      <button
                        type="button"
                        onClick={() => onSeek(graded.evidence_timestamp_seconds!)}
                        className="inline-flex items-center gap-1 text-[12px] font-medium text-accent-text hover:underline"
                      >
                        <PlayCircle className="h-3.5 w-3.5 shrink-0" strokeWidth={1.5} />
                        Replay the explanation
                      </button>
                    </div>
                  )}
                </div>
              )}
            </Card>
          );
        })}
      </div>

      {submitError && <p className="text-[13px] text-danger break-words [overflow-wrap:anywhere]">{submitError}</p>}

      {result ? (
        <Button
          variant="secondary"
          className="w-full"
          onClick={() => {
            setResult(null);
            setAnswers({});
          }}
        >
          Retake quiz
        </Button>
      ) : (
        <Button
          variant="primary"
          className="w-full"
          loading={submitQuiz.isPending}
          disabled={!allAnswered}
          onClick={handleSubmit}
        >
          Grade quiz
        </Button>
      )}
    </div>
  );
}

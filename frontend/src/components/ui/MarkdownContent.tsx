import { Fragment, type ReactNode } from 'react';
import { cn } from '@/lib/cn';
import { sanitizeMarkdownUrl } from '@/lib/uiHelpers';

export interface MarkdownContentProps {
  content: string;
  className?: string;
  compact?: boolean;
}

const INLINE_TOKEN_SOURCE =
  '(\\[[^\\]]+\\]\\((?:[^()\\s]+|\\([^()\\s]*\\))+\\)|\\*\\*[^*]+\\*\\*|__[^_]+__|\\*[^*\\n]+\\*|_[^_\\n]+_|`[^`\\n]+`)';

function renderInline(text: string, keyPrefix: string): ReactNode[] {
  const inlineRe = new RegExp(INLINE_TOKEN_SOURCE, 'g');
  const nodes: ReactNode[] = [];
  let lastIndex = 0;
  let idx = 0;

  let match: RegExpExecArray | null;
  while ((match = inlineRe.exec(text)) !== null) {
    if (match.index > lastIndex) {
      nodes.push(text.slice(lastIndex, match.index));
    }
    const token = match[0];
    const key = `${keyPrefix}-${idx++}`;

    if (token.startsWith('`') && token.endsWith('`') && token.length >= 2) {
      nodes.push(
        <code
          key={key}
          className="rounded-[4px] bg-surface-2 border border-border px-1.5 py-0.5 font-code text-[0.88em] text-text"
        >
          {token.slice(1, -1)}
        </code>,
      );
    } else if (
      (token.startsWith('**') && token.endsWith('**')) ||
      (token.startsWith('__') && token.endsWith('__'))
    ) {
      nodes.push(
        <strong key={key} className="font-semibold text-text">
          {renderInline(token.slice(2, -2), key)}
        </strong>,
      );
    } else if (
      (token.startsWith('*') && token.endsWith('*')) ||
      (token.startsWith('_') && token.endsWith('_'))
    ) {
      nodes.push(
        <em key={key} className="italic text-text">
          {renderInline(token.slice(1, -1), key)}
        </em>,
      );
    } else if (token.startsWith('[')) {
      const linkMatch = /^\[([^\]]+)\]\(((?:[^()\s]+|\([^()\s]*\))+)\)$/.exec(token);
      if (linkMatch) {
        const label = linkMatch[1] ?? '';
        const href = sanitizeMarkdownUrl(linkMatch[2] ?? '');
        if (href) {
          const isExternal = /^https?:/i.test(href);
          nodes.push(
            <a
              key={key}
              href={href}
              target={isExternal ? '_blank' : undefined}
              rel={isExternal ? 'noopener noreferrer nofollow' : undefined}
              className="text-accent underline decoration-accent/40 underline-offset-2 hover:decoration-accent transition-colors"
            >
              {label}
            </a>,
          );
        } else {
          // Reject unsafe URL protocols: render link label as plain inert text.
          nodes.push(<Fragment key={key}>{label}</Fragment>);
        }
      } else {
        nodes.push(token);
      }
    } else {
      nodes.push(token);
    }

    lastIndex = match.index + token.length;
  }

  if (lastIndex < text.length) {
    nodes.push(text.slice(lastIndex));
  }
  return nodes;
}

type Block =
  | { type: 'heading'; level: number; text: string }
  | { type: 'paragraph'; text: string }
  | { type: 'ul'; items: string[] }
  | { type: 'ol'; items: string[] }
  | { type: 'blockquote'; lines: string[] }
  | { type: 'code'; lang: string; code: string }
  | { type: 'hr' };

function parseBlocks(markdown: string): Block[] {
  const lines = markdown.replace(/\r\n/g, '\n').split('\n');
  const blocks: Block[] = [];
  let i = 0;

  while (i < lines.length) {
    const raw = lines[i] ?? '';
    const trimmed = raw.trim();

    if (!trimmed) {
      i += 1;
      continue;
    }

    // Fenced code block
    const fenceMatch = /^```(\w*)/.exec(trimmed);
    if (fenceMatch) {
      const lang = fenceMatch[1] ?? '';
      const codeLines: string[] = [];
      i += 1;
      while (i < lines.length && !(lines[i] ?? '').trim().startsWith('```')) {
        codeLines.push(lines[i] ?? '');
        i += 1;
      }
      if (i < lines.length) i += 1;
      blocks.push({ type: 'code', lang, code: codeLines.join('\n') });
      continue;
    }

    // Horizontal rule
    if (/^(-{3,}|\*{3,}|_{3,})$/.test(trimmed)) {
      blocks.push({ type: 'hr' });
      i += 1;
      continue;
    }

    // Heading (# through ####)
    const headingMatch = /^(#{1,4})\s+(.+?)\s*#*$/.exec(trimmed);
    if (headingMatch) {
      blocks.push({
        type: 'heading',
        level: headingMatch[1]?.length ?? 3,
        text: headingMatch[2] ?? '',
      });
      i += 1;
      continue;
    }

    // Blockquote
    if (trimmed.startsWith('>')) {
      const quoteLines: string[] = [];
      while (i < lines.length && (lines[i] ?? '').trim().startsWith('>')) {
        quoteLines.push((lines[i] ?? '').trim().replace(/^>\s?/, ''));
        i += 1;
      }
      blocks.push({ type: 'blockquote', lines: quoteLines });
      continue;
    }

    // Unordered list
    if (/^[-*+]\s+/.test(trimmed)) {
      const items: string[] = [];
      while (i < lines.length && /^[-*+]\s+/.test((lines[i] ?? '').trim())) {
        items.push((lines[i] ?? '').trim().replace(/^[-*+]\s+/, ''));
        i += 1;
      }
      blocks.push({ type: 'ul', items });
      continue;
    }

    // Ordered list
    if (/^\d+\.\s+/.test(trimmed)) {
      const items: string[] = [];
      while (i < lines.length && /^\d+\.\s+/.test((lines[i] ?? '').trim())) {
        items.push((lines[i] ?? '').trim().replace(/^\d+\.\s+/, ''));
        i += 1;
      }
      blocks.push({ type: 'ol', items });
      continue;
    }

    // Paragraph (consume consecutive non-special lines)
    const paraLines: string[] = [];
    while (i < lines.length) {
      const next = (lines[i] ?? '').trim();
      if (
        !next ||
        next.startsWith('```') ||
        /^#{1,4}\s+/.test(next) ||
        /^[-*+]\s+/.test(next) ||
        /^\d+\.\s+/.test(next) ||
        next.startsWith('>') ||
        /^(-{3,}|\*{3,}|_{3,})$/.test(next)
      ) {
        break;
      }
      paraLines.push(next);
      i += 1;
    }
    if (paraLines.length > 0) {
      blocks.push({ type: 'paragraph', text: paraLines.join(' ') });
    } else {
      i += 1;
    }
  }

  return blocks;
}

/**
 * Zero-dependency, XSS-safe Markdown renderer.
 * Renders purely through React elements with no raw HTML injection
 * and rejects unsafe URL protocols (javascript:, data:, vbscript:, //).
 */
export function MarkdownContent({
  content,
  className,
  compact = false,
}: MarkdownContentProps) {
  const blocks = parseBlocks(content);
  const bodySize = compact ? 'text-[14px] leading-[1.6]' : 'text-[15px] leading-[1.65]';

  if (blocks.length === 0) return null;

  return (
    <div
      className={cn(
        'min-w-0 max-w-full space-y-2.5 text-text-secondary break-words [overflow-wrap:anywhere]',
        bodySize,
        className,
      )}
    >
      {blocks.map((block, bIdx) => {
        const key = `md-${bIdx}`;
        switch (block.type) {
          case 'heading': {
            const cls =
              block.level <= 2
                ? 'font-sans text-[14px] font-semibold leading-snug text-text pt-1'
                : 'font-sans text-[13px] font-semibold leading-snug text-text pt-0.5';
            return (
              <p key={key} role="heading" aria-level={Math.min(6, block.level + 2)} className={cls}>
                {renderInline(block.text, key)}
              </p>
            );
          }
          case 'paragraph':
            return <p key={key}>{renderInline(block.text, key)}</p>;
          case 'ul':
            return (
              <ul key={key} className="list-disc space-y-1.5 pl-5 marker:text-text-muted">
                {block.items.map((item, idx) => (
                  <li key={`${key}-${idx}`} className="pl-0.5">
                    {renderInline(item, `${key}-${idx}`)}
                  </li>
                ))}
              </ul>
            );
          case 'ol':
            return (
              <ol key={key} className="list-decimal space-y-1.5 pl-5 marker:text-text-muted tabular-nums">
                {block.items.map((item, idx) => (
                  <li key={`${key}-${idx}`} className="pl-0.5">
                    {renderInline(item, `${key}-${idx}`)}
                  </li>
                ))}
              </ol>
            );
          case 'blockquote':
            return (
              <blockquote
                key={key}
                className="border-l-2 border-border-strong pl-3 py-0.5 text-text-muted space-y-1"
              >
                {block.lines.map((line, idx) => (
                  <p key={`${key}-${idx}`}>{renderInline(line, `${key}-${idx}`)}</p>
                ))}
              </blockquote>
            );
          case 'code':
            return (
              <pre
                key={key}
                className="max-w-full overflow-x-auto rounded-sm border border-border bg-bg p-3 font-code text-[12.5px] leading-relaxed text-text"
              >
                <code>{block.code}</code>
              </pre>
            );
          case 'hr':
            return <hr key={key} className="border-0 border-t border-border my-3" />;
        }
      })}
    </div>
  );
}

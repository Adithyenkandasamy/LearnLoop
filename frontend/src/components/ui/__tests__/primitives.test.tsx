import '@testing-library/jest-dom/vitest';
import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MarkdownContent, ProgressBar } from '@/components/ui';
import { clampProgress, sanitizeMarkdownUrl } from '@/lib/uiHelpers';

describe('ProgressBar', () => {
  it('clamps out-of-range and non-finite values safely', () => {
    expect(clampProgress(-15)).toBe(0);
    expect(clampProgress(142)).toBe(100);
    expect(clampProgress(Number.NaN)).toBe(0);
    expect(clampProgress(Number.POSITIVE_INFINITY)).toBe(0);
    expect(clampProgress(37.4)).toBe(37.4);
  });

  it('exposes accessible progressbar attributes for zero, partial, and complete states', () => {
    const { rerender } = render(<ProgressBar value={0} label="Course progress" showValue />);
    const bar = screen.getByRole('progressbar', { name: 'Course progress' });
    expect(bar).toHaveAttribute('aria-valuemin', '0');
    expect(bar).toHaveAttribute('aria-valuemax', '100');
    expect(bar).toHaveAttribute('aria-valuenow', '0');
    expect(screen.getByText('0%')).toBeInTheDocument();

    rerender(<ProgressBar value={125} label="Course progress" showValue />);
    expect(bar).toHaveAttribute('aria-valuenow', '100');
    expect(screen.getByText('100%')).toBeInTheDocument();
  });

  it('clamps negative values to zero in the rendered DOM', () => {
    render(<ProgressBar value={-25} label="Negative test" />);
    const bar = screen.getByRole('progressbar', { name: 'Negative test' });
    expect(bar).toHaveAttribute('aria-valuenow', '0');
  });
});

describe('MarkdownContent', () => {
  it('renders headings, paragraphs, bold, italic, lists, blockquotes, code, and hr', () => {
    const md = [
      '### Key Points',
      '',
      'Understand **gradients** and *backprop* using `dL/dw`.',
      '',
      '- First item',
      '- Second item',
      '',
      '1. Step one',
      '2. Step two',
      '',
      '> Core insight here.',
      '',
      '---',
      '',
      '```py',
      'x = x - lr * grad',
      '```',
    ].join('\n');

    const { container } = render(<MarkdownContent content={md} />);
    expect(screen.getByRole('heading', { name: 'Key Points' })).toBeInTheDocument();
    expect(screen.getByText('gradients').tagName).toBe('STRONG');
    expect(screen.getByText('backprop').tagName).toBe('EM');
    expect(screen.getByText('dL/dw').tagName).toBe('CODE');
    expect(screen.getByText('First item').tagName).toBe('LI');
    expect(screen.getByText('Step one').tagName).toBe('LI');
    expect(screen.getByText('Core insight here.')).toBeInTheDocument();
    expect(container.querySelector('hr')).toBeInTheDocument();
    expect(container.querySelector('pre code')).toHaveTextContent('x = x - lr * grad');
    expect(container.textContent).not.toContain('###');
  });

  it('never executes raw HTML or script tags (renders as inert text)', () => {
    const malicious = '<script>window.__xss = 1</script><img src=x onerror="alert(1)" />';
    const { container } = render(<MarkdownContent content={malicious} />);
    expect(container.querySelector('script')).toBeNull();
    expect(container.querySelector('img')).toBeNull();
    expect(container.textContent).toContain('<script>');
  });

  it('rejects dangerous URL protocols and safely opens https links', () => {
    expect(sanitizeMarkdownUrl('javascript:alert(1)')).toBeNull();
    expect(sanitizeMarkdownUrl('DATA:text/html,<script>alert(1)</script>')).toBeNull();
    expect(sanitizeMarkdownUrl('vbscript:msgbox(1)')).toBeNull();
    expect(sanitizeMarkdownUrl('//evil.example/path')).toBeNull();
    expect(sanitizeMarkdownUrl('https://example.com/docs')).toBe('https://example.com/docs');
    expect(sanitizeMarkdownUrl('/courses/123')).toBe('/courses/123');

    const md =
      '[Safe](https://example.com) and [Bad](javascript:alert(1)) and [Data](data:text/html,hi)';
    const { container } = render(<MarkdownContent content={md} />);
    const links = container.querySelectorAll('a');
    expect(links).toHaveLength(1);
    expect(links[0]).toHaveAttribute('href', 'https://example.com/');
    expect(links[0]).toHaveAttribute('rel', 'noopener noreferrer nofollow');
    expect(container.textContent).toContain('Safe and Bad and Data');
    expect(container.textContent).not.toContain('javascript:');
    expect(container.textContent).not.toContain('data:text/html');
  });
});

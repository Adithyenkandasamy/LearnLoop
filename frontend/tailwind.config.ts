import type { Config } from 'tailwindcss';

const config: Config = {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    screens: {
      sm: '640px',
      md: '768px',
      nav: '960px',
      lg: '1024px',
      xl: '1280px',
      '2xl': '1536px',
    },
    extend: {
      maxWidth: {
        shell: 'min(96vw, 90rem)',
        'shell-wide': 'min(96vw, 100rem)',
        'dialog-sm': 'min(calc(100vw - 2rem), 24rem)',
        'dialog-md': 'min(calc(100vw - 2rem), 32rem)',
        'dialog-lg': 'min(calc(100vw - 2rem), 42rem)',
      },
      fontSize: {
        'display-fluid': ['clamp(2.5rem, 4.6vw, 4.75rem)', { lineHeight: '1.02', letterSpacing: '-0.025em' }],
        'h1-fluid': ['clamp(2rem, 1.5rem + 1.6vw, 2.75rem)', { lineHeight: '1.1', letterSpacing: '-0.02em' }],
        'h2-fluid': ['clamp(1.375rem, 1.15rem + 0.8vw, 1.875rem)', { lineHeight: '1.18', letterSpacing: '-0.015em' }],
        'h3-fluid': ['clamp(1.125rem, 1.02rem + 0.35vw, 1.3125rem)', { lineHeight: '1.3' }],
      },
      spacing: {
        gutter: 'var(--page-gutter)',
        'section-gap': 'var(--section-gap)',
        header: 'var(--header-height)',
      },
      colors: {
        /* Canonical editorial tokens */
        bg: 'var(--color-bg)',
        'bg-subtle': 'var(--color-bg-subtle)',
        'surface-1': 'var(--color-surface-1)',
        'surface-2': 'var(--color-surface-2)',
        'surface-3': 'var(--color-surface-3)',
        border: 'var(--color-border)',
        'border-strong': 'var(--color-border-strong)',
        text: 'var(--color-text)',
        'text-secondary': 'var(--color-text-secondary)',
        'text-muted': 'var(--color-text-muted)',
        accent: 'var(--color-accent)',
        'accent-hover': 'var(--color-accent-hover)',
        'accent-pressed': 'var(--color-accent-pressed)',
        'accent-soft': 'var(--color-accent-soft)',
        'on-accent': 'var(--color-on-accent)',
        focus: 'var(--color-focus)',
        sage: 'var(--color-sage)',
        success: 'var(--color-success)',
        'success-soft': 'var(--color-success-soft)',
        warning: 'var(--color-warning)',
        'warning-soft': 'var(--color-warning-soft)',
        danger: 'var(--color-danger)',
        'danger-soft': 'var(--color-danger-soft)',
        track: 'var(--color-track)',
        upcoming: 'var(--color-upcoming)',
        completed: 'var(--color-completed)',

        /* Legacy aliases mapped to canonical variables */
        surface: 'var(--surface)',
        ink: 'var(--ink)',
        'ink-muted': 'var(--ink-muted)',
        'accent-strong': 'var(--accent-strong)',
        'accent-text': 'var(--accent-text)',
        'accent-ink': 'var(--accent-ink)',
        done: 'var(--done)',
        highlight: 'var(--highlight)',
        'highlight-wash': 'var(--highlight-wash)',
      },
      fontFamily: {
        /* Strictly two webfont families: Newsreader (editorial) + Inter (UI/data) */
        serif: ['"Newsreader"', 'Georgia', 'Cambria', '"Times New Roman"', 'serif'],
        sans: ['"Inter"', 'system-ui', '-apple-system', 'BlinkMacSystemFont', '"Segoe UI"', 'sans-serif'],
        mono: ['"Inter"', 'system-ui', '-apple-system', 'sans-serif'],
        code: ['ui-monospace', 'SFMono-Regular', 'Menlo', 'Monaco', 'Consolas', 'monospace'],
      },
      borderRadius: {
        sm: '8px',
        DEFAULT: '10px',
        md: '10px',
        lg: '12px',
        card: '12px',
        full: '999px',
      },
      boxShadow: {
        overlay: 'var(--shadow-overlay)',
        popover: 'var(--shadow-popover)',
        /* Legacy stamp names neutralized to quiet flat elevation */
        stamp: 'var(--shadow-overlay)',
        'stamp-sm': 'var(--shadow-popover)',
        'stamp-none': 'none',
      },
      transitionTimingFunction: {
        paper: 'cubic-bezier(0.2, 0.8, 0.2, 1)',
      },
      transitionDuration: {
        fast: '140ms',
        base: '180ms',
        drawer: '180ms',
        celebrate: '500ms',
      },
    },
  },
  plugins: [],
};

export default config;

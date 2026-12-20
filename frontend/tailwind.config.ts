import type { Config } from 'tailwindcss';

const config: Config = {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        bg: 'var(--bg)',
        surface: 'var(--surface)',
        'surface-2': 'var(--surface-2)',
        border: 'var(--border)',
        ink: 'var(--ink)',
        'ink-muted': 'var(--ink-muted)',
        accent: 'var(--accent)',
        'accent-strong': 'var(--accent-strong)',
        'accent-text': 'var(--accent-text)',
        'accent-ink': 'var(--accent-ink)',
        done: 'var(--done)',
        highlight: 'var(--highlight)',
        'highlight-wash': 'var(--highlight-wash)',
        danger: 'var(--danger)',
      },
      fontFamily: {
        serif: ['"Fraunces"', 'Georgia', 'Cambria', '"Times New Roman"', 'serif'],
        sans: ['"Geist"', '"Instrument Sans"', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['"Geist Mono"', 'ui-monospace', 'SFMono-Regular', 'Menlo', 'monospace'],
      },
      borderRadius: {
        sm: '6px',
        DEFAULT: '10px',
        md: '10px',
        lg: '10px',
        full: '999px',
      },
      boxShadow: {
        stamp: '2px 2px 0 0 var(--ink)',
        'stamp-sm': '1px 1px 0 0 var(--ink)',
        'stamp-none': '0 0 0 0 var(--ink)',
      },
      transitionTimingFunction: {
        paper: 'cubic-bezier(0.2, 0.8, 0.2, 1)',
      },
      transitionDuration: {
        fast: '120ms',
        base: '200ms',
        celebrate: '600ms',
      },
    },
  },
  plugins: [],
};

export default config;

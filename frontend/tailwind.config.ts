import type { Config } from 'tailwindcss';

const config: Config = {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    screens: {
      sm: '640px',
      md: '768px',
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
        'display-fluid': ['clamp(2rem, 1.35rem + 2.6vw, 3.5rem)', { lineHeight: '1.08', letterSpacing: '-0.025em' }],
        'h1-fluid': ['clamp(1.65rem, 1.25rem + 1.6vw, 2.5rem)', { lineHeight: '1.12', letterSpacing: '-0.02em' }],
        'h2-fluid': ['clamp(1.3rem, 1.1rem + 0.8vw, 1.85rem)', { lineHeight: '1.18', letterSpacing: '-0.02em' }],
        'h3-fluid': ['clamp(1.1rem, 1.02rem + 0.35vw, 1.3rem)', { lineHeight: '1.25' }],
      },
      spacing: {
        gutter: 'var(--page-gutter)',
        'section-gap': 'var(--section-gap)',
      },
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

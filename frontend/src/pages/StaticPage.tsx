import { Link } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import { BrandLogo, Button, ThemeToggle } from '@/components/ui';
import { useScrolled } from '@/hooks/useScrolled';
import { cn } from '@/lib/cn';

export type StaticPageKey = 'about' | 'contact' | 'privacy' | 'terms';

interface PageSection {
  heading: string;
  body: string;
}

interface PageCopy {
  kicker: string;
  title: string;
  lead: string;
  updated: string;
  sections: ReadonlyArray<PageSection>;
}

const PAGE_COPY: Record<StaticPageKey, PageCopy> = {
  about: {
    kicker: 'About Kramet Learn',
    title: 'Long videos deserve a syllabus, not a scrub bar.',
    lead: 'Kramet Learn turns multi-hour YouTube lectures and playlists into calm, topic-boundary study plans with grounded notes and honest progress tracking.',
    updated: 'Last updated December 2026',
    sections: [
      {
        heading: 'Why we built this',
        body: 'Technical lectures are easy to bookmark and hard to finish. Dividing a three-hour video into equal clock slices cuts ideas in half. Kramet Learn analyzes real transcript timestamps so every study day finishes at a natural concept boundary whenever possible.',
      },
      {
        heading: 'Honest AI usage',
        body: 'Outline extraction, summaries, quizzes, and the course assistant run through a real language model configured via your environment. Kramet Learn never invents placeholder lessons, fake transcripts, or fabricated quiz scores when an API key or caption file is missing.',
      },
      {
        heading: 'Built to respect your time',
        body: 'Watch coverage only counts unique seconds played while the tab is active, capped at 2x speed. Rewatching does not inflate streaks, and one automatic streak freeze per rolling seven days keeps normal life from erasing momentum.',
      },
    ],
  },
  contact: {
    kicker: 'Contact',
    title: 'Questions, bug reports, and feedback.',
    lead: 'Kramet Learn is designed to be self-hostable and transparent. Reach the maintainers through your deployment channel or project repository.',
    updated: 'Last updated December 2026',
    sections: [
      {
        heading: 'Reporting an issue',
        body: 'When reporting a transcript parsing issue, scheduling quirk, or API error, include the video format (single video, short link, or playlist), the error code shown in the UI, and whether you used an uploaded SRT/VTT file or YouTube metadata.',
      },
      {
        heading: 'Self-hosted deployments',
        body: 'Use GET /api/health and GET /api/health/config on the backend to verify database connectivity and which integrations (YouTube Data API and Anthropic) are configured without exposing secret values.',
      },
      {
        heading: 'Security disclosures',
        body: 'Do not post API keys, JWT secrets, refresh cookies, or private transcripts in public issue trackers. Rotate credentials immediately if a local .env file is ever shared accidentally.',
      },
    ],
  },
  privacy: {
    kicker: 'Privacy Policy',
    title: 'Your study data belongs to you.',
    lead: 'Every course, note, schedule, quiz attempt, and streak entry is strictly scoped to your account ID on the backend.',
    updated: 'Last updated December 2026',
    sections: [
      {
        heading: 'What Kramet Learn stores',
        body: 'We store your email, display name, password hash (Argon2id), preferred IANA timezone, theme preference, courses you create, transcripts you upload or paste, generated outlines, notes, quiz attempts, and deduplicated watch intervals.',
      },
      {
        heading: 'Sessions and cookies',
        body: 'Authentication uses short-lived JWT access tokens paired with rotating HTTP-only refresh cookies and double-submit CSRF protection. Only UI preferences such as color theme are stored in browser localStorage.',
      },
      {
        heading: 'Export and deletion',
        body: 'You can export your study data as JSON and permanently delete your account—cascading across all courses, notes, progress intervals, and conversations—from the Settings page at any time.',
      },
      {
        heading: 'Third-party APIs',
        body: 'When configured, video metadata requests go to the YouTube Data API and transcript processing requests go to Anthropic Claude. Embedded playback uses the standard YouTube IFrame Player API.',
      },
    ],
  },
  terms: {
    kicker: 'Terms of Use',
    title: 'Plain-spoken terms for using Kramet Learn.',
    lead: 'Kramet Learn helps you organize study material you are legally allowed to watch on YouTube or transcripts you supply yourself.',
    updated: 'Last updated December 2026',
    sections: [
      {
        heading: 'YouTube and transcript compliance',
        body: 'Kramet Learn does not download or redistribute YouTube video files. Playback runs through the official YouTube IFrame embed. Unofficial transcript scraping is disabled by default (ENABLE_UNOFFICIAL_TRANSCRIPTS=false) to respect YouTube Terms of Service.',
      },
      {
        heading: 'User-provided transcripts',
        body: 'If captions are unavailable, you may upload SRT/VTT files or paste plain text that you have permission to use. Plain text without timestamps is labeled clearly so the app never invents fake seek positions.',
      },
      {
        heading: 'Accuracy of generated study aids',
        body: 'AI-generated outlines, summaries, quizzes, and assistant replies can contain mistakes despite transcript grounding and quote verification. Always cross-check critical concepts against the original lecture.',
      },
    ],
  },
};

export interface StaticPageProps {
  page: StaticPageKey;
}

export function StaticPage({ page }: StaticPageProps) {
  const copy = PAGE_COPY[page];
  const scrolled = useScrolled(8);

  return (
    <div className="min-h-[100dvh] bg-bg text-ink flex flex-col overflow-x-clip">
      <header
        className={cn(
          'sticky top-0 z-30 border-b transition-[background-color,border-color,backdrop-filter] duration-base ease-paper',
          scrolled ? 'kl-nav-scrolled' : 'border-border bg-bg',
        )}
      >
        <div className="mx-auto w-full max-w-[1440px] 2xl:max-w-[1600px] px-3 sm:px-6 lg:px-8 xl:px-12 h-14 sm:h-16 flex items-center justify-between gap-2 sm:gap-4">
          <Link to="/" className="inline-flex items-center shrink-0">
            <BrandLogo
              markSize={20}
              className="sm:[&_img]:h-6 sm:[&_img]:w-6 [&_.font-serif]:text-[16px] sm:[&_.font-serif]:text-[20px] whitespace-nowrap"
            />
          </Link>
          <div className="flex items-center gap-2 sm:gap-3 shrink-0">
            <ThemeToggle compact className="h-8 w-8 sm:h-9 sm:w-9" />
            <Link to="/">
              <Button
                variant="secondary"
                size="sm"
                className="px-2.5 sm:px-3 text-[12px] sm:text-[13px]"
                leftIcon={<ArrowLeft className="h-3.5 w-3.5" strokeWidth={1.75} />}
              >
                Back to home
              </Button>
            </Link>
          </div>
        </div>
      </header>

      <main className="flex-1 mx-auto w-full max-w-[70ch] px-4 sm:px-6 py-[clamp(2.5rem,6vw,5rem)]">
        <p className="font-mono text-[11px] uppercase tracking-[0.08em] text-accent-text mb-3">
          {copy.kicker}
        </p>
        <h1 className="font-serif text-[clamp(1.85rem,2.8vw+1rem,2.85rem)] font-medium text-ink leading-[1.12]">
          {copy.title}
        </h1>
        <p className="mt-4 text-[clamp(1rem,0.35vw+0.9rem,1.125rem)] leading-[1.6] text-ink-muted">
          {copy.lead}
        </p>
        <p className="mt-3 font-mono text-[12px] text-ink-muted">{copy.updated}</p>

        <div className="mt-10 sm:mt-12 flex flex-col divide-y divide-border border-t border-border">
          {copy.sections.map((section) => (
            <section key={section.heading} className="py-6 sm:py-7">
              <h2 className="font-serif text-[clamp(1.25rem,0.6vw+1rem,1.5rem)] font-medium text-ink">
                {section.heading}
              </h2>
              <p className="mt-2.5 max-w-[65ch] text-[clamp(0.9375rem,0.2vw+0.875rem,1rem)] leading-[1.7] text-ink-muted">
                {section.body}
              </p>
            </section>
          ))}
        </div>
      </main>

      <footer className="border-t border-border py-6">
        <div className="mx-auto w-full max-w-[1440px] 2xl:max-w-[1600px] px-4 sm:px-6 lg:px-8 xl:px-12 flex flex-wrap items-center justify-between gap-4 text-[13px] text-ink-muted">
          <span>Kramet Learn</span>
          <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
            <Link to="/about" className="hover:text-ink">About</Link>
            <Link to="/contact" className="hover:text-ink">Contact</Link>
            <Link to="/privacy" className="hover:text-ink">Privacy</Link>
            <Link to="/terms" className="hover:text-ink">Terms</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}

export default StaticPage;

import '@testing-library/jest-dom/vitest';
import { fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { beforeAll, describe, expect, it, vi } from 'vitest';
import { LandingPage } from '@/pages/LandingPage';
import { StaticPage } from '@/pages/StaticPage';

beforeAll(() => {
  Object.defineProperty(window, 'matchMedia', {
    writable: true,
    value: vi.fn().mockImplementation((query: string) => ({
      matches: false,
      media: query,
      onchange: null,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    })),
  });
});

function SignupEcho() {
  const location = useLocation();
  return <div data-testid="signup-route">{location.pathname + location.search}</div>;
}

function renderLanding() {
  return render(
    <MemoryRouter initialEntries={['/']}>
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/signup" element={<SignupEcho />} />
        <Route path="/login" element={<div>Login view</div>} />
        <Route path="/about" element={<StaticPage page="about" />} />
        <Route path="/contact" element={<StaticPage page="contact" />} />
        <Route path="/privacy" element={<StaticPage page="privacy" />} />
        <Route path="/terms" element={<StaticPage page="terms" />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('LandingPage', () => {
  it('renders exact hero copy and explicitly labels preview data as Sample course', () => {
    renderLanding();
    const h1 = screen.getByRole('heading', { level: 1 });
    expect(h1).toHaveTextContent(
      'Turn any YouTube lecture into a learning journey you actually finish.',
    );
    expect(
      screen.getByText(
        'Paste a YouTube video, choose your daily study time, and let AI transform hours of content into structured lessons.',
      ),
    ).toBeInTheDocument();
    expect(screen.getAllByText('Sample course').length).toBeGreaterThanOrEqual(2);
  });

  it('validates YouTube URL inline and routes valid URLs to /signup?url=<encoded>', () => {
    renderLanding();
    const input = screen.getByLabelText('YouTube video or playlist URL');
    const form = input.closest('form');
    expect(form).not.toBeNull();

    fireEvent.change(input, { target: { value: 'https://example.com/not-youtube' } });
    fireEvent.submit(form!);
    expect(screen.getByText(/Enter a valid YouTube URL/i)).toBeInTheDocument();

    const validUrl = 'https://youtu.be/dQw4w9WgXcQ';
    fireEvent.change(input, { target: { value: validUrl } });
    fireEvent.submit(form!);

    const expectedEncoded = encodeURIComponent('https://www.youtube.com/watch?v=dQw4w9WgXcQ');
    expect(screen.getByTestId('signup-route')).toHaveTextContent(
      `/signup?url=${expectedEncoded}`,
    );
  });

  it('switches interactive preview tabs cleanly', () => {
    renderLanding();
    const previewTabs = screen.getByRole('tablist', { name: 'Product preview views' });
    fireEvent.click(within(previewTabs).getByRole('tab', { name: 'Daily Plan' }));
    expect(screen.getByText('Optimization & adaptive step sizes')).toBeInTheDocument();

    fireEvent.click(within(previewTabs).getByRole('tab', { name: 'Player with Notes' }));
    expect(screen.getByText('Click a timestamp to jump')).toBeInTheDocument();

    fireEvent.click(within(previewTabs).getByRole('tab', { name: 'Dashboard' }));
    expect(screen.getByText('Daily study goal')).toBeInTheDocument();
  });

  it('renders boundary explainer comparing arbitrary splits and topic-boundary plan', () => {
    renderLanding();
    expect(
      screen.getByRole('heading', { level: 2, name: 'Why not equal-time splits?' }),
    ).toBeInTheDocument();
    expect(screen.getByText('Arbitrary 60-minute cuts')).toBeInTheDocument();
    expect(screen.getByText('Kramet Learn boundary-aware plan')).toBeInTheDocument();
  });

  it('contains zero dead links in the footer', () => {
    renderLanding();
    const footerNav = screen.getByRole('navigation', { name: 'Footer navigation' });
    const links = within(footerNav).getAllByRole('link');
    const hrefs = links.map((l) => l.getAttribute('href'));
    expect(hrefs).toEqual(['/#preview', '/#features', '/about', '/contact', '/privacy', '/terms']);
    for (const href of hrefs) {
      expect(href).not.toBe('#');
      expect(href).toBeTruthy();
    }
  });
});

describe('StaticPage', () => {
  it.each([
    ['about', 'Long videos deserve a syllabus, not a scrub bar.'],
    ['contact', 'Questions, bug reports, and feedback.'],
    ['privacy', 'Your study data belongs to you.'],
    ['terms', 'Plain-spoken terms for using Kramet Learn.'],
  ] as const)('renders %s page with back link', (page, heading) => {
    render(
      <MemoryRouter>
        <StaticPage page={page} />
      </MemoryRouter>,
    );
    expect(screen.getByRole('heading', { level: 1, name: heading })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Back to home' })).toHaveAttribute('href', '/');
  });
});

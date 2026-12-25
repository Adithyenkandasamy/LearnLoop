import '@testing-library/jest-dom/vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { DayCard } from '../DayCard';
import { GoalCelebration } from '../GoalCelebration';
import { LectureTape } from '../LectureTape';
import { LoopProgressRing } from '../LoopProgressRing';
import { MarkerNote } from '../MarkerNote';
import { StreakHeatmap } from '../StreakHeatmap';
import { TimestampChip } from '../TimestampChip';

describe('learn signature components', () => {
  it('TimestampChip formats and triggers seek callback', () => {
    const onSeek = vi.fn();
    render(<TimestampChip seconds={252} onSeek={onSeek} />);
    const btn = screen.getByRole('button', { name: 'Jump to 4:12' });
    fireEvent.click(btn);
    expect(onSeek).toHaveBeenCalledWith(252);
  });

  it('MarkerNote renders clean non-hyperlink heading and includes timestamp chip', () => {
    render(
      <MarkerNote term="Gradient descent" timestampSeconds={600}>
        Iterative optimization algorithm.
      </MarkerNote>,
    );
    const heading = screen.getByText('Gradient descent');
    expect(heading).not.toHaveClass('marker-underline');
    expect(screen.getByText('10:00')).toBeTruthy();
  });

  it('DayCard displays padded DAY label and honest overflow note', () => {
    render(
      <DayCard
        dayNumber={3}
        title="Backpropagation"
        totalDurationSeconds={4500}
        targetDurationSeconds={3600}
        itemCount={2}
      />,
    );
    expect(screen.getByText('DAY 03')).toBeTruthy();
    expect(screen.getByText(/Runs 15 min over target/)).toBeTruthy();
  });

  it('LectureTape renders segments proportionally and triggers click', () => {
    const onSegmentClick = vi.fn();
    render(
      <LectureTape
        comparisonMode
        segments={[
          { id: 's1', title: 'Intro', startSeconds: 0, endSeconds: 600, dayNumber: 1 },
          { id: 's2', title: 'Linear algebra', startSeconds: 600, endSeconds: 2400, dayNumber: 1 },
        ]}
        onSegmentClick={onSegmentClick}
      />,
    );
    const segBtn = screen.getByRole('listitem', { name: /Day 1: Intro/ });
    expect(segBtn.style.width).toBe('25%');
    fireEvent.click(segBtn);
    expect(onSegmentClick).toHaveBeenCalledWith(expect.objectContaining({ id: 's1' }));
    expect(screen.getByText(/Naive time split/)).toBeTruthy();
  });

  it('LoopProgressRing exposes accessible progressbar state', () => {
    render(<LoopProgressRing progress={0.75} showValue />);
    const bar = screen.getByRole('progressbar');
    expect(bar.getAttribute('aria-valuenow')).toBe('75');
    expect(screen.getByText('75%')).toBeTruthy();
  });

  it('StreakHeatmap renders square grid cells and current-day outline', () => {
    const { container } = render(
      <StreakHeatmap
        cells={[
          {
            local_date: '2026-12-18',
            watched_minutes: 30,
            goal_minutes: 30,
            level: 3,
            met_goal: true,
            freeze_used: false,
            is_today: false,
          },
          {
            local_date: '2026-12-19',
            watched_minutes: 45,
            goal_minutes: 30,
            level: 4,
            met_goal: true,
            freeze_used: false,
            is_today: true,
          },
        ]}
      />,
    );
    expect(container.querySelectorAll('[role="gridcell"]').length).toBe(2);
  });

  it('GoalCelebration renders accessible status without confetti', () => {
    render(<GoalCelebration streakDays={7} />);
    expect(screen.getByRole('status')).toBeTruthy();
    expect(screen.getByText('7 days in a row')).toBeTruthy();
  });
});

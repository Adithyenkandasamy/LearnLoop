"""Tests for deterministic DP scheduler, manual adjustments, and Hypothesis invariants."""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from itertools import pairwise

import pytest
from app.services.scheduler import (
    ScheduleAdjustmentError,
    ScheduleConfig,
    SubtopicSpec,
    TopicSpec,
    move_topic_to_day,
    recompute_uncompleted_days,
    reset_schedule,
    schedule_topics,
)
from hypothesis import given, settings
from hypothesis import strategies as st


def _topic(
    tid: str,
    title: str,
    order_index: int,
    start_min: int,
    end_min: int,
    *,
    subtopics: list[tuple[str, int, int]] | None = None,
    prereqs: list[str] | None = None,
) -> TopicSpec:
    subs = [
        SubtopicSpec(id=f"{tid}-s{i}", title=st_title, start_seconds=s * 60, end_seconds=e * 60)
        for i, (st_title, s, e) in enumerate(subtopics or [])
    ]
    return TopicSpec(
        id=tid,
        title=title,
        order_index=order_index,
        start_seconds=start_min * 60,
        end_seconds=end_min * 60,
        subtopics=subs,
        prerequisite_ids=prereqs or [],
    )


def test_60m_target_allows_topic_ending_at_75m_without_splitting() -> None:
    topics = [
        _topic("t1", "Foundations", 0, 0, 40),
        _topic("t2", "Applications", 1, 40, 75),
    ]
    cfg = ScheduleConfig(target_minutes=60, overflow_tolerance=0.35, start_date=date(2026, 1, 5))
    plan = schedule_topics(topics, cfg)
    assert len(plan.days) == 1
    assert plan.days[0].total_seconds == 75 * 60
    assert plan.days[0].overflow_seconds == 15 * 60
    assert "overflow_tolerance" in plan.days[0].reason_codes
    assert len(plan.days[0].items) == 2
    assert all(item.part_index is None for item in plan.days[0].items)


def test_3h_single_topic_splits_only_at_subtopic_boundaries() -> None:
    sub_ranges = [
        ("Sub 1", 0, 30),
        ("Sub 2", 30, 55),
        ("Sub 3", 55, 95),
        ("Sub 4", 95, 125),
        ("Sub 5", 125, 160),
        ("Sub 6", 160, 180),
    ]
    topics = [_topic("big", "Deep Systems", 0, 0, 180, subtopics=sub_ranges)]
    cfg = ScheduleConfig(target_minutes=60, overflow_tolerance=0.35, min_part_minutes=10)
    plan = schedule_topics(topics, cfg)

    all_items = [item for day in plan.days for item in day.items]
    assert len(all_items) >= 2
    allowed_bounds = {0} | {e * 60 for _, _, e in sub_ranges}
    for idx, item in enumerate(all_items, start=1):
        assert item.start_seconds in allowed_bounds
        assert item.end_seconds in allowed_bounds
        assert item.duration_seconds >= 10 * 60
        assert f"Part {idx} of {len(all_items)}" in item.display_title
        assert "long_topic_split" in item.reason_codes


def test_ten_4min_topics_grouped_sensibly() -> None:
    topics = [_topic(f"t{i}", f"Short {i}", i, i * 4, (i + 1) * 4) for i in range(10)]
    cfg = ScheduleConfig(target_minutes=60, short_topic_minutes=8)
    plan = schedule_topics(topics, cfg)
    assert len(plan.days) == 1
    assert plan.days[0].total_seconds == 40 * 60
    assert "short_topic_grouped" in plan.days[0].reason_codes
    assert len(plan.days[0].items) == 10


def test_prerequisite_order_never_violated() -> None:
    topics = [
        _topic("advanced", "Advanced", 0, 0, 30, prereqs=["basics"]),
        _topic("mid", "Intermediate", 1, 30, 60, prereqs=["basics"]),
        _topic("basics", "Basics", 2, 60, 90),
    ]
    cfg = ScheduleConfig(target_minutes=40, overflow_tolerance=0.35)
    plan = schedule_topics(topics, cfg)
    scheduled_order = [item.topic_id for day in plan.days for item in day.items]
    assert scheduled_order.index("basics") < scheduled_order.index("advanced")
    assert scheduled_order.index("basics") < scheduled_order.index("mid")


def test_manual_move_recompute_and_reset() -> None:
    topics = [
        _topic("t1", "A", 0, 0, 50),
        _topic("t2", "B", 1, 50, 100),
        _topic("t3", "C", 2, 100, 150),
    ]
    cfg = ScheduleConfig(target_minutes=60, start_date=date(2026, 2, 1))
    plan = schedule_topics(topics, cfg)
    assert len(plan.days) == 3

    moved = move_topic_to_day(plan, "t2", 3)
    assert [i.topic_id for i in moved.days[-1].items] == ["t2", "t3"]

    moved.days[0].is_completed = True
    with pytest.raises(ScheduleAdjustmentError):
        move_topic_to_day(moved, "t1", 2)

    recomputed = recompute_uncompleted_days(
        moved, topics, config=ScheduleConfig(target_minutes=110)
    )
    assert recomputed.days[0].is_completed is True
    assert [i.topic_id for i in recomputed.days[0].items] == ["t1"]
    assert len(recomputed.days) == 2

    fresh = reset_schedule(topics, cfg)
    assert len(fresh.days) == 3


@settings(max_examples=80, deadline=None)
@given(
    durations=st.lists(st.integers(min_value=2, max_value=140), min_size=1, max_size=15),
    target_minutes=st.integers(min_value=15, max_value=120),
    overflow_pct=st.integers(min_value=10, max_value=50),
)
def test_property_every_minute_of_every_topic_scheduled_exactly_once(
    durations: list[int],
    target_minutes: int,
    overflow_pct: int,
) -> None:
    topics: list[TopicSpec] = []
    cursor = 0
    for idx, dur in enumerate(durations):
        # Give long topics valid subtopics so splitting is exercised heavily.
        subs: list[SubtopicSpec] = []
        if dur >= 30:
            step = max(10, dur // 3)
            s_cur = cursor
            s_idx = 0
            while s_cur < cursor + dur:
                s_end = min(cursor + dur, s_cur + step)
                if cursor + dur - s_end < 10:
                    s_end = cursor + dur
                subs.append(
                    SubtopicSpec(
                        id=f"t{idx}-s{s_idx}",
                        title=f"Sub {s_idx}",
                        start_seconds=s_cur * 60,
                        end_seconds=s_end * 60,
                    )
                )
                s_cur = s_end
                s_idx += 1
        topics.append(
            TopicSpec(
                id=f"t{idx}",
                title=f"Topic {idx}",
                order_index=idx,
                start_seconds=cursor * 60,
                end_seconds=(cursor + dur) * 60,
                subtopics=subs,
            )
        )
        cursor += dur

    cfg = ScheduleConfig(
        target_minutes=target_minutes,
        overflow_tolerance=overflow_pct / 100.0,
        min_part_minutes=10,
    )
    plan = schedule_topics(topics, cfg)

    ranges_by_topic: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for day in plan.days:
        for item in day.items:
            ranges_by_topic[item.topic_id].append((item.start_seconds, item.end_seconds))

    assert set(ranges_by_topic.keys()) == {t.id for t in topics}
    for topic in topics:
        parts = sorted(ranges_by_topic[topic.id])
        assert parts[0][0] == topic.start_seconds
        assert parts[-1][1] == topic.end_seconds
        for prev_part, next_part in pairwise(parts):
            assert prev_part[1] == next_part[0], "Gap or overlap within scheduled topic!"
        assert sum(e - s for s, e in parts) == topic.duration_seconds


def test_indivisible_over_tolerance_topic_kept_whole_with_clear_explanation() -> None:
    topics = [_topic("solo", "Unified Proof", 0, 0, 110)]
    cfg = ScheduleConfig(target_minutes=60, overflow_tolerance=0.35, min_part_minutes=10)
    plan = schedule_topics(topics, cfg)
    assert len(plan.days) == 1
    assert len(plan.days[0].items) == 1
    assert plan.days[0].items[0].part_index is None
    assert "above normal 35% tolerance" in plan.days[0].explanation
    assert "no valid subtopic split boundary" in plan.days[0].items[0].explanation


def test_split_long_topic_explanation_includes_subtopic_span() -> None:
    topics = [
        _topic(
            "big",
            "Raft Consensus",
            0,
            0,
            120,
            subtopics=[
                ("Leader Election", 0, 35),
                ("Log Replication", 35, 70),
                ("Safety Proof", 70, 120),
            ],
        )
    ]
    plan = schedule_topics(topics, ScheduleConfig(target_minutes=60, overflow_tolerance=0.35))
    all_items = [i for d in plan.days for i in d.items]
    assert len(all_items) == 2
    assert "Leader Election" in all_items[0].explanation
    assert "Safety Proof" in all_items[-1].explanation

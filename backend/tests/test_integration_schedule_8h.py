"""8-hour (480 min) realistic lecture scheduling validation."""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from itertools import pairwise

from app.services.scheduler import ScheduleConfig, SubtopicSpec, TopicSpec, schedule_topics


def _build_8h_course() -> list[TopicSpec]:
    """Build a realistic 480-minute systems-engineering lecture course."""
    raw_topics: list[tuple[str, str, int, list[tuple[str, int]], list[str]]] = [
        ("t01", "Welcome & Course Map", 5, [], []),
        ("t02", "Storage Hardware Basics", 42, [], ["t01"]),
        ("t03", "Indexing: B-Trees & LSM-Trees", 68, [], ["t02"]),
        ("t04", "Quick Checkpoint: Read vs Write Amp", 6, [], ["t03"]),
        (
            "t05",
            "Deep Dive: Distributed Consensus (Raft & Paxos)",
            115,
            [
                ("Failure Models & Partial Synchrony", 20),
                ("Leader Election & Terms", 25),
                ("Log Replication & Safety Proof", 30),
                ("Membership Changes & Snapshots", 25),
                ("Linearizable Reads in Practice", 15),
            ],
            ["t02"],
        ),
        ("t06", "Transactions & Isolation Levels", 54, [], ["t03"]),
        ("t07", "Two-Phase Commit vs Sagas", 38, [], ["t05", "t06"]),
        ("t08", "Replication & Partitioning Strategies", 48, [], ["t05"]),
        ("t09", "Caching & CDN Invalidation", 32, [], ["t08"]),
        ("t10", "Observability Recap", 4, [], ["t09"]),
        ("t11", "End-to-End Architecture Case Study", 62, [], ["t07", "t08", "t09"]),
        ("t12", "Wrap-up & Study Checklist", 6, [], ["t11"]),
    ]

    topics: list[TopicSpec] = []
    cursor_s = 0
    for idx, (tid, title, minutes, raw_subs, prereqs) in enumerate(raw_topics):
        topic_end_s = cursor_s + minutes * 60
        subs: list[SubtopicSpec] = []
        sub_cursor = cursor_s
        for s_idx, (sub_title, sub_min) in enumerate(raw_subs):
            sub_end = sub_cursor + sub_min * 60
            subs.append(
                SubtopicSpec(
                    id=f"{tid}-s{s_idx + 1}",
                    title=sub_title,
                    start_seconds=sub_cursor,
                    end_seconds=sub_end,
                )
            )
            sub_cursor = sub_end
        if subs:
            assert sub_cursor == topic_end_s
        topics.append(
            TopicSpec(
                id=tid,
                title=title,
                order_index=idx,
                start_seconds=cursor_s,
                end_seconds=topic_end_s,
                subtopics=subs,
                prerequisite_ids=prereqs,
            )
        )
        cursor_s = topic_end_s

    assert cursor_s == 480 * 60
    return topics


def test_8_hour_lecture_schedule_respects_all_invariants() -> None:
    topics = _build_8h_course()
    by_id = {t.id: t for t in topics}
    config = ScheduleConfig(
        target_minutes=60,
        overflow_tolerance=0.35,
        split_threshold_ratio=1.5,
        min_part_minutes=10,
        short_topic_minutes=8,
        rebalance_final_days=True,
        start_date=date(2026, 6, 1),
    )

    plan = schedule_topics(topics, config)

    # Print human-readable table for audit visibility (-s).
    print("\n=== 8-Hour Lecture Schedule (Target: 60 min/day) ===")
    for day in plan.days:
        total_min = day.total_seconds / 60
        codes = ",".join(day.reason_codes)
        print(f"Day {day.day_number:02d} ({day.study_date}) — {total_min:5.1f} min [{codes}]")
        for item in day.items:
            s_min = item.start_seconds / 60
            e_min = item.end_seconds / 60
            dur_min = item.duration_seconds / 60
            print(
                f"   - {item.display_title} ({s_min:.0f}-{e_min:.0f}m, {dur_min:.0f}m)"
            )
        print(f"   Reason: {day.explanation}")

    # 1. Exact total course duration (480 min = 28,800s).
    assert plan.total_seconds == 28_800
    assert sum(d.total_seconds for d in plan.days) == 28_800

    # 2. Every second of every topic scheduled exactly once (no gaps/overlaps/duplicates).
    scheduled_ranges: dict[str, list[tuple[int, int]]] = defaultdict(list)
    first_position: dict[str, int] = {}
    last_position: dict[str, int] = {}
    pos = 0
    for day in plan.days:
        assert day.explanation
        assert day.reason_codes
        assert day.total_seconds == sum(i.duration_seconds for i in day.items)
        for item in day.items:
            scheduled_ranges[item.topic_id].append((item.start_seconds, item.end_seconds))
            first_position.setdefault(item.topic_id, pos)
            last_position[item.topic_id] = pos
            pos += 1

    assert set(scheduled_ranges.keys()) == set(by_id.keys())
    for tid, topic in by_id.items():
        parts = sorted(scheduled_ranges[tid])
        assert parts[0][0] == topic.start_seconds
        assert parts[-1][1] == topic.end_seconds
        for (_, prev_end), (next_start, _) in pairwise(parts):
            assert prev_end == next_start
        assert sum(e - s for s, e in parts) == topic.duration_seconds

        # 3. Zero mid-topic cuts except the 115-min topic (> 90m = 1.5*T) split ONLY at subtopics.
        if topic.duration_seconds <= 90 * 60:
            assert len(parts) == 1, f"Topic '{topic.title}' was unexpectedly split!"
        else:
            assert len(parts) >= 2
            allowed = {topic.start_seconds} | {s.end_seconds for s in topic.subtopics}
            for s, e in parts:
                assert s in allowed and e in allowed
                assert e - s >= 10 * 60

    # 4. Prerequisite ordering never violated.
    for topic in topics:
        for prereq_id in topic.prerequisite_ids:
            assert last_position[prereq_id] < first_position[topic.id]

    # 5. Not arbitrary fixed 60-minute slices (at least some days deviate from exactly 60m).
    day_minutes = [d.total_seconds // 60 for d in plan.days]
    assert any(m != 60 for m in day_minutes)
    assert max(day_minutes) <= round(60 * 1.35)

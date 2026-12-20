"""Deterministic dynamic-programming study schedule partitioner."""

from __future__ import annotations

import heapq
from datetime import date, timedelta

from app.services.scheduler.types import (
    ReasonCode,
    ScheduleConfig,
    ScheduledDay,
    ScheduledItem,
    SchedulePlan,
    TopicSpec,
)


def _format_minutes(seconds: int) -> str:
    minutes = round(seconds / 60)
    return f"{minutes} min"


def next_study_date(
    current: date,
    study_weekdays: frozenset[int] | None,
    *,
    include_current: bool = False,
) -> date:
    candidate = current if include_current else current + timedelta(days=1)
    if study_weekdays is None:
        return candidate
    while candidate.weekday() not in study_weekdays:
        candidate += timedelta(days=1)
    return candidate


def _topological_order(topics: list[TopicSpec]) -> tuple[list[TopicSpec], set[str]]:
    """Order topics respecting prerequisites while preserving original order_index."""
    by_id = {t.id: t for t in topics}
    indegree: dict[str, int] = {t.id: 0 for t in topics}
    dependents: dict[str, list[str]] = {t.id: [] for t in topics}
    prereq_constrained: set[str] = set()

    for topic in topics:
        for prereq_id in topic.prerequisite_ids:
            if prereq_id not in by_id or prereq_id == topic.id:
                continue
            indegree[topic.id] += 1
            dependents[prereq_id].append(topic.id)
            if by_id[prereq_id].order_index > topic.order_index:
                prereq_constrained.add(topic.id)

    heap: list[tuple[int, str]] = [(t.order_index, t.id) for t in topics if indegree[t.id] == 0]
    heapq.heapify(heap)

    ordered: list[TopicSpec] = []
    while heap:
        _, tid = heapq.heappop(heap)
        ordered.append(by_id[tid])
        for dep_id in dependents[tid]:
            indegree[dep_id] -= 1
            if indegree[dep_id] == 0:
                heapq.heappush(heap, (by_id[dep_id].order_index, dep_id))

    if len(ordered) != len(topics):
        raise ValueError("Prerequisite graph contains a cycle and cannot be scheduled.")

    return ordered, prereq_constrained


def split_long_topic(
    topic: TopicSpec,
    config: ScheduleConfig,
    *,
    prereq_enforced: bool = False,
) -> list[ScheduledItem]:
    """Split a topic > 1.5*T ONLY at subtopic boundaries with min part ~10 min."""
    target_s = config.target_seconds
    max_s = config.max_day_seconds
    min_part_s = config.min_part_minutes * 60
    split_threshold_s = round(target_s * config.split_threshold_ratio)

    sorted_subs = sorted(topic.subtopics, key=lambda s: (s.start_seconds, s.end_seconds))
    can_split = topic.duration_seconds > split_threshold_s and len(sorted_subs) >= 2

    if can_split:
        # Build contiguous cut boundaries covering [topic.start_seconds, topic.end_seconds].
        bounds = [topic.start_seconds]
        for sub in sorted_subs[:-1]:
            if bounds[-1] < sub.end_seconds < topic.end_seconds:
                bounds.append(sub.end_seconds)
        bounds.append(topic.end_seconds)

        m = len(bounds) - 1
        # DP over subtopic groups to minimize squared deviation from target_s
        # subject to every part >= min_part_s and preferring parts <= max_s.
        inf = float("inf")
        dp = [inf] * (m + 1)
        prev = [-1] * (m + 1)
        dp[0] = 0.0

        for i in range(1, m + 1):
            for j in range(i):
                if dp[j] == inf:
                    continue
                part_dur = bounds[i] - bounds[j]
                if part_dur < min_part_s:
                    continue
                if part_dur > max_s and i - j > 1:
                    continue
                ratio = (part_dur - target_s) / target_s
                cost = ratio * ratio * (140.0 if part_dur > target_s else 100.0) + 12.0
                if dp[j] + cost < dp[i]:
                    dp[i] = dp[j] + cost
                    prev[i] = j

        if prev[m] != -1:
            ranges: list[tuple[int, int]] = []
            curr = m
            while curr > 0:
                ranges.append((bounds[prev[curr]], bounds[curr]))
                curr = prev[curr]
            ranges.reverse()

            if len(ranges) >= 2:
                total_parts = len(ranges)
                items: list[ScheduledItem] = []
                for idx, (p_start, p_end) in enumerate(ranges, start=1):
                    sub_ids = [
                        s.id
                        for s in sorted_subs
                        if s.start_seconds >= p_start and s.end_seconds <= p_end
                    ]
                    if not sub_ids:
                        sub_ids = [
                            s.id
                            for s in sorted_subs
                            if s.start_seconds < p_end and s.end_seconds > p_start
                        ]
                    reasons: list[ReasonCode] = ["long_topic_split"]
                    if prereq_enforced:
                        reasons.append("prerequisite_enforced")
                    dur = p_end - p_start
                    sub_titles = [s.title for s in sorted_subs if s.id in sub_ids]
                    span_label = ""
                    if sub_titles:
                        span_label = (
                            f" ({sub_titles[0]})"
                            if len(sub_titles) == 1
                            else f" ({sub_titles[0]} → {sub_titles[-1]})"
                        )
                    items.append(
                        ScheduledItem(
                            topic_id=topic.id,
                            title=topic.title,
                            display_title=f"{topic.title} (Part {idx} of {total_parts})",
                            start_seconds=p_start,
                            end_seconds=p_end,
                            duration_seconds=dur,
                            part_index=idx,
                            part_total=total_parts,
                            subtopic_ids=sub_ids,
                            reason_codes=reasons,
                            explanation=(
                                f"Split long topic into Part {idx} of {total_parts} "
                                f"({_format_minutes(dur)}) at a subtopic boundary{span_label}."
                            ),
                            lesson_id=topic.lesson_id,
                        )
                    )
                return items

    reasons_single: list[ReasonCode] = []
    if prereq_enforced:
        reasons_single.append("prerequisite_enforced")
    if topic.duration_seconds > max_s:
        single_explanation = (
            f"Kept whole topic ({_format_minutes(topic.duration_seconds)}) to preserve "
            "a complete concept; no valid subtopic split boundary met the minimum part length."
        )
    else:
        single_explanation = f"Kept whole topic ({_format_minutes(topic.duration_seconds)})."
    return [
        ScheduledItem(
            topic_id=topic.id,
            title=topic.title,
            display_title=topic.title,
            start_seconds=topic.start_seconds,
            end_seconds=topic.end_seconds,
            duration_seconds=topic.duration_seconds,
            subtopic_ids=[s.id for s in sorted_subs],
            reason_codes=reasons_single,
            explanation=single_explanation,
            lesson_id=topic.lesson_id,
        )
    ]


def _build_day(
    day_number: int,
    study_date: date | None,
    items: list[ScheduledItem],
    config: ScheduleConfig,
    *,
    rebalanced: bool = False,
) -> ScheduledDay:
    total_s = sum(i.duration_seconds for i in items)
    target_s = config.target_seconds
    overflow_s = max(0, total_s - target_s)
    short_s = config.short_topic_minutes * 60

    reasons: list[ReasonCode] = []
    short_count = sum(1 for i in items if i.duration_seconds < short_s)
    if short_count >= 2:
        reasons.append("short_topic_grouped")
        for item in items:
            if item.duration_seconds < short_s and "short_topic_grouped" not in item.reason_codes:
                item.reason_codes.append("short_topic_grouped")
    if any("long_topic_split" in i.reason_codes for i in items):
        reasons.append("long_topic_split")
    if any("prerequisite_enforced" in i.reason_codes for i in items):
        reasons.append("prerequisite_enforced")
    if overflow_s > 0:
        reasons.append("overflow_tolerance")
    else:
        reasons.append("target_fit")
    if rebalanced:
        reasons.append("final_day_rebalanced")

    parts = [f"Day {day_number}: {_format_minutes(total_s)} (target {config.target_minutes} min)."]
    if total_s > config.max_day_seconds and len(items) == 1:
        parts.append(
            f"Extends {_format_minutes(overflow_s)} past target (above normal "
            f"{round(config.overflow_tolerance * 100)}% tolerance) to keep a single complete "
            "concept intact."
        )
    elif overflow_s > 0:
        parts.append(
            f"Extends {_format_minutes(overflow_s)} past target to avoid ending mid-topic."
        )
    if short_count >= 2:
        parts.append(f"Grouped {short_count} short topics together.")
    if "long_topic_split" in reasons:
        parts.append("Includes a subtopic-aligned part of a long topic.")
    if rebalanced:
        parts.append("Rebalanced with the adjacent day to avoid a tiny final session.")

    return ScheduledDay(
        day_number=day_number,
        study_date=study_date,
        items=items,
        total_seconds=total_s,
        target_seconds=target_s,
        overflow_seconds=overflow_s,
        is_completed=False,
        reason_codes=reasons,
        explanation=" ".join(parts),
    )


def _rebalance_last_two(
    groups: list[list[ScheduledItem]],
    config: ScheduleConfig,
) -> tuple[list[list[ScheduledItem]], bool]:
    if not config.rebalance_final_days or len(groups) < 2:
        return groups, False

    target_s = config.target_seconds
    max_s = config.max_day_seconds
    prev_group = list(groups[-2])
    last_group = list(groups[-1])
    last_total = sum(i.duration_seconds for i in last_group)

    if last_total >= target_s * 0.5 or len(prev_group) < 2:
        return groups, False

    prev_total = sum(i.duration_seconds for i in prev_group)
    best_diff = abs(prev_total - last_total)
    best_k = 0

    for k in range(1, len(prev_group)):
        moved = prev_group[-k:]
        moved_dur = sum(i.duration_seconds for i in moved)
        new_last = last_total + moved_dur
        new_prev = prev_total - moved_dur
        if new_last > max_s:
            break
        diff = abs(new_prev - new_last)
        if diff < best_diff:
            best_diff = diff
            best_k = k

    if best_k == 0:
        return groups, False

    updated = list(groups[:-2])
    updated.append(prev_group[:-best_k])
    updated.append(prev_group[-best_k:] + last_group)
    return updated, True


def schedule_topics(
    topics: list[TopicSpec],
    config: ScheduleConfig | None = None,
) -> SchedulePlan:
    """Deterministically partition ordered topics into daily study sessions via DP."""
    cfg = config or ScheduleConfig()
    if not topics:
        return SchedulePlan(days=[], config=cfg, total_seconds=0)

    ordered, prereq_constrained = _topological_order(topics)
    units: list[ScheduledItem] = []
    for topic in ordered:
        units.extend(split_long_topic(topic, cfg, prereq_enforced=topic.id in prereq_constrained))

    n = len(units)
    target_s = cfg.target_seconds
    max_s = cfg.max_day_seconds
    short_s = cfg.short_topic_minutes * 60

    prefix = [0] * (n + 1)
    for idx, unit in enumerate(units):
        prefix[idx + 1] = prefix[idx] + unit.duration_seconds

    inf = float("inf")
    dp = [inf] * (n + 1)
    day_counts = [0] * (n + 1)
    prev = [-1] * (n + 1)
    dp[0] = 0.0

    for i in range(1, n + 1):
        for j in range(i):
            if dp[j] == inf:
                continue
            day_dur = prefix[i] - prefix[j]
            if day_dur > max_s and i - j > 1:
                continue
            if day_dur <= target_s:
                ratio = (target_s - day_dur) / target_s
                cost = ratio * ratio * 100.0
            elif day_dur <= max_s:
                ratio = (day_dur - target_s) / target_s
                cost = ratio * ratio * 140.0 + 4.0
            else:
                ratio = (day_dur - target_s) / target_s
                cost = ratio * ratio * 200.0

            cost += 15.0  # mild day-count preference
            # Avoid splitting adjacent short topics across days.
            if (
                i < n
                and units[i - 1].duration_seconds < short_s
                and units[i].duration_seconds < short_s
            ):
                cost += 35.0

            cand = dp[j] + cost
            cand_days = day_counts[j] + 1
            if cand < dp[i] - 1e-9 or (abs(cand - dp[i]) <= 1e-9 and cand_days < day_counts[i]):
                dp[i] = cand
                day_counts[i] = cand_days
                prev[i] = j

    groups: list[list[ScheduledItem]] = []
    cursor = n
    while cursor > 0:
        start_idx = prev[cursor]
        groups.append(units[start_idx:cursor])
        cursor = start_idx
    groups.reverse()

    groups, was_rebalanced = _rebalance_last_two(groups, cfg)

    days: list[ScheduledDay] = []
    curr_date = (
        next_study_date(cfg.start_date, cfg.study_weekdays, include_current=True)
        if cfg.start_date is not None
        else None
    )
    for idx, group in enumerate(groups, start=1):
        rebal = was_rebalanced and idx >= len(groups) - 1
        days.append(_build_day(idx, curr_date, group, cfg, rebalanced=rebal))
        if curr_date is not None:
            curr_date = next_study_date(curr_date, cfg.study_weekdays, include_current=False)

    return SchedulePlan(
        days=days,
        config=cfg,
        total_seconds=sum(t.duration_seconds for t in topics),
    )

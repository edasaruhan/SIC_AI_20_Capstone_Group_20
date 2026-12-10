"""Unit tests for Phase 5 workload shifting scheduler policies."""

from __future__ import annotations

import numpy as np
import pytest

from src.scheduler.policies import (
    JobSpec,
    schedule_cluster_with_capacity_cap,
    schedule_flexible_start,
    schedule_immediate,
    schedule_pause_resume,
)


def test_flexible_start_picks_cleanest_contiguous_window_and_meets_deadline():
    ci = np.array([500, 500, 300, 280, 290, 480, 520, 200, 200, 200], dtype=float)
    # Deadline = 7 -> must ignore clean hours 7, 8, 9 after deadline
    job = JobSpec(duration_hours=3, deadline_hours=7, power_kw=10.0)
    res_imm = schedule_immediate(ci, job, ci)
    res_flex = schedule_flexible_start(ci, job, ci)

    assert res_flex.active_hours == [2, 3, 4]
    assert res_flex.deadline_met is True
    assert res_flex.completion_hour == 5 <= 7
    assert res_flex.num_pauses == 0
    assert res_flex.actual_gco2 < res_imm.actual_gco2


def test_pause_resume_splits_around_dirty_peak_respecting_min_block():
    # Two clean 2h valleys separated by a 2h dirty spike
    ci = np.array([250, 250, 600, 600, 240, 240, 550, 550], dtype=float)
    job = JobSpec(duration_hours=4, deadline_hours=8, power_kw=10.0, min_block_hours=2, pause_overhead_pct=0.02)

    res_flex = schedule_flexible_start(ci, job, ci)
    res_pr = schedule_pause_resume(ci, job, ci)

    assert res_pr.active_hours == [0, 1, 4, 5]
    assert res_pr.num_pauses == 1
    assert res_pr.deadline_met is True
    # Pause & Resume must strictly beat Flexible Start even after 2% pause penalty
    assert res_pr.actual_gco2 < res_flex.actual_gco2
    # Energy must reflect 1 pause overhead (40 kWh + 0.02 * 10 = 40.2 kWh)
    assert res_pr.energy_kwh == pytest.approx(40.2)


def test_pause_resume_enforces_min_block_hours():
    # Alternating clean/dirty single hours: with min_block=2 it MUST NOT select isolated 1h slots
    ci = np.array([100, 500, 100, 500, 100, 500, 100, 500], dtype=float)
    job = JobSpec(duration_hours=4, deadline_hours=8, power_kw=1.0, min_block_hours=2, pause_overhead_pct=0.0)
    res = schedule_pause_resume(ci, job, ci)

    assert len(res.active_hours) == 4
    assert res.deadline_met is True
    # Check every contiguous segment has length >= 2
    segs = []
    cur = 1
    for a, b in zip(res.active_hours, res.active_hours[1:]):
        if b == a + 1:
            cur += 1
        else:
            segs.append(cur)
            cur = 1
    segs.append(cur)
    assert all(s >= 2 for s in segs)


def test_cluster_capacity_cap_prevents_synchronized_spike():
    ci = np.array([500] * 10 + [250] * 6 + [350] * 10 + [480] * 22, dtype=float)
    jobs = [JobSpec(duration_hours=4, deadline_hours=48, power_kw=5.0) for _ in range(12)]

    uncapped = schedule_cluster_with_capacity_cap(ci, ci, jobs, max_concurrent_jobs=12)
    capped = schedule_cluster_with_capacity_cap(ci, ci, jobs, max_concurrent_jobs=4)

    assert uncapped["peak_hourly_jobs"] == 12
    assert capped["peak_hourly_jobs"] <= 4
    assert capped["deadline_success_rate_pct"] == 100.0
    assert capped["co2_savings_pct"] > 0.0

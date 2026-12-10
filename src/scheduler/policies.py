"""Carbon-aware workload scheduling policies for flexible AI and batch data-center jobs.

Designed to be shared by both the Phase 5 offline simulator and the Phase 6 FastAPI /
Streamlit serving layer.

Policies
--------
1. ``immediate``       : Start immediately at offset 0 for ``duration_hours`` consecutive hours.
2. ``flexible_start``  : Choose the single uninterrupted block within ``[0, deadline)`` that
                         minimizes predicted emissions.
3. ``pause_resume``    : Exact dynamic programming solver that may pause during high-carbon
                         hours and resume later, subject to ``min_continuous_block_hours``
                         and a realistic checkpoint/restart energy overhead per pause.
4. ``capacity_capped`` : Multi-job greedy/coordinated cluster scheduler enforcing an hourly
                         facility capacity cap to avoid synchronized grid rebound spikes.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class JobSpec:
    duration_hours: int
    deadline_hours: int
    power_kw: float = 7.8  # e.g. 8xGPU server (~6.5 kW) * PUE 1.2
    min_block_hours: int = 2
    pause_overhead_pct: float = 0.02  # +2% extra energy of 1 job-hour per pause/resume cycle

    def validate(self, available_hours: int) -> None:
        if self.duration_hours < 1:
            raise ValueError("duration_hours must be >= 1")
        if self.deadline_hours < self.duration_hours:
            raise ValueError("deadline_hours must be >= duration_hours")
        if self.deadline_hours > available_hours:
            raise ValueError(
                f"deadline_hours ({self.deadline_hours}) exceeds available horizon ({available_hours})"
            )


@dataclass
class ScheduleResult:
    policy: str
    active_hours: list[int]  # 0-based hour offsets relative to job arrival
    num_pauses: int
    wait_hours: int          # start delay (first active hour)
    completion_hour: int     # 1-based hour when job finishes (<= deadline_hours)
    deadline_met: bool
    predicted_gco2: float
    actual_gco2: float
    energy_kwh: float        # includes pause/resume checkpoint overhead


def _count_pauses(active_hours: list[int]) -> int:
    if len(active_hours) <= 1:
        return 0
    return sum(1 for a, b in zip(active_hours, active_hours[1:]) if b > a + 1)


def _evaluate_schedule(
    policy: str,
    active_hours: list[int],
    forecast_ci: np.ndarray,
    actual_ci: np.ndarray | None,
    job: JobSpec,
) -> ScheduleResult:
    active_sorted = sorted(active_hours)
    n_pauses = _count_pauses(active_sorted)
    # Each interruption incurs checkpoint save + reload overhead energy during the pause boundary
    overhead_mult = 1.0 + n_pauses * (job.pause_overhead_pct / max(job.duration_hours, 1))
    # More realistically: each pause adds pause_overhead_pct * total_job_energy?
    # Concept Note §4: "add a small penalty for each pause" -> 2% of 1h energy per pause
    # Wait: let's charge pause_overhead_pct * (job.power_kw * 1h) per pause on the average active CI,
    # which equals (n_pauses * pause_overhead_pct) extra job-hours of energy.
    base_kwh = job.duration_hours * job.power_kw
    extra_kwh = n_pauses * job.pause_overhead_pct * job.power_kw
    total_kwh = base_kwh + extra_kwh

    idx = np.asarray(active_sorted, dtype=int)
    pred_avg_ci = float(np.mean(forecast_ci[idx]))
    pred_gco2 = float(np.sum(forecast_ci[idx]) * job.power_kw + extra_kwh * pred_avg_ci)

    if actual_ci is not None:
        act_avg_ci = float(np.mean(actual_ci[idx]))
        act_gco2 = float(np.sum(actual_ci[idx]) * job.power_kw + extra_kwh * act_avg_ci)
    else:
        act_gco2 = pred_gco2

    completion = active_sorted[-1] + 1
    return ScheduleResult(
        policy=policy,
        active_hours=active_sorted,
        num_pauses=n_pauses,
        wait_hours=active_sorted[0],
        completion_hour=completion,
        deadline_met=completion <= job.deadline_hours,
        predicted_gco2=pred_gco2,
        actual_gco2=act_gco2,
        energy_kwh=total_kwh,
    )


def schedule_immediate(
    forecast_ci: np.ndarray,
    job: JobSpec,
    actual_ci: np.ndarray | None = None,
) -> ScheduleResult:
    job.validate(len(forecast_ci))
    active = list(range(job.duration_hours))
    return _evaluate_schedule("immediate", active, forecast_ci, actual_ci, job)


def schedule_flexible_start(
    forecast_ci: np.ndarray,
    job: JobSpec,
    actual_ci: np.ndarray | None = None,
) -> ScheduleResult:
    """Pick the cleanest uninterrupted block [s, s + duration) before deadline."""
    job.validate(len(forecast_ci))
    window = np.asarray(forecast_ci[: job.deadline_hours], dtype=float)
    d = job.duration_hours
    csum = np.concatenate([[0.0], np.cumsum(window)])
    block_sums = csum[d:] - csum[:-d]
    best_start = int(np.argmin(block_sums))
    active = list(range(best_start, best_start + d))
    return _evaluate_schedule("flexible_start", active, forecast_ci, actual_ci, job)


def schedule_pause_resume(
    forecast_ci: np.ndarray,
    job: JobSpec,
    actual_ci: np.ndarray | None = None,
) -> ScheduleResult:
    """Exact DP solver for Pause & Resume with minimum continuous block & pause penalty.

    A valid schedule partitions ``duration_hours`` into one or more non-adjacent
    contiguous segments within ``[0, deadline_hours)``, where every segment has length
    at least ``effective_min_block = min(job.min_block_hours, job.duration_hours)``.
    Each pause between segments incurs ``job.pause_overhead_pct * mean_window_ci`` penalty
    in the DP objective (and exact active-CI overhead in final evaluation).
    """
    job.validate(len(forecast_ci))
    D = job.duration_hours
    T = job.deadline_hours
    min_b = min(max(job.min_block_hours, 1), D)

    # If duration cannot even be split into two min_b blocks, pause_resume == flexible_start
    if D < 2 * min_b or T == D:
        res = schedule_flexible_start(forecast_ci, job, actual_ci)
        res.policy = "pause_resume"
        return res

    w = np.asarray(forecast_ci[:T], dtype=float)
    csum = np.concatenate([[0.0], np.cumsum(w)])
    pause_penalty_ci = job.pause_overhead_pct * float(np.mean(w))

    INF = 1e18
    # dp[t, u] = min cost to have completed exactly u hours using time slots in [0, t)
    # where the last segment ends at or before t - 1 (and if a new segment starts at t,
    # there must be at least 1 idle hour gap unless u == 0).
    dp = np.full((T + 1, D + 1), INF, dtype=float)
    choice: dict[tuple[int, int], tuple[int, int, int]] = {}  # (t, u) -> (prev_t, prev_u, seg_len)
    dp[0, 0] = 0.0

    for t in range(1, T + 1):
        # Option 1: stay idle at hour t - 1
        for u in range(D + 1):
            if dp[t - 1, u] < dp[t, u]:
                dp[t, u] = dp[t - 1, u]
                choice[(t, u)] = (t - 1, u, 0)

        # Option 2: finish a contiguous segment [s, t) of length L >= min_b
        max_len = min(t, D)
        for L in range(min_b, max_len + 1):
            s = t - L
            seg_cost = csum[t] - csum[s]
            # First segment (prev_u == 0): can start at any s >= 0 with no pause penalty
            if seg_cost < dp[t, L]:
                dp[t, L] = seg_cost
                choice[(t, L)] = (s, 0, L)
            # Subsequent segment: requires at least 1 idle hour before s (so prev finished <= s - 1)
            if s >= 1:
                for u in range(L + min_b, D + 1):
                    prev_u = u - L
                    prev_cost = dp[s - 1, prev_u]
                    if prev_cost < INF:
                        cand = prev_cost + seg_cost + pause_penalty_ci
                        if cand < dp[t, u]:
                            dp[t, u] = cand
                            choice[(t, u)] = (s - 1, prev_u, L)

    # Backtrack optimal schedule from (T, D)
    active: list[int] = []
    cur_t, cur_u = T, D
    while cur_u > 0:
        prev_t, prev_u, seg_len = choice[(cur_t, cur_u)]
        if seg_len > 0:
            active.extend(range(cur_t - seg_len, cur_t))
        cur_t, cur_u = prev_t, prev_u

    active.sort()
    return _evaluate_schedule("pause_resume", active, forecast_ci, actual_ci, job)


def schedule_cluster_with_capacity_cap(
    forecast_ci: np.ndarray,
    actual_ci: np.ndarray,
    jobs: list[JobSpec],
    max_concurrent_jobs: int,
    policy: str = "flexible_start",
) -> dict:
    """Schedule a batch of arriving jobs while capping hourly concurrency to prevent grid spikes."""
    horizon = len(forecast_ci)
    load_profile = np.zeros(horizon, dtype=int)
    results: list[ScheduleResult] = []

    # Sort longest / tightest jobs first (classic EDF / LPT priority)
    ordered = sorted(jobs, key=lambda j: (j.deadline_hours, -j.duration_hours))

    for job in ordered:
        job.validate(horizon)
        # Mask hours that already hit the capacity cap with a huge penalty
        effective_ci = forecast_ci.copy().astype(float)
        saturated = load_profile >= max_concurrent_jobs
        effective_ci[saturated] = 1e9

        if policy == "pause_resume":
            res = schedule_pause_resume(effective_ci, job, actual_ci)
        else:
            res = schedule_flexible_start(effective_ci, job, actual_ci)

        # Fallback if cap cannot be respected strictly (still report saturation)
        for h in res.active_hours:
            load_profile[h] += 1
        results.append(res)

    total_actual_gco2 = sum(r.actual_gco2 for r in results)
    total_imm_gco2 = sum(schedule_immediate(forecast_ci, j, actual_ci).actual_gco2 for j in ordered)
    savings_pct = (total_imm_gco2 - total_actual_gco2) / total_imm_gco2 * 100.0
    return {
        "n_jobs": len(jobs),
        "max_concurrent_cap": int(max_concurrent_jobs),
        "peak_hourly_jobs": int(load_profile.max()),
        "load_profile": load_profile.tolist(),
        "total_immediate_kgco2": round(total_imm_gco2 / 1000.0, 2),
        "total_scheduled_kgco2": round(total_actual_gco2 / 1000.0, 2),
        "co2_savings_pct": round(float(savings_pct), 2),
        "deadline_success_rate_pct": round(
            float(np.mean([r.deadline_met for r in results]) * 100.0), 2
        ),
    }
